"""
Funciones auxiliares generales para el proyecto.
"""

import json
from typing import Any, Dict, Union, Optional
from pathlib import Path

def ensure_directory_exists(directory_path: Union[str, Path]) -> None:
    """
    Crea un directorio si no existe.

    Args:
        directory_path: Ruta del directorio a crear.
    """
    Path(directory_path).mkdir(parents=True, exist_ok=True)

def validate_config(
    config: Dict[str, Any],
    required_fields: Optional[Dict[str, type]] = None
) -> bool:
    """
    Valida un diccionario de configuración.

    Args:
        config: Diccionario de configuración a validar.
        required_fields: Diccionario de campos requeridos y sus tipos.

    Returns:
        bool: True si la configuración es válida.

    Raises:
        ValueError: Si la configuración no es válida.
    """
    if required_fields:
        for field, field_type in required_fields.items():
            if field not in config:
                raise ValueError(f"Campo requerido ausente: {field}")
            if not isinstance(config[field], field_type):
                raise ValueError(
                    f"Tipo incorrecto para {field}. "
                    f"Esperado {field_type}, recibido {type(config[field])}"
                )
    return True

def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """
    Realiza una división segura, evitando división por cero.

    Args:
        numerator: Numerador.
        denominator: Denominador.
        default: Valor por defecto si el denominador es cero.

    Returns:
        float: Resultado de la división o valor por defecto.
    """
    try:
        return numerator / denominator if denominator != 0 else default
    except Exception:
        return default

def format_number(
    number: float,
    decimals: int = 8,
    strip_zeros: bool = True
) -> str:
    """
    Formatea un número con precisión específica.

    Args:
        number: Número a formatear.
        decimals: Número de decimales.
        strip_zeros: Si se deben eliminar ceros al final.

    Returns:
        str: Número formateado.
    """
    formatted = f"{number:.{decimals}f}"
    if strip_zeros:
        formatted = formatted.rstrip('0').rstrip('.')
    return formatted

def parse_timeframe(timeframe: str) -> int:
    """
    Convierte un timeframe en string a minutos.

    Args:
        timeframe: String representando el timeframe (e.g., '1m', '1h', '1d').

    Returns:
        int: Timeframe en minutos.

    Raises:
        ValueError: Si el formato del timeframe es inválido.
    """
    units = {
        'm': 1,
        'h': 60,
        'd': 1440,
        'w': 10080
    }

    try:
        value = int(timeframe[:-1])
        unit = timeframe[-1].lower()
        if unit not in units:
            raise ValueError()
        return value * units[unit]
    except (ValueError, IndexError):
        raise ValueError(
            f"Formato de timeframe inválido: {timeframe}. "
            "Formatos válidos: Xm, Xh, Xd, Xw (donde X es un número)"
        )

def truncate_float(
    number: float,
    decimals: int,
    round_up: bool = False
) -> float:
    """
    Trunca un número float a un número específico de decimales.

    Args:
        number: Número a truncar.
        decimals: Número de decimales.
        round_up: Si se debe redondear hacia arriba en lugar de truncar.

    Returns:
        float: Número truncado.
    """
    factor = 10 ** decimals
    if round_up:
        return round(number * factor) / factor
    return int(number * factor) / factor

def sanitize_string(text: str, max_length: int = 100) -> str:
    """
    Sanitiza un string para uso seguro en nombres de archivo o logs.

    Args:
        text: String a sanitizar.
        max_length: Longitud máxima permitida.

    Returns:
        str: String sanitizado.
    """
    # Eliminar caracteres no permitidos
    sanitized = ''.join(c for c in text if c.isalnum() or c in '._- ')
    # Truncar si es necesario
    if len(sanitized) > max_length:
        sanitized = sanitized[:max_length]
    return sanitized.strip()

def is_valid_json(json_string: str) -> bool:
    """
    Verifica si un string es JSON válido.

    Args:
        json_string: String a validar.

    Returns:
        bool: True si el string es JSON válido.
    """
    try:
        json.loads(json_string)
        return True
    except ValueError:
        return False

def deep_merge(dict1: Dict, dict2: Dict) -> Dict:
    """
    Realiza un merge profundo de dos diccionarios.

    Args:
        dict1: Primer diccionario.
        dict2: Segundo diccionario.

    Returns:
        Dict: Diccionario combinado.
    """
    result = dict1.copy()

    for key, value in dict2.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value

    return result
