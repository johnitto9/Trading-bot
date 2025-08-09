"""
Pruebas unitarias para los analizadores del backtest.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, Any

from core.backtest.analyzers import PerformanceAnalyzer
from utils.error_handling import BacktestError

class TestPerformanceAnalyzer:
    """Pruebas para el analizador de rendimiento."""

    @pytest.fixture
    def sample_trades(self):
        """Proporciona trades de ejemplo para pruebas."""
        return [
            {
                'timestamp': datetime(2024, 1, 1),
                'type': 'BUY',
                'price': 100,
                'amount': 1,
                'profit_loss': 10
            },
            {
                'timestamp': datetime(2024, 1, 2),
                'type': 'SELL',
                'price': 110,
                'amount': 1,
                'profit_loss': -5
            }
        ]

    @pytest.fixture
    def sample_equity_curve(self):
        """Proporciona una curva de equity de ejemplo."""
        dates = pd.date_range(start='2024-01-01', end='2024-01-10', freq='D')
        return pd.Series(
            [10000 + i * 100 for i in range(len(dates))],
            index=dates
        )

    def test_calculate_trade_metrics(self, sample_trades):
        """Prueba el cálculo de métricas de trading."""
        analyzer = PerformanceAnalyzer()
        metrics = analyzer._calculate_trade_metrics(sample_trades)

        assert metrics.total_trades == len(sample_trades)
        assert metrics.winning_trades >= 0
        assert 0 <= metrics.win_rate <= 1
        assert metrics.profit_factor > 0

    def test_calculate_risk_metrics(self, sample_equity_curve):
        """Prueba el cálculo de métricas de riesgo."""
        analyzer = PerformanceAnalyzer()
        returns = sample_equity_curve.pct_change().dropna()
        metrics = analyzer._calculate_risk_metrics(returns)

        assert isinstance(metrics.sharpe_ratio, float)
        assert isinstance(metrics.sortino_ratio, float)
        assert 0 <= metrics.max_drawdown <= 1
        assert metrics.volatility >= 0

    def test_calculate_drawdown(self, sample_equity_curve):
        """Prueba el cálculo de drawdown."""
        analyzer = PerformanceAnalyzer()
        drawdown = analyzer._calculate_max_drawdown(sample_equity_curve)
        
        assert 0 <= drawdown <= 1
        assert isinstance(drawdown, float)

    def test_statistical_metrics(self, sample_trades):
        """Prueba el cálculo de métricas estadísticas."""
        analyzer = PerformanceAnalyzer()
        metrics = analyzer._calculate_statistical_metrics(sample_trades)

        assert 'mean' in metrics
        assert 'std' in metrics
        assert 'skew' in metrics
        assert 'kurtosis' in metrics

    def test_error_handling(self):
        """Prueba el manejo de errores en el análisis."""
        analyzer = PerformanceAnalyzer()
        
        with pytest.raises(BacktestError):
            analyzer._calculate_trade_metrics([])
        
        with pytest.raises(BacktestError):
            analyzer._calculate_risk_metrics(pd.Series([]))

    def test_result_consistency(self, sample_trades, sample_equity_curve):
        """Prueba la consistencia de los resultados del análisis."""
        analyzer = PerformanceAnalyzer()
        
        # Calcular métricas
        trade_metrics = analyzer._calculate_trade_metrics(sample_trades)
        returns = sample_equity_curve.pct_change().dropna()
        risk_metrics = analyzer._calculate_risk_metrics(returns)
        
        # Verificar coherencia
        total_pnl = sum(trade['profit_loss'] for trade in sample_trades)
        calculated_return = (sample_equity_curve.iloc[-1] - sample_equity_curve.iloc[0]) / sample_equity_curve.iloc[0]
        
        assert abs(total_pnl - (calculated_return * sample_equity_curve.iloc[0])) < 0.01

    @pytest.mark.asyncio
    async def test_analysis_performance(self, sample_trades, sample_equity_curve):
        """Prueba el rendimiento del análisis."""
        analyzer = PerformanceAnalyzer()
        
        # Generar conjunto grande de datos
        large_trades = sample_trades * 1000
        large_equity = pd.concat([sample_equity_curve] * 100)
        
        import time
        start_time = time.time()
        
        # Realizar análisis
        trade_metrics = analyzer._calculate_trade_metrics(large_trades)
        returns = large_equity.pct_change().dropna()
        risk_metrics = analyzer._calculate_risk_metrics(returns)
        
        execution_time = time.time() - start_time
        
        # El análisis no debería tomar más de 1 segundo
        assert execution_time < 1.0