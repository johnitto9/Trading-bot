# core/analysis/market_data/data_manager.py

"""
Módulo core.analysis.market_data.data_manager: Gestor de datos de mercado para el bot.
Incluye la clase MarketDataManager que maneja la interacción con el exchange, caché de datos y cálculo de indicadores técnicos.
"""

import logging
import ccxt.async_support as ccxt  # Usar la versión asíncrona de ccxt
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, Optional, List, Any, Tuple
import sys
import asyncio
from functools import lru_cache
import os

import ta  # Importar la biblioteca ta para cálculos de indicadores técnicos

from utils.logger import setup_module_logger
from utils.logger.metric_logger import MetricLogger
from core.analysis.exceptions import AnalysisError  # Importación corregida

logger = setup_module_logger('market_data')
metrics = MetricLogger('market_data')


class DataCache:
    """Sistema de caché avanzado para datos de mercado con política LRU."""

    def __init__(self, max_size_mb: int = 500, default_ttl: int = 300):
        """
        Inicializa el sistema de caché.

        Args:
            max_size_mb (int): Tamaño máximo del caché en MB.
            default_ttl (int): Tiempo de vida por defecto en segundos.
        """
        self.cache: Dict[str, Any] = {}
        self.last_access: Dict[str, datetime] = {}
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.current_size_bytes = 0
        self.default_ttl = timedelta(seconds=default_ttl)
        self.lock = asyncio.Lock()
        logger.info(f"Caché inicializado con tamaño máximo de {max_size_mb}MB y TTL de {self.default_ttl.seconds} segundos")

    async def get(self, key: str) -> Optional[Any]:
        """Obtiene un valor del caché."""
        async with self.lock:
            if key not in self.cache:
                logger.debug(f"Clave '{key}' no encontrada en el caché.")
                return None
            # Verificar expiración
            if datetime.utcnow() - self.last_access[key] > self.default_ttl:
                logger.debug(f"Clave '{key}' ha expirado. Eliminando del caché.")
                await self.remove(key)
                return None
            # Actualizar la última vez que se accedió
            self.last_access[key] = datetime.utcnow()
            logger.debug(f"Clave '{key}' obtenida del caché.")
            return self.cache[key]

    async def set(self, key: str, value: Any):
        """Almacena un valor en el caché siguiendo la política LRU."""
        async with self.lock:
            value_size = self._calculate_size(value)
            logger.debug(f"Intentando almacenar clave '{key}' con tamaño {value_size} bytes.")
            # Si la clave ya existe, actualizar el tamaño
            if key in self.cache:
                self.current_size_bytes -= self._calculate_size(self.cache[key])
            # Limpiar caché si es necesario
            while self.current_size_bytes + value_size > self.max_size_bytes:
                await self._remove_least_recently_used()
            # Almacenar nuevo valor
            self.cache[key] = value
            self.last_access[key] = datetime.utcnow()
            self.current_size_bytes += value_size
            logger.debug(f"Clave '{key}' almacenada en el caché. Tamaño actual del caché: {self.current_size_bytes} bytes.")

    async def remove(self, key: str):
        """Elimina un valor del caché."""
        async with self.lock:
            if key in self.cache:
                value_size = self._calculate_size(self.cache[key])
                self.current_size_bytes -= value_size
                del self.cache[key]
                del self.last_access[key]
                logger.debug(f"Clave '{key}' eliminada del caché. Tamaño actual del caché: {self.current_size_bytes} bytes.")

    def _calculate_size(self, obj: Any) -> int:
        """Calcula el tamaño aproximado en bytes de un objeto."""
        if isinstance(obj, pd.DataFrame):
            size = obj.memory_usage(deep=True).sum()
        elif isinstance(obj, dict):
            size = sys.getsizeof(obj)
            for k, v in obj.items():
                size += self._calculate_size(k)
                size += self._calculate_size(v)
        else:
            size = sys.getsizeof(obj)
        return size

    async def _remove_least_recently_used(self):
        """Elimina el elemento menos recientemente usado del caché."""
        if not self.last_access:
            logger.debug("Caché vacío, no hay elementos para eliminar.")
            return
        # Encontrar la clave con la menor última accesada
        oldest_key = min(self.last_access.items(), key=lambda x: x[1])[0]
        logger.debug(f"Eliminando la clave menos recientemente usada: '{oldest_key}'.")
        await self.remove(oldest_key)

    async def clear(self):
        """Limpia todo el caché."""
        async with self.lock:
            self.cache.clear()
            self.last_access.clear()
            self.current_size_bytes = 0
            logger.debug("Caché completamente limpio.")

    async def adjust_cache_size(self, new_max_size_mb: int):
        """
        Ajusta dinámicamente el tamaño máximo del caché.

        Args:
            new_max_size_mb (int): Nuevo tamaño máximo del caché en MB.
        """
        async with self.lock:
            self.max_size_bytes = new_max_size_mb * 1024 * 1024
            logger.info(f"El tamaño máximo del caché se ha ajustado a {new_max_size_mb}MB.")
            # Limpiar caché si el nuevo tamaño es menor que el tamaño actual
            while self.current_size_bytes > self.max_size_bytes:
                await self._remove_least_recently_used()


