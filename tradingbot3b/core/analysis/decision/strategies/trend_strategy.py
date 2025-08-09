# core/analysis/decision/strategies/trend_strategy.py

"""
Módulo core.analysis.decision.strategies.trend_strategy: Implementación de una estrategia de tendencia basada en múltiples indicadores técnicos.
"""

import pandas as pd
import numpy as np
from typing import Dict, Any
from utils.logger import setup_module_logger
from .base_strategy import BaseStrategy

logger = setup_module_logger('trend_strategy')


class TrendStrategy(BaseStrategy):
    """
    Estrategia de trading basada en el análisis de tendencias utilizando múltiples indicadores técnicos.
    Combina cruces de medias móviles, RSI y MACD para generar señales de trading más precisas.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa la estrategia de tendencia con la configuración proporcionada.

        Args:
            config (Dict[str, Any]): Configuración específica de la estrategia de tendencia.
        """
        super().__init__(config)
        self.short_window = self.config.get('short_window', 40)
        self.long_window = self.config.get('long_window', 100)
        self.rsi_threshold_overbought = self.config.get('rsi_threshold_overbought', 70)
        self.rsi_threshold_oversold = self.config.get('rsi_threshold_oversold', 30)
        self.macd_signal_threshold = self.config.get('macd_signal_threshold', 0)
        logger.info(
            f"TrendStrategy configurada con short_window={self.short_window}, "
            f"long_window={self.long_window}, rsi_overbought={self.rsi_threshold_overbought}, "
            f"rsi_oversold={self.rsi_threshold_oversold}, macd_signal_threshold={self.macd_signal_threshold}"
        )

    def generate_signals(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Genera señales de compra o venta basadas en cruces de medias móviles, RSI y MACD.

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

            # Asegurarse de que los indicadores técnicos estén calculados
            required_columns = ['sma_20', 'sma_50', 'ema_20', 'ema_50', 'rsi_14', 'macd', 'macd_signal', 'macd_hist']
            for col in required_columns:
                if col not in df.columns:
                    logger.warning(f"Indicador técnico faltante: {col}. Agregando indicadores.")
                    df = self._add_technical_indicators(df)

            latest = df.iloc[-1]
            previous = df.iloc[-2] if len(df) > 1 else latest

            # Señales basadas en cruces de medias móviles
            sma_cross_up = previous['sma_20'] <= previous['sma_50'] and latest['sma_20'] > latest['sma_50']
            sma_cross_down = previous['sma_20'] >= previous['sma_50'] and latest['sma_20'] < latest['sma_50']

            # Señales basadas en RSI
            rsi_overbought = latest['rsi_14'] >= self.rsi_threshold_overbought
            rsi_oversold = latest['rsi_14'] <= self.rsi_threshold_oversold

            # Señales basadas en MACD
            macd_positive = latest['macd'] > latest['macd_signal'] + self.macd_signal_threshold
            macd_negative = latest['macd'] < latest['macd_signal'] - self.macd_signal_threshold

            # Generación de señales de compra
            if sma_cross_up and not rsi_overbought and macd_positive:
                signal = {
                    'signal': 'BUY',
                    'stop_loss': df['low'].iloc[-10:].min(),
                    'take_profit': latest['close'] * 1.05,  # 5% de ganancia
                    'recommended_leverage': 2.0,
                    'reason': 'Cruce alcista de SMA, RSI no sobrecomprado y MACD positivo'
                }
            # Generación de señales de venta
            elif sma_cross_down and not rsi_oversold and macd_negative:
                signal = {
                    'signal': 'SELL',
                    'stop_loss': df['high'].iloc[-10:].max(),
                    'take_profit': latest['close'] * 0.95,  # 5% de pérdida
                    'recommended_leverage': 2.0,
                    'reason': 'Cruce bajista de SMA, RSI no sobrevendido y MACD negativo'
                }
            else:
                signal = {
                    'signal': 'HOLD',
                    'reason': 'No se cumplen condiciones para BUY o SELL'
                }

            logger.debug(f"Señal generada: {signal}")
            return signal

        except Exception as e:
            logger.error(f"Error generando señales en TrendStrategy: {e}")
            return {'signal': 'HOLD', 'reason': 'Error en generación de señales'}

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
            logger.error(f"Error validando señales en TrendStrategy: {e}")
            return False

    def _add_technical_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calcula y agrega indicadores técnicos al DataFrame de datos históricos.

        Args:
            df (pd.DataFrame): DataFrame con datos históricos del mercado.

        Returns:
            pd.DataFrame: DataFrame actualizado con indicadores técnicos.
        """
        try:
            # Calcular medias móviles simples (SMA)
            df['sma_20'] = df['close'].rolling(window=20).mean()
            df['sma_50'] = df['close'].rolling(window=50).mean()

            # Calcular medias móviles exponenciales (EMA)
            df['ema_20'] = df['close'].ewm(span=20, adjust=False).mean()
            df['ema_50'] = df['close'].ewm(span=50, adjust=False).mean()

            # Calcular RSI
            delta = df['close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
            rs = gain / loss
            df['rsi_14'] = 100 - (100 / (1 + rs))

            # Calcular MACD
            ema12 = df['close'].ewm(span=12, adjust=False).mean()
            ema26 = df['close'].ewm(span=26, adjust=False).mean()
            df['macd'] = ema12 - ema26
            df['macd_signal'] = df['macd'].ewm(span=9, adjust=False).mean()
            df['macd_hist'] = df['macd'] - df['macd_signal']

            logger.info("Indicadores técnicos agregados exitosamente.")
            return df
        except Exception as e:
            logger.error(f"Error agregando indicadores técnicos: {e}")
            return df
