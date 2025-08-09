# tests/__init__.py

"""
Paquete principal de pruebas para el bot de trading.
Incluye inicializaciones específicas para facilitar el acceso a fixtures y utilidades comunes.
"""

# Importar todas las fixtures desde la subcarpeta fixtures
from .fixtures.market_data import (
    sample_ohlcv_data,
    sample_technical_indicators,
    sample_trade_history,
    sample_backtest_config,
    mock_market_data_manager,
    mock_decision_engine
)

__all__ = [
    'sample_ohlcv_data',
    'sample_technical_indicators',
    'sample_trade_history',
    'sample_backtest_config',
    'mock_market_data_manager',
    'mock_decision_engine'
]
