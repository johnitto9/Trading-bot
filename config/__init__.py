"""
Módulo config: Manejo de configuraciones para el proyecto.
"""

from .config_loader import load_config
from .config import Config

__all__ = [
    "load_config",
    "Config"
]
