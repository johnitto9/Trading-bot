# tests/conftest.py

"""
Archivo de configuración para pytest. Define fixtures globales utilizadas en todas las pruebas.
"""

import pytest
from typing import Dict, Any
import pandas as pd
import numpy as np
from datetime import datetime

# Importar todas las fixtures desde tests/fixtures/market_data.py
from tests.fixtures.market_data import (
    sample_ohlcv_data,
    sample_technical_indicators,
    sample_trade_history,
    sample_backtest_config,
    mock_market_data_manager,
    mock_decision_engine
)

@pytest.fixture(scope="session")
def sample_config(sample_backtest_config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Proporciona una configuración de ejemplo para backtest.

    Retorna la fixture sample_backtest_config para ser utilizada en las pruebas.
    """
    return sample_backtest_config

@pytest.fixture(scope="session")
def sample_market_data(sample_ohlcv_data: pd.DataFrame, sample_technical_indicators: Any) -> pd.DataFrame:
    """
    Proporciona datos de mercado completos con indicadores técnicos.

    Combina datos OHLCV simulados con indicadores técnicos calculados.
    """
    df = sample_technical_indicators(sample_ohlcv_data.copy())
    return df

@pytest.fixture(scope="session")
def sample_trades(sample_trade_history: list) -> list:
    """
    Proporciona historial de trades simulado.

    Retorna la fixture sample_trade_history para ser utilizada en las pruebas.
    """
    return sample_trade_history

@pytest.fixture(scope="session")
def sample_equity_curve() -> pd.Series:
    """
    Proporciona una curva de equity de ejemplo.

    Genera una serie temporal simple representando el balance a lo largo del tiempo.
    """
    dates = pd.date_range(start='2024-01-01', periods=10, freq='D')
    balances = [10000 + i * 500 for i in range(10)]
    return pd.Series(balances, index=dates)

# Fixtures mock de DataManager y DecisionEngine ya están importadas y disponibles globalmente
