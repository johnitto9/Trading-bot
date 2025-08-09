# utils/logger/__init__.py
import logging
import functools

from .base_logger import setup_module_logger
from .metric_logger import MetricLogger
from .formatters import CustomFormatter

__all__ = [
    "setup_module_logger",
    "MetricLogger",
    "CustomFormatter",
    "log_method_calls"
]

def log_method_calls(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        logger = logging.getLogger(func.__module__)
        logger.debug(f"Calling {func.__name__} with args={args}, kwargs={kwargs}")
        result = func(*args, **kwargs)
        logger.debug(f"{func.__name__} returned {result}")
        return result
    return wrapper