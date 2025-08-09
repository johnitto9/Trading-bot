# config/config_loader.py

import logging
from typing import Any, Dict
from utils.file_handlers import read_yaml
from utils.helpers import validate_config, deep_merge
from utils.error_handling import TradingBotError, ConfigurationError

logger = logging.getLogger(__name__)

def load_config(config_path: str = "config/config.yaml") -> Dict[str, Any]:
    """
    Carga y valida la configuración desde un archivo YAML.

    Args:
        config_path (str): Ruta al archivo de configuración YAML.

    Returns:
        Dict[str, Any]: Configuración cargada y validada.

    Raises:
        ConfigurationError: Si la configuración es inválida o no se puede cargar.
    """
    try:
        config = read_yaml(config_path)
        logger.info(f"Configuración cargada desde {config_path}")
    except Exception as e:
        logger.error(f"Error cargando configuración: {e}")
        raise ConfigurationError(f"Error cargando configuración: {e}") from e

    # Definir campos requeridos y sus tipos
    required_fields = {
        "data": dict,
        "api": dict,
        "trading": dict,
        "analysis": dict,
        "backtest": dict,
        "execution": dict,
        "logging": dict,
        "gui": dict
    }

    try:
        validate_config(config, required_fields)
        logger.info("Configuración validada correctamente.")
    except ValueError as ve:
        logger.error(f"Validación de configuración fallida: {ve}")
        raise ConfigurationError(f"Validación de configuración fallida: {ve}") from ve

    return config
