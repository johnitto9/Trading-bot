# decision/event_detection/event_jumper.py

import logging
from typing import Dict, List, Optional
from datetime import datetime
import pandas as pd
from utils.logger import setup_module_logger, log_method_calls, MetricLogger

logger = setup_module_logger('event_jumper')
metrics = MetricLogger('event_jumper')


@log_method_calls
class EventJumper:
    """
    Detecta eventos críticos que requieren atención inmediata.
    """
    def __init__(self, config: Dict, correlation_analyzer=None):
        """
        Inicializa el detector de eventos críticos.

        Args:
            config (Dict): Configuración del EventJumper.
            correlation_analyzer (DynamicCorrelationAnalyzer, optional): Instancia del analizador de correlaciones.
        """
        self.config = config
        self.correlation_analyzer = correlation_analyzer
        self.volatility_threshold = config.get('ia_triggers', {}).get('volatility_threshold', 0.8)
        self.correlation_break_threshold = config.get('ia_triggers', {}).get('correlation_break_threshold', 0.7)
        self.volume_spike_threshold = config.get('ia_triggers', {}).get('volume_spike_threshold', 3.0)
        self.price_change_threshold = config.get('ia_triggers', {}).get('price_change_threshold', 0.05)

    def _detect_correlation_break(self, market_data: Dict) -> bool:
        """Detecta ruptura de correlaciones usando el DynamicCorrelationAnalyzer."""
        try:
            if not self.correlation_analyzer:
                return False

            result = self.correlation_analyzer.detect_correlation_break(market_data)
            return result.get('has_breakdown', False)
        except Exception as e:
            logger.error(f"Error detectando ruptura de correlación: {e}")
            return False

    def detect_critical_event(self, market_data: Dict) -> bool:
        """
        Detecta si hay un evento crítico que requiere atención inmediata.
        
        Args:
            market_data: Datos del mercado incluyendo precio, volumen, etc.
            
        Returns:
            bool: True si se detecta un evento crítico
        """
        try:
            # Verificar diferentes tipos de eventos críticos
            is_critical = any([
                self._detect_price_shock(market_data),
                self._detect_volume_anomaly(market_data),
                self._detect_volatility_spike(market_data),
                self._detect_correlation_break(market_data),
                self._detect_pattern_break(market_data)
            ])

            if is_critical:
                logger.warning("Evento crítico detectado")
                self._log_critical_event(market_data)

            return is_critical

        except Exception as e:
            logger.error(f"Error en detección de eventos críticos: {e}")
            return False

    def _detect_price_shock(self, market_data: Dict) -> bool:
        """Detecta cambios bruscos de precio."""
        try:
            if 'price_change' not in market_data:
                return False

            return abs(market_data['price_change']) > self.price_change_threshold

        except Exception as e:
            logger.error(f"Error detectando shock de precio: {e}")
            return False

    def _detect_volume_anomaly(self, market_data: Dict) -> bool:
        """Detecta anomalías en el volumen."""
        try:
            if 'volume' not in market_data or 'avg_volume' not in market_data:
                return False

            volume_ratio = market_data['volume'] / market_data['avg_volume']
            return volume_ratio > self.volume_spike_threshold

        except Exception as e:
            logger.error(f"Error detectando anomalía de volumen: {e}")
            return False

    def _detect_volatility_spike(self, market_data: Dict) -> bool:
        """Detecta picos de volatilidad."""
        try:
            if 'volatility' not in market_data:
                return False

            return market_data['volatility'] > self.volatility_threshold

        except Exception as e:
            logger.error(f"Error detectando pico de volatilidad: {e}")
            return False

    def _detect_correlation_break(self, market_data: Dict) -> bool:
        """Detecta ruptura de correlaciones habituales."""
        try:
            if 'correlation_change' not in market_data:
                return False

            return abs(market_data['correlation_change']) > self.correlation_break_threshold

        except Exception as e:
            logger.error(f"Error detectando ruptura de correlación: {e}")
            return False

    def _detect_pattern_break(self, market_data: Dict) -> bool:
        """Detecta ruptura de patrones técnicos establecidos."""
        try:
            if 'pattern_break' not in market_data:
                return False

            return market_data['pattern_break']

        except Exception as e:
            logger.error(f"Error detectando ruptura de patrón: {e}")
            return False

    def _log_critical_event(self, market_data: Dict):
        """Registra detalles del evento crítico."""
        try:
            event_details = {
                'timestamp': datetime.now(),
                'price': market_data.get('price'),
                'volume': market_data.get('volume'),
                'volatility': market_data.get('volatility'),
                'correlation': market_data.get('correlation_change'),
                'pattern_break': market_data.get('pattern_break')
            }
            
            metrics.add_metric('critical_event', event_details)
            logger.warning(f"Evento crítico detectado: {event_details}")

        except Exception as e:
            logger.error(f"Error registrando evento crítico: {e}")
