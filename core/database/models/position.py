# core/database/models/position.py

"""
Módulo core.database.models.position: Definición del modelo Position.
"""

from dataclasses import dataclass
from typing import Optional
from datetime import datetime
import asyncpg

@dataclass
class Position:
    """
    Clase que representa una posición en el mercado.
    """
    id: Optional[int]
    symbol: str
    position_type: str
    size: float
    entry_price: float
    entry_time: datetime
    stop_loss: Optional[float]
    take_profit: Optional[float]
    is_active: bool
    exit_price: Optional[float]
    exit_time: Optional[datetime]
    profit_loss: Optional[float]

    @classmethod
    def from_record(cls, record: asyncpg.Record) -> 'Position':
        """
        Crea una instancia de Position a partir de un registro de la base de datos.

        Args:
            record (asyncpg.Record): Registro obtenido de la base de datos.

        Returns:
            Position: Instancia de la clase Position.
        """
        return cls(
            id=record.get("id"),
            symbol=record["symbol"],
            position_type=record["position_type"],
            size=record["size"],
            entry_price=record["entry_price"],
            entry_time=record["entry_time"],
            stop_loss=record.get("stop_loss"),
            take_profit=record.get("take_profit"),
            is_active=record["is_active"],
            exit_price=record.get("exit_price"),
            exit_time=record.get("exit_time"),
            profit_loss=record.get("profit_loss")
        )
