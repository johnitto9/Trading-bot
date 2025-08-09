"""
Manejadores personalizados para logging.
"""

from logging.handlers import RotatingFileHandler, TimedRotatingFileHandler
from typing import Optional
import os
from datetime import datetime

class SafeRotatingFileHandler(RotatingFileHandler):
    """Handler de archivo rotativo que maneja errores de permisos."""
    
    def __init__(self, filename: str, mode: str = 'a', maxBytes: int = 0,
                 backupCount: int = 0, encoding: Optional[str] = None,
                 delay: bool = False):
        """
        Inicializa el handler con manejo seguro de archivos.
        
        Args:
            filename (str): Nombre del archivo de log.
            mode (str): Modo de apertura del archivo.
            maxBytes (int): Tamaño máximo del archivo antes de rotar.
            backupCount (int): Número de archivos de backup a mantener.
            encoding (Optional[str]): Codificación del archivo.
            delay (bool): Si se debe retrasar la apertura del archivo.
        """
        # Asegurar que el directorio existe
        os.makedirs(os.path.dirname(filename), exist_ok=True)
        super().__init__(filename, mode, maxBytes, backupCount, encoding, delay)

    def doRollover(self) -> None:
        """
        Realiza la rotación del archivo de manera segura.
        """
        try:
            super().doRollover()
        except Exception as e:
            # Si falla la rotación, intentar al menos escribir en el archivo actual
            self.stream = self._open()

class SafeTimedRotatingFileHandler(TimedRotatingFileHandler):
    """Handler de archivo rotativo por tiempo que maneja errores de permisos."""
    
    def __init__(self, filename: str, when: str = 'h', interval: int = 1,
                 backupCount: int = 0, encoding: Optional[str] = None,
                 delay: bool = False, utc: bool = False, atTime: Optional[datetime] = None):
        """
        Inicializa el handler con manejo seguro de archivos.
        
        Args:
            filename (str): Nombre del archivo de log.
            when (str): Tipo de intervalo ('S', 'M', 'H', 'D', 'W0'-'W6', 'midnight').
            interval (int): Número de unidades de intervalo.
            backupCount (int): Número de archivos de backup a mantener.
            encoding (Optional[str]): Codificación del archivo.
            delay (bool): Si se debe retrasar la apertura del archivo.
            utc (bool): Si se debe usar UTC en lugar de hora local.
            atTime (Optional[datetime]): Hora específica para la rotación.
        """
        # Asegurar que el directorio existe
        os.makedirs(os.path.dirname(filename), exist_ok=True)
        super().__init__(filename, when, interval, backupCount, encoding, delay, utc, atTime)

    def doRollover(self) -> None:
        """
        Realiza la rotación del archivo de manera segura.
        """
        try:
            super().doRollover()
        except Exception as e:
            # Si falla la rotación, intentar al menos escribir en el archivo actual
            self.stream = self._open()
