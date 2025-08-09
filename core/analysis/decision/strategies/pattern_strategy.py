# core/analysis/decision/strategies/pattern_strategy.py

"""
Módulo core.analysis.decision.strategies.pattern_strategy: Implementación de una estrategia basada en patrones técnicos.
"""

import pandas as pd
from typing import Dict, Any, Optional
from utils.logger import setup_module_logger
from .base_strategy import BaseStrategy

logger = setup_module_logger('pattern_strategy')


class PatternStrategy(BaseStrategy):
    """
    Estrategia basada en patrones técnicos detectados que genera señales de trading.
    Utiliza los patrones detectados por la clase Patterns para determinar acciones.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa la estrategia basada en patrones con la configuración proporcionada.

        Args:
            config (Dict[str, Any]): Configuración específica de la estrategia.
        """
        super().__init__(config)
        self.pattern_confidence_threshold = self.config.get('pattern_confidence_threshold', 0.6)
        self.recommended_leverage = self.config.get('recommended_leverage', 2.0)
        self.rolling_window = self.config.get('rolling_window', 10)  # Parametrizar ventana de rolling
        self.take_profit_multiplier = self.config.get('take_profit_multiplier', 1.04)
        self.stop_loss_multiplier = self.config.get('stop_loss_multiplier', 0.96)
        logger.info(
            f"PatternStrategy configurada con pattern_confidence_threshold={self.pattern_confidence_threshold}, "
            f"recommended_leverage={self.recommended_leverage}, rolling_window={self.rolling_window}, "
            f"take_profit_multiplier={self.take_profit_multiplier}, "
            f"stop_loss_multiplier={self.stop_loss_multiplier}"
        )

    def generate_signals(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Genera señales de compra o venta basadas en patrones técnicos detectados.

        Args:
            market_data (Dict[str, Any]): Datos actuales del mercado, incluyendo 'patterns' y 'historical'.

        Returns:
            Dict[str, Any]: Señales de trading generadas con acción, razón, stop_loss, take_profit y leverage.
        """
        try:
            patterns = market_data.get('patterns')
            if patterns is None or not patterns:
                logger.warning("No hay patrones detectados para generar señales.")
                return {'signal': 'HOLD', 'reason': 'No patterns detected'}

            historical = market_data.get('historical')
            if not isinstance(historical, pd.DataFrame):
                logger.error("Datos históricos no son un DataFrame válido.")
                return {'signal': 'HOLD', 'reason': 'Invalid historical data format'}

            required_columns = ['low', 'high', 'close']
            if not all(col in historical.columns for col in required_columns):
                logger.error(f"Datos históricos faltan columnas requeridas: {required_columns}")
                return {'signal': 'HOLD', 'reason': 'Missing required historical data columns'}

            # Verificar si hay suficientes datos para el rolling window
            if len(historical) < self.rolling_window:
                logger.warning("Datos históricos insuficientes para calcular stop_loss y take_profit.")
                return {'signal': 'HOLD', 'reason': 'Insufficient historical data for calculations'}

            # Filtrar patrones con confianza por encima del umbral
            significant_patterns = {k: v for k, v in patterns.items() if v >= self.pattern_confidence_threshold}
            if not significant_patterns:
                logger.info("No hay patrones con suficiente confianza para generar señales.")
                return {'signal': 'HOLD', 'reason': 'No significant patterns detected'}

            # Seleccionar el patrón con mayor confianza
            top_pattern = max(significant_patterns, key=significant_patterns.get)
            confidence = significant_patterns[top_pattern]

            # Generar señales basadas en el patrón
            buy_patterns = ['three_white_soldiers', 'morning_star', 'piercing']
            sell_patterns = ['three_black_crows', 'evening_star', 'dark_cloud_cover']

            signal = {'signal': 'HOLD', 'reason': f'Pattern {top_pattern} detected but no action defined.'}

            if top_pattern in buy_patterns:
                stop_loss = self._calculate_stop_loss(historical, 'low')
                take_profit = self._calculate_take_profit(historical, 'close', multiplier=self.take_profit_multiplier)
                if stop_loss is None or take_profit is None:
                    return {'signal': 'HOLD', 'reason': 'Insufficient data for stop_loss or take_profit'}

                signal = {
                    'signal': 'BUY',
                    'stop_loss': stop_loss,
                    'take_profit': take_profit,
                    'recommended_leverage': self.recommended_leverage,
                    'reason': f'Pattern {top_pattern} detected with confidence {confidence}'
                }
            elif top_pattern in sell_patterns:
                stop_loss = self._calculate_stop_loss(historical, 'high', reverse=True)
                take_profit = self._calculate_take_profit(historical, 'close', multiplier=self.stop_loss_multiplier)
                if stop_loss is None or take_profit is None:
                    return {'signal': 'HOLD', 'reason': 'Insufficient data for stop_loss or take_profit'}

                signal = {
                    'signal': 'SELL',
                    'stop_loss': stop_loss,
                    'take_profit': take_profit,
                    'recommended_leverage': self.recommended_leverage,
                    'reason': f'Pattern {top_pattern} detected with confidence {confidence}'
                }

            logger.debug(f"Señal generada: {signal}")
            return signal

        except Exception as e:
            logger.error(f"Error generando señales en PatternStrategy: {e}")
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
                if 'stop_loss' not in signals or 'take_profit' not in signals:
                    logger.warning("Faltan stop_loss o take_profit en las señales.")
                    return False

                stop_loss = signals.get('stop_loss')
                take_profit = signals.get('take_profit')
                if not isinstance(stop_loss, (int, float)) or stop_loss <= 0:
                    logger.warning("Stop loss inválido.")
                    return False
                if not isinstance(take_profit, (int, float)) or take_profit <= 0:
                    logger.warning("Take profit inválido.")
                    return False

                # Validar leverage si existe
                leverage = signals.get('recommended_leverage')
                if leverage is not None:
                    if not isinstance(leverage, (int, float)) or leverage <= 0:
                        logger.warning("Leverage inválido.")
                        return False

            logger.debug(f"Señales validadas exitosamente: {signals}")
            return True
        except Exception as e:
            logger.error(f"Error validando señales en PatternStrategy: {e}")
            return False

    def _calculate_stop_loss(self, historical: pd.DataFrame, price_type: str, reverse: bool = False) -> Optional[float]:
        """
        Calcula el nivel de stop_loss basado en los datos históricos.

        Args:
            historical (pd.DataFrame): Datos históricos del mercado.
            price_type (str): Tipo de precio ('low' para BUY, 'high' para SELL).
            reverse (bool): Si es True, calcula el stop_loss para SELL.

        Returns:
            Optional[float]: Nivel de stop_loss calculado o None si falla.
        """
        try:
            if reverse:
                stop_loss = historical['high'].rolling(window=self.rolling_window).max().iloc[-1]
            else:
                stop_loss = historical['low'].rolling(window=self.rolling_window).min().iloc[-1]
            return stop_loss
        except Exception as e:
            logger.error(f"Error calculando stop_loss: {e}")
            return None

    def _calculate_take_profit(self, historical: pd.DataFrame, price_type: str, multiplier: float = 1.04) -> Optional[float]:
        """
        Calcula el nivel de take_profit basado en los datos históricos.

        Args:
            historical (pd.DataFrame): Datos históricos del mercado.
            price_type (str): Tipo de precio ('close' en este caso).
            multiplier (float): Multiplicador para calcular el take_profit.

        Returns:
            Optional[float]: Nivel de take_profit calculado o None si falla.
        """
        try:
            take_profit = historical[price_type].iloc[-1] * multiplier
            return take_profit
        except Exception as e:
            logger.error(f"Error calculando take_profit: {e}")
            return None
