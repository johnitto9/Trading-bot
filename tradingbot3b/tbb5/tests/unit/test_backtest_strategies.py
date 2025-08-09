"""
Pruebas unitarias para las estrategias de backtest.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, Any, List

from core.backtest.engine import BacktestEngine
from core.analysis.decision.strategies import BaseStrategy, TrendStrategy
from utils.error_handling import BacktestError

class TestBacktestStrategies:
    """Pruebas para las estrategias utilizadas en backtest."""

    @pytest.fixture(autouse=True)
    def setup(self):
        """Configuración inicial para todas las pruebas."""
        dates = pd.date_range(start='2024-01-01', periods=5, freq='D')
        self.market_data = pd.DataFrame({
            'open': [100, 101, 102, 103, 104],
            'high': [105, 106, 107, 108, 109],
            'low': [95, 96, 97, 98, 99],
            'close': [101, 102, 103, 104, 105],
            'volume': [1000, 1100, 1200, 1300, 1400],
            'sma_20': [100, 101, 102, 103, 104],
            'sma_50': [99, 100, 101, 102, 103],
            'rsi_14': [45, 55, 65, 45, 55]
        }, index=dates)

    @pytest.mark.asyncio
    async def test_trend_strategy_signals(self, sample_config: Dict[str, Any]):
        """Prueba la generación de señales de la estrategia de tendencia."""
        strategy = TrendStrategy(sample_config)
        
        signals = await strategy.generate_signals(self.market_data)
        
        assert isinstance(signals, dict)
        assert 'action' in signals
        assert signals['action'] in ['BUY', 'SELL', 'HOLD']
        assert 'confidence' in signals
        assert 0 <= signals['confidence'] <= 1

    @pytest.mark.asyncio
    async def test_strategy_validation(self, sample_config: Dict[str, Any]):
        """Prueba la validación de estrategias."""
        engine = BacktestEngine(sample_config)
        
        class InvalidStrategy(BaseStrategy):
            pass

        with pytest.raises(NotImplementedError):
            await engine.run(
                symbol='BTC/USDT',
                start_date='2024-01-01',
                end_date='2024-01-07',
                timeframe='1h',
                strategy=InvalidStrategy(sample_config)
            )

    @pytest.mark.asyncio
    async def test_multiple_strategies(self, sample_config: Dict[str, Any]):
        """Prueba la ejecución de múltiples estrategias."""
        engine = BacktestEngine(sample_config)
        strategies = [
            TrendStrategy(sample_config),
            # Agregar más estrategias aquí cuando se implementen
        ]

        results = []
        for strategy in strategies:
            result = await engine.run(
                symbol='BTC/USDT',
                start_date='2024-01-01',
                end_date='2024-01-07',
                timeframe='1h',
                strategy=strategy
            )
            results.append(result)

        for result in results:
            assert result is not None
            assert 'trades' in result
            assert 'metrics' in result

    @pytest.mark.asyncio
    async def test_strategy_parameters(self, sample_config: Dict[str, Any]):
        """Prueba diferentes parámetros de estrategia."""
        strategy = TrendStrategy(sample_config)
        
        params = [
            {'sma_short': 10, 'sma_long': 30},
            {'sma_short': 20, 'sma_long': 50},
            {'sma_short': 5, 'sma_long': 20}
        ]

        for param in params:
            strategy.update_parameters(param)
            signals = await strategy.generate_signals(self.market_data)
            assert signals is not None
            assert 'action' in signals

    @pytest.mark.asyncio
    async def test_strategy_risk_management(self, sample_config: Dict[str, Any]):
        """Prueba la gestión de riesgos en las estrategias."""
        strategy = TrendStrategy(sample_config)
        
        signals = await strategy.generate_signals(self.market_data)
        
        if signals['action'] != 'HOLD':
            assert 'stop_loss' in signals
            assert 'take_profit' in signals
            assert signals['stop_loss'] < signals['take_profit']

    @pytest.mark.asyncio
    async def test_strategy_performance_metrics(self, sample_config: Dict[str, Any]):
        """Prueba las métricas de rendimiento de las estrategias."""
        engine = BacktestEngine(sample_config)
        strategy = TrendStrategy(sample_config)
        
        results = await engine.run(
            symbol='BTC/USDT',
            start_date='2024-01-01',
            end_date='2024-01-07',
            timeframe='1h',
            strategy=strategy
        )
        
        assert 'strategy_metrics' in results
        assert 'win_rate' in results['strategy_metrics']
        assert 'profit_factor' in results['strategy_metrics']

    @pytest.mark.asyncio
    async def test_strategy_optimization(self, sample_config: Dict[str, Any]):
        """Prueba la optimización de parámetros de estrategia."""
        strategy = TrendStrategy(sample_config)
        
        param_grid = {
            'sma_short': [10, 20, 30],
            'sma_long': [30, 40, 50]
        }
        
        best_params = await strategy.optimize(
            self.market_data,
            param_grid,
            metric='sharpe_ratio'
        )
        
        assert isinstance(best_params, dict)
        assert 'sma_short' in best_params
        assert 'sma_long' in best_params

    @pytest.mark.asyncio
    async def test_strategy_data_validation(self, sample_config: Dict[str, Any]):
        """Prueba la validación de datos de entrada en la estrategia."""
        strategy = TrendStrategy(sample_config)
        
        # Datos inválidos
        invalid_data = pd.DataFrame({
            'close': [100, 101, 102],  # Faltan columnas requeridas
        })
        
        with pytest.raises(ValueError):
            await strategy.generate_signals(invalid_data)

        # Datos válidos
        signals = await strategy.generate_signals(self.market_data)
        assert signals is not None