class MarketDataManager:
    """Gestor de datos de mercado para el bot."""

    def __init__(self, config: Dict, db_connection: Optional[Any] = None):
        """
        Inicializa el gestor de datos de mercado.

        Args:
            config (Dict): Diccionario con configuraciones.
            db_connection (Optional[Any]): Conexión a la base de datos, si es necesaria.
        """
        self.config = config
        self.exchange: Optional[ccxt.Exchange] = None  # Será establecido con set_exchange
        self.cache = DataCache(
            max_size_mb=config.get("data.cache.max_size", 500),
            default_ttl=config.get("data.cache.ttl", 300)
        )
        self.retry_attempts = config.get("api.retry_attempts", 3)
        self.retry_delay = config.get("api.retry_delay", 1)
        self.is_backtest = config.get("backtest.enabled", False)
        self.simulated_balance = {
            "USDT": config.get("backtest.initial_balance", 10000)
        }
        # Configuraciones adicionales para backtest
        self.backtest_data_window = config.get("backtest.data_window", 1000)
        self.backtest_cache_enabled = config.get("backtest.cache_enabled", True)
        # Lista de timeframes a soportar
        self.supported_timeframes = config.get("data.supported_timeframes", ["1m", "5m", "15m", "1h", "4h", "1d"])
        self.db_connection = db_connection  # Añadido atributo db_connection
        logger.info("MarketDataManager inicializado")

    async def initialize(self):
        """
        Inicializa la conexión con Binance.
        """
        try:
            if not self.exchange:
                # Inicializar Binance
                self.exchange = ccxt.binance({
                    'enableRateLimit': True,
                    'options': {
                        'defaultType': 'spot'
                    }
                })
                await self.exchange.load_markets()
                logger.info("Conexión con Binance inicializada correctamente")

                # Cargar mercados disponibles
                self.markets = await self.get_symbols()
                logger.info(f"Mercados cargados: {len(self.markets)} pares disponibles")

                return True
        except ccxt.NetworkError as e:
            logger.error(f"Error de red inicializando Binance: {e}")
            raise AnalysisError(f"Error de red inicializando Binance: {e}")
        except ccxt.ExchangeError as e:
            logger.error(f"Error del exchange inicializando Binance: {e}")
            raise AnalysisError(f"Error del exchange inicializando Binance: {e}")
        except Exception as e:
            logger.error(f"Error inesperado inicializando conexión con Binance: {e}")
            raise AnalysisError(f"Error inesperado inicializando conexión con Binance: {e}")

    async def get_historical_data(self, symbol: str, timeframes: List[str], start_date: str, end_date: str) -> Dict[str, pd.DataFrame]:
        """
        Obtiene datos históricos para múltiples timeframes de Binance.

        Args:
            symbol (str): Símbolo del par de mercado (e.g., 'BTC/USDT').
            timeframes (List[str]): Lista de intervalos de tiempo (e.g., ['1h', '4h']).
            start_date (str): Fecha de inicio en formato 'YYYY-MM-DD'.
            end_date (str): Fecha de fin en formato 'YYYY-MM-DD'.

        Returns:
            Dict[str, pd.DataFrame]: Diccionario con DataFrames por timeframe.
        """
        try:
            if len(start_date) == 10:
                start_date += " 00:00:00"
            if len(end_date) == 10:
                end_date += " 23:59:59"

            start = datetime.strptime(start_date, "%Y-%m-%d %H:%M:%S")
            end = datetime.strptime(end_date, "%Y-%m-%d %H:%M:%S")

            logger.info(f"Obteniendo datos históricos para {symbol} desde {start} hasta {end} en timeframes: {timeframes}")

            # Asegurar que el exchange está inicializado
            if not self.exchange:
                await self.initialize()

            results: Dict[str, pd.DataFrame] = {}
            tasks = [self.get_timeframe_data(symbol, tf, start, end) for tf in timeframes]
            timeframe_data = await asyncio.gather(*tasks)

            for tf, df in zip(timeframes, timeframe_data):
                results[tf] = df

            logger.info(f"Datos históricos obtenidos para {symbol}: {len(results)} timeframes cargados.")
            return results

        except Exception as e:
            logger.error(f"Error obteniendo datos históricos: {e}")
            raise AnalysisError(f"Error obteniendo datos históricos: {e}")

    async def get_timeframe_data(self, symbol: str, timeframe: str, start: datetime, end: datetime) -> pd.DataFrame:
        """
        Obtiene datos históricos para un timeframe específico.

        Args:
            symbol (str): Símbolo del par de mercado (e.g., 'BTC/USDT').
            timeframe (str): Intervalo de tiempo (e.g., '1h').
            start (datetime): Fecha de inicio.
            end (datetime): Fecha de fin.

        Returns:
            pd.DataFrame: DataFrame con los datos históricos.
        """
        try:
            since = int(start.timestamp() * 1000)
            ohlcv_data = []
            limit = 1000  # Binance tiene un límite de 1000 velas por petición

            while True:
                try:
                    # Obtener datos de Binance
                    ohlcv = await self.exchange.fetch_ohlcv(symbol, timeframe, since, limit)

                    if not ohlcv:
                        break

                    df_chunk = pd.DataFrame(
                        ohlcv,
                        columns=['timestamp', 'open', 'high', 'low', 'close', 'volume']
                    )
                    df_chunk['timestamp'] = pd.to_datetime(df_chunk['timestamp'], unit='ms')
                    df_chunk.set_index('timestamp', inplace=True)

                    # Filtrar por rango de fechas
                    df_filtered = df_chunk[(df_chunk.index >= start) & (df_chunk.index <= end)]
                    if not df_filtered.empty:
                        ohlcv_data.append(df_filtered)

                    # Actualizar since para la siguiente iteración
                    last_timestamp = df_chunk.index[-1]
                    if last_timestamp >= end:
                        break

                    since = int(last_timestamp.timestamp() * 1000) + 1

                    # Pequeña pausa para respetar límites de rate
                    await asyncio.sleep(0.1)

                except ccxt.NetworkError as e:
                    logger.error(f"Error de red obteniendo datos para {timeframe}: {e}")
                    await asyncio.sleep(1)  # Esperar antes de reintentar
                    continue
                except ccxt.ExchangeError as e:
                    logger.error(f"Error del exchange obteniendo datos para {timeframe}: {e}")
                    break

            if not ohlcv_data:
                logger.warning(f"No se obtuvieron datos históricos para {symbol} en timeframe {timeframe}")
                return pd.DataFrame()

            # Combinar todos los datos
            df = pd.concat(ohlcv_data)
            df = df[~df.index.duplicated(keep='first')]  # Eliminar duplicados
            df = df.sort_index()

            # Añadir indicadores técnicos utilizando la biblioteca ta
            df = self._add_technical_indicators(df, timeframe)

            logger.info(f"Datos históricos obtenidos para {symbol} en timeframe {timeframe}: {len(df)} registros")
            return df

        except Exception as e:
            logger.error(f"Error obteniendo datos históricos para {timeframe}: {e}")
            raise AnalysisError(f"Error obteniendo datos históricos para {timeframe}: {e}") from e

    def set_exchange(self, exchange: ccxt.Exchange):
        """
        Establece la instancia del exchange.

        Args:
            exchange (ccxt.Exchange): Instancia del exchange.
        """
        self.exchange = exchange
        logger.info("Exchange establecido en MarketDataManager.")

    def get_exchange(self) -> Optional[ccxt.Exchange]:
        return self.exchange

    async def fetch_ohlcv(self, symbol: str, timeframe: str, since: Optional[int] = None,
                          limit: int = 1000, retry: bool = True) -> pd.DataFrame:
        """
        🩺 FASE 2: Adquisición de Datos Robustecida - Blindaje contra Ceguera Analítica
        Obtiene datos OHLCV con validaciones exhaustivas para prevenir análisis sobre datos insuficientes.

        Args:
            symbol (str): Símbolo del par de mercado (e.g., 'BTC/USDT').
            timeframe (str): Intervalo de tiempo (e.g., '1h').
            since (Optional[int]): Marca de tiempo desde donde obtener datos.
            limit (int): Número de velas a obtener.
            retry (bool): Indica si debe reintentar en caso de fallo.

        Returns:
            pd.DataFrame: DataFrame con los datos OHLCV validados.
        """
        try:
            if self.is_backtest and not self.backtest_cache_enabled:
                return await self._get_backtest_data(symbol, timeframe, since, limit)

            cache_key = f"ohlcv_{symbol}_{timeframe}_{since}_{limit}"
            cached_data = await self.cache.get(cache_key)
            if cached_data is not None:
                logger.debug(f"Datos obtenidos del caché para {cache_key}")
                # 🛡️ VALIDACIÓN: Verificar que los datos cacheados sean suficientes
                if len(cached_data) < 50:
                    logger.warning(f"Datos cacheados insuficientes ({len(cached_data)} velas), refrescando...")
                else:
                    return cached_data

            for attempt in range(self.retry_attempts):
                try:
                    if not self.exchange:
                        logger.error("Exchange no está inicializado.")
                        raise AnalysisError("Exchange no está inicializado.")

                    # 🔧 ROBUSTECER: Ajustar parámetros para garantizar datos suficientes
                    adjusted_limit = max(limit, 200)  # Mínimo 200 velas para análisis técnico robusto
                    
                    ohlcv = await self.exchange.fetch_ohlcv(symbol, timeframe, since=since, limit=adjusted_limit)
                    if not ohlcv:
                        logger.warning(f"fetch_ohlcv devolvió datos vacíos en intento {attempt + 1}")
                        continue

                    df = pd.DataFrame(
                        ohlcv,
                        columns=['timestamp', 'open', 'high', 'low', 'close', 'volume']
                    )
                    df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
                    df.set_index('timestamp', inplace=True)

                    # 🛡️ GUARDA DE VALIDACIÓN CRÍTICA: Prevenir ceguera analítica
                    if len(df) < 50:
                        error_msg = f"CEGUERA ANALÍTICA DETECTADA: Solo {len(df)} velas obtenidas para {symbol}. Mínimo requerido: 50 para análisis técnico válido."
                        logger.error(error_msg)
                        
                        if attempt == self.retry_attempts - 1:
                            # Último intento: fallar de forma controlada con datos diagnósticos
                            raise AnalysisError(f"DATOS INSUFICIENTES: {error_msg} | Parámetros: symbol={symbol}, timeframe={timeframe}, limit={adjusted_limit}")
                        else:
                            # Reintentar con límite mayor
                            adjusted_limit = min(adjusted_limit * 2, 1500)
                            logger.info(f"Reintentando con límite aumentado: {adjusted_limit}")
                            await asyncio.sleep(self.retry_delay)
                            continue

                    # 📊 VALIDACIÓN ADICIONAL: Verificar consistencia de datos
                    if df['close'].isnull().sum() > 0:
                        logger.warning(f"Datos con valores nulos detectados para {symbol}")
                        df = df.dropna()
                        
                    if len(df) < 50:
                        logger.error(f"Después de limpiar nulos, datos insuficientes: {len(df)} velas")
                        continue

                    # DEBUG FORENSE: Verificar datos ANTES de indicadores técnicos
                    logger.info(f"PRE-INDICADORES: DataFrame shape={df.shape}, len={len(df)}")
                    logger.info(f"PRE-INDICADORES: Primeras 3 filas:\n{df.head(3)}")
                    
                    # Agregar indicadores técnicos utilizando la biblioteca ta
                    if not df.empty and len(df) >= 50:
                        df = self._add_technical_indicators(df, timeframe)
                    else:
                        logger.error(f"DATOS CRÍTICOS INSUFICIENTES PARA INDICADORES: {len(df)} velas")

                    await self.cache.set(cache_key, df)

                    logger.info(f"Datos OHLCV procesados para {symbol}: {len(df)} velas")
                    return df

                except ccxt.NetworkError as e:
                    logger.warning(f"Reintento {attempt + 1}/{self.retry_attempts} tras error de red: {e}")
                    await asyncio.sleep(self.retry_delay)
                except ccxt.ExchangeError as e:
                    logger.warning(f"Reintento {attempt + 1}/{self.retry_attempts} tras error del exchange: {e}")
                    await asyncio.sleep(self.retry_delay)
                except Exception as e:
                    if attempt == self.retry_attempts - 1:
                        logger.error(f"Error en fetch_ohlcv después de {self.retry_attempts} intentos: {e}")
                        raise AnalysisError(f"Error en fetch_ohlcv después de {self.retry_attempts} intentos: {e}") from e
                    await asyncio.sleep(self.retry_delay)

            logger.error("No se pudo obtener datos OHLCV tras varios intentos")
            return pd.DataFrame()

        except Exception as e:
            logger.error(f"Error obteniendo datos OHLCV: {e}")
            return pd.DataFrame()

    def _add_technical_indicators(self, df: pd.DataFrame, timeframe: str) -> pd.DataFrame:
        """
        Añade indicadores técnicos al DataFrame utilizando la biblioteca ta.

        Args:
            df (pd.DataFrame): DataFrame con datos de mercado.
            timeframe (str): Intervalo de tiempo para posibles ajustes en indicadores.

        Returns:
            pd.DataFrame: DataFrame actualizado con indicadores técnicos.
        """
        try:
            # Lista de indicadores a añadir
            indicators = self.config.get("data.technical_indicators", [
                "rsi",
                "macd",
                "atr",
                "sma_20",
                "sma_50",
                "ema_20",
                "ema_50",
                "stochastic_k",
                "stochastic_d"
            ])

            if "rsi" in indicators:
                # Calcular RSI
                rsi = ta.momentum.RSIIndicator(close=df['close'], window=14)
                df['rsi'] = rsi.rsi()

            if "macd" in indicators:
                # Calcular MACD
                macd = ta.trend.MACD(close=df['close'])
                df['macd'] = macd.macd()
                df['macd_diff'] = macd.macd_diff()
                df['macd_signal'] = macd.macd_signal()

            if "atr" in indicators:
                # Calcular ATR (Average True Range) para volatilidad
                atr = ta.volatility.AverageTrueRange(high=df['high'], low=df['low'], close=df['close'], window=14)
                df['atr'] = atr.average_true_range()
                df['volatility'] = df['atr']

            if "sma_20" in indicators:
                # Calcular SMA 20
                df['sma_20'] = ta.trend.SMAIndicator(close=df['close'], window=20).sma_indicator()

            if "sma_50" in indicators:
                # Calcular SMA 50
                df['sma_50'] = ta.trend.SMAIndicator(close=df['close'], window=50).sma_indicator()

            if "ema_20" in indicators:
                # Calcular EMA 20
                df['ema_20'] = ta.trend.EMAIndicator(close=df['close'], window=20).ema_indicator()

            if "ema_50" in indicators:
                # Calcular EMA 50
                df['ema_50'] = ta.trend.EMAIndicator(close=df['close'], window=50).ema_indicator()

            if "stochastic_k" in indicators:
                # Calcular Oscilador Estocástico K
                stochastic = ta.momentum.StochasticOscillator(high=df['high'], low=df['low'], close=df['close'], window=14, smooth_window=3)
                df['stochastic_k'] = stochastic.stoch()

            if "stochastic_d" in indicators:
                # Calcular Oscilador Estocástico D
                stochastic = ta.momentum.StochasticOscillator(high=df['high'], low=df['low'], close=df['close'], window=14, smooth_window=3)
                df['stochastic_d'] = stochastic.stoch_signal()

            # Añadir más indicadores según sea necesario
            additional_indicators = self.config.get("data.additional_technical_indicators", [])
            for indicator in additional_indicators:
                if indicator == "bollinger_bands":
                    bollinger = ta.volatility.BollingerBands(close=df['close'], window=20, window_dev=2)
                    df['bollinger_hband'] = bollinger.bollinger_hband()
                    df['bollinger_lband'] = bollinger.bollinger_lband()
                    df['bollinger_mavg'] = bollinger.bollinger_mavg()
                # Añadir más condiciones para otros indicadores

            logger.debug(f"Indicadores técnicos agregados correctamente para timeframe {timeframe}.")
            return df

        except Exception as e:
            logger.error(f"Error añadiendo indicadores técnicos: {e}")
            return df

    async def _get_backtest_data(self, symbol: str, timeframe: str, since: Optional[int], limit: int) -> pd.DataFrame:
        """
        Obtiene datos para backtest desde archivos CSV simulados.

        Args:
            symbol (str): Símbolo del par de mercado (e.g., 'BTC/USDT').
            timeframe (str): Intervalo de tiempo (e.g., '1h').
            since (Optional[int]): Marca de tiempo desde donde obtener datos.
            limit (int): Número de velas a obtener.

        Returns:
            pd.DataFrame: DataFrame con los datos simulados.
        """
        try:
            data_dir = self.config.get("backtest.data_dir", "data/backtest/")
            file_path = os.path.join(data_dir, f"{symbol.replace('/', '_')}_{timeframe}.csv")

            if not os.path.exists(file_path):
                logger.error(f"Archivo de datos de backtest no encontrado: {file_path}")
                return pd.DataFrame()

            df = pd.read_csv(file_path, parse_dates=['timestamp'])
            df.set_index('timestamp', inplace=True)

            if since:
                since_datetime = datetime.fromtimestamp(since / 1000)
                df = df[df.index >= since_datetime]
            if limit:
                df = df.tail(limit)

            # Añadir indicadores técnicos utilizando la biblioteca ta
            df = self._add_technical_indicators(df, timeframe)

            # Añadir atributos específicos para backtest
            self._add_backtest_attributes(df, symbol)

            logger.info(f"Datos históricos de backtest cargados desde {file_path}: {len(df)} registros")
            return df

        except Exception as e:
            logger.error(f"Error obteniendo datos de backtest: {e}")
            return pd.DataFrame()

    async def fetch_ticker(self, symbol: str) -> Dict[str, float]:
        """
        Obtiene el ticker actual para un símbolo.

        Args:
            symbol (str): Símbolo del par de mercado (e.g., 'BTC/USDT').

        Returns:
            Dict[str, float]: Información del ticker.
        """
        try:
            if self.is_backtest:
                return {
                    'last': None,
                    'bid': None,
                    'ask': None,
                    'volume': None,
                    'high': None,
                    'low': None,
                    'change': None
                }

            cache_key = f"ticker_{symbol}"
            cached_data = await self.cache.get(cache_key)
            if cached_data is not None:
                return cached_data

            if not self.exchange:
                logger.error("Exchange no está inicializado.")
                raise AnalysisError("Exchange no está inicializado.")

            ticker = await self.exchange.fetch_ticker(symbol)
            result = {
                'last': ticker.get('last'),
                'bid': ticker.get('bid'),
                'ask': ticker.get('ask'),
                'volume': ticker.get('baseVolume'),
                'high': ticker.get('high'),
                'low': ticker.get('low'),
                'change': ticker.get('percentage')
            }

            await self.cache.set(cache_key, result)
            return result

        except Exception as e:
            logger.error(f"Error obteniendo ticker: {e}")
            return {}

    async def fetch_balance(self) -> Dict[str, Any]:
        """
        Obtiene el balance actual del exchange.

        Returns:
            Dict[str, Any]: Información del balance.
        """
        if self.is_backtest:
            logger.info("Usando balance simulado para backtesting.")
            return self.simulated_balance
        try:
            if not self.exchange:
                logger.error("Exchange no está inicializado.")
                raise AnalysisError("Exchange no está inicializado.")

            balance = await self.exchange.fetch_balance()
            return balance
        except Exception as e:
            logger.error(f"Error obteniendo balance: {e}")
            return {}

    async def get_symbols(self) -> List[str]:
        """
        Obtiene la lista de símbolos disponibles en el exchange.

        Returns:
            List[str]: Lista de símbolos.
        """
        try:
            if self.is_backtest:
                return ["BTC/USDT"]

            cache_key = "symbols"
            cached_data = await self.cache.get(cache_key)
            if cached_data is not None:
                return cached_data

            if not self.exchange:
                logger.error("Exchange no está inicializado.")
                raise AnalysisError("Exchange no está inicializado.")

            symbols = list(self.exchange.markets.keys())
            await self.cache.set(cache_key, symbols)
            return symbols

        except Exception as e:
            logger.error(f"Error obteniendo símbolos: {e}")
            return []

    async def fetch_order_book(self, symbol: str, limit: int = 20) -> Dict[str, List]:
        """
        Obtiene el libro de órdenes actual para un símbolo.

        Args:
            symbol (str): Símbolo del par de mercado (e.g., 'BTC/USDT').
            limit (int): Número de órdenes a obtener.

        Returns:
            Dict[str, List]: Información del libro de órdenes.
        """
        try:
            if self.is_backtest:
                return {
                    'bids': [],
                    'asks': [],
                    'timestamp': None
                }

            cache_key = f"orderbook_{symbol}_{limit}"
            cached_data = await self.cache.get(cache_key)
            if cached_data is not None:
                return cached_data

            if not self.exchange:
                logger.error("Exchange no está inicializado.")
                raise AnalysisError("Exchange no está inicializado.")

            order_book = await self.exchange.fetch_order_book(symbol, limit)
            result = {
                'bids': order_book.get('bids', []),
                'asks': order_book.get('asks', []),
                'timestamp': order_book.get('timestamp')
            }

            await self.cache.set(cache_key, result)
            return result

        except Exception as e:
            logger.error(f"Error obteniendo order book: {e}")
            return {}

    def get_timeframes(self) -> List[str]:
        """
        Obtiene los intervalos de tiempo disponibles en el exchange.

        Returns:
            List[str]: Lista de intervalos de tiempo.
        """
        try:
            if self.is_backtest:
                return self.supported_timeframes

            return list(self.exchange.timeframes.keys())
        except Exception as e:
            logger.error(f"Error obteniendo timeframes: {e}")
            return ["1h"]  # Valor por defecto

    async def validate_symbol(self, symbol: str) -> bool:
        """
        Valida si un símbolo es válido en el exchange.

        Args:
            symbol (str): Símbolo a validar.

        Returns:
            bool: True si es válido, False de lo contrario.
        """
        try:
            available_symbols = await self.get_symbols()
            return symbol in available_symbols
        except Exception as e:
            logger.error(f"Error validando símbolo {symbol}: {e}")
            return False

    def validate_timeframe(self, timeframe: str) -> bool:
        """
        Valida si un intervalo de tiempo es válido en el exchange.

        Args:
            timeframe (str): Intervalo de tiempo a validar.

        Returns:
            bool: True si es válido, False de lo contrario.
        """
        try:
            available_timeframes = self.get_timeframes()
            return timeframe in available_timeframes
        except Exception as e:
            logger.error(f"Error validando timeframe {timeframe}: {e}")
            return False

    def set_backtest_mode(self, enabled: bool = True):
        """
        Activa o desactiva el modo backtest.

        Args:
            enabled (bool): True para activar, False para desactivar.
        """
        try:
            self.is_backtest = enabled
            if enabled:
                logger.info("Modo backtest activado.")
                metrics.add_metric('backtest_mode', 'enabled')
            else:
                logger.info("Modo backtest desactivado.")
                metrics.add_metric('backtest_mode', 'disabled')
        except Exception as e:
            logger.error(f"Error configurando modo backtest: {e}")

    async def cleanup(self):
        """
        Limpia recursos y cierra conexiones.
        """
        try:
            await self.cache.clear()
            if self.exchange and hasattr(self.exchange, 'close'):
                await self.exchange.close()
            logger.info("Recursos liberados correctamente.")
        except Exception as e:
            logger.error(f"Error durante la limpieza: {e}")

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.cleanup()

    def _add_backtest_attributes(self, df: pd.DataFrame, symbol: str):
        """
        Añade atributos específicos para backtest al DataFrame.

        Args:
            df (pd.DataFrame): DataFrame con datos de mercado.
            symbol (str): Símbolo del par de mercado.
        """
        df.attrs['ticker'] = {
            'last': df['close'].iloc[-1] if not df.empty else None,
            'bid': df['close'].iloc[-1] if not df.empty else None,
            'ask': df['close'].iloc[-1] if not df.empty else None,
            'volume': df['volume'].iloc[-1] if not df.empty else None,
            'high': df['high'].iloc[-1] if not df.empty else None,
            'low': df['low'].iloc[-1] if not df.empty else None,
            'change': None
        }
        df.attrs['order_book'] = {'bids': [], 'asks': [], 'timestamp': None}
        df.attrs['symbols'] = [symbol]
        df.attrs['balance'] = self.simulated_balance

    async def _add_live_attributes(self, df: pd.DataFrame, symbol: str):
        """
        Añade atributos en tiempo real al DataFrame.

        Args:
            df (pd.DataFrame): DataFrame con datos de mercado.
            symbol (str): Símbolo del par de mercado.
        """
        df.attrs['ticker'] = await self.fetch_ticker(symbol)
        df.attrs['order_book'] = await self.fetch_order_book(symbol, limit=20)
        df.attrs['symbols'] = await self.get_symbols()
        df.attrs['balance'] = await self.fetch_balance()

    def _generate_simulated_data(self, start_date: str, end_date: str) -> pd.DataFrame:
        """
        Genera datos simulados para backtest cuando no hay datos reales disponibles.

        Args:
            start_date (str): Fecha de inicio en formato 'YYYY-MM-DD'.
            end_date (str): Fecha de fin en formato 'YYYY-MM-DD'.

        Returns:
            pd.DataFrame: DataFrame con datos simulados.
        """
        try:
            # Convertir fechas a datetime
            start = pd.to_datetime(start_date)
            end = pd.to_datetime(end_date)
            
            # Generar fechas para el rango
            date_range = pd.date_range(start=start, end=end, freq='1H')
            
            # Generar precios simulados
            initial_price = 100.0
            price_data = []
            current_price = initial_price
            
            for _ in range(len(date_range)):
                # Simular movimiento de precio
                change = np.random.normal(0, 0.002)  # 0.2% de volatilidad
                current_price *= (1 + change)
                
                # Generar OHLCV data
                high = current_price * (1 + abs(np.random.normal(0, 0.001)))
                low = current_price * (1 - abs(np.random.normal(0, 0.001)))
                open_price = current_price * (1 + np.random.normal(0, 0.0005))
                close = current_price
                volume = np.random.normal(1000, 200)
                
                price_data.append({
                    'open': open_price,
                    'high': high,
                    'low': low,
                    'close': close,
                    'volume': max(0, volume)
                })

            # Crear DataFrame
            df = pd.DataFrame(price_data, index=date_range)

            # Añadir indicadores técnicos utilizando la biblioteca ta
            df = self._add_technical_indicators(df, "1h")
            
            # Añadir atributos específicos para backtest
            self._add_backtest_attributes(df, "BTC/USDT")

            logger.info(f"Datos simulados generados desde {start_date} hasta {end_date}")
            return df

        except Exception as e:
            logger.error(f"Error generando datos simulados: {e}")
            return pd.DataFrame()
            
    async def get_current_price_data(self, symbol: str, timeframe: str = '1h') -> Dict[str, Any]:
        """
        Obtiene los datos de precio actuales para un símbolo específico.
        
        Args:
            symbol (str): Símbolo del par de mercado (e.g., 'BTC/USDT').
            timeframe (str): Intervalo de tiempo (e.g., '1h').
            
        Returns:
            Dict[str, Any]: Datos de precio y otros atributos relevantes.
        """
        from datetime import datetime, timedelta
        
        try:
            # Si estamos en modo backtest, usar datos simulados
            if self.is_backtest:
                # Obtener la última vela de los datos históricos (si existen)
                cache_key = f"latest_price_{symbol}_{timeframe}"
                cached_data = await self.cache.get(cache_key)
                
                if cached_data is not None:
                    logger.debug(f"Datos de precio obtenidos del caché para {symbol}")
                    return cached_data
                
                # Si no hay datos en caché, generar datos simulados para las últimas 24 horas
                end_date = datetime.now()
                start_date = end_date - timedelta(days=1)
                
                df = self._generate_simulated_data(
                    start_date.strftime('%Y-%m-%d'),
                    end_date.strftime('%Y-%m-%d')
                )
                
                if df.empty:
                    logger.warning(f"No se pudieron generar datos simulados para {symbol}")
                    return {
                        'symbol': symbol,
                        'timestamp': datetime.now(),
                        'price': 0,
                        'volume': 0,
                        'indicators': {}
                    }
                
                # Obtener la última fila
                last_row = df.iloc[-1]
                
                # Crear resultado
                result = {
                    'symbol': symbol,
                    'timestamp': last_row.name,
                    'price': last_row['close'],
                    'open': last_row['open'],
                    'high': last_row['high'],
                    'low': last_row['low'],
                    'volume': last_row['volume'],
                    'indicators': {}
                }
                
                # Añadir indicadores disponibles
                indicators = {}
                for col in df.columns:
                    if col not in ['open', 'high', 'low', 'close', 'volume']:
                        indicators[col] = last_row[col]
                
                result['indicators'] = indicators
                
                # Guardar en caché por un tiempo corto
                await self.cache.set(cache_key, result)
                
                return result
            
            # Modo normal (no backtest)
            # Obtener el ticker actual
            ticker = await self.fetch_ticker(symbol)
            
            # Obtener la última vela OHLCV
            df = await self.fetch_ohlcv(symbol, timeframe, limit=1)
            
            if df.empty:
                logger.warning(f"No se obtuvieron datos OHLCV recientes para {symbol}")
                return {
                    'symbol': symbol,
                    'timestamp': datetime.now(),
                    'price': ticker.get('last', 0),
                    'volume': ticker.get('volume', 0),
                    'indicators': {}
                }
            
            # Obtener la última fila
            last_row = df.iloc[-1]
            
            # Crear resultado
            result = {
                'symbol': symbol,
                'timestamp': last_row.name,
                'price': ticker.get('last', last_row['close']),
                'open': last_row['open'],
                'high': last_row['high'],
                'low': last_row['low'],
                'volume': last_row['volume'],
                'indicators': {}
            }
            
            # Añadir indicadores disponibles
            indicators = {}
            for col in df.columns:
                if col not in ['open', 'high', 'low', 'close', 'volume']:
                    indicators[col] = last_row[col]
            
            result['indicators'] = indicators
            
            return result
            
        except Exception as e:
            logger.error(f"Error obteniendo datos de precio actuales: {e}")
            return {
                'symbol': symbol,
                'timestamp': datetime.now(),
                'price': 0,
                'volume': 0,
                'indicators': {}
            }
