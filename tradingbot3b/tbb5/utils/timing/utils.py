"""
Utilidades relacionadas con tiempo y fechas.
"""

from datetime import datetime, timezone
from typing import Union, Optional

def get_current_timestamp() -> str:
    """
    Obtiene un timestamp formateado.

    Returns:
        str: Timestamp en formato YYYY-MM-DD_HH-MM-SS.
    """
    return datetime.now(timezone.utc).strftime('%Y-%m-%d_%H-%M-%S')

def format_datetime(
    dt: Union[datetime, str],
    fmt: str = '%Y-%m-%d %H:%M:%S',
    use_utc: bool = True
) -> str:
    """
    Formatea un objeto datetime o string en una cadena.

    Args:
        dt: Objeto datetime o string a formatear.
        fmt: Formato deseado.
        use_utc: Si se debe usar UTC en lugar de hora local.

    Returns:
        str: Fecha formateada como cadena.
    """
    if isinstance(dt, str):
        try:
            dt = datetime.fromisoformat(dt.replace('Z', '+00:00'))
        except ValueError:
            try:
                dt = datetime.strptime(dt, '%Y-%m-%d %H:%M:%S')
            except ValueError:
                raise ValueError(f"Formato de fecha no soportado: {dt}")
    
    if use_utc:
        dt = dt.astimezone(timezone.utc)
    
    return dt.strftime(fmt)

def calculate_time_difference(
    start_time: Union[datetime, str],
    end_time: Optional[Union[datetime, str]] = None,
    as_seconds: bool = False
) -> Union[float, str]:
    """
    Calcula la diferencia de tiempo entre dos momentos.

    Args:
        start_time: Tiempo inicial.
        end_time: Tiempo final (usa tiempo actual si no se especifica).
        as_seconds: Si se debe retornar la diferencia en segundos.

    Returns:
        Union[float, str]: Diferencia de tiempo en segundos o formato legible.
    """
    if isinstance(start_time, str):
        start_time = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
    
    if end_time is None:
        end_time = datetime.now(timezone.utc)
    elif isinstance(end_time, str):
        end_time = datetime.fromisoformat(end_time.replace('Z', '+00:00'))
    
    diff = end_time - start_time
    
    if as_seconds:
        return diff.total_seconds()
    
    # Formato legible
    days = diff.days
    hours, remainder = divmod(diff.seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    
    parts = []
    if days > 0:
        parts.append(f"{days}d")
    if hours > 0:
        parts.append(f"{hours}h")
    if minutes > 0:
        parts.append(f"{minutes}m")
    if seconds > 0 or not parts:
        parts.append(f"{seconds}s")
    
    return " ".join(parts)
