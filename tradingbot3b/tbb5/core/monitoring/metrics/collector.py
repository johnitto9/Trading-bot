"""
Módulo core.monitoring.metrics.collector: Recolector de métricas del sistema de trading.
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
import pandas as pd
from utils.logger import setup_module_logger, log_method_calls
from utils.error_handling import MonitoringError
from core.database.repositories.metrics_repository import MetricsRepository

logger = setup_module_logger('metrics_collector')

@log_method_calls
class MetricsCollector:
    """
    Recolecta y gestiona métricas del sistema de trading, incluyendo rendimiento,
    latencia, tasas de éxito y otros indicadores clave.
    """

    def __init__(self, metrics_repository: MetricsRepository, config: Dict[str, Any]):
        """
        Inicializa el recolector de métricas.

        Args:
            metrics_repository (MetricsRepository): Repositorio para almacenar métricas.
            config (Dict[str, Any]): Configuración del recolector de métricas.
        """
        self.metrics_repository = metrics_repository
        self.config = config
        self.metrics_buffer: List[Dict[str, Any]] = []
        self.buffer_size = config.get('monitoring.metrics.buffer_size', 100)
        self.batch_size = config.get('monitoring.metrics.batch_size', 50)
        logger.info("MetricsCollector inicializado")

    async def record_metric(self, 
                          metric_name: str, 
                          value: float, 
                          tags: Optional[Dict[str, str]] = None) -> None:
        """
        Registra una métrica en el sistema.

        Args:
            metric_name (str): Nombre de la métrica.
            value (float): Valor de la métrica.
            tags (Optional[Dict[str, str]]): Tags adicionales para categorizar la métrica.
        """
        try:
            metric = {
                'name': metric_name,
                'value': value,
                'timestamp': datetime.utcnow(),
                'tags': tags or {}
            }
            
            self.metrics_buffer.append(metric)
            
            if len(self.metrics_buffer) >= self.buffer_size:
                await self.flush_metrics()
                
            logger.debug(f"Métrica registrada: {metric_name}={value}")
            
        except Exception as e:
            logger.error(f"Error registrando métrica {metric_name}: {e}")
            raise MonitoringError(f"Error registrando métrica {metric_name}: {e}")

    async def flush_metrics(self) -> None:
        """Envía las métricas almacenadas en el buffer al repositorio."""
        if not self.metrics_buffer:
            return

        try:
            metrics_to_flush = self.metrics_buffer[:self.batch_size]
            self.metrics_buffer = self.metrics_buffer[self.batch_size:]

            for metric in metrics_to_flush:
                await self.metrics_repository.add_metric(metric)

            logger.info(f"Métricas enviadas al repositorio: {len(metrics_to_flush)}")
            
        except Exception as e:
            logger.error(f"Error enviando métricas al repositorio: {e}")
            # Reintegrar las métricas no enviadas al buffer
            self.metrics_buffer = metrics_to_flush + self.metrics_buffer
            raise MonitoringError(f"Error enviando métricas al repositorio: {e}")

    async def get_metrics(self, 
                         metric_name: Optional[str] = None, 
                         start_time: Optional[datetime] = None,
                         end_time: Optional[datetime] = None,
                         tags: Optional[Dict[str, str]] = None) -> pd.DataFrame:
        """
        Obtiene métricas filtradas por diferentes criterios.

        Args:
            metric_name (Optional[str]): Nombre de la métrica a filtrar.
            start_time (Optional[datetime]): Tiempo de inicio del rango.
            end_time (Optional[datetime]): Tiempo de fin del rango.
            tags (Optional[Dict[str, str]]): Tags para filtrar.

        Returns:
            pd.DataFrame: DataFrame con las métricas filtradas.
        """
        try:
            metrics = await self.metrics_repository.get_metrics(
                metric_name=metric_name,
                start_time=start_time,
                end_time=end_time,
                tags=tags
            )
            
            return pd.DataFrame(metrics)
            
        except Exception as e:
            logger.error(f"Error obteniendo métricas: {e}")
            raise MonitoringError(f"Error obteniendo métricas: {e}")

    async def calculate_statistics(self, 
                                 metric_name: str,
                                 window: str = '1h') -> Dict[str, float]:
        """
        Calcula estadísticas para una métrica específica.

        Args:
            metric_name (str): Nombre de la métrica.
            window (str): Ventana de tiempo para el cálculo (e.g., '1h', '1d').

        Returns:
            Dict[str, float]: Estadísticas calculadas.
        """
        try:
            df = await self.get_metrics(metric_name=metric_name)
            if df.empty:
                return {}

            stats = {
                'mean': df['value'].mean(),
                'std': df['value'].std(),
                'min': df['value'].min(),
                'max': df['value'].max(),
                'count': len(df)
            }
            
            return stats
            
        except Exception as e:
            logger.error(f"Error calculando estadísticas para {metric_name}: {e}")
            raise MonitoringError(f"Error calculando estadísticas para {metric_name}: {e}")

    async def cleanup(self) -> None:
        """Limpia los recursos del recolector de métricas."""
        try:
            await self.flush_metrics()
            logger.info("MetricsCollector limpiado correctamente")
        except Exception as e:
            logger.error(f"Error durante la limpieza de MetricsCollector: {e}")