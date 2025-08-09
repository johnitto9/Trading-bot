"""
Módulo para gestión de datos de mercado en tiempo real.
"""

import asyncio
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable, Set, Tuple, Union
import json
import pandas as pd
import numpy as np
from collections import deque

from core.exchange.adapters.base_adapter import BaseAdapter
from core.exchange.adapters.binance_adapter import BinanceAdapter
from core.analysis.market_data.data_storage import MarketDataStorage
from core.analysis.technical.indicators import TechnicalIndicators

logger = logging.getLogger(__name__)

class RealTimeDataPipeline:
    """
    Pipeline para procesamiento de datos de mercado en tiempo real.
    
    Gestiona la suscripción a feeds, actualización de datos, y cálculo de indicadores
    en tiempo real.
    """
    
    def __init__(self, exchange_adapter: BaseAdapter, data_storage: MarketDataStorage):
        """
        Inicializa el pipeline de datos en tiempo real.
        
        Args:
            exchange_adapter: Adaptador del exchange.
            data_storage: Almacenamiento de datos históricos.
        """
        self.exchange_adapter = exchange_adapter
        self.data_storage = data_storage
        self.indicators = TechnicalIndicators()
        
        # Estado de websockets y datos en tiempo real
        self.active_subscriptions: Dict[str, Dict[str, Any]] = {}
        self.real_time_data: Dict[str, Dict[str, Dict[str, Any]]] = {}
        self.candle_buffers: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
        
        # Para actualización de datos
        self.last_update_time: Dict[str, Dict[str, int]] = {}
        self.update_interval = 30  # segundos
        
        # Para callbacks de actualización
        self.update_callbacks: Dict[str, Dict[str, List[Callable[[Dict[str, Any]], None]]]] = {}
        
        # Tarea de actualización programada
        self.update_task: Optional[asyncio.Task] = None
        self.running = False
        
        # Historial de latencia
        self.latency_history: Dict[str, Dict[str, deque]] = {}
        self.max_latency_history = 100
        
        # Canales soportados
        self.supported_channels = ["ticker", "kline", "trade", "depth"]
        
        logger.info("Pipeline de datos en tiempo real inicializado")
    
    async def start(self):
        """Inicia el pipeline de datos en tiempo real."""
        if self.running:
            logger.warning("El pipeline ya está en ejecución")
            return
        
        self.running = True
        self.update_task = asyncio.create_task(self._scheduled_updates())
        logger.info("Pipeline de datos en tiempo real iniciado")
    
    async def stop(self):
        """Detiene el pipeline de datos en tiempo real."""
        if not self.running:
            return
        
        self.running = False
        
        # Detener tarea de actualización
        if self.update_task:
            self.update_task.cancel()
            try:
                await self.update_task
            except asyncio.CancelledError:
                pass
        
        # Detener suscripciones activas
        for symbol in list(self.active_subscriptions.keys()):
            for timeframe in list(self.active_subscriptions[symbol].keys()):
                await self._unsubscribe(symbol, timeframe)
        
        logger.info("Pipeline de datos en tiempo real detenido")
    
    async def subscribe(
        self, 
        symbol: str, 
        timeframe: str, 
        callback: Optional[Callable[[Dict[str, Any]], None]] = None
    ) -> bool:
        """
        Suscribe a datos de mercado en tiempo real.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            callback: Función a llamar cuando hay actualizaciones.
            
        Returns:
            bool: True si la suscripción fue exitosa.
        """
        try:
            # Normalizar símbolo y timeframe
            symbol = symbol.upper()
            
            # Verificar si ya hay una suscripción activa
            if (
                symbol in self.active_subscriptions and 
                timeframe in self.active_subscriptions[symbol] and
                self.active_subscriptions[symbol][timeframe]["active"]
            ):
                logger.info(f"Ya existe una suscripción activa para {symbol}_{timeframe}")
                
                # Registrar callback adicional si se proporciona
                if callback:
                    if symbol not in self.update_callbacks:
                        self.update_callbacks[symbol] = {}
                    if timeframe not in self.update_callbacks[symbol]:
                        self.update_callbacks[symbol][timeframe] = []
                    
                    if callback not in self.update_callbacks[symbol][timeframe]:
                        self.update_callbacks[symbol][timeframe].append(callback)
                
                return True
            
            # Inicializar estructuras de datos si es necesario
            if symbol not in self.active_subscriptions:
                self.active_subscriptions[symbol] = {}
            
            if symbol not in self.real_time_data:
                self.real_time_data[symbol] = {}
            
            if symbol not in self.candle_buffers:
                self.candle_buffers[symbol] = {}
            
            if symbol not in self.last_update_time:
                self.last_update_time[symbol] = {}
            
            if symbol not in self.update_callbacks:
                self.update_callbacks[symbol] = {}
            
            if symbol not in self.latency_history:
                self.latency_history[symbol] = {}
            
            # Determinar canales según el timeframe
            streams = self._get_streams_for_timeframe(timeframe)
            
            # Conectar WebSocket si es un adaptador compatible
            websocket_connected = False
            if isinstance(self.exchange_adapter, BinanceAdapter):
                # Definir callback para WebSocket
                async def ws_callback(data):
                    await self._process_websocket_data(symbol, timeframe, data)
                
                # Suscribir a WebSocket
                try:
                    await self.exchange_adapter.subscribe_to_market_data(symbol, streams, ws_callback)
                    websocket_connected = True
                except Exception as e:
                    logger.error(f"Error al suscribir WebSocket para {symbol}_{timeframe}: {e}")
            
            # Registrar suscripción
            self.active_subscriptions[symbol][timeframe] = {
                "active": True,
                "websocket": websocket_connected,
                "streams": streams,
                "start_time": time.time(),
                "last_data": None
            }
            
            # Inicializar buffer para velas
            self.candle_buffers[symbol][timeframe] = []
            
            # Inicializar historial de latencia
            self.latency_history[symbol][timeframe] = deque(maxlen=self.max_latency_history)
            
            # Registrar callback si se proporciona
            if callback:
                if timeframe not in self.update_callbacks[symbol]:
                    self.update_callbacks[symbol][timeframe] = []
                
                self.update_callbacks[symbol][timeframe].append(callback)
            
            # Cargar datos históricos iniciales
            await self._load_initial_data(symbol, timeframe)
            
            logger.info(f"Suscripción iniciada para {symbol}_{timeframe}")
            return True
        
        except Exception as e:
            logger.error(f"Error al suscribir a {symbol}_{timeframe}: {e}")
            return False
    
    async def unsubscribe(self, symbol: str, timeframe: str) -> bool:
        """
        Cancela la suscripción a datos de mercado en tiempo real.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            
        Returns:
            bool: True si la cancelación fue exitosa.
        """
        return await self._unsubscribe(symbol, timeframe)
    
    async def _unsubscribe(self, symbol: str, timeframe: str) -> bool:
        """
        Implementación interna de cancelación de suscripción.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            
        Returns:
            bool: True si la cancelación fue exitosa.
        """
        try:
            # Normalizar símbolo
            symbol = symbol.upper()
            
            # Verificar si hay una suscripción activa
            if (
                symbol not in self.active_subscriptions or
                timeframe not in self.active_subscriptions[symbol] or
                not self.active_subscriptions[symbol][timeframe]["active"]
            ):
                logger.warning(f"No hay suscripción activa para {symbol}_{timeframe}")
                return False
            
            # Marcar como inactiva
            self.active_subscriptions[symbol][timeframe]["active"] = False
            
            # Limpiar callbacks
            if symbol in self.update_callbacks and timeframe in self.update_callbacks[symbol]:
                self.update_callbacks[symbol][timeframe] = []
            
            # Limpiar datos en tiempo real si no hay más suscripciones para el símbolo
            active_for_symbol = False
            if symbol in self.active_subscriptions:
                for tf, sub in self.active_subscriptions[symbol].items():
                    if sub["active"]:
                        active_for_symbol = True
                        break
            
            if not active_for_symbol:
                # Cerrar WebSocket para este símbolo
                # Nota: La implementación actual de BinanceAdapter no permite cerrar
                # WebSockets específicos, pero se debería implementar en el futuro
                
                # Limpiar datos
                if symbol in self.real_time_data:
                    self.real_time_data[symbol] = {}
                
                if symbol in self.candle_buffers:
                    self.candle_buffers[symbol] = {}
                
                if symbol in self.last_update_time:
                    self.last_update_time[symbol] = {}
            
            logger.info(f"Suscripción cancelada para {symbol}_{timeframe}")
            return True
        
        except Exception as e:
            logger.error(f"Error al cancelar suscripción a {symbol}_{timeframe}: {e}")
            return False
    
    def get_latest_data(self, symbol: str, timeframe: str) -> Dict[str, Any]:
        """
        Obtiene los datos más recientes para un símbolo y timeframe.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            
        Returns:
            Dict[str, Any]: Datos más recientes.
        """
        # Normalizar símbolo
        symbol = symbol.upper()
        
        # Verificar si hay datos disponibles
        if (
            symbol not in self.real_time_data or
            timeframe not in self.real_time_data[symbol]
        ):
            return {"error": f"No hay datos en tiempo real para {symbol}_{timeframe}"}
        
        return self.real_time_data[symbol][timeframe]
    
    def get_latest_candle(self, symbol: str, timeframe: str) -> Optional[Dict[str, Any]]:
        """
        Obtiene la vela más reciente para un símbolo y timeframe.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            
        Returns:
            Optional[Dict[str, Any]]: Vela más reciente.
        """
        # Normalizar símbolo
        symbol = symbol.upper()
        
        # Verificar si hay datos disponibles
        if (
            symbol not in self.candle_buffers or
            timeframe not in self.candle_buffers[symbol] or
            not self.candle_buffers[symbol][timeframe]
        ):
            return None
        
        return self.candle_buffers[symbol][timeframe][-1]
    
    def get_subscription_status(self, symbol: str = None) -> Dict[str, Any]:
        """
        Obtiene el estado de las suscripciones activas.
        
        Args:
            symbol: Símbolo específico (opcional).
            
        Returns:
            Dict[str, Any]: Estado de las suscripciones.
        """
        result = {}
        
        # Normalizar símbolo si se proporciona
        if symbol:
            symbol = symbol.upper()
        
        # Filtrar por símbolo si se proporciona
        if symbol and symbol in self.active_subscriptions:
            symbols_to_check = [symbol]
        else:
            symbols_to_check = list(self.active_subscriptions.keys())
        
        for sym in symbols_to_check:
            result[sym] = {}
            
            for tf, sub in self.active_subscriptions[sym].items():
                if sub["active"]:
                    # Calcular latencia promedio
                    avg_latency = 0
                    if sym in self.latency_history and tf in self.latency_history[sym] and self.latency_history[sym][tf]:
                        avg_latency = sum(self.latency_history[sym][tf]) / len(self.latency_history[sym][tf])
                    
                    result[sym][tf] = {
                        "active": True,
                        "websocket": sub["websocket"],
                        "streams": sub["streams"],
                        "uptime": time.time() - sub["start_time"],
                        "avg_latency_ms": avg_latency,
                        "callbacks": len(self.update_callbacks.get(sym, {}).get(tf, []))
                    }
        
        return result
    
    async def _process_websocket_data(self, symbol: str, timeframe: str, data: Dict[str, Any]):
        """
        Procesa datos recibidos a través de WebSocket.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            data: Datos recibidos.
        """
        try:
            # Registrar tiempo de recepción para latencia
            receive_time = time.time()
            
            # Identificar tipo de evento
            event_type = None
            if "e" in data:  # Formato de Binance
                event_type = data["e"]
            elif "type" in data:
                event_type = data["type"]
            elif "stream" in data:
                # Extraer tipo de stream de Binance
                event_type = data["stream"].split("@")[1].split("_")[0]
            
            if not event_type:
                logger.warning(f"Tipo de evento no identificado en datos WebSocket para {symbol}_{timeframe}")
                return
            
            # Procesar según tipo de evento
            if event_type == "kline" or "kline" in event_type:
                await self._process_kline_data(symbol, timeframe, data, receive_time)
            elif event_type == "ticker" or event_type == "24hrTicker":
                await self._process_ticker_data(symbol, timeframe, data, receive_time)
            elif event_type == "trade":
                await self._process_trade_data(symbol, timeframe, data, receive_time)
            elif event_type == "depth" or event_type == "depthUpdate":
                await self._process_depth_data(symbol, timeframe, data, receive_time)
            else:
                logger.debug(f"Tipo de evento no procesado: {event_type} para {symbol}_{timeframe}")
        
        except Exception as e:
            logger.error(f"Error procesando datos WebSocket para {symbol}_{timeframe}: {e}")
    
    async def _process_kline_data(self, symbol: str, timeframe: str, data: Dict[str, Any], receive_time: float):
        """
        Procesa datos de velas recibidos por WebSocket.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            data: Datos de la vela.
            receive_time: Tiempo de recepción.
        """
        try:
            # Extraer datos de la vela según formato de Binance
            kline_data = None
            if "k" in data:  # Formato común de Binance
                kline = data["k"]
                kline_data = {
                    "timestamp": kline["t"],
                    "open": float(kline["o"]),
                    "high": float(kline["h"]),
                    "low": float(kline["l"]),
                    "close": float(kline["c"]),
                    "volume": float(kline["v"]),
                    "is_closed": kline["x"],
                    "interval": kline["i"]
                }
            elif "stream" in data and "data" in data:  # Otro formato de Binance
                kline = data["data"]["k"]
                kline_data = {
                    "timestamp": kline["t"],
                    "open": float(kline["o"]),
                    "high": float(kline["h"]),
                    "low": float(kline["l"]),
                    "close": float(kline["c"]),
                    "volume": float(kline["v"]),
                    "is_closed": kline["x"],
                    "interval": kline["i"]
                }
            
            if not kline_data:
                logger.warning(f"Formato de datos de vela no reconocido para {symbol}_{timeframe}")
                return
            
            # Verificar si el intervalo coincide con el timeframe
            ws_interval = kline_data["interval"]
            if not self._intervals_compatible(ws_interval, timeframe):
                return
            
            # Calcular y registrar latencia
            event_time = kline_data["timestamp"] / 1000  # convertir a segundos
            latency = (receive_time - event_time) * 1000  # convertir a milisegundos
            if latency > 0:  # Solo registrar latencia positiva
                self.latency_history[symbol][timeframe].append(latency)
            
            # Actualizar datos en tiempo real
            if symbol not in self.real_time_data:
                self.real_time_data[symbol] = {}
            if timeframe not in self.real_time_data[symbol]:
                self.real_time_data[symbol][timeframe] = {}
            
            # Almacenar en buffer de velas
            if kline_data["is_closed"]:
                # Vela cerrada, agregar al buffer
                self.candle_buffers[symbol][timeframe].append(kline_data)
                
                # Limitar tamaño del buffer
                max_buffer = 1000
                if len(self.candle_buffers[symbol][timeframe]) > max_buffer:
                    self.candle_buffers[symbol][timeframe] = self.candle_buffers[symbol][timeframe][-max_buffer:]
                
                # Almacenar en storage permanente si está configurado
                if kline_data["interval"] == timeframe.lower():
                    candle_list = [[
                        kline_data["timestamp"],
                        kline_data["open"],
                        kline_data["high"],
                        kline_data["low"],
                        kline_data["close"],
                        kline_data["volume"]
                    ]]
                    await asyncio.to_thread(
                        self.data_storage.store_ohlcv_data,
                        symbol,
                        timeframe,
                        candle_list
                    )
            else:
                # Actualizar última vela en el buffer
                if self.candle_buffers[symbol][timeframe]:
                    last_candle = self.candle_buffers[symbol][timeframe][-1]
                    if last_candle["timestamp"] == kline_data["timestamp"]:
                        # Actualizar vela en curso
                        self.candle_buffers[symbol][timeframe][-1] = kline_data
                    else:
                        # Agregar nueva vela en curso
                        self.candle_buffers[symbol][timeframe].append(kline_data)
                else:
                    # Primera vela
                    self.candle_buffers[symbol][timeframe].append(kline_data)
            
            # Actualizar datos en tiempo real
            self.real_time_data[symbol][timeframe]["ohlcv"] = kline_data
            self.real_time_data[symbol][timeframe]["last_update"] = receive_time
            self.last_update_time[symbol][timeframe] = int(receive_time * 1000)
            
            # Calcular indicadores técnicos para vela en tiempo real
            if len(self.candle_buffers[symbol][timeframe]) > 50:  # Suficientes datos para calcular indicadores
                candles_df = pd.DataFrame(self.candle_buffers[symbol][timeframe])
                
                # Crear DataFrame en formato correcto para indicadores
                df = pd.DataFrame({
                    "timestamp": candles_df["timestamp"],
                    "open": candles_df["open"],
                    "high": candles_df["high"],
                    "low": candles_df["low"],
                    "close": candles_df["close"],
                    "volume": candles_df["volume"]
                })
                
                # Calcular indicadores básicos
                indicators = {}
                try:
                    indicators["rsi"] = self.indicators.rsi(df["close"], 14)
                    ema_20 = self.indicators.ema(df["close"], 20)
                    ema_50 = self.indicators.ema(df["close"], 50)
                    indicators["ema_20"] = ema_20
                    indicators["ema_50"] = ema_50
                    indicators["macd"], indicators["macd_signal"], indicators["macd_hist"] = self.indicators.macd(df["close"])
                    indicators["bb_upper"], indicators["bb_middle"], indicators["bb_lower"] = self.indicators.bollinger_bands(df["close"])
                    indicators["atr"] = self.indicators.atr(df)
                    
                    # Almacenar últimos valores de indicadores
                    latest_indicators = {}
                    for name, values in indicators.items():
                        if not values.empty:
                            latest_indicators[name] = values.iloc[-1]
                    
                    self.real_time_data[symbol][timeframe]["indicators"] = latest_indicators
                except Exception as e:
                    logger.error(f"Error calculando indicadores en tiempo real para {symbol}_{timeframe}: {e}")
            
            # Notificar a los callbacks registrados
            if (
                symbol in self.update_callbacks and 
                timeframe in self.update_callbacks[symbol] and
                self.update_callbacks[symbol][timeframe]
            ):
                update_data = {
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "type": "kline",
                    "data": kline_data,
                    "indicators": self.real_time_data[symbol][timeframe].get("indicators", {}),
                    "timestamp": receive_time
                }
                
                for callback in self.update_callbacks[symbol][timeframe]:
                    try:
                        callback(update_data)
                    except Exception as e:
                        logger.error(f"Error en callback para {symbol}_{timeframe}: {e}")
        
        except Exception as e:
            logger.error(f"Error procesando datos de vela para {symbol}_{timeframe}: {e}")
    
    async def _process_ticker_data(self, symbol: str, timeframe: str, data: Dict[str, Any], receive_time: float):
        """
        Procesa datos de ticker recibidos por WebSocket.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            data: Datos del ticker.
            receive_time: Tiempo de recepción.
        """
        try:
            # Extraer datos del ticker según formato de Binance
            ticker_data = None
            if "e" in data and data["e"] == "24hrTicker":  # Formato común de Binance
                ticker_data = {
                    "timestamp": data.get("E", int(receive_time * 1000)),
                    "symbol": data.get("s", symbol),
                    "price_change": float(data.get("p", 0)),
                    "price_change_percent": float(data.get("P", 0)),
                    "weighted_avg_price": float(data.get("w", 0)),
                    "prev_close_price": float(data.get("x", 0)),
                    "last_price": float(data.get("c", 0)),
                    "last_qty": float(data.get("Q", 0)),
                    "bid_price": float(data.get("b", 0)),
                    "bid_qty": float(data.get("B", 0)),
                    "ask_price": float(data.get("a", 0)),
                    "ask_qty": float(data.get("A", 0)),
                    "open_price": float(data.get("o", 0)),
                    "high_price": float(data.get("h", 0)),
                    "low_price": float(data.get("l", 0)),
                    "volume": float(data.get("v", 0)),
                    "quote_volume": float(data.get("q", 0)),
                    "open_time": data.get("O", 0),
                    "close_time": data.get("C", 0),
                    "first_id": data.get("F", 0),
                    "last_id": data.get("L", 0),
                    "count": data.get("n", 0)
                }
            elif "stream" in data and "data" in data:  # Otro formato de Binance
                d = data["data"]
                ticker_data = {
                    "timestamp": d.get("E", int(receive_time * 1000)),
                    "symbol": d.get("s", symbol),
                    "price_change": float(d.get("p", 0)),
                    "price_change_percent": float(d.get("P", 0)),
                    "last_price": float(d.get("c", 0)),
                    "open_price": float(d.get("o", 0)),
                    "high_price": float(d.get("h", 0)),
                    "low_price": float(d.get("l", 0)),
                    "volume": float(d.get("v", 0)),
                    "quote_volume": float(d.get("q", 0))
                }
            
            if not ticker_data:
                logger.warning(f"Formato de datos de ticker no reconocido para {symbol}_{timeframe}")
                return
            
            # Calcular y registrar latencia
            event_time = ticker_data["timestamp"] / 1000  # convertir a segundos
            latency = (receive_time - event_time) * 1000  # convertir a milisegundos
            if latency > 0:  # Solo registrar latencia positiva
                self.latency_history[symbol][timeframe].append(latency)
            
            # Actualizar datos en tiempo real
            if symbol not in self.real_time_data:
                self.real_time_data[symbol] = {}
            if timeframe not in self.real_time_data[symbol]:
                self.real_time_data[symbol][timeframe] = {}
            
            self.real_time_data[symbol][timeframe]["ticker"] = ticker_data
            self.real_time_data[symbol][timeframe]["last_update"] = receive_time
            self.last_update_time[symbol][timeframe] = int(receive_time * 1000)
            
            # Notificar a los callbacks registrados
            if (
                symbol in self.update_callbacks and 
                timeframe in self.update_callbacks[symbol] and
                self.update_callbacks[symbol][timeframe]
            ):
                update_data = {
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "type": "ticker",
                    "data": ticker_data,
                    "timestamp": receive_time
                }
                
                for callback in self.update_callbacks[symbol][timeframe]:
                    try:
                        callback(update_data)
                    except Exception as e:
                        logger.error(f"Error en callback para {symbol}_{timeframe}: {e}")
        
        except Exception as e:
            logger.error(f"Error procesando datos de ticker para {symbol}_{timeframe}: {e}")
    
    async def _process_trade_data(self, symbol: str, timeframe: str, data: Dict[str, Any], receive_time: float):
        """
        Procesa datos de trades recibidos por WebSocket.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            data: Datos del trade.
            receive_time: Tiempo de recepción.
        """
        try:
            # Extraer datos del trade según formato de Binance
            trade_data = None
            if "e" in data and data["e"] == "trade":  # Formato común de Binance
                trade_data = {
                    "timestamp": data.get("E", int(receive_time * 1000)),
                    "symbol": data.get("s", symbol),
                    "trade_id": data.get("t", 0),
                    "price": float(data.get("p", 0)),
                    "quantity": float(data.get("q", 0)),
                    "buyer_order_id": data.get("b", 0),
                    "seller_order_id": data.get("a", 0),
                    "trade_time": data.get("T", 0),
                    "is_buyer_maker": data.get("m", False),
                    "is_best_match": data.get("M", True)
                }
            elif "stream" in data and "data" in data:  # Otro formato de Binance
                d = data["data"]
                trade_data = {
                    "timestamp": d.get("E", int(receive_time * 1000)),
                    "symbol": d.get("s", symbol),
                    "trade_id": d.get("t", 0),
                    "price": float(d.get("p", 0)),
                    "quantity": float(d.get("q", 0)),
                    "is_buyer_maker": d.get("m", False)
                }
            
            if not trade_data:
                logger.warning(f"Formato de datos de trade no reconocido para {symbol}_{timeframe}")
                return
            
            # Calcular y registrar latencia
            event_time = trade_data["timestamp"] / 1000  # convertir a segundos
            latency = (receive_time - event_time) * 1000  # convertir a milisegundos
            if latency > 0:  # Solo registrar latencia positiva
                self.latency_history[symbol][timeframe].append(latency)
            
            # Actualizar datos en tiempo real
            if symbol not in self.real_time_data:
                self.real_time_data[symbol] = {}
            if timeframe not in self.real_time_data[symbol]:
                self.real_time_data[symbol][timeframe] = {}
            
            # Mantener una lista de los últimos trades
            if "trades" not in self.real_time_data[symbol][timeframe]:
                self.real_time_data[symbol][timeframe]["trades"] = []
            
            # Agregar el nuevo trade y limitar la lista a los 100 más recientes
            self.real_time_data[symbol][timeframe]["trades"].append(trade_data)
            self.real_time_data[symbol][timeframe]["trades"] = self.real_time_data[symbol][timeframe]["trades"][-100:]
            
            self.real_time_data[symbol][timeframe]["last_trade"] = trade_data
            self.real_time_data[symbol][timeframe]["last_update"] = receive_time
            self.last_update_time[symbol][timeframe] = int(receive_time * 1000)
            
            # Notificar a los callbacks registrados
            if (
                symbol in self.update_callbacks and 
                timeframe in self.update_callbacks[symbol] and
                self.update_callbacks[symbol][timeframe]
            ):
                update_data = {
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "type": "trade",
                    "data": trade_data,
                    "timestamp": receive_time
                }
                
                for callback in self.update_callbacks[symbol][timeframe]:
                    try:
                        callback(update_data)
                    except Exception as e:
                        logger.error(f"Error en callback para {symbol}_{timeframe}: {e}")
        
        except Exception as e:
            logger.error(f"Error procesando datos de trade para {symbol}_{timeframe}: {e}")
    
    async def _process_depth_data(self, symbol: str, timeframe: str, data: Dict[str, Any], receive_time: float):
        """
        Procesa datos de profundidad (orderbook) recibidos por WebSocket.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            data: Datos de profundidad.
            receive_time: Tiempo de recepción.
        """
        try:
            # Extraer datos de profundidad según formato de Binance
            depth_data = None
            if "e" in data and data["e"] == "depthUpdate":  # Formato común de Binance
                depth_data = {
                    "timestamp": data.get("E", int(receive_time * 1000)),
                    "symbol": data.get("s", symbol),
                    "first_update_id": data.get("U", 0),
                    "final_update_id": data.get("u", 0),
                    "bids": [[float(price), float(qty)] for price, qty in data.get("b", [])],
                    "asks": [[float(price), float(qty)] for price, qty in data.get("a", [])]
                }
            elif "stream" in data and "data" in data:  # Otro formato de Binance
                d = data["data"]
                depth_data = {
                    "timestamp": d.get("E", int(receive_time * 1000)),
                    "symbol": d.get("s", symbol),
                    "first_update_id": d.get("U", 0),
                    "final_update_id": d.get("u", 0),
                    "bids": [[float(price), float(qty)] for price, qty in d.get("b", [])],
                    "asks": [[float(price), float(qty)] for price, qty in d.get("a", [])]
                }
            
            if not depth_data:
                logger.warning(f"Formato de datos de profundidad no reconocido para {symbol}_{timeframe}")
                return
            
            # Calcular y registrar latencia
            event_time = depth_data["timestamp"] / 1000  # convertir a segundos
            latency = (receive_time - event_time) * 1000  # convertir a milisegundos
            if latency > 0:  # Solo registrar latencia positiva
                self.latency_history[symbol][timeframe].append(latency)
            
            # Actualizar datos en tiempo real
            if symbol not in self.real_time_data:
                self.real_time_data[symbol] = {}
            if timeframe not in self.real_time_data[symbol]:
                self.real_time_data[symbol][timeframe] = {}
            
            # Actualizar o inicializar orderbook
            if "orderbook" not in self.real_time_data[symbol][timeframe]:
                self.real_time_data[symbol][timeframe]["orderbook"] = {
                    "bids": {},
                    "asks": {},
                    "last_update_id": 0
                }
            
            # Verificar si es un snapshot o actualización
            orderbook = self.real_time_data[symbol][timeframe]["orderbook"]
            
            # Actualizar orderbook con nuevos datos
            for bid in depth_data["bids"]:
                price, qty = bid
                if float(qty) == 0:
                    if price in orderbook["bids"]:
                        del orderbook["bids"][price]
                else:
                    orderbook["bids"][price] = qty
            
            for ask in depth_data["asks"]:
                price, qty = ask
                if float(qty) == 0:
                    if price in orderbook["asks"]:
                        del orderbook["asks"][price]
                else:
                    orderbook["asks"][price] = qty
            
            # Actualizar ID de última actualización
            orderbook["last_update_id"] = depth_data["final_update_id"]
            
            # Ordenar bids y asks
            sorted_bids = sorted(orderbook["bids"].items(), key=lambda x: float(x[0]), reverse=True)
            sorted_asks = sorted(orderbook["asks"].items(), key=lambda x: float(x[0]))
            
            # Limitar a los N mejores niveles
            max_levels = 20
            orderbook["top_bids"] = sorted_bids[:max_levels]
            orderbook["top_asks"] = sorted_asks[:max_levels]
            
            # Calcular spread
            if sorted_bids and sorted_asks:
                best_bid = float(sorted_bids[0][0])
                best_ask = float(sorted_asks[0][0])
                orderbook["spread"] = best_ask - best_bid
                orderbook["spread_percent"] = (best_ask - best_bid) / best_bid * 100
            
            self.real_time_data[symbol][timeframe]["last_update"] = receive_time
            self.last_update_time[symbol][timeframe] = int(receive_time * 1000)
            
            # Notificar a los callbacks registrados
            if (
                symbol in self.update_callbacks and 
                timeframe in self.update_callbacks[symbol] and
                self.update_callbacks[symbol][timeframe]
            ):
                update_data = {
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "type": "depth",
                    "data": {
                        "timestamp": depth_data["timestamp"],
                        "top_bids": orderbook["top_bids"],
                        "top_asks": orderbook["top_asks"],
                        "spread": orderbook.get("spread", 0),
                        "spread_percent": orderbook.get("spread_percent", 0)
                    },
                    "timestamp": receive_time
                }
                
                for callback in self.update_callbacks[symbol][timeframe]:
                    try:
                        callback(update_data)
                    except Exception as e:
                        logger.error(f"Error en callback para {symbol}_{timeframe}: {e}")
        
        except Exception as e:
            logger.error(f"Error procesando datos de profundidad para {symbol}_{timeframe}: {e}")
    
    async def _load_initial_data(self, symbol: str, timeframe: str):
        """
        Carga datos históricos iniciales para un símbolo y timeframe.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
        """
        try:
            # Obtener último timestamp almacenado
            last_timestamp = self.data_storage.get_last_timestamp(symbol, timeframe)
            
            # Si no hay datos previos, cargar un histórico más amplio
            limit = 1000
            if not last_timestamp:
                # Sin datos previos, cargar histórico completo
                if isinstance(self.exchange_adapter, BinanceAdapter):
                    try:
                        end_time = int(time.time() * 1000)
                        start_time = end_time - (self._get_timeframe_milliseconds(timeframe) * limit)
                        
                        historical_data = await self.exchange_adapter.get_historical_klines(
                            symbol=symbol,
                            interval=timeframe.lower(),
                            start_time=start_time,
                            end_time=end_time,
                            limit=limit
                        )
                        
                        if historical_data:
                            # Almacenar datos históricos
                            await asyncio.to_thread(
                                self.data_storage.store_ohlcv_data,
                                symbol,
                                timeframe,
                                historical_data
                            )
                            
                            # Actualizar buffer de velas
                            for kline in historical_data:
                                candle_data = {
                                    "timestamp": kline[0],
                                    "open": float(kline[1]),
                                    "high": float(kline[2]),
                                    "low": float(kline[3]),
                                    "close": float(kline[4]),
                                    "volume": float(kline[5]),
                                    "is_closed": True,
                                    "interval": timeframe.lower()
                                }
                                self.candle_buffers[symbol][timeframe].append(candle_data)
                            
                            logger.info(f"Cargados {len(historical_data)} datos históricos para {symbol}_{timeframe}")
                        else:
                            logger.warning(f"No se pudieron obtener datos históricos para {symbol}_{timeframe}")
                    
                    except Exception as e:
                        logger.error(f"Error cargando datos históricos para {symbol}_{timeframe}: {e}")
            
            else:
                # Hay datos previos, cargar desde el último timestamp
                current_time = int(time.time() * 1000)
                if current_time - last_timestamp > self._get_timeframe_milliseconds(timeframe) * 2:
                    # Hay un gap, cargar datos faltantes
                    try:
                        if isinstance(self.exchange_adapter, BinanceAdapter):
                            historical_data = await self.exchange_adapter.get_historical_klines(
                                symbol=symbol,
                                interval=timeframe.lower(),
                                start_time=last_timestamp + 1,
                                end_time=current_time,
                                limit=limit
                            )
                            
                            if historical_data:
                                # Almacenar datos históricos
                                await asyncio.to_thread(
                                    self.data_storage.store_ohlcv_data,
                                    symbol,
                                    timeframe,
                                    historical_data
                                )
                                
                                logger.info(f"Actualizados {len(historical_data)} datos históricos para {symbol}_{timeframe}")
                            else:
                                logger.warning(f"No se pudieron obtener datos históricos recientes para {symbol}_{timeframe}")
                    
                    except Exception as e:
                        logger.error(f"Error actualizando datos históricos para {symbol}_{timeframe}: {e}")
                
                # Cargar datos almacenados para buffer
                try:
                    # Obtener últimas N velas para buffer
                    df = await asyncio.to_thread(
                        self.data_storage.get_ohlcv_data,
                        symbol,
                        timeframe,
                        limit=500  # Cargar suficientes velas para cálculos técnicos
                    )
                    
                    if not df.empty:
                        # Actualizar buffer de velas
                        for _, row in df.iterrows():
                            candle_data = {
                                "timestamp": row["timestamp"],
                                "open": float(row["open"]),
                                "high": float(row["high"]),
                                "low": float(row["low"]),
                                "close": float(row["close"]),
                                "volume": float(row["volume"]),
                                "is_closed": True,
                                "interval": timeframe.lower()
                            }
                            self.candle_buffers[symbol][timeframe].append(candle_data)
                        
                        logger.info(f"Cargadas {len(df)} velas históricas en buffer para {symbol}_{timeframe}")
                    else:
                        logger.warning(f"No se pudieron cargar velas históricas para {symbol}_{timeframe}")
                
                except Exception as e:
                    logger.error(f"Error cargando velas históricas para {symbol}_{timeframe}: {e}")
        
        except Exception as e:
            logger.error(f"Error en carga inicial de datos para {symbol}_{timeframe}: {e}")
    
    async def _scheduled_updates(self):
        """Realiza actualizaciones programadas de datos."""
        try:
            while self.running:
                try:
                    current_time = time.time()
                    
                    # Verificar cada suscripción activa
                    for symbol in list(self.active_subscriptions.keys()):
                        for timeframe in list(self.active_subscriptions[symbol].keys()):
                            sub = self.active_subscriptions[symbol][timeframe]
                            
                            if not sub["active"]:
                                continue
                            
                            # Verificar si es necesario actualizar
                            last_update = self.last_update_time.get(symbol, {}).get(timeframe, 0) / 1000  # convertir a segundos
                            if current_time - last_update > self.update_interval:
                                # Intento de actualización manual
                                await self._update_data(symbol, timeframe)
                    
                    # Esperar para la siguiente actualización
                    await asyncio.sleep(15)  # Verificar cada 15 segundos
                
                except asyncio.CancelledError:
                    break
                
                except Exception as e:
                    logger.error(f"Error en actualizaciones programadas: {e}")
                    await asyncio.sleep(30)  # Esperar más tiempo en caso de error
        
        except asyncio.CancelledError:
            logger.info("Tarea de actualizaciones programadas cancelada")
    
    async def _update_data(self, symbol: str, timeframe: str):
        """
        Actualiza datos manualmente para un símbolo y timeframe.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
        """
        try:
            # Solo actualizamos si no hay WebSocket activo
            if (
                symbol in self.active_subscriptions and
                timeframe in self.active_subscriptions[symbol] and
                self.active_subscriptions[symbol][timeframe]["websocket"]
            ):
                return  # WebSocket activo, no es necesario actualizar manualmente
            
            logger.debug(f"Actualizando datos manualmente para {symbol}_{timeframe}")
            
            # Determinar intervalo para Binance
            if isinstance(self.exchange_adapter, BinanceAdapter):
                # Obtener última vela cerrada
                current_time = int(time.time() * 1000)
                last_closed_time = self.data_storage.get_last_timestamp(symbol, timeframe)
                
                if not last_closed_time:
                    # No hay datos previos, usar tiempo actual
                    last_closed_time = current_time - (self._get_timeframe_milliseconds(timeframe) * 100)
                
                # Obtener últimas velas
                try:
                    klines = await self.exchange_adapter.get_historical_klines(
                        symbol=symbol,
                        interval=timeframe.lower(),
                        start_time=last_closed_time + 1,
                        end_time=current_time,
                        limit=10
                    )
                    
                    if klines:
                        # Almacenar en storage
                        await asyncio.to_thread(
                            self.data_storage.store_ohlcv_data,
                            symbol,
                            timeframe,
                            klines
                        )
                        
                        # Actualizar buffer de velas
                        for kline in klines:
                            candle_data = {
                                "timestamp": kline[0],
                                "open": float(kline[1]),
                                "high": float(kline[2]),
                                "low": float(kline[3]),
                                "close": float(kline[4]),
                                "volume": float(kline[5]),
                                "is_closed": True,
                                "interval": timeframe.lower()
                            }
                            
                            # Verificar si ya existe en el buffer
                            exists = False
                            for i, existing in enumerate(self.candle_buffers[symbol][timeframe]):
                                if existing["timestamp"] == candle_data["timestamp"]:
                                    self.candle_buffers[symbol][timeframe][i] = candle_data
                                    exists = True
                                    break
                            
                            if not exists:
                                self.candle_buffers[symbol][timeframe].append(candle_data)
                        
                        # Actualizar tiempo de última actualización
                        self.last_update_time[symbol][timeframe] = current_time
                        
                        # Actualizar datos en tiempo real
                        if symbol not in self.real_time_data:
                            self.real_time_data[symbol] = {}
                        if timeframe not in self.real_time_data[symbol]:
                            self.real_time_data[symbol][timeframe] = {}
                        
                        # Usar la última vela como datos en tiempo real
                        if klines:
                            last_kline = klines[-1]
                            self.real_time_data[symbol][timeframe]["ohlcv"] = {
                                "timestamp": last_kline[0],
                                "open": float(last_kline[1]),
                                "high": float(last_kline[2]),
                                "low": float(last_kline[3]),
                                "close": float(last_kline[4]),
                                "volume": float(last_kline[5]),
                                "is_closed": True,
                                "interval": timeframe.lower()
                            }
                            self.real_time_data[symbol][timeframe]["last_update"] = time.time()
                        
                        logger.debug(f"Actualizados {len(klines)} datos para {symbol}_{timeframe}")
                
                except Exception as e:
                    logger.error(f"Error actualizando datos para {symbol}_{timeframe}: {e}")
        
        except Exception as e:
            logger.error(f"Error en actualización manual para {symbol}_{timeframe}: {e}")
    
    def _get_streams_for_timeframe(self, timeframe: str) -> List[str]:
        """
        Determina los streams necesarios para un timeframe.
        
        Args:
            timeframe: Timeframe.
            
        Returns:
            List[str]: Lista de streams para suscripción.
        """
        # Para timeframes mayores (1h, 4h, 1d), no necesitamos trades ni depth
        if timeframe.lower() in ["1h", "4h", "1d"]:
            return ["ticker", f"kline_{timeframe.lower()}"]
        
        # Para timeframes medios (15m, 30m), trades pero no depth
        elif timeframe.lower() in ["15m", "30m"]:
            return ["ticker", f"kline_{timeframe.lower()}", "trade"]
        
        # Para timeframes bajos (1m, 5m), todos los streams
        else:
            return ["ticker", f"kline_{timeframe.lower()}", "trade", "depth"]
    
    def _intervals_compatible(self, ws_interval: str, timeframe: str) -> bool:
        """
        Verifica si un intervalo de WebSocket es compatible con un timeframe.
        
        Args:
            ws_interval: Intervalo del WebSocket.
            timeframe: Timeframe esperado.
            
        Returns:
            bool: True si son compatibles.
        """
        return ws_interval.lower() == timeframe.lower()
    
    def _get_timeframe_milliseconds(self, timeframe: str) -> int:
        """
        Convierte un timeframe en milisegundos.
        
        Args:
            timeframe: Timeframe en formato string (ej. "1m", "1h", "1d").
            
        Returns:
            int: Timeframe en milisegundos.
        """
        unit = timeframe[-1].lower()
        value = int(timeframe[:-1])
        
        if unit == "m":
            return value * 60 * 1000
        elif unit == "h":
            return value * 60 * 60 * 1000
        elif unit == "d":
            return value * 24 * 60 * 60 * 1000
        else:
            raise ValueError(f"Unidad de timeframe no soportada: {unit}")
    
    def get_latency_stats(self, symbol: str = None) -> Dict[str, Dict[str, float]]:
        """
        Obtiene estadísticas de latencia para las suscripciones.
        
        Args:
            symbol: Símbolo específico (opcional).
            
        Returns:
            Dict[str, Dict[str, float]]: Estadísticas de latencia.
        """
        result = {}
        
        # Normalizar símbolo si se proporciona
        if symbol:
            symbol = symbol.upper()
        
        # Filtrar por símbolo si se proporciona
        if symbol and symbol in self.latency_history:
            symbols_to_check = [symbol]
        else:
            symbols_to_check = list(self.latency_history.keys())
        
        for sym in symbols_to_check:
            result[sym] = {}
            
            for tf, latencies in self.latency_history[sym].items():
                if latencies:
                    result[sym][tf] = {
                        "avg": sum(latencies) / len(latencies),
                        "min": min(latencies),
                        "max": max(latencies),
                        "median": sorted(latencies)[len(latencies) // 2],
                        "count": len(latencies)
                    }
                else:
                    result[sym][tf] = {
                        "avg": 0,
                        "min": 0,
                        "max": 0,
                        "median": 0,
                        "count": 0
                    }
        
        return result