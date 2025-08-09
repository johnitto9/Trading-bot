import pytest
import asyncio
import os
os.environ['RISK_DB_URL'] = 'sqlite:///:memory:'
from core.backtest.enhanced_engine import EnhancedBacktestEngine

@pytest.mark.asyncio
async def test_integration_end_to_end_trading_loop(monkeypatch):
    config = {
        'backtest': {
            'initial_balance': 10000,
            'max_positions': 3,
            'max_exposure': 0.8,
        },
        'ai_risk': {
            'model': 'mock',
        },
        'analysis': {
            'use_news': False,
        }
    }
    # Dummy AI and DB
    class DummyAIRiskAnalyzer:
        async def analyze_risk(self, data):
            # Simulate variable risk
            ts = data.get('timestamp', '')
            if ts and int(ts[-1]) % 2 == 0:
                return {'risk_level': 'HIGH', 'score': 0.9}
            return {'risk_level': 'LOW', 'score': 0.1}
    class DummyRiskRepository:
        async def add_risk_metrics(self, metrics):
            return 1
    monkeypatch.setattr('core.risk.ai_risk_analyzer.AIRiskAnalyzer', lambda cfg: DummyAIRiskAnalyzer())
    monkeypatch.setattr('core.risk.repository.RiskRepository', lambda cfg: DummyRiskRepository())
    engine = EnhancedBacktestEngine(config)
    # Patch risk_manager to avoid NoneType error
    class DummyRiskManager:
        async def evaluate_market_risk(self, *args, **kwargs):
            return {'market_risk': 'LOW'}
    engine.risk_manager = DummyRiskManager()
    # Patch market data for multi-symbol, volatility, and edge scenarios
    import pandas as pd
    async def dummy_get_historical_data(symbol, start, end, timeframe):
        # Simulate 10 bars, alternating volatility, and price jumps
        data = {
            'open': [100 + i*2 for i in range(10)],
            'high': [102 + i*2 for i in range(10)],
            'low': [99 + i*2 for i in range(10)],
            'close': [101 + i*2 + (5 if i % 3 == 0 else 0) for i in range(10)],
            'volume': [10 + i*3 if i % 2 == 0 else 5 for i in range(10)],
            'rsi': [50 + (i%5)*2 for i in range(10)],
            'macd': [0.1*i for i in range(10)],
            'macd_signal': [0.05*i for i in range(10)],
            'macd_diff': [0.05*i for i in range(10)],
            'volatility': [0.01 + 0.01*(i%2) for i in range(10)],
            'avg_volume': [10 + i for i in range(10)],
        }
        return pd.DataFrame(data)
    engine.market_data.get_historical_data = dummy_get_historical_data
    # End-to-end trading loop: run Monte Carlo and cross-validation
    result_mc = await engine.run_monte_carlo(
        symbol='BTC/USDT', start_date='2023-01-01', end_date='2023-01-10', timeframe='1d', n_simulations=5
    )
    result_cv = await engine.run_temporal_cross_validation(
        symbol='BTC/USDT', start_date='2023-01-01', end_date='2023-01-10', timeframe='1d', n_splits=3
    )
    # Validate Monte Carlo
    assert 'aggregated' in result_mc
    assert len(result_mc['folds']) == 5
    for fold in result_mc['folds']:
        assert 'summary' in fold
        assert 'final_balance' in fold['summary']
    # Validate CV
    assert 'aggregated' in result_cv
    assert len(result_cv['folds']) == 3
    for fold in result_cv['folds']:
        assert 'summary' in fold
        assert 'final_balance' in fold['summary']
    # Scenario coverage: ensure engine runs through all bars, all folds, and returns valid summary metrics for each scenario
    for fold in result_mc['folds'] + result_cv['folds']:
        assert isinstance(fold['summary']['final_balance'], (int, float))
        assert 'total_return' in fold['summary']
        assert 'win_rate' in fold['summary']
