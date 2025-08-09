# core/analysis/technical/patterns.py

"""
Módulo core.analysis.technical.patterns: Implementación avanzada de detección de patrones técnicos.
Incluye la detección de múltiples patrones de velas y patrones de gráficos, y proporciona niveles de confianza
para cada patrón detectado.
"""

import pandas as pd
import logging

# Importación condicional de pandas_ta para evitar errores
try:
    import pandas_ta as ta
    PANDAS_TA_AVAILABLE = True
except ImportError:
    print("Warning: pandas_ta not available, some technical analysis features will be limited")
    ta = None
    PANDAS_TA_AVAILABLE = False
from typing import List, Dict, Any
from utils.error_handling import AnalysisError
from utils.error_handling.decorators import log_exceptions
from utils.timing.decorators import timing_decorator
import numpy as np

logger = logging.getLogger(__name__)


class Patterns:
    """
    Clase para identificar patrones de velas y otros patrones técnicos en los datos de precios.
    """

    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)
        self.candlestick_patterns = [
            "engulfing",
            "hammer",
            "doji",
            "morning_star",
            "evening_star",
            "harami",
            "shooting_star",
            "piercing",
            "dark_cloud_cover",
            "three_black_crows",
            "three_white_soldiers",
            "tweezer_top",
            "tweezer_bottom"
        ]
        self.chart_patterns = [
            "head_and_shoulders",
            "double_top",
            "double_bottom",
            "triple_top",
            "triple_bottom",
            "cup_and_handle",
            "flag",
            "pennant",
            "rising_wedge",
            "falling_wedge",
            "rectangle"
        ]
        self.all_patterns = self.candlestick_patterns + self.chart_patterns

    @log_exceptions(logger)
    @timing_decorator(logger)
    def detect_candlestick_patterns(self, data: pd.DataFrame) -> Dict[str, float]:
        """
        Detecta múltiples patrones de velas en los datos de mercado.

        Args:
            data (pd.DataFrame): Datos de precios con columnas 'open', 'high', 'low', 'close'.

        Returns:
            Dict[str, float]: Diccionario con patrones detectados y su confianza.
        """
        try:
            data = data.dropna()
            if data.empty:
                self.logger.warning("Datos vacíos después de eliminar NA.")
                return {}

            # Aplicar múltiples patrones de velas de una vez
            data.ta.cdl_pattern(name=self.candlestick_patterns, append=True)

            patterns_detected = {}
            total_candles = len(data)

            for pattern in self.candlestick_patterns:
                pattern_column = pattern.upper()
                if pattern_column in data.columns:
                    # Contar ocurrencias positivas y negativas
                    count_positive = (data[pattern_column] > 0).sum()
                    count_negative = (data[pattern_column] < 0).sum()
                    count = count_positive + count_negative

                    if count > 0:
                        # Calcular confianza como la proporción de veces que se detecta el patrón
                        confidence = count / total_candles
                        # Ajustar confianza basado en la relevancia del patrón
                        relevance_weight = self._get_relevance_weight(pattern)
                        confidence_weighted = confidence * relevance_weight

                        patterns_detected[pattern] = round(confidence_weighted, 3)
                        self.logger.debug(
                            f"Patrón {pattern}: Detectado {count} veces con confianza {confidence_weighted}"
                        )

            self.logger.info(f"Patrones de velas detectados: {patterns_detected}")
            return patterns_detected

        except Exception as e:
            self.logger.error(f"Error detectando patrones de velas: {e}", exc_info=True)
            raise AnalysisError(f"Error detectando patrones de velas: {e}") from e

    @log_exceptions(logger)
    @timing_decorator(logger)
    def detect_chart_patterns(self, data: pd.DataFrame) -> Dict[str, float]:
        """
        Detecta múltiples patrones de gráficos en los datos de mercado.

        Nota: La detección de patrones de gráficos (como Head & Shoulders) puede requerir implementaciones personalizadas
        o el uso de librerías especializadas. A continuación, se presenta una heurística básica para algunos patrones.

        Args:
            data (pd.DataFrame): Datos de precios con columnas 'open', 'high', 'low', 'close'.

        Returns:
            Dict[str, float]: Diccionario con patrones de gráficos detectados y su confianza.
        """
        try:
            patterns_detected = {}
            total_candles = len(data)
            if total_candles < 50:
                self.logger.warning("Insuficientes datos para detectar patrones de gráficos.")
                return patterns_detected

            # Detectar cada patrón de gráfico
            pattern_methods = {
                "head_and_shoulders": self.detect_head_and_shoulders,
                "double_top": self.detect_double_top,
                "double_bottom": self.detect_double_bottom,
                "triple_top": self.detect_triple_top,
                "triple_bottom": self.detect_triple_bottom,
                "cup_and_handle": self.detect_cup_and_handle,
                "flag": self.detect_flag,
                "pennant": self.detect_pennant,
                "rising_wedge": self.detect_rising_wedge,
                "falling_wedge": self.detect_falling_wedge,
                "rectangle": self.detect_rectangle
            }

            for pattern, method in pattern_methods.items():
                confidence = method(data)
                if confidence >= 0.2:  # Umbral de confianza mínimo
                    patterns_detected[pattern] = round(confidence, 3)

            self.logger.info(f"Patrones de gráficos detectados: {patterns_detected}")
            return patterns_detected

        except Exception as e:
            self.logger.error(f"Error detectando patrones de gráficos: {e}", exc_info=True)
            raise AnalysisError(f"Error detectando patrones de gráficos: {e}") from e

    # -------------------------------
    # Métodos de Detección de Patrones de Gráfico
    # -------------------------------

    def detect_head_and_shoulders(self, data: pd.DataFrame) -> float:
        """
        Detecta el patrón Head & Shoulders en los datos de mercado utilizando una heurística avanzada.

        Args:
            data (pd.DataFrame): Datos de precios.

        Returns:
            float: Nivel de confianza (0.0 a 1.0).
        """
        try:
            self.logger.debug("Detectando Head & Shoulders.")
            # Implementación avanzada utilizando máximos móviles y otros criterios
            peaks = self._find_peaks(data['close'])
            if len(peaks) < 3:
                return 0.0

            # Buscar tríos de picos que cumplan las condiciones del patrón
            pattern_count = 0
            for i in range(1, len(peaks) - 1):
                left = peaks[i - 1]
                center = peaks[i]
                right = peaks[i + 1]

                left_peak = data.loc[left, 'close']
                center_peak = data.loc[center, 'close']
                right_peak = data.loc[right, 'close']

                # Condiciones del patrón Head & Shoulders
                if center_peak > left_peak * 1.02 and center_peak > right_peak * 1.02:
                    similarity = min(left_peak, right_peak) / max(left_peak, right_peak)
                    if similarity >= 0.95:
                        pattern_count += 1

            confidence = pattern_count / (len(peaks) - 2)
            self.logger.debug(f"Head & Shoulders confidence: {confidence}")
            return confidence

        except Exception as e:
            self.logger.error(f"Error en detección de Head & Shoulders: {e}", exc_info=True)
            return 0.0

    def detect_rising_wedge(self, data: pd.DataFrame) -> float:
        """
        Detecta el patrón Rising Wedge en los datos de mercado utilizando una heurística simple.

        Args:
            data (pd.DataFrame): Datos de precios.

        Returns:
            float: Nivel de confianza (0.0 a 1.0).
        """
        try:
            self.logger.debug("Detectando Rising Wedge.")
            # Implementación simplificada: Patrón de convergencia en tendencias alcistas
            highs = data['high']
            lows = data['low']

            # Usar regresión lineal para detectar convergencia
            window = 30
            if len(data) < window:
                return 0.0

            slope_high, intercept_high = np.polyfit(range(window), highs[-window:], 1)
            slope_low, intercept_low = np.polyfit(range(window), lows[-window:], 1)

            if slope_high < 0 and slope_low > 0:
                confidence = 0.8
                self.logger.debug(f"Rising Wedge confidence: {confidence}")
                return confidence
            return 0.0

        except Exception as e:
            self.logger.error(f"Error en detección de Rising Wedge: {e}", exc_info=True)
            return 0.0

    def detect_falling_wedge(self, data: pd.DataFrame) -> float:
        """
        Detecta el patrón Falling Wedge en los datos de mercado utilizando una heurística simple.

        Args:
            data (pd.DataFrame): Datos de precios.

        Returns:
            float: Nivel de confianza (0.0 a 1.0).
        """
        try:
            self.logger.debug("Detectando Falling Wedge.")
            # Implementación simplificada: Patrón de convergencia en tendencias bajistas
            highs = data['high']
            lows = data['low']

            # Usar regresión lineal para detectar convergencia
            window = 30
            if len(data) < window:
                return 0.0

            slope_high, intercept_high = np.polyfit(range(window), highs[-window:], 1)
            slope_low, intercept_low = np.polyfit(range(window), lows[-window:], 1)

            if slope_high > 0 and slope_low < 0:
                confidence = 0.8
                self.logger.debug(f"Falling Wedge confidence: {confidence}")
                return confidence
            return 0.0

        except Exception as e:
            self.logger.error(f"Error en detección de Falling Wedge: {e}", exc_info=True)
            return 0.0

    def detect_rectangle(self, data: pd.DataFrame) -> float:
        """
        Detecta el patrón Rectangle en los datos de mercado utilizando una heurística simple.

        Args:
            data (pd.DataFrame): Datos de precios.

        Returns:
            float: Nivel de confianza (0.0 a 1.0).
        """
        try:
            self.logger.debug("Detectando Rectangle.")
            # Implementación simplificada: Identificar soporte y resistencia planos
            window = 30
            if len(data) < window:
                return 0.0

            high_window = data['high'].rolling(window=window).max()
            low_window = data['low'].rolling(window=window).min()

            support = low_window[-window:].mean()
            resistance = high_window[-window:].mean()

            # Verificar si los precios están dentro de un rango estrecho
            price_range = resistance - support
            if price_range < data['close'].mean() * 0.05:  # Rango < 5% del precio promedio
                confidence = 0.7
                self.logger.debug(f"Rectangle confidence: {confidence}")
                return confidence
            return 0.0

        except Exception as e:
            self.logger.error(f"Error en detección de Rectangle: {e}", exc_info=True)
            return 0.0

    # -------------------------------
    # Métodos Auxiliares
    # -------------------------------

    def _find_peaks(self, series: pd.Series, window: int = 5) -> List[int]:
        """
        Encuentra los índices de los picos en una serie temporal utilizando una ventana deslizante.

        Args:
            series (pd.Series): Serie temporal de precios.
            window (int): Tamaño de la ventana para la detección de picos.

        Returns:
            List[int]: Lista de índices donde se detectaron picos.
        """
        try:
            self.logger.debug("Buscando picos en la serie temporal.")
            peaks = (series == series.rolling(window, center=True).max())
            peak_indices = peaks[peaks].index.tolist()
            self.logger.debug(f"Picos encontrados en índices: {peak_indices}")
            return peak_indices
        except Exception as e:
            self.logger.error(f"Error en búsqueda de picos: {e}", exc_info=True)
            return []

    def _get_relevance_weight(self, pattern: str) -> float:
        """
        Asigna un peso de relevancia a cada patrón para ajustar la confianza.

        Args:
            pattern (str): Nombre del patrón.

        Returns:
            float: Peso de relevancia (0.0 a 1.0).
        """
        relevance = {
            "engulfing": 1.0,
            "hammer": 0.8,
            "doji": 0.5,
            "morning_star": 1.0,
            "evening_star": 1.0,
            "harami": 0.7,
            "shooting_star": 0.8,
            "piercing": 0.9,
            "dark_cloud_cover": 0.9,
            "three_black_crows": 1.0,
            "three_white_soldiers": 1.0,
            "tweezer_top": 0.8,
            "tweezer_bottom": 0.8,
            "head_and_shoulders": 1.0,
            "double_top": 0.9,
            "double_bottom": 0.9,
            "triple_top": 1.0,
            "triple_bottom": 1.0,
            "cup_and_handle": 1.0,
            "flag": 0.7,
            "pennant": 0.7,
            "rising_wedge": 0.8,
            "falling_wedge": 0.8,
            "rectangle": 0.7
        }
        return relevance.get(pattern, 0.5)

    @log_exceptions(logger)
    @timing_decorator(logger)
    def detect_all_patterns(self, data: pd.DataFrame) -> Dict[str, float]:
        """
        Detecta múltiples patrones técnicos en los datos de mercado.

        Args:
            data (pd.DataFrame): Datos de precios con columnas 'open', 'high', 'low', 'close'.

        Returns:
            Dict[str, float]: Diccionario con patrones detectados y su confianza.
        """
        try:
            self.logger.info("Iniciando detección de todos los patrones técnicos.")
            patterns_detected = {}

            # Detectar patrones de velas
            candlestick_patterns = self.detect_candlestick_patterns(data)
            patterns_detected.update(candlestick_patterns)

            # Detectar patrones de gráficos
            chart_patterns = self.detect_chart_patterns(data)
            patterns_detected.update(chart_patterns)

            self.logger.info(f"Todos los patrones técnicos detectados: {patterns_detected}")
            return patterns_detected

        except Exception as e:
            self.logger.error(f"Error detectando todos los patrones técnicos: {e}", exc_info=True)
            raise AnalysisError(f"Error detectando todos los patrones técnicos: {e}") from e
