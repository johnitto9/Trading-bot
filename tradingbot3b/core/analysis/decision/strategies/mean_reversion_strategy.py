# core/analysis/decision/strategies/mean_reversion_strategy.py

"""
Módulo core.analysis.decision.strategies.mean_reversion_strategy: Implementación de una estrategia de reversión a la media
con integración de DeepSeek R1 para análisis avanzado y optimización.
"""

import pandas as pd
import numpy as np
import asyncio
from typing import Dict, Any, Optional
from datetime import datetime
from utils.logger import setup_module_logger, log_method_calls
from utils.error_handling.decorators import async_timing_decorator
from .base_strategy import BaseStrategy

# Importar componentes de DeepSeek R1
try:
    from core.analysis.deepseek.client import deepseek_client
    from core.analysis.deepseek.orchestrator import MarketAnalysisOrchestrator
    DEEPSEEK_AVAILABLE = True
except ImportError:
    DEEPSEEK_AVAILABLE = False

logger = setup_module_logger('mean_reversion_strategy')


class MeanReversionStrategy(BaseStrategy):
    """
    Estrategia de reversión a la media que genera señales basadas en RSI y Bandas de Bollinger.
    Identifica cuando el precio se sobrecompra o sobrevende respecto a la media.
    Utiliza DeepSeek R1 para análisis avanzado y optimización de entradas y salidas.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa la estrategia de reversión a la media con la configuración proporcionada.

        Args:
            config (Dict[str, Any]): Configuración específica de la estrategia.
        """
        super().__init__(config)
        self.rsi_period = self.config.get('rsi_period', 14)
        self.rsi_overbought = self.config.get('rsi_overbought', 70)
        self.rsi_oversold = self.config.get('rsi_oversold', 30)
        self.bb_window = self.config.get('bb_window', 20)
        self.bb_std_dev = self.config.get('bb_std_dev', 2)
        self.leverage = self.config.get('recommended_leverage', 1.5)
        
        # Configuración para DeepSeek R1
        self.use_deepseek = self.config.get('use_deepseek', True) and DEEPSEEK_AVAILABLE
        self.deepseek_threshold = self.config.get('deepseek_threshold', 60)
        self.deepseek_client = deepseek_client if DEEPSEEK_AVAILABLE else None
        
        # Inicializar orquestador si DeepSeek está disponible
        if self.use_deepseek and DEEPSEEK_AVAILABLE:
            self.market_orchestrator = MarketAnalysisOrchestrator(config)
            logger.info("MeanReversionStrategy configurada con integración DeepSeek R1")
        
        logger.info(
            f"MeanReversionStrategy configurada con rsi_period={self.rsi_period}, "
            f"rsi_overbought={self.rsi_overbought}, rsi_oversold={self.rsi_oversold}, "
            f"bb_window={self.bb_window}, bb_std_dev={self.bb_std_dev}, "
            f"recommended_leverage={self.leverage}, use_deepseek={self.use_deepseek}"
        )

    @log_method_calls
    async def generate_signals_async(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Genera señales de compra o venta basadas en RSI, Bandas de Bollinger,
        y análisis avanzado de DeepSeek R1.

        Args:
            market_data (Dict[str, Any]): Datos actuales del mercado, incluyendo 'historical'.

        Returns:
            Dict[str, Any]: Señales de trading generadas con acción y razón.
        """
        try:
            # Obtener señales técnicas básicas
            base_signals = self._generate_basic_signals(market_data)
            
            # Si no usar DeepSeek, o no hay señal, o DeepSeek no está disponible, devolver señales básicas
            if (not self.use_deepseek or 
                base_signals['signal'] == 'HOLD' or 
                not DEEPSEEK_AVAILABLE):
                return base_signals
                
            # Solo proceder con DeepSeek si hay una señal básica válida
            symbol = market_data.get('symbol', 'UNKNOWN')
            
            # Preparar datos para el análisis de DeepSeek
            try:
                # Obtener métricas de volatilidad
                volatility_metrics = self._calculate_volatility_metrics(market_data)
                
                # Convertir el formato de datos si es necesario
                formatted_data = self._format_data_for_deepseek(market_data)
                
                # Realizar análisis de reversión a la media con DeepSeek
                deepseek_analysis = await self.deepseek_client.analyze_mean_reversion(
                    formatted_data, volatility_metrics
                )
                
                logger.debug(f"Análisis DeepSeek R1 completado: {deepseek_analysis}")
                
                # Verificar si DeepSeek generó una señal válida y combinar con señales básicas
                combined_signals = self._combine_signals(base_signals, deepseek_analysis)
                logger.info(f"Señales combinadas generadas para {symbol}")
                
                return combined_signals
                
            except Exception as deep_error:
                logger.error(f"Error en análisis DeepSeek R1: {deep_error}")
                # Devolver señales básicas en caso de error
                return base_signals
                
        except Exception as e:
            logger.error(f"Error generando señales asíncronas en MeanReversionStrategy: {e}", exc_info=True)
            return {'signal': 'HOLD', 'reason': 'Error en generación de señales'}

    def generate_signals(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Versión sincrónica para compatibilidad, que ejecuta el método asíncrono
        en un nuevo bucle de eventos.

        Args:
            market_data (Dict[str, Any]): Datos actuales del mercado, incluyendo 'historical'.

        Returns:
            Dict[str, Any]: Señales de trading generadas con acción y razón.
        """
        try:
            # Si DeepSeek no está disponible o no se usa, generar señales básicas directamente
            if not self.use_deepseek or not DEEPSEEK_AVAILABLE:
                return self._generate_basic_signals(market_data)
            
            # Para DeepSeek, ejecutar la versión asíncrona en un nuevo bucle de eventos
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                result = loop.run_until_complete(self.generate_signals_async(market_data))
                return result
            finally:
                loop.close()
                
        except Exception as e:
            logger.error(f"Error ejecutando generate_signals en MeanReversionStrategy: {e}", exc_info=True)
            return {'signal': 'HOLD', 'reason': 'Error en generación de señales'}

    def _generate_basic_signals(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Genera señales básicas de compra o venta basadas en RSI y Bandas de Bollinger.

        Args:
            market_data (Dict[str, Any]): Datos actuales del mercado, incluyendo 'historical'.

        Returns:
            Dict[str, Any]: Señales de trading generadas con acción y razón.
        """
        try:
            df = market_data.get('historical')
            if df is None or df.empty:
                logger.warning("No hay datos históricos disponibles para generar señales.")
                return {'signal': 'HOLD', 'reason': 'Datos históricos insuficientes'}

            # Agregar indicadores técnicos si no están presentes
            required_columns = ['rsi_14', 'bb_upper', 'bb_middle', 'bb_lower']
            for col in required_columns:
                if col not in df.columns:
                    logger.warning(f"Indicador técnico faltante: {col}. Agregando indicadores.")
                    df = self._add_technical_indicators(df)

            latest = df.iloc[-1]
            previous = df.iloc[-2] if len(df) > 1 else latest

            # Señales basadas en RSI
            rsi_overbought = latest['rsi_14'] >= self.rsi_overbought
            rsi_oversold = latest['rsi_14'] <= self.rsi_oversold

            # Señales basadas en Bandas de Bollinger
            price_above_upper = latest['close'] > latest['bb_upper']
            price_below_lower = latest['close'] < latest['bb_lower']

            # Calcular apalancamiento dinámico basado en volatilidad
            dynamic_leverage = self._calculate_dynamic_leverage(df)

            # Generación de señales de venta (sobrecomprado)
            if rsi_overbought and price_above_upper:
                signal = {
                    'signal': 'SELL',
                    'stop_loss': latest['bb_upper'] * 1.01,  # 1% por encima
                    'take_profit': latest['bb_middle'],
                    'recommended_leverage': dynamic_leverage,
                    'confidence': self._calculate_confidence(latest, 'SELL'),
                    'reason': 'RSI sobrecomprado y precio por encima de la Banda Superior de Bollinger',
                    'timestamp': datetime.now().isoformat()
                }
            # Generación de señales de compra (sobrevendido)
            elif rsi_oversold and price_below_lower:
                signal = {
                    'signal': 'BUY',
                    'stop_loss': latest['bb_lower'] * 0.99,  # 1% por debajo
                    'take_profit': latest['bb_middle'],
                    'recommended_leverage': dynamic_leverage,
                    'confidence': self._calculate_confidence(latest, 'BUY'),
                    'reason': 'RSI sobrevendido y precio por debajo de la Banda Inferior de Bollinger',
                    'timestamp': datetime.now().isoformat()
                }
            else:
                signal = {
                    'signal': 'HOLD',
                    'confidence': 0.5,
                    'reason': 'No se cumplen condiciones para BUY o SELL',
                    'timestamp': datetime.now().isoformat()
                }

            logger.debug(f"Señal básica generada: {signal}")
            return signal

        except Exception as e:
            logger.error(f"Error generando señales básicas en MeanReversionStrategy: {e}", exc_info=True)
            return {
                'signal': 'HOLD', 
                'reason': 'Error en generación de señales básicas',
                'timestamp': datetime.now().isoformat()
            }
    
    def _calculate_confidence(self, latest_data: pd.Series, signal_type: str) -> float:
        """
        Calcula el nivel de confianza para una señal, basado en la 
        fuerza de los indicadores.
        
        Args:
            latest_data: Últimos datos del mercado
            signal_type: Tipo de señal (BUY, SELL)
            
        Returns:
            Nivel de confianza entre 0 y 1
        """
        try:
            base_confidence = 0.6  # Confianza base
            
            # Ajustar según la distancia del RSI de las zonas extremas
            rsi = latest_data['rsi_14']
            if signal_type == 'BUY':
                # Cuanto más bajo el RSI, mayor confianza para compra
                rsi_factor = max(0, (self.rsi_oversold - rsi) / 10)
            else:  # SELL
                # Cuanto más alto el RSI, mayor confianza para venta
                rsi_factor = max(0, (rsi - self.rsi_overbought) / 10)
            
            # Ajustar según la distancia del precio de las bandas
            price = latest_data['close']
            if signal_type == 'BUY':
                bb_distance = (latest_data['bb_lower'] - price) / latest_data['bb_lower']
            else:  # SELL
                bb_distance = (price - latest_data['bb_upper']) / latest_data['bb_upper']
            
            bb_factor = max(0, bb_distance * 20)  # Escalar para obtener un impacto significativo
            
            # Combinar factores para obtener confianza final
            confidence = min(0.95, base_confidence + rsi_factor * 0.1 + bb_factor * 0.2)
            
            return round(confidence, 2)
            
        except Exception as e:
            logger.error(f"Error calculando confianza: {e}")
            return 0.6  # Valor por defecto
    
    def _calculate_dynamic_leverage(self, df: pd.DataFrame) -> float:
        """
        Calcula el apalancamiento dinámico basado en la volatilidad actual.
        
        Args:
            df: DataFrame con datos históricos
            
        Returns:
            Apalancamiento recomendado
        """
        try:
            # Base de apalancamiento
            base_leverage = self.leverage
            
            # Calcular volatilidad reciente (desviación estándar 14 periodos)
            recent_volatility = df['close'].pct_change().tail(14).std()
            
            # Calcular volatilidad histórica (sobre todo el periodo disponible)
            historical_volatility = df['close'].pct_change().std()
            
            # Si la volatilidad reciente es mayor que la histórica, reducir apalancamiento
            if recent_volatility > historical_volatility * 1.2:  # 20% más volátil
                adj_leverage = base_leverage * 0.7  # Reducir 30%
            # Si la volatilidad reciente es mucho menor, aumentar ligeramente
            elif recent_volatility < historical_volatility * 0.8:  # 20% menos volátil
                adj_leverage = base_leverage * 1.1  # Aumentar 10%
            else:
                adj_leverage = base_leverage
            
            # Asegurar que el apalancamiento esté en un rango razonable
            final_leverage = max(1.0, min(adj_leverage, 3.0))
            
            return round(final_leverage, 1)
            
        except Exception as e:
            logger.error(f"Error calculando apalancamiento dinámico: {e}")
            return self.leverage  # Valor por defecto
    
    def _calculate_volatility_metrics(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calcula métricas de volatilidad para el análisis.
        
        Args:
            market_data: Datos del mercado
            
        Returns:
            Métricas de volatilidad
        """
        try:
            df = market_data.get('historical')
            if df is None or df.empty:
                return {'atr_14': 0, 'volatility_14': 0}
            
            # Calcular ATR si no está presente
            if 'atr' not in df.columns:
                high = df['high']
                low = df['low']
                close = df['close']
                
                # True Range
                tr1 = high - low
                tr2 = abs(high - close.shift())
                tr3 = abs(low - close.shift())
                tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
                
                # Average True Range
                atr = tr.rolling(14).mean().iloc[-1]
            else:
                atr = df['atr'].iloc[-1]
            
            # Calcular volatilidad como desviación estándar de rendimientos
            returns = df['close'].pct_change()
            volatility = returns.std()
            volatility_14 = returns.tail(14).std()
            
            # Calcular Z-score (desviación de la media en términos de desviaciones estándar)
            close = df['close'].iloc[-1]
            ma_20 = df['close'].rolling(20).mean().iloc[-1]
            std_20 = df['close'].rolling(20).std().iloc[-1]
            z_score = (close - ma_20) / std_20 if std_20 > 0 else 0
            
            return {
                'atr_14': atr,
                'volatility_14': volatility_14,
                'volatility_all': volatility,
                'z_score': z_score,
                'close': close,
                'ma_20': ma_20
            }
            
        except Exception as e:
            logger.error(f"Error calculando métricas de volatilidad: {e}")
            return {'atr_14': 0, 'volatility_14': 0}
    
    def _format_data_for_deepseek(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Formatea los datos para el análisis de DeepSeek.
        
        Args:
            market_data: Datos del mercado
            
        Returns:
            Datos formateados para DeepSeek
        """
        try:
            # Extraer y formatear datos para DeepSeek
            formatted_data = {
                'symbol': market_data.get('symbol', 'UNKNOWN'),
                'timestamp': datetime.now().isoformat()
            }
            
            # Extraer datos históricos
            df = market_data.get('historical')
            if df is not None and not df.empty:
                # Convertir últimas 100 filas a lista de diccionarios para formato JSON
                candles = df.tail(100).to_dict('records')
                formatted_data['candles'] = candles
                
                # Calcular y añadir indicadores si no están presentes
                indicators = {}
                latest = df.iloc[-1]
                
                # RSI
                if 'rsi_14' in latest:
                    indicators['rsi'] = {
                        'value': latest['rsi_14'],
                        'trend': 'OVERBOUGHT' if latest['rsi_14'] > 70 else 
                                 'OVERSOLD' if latest['rsi_14'] < 30 else 'NEUTRAL'
                    }
                
                # Bandas de Bollinger
                if all(col in latest for col in ['bb_upper', 'bb_middle', 'bb_lower']):
                    indicators['bollinger_bands'] = {
                        'upper': latest['bb_upper'],
                        'middle': latest['bb_middle'],
                        'lower': latest['bb_lower']
                    }
                
                # Medias móviles
                if 'ma_50' in latest:
                    indicators['ma_50'] = latest['ma_50']
                if 'ma_200' in latest:
                    indicators['ma_200'] = latest['ma_200']
                
                # Añadir indicadores al formato
                formatted_data['indicators'] = indicators
                
                # Añadir información de volumen
                if 'volume' in latest:
                    formatted_data['volume_current'] = latest['volume']
                    formatted_data['volume_avg'] = df['volume'].mean()
            
            return formatted_data
            
        except Exception as e:
            logger.error(f"Error formateando datos para DeepSeek: {e}")
            return market_data  # Devolver datos originales en caso de error
    
    def _combine_signals(
        self, 
        basic_signals: Dict[str, Any], 
        deepseek_signals: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Combina señales básicas con análisis avanzado de DeepSeek.
        
        Args:
            basic_signals: Señales generadas por el análisis básico
            deepseek_signals: Señales generadas por DeepSeek
            
        Returns:
            Señales combinadas optimizadas
        """
        try:
            # Verificar si DeepSeek generó una señal válida con confianza suficiente
            if (deepseek_signals.get('success', False) and 
                deepseek_signals.get('reversion_probability', 0) > self.deepseek_threshold):
                
                # Extraer señal de DeepSeek
                ds_signal = deepseek_signals.get('signal', 'NONE')
                
                # Verificar si las señales concuerdan (o si DeepSeek indica NONE)
                if ds_signal == 'NONE' or ds_signal == basic_signals.get('signal'):
                    # Usar parámetros básicos con optimizaciones de DeepSeek
                    combined = basic_signals.copy()
                    
                    # Añadir recomendaciones de DeepSeek para niveles de precio
                    if 'entry' in deepseek_signals and deepseek_signals['entry'].get('price'):
                        combined['entry_price'] = deepseek_signals['entry']['price']
                    
                    if 'stop_loss' in deepseek_signals and deepseek_signals['stop_loss'].get('price'):
                        combined['stop_loss'] = deepseek_signals['stop_loss']['price']
                    
                    # Obtener múltiples niveles de take profit si están disponibles
                    if 'take_profit' in deepseek_signals and 'targets' in deepseek_signals['take_profit']:
                        targets = deepseek_signals['take_profit']['targets']
                        if targets and len(targets) > 0:
                            combined['take_profit'] = [target['price'] for target in targets]
                    
                    # Optimizar tamaño de posición basado en recomendaciones de DeepSeek
                    if 'position_sizing' in deepseek_signals:
                        position_sizing = deepseek_signals['position_sizing']
                        if 'recommendation' in position_sizing:
                            combined['position_size'] = position_sizing['recommendation']
                        if 'risk_reward_ratio' in position_sizing:
                            combined['risk_reward_ratio'] = position_sizing['risk_reward_ratio']
                        if 'leverage' in position_sizing:
                            combined['recommended_leverage'] = position_sizing.get('leverage', basic_signals.get('recommended_leverage', 1))
                    
                    # Aumentar confianza basada en la concordancia entre análisis
                    basic_confidence = basic_signals.get('confidence', 0.5)
                    deepseek_confidence = deepseek_signals.get('reversion_probability', 0) / 100
                    combined['confidence'] = min(0.95, (basic_confidence + deepseek_confidence) / 2 + 0.1)
                    
                    # Añadir información de análisis
                    combined['deepseek_enhanced'] = True
                    combined['deepseek_probability'] = deepseek_signals.get('reversion_probability')
                    
                    logger.info("Señal básica optimizada con análisis DeepSeek R1")
                    return combined
                    
                elif ds_signal in ['BUY', 'SELL'] and basic_signals.get('signal') == 'HOLD':
                    # DeepSeek detectó una oportunidad que el análisis básico no detectó
                    # Crear señal basada en DeepSeek con confianza moderada
                    
                    entry_price = None
                    if 'entry' in deepseek_signals and deepseek_signals['entry'].get('price'):
                        entry_price = deepseek_signals['entry']['price']
                    
                    stop_loss = None
                    if 'stop_loss' in deepseek_signals and deepseek_signals['stop_loss'].get('price'):
                        stop_loss = deepseek_signals['stop_loss']['price']
                    
                    take_profit = None
                    if 'take_profit' in deepseek_signals and 'targets' in deepseek_signals['take_profit']:
                        targets = deepseek_signals['take_profit']['targets']
                        if targets and len(targets) > 0:
                            take_profit = [target['price'] for target in targets]
                    
                    # Determinar apalancamiento recomendado
                    leverage = self.leverage  # Default
                    if 'position_sizing' in deepseek_signals and 'leverage' in deepseek_signals['position_sizing']:
                        leverage = deepseek_signals['position_sizing']['leverage']
                    
                    # Calcular confianza moderada basada en probabilidad de DeepSeek
                    reversion_prob = deepseek_signals.get('reversion_probability', 0)
                    confidence = min(0.7, reversion_prob / 100)  # Limitar a 0.7 para ser conservador
                    
                    deepseek_signal = {
                        'signal': ds_signal,
                        'entry_price': entry_price,
                        'stop_loss': stop_loss,
                        'take_profit': take_profit,
                        'recommended_leverage': leverage,
                        'confidence': confidence,
                        'reason': f"Oportunidad de reversión detectada por DeepSeek R1 con {reversion_prob}% de probabilidad",
                        'timestamp': datetime.now().isoformat(),
                        'deepseek_only': True,
                        'deepseek_probability': reversion_prob
                    }
                    
                    logger.info(f"Generada señal DeepSeek R1: {ds_signal} con confianza {confidence}")
                    return deepseek_signal
                    
                else:
                    # Las señales son contradictorias, mantener la señal básica original
                    logger.warning(f"Señales contradictorias: básica={basic_signals.get('signal')}, DeepSeek={ds_signal}")
                    return basic_signals
            
            else:
                # DeepSeek no generó una señal válida, usar señal básica
                return basic_signals
                
        except Exception as e:
            logger.error(f"Error combinando señales: {e}")
            return basic_signals  # Devolver señales básicas en caso de error

    def validate_signals(self, signals: Dict[str, Any]) -> bool:
        """
        Valida las señales generadas asegurando que sean válidas y consistentes.

        Args:
            signals (Dict[str, Any]): Señales de trading generadas.

        Returns:
            bool: True si las señales son válidas, False de lo contrario.
        """
        try:
            valid_signals = ['BUY', 'SELL', 'HOLD']
            action = signals.get('signal')
            is_valid = action in valid_signals

            if not is_valid:
                logger.warning(f"Señal inválida detectada: {action}")
                return False

            # Validar que la razón sea una cadena no vacía
            reason = signals.get('reason', '')
            if not isinstance(reason, str) or not reason.strip():
                logger.warning("Razón de la señal está vacía o no es una cadena válida.")
                return False

            # Validar que stop_loss y take_profit sean números positivos si existen
            if action in ['BUY', 'SELL']:
                stop_loss = signals.get('stop_loss')
                take_profit = signals.get('take_profit')
                if not isinstance(stop_loss, (int, float)) or stop_loss <= 0:
                    logger.warning("Stop loss inválido.")
                    return False
                if not isinstance(take_profit, (int, float)) or take_profit <= 0:
                    logger.warning("Take profit inválido.")
                    return False

            logger.debug(f"Señales validadas exitosamente: {signals}")
            return True
        except Exception as e:
            logger.error(f"Error validando señales en MeanReversionStrategy: {e}", exc_info=True)
            return False

    def _add_technical_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Agrega indicadores técnicos específicos para la estrategia de reversión a la media.

        Args:
            df (pd.DataFrame): DataFrame con datos del mercado.

        Returns:
            pd.DataFrame: DataFrame con indicadores técnicos añadidos.
        """
        try:
            df = super()._add_technical_indicators(df)
            # Calcular Bandas de Bollinger
            rolling_mean = df['close'].rolling(window=self.bb_window).mean()
            rolling_std = df['close'].rolling(window=self.bb_window).std()
            df['bb_middle'] = rolling_mean
            df['bb_upper'] = rolling_mean + (rolling_std * self.bb_std_dev)
            df['bb_lower'] = rolling_mean - (rolling_std * self.bb_std_dev)
            logger.debug("Indicadores técnicos adicionales para MeanReversionStrategy agregados correctamente.")
            return df
        except Exception as e:
            logger.error(f"Error añadiendo indicadores técnicos adicionales: {e}", exc_info=True)
            return df
