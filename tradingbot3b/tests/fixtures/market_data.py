# tests/fixtures/market_data.py

"""
Fixtures de datos de mercado para pruebas.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, Any

@pytest.fixture
def sample_ohlcv_data() -> pd.DataFrame:
    """
    Proporciona datos OHLCV simulados.

    Genera un DataFrame con datos de Open, High, Low, Close y Volume (OHLCV)
    para un rango de fechas específico y añade variabilidad usando distribuciones normales.
    """
    dates = pd.date_range(start='2024-01-01', end='2024-01-10', freq='1H')
    np.random.seed(42)  # Para reproducibilidad
    data = {
        'timestamp': dates,
        'open': np.random.normal(100, 2, len(dates)),
        'high': np.random.normal(102, 2, len(dates)),
        'low': np.random.normal(98, 2, len(dates)),
        'close': np.random.normal(101, 2, len(dates)),
        'volume': np.random.normal(1000, 100, len(dates))
    }
    return pd.DataFrame(data).set_index('timestamp')

@pytest.fixture
def sample_technical_indicators() -> Any:
    """
    Proporciona indicadores técnicos simulados.

    Añade indicadores técnicos como SMA, RSI y MACD al DataFrame de OHLCV.
    """
    def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
        df['sma_20'] = df['close'].rolling(window=20).mean()
        df['sma_50'] = df['close'].rolling(window=50).mean()
        df['rsi_14'] = calculate_rsi(df['close'], window=14)
        df['macd'], df['macd_signal'], df['macd_hist'] = calculate_macd(df['close'])
        return df
    return add_indicators

def calculate_rsi(series: pd.Series, window: int) -> pd.Series:
    """
    Calcula el Índice de Fuerza Relativa (RSI).

    Args:
        series (pd.Series): Serie de precios de cierre.
        window (int): Ventana para calcular el RSI.

    Returns:
        pd.Series: Serie con los valores del RSI.
    """
    delta = series.diff()
    up = delta.clip(lower=0)
    down = -1 * delta.clip(upper=0)
    ma_up = up.rolling(window=window, min_periods=1).mean()
    ma_down = down.rolling(window=window, min_periods=1).mean()
    rs = ma_up / ma_down
    rsi = 100 - (100 / (1 + rs))
    return rsi

def calculate_macd(series: pd.Series):
    """
    Calcula el MACD, señal y histograma.

    Args:
        series (pd.Series): Serie de precios de cierre.

    Returns:
        tuple: MACD, señal y histograma.
    """
    exp1 = series.ewm(span=12, adjust=False).mean()
    exp2 = series.ewm(span=26, adjust=False).mean()
    macd = exp1 - exp2
    signal = macd.ewm(span=9, adjust=False).mean()
    hist = macd - signal
    return macd, signal, hist

@pytest.fixture
def sample_trade_history() -> list:
    """
    Proporciona historial de trades simulado.

    Crea una lista de diccionarios que representan operaciones de compra y venta.
    """
    return [
        {
            'symbol': 'BTC/USDT',
            'side': 'BUY',
            'price': 100.0,
            'amount': 1.0,
            'timestamp': datetime(2024, 1, 1, 10, 0),
            'profit_loss': 10.0,
            'fees': 0.1
        },
        {
            'symbol': 'BTC/USDT',
            'side': 'SELL',
            'price': 110.0,
            'amount': 1.0,
            'timestamp': datetime(2024, 1, 1, 15, 0),
            'profit_loss': -5.0,
            'fees': 0.1
        }
    ]

@pytest.fixture
def sample_backtest_config() -> Dict[str, Any]:
    """
    Proporciona configuración de backtest.

    Define parámetros como balance inicial, comisiones, deslizamiento, tamaño de chunk,
    número máximo de posiciones y configuraciones específicas del exchange y análisis.
    """
    return {
        'backtest': {
            'initial_balance': 10000,
            'commission': 0.001,
            'slippage': 0.0005,
            'chunk_size': 100,
            'max_positions': 3
        },
        'exchange': {
            'name': 'binance',
            'api_key': 'your_api_key',
            'secret_key': 'your_secret_key'
        },
        'analysis': {
            'technical': {
                'sma_periods': [20, 50],
                'rsi_period': 14,
                'macd_fast': 12,
                'macd_slow': 26,
                'macd_signal': 9
            }
        }
    }

@pytest.fixture
def mock_market_data_manager(sample_ohlcv_data: pd.DataFrame, sample_technical_indicators: Any):
    """
    Proporciona un gestor de datos de mercado simulado.

    Simula las funciones de obtención de datos históricos y precios actuales,
    aplicando indicadores técnicos a los datos OHLCV.
    """
    class MockMarketDataManager:
        async def get_historical_data(self, symbol: str, timeframe: str, start_date: str, end_date: str) -> pd.DataFrame:
            df = sample_ohlcv_data.copy()
            return sample_technical_indicators(df)

        async def get_current_price(self, symbol: str) -> float:
            return 100.0

        async def cleanup(self):
            pass

    return MockMarketDataManager()

@pytest.fixture
def mock_decision_engine():
    """
    Proporciona un motor de decisiones simulado.

    Simula el análisis de mercado y retorna una acción de trading.
    """
    class MockDecisionEngine:
        async def analyze_market(self, market_data: pd.DataFrame) -> Dict[str, Any]:
            return {
                'action': 'BUY',
                'amount': 1.0,
                'confidence': 0.8,
                'sentiment_alignment': True
            }

    return MockDecisionEngine()
