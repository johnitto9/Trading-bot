"""
Pruebas unitarias para la generación y validación de resultados de backtest.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, Any

from core.backtest.engine import BacktestEngine
from utils.error_handling import BacktestError

class TestBacktestResults:
    """Pruebas para los resultados del backtest."""

    @pytest.fixture
    def sample_trades(self):
        """Proporciona trades de ejemplo."""
        return [
            {
                'timestamp': datetime(2024, 1, 1),
                'action': 'BUY',
                'price': 100.0,
                'amount': 1.0,
                'position_id': 'pos_1',
                'order_id': 'order_1',
                'profit_loss': 10.0,
                'execution': {
                    'commission': 0.1,
                    'slippage': 0.05
                }
            },
            {
                'timestamp': datetime(2024, 1, 2),
                'action': 'SELL',
                'price': 110.0,
                'amount': 1.0,
                'position_id': 'pos_1',
                'order_id': 'order_2',
                'profit_loss': -5.0,
                'execution': {
                    'commission': 0.1,
                    'slippage': 0.05
                }
            }
        ]

    @pytest.fixture
    def sample_results(self, sample_trades):
        """Proporciona resultados de ejemplo del backtest."""
        return {
            'summary': {
                'initial_balance': 10000,
                'final_balance': 10050,
                'total_trades': len(sample_trades),
                'winning_trades': 1,
                'losing_trades': 1
            },
            'trades': sample_trades,
            'metrics': {
                'sharpe_ratio': 1.5,
                'max_drawdown': 0.05,
                'profit_factor': 1.2
            }
        }

    def test_results_structure(self, sample_results):
        """Prueba la estructura de los resultados del backtest."""
        required_keys = ['summary', 'trades', 'metrics']
        summary_keys = ['initial_balance', 'final_balance', 'total_trades']
        metrics_keys = ['sharpe_ratio', 'max_drawdown', 'profit_factor']

        # Verificar estructura principal
        for key in required_keys:
            assert key in sample_results

        # Verificar estructura del resumen
        for key in summary_keys:
            assert key in sample_results['summary']

        # Verificar estructura de métricas
        for key in metrics_keys:
            assert key in sample_results['metrics']

    def test_trade_calculations(self, sample_trades):
        """Prueba los cálculos relacionados con las operaciones."""
        # Calcular P&L total
        total_pnl = sum(trade['profit_loss'] for trade in sample_trades)
        commissions = sum(trade['execution']['commission'] for trade in sample_trades)
        slippage = sum(trade['execution']['slippage'] for trade in sample_trades)

        # Verificar que el P&L considera comisiones y slippage
        net_pnl = total_pnl - commissions - slippage
        assert isinstance(net_pnl, float)
        assert net_pnl == pytest.approx(4.7, rel=1e-6)  # 5.0 - 0.2 - 0.1

    def test_metrics_validation(self, sample_results):
        """Prueba la validación de métricas calculadas."""
        metrics = sample_results['metrics']

        # Verificar rangos válidos
        assert -10 <= metrics['sharpe_ratio'] <= 10
        assert 0 <= metrics['max_drawdown'] <= 1
        assert metrics['profit_factor'] > 0

    def test_results_consistency(self, sample_results):
        """Prueba la consistencia interna de los resultados."""
        summary = sample_results['summary']
        trades = sample_results['trades']

        # Verificar totales
        assert summary['total_trades'] == len(trades)
        assert summary['winning_trades'] + summary['losing_trades'] == summary['total_trades']

        # Verificar balance
        total_pnl = sum(trade['profit_loss'] for trade in trades)
        expected_final_balance = summary['initial_balance'] + total_pnl
        assert summary['final_balance'] == pytest.approx(expected_final_balance, rel=1e-6)

    def test_metrics_calculation_accuracy(self, sample_trades):
        """Prueba la precisión de los cálculos de métricas."""
        returns = pd.Series([trade['profit_loss'] for trade in sample_trades])
        
        # Calcular Sharpe Ratio
        excess_returns = returns - 0.02/252  # Asumiendo tasa libre de riesgo anual de 2%
        sharpe = np.sqrt(252) * excess_returns.mean() / excess_returns.std()
        
        # Calcular máximo drawdown
        cumulative = (1 + returns).cumprod()
        running_max = cumulative.expanding().max()
        drawdown = (cumulative - running_max) / running_max
        max_drawdown = abs(drawdown.min())

        # Verificar precisión
        assert -10 <= sharpe <= 10
        assert 0 <= max_drawdown <= 1

    @pytest.mark.asyncio
    async def test_results_generation(self, sample_config):
        """Prueba la generación de resultados del backtest."""
        engine = BacktestEngine(sample_config)
        
        results = await engine.run(
            symbol='BTC/USDT',
            start_date='2024-01-01',
            end_date='2024-01-07',
            timeframe='1h'
        )

        # Verificar resultados generados
        assert results is not None
        assert 'summary' in results
        assert 'trades' in results
        assert 'metrics' in results
        
        # Verificar métricas específicas
        assert results['metrics']['sharpe_ratio'] != 0
        assert results['metrics']['max_drawdown'] >= 0
        assert results['metrics']['profit_factor'] > 0

    def test_edge_cases(self, sample_config):
        """Prueba casos extremos en los resultados."""
        # Caso: Sin trades
        empty_results = {
            'summary': {
                'initial_balance': 10000,
                'final_balance': 10000,
                'total_trades': 0,
                'winning_trades': 0,
                'losing_trades': 0
            },
            'trades': [],
            'metrics': {
                'sharpe_ratio': 0,
                'max_drawdown': 0,
                'profit_factor': 0
            }
        }
        
        assert empty_results['summary']['final_balance'] == empty_results['summary']['initial_balance']
        assert empty_results['metrics']['max_drawdown'] == 0

        # Caso: Todos trades ganadores
        winning_trades = [
            {
                'profit_loss': 10.0,
                'execution': {'commission': 0.1, 'slippage': 0.05}
            }
        ] * 5
        
        total_pnl = sum(trade['profit_loss'] for trade in winning_trades)
        assert total_pnl > 0

        # Caso: Todos trades perdedores
        losing_trades = [
            {
                'profit_loss': -10.0,
                'execution': {'commission': 0.1, 'slippage': 0.05}
            }
        ] * 5
        
        total_pnl = sum(trade['profit_loss'] for trade in losing_trades)
        assert total_pnl < 0

    def test_custom_metrics(self, sample_results):
        """Prueba el cálculo de métricas personalizadas."""
        trades = sample_results['trades']
        
        # Calcular métricas adicionales
        win_rate = sample_results['summary']['winning_trades'] / sample_results['summary']['total_trades']
        avg_win = np.mean([t['profit_loss'] for t in trades if t['profit_loss'] > 0])
        avg_loss = abs(np.mean([t['profit_loss'] for t in trades if t['profit_loss'] < 0]))
        risk_reward = avg_win / avg_loss if avg_loss != 0 else float('inf')
        
        # Verificar métricas
        assert 0 <= win_rate <= 1
        assert avg_win > 0
        assert avg_loss > 0
        assert risk_reward > 0

    @pytest.mark.asyncio
    async def test_serialization(self, sample_results):
        """Prueba la serialización de resultados."""
        import json
        
        # Convertir datetime a string
        serializable_results = {
            **sample_results,
            'trades': [
                {
                    **trade,
                    'timestamp': trade['timestamp'].isoformat()
                }
                for trade in sample_results['trades']
            ]
        }
        
        # Verificar serialización
        try:
            json_str = json.dumps(serializable_results)
            decoded = json.loads(json_str)
            assert decoded['summary'] == sample_results['summary']
        except Exception as e:
            pytest.fail(f"Error en serialización: {str(e)}")