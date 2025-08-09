# core/database/models/trade.py

"""
Módulo core.database.models.trade: Definición del modelo Trade.
"""

from dataclasses import dataclass
from typing import Optional, List
from datetime import datetime
import asyncpg

@dataclass
class Trade:
    """
    Clase que representa una operación de trading.
    """
    id: Optional[int]
    symbol: str
    trade_type: str
    entry_price: float
    exit_price: Optional[float]
    entry_time: datetime
    exit_time: Optional[datetime]
    profit_loss: Optional[float]
    position_size: float
    stop_loss: Optional[float]
    take_profit: Optional[float]
    indicators_used: Optional[List[str]]
    confidence: Optional[float]
    reason: Optional[str]
    timeframe: Optional[str]

    @classmethod
    def from_record(cls, record: asyncpg.Record) -> 'Trade':
        """
        Crea una instancia de Trade a partir de un registro de la base de datos.

        Args:
            record (asyncpg.Record): Registro obtenido de la base de datos.

        Returns:
            Trade: Instancia de la clase Trade.
        """
        indicators = record.get("indicators_used")
        indicators_list = indicators.split(",") if indicators else []
        return cls(
            id=record.get("id"),
            symbol=record["symbol"],
            trade_type=record["trade_type"],
            entry_price=record["entry_price"],
            exit_price=record.get("exit_price"),
            entry_time=record["entry_time"],
            exit_time=record.get("exit_time"),
            profit_loss=record.get("profit_loss"),
            position_size=record["position_size"],
            stop_loss=record.get("stop_loss"),
            take_profit=record.get("take_profit"),
            indicators_used=indicators_list,
            confidence=record.get("confidence"),
            reason=record.get("reason"),
            timeframe=record.get("timeframe")
        )
