import pytest
import asyncio
import os
os.environ['RISK_DB_URL'] = 'sqlite:///:memory:'
from core.backtest.enhanced_engine import EnhancedBacktestEngine

@pytest.mark.asyncio
async def test_enhanced_backtest_ai_pipeline(monkeypatch):
    # Minimal config for AI-driven backtest
    config = {
        'backtest': {
            'initial_balance': 10000,
            'max_positions': 2,
            'max_exposure': 0.5,
        },
        'ai_risk': {
            'model': 'mock',  # Use a mock or test model
        },
        'analysis': {
            'use_news': False,
        }
    }
    # Patch AI and DB layers for test isolation
    class DummyAIRiskAnalyzer:
        async def analyze_risk(self, data):
            return {'risk_level': 'LOW', 'score': 0.1}
    class DummyRiskRepository:
        async def add_risk_metrics(self, metrics):
            return 1
    monkeypatch.setattr('core.risk.ai_risk_analyzer.AIRiskAnalyzer', lambda cfg: DummyAIRiskAnalyzer())
    monkeypatch.setattr('core.risk.repository.RiskRepository', lambda cfg: DummyRiskRepository())

    engine = EnhancedBacktestEngine(config)

    # Patch market data to return a small DataFrame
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
        df = pd.DataFrame(data)
        return df
    engine.market_data.get_historical_data = dummy_get_historical_data

    # Run the AI-driven pipeline (single fold)
    result = await engine.run_temporal_cross_validation(
        symbol='BTC/USDT',
        start_date='2023-01-01',
        end_date='2023-01-04',
        timeframe='1d',
        n_splits=2
    )
    assert 'aggregated' in result
    assert len(result['folds']) == 2
    for fold in result['folds']:
        assert 'summary' in fold
        assert 'final_balance' in fold['summary']

@pytest.mark.asyncio
async def test_enhanced_backtest_monte_carlo(monkeypatch):
    config = {
        'backtest': {
            'initial_balance': 10000,
            'max_positions': 2,
            'max_exposure': 0.5,
        },
        'ai_risk': {
            'model': 'mock',
        },
        'analysis': {
            'use_news': False,
        }
    }
    class DummyAIRiskAnalyzer:
        async def analyze_risk(self, data):
            return {'risk_level': 'LOW', 'score': 0.1}
    class DummyRiskRepository:
        async def add_risk_metrics(self, metrics):
            return 1
    monkeypatch.setattr('core.risk.ai_risk_analyzer.AIRiskAnalyzer', lambda cfg: DummyAIRiskAnalyzer())
    monkeypatch.setattr('core.risk.repository.RiskRepository', lambda cfg: DummyRiskRepository())
    engine = EnhancedBacktestEngine(config)
    import pandas as pd
    async def dummy_get_historical_data(symbol, start, end, timeframe):
        data = {
            'open': [100, 102, 101, 103, 104],
            'high': [102, 104, 103, 105, 106],
            'low': [99, 101, 100, 102, 103],
            'close': [101, 103, 102, 104, 105],
            'volume': [10, 12, 11, 13, 14],
            'rsi': [50, 52, 51, 53, 54],
            'macd': [0.1, 0.2, 0.15, 0.25, 0.22],
            'macd_signal': [0.05, 0.1, 0.08, 0.12, 0.11],
            'macd_diff': [0.05, 0.1, 0.07, 0.13, 0.11],
            'volatility': [0.01, 0.012, 0.011, 0.013, 0.012],
            'avg_volume': [10, 11, 11, 12, 13],
        }
        return pd.DataFrame(data)
    engine.market_data.get_historical_data = dummy_get_historical_data
    result = await engine.run_monte_carlo(
        symbol='BTC/USDT',
        start_date='2023-01-01',
        end_date='2023-01-05',
        timeframe='1d',
        n_simulations=3
    )
    assert 'aggregated' in result
    assert len(result['folds']) == 3
    for fold in result['folds']:
        assert 'summary' in fold
        assert 'final_balance' in fold['summary']
