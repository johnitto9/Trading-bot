"""
Módulo para manejo de archivos JSON.
"""

import json
from typing import Dict, Any
from utils.helpers import ensure_directory_exists

def read_json(file_path: str) -> Dict[str, Any]:
    """
    Lee un archivo JSON y devuelve su contenido.

    Args:
        file_path (str): Ruta del archivo JSON.

    Returns:
        Dict[str, Any]: Contenido del archivo.

    Raises:
        ValueError: Si hay un error al leer el archivo.
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        raise ValueError(f"Error leyendo archivo JSON {file_path}: {e}")

def write_json(file_path: str, data: Dict[str, Any]) -> None:
    """
    Escribe datos en un archivo JSON.

    Args:
        file_path (str): Ruta del archivo JSON.
        data (Dict[str, Any]): Datos a escribir.

    Raises:
        ValueError: Si hay un error al escribir el archivo.
    """
    try:
        # Asegurar que el directorio existe
        ensure_directory_exists(file_path)
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
    except Exception as e:
        raise ValueError(f"Error escribiendo archivo JSON {file_path}: {e}")
