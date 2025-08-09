# core/exchange/adapters/__init__.py

"""
Módulo core.exchange.adapters: Adaptadores para diferentes exchanges.
"""

from .base_adapter import BaseAdapter
from .binance_adapter import BinanceAdapter

__all__ = [
    "BaseAdapter",
    "BinanceAdapter"
]
