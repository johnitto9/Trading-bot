# core/exchange/__init__.py

"""
Módulo core.exchange: Gestión de conexiones y adaptadores para diferentes exchanges.
"""

from .connection import ExchangeConnection
from .adapters import BaseAdapter, BinanceAdapter
from .validators import OrderValidator

__all__ = [
    "ExchangeConnection",
    "BaseAdapter",
    "BinanceAdapter",
    "OrderValidator"
]
