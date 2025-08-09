"""
Módulo core.execution: Gestión de ejecución de órdenes y posiciones de trading.
"""

from .exceptions import (
    ExecutionError, OrderError, OrderNotFoundError, 
    OrderValidationError, OrderStateError, DuplicateOrderError,
    ConcurrencyError, OrderLockTimeoutError
)
from .order import OrderManager, OrderExecutor
from .position import PositionManager
from .trade_execution_manager import TradeExecutionManager

__all__ = [
    # Excepciones
    'ExecutionError',
    'OrderError',
    'OrderNotFoundError',
    'OrderValidationError',
    'OrderStateError',
    'DuplicateOrderError',
    'ConcurrencyError',
    'OrderLockTimeoutError',
    # Clases principales
    'OrderManager',
    'OrderExecutor',
    'PositionManager',
    'TradeExecutionManager'
]