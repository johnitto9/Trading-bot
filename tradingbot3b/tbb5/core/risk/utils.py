# core/risk/utils.py

"""
Módulo core.risk.utils: Funciones utilitarias para la gestión de riesgos.
"""

import logging
from typing import Any, Dict
from core.risk.exceptions import RiskError


def format_percentage(value: float) -> str:
    """
    Formatea un valor numérico como porcentaje con dos decimales.

    Args:
        value (float): Valor a formatear.

    Returns:
        str: Valor formateado como porcentaje.
    """
    try:
        return f"{value:.2f}%"
    except Exception as e:
        logging.getLogger(__name__).error(f"Error formateando porcentaje: {e}")
        raise RiskError(f"Error formateando porcentaje: {e}") from e


def validate_risk_settings(settings: Dict[str, Any]) -> bool:
    """
    Valida la configuración de riesgos.

    Args:
        settings (Dict[str, Any]): Configuración de riesgos a validar.

    Returns:
        bool: True si la configuración es válida, False en caso contrario.
    """
    try:
        required_fields = [
            'max_drawdown_percentage',
            'max_position_size',
            'leverage',
            'sentiment_risk_threshold',
            'advanced_risk_threshold'
        ]
        for field in required_fields:
            if field not in settings:
                logging.getLogger(__name__).warning(f"Falta el campo de configuración: {field}")
                return False
            if not isinstance(settings[field], (int, float)):
                logging.getLogger(__name__).warning(f"Tipo incorrecto para {field}: {type(settings[field])}")
                return False
        # Validar rangos
        if not (0 < settings['max_drawdown_percentage'] < 100):
            logging.getLogger(__name__).warning("max_drawdown_percentage debe estar entre 0 y 100")
            return False
        if settings['max_position_size'] <= 0:
            logging.getLogger(__name__).warning("max_position_size debe ser mayor que 0")
            return False
        if settings['leverage'] <= 0:
            logging.getLogger(__name__).warning("leverage debe ser mayor que 0")
            return False
        if not (0 <= settings['sentiment_risk_threshold'] <= 1):
            logging.getLogger(__name__).warning("sentiment_risk_threshold debe estar entre 0 y 1")
            return False
        if not (0 <= settings['advanced_risk_threshold'] <= 1):
            logging.getLogger(__name__).warning("advanced_risk_threshold debe estar entre 0 y 1")
            return False
        return True
    except Exception as e:
        logging.getLogger(__name__).error(f"Error validando configuración de riesgos: {e}")
        return False


def merge_analysis_data(*args: Dict[str, Any]) -> Dict[str, Any]:
    """
    Combina múltiples diccionarios de análisis en uno solo.

    Args:
        *args (Dict[str, Any]): Múltiples diccionarios de análisis.

    Returns:
        Dict[str, Any]: Diccionario combinado de análisis.
    """
    combined = {}
    try:
        for analysis in args:
            combined.update(analysis)
        return combined
    except Exception as e:
        logging.getLogger(__name__).error(f"Error combinando datos de análisis: {e}")
        raise RiskError(f"Error combinando datos de análisis: {e}") from e
