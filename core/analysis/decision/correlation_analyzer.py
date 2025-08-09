# decision/correlation_analyzer.py

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
from datetime import datetime
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor
import multiprocessing
from utils.logger import setup_module_logger, log_method_calls, MetricLogger

logger = setup_module_logger('correlation_analyzer')
metrics = MetricLogger('correlation_analyzer')


@dataclass
class CorrelationResult:
    """Almacena resultados de análisis de correlación."""
    pair: Tuple[str, str]
    correlation: pd.Series
    strength: float
    significance: float
    metadata: Optional[Dict] = None


@log_method_calls
class DynamicCorrelationAnalyzer:
    """Analizador avanzado de correlaciones dinámicas."""

    def __init__(self, config: Dict, max_workers: Optional[int] = None):
        """
        Inicializa el analizador de correlaciones.

        Args:
            config (Dict): Configuración general.
            max_workers (Optional[int]): Número máximo de workers para procesamiento paralelo.
        """
        self.config = config
        self.max_workers = max_workers or min(32, multiprocessing.cpu_count())
        self.executor = ThreadPoolExecutor(max_workers=self.max_workers)

        # Configuraciones específicas para correlaciones
        self.correlation_thresholds = {
            'strong': config.get('analysis', {}).get('correlation', {}).get('strong_threshold', 0.7),
            'weak': config.get('analysis', {}).get('correlation', {}).get('weak_threshold', 0.3),
            'breakdown': config.get('analysis', {}).get('correlation', {}).get('breakdown_threshold', 0.5)
        }

        logger.info(f"DynamicCorrelationAnalyzer inicializado con {self.max_workers} workers")

    def calculate_dynamic_correlations(self, df: pd.DataFrame, column: str, indicators: List[str]) -> Dict[str, CorrelationResult]:
        """
        Calcula las correlaciones dinámicas entre la columna principal y otros indicadores.

        Args:
            df (pd.DataFrame): DataFrame con datos de mercado.
            column (str): Nombre de la columna principal (e.g., 'close').
            indicators (List[str]): Lista de indicadores para calcular correlaciones.

        Returns:
            Dict[str, CorrelationResult]: Resultados de correlación para cada indicador.
        """
        try:
            logger.debug("Calculando correlaciones dinámicas.")
            results = {}

            for indicator in indicators:
                pair = (column, indicator)
                if indicator not in df.columns:
                    logger.warning(f"Indicador '{indicator}' no encontrado en el DataFrame.")
                    continue

                # Calcular la correlación móvil
                correlation = df[column].rolling(window=30).corr(df[indicator])
                strength = correlation.iloc[-1] if not correlation.empty else 0.0
                significance = self._calculate_significance(correlation)

                result = CorrelationResult(
                    pair=pair,
                    correlation=correlation,
                    strength=strength,
                    significance=significance
                )

                results[indicator] = result

                logger.debug(f"Correlación calculada para {pair}: strength={strength}, significance={significance}")

            return results

        except Exception as e:
            logger.error(f"Error calculando correlaciones dinámicas: {e}")
            return {}

    def _calculate_significance(self, correlation_series: pd.Series) -> float:
        """Calcula la significancia de la correlación."""
        try:
            # Implementa una lógica para calcular la significancia
            # Este es un ejemplo simplificado usando el valor absoluto de la correlación
            latest_correlation = correlation_series.iloc[-1]
            significance = abs(latest_correlation)
            return significance
        except Exception as e:
            logger.error(f"Error calculando significancia: {e}")
            return 0.0

    def detect_correlation_break(self, df: pd.DataFrame) -> Dict:
        """
        Detecta quiebres de correlación que podrían indicar eventos críticos.

        Args:
            df (pd.DataFrame): DataFrame con datos de mercado.

        Returns:
            Dict: Información sobre quiebres detectados.
        """
        try:
            # Calcular correlaciones dinámicas base
            correlations = self.calculate_dynamic_correlations(
                df,
                'close',
                ['volume', 'rsi', 'macd']
            )

            # Analizar quiebres
            breakdowns = self.analyze_correlation_breakdown(
                correlations,
                threshold=self.correlation_thresholds['breakdown']
            )

            if breakdowns:
                for breakdown in breakdowns:
                    metrics.add_metric('correlation_breakdown_detected', {
                        'pair': breakdown['pair'],
                        'magnitude': abs(breakdown['strength']),
                        'timestamp': datetime.now()
                    })

                severity = self._calculate_breakdown_severity(breakdowns)

                return {
                    'has_breakdown': True,
                    'details': breakdowns,
                    'severity': severity
                }

            return {'has_breakdown': False}

        except Exception as e:
            logger.error(f"Error detectando quiebre de correlación: {e}")
            return {'has_breakdown': False, 'error': str(e)}

    def analyze_correlation_breakdown(self, correlations: Dict[str, CorrelationResult], threshold: float) -> List[Dict]:
        """
        Analiza las correlaciones para detectar quiebres basados en un umbral.

        Args:
            correlations (Dict[str, CorrelationResult]): Resultados de correlaciones.
            threshold (float): Umbral para detectar quiebres.

        Returns:
            List[Dict]: Lista de quiebres detectados.
        """
        breakdowns = []
        try:
            for indicator, result in correlations.items():
                if result.strength < threshold:
                    breakdown = {
                        'pair': result.pair,
                        'strength': result.strength,
                        'significance': result.significance
                    }
                    breakdowns.append(breakdown)
                    logger.debug(f"Quiebre detectado en {result.pair}: strength={result.strength}, significance={result.significance}")
            return breakdowns
        except Exception as e:
            logger.error(f"Error analizando quiebres de correlación: {e}")
            return []

    def _calculate_breakdown_severity(self, breakdowns: List[Dict]) -> float:
        """Calcula la severidad de los quiebres de correlación."""
        try:
            if not breakdowns:
                return 0.0

            # Promedio de magnitudes de cambio ponderado por significancia
            severity = 0.0
            total_weight = 0.0

            for breakdown in breakdowns:
                max_magnitude = abs(breakdown['strength'])
                weight = breakdown['significance']
                severity += max_magnitude * weight
                total_weight += weight

            return severity / total_weight if total_weight > 0 else 0.0

        except Exception as e:
            logger.error(f"Error calculando severidad de quiebre: {e}")
            return 1.0  # Por seguridad, retorna máxima severidad en caso de error

    def get_correlation_state(self) -> Dict:
        """
        Obtiene el estado actual de las correlaciones para el sistema de decisión.

        Returns:
            Dict: Estado actual de las correlaciones.
        """
        try:
            # Obtener los últimos datos de mercado. Reemplaza esta función con tu lógica real.
            latest_market_data = self._get_latest_market_data()

            # Calcular correlaciones dinámicas
            correlations = self.calculate_dynamic_correlations(
                latest_market_data,
                'close',
                ['volume', 'rsi', 'macd']
            )

            # Generar resumen de correlaciones
            summary = self.generate_correlation_summary(correlations)

            # Calcular riesgo de quiebre basado en el resumen
            breakdown_risk = self._calculate_breakdown_risk(summary)

            correlation_state = {
                'timestamp': datetime.now(),
                'strong_pairs': len(summary['strong_correlations']),
                'weak_pairs': len(summary['weak_correlations']),
                'changing_pairs': len(summary['changing_correlations']),
                'breakdown_risk': breakdown_risk
            }

            logger.debug(f"Estado de correlaciones: {correlation_state}")
            return correlation_state

        except Exception as e:
            logger.error(f"Error obteniendo estado de correlaciones: {e}")
            return {}

    def _get_latest_market_data(self) -> pd.DataFrame:
        """Obtiene los últimos datos de mercado. Reemplaza con tu lógica real."""
        # Este es un placeholder. Implementa la lógica real para obtener los datos de mercado actuales.
        # Por ejemplo, podrías obtener datos de una API externa o de una base de datos.
        data = {
            'close': [100, 102, 101, 105, 107, 106, 108, 110, 109, 111],
            'volume': [1500, 1600, 1550, 1700, 1750, 1800, 1850, 1900, 1950, 2000],
            'rsi': [30, 35, 40, 45, 50, 55, 60, 65, 70, 75],
            'macd': [1, 2, 1.5, 2.5, 3, 3.5, 4, 4.5, 5, 5.5],
            'volatility': [0.02, 0.025, 0.03, 0.035, 0.04, 0.045, 0.05, 0.055, 0.06, 0.065]
        }
        df = pd.DataFrame(data)
        logger.debug("Datos de mercado simulados obtenidos.")
        return df

    def generate_correlation_summary(self, correlations: Dict[str, CorrelationResult]) -> Dict:
        """Genera un resumen de las correlaciones calculadas."""
        try:
            strong_correlations = []
            weak_correlations = []
            changing_correlations = []

            for pair, result in correlations.items():
                if result.strength >= self.correlation_thresholds['strong']:
                    strong_correlations.append(pair)
                elif result.strength <= self.correlation_thresholds['weak']:
                    weak_correlations.append(pair)
                else:
                    changing_correlations.append(pair)

            total_pairs = len(correlations)

            summary = {
                'strong_correlations': strong_correlations,
                'weak_correlations': weak_correlations,
                'changing_correlations': changing_correlations,
                'total_pairs': total_pairs
            }

            return summary

        except Exception as e:
            logger.error(f"Error generando resumen de correlaciones: {e}")
            return {}

    def _calculate_breakdown_risk(self, summary: Dict) -> float:
        """Calcula el riesgo de quiebre de correlaciones."""
        try:
            # Factores de riesgo
            changing_ratio = len(summary['changing_correlations']) / summary['total_pairs'] if summary['total_pairs'] > 0 else 0
            weak_ratio = len(summary['weak_correlations']) / summary['total_pairs'] if summary['total_pairs'] > 0 else 0

            # Ponderación de factores
            risk = (changing_ratio * 0.6) + (weak_ratio * 0.4)

            return min(1.0, risk)

        except Exception as e:
            logger.error(f"Error calculando riesgo de quiebre: {e}")
            return 0.0

    def cleanup(self):
        """Realiza limpieza de recursos si es necesario."""
        try:
            self.executor.shutdown(wait=True)
            logger.info("Recursos de DynamicCorrelationAnalyzer limpiados correctamente.")
        except Exception as e:
            logger.error(f"Error durante cleanup de DynamicCorrelationAnalyzer: {e}")
