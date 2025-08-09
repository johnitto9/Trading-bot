"""
Módulo para manejo de archivos YAML.
"""

import yaml
from typing import Dict, Any
from utils.helpers import ensure_directory_exists

def read_yaml(file_path: str) -> Dict[str, Any]:
    """
    Lee un archivo YAML y devuelve su contenido.

    Args:
        file_path (str): Ruta del archivo YAML.

    Returns:
        Dict[str, Any]: Contenido del archivo.

    Raises:
        ValueError: Si hay un error al leer el archivo.
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    except Exception as e:
        raise ValueError(f"Error leyendo archivo YAML {file_path}: {e}")

def write_yaml(file_path: str, data: Dict[str, Any]) -> None:
    """
    Escribe datos en un archivo YAML.

    Args:
        file_path (str): Ruta del archivo YAML.
        data (Dict[str, Any]): Datos a escribir.

    Raises:
        ValueError: Si hay un error al escribir el archivo.
    """
    try:
        # Asegurar que el directorio existe
        ensure_directory_exists(file_path)
        with open(file_path, 'w', encoding='utf-8') as f:
            yaml.safe_dump(data, f, default_flow_style=False, allow_unicode=True)
    except Exception as e:
        raise ValueError(f"Error escribiendo archivo YAML {file_path}: {e}")
