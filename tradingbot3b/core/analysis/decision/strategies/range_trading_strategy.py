# core/analysis/decision/strategies/range_trading_strategy.py

"""
Módulo core.analysis.decision.strategies.range_trading_strategy: Implementación de una estrategia para mercados laterales (Range Trading).
"""

import pandas as pd
import numpy as np
from typing import Dict, Any
from utils.logger import setup_module_logger
from .base_strategy import BaseStrategy

logger = setup_module_logger('range_trading_strategy')


class RangeTradingStrategy(BaseStrategy):
    """
    Estrategia de trading para mercados laterales que identifica niveles de soporte y resistencia.
    Genera señales de compra cuando el precio rebota en el soporte y de venta cuando rebota en la resistencia.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa la estrategia de trading de rango con la configuración proporcionada.

        Args:
            config (Dict[str, Any]): Configuración específica de la estrategia.
        """
        super().__init__(config)
        self.lookback_period = self.config.get('lookback_period', 20)
        self.support_threshold = self.config.get('support_threshold', 0.98)  # 2% por debajo del mínimo
        self.resistance_threshold = self.config.get('resistance_threshold', 1.02)  # 2% por encima del máximo
        self.leverage = self.config.get('recommended_leverage', 1.5)
        logger.info(
            f"RangeTradingStrategy configurada con lookback_period={self.lookback_period}, "
            f"support_threshold={self.support_threshold}, resistance_threshold={self.resistance_threshold}, "
            f"recommended_leverage={self.leverage}"
        )

    def generate_signals(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Genera señales de compra o venta basadas en niveles de soporte y resistencia.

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

            # Calcular niveles de soporte y resistencia
            recent_data = df.iloc[-self.lookback_period:]
            support = recent_data['low'].min() * self.support_threshold
            resistance = recent_data['high'].max() * self.resistance_threshold
            latest_close = df['close'].iloc[-1]

            # Generar señal de compra si el precio está cerca del soporte
            if latest_close <= support:
                signal = {
                    'signal': 'BUY',
                    'stop_loss': support * 0.995,  # 0.5% por debajo del soporte
                    'take_profit': resistance,
                    'recommended_leverage': self.leverage,
                    'reason': f'Precio cerca del soporte ({support:.2f})'
                }
            # Generar señal de venta si el precio está cerca de la resistencia
            elif latest_close >= resistance:
                signal = {
                    'signal': 'SELL',
                    'stop_loss': resistance * 1.005,  # 0.5% por encima de la resistencia
                    'take_profit': support,
                    'recommended_leverage': self.leverage,
                    'reason': f'Precio cerca de la resistencia ({resistance:.2f})'
                }
            else:
                signal = {
                    'signal': 'HOLD',
                    'reason': 'Precio dentro del rango establecido.'
                }

            logger.debug(f"Señal generada: {signal}")
            return signal

        except Exception as e:
            logger.error(f"Error generando señales en RangeTradingStrategy: {e}")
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
            logger.error(f"Error validando señales en RangeTradingStrategy: {e}")
            return False
