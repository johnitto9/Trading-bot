"""
Decoradores relacionados con timing y reintentos.
"""

import functools
import time
import asyncio
from typing import Callable, Any, Tuple, Type, Optional
import logging

def retry(
    retries: int = 3,
    delay: int = 2,
    exceptions: Tuple[Type[Exception], ...] = (Exception,),
    logger: Optional[logging.Logger] = None
) -> Callable:
    """
    Decorador para reintentar la ejecución de una función en caso de excepciones.

    Args:
        retries: Número de intentos antes de fallar.
        delay: Tiempo en segundos entre intentos.
        exceptions: Excepciones que desencadenan un reintento.
        logger: Logger opcional para registrar los reintentos.

    Returns:
        Callable: Función decorada con lógica de reintento.
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            last_exception = None
            for attempt in range(retries):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if logger:
                        logger.warning(
                            f"Intento {attempt + 1}/{retries} fallido para {func.__name__}",
                            exc_info=True
                        )
                    if attempt < retries - 1:
                        time.sleep(delay)
            if last_exception:
                raise last_exception
        return wrapper
    return decorator

def timing_decorator(logger: Optional[logging.Logger] = None) -> Callable:
    """
    Decorador para medir el tiempo de ejecución de una función.

    Args:
        logger: Logger opcional para registrar los tiempos de ejecución.

    Returns:
        Callable: Función decorada con medición de tiempo.
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            start_time = time.perf_counter()
            result = func(*args, **kwargs)
            end_time = time.perf_counter()
            execution_time = end_time - start_time
            
            if logger:
                logger.info(
                    f"Función {func.__name__} ejecutada en {execution_time:.4f} segundos"
                )
            return result
        return wrapper
    return decorator

def async_timing_decorator(logger: Optional[logging.Logger] = None) -> Callable:
    """
    Decorador para medir el tiempo de ejecución de una función asíncrona.

    Args:
        logger: Logger opcional para registrar los tiempos de ejecución.

    Returns:
        Callable: Función asíncrona decorada con medición de tiempo.
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            start_time = time.perf_counter()
            result = await func(*args, **kwargs)
            end_time = time.perf_counter()
            execution_time = end_time - start_time
            
            if logger:
                logger.info(
                    f"Función asíncrona {func.__name__} ejecutada en {execution_time:.4f} segundos"
                )
            return result
        return wrapper
    return decorator

def fixed_async_timing_decorator(func: Callable) -> Callable:
    """
    Versión simplificada del decorador async_timing_decorator que no requiere
    parámetro de logger. Esta versión soluciona el problema de la firma de la función.

    Args:
        func: La función a decorar.

    Returns:
        Callable: Función asíncrona decorada.
    """
    @functools.wraps(func)
    async def wrapper(*args: Any, **kwargs: Any) -> Any:
        start_time = time.perf_counter()
        result = await func(*args, **kwargs)
        end_time = time.perf_counter()
        execution_time = end_time - start_time
        return result
    return wrapper

def rate_limit(
    calls_per_minute: int = 60,
    weight: int = 1,
    shared_state: dict = None,
    logger: Optional[logging.Logger] = None
) -> Callable:
    """
    Decorador para aplicar límite de tasa a las llamadas a API.

    Args:
        calls_per_minute: Número máximo de llamadas permitidas por minuto.
        weight: Peso de la llamada actual (algunas APIs usan un sistema de pesos).
        shared_state: Estado compartido para seguimiento de límites entre funciones.
        logger: Logger opcional para registrar los límites de tasa.

    Returns:
        Callable: Función decorada con límite de tasa.
    """
    # Si no se proporciona estado compartido, usar un diccionario por defecto
    if shared_state is None:
        shared_state = {
            'calls': [],
            'current_weight': 0,
            'lock': asyncio.Lock()
        }
    
    interval = 60 / calls_per_minute  # Intervalo en segundos entre llamadas permitidas
    
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            now = time.time()
            
            # Adquirir el lock para modificar el estado compartido
            async with shared_state['lock']:
                # Limpiar llamadas antiguas (más de 1 minuto)
                shared_state['calls'] = [t for t in shared_state['calls'] if now - t < 60]
                
                # Calcular el peso actual y el número de llamadas
                calls_count = len(shared_state['calls'])
                current_weight = shared_state['current_weight']
                
                # Verificar si estamos cerca del límite
                if calls_count >= calls_per_minute * 0.9 or current_weight >= calls_per_minute * 0.9:
                    # Calcular tiempo de espera necesario
                    if calls_count > 0:
                        oldest_call = min(shared_state['calls'])
                        wait_time = max(0, 60 - (now - oldest_call))
                        if wait_time > 0:
                            if logger:
                                logger.info(f"Límite de tasa alcanzado, esperando {wait_time:.2f} segundos")
                            # Liberar el lock durante la espera
                            shared_state['lock'].release()
                            await asyncio.sleep(wait_time)
                            # Volver a adquirir el lock después de la espera
                            await shared_state['lock'].acquire()
                
                # Registrar esta llamada
                shared_state['calls'].append(now)
                shared_state['current_weight'] += weight
                
                # Calcular retraso para mantener tasa constante si es necesario
                if calls_count > 0 and calls_count < calls_per_minute:
                    delay = interval - (now - shared_state['calls'][-2]) if len(shared_state['calls']) > 1 else 0
                    if delay > 0:
                        shared_state['lock'].release()
                        await asyncio.sleep(delay)
                        await shared_state['lock'].acquire()
                
            # Ejecutar la función
            result = await func(*args, **kwargs)
            
            # Actualizar peso después de la llamada (algunas APIs devuelven el peso actual)
            if hasattr(result, 'get') and callable(result.get) and 'x-mbx-used-weight' in result.get('headers', {}):
                async with shared_state['lock']:
                    shared_state['current_weight'] = int(result['headers']['x-mbx-used-weight'])
            
            return result
        
        return wrapper
    
    return decorator