# core/analysis/decision/strategies/momentum_strategy.py

"""
Módulo core.analysis.decision.strategies.momentum_strategy: Implementación de una estrategia de momentum.
"""

import pandas as pd
import numpy as np
from typing import Dict, Any
from utils.logger import setup_module_logger
from .base_strategy import BaseStrategy

logger = setup_module_logger('momentum_strategy')


class MomentumStrategy(BaseStrategy):
    """
    Estrategia de trading basada en el momentum que identifica movimientos de precio fuertes en una dirección.
    Utiliza indicadores como RSI y Estocástico para confirmar la fuerza del momentum.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa la estrategia de momentum con la configuración proporcionada.

        Args:
            config (Dict[str, Any]): Configuración específica de la estrategia.
        """
        super().__init__(config)
        self.rsi_period = self.config.get('rsi_period', 14)
        self.rsi_threshold = self.config.get('rsi_threshold', 65)
        self.stochastic_k = self.config.get('stochastic_k', 14)
        self.stochastic_d = self.config.get('stochastic_d', 3)
        self.leverage = self.config.get('recommended_leverage', 3.0)
        logger.info(
            f"MomentumStrategy configurada con rsi_period={self.rsi_period}, "
            f"rsi_threshold={self.rsi_threshold}, stochastic_k={self.stochastic_k}, "
            f"stochastic_d={self.stochastic_d}, recommended_leverage={self.leverage}"
        )

    def generate_signals(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Genera señales de compra o venta basadas en el momentum confirmado por RSI y Estocástico.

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
            required_columns = ['rsi_14', 'stochastic_k', 'stochastic_d']
            for col in required_columns:
                if col not in df.columns:
                    logger.warning(f"Indicador técnico faltante: {col}. Agregando indicadores.")
                    df = self._add_technical_indicators(df)

            latest = df.iloc[-1]
            previous = df.iloc[-2] if len(df) > 1 else latest

            # Señales basadas en RSI
            rsi = latest['rsi_14']
            rsi_over = rsi > self.rsi_threshold

            # Señales basadas en Estocástico
            stochastic_k = latest['stochastic_k']
            stochastic_d = latest['stochastic_d']
            stochastic_cross_up = previous['stochastic_k'] <= previous['stochastic_d'] and stochastic_k > stochastic_d
            stochastic_cross_down = previous['stochastic_k'] >= previous['stochastic_d'] and stochastic_k < stochastic_d

            # Generación de señales de compra
            if rsi_over and stochastic_cross_up:
                signal = {
                    'signal': 'BUY',
                    'stop_loss': df['low'].iloc[-20:].min(),
                    'take_profit': latest['close'] * 1.07,  # 7% de ganancia
                    'recommended_leverage': self.leverage,
                    'reason': f'Momentum alcista confirmado con RSI={rsi:.2f} y Estocástico K cruzando arriba de D'
                }
            # Generación de señales de venta
            elif not rsi_over and stochastic_cross_down:
                signal = {
                    'signal': 'SELL',
                    'stop_loss': df['high'].iloc[-20:].max(),
                    'take_profit': latest['close'] * 0.93,  # 7% de pérdida
                    'recommended_leverage': self.leverage,
                    'reason': f'Momentum bajista confirmado con RSI={rsi:.2f} y Estocástico K cruzando abajo de D'
                }
            else:
                signal = {
                    'signal': 'HOLD',
                    'reason': 'No se cumplen condiciones para BUY o SELL'
                }

            logger.debug(f"Señal generada: {signal}")
            return signal

        except Exception as e:
            logger.error(f"Error generando señales en MomentumStrategy: {e}")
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
            logger.error(f"Error validando señales en MomentumStrategy: {e}")
            return False

    def _add_technical_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Agrega indicadores técnicos específicos para la estrategia de momentum.

        Args:
            df (pd.DataFrame): DataFrame con datos del mercado.

        Returns:
            pd.DataFrame: DataFrame con indicadores técnicos añadidos.
        """
        try:
            df = super()._add_technical_indicators(df)
            # Calcular Estocástico
            low_min = df['low'].rolling(window=self.stochastic_k).min()
            high_max = df['high'].rolling(window=self.stochastic_k).max()
            df['stochastic_k'] = 100 * ((df['close'] - low_min) / (high_max - low_min))
            df['stochastic_d'] = df['stochastic_k'].rolling(window=self.stochastic_d).mean()
            logger.debug("Indicadores técnicos adicionales para MomentumStrategy agregados correctamente.")
            return df
        except Exception as e:
            logger.error(f"Error añadiendo indicadores técnicos adicionales: {e}")
            return df
