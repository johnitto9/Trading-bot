"""
Configuración base del sistema de logging.
"""

import logging
from pathlib import Path
from typing import Optional
from logging.handlers import RotatingFileHandler, TimedRotatingFileHandler
import sys
from .formatters import CustomFormatter
from .handlers import SafeRotatingFileHandler, SafeTimedRotatingFileHandler

def setup_module_logger(
    module_name: str,
    log_level: int = logging.INFO,
    log_format: Optional[str] = None,
    log_dir: str = "logs",
    max_bytes: int = 10*1024*1024,  # 10MB
    backup_count: int = 5,
    console_output: bool = True
) -> logging.Logger:
    """
    Configura un logger para un módulo específico.
    
    Args:
        module_name: Nombre del módulo.
        log_level: Nivel de logging.
        log_format: Formato personalizado para los logs.
        log_dir: Directorio para los archivos de log.
        max_bytes: Tamaño máximo del archivo de log.
        backup_count: Número de archivos de backup a mantener.
        console_output: Si se debe mostrar output en consola.
        
    Returns:
        logging.Logger: Logger configurado para el módulo.
    """
    logger = logging.getLogger(module_name)
    
    # Evitar handlers duplicados
    if logger.handlers:
        return logger
    
    # Crear directorio de logs
    Path(log_dir).mkdir(parents=True, exist_ok=True)
    
    # Formato por defecto
    if not log_format:
        log_format = (
            '%(iso_timestamp)s - %(name)s - %(levelname)s - '
            '%(filename)s:%(lineno)d - %(message)s'
        )
    
    formatter = CustomFormatter(log_format)
    
    # Handler para archivo con rotación por tamaño
    file_handler = SafeRotatingFileHandler(
        filename=f"{log_dir}/{module_name}.log",
        maxBytes=max_bytes,
        backupCount=backup_count
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    # Handler para archivo diario
    daily_handler = SafeTimedRotatingFileHandler(
        filename=f"{log_dir}/{module_name}_daily.log",
        when='midnight',
        interval=1,
        backupCount=30
    )
    daily_handler.setFormatter(formatter)
    logger.addHandler(daily_handler)
    
    # Handler para consola
    if console_output:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
    
    logger.setLevel(log_level)
    logger.info(f"Logger inicializado para el módulo {module_name}")
    
    return logger

def log_method_calls(func):
    def wrapper(*args, **kwargs):
        logger = logging.getLogger(func.__module__)
        logger.info(f"Calling {func.__name__} with args={args}, kwargs={kwargs}")
        result = func(*args, **kwargs)
        logger.info(f"Finished {func.__name__}")
        return result
    return wrapper
