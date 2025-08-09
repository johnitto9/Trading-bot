"""
Pruebas unitarias para el analizador de rendimiento.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Any

from core.backtest.analyzers import PerformanceAnalyzer

@pytest.fixture
def sample_trades() -> List[Dict[str, Any]]:
    """Fixture que proporciona operaciones de prueba."""
    return [
        {
            'timestamp': datetime(2024, 1, 1),
            'execution': {
                'action': 'BUY',
                'price': 100,
                'amount': 1,
                'profit_loss': 10
            }
        },
        {
            'timestamp': datetime(2024, 1, 2),
            'execution': {
                'action': 'SELL',
                'price': 110,
                'amount': 1,
                'profit_loss': -5
            }
        }
    ]

@pytest.fixture
def sample_balance_history() -> List[Dict[str, Any]]:
    """Fixture que proporciona historial de balance de prueba."""
    dates = pd.date_range(start='2024-01-01', end='2024-01-10', freq='1D')
    return [
        {
            'timestamp': date,
            'balance': 10000 + i * 100
        }
        for i, date in enumerate(dates)
    ]

@pytest.mark.asyncio
async def test_analyze_performance(sample_trades, sample_balance_history):
    """Prueba el análisis completo de rendimiento."""
    analyzer = PerformanceAnalyzer()
    
    results = await analyzer.analyze(
        trades=sample_trades,
        balance_history=sample_balance_history,
        initial_balance=10000,
        final_balance=11000
    )
    
    assert results is not None
    assert 'summary' in results
    assert 'trade_metrics' in results
    assert 'risk_metrics' in results

@pytest.mark.asyncio
async def test_calculate_trade_metrics(sample_trades):
    """Prueba el cálculo de métricas de trading."""
    analyzer = PerformanceAnalyzer()
    df_trades = pd.DataFrame(sample_trades)
    
    metrics = analyzer._calculate_trade_metrics(df_trades)
    assert metrics is not None
    assert metrics.total_trades == len(sample_trades)
    assert metrics.winning_trades >= 0
    assert metrics.losing_trades >= 0

@pytest.mark.asyncio
async def test_calculate_risk_metrics(sample_balance_history):
    """Prueba el cálculo de métricas de riesgo."""
    analyzer = PerformanceAnalyzer()
    df_balance = pd.DataFrame(sample_balance_history)
    returns = analyzer._calculate_returns(df_balance)
    
    metrics = analyzer._calculate_risk_metrics(returns, risk_free_rate=0.02)
    assert metrics is not None
    assert metrics.max_drawdown >= 0
    assert isinstance(metrics.sharpe_ratio, float)
    assert isinstance(metrics.sortino_ratio, float)

@pytest.mark.asyncio
async def test_drawdown_analysis(sample_balance_history):
    """Prueba el análisis de drawdowns."""
    analyzer = PerformanceAnalyzer()
    df_balance = pd.DataFrame(sample_balance_history)
    
    drawdown_analysis = analyzer._analyze_drawdowns(df_balance)
    assert drawdown_analysis is not None
    assert 'max_drawdown' in drawdown_analysis
    assert 'avg_drawdown' in drawdown_analysis

@pytest.mark.asyncio
async def test_equity_curve_preparation(sample_balance_history):
    """Prueba la preparación de la curva de equity."""
    analyzer = PerformanceAnalyzer()
    df_balance = pd.DataFrame(sample_balance_history)
    
    equity_curve = analyzer._prepare_equity_curve(df_balance)
    assert isinstance(equity_curve, list)
    assert len(equity_curve) == len(sample_balance_history)
    assert all('timestamp' in point and 'balance' in point for point in equity_curve)

@pytest.mark.asyncio
async def test_trade_distribution_analysis(sample_trades):
    """Prueba el análisis de distribución de trades."""
    analyzer = PerformanceAnalyzer()
    df_trades = pd.DataFrame(sample_trades)
    
    distribution = analyzer._analyze_trade_distribution(df_trades)
    assert distribution is not None
    assert 'profit_distribution' in distribution