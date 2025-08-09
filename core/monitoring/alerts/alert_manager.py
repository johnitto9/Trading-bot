"""
Módulo core.monitoring.alerts.alert_manager: Gestión de alertas del sistema de trading.
"""

import logging
from typing import Dict, Any, List, Optional, Callable, Coroutine
from datetime import datetime
import asyncio
from collections import defaultdict

from utils.logger import setup_module_logger, log_method_calls
from utils.error_handling import MonitoringError
from core.database.repositories.metrics_repository import MetricsRepository

logger = setup_module_logger('alert_manager')

class Alert:
    """Clase que representa una alerta del sistema."""
    
    def __init__(self, 
                 alert_type: str,
                 message: str,
                 severity: str,
                 source: str,
                 data: Optional[Dict[str, Any]] = None):
        self.alert_type = alert_type
        self.message = message
        self.severity = severity
        self.source = source
        self.timestamp = datetime.utcnow()
        self.data = data or {}

    def to_dict(self) -> Dict[str, Any]:
        """Convierte la alerta a diccionario."""
        return {
            'type': self.alert_type,
            'message': self.message,
            'severity': self.severity,
            'source': self.source,
            'timestamp': self.timestamp,
            'data': self.data
        }

@log_method_calls
class AlertManager:
    """
    Gestiona las alertas del sistema de trading, incluyendo la detección,
    enrutamiento y notificación de eventos importantes.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa el gestor de alertas.

        Args:
            config (Dict[str, Any]): Configuración del gestor de alertas.
        """
        self.config = config
        self.handlers: Dict[str, List[Callable[[Alert], Coroutine]]] = defaultdict(list)
        self.alert_buffer: List[Alert] = []
        self.buffer_size = config.get('monitoring.alerts.buffer_size', 100)
        self.alert_thresholds = config.get('monitoring.alerts.thresholds', {})
        self.is_running = False
        self.processing_task: Optional[asyncio.Task] = None
        logger.info("AlertManager inicializado")

    async def start(self):
        """Inicia el procesamiento de alertas."""
        if self.is_running:
            return
        
        self.is_running = True
        self.processing_task = asyncio.create_task(self._process_alerts())
        logger.info("Procesamiento de alertas iniciado")

    async def stop(self):
        """Detiene el procesamiento de alertas."""
        self.is_running = False
        if self.processing_task:
            await self.processing_task
            self.processing_task = None
        logger.info("Procesamiento de alertas detenido")

    def register_handler(self, 
                        alert_type: str, 
                        handler: Callable[[Alert], Coroutine]):
        """
        Registra un manejador para un tipo específico de alerta.

        Args:
            alert_type (str): Tipo de alerta a manejar.
            handler (Callable[[Alert], Coroutine]): Función asíncrona que maneja la alerta.
        """
        self.handlers[alert_type].append(handler)
        logger.debug(f"Handler registrado para alertas de tipo: {alert_type}")

    async def trigger_alert(self, 
                          alert_type: str,
                          message: str,
                          severity: str = "INFO",
                          source: str = "system",
                          data: Optional[Dict[str, Any]] = None) -> None:
        """
        Dispara una nueva alerta en el sistema.

        Args:
            alert_type (str): Tipo de alerta.
            message (str): Mensaje descriptivo de la alerta.
            severity (str): Nivel de severidad (INFO, WARNING, ERROR, CRITICAL).
            source (str): Fuente que genera la alerta.
            data (Optional[Dict[str, Any]]): Datos adicionales de la alerta.
        """
        try:
            alert = Alert(alert_type, message, severity, source, data)
            self.alert_buffer.append(alert)
            
            if len(self.alert_buffer) >= self.buffer_size:
                # Procesar inmediatamente si el buffer está lleno
                await self._process_alerts()
                
            logger.info(f"Alerta registrada: [{severity}] {message}")
            
        except Exception as e:
            logger.error(f"Error registrando alerta: {e}")
            raise MonitoringError(f"Error registrando alerta: {e}")

    async def _process_alerts(self):
        """Procesa las alertas en el buffer."""
        while self.is_running or self.alert_buffer:
            if not self.alert_buffer:
                await asyncio.sleep(1)
                continue

            alerts_to_process = self.alert_buffer[:self.buffer_size]
            self.alert_buffer = self.alert_buffer[self.buffer_size:]

            for alert in alerts_to_process:
                await self._handle_alert(alert)

    async def _handle_alert(self, alert: Alert):
        """
        Maneja una alerta específica.

        Args:
            alert (Alert): Alerta a procesar.
        """
        try:
            handlers = self.handlers.get(alert.alert_type, [])
            if not handlers:
                # Si no hay handlers específicos, usar handlers por defecto
                handlers = self.handlers.get('default', [])

            for handler in handlers:
                try:
                    await handler(alert)
                except Exception as e:
                    logger.error(f"Error en handler de alerta: {e}")

        except Exception as e:
            logger.error(f"Error procesando alerta: {e}")

    def check_threshold(self, metric_name: str, value: float) -> Optional[str]:
        """
        Verifica si un valor supera algún umbral configurado.

        Args:
            metric_name (str): Nombre de la métrica.
            value (float): Valor a verificar.

        Returns:
            Optional[str]: Nivel de severidad si se supera algún umbral, None en caso contrario.
        """
        thresholds = self.alert_thresholds.get(metric_name, {})
        
        for severity, threshold in thresholds.items():
            if value >= threshold:
                return severity
                
        return None

    async def cleanup(self):
        """Limpia los recursos del gestor de alertas."""
        try:
            await self.stop()
            await self._process_alerts()  # Procesar alertas restantes
            logger.info("AlertManager limpiado correctamente")
        except Exception as e:
            logger.error(f"Error durante la limpieza de AlertManager: {e}")