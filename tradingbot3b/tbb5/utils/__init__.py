"""
Módulo utils: Herramientas y utilidades comunes para el proyecto.
"""

from .helpers import (
    ensure_directory_exists,
    validate_config,
    safe_divide,
    format_number,
    parse_timeframe,
    truncate_float,
    sanitize_string,
    is_valid_json,
    deep_merge
)
from .file_handlers.json_handler import read_json, write_json
from .file_handlers.yaml_handler import read_yaml, write_yaml
from .logger import setup_module_logger, MetricLogger, CustomFormatter
from .error_handling import (
    setup_error_handling,
    capture_traceback,
    retry_on_error,
    log_exceptions,
    TradingBotError,
    ValidationError,
    ExchangeError
)
from .timing import (
    get_current_timestamp,
    format_datetime,
    calculate_time_difference,
    retry,
    timing_decorator
)

__all__ = [
    # Helpers
    "ensure_directory_exists",
    "validate_config",
    "safe_divide",
    "format_number",
    "parse_timeframe",
    "truncate_float",
    "sanitize_string",
    "is_valid_json",
    "deep_merge",

    # File Handlers
    "read_json",
    "write_json",
    "read_yaml",
    "write_yaml",

    # Logging
    "setup_module_logger",
    "MetricLogger",
    "CustomFormatter",

    # Error Handling
    "setup_error_handling",
    "capture_traceback",
    "retry_on_error",
    "log_exceptions",
    "TradingBotError",
    "ValidationError",
    "ExchangeError",

    # Timing
    "get_current_timestamp",
    "format_datetime",
    "calculate_time_difference",
    "retry",
    "timing_decorator"
]
