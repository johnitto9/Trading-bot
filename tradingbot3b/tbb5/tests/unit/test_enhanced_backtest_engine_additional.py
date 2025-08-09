import pytest
import asyncio
import os
os.environ['RISK_DB_URL'] = 'sqlite:///:memory:'
from core.backtest.enhanced_engine import EnhancedBacktestEngine

@pytest.mark.asyncio
async def test_enhanced_backtest_handles_empty_data(monkeypatch):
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
    monkeypatch.setattr('core.risk.ai_risk_analyzer.AIRiskAnalyzer', lambda cfg: DummyAIRiskAnalyzer())
    monkeypatch.setattr('core.risk.repository.RiskRepository', lambda cfg: DummyRiskRepository())
    engine = EnhancedBacktestEngine(config)
    # Patch market data to return empty DataFrame
    import pandas as pd
    async def dummy_get_historical_data(symbol, start, end, timeframe):
        return pd.DataFrame()
    engine.market_data.get_historical_data = dummy_get_historical_data
    result = await engine.run_temporal_cross_validation(
        symbol='BTC/USDT', start_date='2023-01-01', end_date='2023-01-04', timeframe='1d', n_splits=2
    )
    assert result == {} or 'aggregated' in result

@pytest.mark.asyncio
async def test_enhanced_backtest_ai_error_handling(monkeypatch):
    config = {
        'backtest': {'initial_balance': 10000},
        'ai_risk': {'model': 'mock'},
        'analysis': {'use_news': False}
    }
    class DummyAIRiskAnalyzer:
        async def analyze_risk(self, data):
            raise Exception('AI failure!')
    class DummyRiskRepository:
        async def add_risk_metrics(self, metrics):
            return 1
    monkeypatch.setattr('core.risk.ai_risk_analyzer.AIRiskAnalyzer', lambda cfg: DummyAIRiskAnalyzer())
    monkeypatch.setattr('core.risk.repository.RiskRepository', lambda cfg: DummyRiskRepository())
    engine = EnhancedBacktestEngine(config)
    import pandas as pd
    async def dummy_get_historical_data(symbol, start, end, timeframe):
        data = {
            'open': [100, 102],
            'high': [102, 104],
            'low': [99, 101],
            'close': [101, 103],
            'volume': [10, 12],
            'rsi': [50, 52],
            'macd': [0.1, 0.2],
            'macd_signal': [0.05, 0.1],
            'macd_diff': [0.05, 0.1],
            'volatility': [0.01, 0.012],
            'avg_volume': [10, 11],
        }
        return pd.DataFrame(data)
    engine.market_data.get_historical_data = dummy_get_historical_data
    result = await engine.run_temporal_cross_validation(
        symbol='BTC/USDT', start_date='2023-01-01', end_date='2023-01-02', timeframe='1d', n_splits=1
    )
    assert 'folds' in result
    for fold in result['folds']:
        assert 'summary' in fold
        assert 'final_balance' in fold['summary']
        # Should gracefully handle AI error
        assert fold['summary']['final_balance'] == 10000

@pytest.mark.asyncio
async def test_enhanced_backtest_decision_engine_error(monkeypatch):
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
    class DummyDecisionEngine:
        async def analyze_market(self, market_data, ai_risk=None):
            raise Exception('Decision engine failure!')
    monkeypatch.setattr('core.risk.ai_risk_analyzer.AIRiskAnalyzer', lambda cfg: DummyAIRiskAnalyzer())
    monkeypatch.setattr('core.risk.repository.RiskRepository', lambda cfg: DummyRiskRepository())
    # Patch the engine's decision_engine after instantiation
    engine = EnhancedBacktestEngine(config)
    engine.decision_engine = DummyDecisionEngine()
    import pandas as pd
    async def dummy_get_historical_data(symbol, start, end, timeframe):
        data = {
            'open': [100, 102],
            'high': [102, 104],
            'low': [99, 101],
            'close': [101, 103],
            'volume': [10, 12],
            'rsi': [50, 52],
            'macd': [0.1, 0.2],
            'macd_signal': [0.05, 0.1],
            'macd_diff': [0.05, 0.1],
            'volatility': [0.01, 0.012],
            'avg_volume': [10, 11],
        }
        return pd.DataFrame(data)
    engine.market_data.get_historical_data = dummy_get_historical_data
    result = await engine.run_temporal_cross_validation(
        symbol='BTC/USDT', start_date='2023-01-01', end_date='2023-01-02', timeframe='1d', n_splits=1
    )
    assert 'folds' in result
    for fold in result['folds']:
        assert 'summary' in fold
        assert 'final_balance' in fold['summary']
        assert fold['summary']['final_balance'] == 10000
