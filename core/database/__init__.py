# core/__init__.py

"""
Módulo core: Núcleo de funcionalidades del bot de trading.
"""

import logging
from pathlib import Path
from utils.logger import setup_module_logger
from utils.helpers import ensure_directory_exists
from utils.error_handling import setup_error_handling
from config import Config

# Configuración del logger para el paquete `core` utilizando utils.logger
logger = setup_module_logger("core", log_level=logging.INFO)

# Configuración global de manejo de errores
setup_error_handling(logger)

# Creación de directorios compartidos dentro del paquete
DATA_PATH = Path("data")
RESULTS_PATH = Path("results")
LOGS_PATH = Path("logs")

for path in [DATA_PATH, RESULTS_PATH, LOGS_PATH]:
    ensure_directory_exists(path)
    logger.info(f"Directorio asegurado: {path}")

# Constantes del paquete `core`
DEFAULT_TIMEFRAME = "1h"  # Timeframe por defecto para análisis técnico
MAX_CACHE_SIZE = 1_000_000_000  # Tamaño máximo del caché en bytes
DEFAULT_BACKTEST_BALANCE = 10_000  # Saldo inicial por defecto para backtesting

# Verificación inicial y mensaje de configuración
logger.info(f"Rutas de datos configuradas: DATA_PATH={DATA_PATH}, RESULTS_PATH={RESULTS_PATH}, LOGS_PATH={LOGS_PATH}")
logger.info(f"Configuración de constantes: DEFAULT_TIMEFRAME={DEFAULT_TIMEFRAME}, MAX_CACHE_SIZE={MAX_CACHE_SIZE}, DEFAULT_BACKTEST_BALANCE={DEFAULT_BACKTEST_BALANCE}")
