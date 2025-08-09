# utils/error_handling/handlers.py

"""
Manejadores globales de errores para el trading bot.
"""

import sys
import logging
import traceback
from typing import Type, Optional
from .exceptions import TradingBotError


def setup_error_handling(logger: logging.Logger) -> None:
    """
    Configura el manejo de errores globales para la aplicación.
    
    Args:
        logger: Logger para registrar errores.
    """
    def handle_exception(exc_type: Type[BaseException],
                         exc_value: BaseException,
                         exc_traceback: Optional[object]) -> None:
        """
        Maneja excepciones no atrapadas.
        
        Args:
            exc_type: Tipo de excepción.
            exc_value: Instancia de la excepción.
            exc_traceback: Traceback del error.
        """
        if issubclass(exc_type, KeyboardInterrupt):
            # Permitir que Ctrl+C interrumpa el programa
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return

        # Si es un TradingBotError, podríamos realizar una lógica específica
        if issubclass(exc_type, TradingBotError):
            logger.error(
                f"Excepción del bot de trading no manejada: {exc_value.message}",
                exc_info=(exc_type, exc_value, exc_traceback)
            )
        else:
            logger.error(
                "Excepción no manejada",
                exc_info=(exc_type, exc_value, exc_traceback)
            )

    sys.excepthook = handle_exception


def capture_traceback(logger: logging.Logger,
                      error: Exception,
                      include_vars: bool = False) -> None:
    """
    Captura y registra la traza completa de un error.
    
    Args:
        logger: Logger para registrar el error.
        error: Excepción a registrar.
        include_vars: Si se deben incluir las variables locales en el log (omitido).
    """
    error_info = {
        'error_type': type(error).__name__,
        'error_message': str(error),
        'traceback': traceback.format_exc()
    }

    # Omite variables locales, ya que no es parte de la API estándar del traceback

    logger.error("Error capturado", extra={'error_details': error_info})


def log_and_exit(logger: logging.Logger,
                 message: str,
                 exit_code: int = 1) -> None:
    """
    Registra un mensaje de error crítico y finaliza la aplicación.
    
    Args:
        logger: Logger para registrar el mensaje.
        message: Mensaje de error a registrar.
        exit_code: Código de salida del programa.
    """
    try:
        logger.critical(message)
    finally:
        sys.exit(exit_code)
