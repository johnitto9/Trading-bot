"""
Módulo de manejo de errores para el proyecto.
"""

from .handlers import setup_error_handling, capture_traceback, log_and_exit
from .decorators import retry_on_error, log_exceptions
from .exceptions import (
    TradingBotError,
    ValidationError,
    ExchangeError,
    DatabaseError,
    ConfigurationError,
    ExecutionError,
    StrategyError,
    MonitoringError,
    BacktestError,
    AnalysisError
)

__all__ = [
    "setup_error_handling",
    "capture_traceback",
    "log_and_exit",
    "retry_on_error",
    "log_exceptions",
    "TradingBotError",
    "ValidationError",
    "ExchangeError",
    "DatabaseError",
    "ConfigurationError",
    "ExecutionError",
    "StrategyError",
    "MonitoringError",
    "BacktestError",
    "AnalysisError"
]

# --- Added for Binance adapter compatibility ---
class ExchangeConnectionError(Exception):
    """Raised when there is a connection error with the exchange."""
    pass

# Alias for compatibility with validators
from .exceptions import ValidationError
OrderValidationError = ValidationError

from .exceptions import ExchangeError
ExchangeAdapterError = ExchangeError
