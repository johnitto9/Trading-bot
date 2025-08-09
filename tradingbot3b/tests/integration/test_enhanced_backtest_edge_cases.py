import pytest
import asyncio
import os
os.environ['RISK_DB_URL'] = 'sqlite:///:memory:'
from core.backtest.enhanced_engine import EnhancedBacktestEngine

@pytest.mark.asyncio
async def test_extreme_price_gap_and_volatility(monkeypatch):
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
    # Simulate a price gap and spike in volatility
    async def dummy_get_historical_data(symbol, start, end, timeframe):
        data = {
            'open': [100, 150, 90, 200],
            'high': [110, 160, 100, 210],
            'low': [95, 140, 80, 180],
            'close': [150, 90, 200, 85],
            'volume': [10, 50, 5, 100],
            'rsi': [30, 80, 20, 90],
            'macd': [0.1, -0.5, 1.2, -1.0],
            'macd_signal': [0.05, -0.3, 1.0, -0.8],
            'macd_diff': [0.05, -0.2, 0.2, -0.2],
            'volatility': [0.01, 0.2, 0.05, 0.3],
            'avg_volume': [10, 30, 8, 60],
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
async def test_multi_symbol_multi_timeframe(monkeypatch):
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
    # Simulate different data for different symbols and timeframes
    async def dummy_get_historical_data(symbol, start, end, timeframe):
        if symbol == 'BTC/USDT' and timeframe == '1h':
            data = {'open': [100, 102], 'high': [105, 107], 'low': [99, 101], 'close': [104, 106], 'volume': [10, 12], 'rsi': [50, 52], 'macd': [0.1, 0.2], 'macd_signal': [0.05, 0.1], 'macd_diff': [0.05, 0.1], 'volatility': [0.01, 0.012], 'avg_volume': [10, 11]}
        elif symbol == 'ETH/USDT' and timeframe == '1d':
            data = {'open': [200, 202], 'high': [205, 207], 'low': [199, 201], 'close': [204, 206], 'volume': [20, 22], 'rsi': [60, 62], 'macd': [0.3, 0.4], 'macd_signal': [0.15, 0.2], 'macd_diff': [0.15, 0.2], 'volatility': [0.02, 0.022], 'avg_volume': [20, 21]}
        else:
            data = {'open': [1], 'high': [1], 'low': [1], 'close': [1], 'volume': [1], 'rsi': [1], 'macd': [1], 'macd_signal': [1], 'macd_diff': [1], 'volatility': [1], 'avg_volume': [1]}
        return pd.DataFrame(data)
    engine.market_data.get_historical_data = dummy_get_historical_data
    # BTC/USDT 1h
    result_btc = await engine.run_temporal_cross_validation(
        symbol='BTC/USDT', start_date='2023-01-01', end_date='2023-01-02', timeframe='1h', n_splits=1
    )
    assert 'aggregated' in result_btc
    assert len(result_btc['folds']) == 1
    # ETH/USDT 1d
    result_eth = await engine.run_temporal_cross_validation(
        symbol='ETH/USDT', start_date='2023-01-01', end_date='2023-01-02', timeframe='1d', n_splits=1
    )
    assert 'aggregated' in result_eth
    assert len(result_eth['folds']) == 1
    for result in [result_btc, result_eth]:
        for fold in result['folds']:
            assert 'summary' in fold
            assert 'final_balance' in fold['summary']
            assert isinstance(fold['summary']['final_balance'], (int, float))
