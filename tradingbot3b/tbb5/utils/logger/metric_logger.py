"""
Logger especializado para métricas del trading bot.
"""

import logging
from typing import Any, Dict, List, Optional
from datetime import datetime

class MetricLogger:
    """
    Clase para manejar el logging de métricas y estadísticas.
    Permite acumular métricas y loguearlas en batch.
    """
    
    def __init__(self, module_name: str, batch_size: int = 100):
        """
        Inicializa el MetricLogger.

        Args:
            module_name (str): Nombre del módulo para configurar el logger.
            batch_size (int, optional): Número de métricas acumuladas antes de loguear. Por defecto es 100.
        """
        self.logger = logging.getLogger(f"{module_name}.metrics")
        self.batch_size = batch_size
        self.accumulated_metrics: Dict[str, List[Any]] = {}
    
    def add_metric(self, name: str, value: Any) -> None:
        """
        Añade una métrica individual.

        Args:
            name (str): Nombre de la métrica.
            value (Any): Valor de la métrica.
        """
        if name not in self.accumulated_metrics:
            self.accumulated_metrics[name] = []
        self.accumulated_metrics[name].append(value)
        
        # Log automático si alcanzamos batch_size
        if len(self.accumulated_metrics[name]) >= self.batch_size:
            self.log_accumulated_metrics()
    
    def increment(self, name: str, amount: int = 1) -> None:
        """
        Incrementa una métrica por un valor específico.

        Args:
            name (str): Nombre de la métrica.
            amount (int, optional): Cantidad a incrementar. Por defecto es 1.
        """
        self.add_metric(name, amount)
    
    def add_metrics(self, metrics: Dict[str, Any]) -> None:
        """
        Añade múltiples métricas.

        Args:
            metrics (Dict[str, Any]): Diccionario de métricas y sus valores.
        """
        for name, value in metrics.items():
            self.add_metric(name, value)
    
    def log_accumulated_metrics(self, additional_info: Optional[Dict] = None) -> None:
        """
        Loguea las métricas acumuladas hasta el momento.

        Args:
            additional_info (Optional[Dict]): Información adicional para incluir en el log.
        """
        if not self.accumulated_metrics:
            return
        
        stats = {}
        for name, values in self.accumulated_metrics.items():
            if values:
                try:
                    # Filtrar valores numéricos para calcular estadísticas
                    numeric_values = [v for v in values if isinstance(v, (int, float))]
                    if len(numeric_values) == len(values):
                        stats[name] = {
                            'mean': sum(values) / len(values),
                            'min': min(values),
                            'max': max(values),
                            'count': len(values)
                        }
                    else:
                        # Si hay valores no numéricos, simplemente listar los valores y contar
                        stats[name] = {
                            'values': values,
                            'count': len(values)
                        }
                except TypeError:
                    stats[name] = {
                        'values': values,
                        'count': len(values)
                    }
        
        metrics_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "statistics": stats
        }
        
        if additional_info:
            metrics_data.update(additional_info)
        
        self.logger.info(metrics_data)
        self.accumulated_metrics = {}
    
    def flush_metrics(self) -> None:
        """
        Loguea todas las métricas acumuladas y las limpia.
        """
        self.log_accumulated_metrics()
    
    def log_metrics(self, metrics: Dict[str, Any], additional_info: Optional[Dict] = None) -> None:
        """
        Añade métricas y las loguea inmediatamente (sin esperar al batch_size).

        Args:
            metrics (Dict[str, Any]): Diccionario de métricas y sus valores.
            additional_info (Optional[Dict]): Información adicional para incluir en el log.
        """
        self.add_metrics(metrics)
        self.log_accumulated_metrics(additional_info=additional_info)
