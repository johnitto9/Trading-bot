# core/database/models/metrics.py

"""
Módulo core.database.models.metrics: Definición del modelo Metrics.
"""

from dataclasses import dataclass
from typing import Optional
from datetime import datetime
import asyncpg

@dataclass
class Metrics:
    """
    Clase que representa métricas de trading.
    """
    id: Optional[int]
    metric_name: str
    value: float
    timestamp: datetime

    @classmethod
    def from_record(cls, record: asyncpg.Record) -> 'Metrics':
        """
        Crea una instancia de Metrics a partir de un registro de la base de datos.

        Args:
            record (asyncpg.Record): Registro obtenido de la base de datos.

        Returns:
            Metrics: Instancia de la clase Metrics.
        """
        return cls(
            id=record.get("id"),
            metric_name=record["metric_name"],
            value=record["value"],
            timestamp=record["timestamp"]
        )
