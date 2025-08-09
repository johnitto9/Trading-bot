"""
Módulo core.execution.exceptions: Excepciones específicas para el módulo de ejecución.
"""

class ExecutionError(Exception):
    """Clase base para excepciones de ejecución."""
    pass

class OrderError(ExecutionError):
    """Error general relacionado con órdenes."""
    pass

class OrderNotFoundError(OrderError):
    """Error cuando no se encuentra una orden."""
    pass

class OrderValidationError(OrderError):
    """Error en la validación de una orden."""
    pass

class OrderStateError(OrderError):
    """Error en el cambio de estado de una orden."""
    pass

class DuplicateOrderError(OrderError):
    """Error al intentar crear una orden duplicada."""
    pass

class ConcurrencyError(ExecutionError):
    """Error en operaciones concurrentes."""
    pass

class OrderLockTimeoutError(ConcurrencyError):
    """Error cuando se agota el tiempo de espera para obtener un bloqueo."""
    pass