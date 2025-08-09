"""
Formateadores personalizados para logging.
"""

import logging
import json
import sys
from datetime import datetime
from typing import Any, Dict, List, Union

class CustomFormatter(logging.Formatter):
    """Formateador personalizado para los logs con soporte para colores en consola."""
    
    # Colores ANSI para diferentes niveles de log
    COLORS = {
        'DEBUG': '\033[36m',    # Cyan
        'INFO': '\033[32m',     # Verde
        'WARNING': '\033[33m',  # Amarillo
        'ERROR': '\033[31m',    # Rojo
        'CRITICAL': '\033[41m', # Fondo rojo
    }
    RESET = '\033[0m'
    
    def format(self, record: logging.LogRecord) -> str:
        """
        Formatea el registro de log.

        Args:
            record (logging.LogRecord): Registro a formatear.

        Returns:
            str: Mensaje formateado.
        """
        # Agregar timestamp ISO
        record.iso_timestamp = datetime.utcnow().isoformat()
        
        # Formatear mensajes tipo dict o list como JSON
        if isinstance(record.msg, (Dict, List)):
            record.msg = json.dumps(record.msg, indent=2, default=str)
        
        # Agregar colores en consola
        if sys.stdout.isatty():  # Solo si estamos en una terminal
            levelname = record.levelname
            if levelname in self.COLORS:
                record.levelname = f"{self.COLORS[levelname]}{levelname}{self.RESET}"
        
        return super().format(record)
