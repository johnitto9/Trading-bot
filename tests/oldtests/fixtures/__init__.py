# tests/fixtures/__init__.py

"""
Subpaquete de fixtures para pruebas.
Incluye fixtures relacionadas con datos de mercado y motores de decisión.
"""

from .market_data import (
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
