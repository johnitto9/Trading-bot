import pytest
import asyncio
import os
import random
from core.backtest.enhanced_engine import EnhancedBacktestEngine

@pytest.mark.asyncio
async def test_stress_thousands_of_bars(monkeypatch):
    config = {
        'backtest': {'initial_balance': 10000},
        'ai_risk': {'model': 'mock'},
        'analysis': {'use_news': False}
    }
    # Dummy AI and DB for speed
    class DummyAIRiskAnalyzer:
        async def analyze_risk(self, data):
            return {'risk_level': 'LOW', 'score': 0.1}
    class DummyRiskRepository:
        async def add_risk_metrics(self, metrics):
            return 1
    class DummyRiskManager:
        async def evaluate_market_risk(self, *args, **kwargs):
            return {'market_risk': 'LOW'}
    monkeypatch.setattr('core.risk.ai_risk_analyzer.AIRiskAnalyzer', lambda cfg: DummyAIRiskAnalyzer())
    monkeypatch.setattr('core.risk.repository.RiskRepository', lambda cfg: DummyRiskRepository())
    engine = EnhancedBacktestEngine(config)
    engine.risk_manager = DummyRiskManager()
    import pandas as pd
    # Simulate 10,000 bars with random walk and noise
    async def dummy_get_historical_data(symbol, start, end, timeframe):
        n = 10000
        prices = [100]
        for _ in range(n-1):
            prices.append(prices[-1] + random.uniform(-2, 2))
        data = {
            'open': prices,
            'high': [p + random.uniform(0, 3) for p in prices],
            'low': [p - random.uniform(0, 3) for p in prices],
            'close': [p + random.uniform(-1, 1) for p in prices],
            'volume': [random.randint(1, 100) for _ in range(n)],
            'rsi': [random.uniform(10, 90) for _ in range(n)],
            'macd': [random.uniform(-2, 2) for _ in range(n)],
            'macd_signal': [random.uniform(-2, 2) for _ in range(n)],
            'macd_diff': [random.uniform(-1, 1) for _ in range(n)],
            'volatility': [random.uniform(0.01, 0.05) for _ in range(n)],
            'avg_volume': [random.randint(1, 100) for _ in range(n)],
        }
        return pd.DataFrame(data)
    engine.market_data.get_historical_data = dummy_get_historical_data
    result = await engine.run_temporal_cross_validation(
        symbol='BTC/USDT', start_date='2023-01-01', end_date='2025-01-01', timeframe='1m', n_splits=5
    )
    assert 'aggregated' in result
    assert len(result['folds']) == 5
    for fold in result['folds']:
        assert 'summary' in fold
        assert 'final_balance' in fold['summary']
        assert isinstance(fold['summary']['final_balance'], (int, float))

@pytest.mark.asyncio
async def test_missing_and_non_numeric_data(monkeypatch):
    config = {
        'backtest': {'initial_balance': 10000},
        'ai_risk': {'model': 'mock'},
        'analysis': {'use_news': False}
    }
    class DummyAIRiskAnalyzer:
        async def analyze_risk(self, data):
            return {'risk_level': 'LOW', 'score': 0.1}
    class DummyRiskRepository:
        async def add_risk_metrics(self, metrics):
            return 1
    class DummyRiskManager:
        async def evaluate_market_risk(self, *args, **kwargs):
            return {'market_risk': 'LOW'}
    monkeypatch.setattr('core.risk.ai_risk_analyzer.AIRiskAnalyzer', lambda cfg: DummyAIRiskAnalyzer())
    monkeypatch.setattr('core.risk.repository.RiskRepository', lambda cfg: DummyRiskRepository())
    engine = EnhancedBacktestEngine(config)
    engine.risk_manager = DummyRiskManager()
    import pandas as pd
    # Simulate missing and non-numeric data
    async def dummy_get_historical_data(symbol, start, end, timeframe):
        data = {
            'open': [100, None, 102, 'bad'],
            'high': [105, 107, None, 109],
            'low': [99, 101, 103, 105],
            'close': [104, 106, 108, None],
            'volume': [10, 12, None, 14],
            'rsi': [50, None, 52, 'bad'],
            'macd': [0.1, 0.2, None, 0.4],
            'macd_signal': [0.05, 0.1, 0.15, 0.2],
            'macd_diff': [0.05, 0.1, 0.15, 0.2],
            'volatility': [0.01, None, 0.012, 0.013],
            'avg_volume': [10, 11, 12, 13],
        }
        return pd.DataFrame(data)
    engine.market_data.get_historical_data = dummy_get_historical_data
    result = await engine.run_temporal_cross_validation(
        symbol='BTC/USDT', start_date='2023-01-01', end_date='2023-01-04', timeframe='1d', n_splits=2
    )
    assert 'aggregated' in result
    assert len(result['folds']) == 2
    for fold in result['folds']:
        assert 'summary' in fold
        assert 'final_balance' in fold['summary']
        assert isinstance(fold['summary']['final_balance'], (int, float))

@pytest.mark.asyncio
async def test_fullstack_with_real_ai_and_db():
    """
    This test runs the EnhancedBacktestEngine with real AI and DB (remove monkeypatches).
    It requires:
      - A real DB configured by RISK_DB_URL (e.g. PostgreSQL or SQLite file)
      - The real AIRiskAnalyzer to be available and functional
    """
    config = {
        'backtest': {'initial_balance': 10000},
        'ai_risk': {'model': 'real'}, # Use real model config
        'analysis': {'use_news': False}
    }
    # Do NOT patch AI/DB: use real stack
    engine = EnhancedBacktestEngine(config)
    # Use a small, valid DataFrame for real run
    import pandas as pd
    async def dummy_get_historical_data(symbol, start, end, timeframe):
        data = {
            'open': [100, 102, 101, 103],
            'high': [102, 104, 103, 105],
            'low': [99, 101, 100, 102],
            'close': [101, 103, 102, 104],
            'volume': [10, 12, 11, 13],
            'rsi': [50, 52, 51, 53],
            'macd': [0.1, 0.2, 0.15, 0.25],
            'macd_signal': [0.05, 0.1, 0.08, 0.12],
            'macd_diff': [0.05, 0.1, 0.07, 0.13],
            'volatility': [0.01, 0.012, 0.011, 0.013],
            'avg_volume': [10, 11, 11, 12],
        }
        return pd.DataFrame(data)
    engine.market_data.get_historical_data = dummy_get_historical_data
    result = await engine.run_temporal_cross_validation(
        symbol='BTC/USDT', start_date='2023-01-01', end_date='2023-01-04', timeframe='1d', n_splits=2
    )
    assert 'aggregated' in result
    assert len(result['folds']) == 2
    for fold in result['folds']:
        assert 'summary' in fold
        assert 'final_balance' in fold['summary']
        assert isinstance(fold['summary']['final_balance'], (int, float))
