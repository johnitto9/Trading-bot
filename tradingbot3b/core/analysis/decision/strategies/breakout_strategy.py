# core/analysis/decision/strategies/breakout_strategy.py

"""
Módulo core.analysis.decision.strategies.breakout_strategy: Implementación de una estrategia de breakout.
"""

import pandas as pd
import numpy as np
from typing import Dict, Any
from utils.logger import setup_module_logger
from .base_strategy import BaseStrategy

logger = setup_module_logger('breakout_strategy')


class BreakoutStrategy(BaseStrategy):
    """
    Estrategia de trading que genera señales de compra o venta cuando el precio rompe niveles clave de soporte o resistencia.
    Utiliza indicadores como el rango verdadero promedio (ATR) para confirmar la validez del breakout.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa la estrategia de breakout con la configuración proporcionada.

        Args:
            config (Dict[str, Any]): Configuración específica de la estrategia.
        """
        super().__init__(config)
        self.atr_period = self.config.get('atr_period', 14)
        self.breakout_multiplier = self.config.get('breakout_multiplier', 1.5)
        self.leverage = self.config.get('recommended_leverage', 2.0)
        logger.info(
            f"BreakoutStrategy configurada con atr_period={self.atr_period}, "
            f"breakout_multiplier={self.breakout_multiplier}, recommended_leverage={self.leverage}"
        )

    def generate_signals(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Genera señales de compra o venta basadas en breakouts confirmados por ATR.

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

            # Agregar ATR si no está presente
            if 'atr_14' not in df.columns:
                df = self._add_atr(df, self.atr_period)

            latest = df.iloc[-1]
            previous = df.iloc[-2] if len(df) > 1 else latest

            # Identificar niveles de resistencia y soporte
            high_max = df['high'].rolling(window=self.atr_period).max().iloc[-1]
            low_min = df['low'].rolling(window=self.atr_period).min().iloc[-1]

            # Calcular rango ATR
            atr = latest['atr_14']

            # Niveles de breakout
            resistance_level = high_max + (atr * self.breakout_multiplier)
            support_level = low_min - (atr * self.breakout_multiplier)

            latest_close = latest['close']

            # Señal de compra si el precio supera la resistencia
            if latest_close > resistance_level:
                signal = {
                    'signal': 'BUY',
                    'stop_loss': high_max,
                    'take_profit': latest_close + (atr * self.breakout_multiplier),
                    'recommended_leverage': self.leverage,
                    'reason': f'Breakout alcista confirmado con ATR: {atr:.2f}'
                }
            # Señal de venta si el precio cae por debajo del soporte
            elif latest_close < support_level:
                signal = {
                    'signal': 'SELL',
                    'stop_loss': low_min,
                    'take_profit': latest_close - (atr * self.breakout_multiplier),
                    'recommended_leverage': self.leverage,
                    'reason': f'Breakout bajista confirmado con ATR: {atr:.2f}'
                }
            else:
                signal = {
                    'signal': 'HOLD',
                    'reason': 'No se detecta breakout significativo.'
                }

            logger.debug(f"Señal generada: {signal}")
            return signal

        except Exception as e:
            logger.error(f"Error generando señales en BreakoutStrategy: {e}")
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
            logger.error(f"Error validando señales en BreakoutStrategy: {e}")
            return False

    def _add_atr(self, df: pd.DataFrame, period: int) -> pd.DataFrame:
        """
        Calcula y agrega el ATR (Average True Range) al DataFrame.

        Args:
            df (pd.DataFrame): DataFrame con datos del mercado.
            period (int): Periodo para el cálculo del ATR.

        Returns:
            pd.DataFrame: DataFrame con ATR añadido.
        """
        try:
            high_low = df['high'] - df['low']
            high_close_prev = (df['high'] - df['close'].shift()).abs()
            low_close_prev = (df['low'] - df['close'].shift()).abs()
            tr = pd.concat([high_low, high_close_prev, low_close_prev], axis=1).max(axis=1)
            atr = tr.rolling(window=period, min_periods=1).mean()
            df[f'atr_{period}'] = atr
            logger.debug(f"ATR_{period} calculado y agregado correctamente.")
            return df
        except Exception as e:
            logger.error(f"Error calculando ATR_{period}: {e}")
            df[f'atr_{period}'] = 0.0
            return df
