# utils/decorators.py

"""
Decoradores para manejo de errores, incluyendo versiones síncronas y asíncronas.
"""

import functools
import logging
from typing import Type, Tuple, Callable, Any, Optional
import time
import asyncio
from .exceptions import TradingBotError


def async_timing_decorator(func=None, *, logger=None):
    """
    Decorador para medir el tiempo de ejecución de una función asíncrona.
    Soporta dos patrones de uso:
    1. @async_timing_decorator - sin argumentos
    2. @async_timing_decorator(logger=my_logger) - con logger como argumento
    
    Args:
        func: Función a decorar.
        logger: Logger opcional para registrar el tiempo de ejecución.
    Returns:
        Función decorada o un decorador parcialmente aplicado.
    """
    def decorator(f):
        @functools.wraps(f)
        async def wrapper(*args, **kwargs):
            start_time = time.perf_counter()
            result = await f(*args, **kwargs)
            end_time = time.perf_counter()
            execution_time = end_time - start_time
            if logger:
                logger.info(f"Función asíncrona {f.__name__} ejecutada en {execution_time:.4f} segundos")
            return result
        return wrapper
    if func is not None:
        return decorator(func)
    return decorator


def retry_on_error(
    max_attempts: int = 3,
    delay: float = 1.0,
    backoff_factor: float = 2.0,
    exceptions: Tuple[Type[Exception], ...] = (Exception,),
    logger: Optional[logging.Logger] = None
) -> Callable:
    """
    Decorador que reintenta una función síncrona en caso de error.
    
    Args:
        max_attempts: Número máximo de intentos.
        delay: Tiempo de espera inicial entre intentos.
        backoff_factor: Factor de incremento del tiempo de espera.
        exceptions: Tupla de excepciones que activarán el reintento.
        logger: Logger opcional para registrar los reintentos.
    
    Returns:
        Callable: Función decorada.
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            current_delay = delay
            last_exception = None
            
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if logger:
                        logger.warning(
                            f"Intento {attempt + 1}/{max_attempts} fallido para {func.__name__}",
                            exc_info=True
                        )
                    
                    if attempt < max_attempts - 1:
                        time.sleep(current_delay)
                        current_delay *= backoff_factor
                    else:
                        if logger:
                            logger.error(
                                f"Todos los intentos fallaron para {func.__name__}",
                                exc_info=True
                            )
            
            raise last_exception
        
        return wrapper
    return decorator


def async_retry(
    max_attempts: int = 3,
    delay: float = 1.0,
    backoff_factor: float = 2.0,
    exceptions: Tuple[Type[Exception], ...] = (Exception,),
    logger: Optional[logging.Logger] = None
) -> Callable:
    """
    Decorador que reintenta una función asíncrona en caso de error.
    
    Args:
        max_attempts: Número máximo de intentos.
        delay: Tiempo de espera inicial entre intentos.
        backoff_factor: Factor de incremento del tiempo de espera.
        exceptions: Tupla de excepciones que activarán el reintento.
        logger: Logger opcional para registrar los reintentos.
    
    Returns:
        Callable: Función decorada.
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            current_delay = delay
            last_exception = None
            
            for attempt in range(max_attempts):
                try:
                    return await func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if logger:
                        logger.warning(
                            f"Intento {attempt + 1}/{max_attempts} fallido para {func.__name__}",
                            exc_info=True
                        )
                    
                    if attempt < max_attempts - 1:
                        await asyncio.sleep(current_delay)
                        current_delay *= backoff_factor
                    else:
                        if logger:
                            logger.error(
                                f"Todos los intentos fallaron para {func.__name__}",
                                exc_info=True
                            )
            
            raise last_exception
        
        return async_wrapper
    return decorator


def log_exceptions(
    logger: logging.Logger,
    suppress: bool = False,
    reraise_as: Optional[Type[Exception]] = None
) -> Callable:
    """
    Decorador que registra excepciones.
    
    Args:
        logger: Logger para registrar excepciones.
        suppress: Si se deben suprimir las excepciones.
        reraise_as: Tipo de excepción a relanzar.
    
    Returns:
        Callable: Función decorada.
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            try:
                return func(*args, **kwargs)
            except Exception as e:
                logger.error(
                    f"Error en {func.__name__}",
                    exc_info=True,
                    extra={'args': args, 'kwargs': kwargs}
                )
                
                if not suppress:
                    if reraise_as:
                        raise reraise_as(str(e)) from e
                    raise
                
                return None
        
        return wrapper
    return decorator
