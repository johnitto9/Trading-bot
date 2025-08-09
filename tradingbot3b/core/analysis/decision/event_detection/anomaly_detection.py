# decision/event_detection/anomaly_detection.py

import logging
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from utils.logger import setup_module_logger, log_method_calls, MetricLogger

logger = setup_module_logger('anomaly_detector')
metrics = MetricLogger('anomaly_detector')


@log_method_calls
class AnomalyDetector:
    """
    Detecta anomalías en datos de mercado usando métodos estadísticos y de aprendizaje automático.
    """
    def __init__(self, config: Dict, correlation_analyzer=None):
        """
        Inicializa el detector de anomalías.

        Args:
            config (Dict): Configuración del detector de anomalías.
            correlation_analyzer (DynamicCorrelationAnalyzer, optional): Instancia del analizador de correlaciones.
        """
        self.config = config
        self.correlation_analyzer = correlation_analyzer

        # Configuraciones para métodos estadísticos
        self.z_score_threshold = config.get('anomaly', {}).get('z_score_threshold', 3.0)
        self.window_size = config.get('anomaly', {}).get('window_size', 20)
        self.min_periods = config.get('anomaly', {}).get('min_periods', 5)

        # Configuraciones para Isolation Forest
        self.iforest_contamination = config.get('anomaly', {}).get('iforest_contamination', 0.01)
        self.iforest_n_estimators = config.get('anomaly', {}).get('iforest_n_estimators', 100)
        self.iforest_random_state = config.get('anomaly', {}).get('iforest_random_state', 42)

        # Inicializar modelos de detección separados para cada categoría
        self.scaler_price = StandardScaler()
        self.iforest_price = IsolationForest(
            contamination=self.iforest_contamination,
            n_estimators=self.iforest_n_estimators,
            random_state=self.iforest_random_state
        )

        self.scaler_volume = StandardScaler()
        self.iforest_volume = IsolationForest(
            contamination=self.iforest_contamination,
            n_estimators=self.iforest_n_estimators,
            random_state=self.iforest_random_state
        )

        self.scaler_volatility = StandardScaler()
        self.iforest_volatility = IsolationForest(
            contamination=self.iforest_contamination,
            n_estimators=self.iforest_n_estimators,
            random_state=self.iforest_random_state
        )

        logger.info("AnomalyDetector inicializado correctamente.")
    
    def fit_models(self, market_df: pd.DataFrame):
        """
        Ajusta los escaladores y modelos de IsolationForest usando datos históricos.

        Args:
            market_df (pd.DataFrame): DataFrame con datos históricos.
        """
        try:
            logger.info("Ajustando modelos de AnomalyDetector con datos históricos.")

            # Verificar indicadores necesarios
            required_columns = ['close', 'volume', 'volatility']
            missing_columns = [col for col in required_columns if col not in market_df.columns]
            if missing_columns:
                logger.error(f"Faltan columnas necesarias para el entrenamiento: {missing_columns}")
                return

            # Ajustar modelos de precio
            price = market_df['close'].dropna().values.reshape(-1, 1)
            self.scaler_price.fit(price)
            scaled_price = self.scaler_price.transform(price)
            self.iforest_price.fit(scaled_price)
            logger.info("Modelo de precio ajustado.")

            # Ajustar modelos de volumen
            volume = market_df['volume'].dropna().values.reshape(-1, 1)
            self.scaler_volume.fit(volume)
            scaled_volume = self.scaler_volume.transform(volume)
            self.iforest_volume.fit(scaled_volume)
            logger.info("Modelo de volumen ajustado.")

            # Ajustar modelos de volatilidad
            volatility = market_df['volatility'].dropna().values.reshape(-1, 1)
            self.scaler_volatility.fit(volatility)
            scaled_volatility = self.scaler_volatility.transform(volatility)
            self.iforest_volatility.fit(scaled_volatility)
            logger.info("Modelo de volatilidad ajustado.")

        except Exception as e:
            logger.error(f"Error ajustando modelos de AnomalyDetector: {e}")

    def detect_anomalies(self, market_data: Optional[Dict] = None, market_df: Optional[pd.DataFrame] = None) -> Dict[str, List[Tuple[datetime, float]]]:
        """
        Detecta anomalías en múltiples aspectos del mercado.

        Args:
            market_data (Optional[Dict]): Datos del mercado en formato dict.
            market_df (Optional[pd.DataFrame]): Datos del mercado en formato DataFrame.

        Returns:
            Dict[str, List[Tuple[datetime, float]]]: Anomalías detectadas por categoría.
        """
        try:
            # Convertir dict a DataFrame si es necesario
            if market_data is not None:
                try:
                    market_df = pd.DataFrame(market_data)
                    logger.debug("market_data convertido de dict a DataFrame.")
                except Exception as e:
                    logger.error(f"Error convirtiendo market_data de dict a DataFrame: {e}")
                    return {}
            elif market_df is None:
                logger.error("Debe proporcionar market_data (dict) o market_df (DataFrame).")
                return {}

            if not isinstance(market_df, pd.DataFrame):
                logger.error(f"market_df debe ser un DataFrame, pero es {type(market_df)}.")
                return {}

            # Verificar que el DataFrame contenga los indicadores necesarios
            required_indicators = ['rsi', 'macd', 'volatility']
            missing_indicators = [indicator for indicator in required_indicators if indicator not in market_df.columns]
            if missing_indicators:
                for indicator in missing_indicators:
                    logger.warning(f"Indicador '{indicator}' no encontrado en el DataFrame.")

            # Ajustar modelos si no han sido ajustados
            if not hasattr(self, 'is_fitted'):
                self.fit_models(market_df)
                self.is_fitted = True

            anomalies = {
                'price': self._detect_price_anomalies(market_df),
                'volume': self._detect_volume_anomalies(market_df),
                'volatility': self._detect_volatility_anomalies(market_df),
                'correlation': self._detect_correlation_anomalies(market_df)
            }

            self._log_anomalies(anomalies)
            return anomalies

        except Exception as e:
            logger.error(f"Error en detección de anomalías: {e}")
            return {}

    def _detect_price_anomalies(self, data: pd.DataFrame) -> List[Tuple[datetime, float]]:
        """Detecta anomalías en el precio usando Z-Score y Isolation Forest."""
        try:
            logger.debug("Detectando anomalías de precio.")
            price = data['close'].dropna()
            if len(price) < self.min_periods:
                logger.warning("Datos de precio insuficientes para detección de anomalías.")
                return []

            # Detección basada en Z-Score
            rolling_mean = price.rolling(window=self.window_size, min_periods=self.min_periods).mean()
            rolling_std = price.rolling(window=self.window_size, min_periods=self.min_periods).std()
            z_scores = (price - rolling_mean) / rolling_std
            z_anomalies = z_scores[abs(z_scores) > self.z_score_threshold]

            # Detección basada en Isolation Forest
            scaled_price = self.scaler_price.transform(price.values.reshape(-1, 1))
            preds = self.iforest_price.predict(scaled_price)
            if_anomalies = data['close'][preds == -1]

            # Combinar anomalías
            combined_anomalies = pd.concat([z_anomalies, if_anomalies]).drop_duplicates()
            anomalies = [(timestamp, value) for timestamp, value in combined_anomalies.iteritems()]
            logger.debug(f"Anomalías de precio detectadas: {anomalies}")
            return anomalies

        except Exception as e:
            logger.error(f"Error detectando anomalías de precio: {e}")
            return []

    def _detect_volume_anomalies(self, data: pd.DataFrame) -> List[Tuple[datetime, float]]:
        """Detecta anomalías en el volumen usando Z-Score y Isolation Forest."""
        try:
            logger.debug("Detectando anomalías de volumen.")
            volume = data['volume'].dropna()
            if len(volume) < self.min_periods:
                logger.warning("Datos de volumen insuficientes para detección de anomalías.")
                return []

            # Detección basada en Z-Score
            rolling_mean = volume.rolling(window=self.window_size, min_periods=self.min_periods).mean()
            rolling_std = volume.rolling(window=self.window_size, min_periods=self.min_periods).std()
            z_scores = (volume - rolling_mean) / rolling_std
            z_anomalies = z_scores[abs(z_scores) > self.z_score_threshold]

            # Detección basada en Isolation Forest
            scaled_volume = self.scaler_volume.transform(volume.values.reshape(-1, 1))
            preds = self.iforest_volume.predict(scaled_volume)
            if_anomalies = data['volume'][preds == -1]

            # Combinar anomalías
            combined_anomalies = pd.concat([z_anomalies, if_anomalies]).drop_duplicates()
            anomalies = [(timestamp, value) for timestamp, value in combined_anomalies.iteritems()]
            logger.debug(f"Anomalías de volumen detectadas: {anomalies}")
            return anomalies

        except Exception as e:
            logger.error(f"Error detectando anomalías de volumen: {e}")
            return []

    def _detect_volatility_anomalies(self, data: pd.DataFrame) -> List[Tuple[datetime, float]]:
        """Detecta anomalías en la volatilidad usando Z-Score y Isolation Forest."""
        try:
            logger.debug("Detectando anomalías de volatilidad.")
            # Suponiendo que la volatilidad ya está calculada en el DataFrame
            volatility = data['volatility'].dropna()
            if len(volatility) < self.min_periods:
                logger.warning("Datos de volatilidad insuficientes para detección de anomalías.")
                return []

            # Detección basada en Z-Score
            rolling_mean = volatility.rolling(window=self.window_size, min_periods=self.min_periods).mean()
            rolling_std = volatility.rolling(window=self.window_size, min_periods=self.min_periods).std()
            z_scores = (volatility - rolling_mean) / rolling_std
            z_anomalies = z_scores[abs(z_scores) > self.z_score_threshold]

            # Detección basada en Isolation Forest
            scaled_volatility = self.scaler_volatility.transform(volatility.values.reshape(-1, 1))
            preds = self.iforest_volatility.predict(scaled_volatility)
            if_anomalies = data['volatility'][preds == -1]

            # Combinar anomalías
            combined_anomalies = pd.concat([z_anomalies, if_anomalies]).drop_duplicates()
            anomalies = [(timestamp, value) for timestamp, value in combined_anomalies.iteritems()]
            logger.debug(f"Anomalías de volatilidad detectadas: {anomalies}")
            return anomalies

        except Exception as e:
            logger.error(f"Error detectando anomalías de volatilidad: {e}")
            return []

    def _detect_correlation_anomalies(self, data: pd.DataFrame) -> List[Tuple[datetime, float]]:
        """Detecta anomalías en correlaciones utilizando el DynamicCorrelationAnalyzer."""
        try:
            if not self.correlation_analyzer:
                logger.warning("No se ha proporcionado un correlation_analyzer.")
                return []

            # Usar el análisis de correlaciones existente
            state = self.correlation_analyzer.detect_correlation_break(data)
            breakdown_risk = state.get('severity', 0)

            # Acceder al umbral de breakdown desde correlation_analyzer
            breakdown_threshold = self.correlation_analyzer.correlation_thresholds.get('breakdown', 0.5)

            if breakdown_risk > breakdown_threshold:
                anomaly = (datetime.now(), breakdown_risk)
                logger.info(f"Anomalía de correlación detectada: Riesgo={breakdown_risk}")
                metrics.add_metric('anomalies_correlation', 1)
                return [anomaly]

            return []

        except Exception as e:
            logger.error(f"Error detectando anomalías de correlación: {e}")
            return []

    def _log_anomalies(self, anomalies: Dict[str, List[Tuple[datetime, float]]]):
        """Registra las anomalías detectadas."""
        try:
            for category, anomaly_list in anomalies.items():
                if anomaly_list:
                    logger.info(f"Anomalías detectadas en {category}: {anomaly_list}")
        except Exception as e:
            logger.error(f"Error registrando anomalías: {e}")

    def cleanup(self):
        """Realiza limpieza de recursos si es necesario."""
        try:
            self.correlation_analyzer.cleanup()
            self.event_jumper.cleanup()
            self.anomaly_detector.cleanup()
            self.base_analyzer.cleanup()
            self.hf_analyzer.cleanup()
            self.advanced_analyzer.cleanup()
            self.risk_manager.cleanup()
            logger.info("DecisionEngine limpiado correctamente.")
        except Exception as e:
            logger.error(f"Error durante la limpieza: {e}")

    def __enter__(self):
        """Soporte para context manager."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Limpieza al salir del context manager."""
        self.cleanup()
