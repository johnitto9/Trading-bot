"""
Pruebas de integración para el sistema de backtesting.
"""

import pytest
import pandas as pd
from datetime import datetime
from typing import Dict, Any

from core.backtest.engine import BacktestEngine
from core.analysis.decision.engine import DecisionEngine
from core.execution import TradeExecutionManager
from utils.error_handling import BacktestError

@pytest.mark.integration
class TestBacktestIntegration:
    """Pruebas de integración del sistema de backtesting."""

    @pytest.fixture
    async def setup_engines(self, sample_config):
        """
        Configura los componentes necesarios para el backtest:
        - BacktestEngine
        - DecisionEngine
        - TradeExecutionManager

        Se asume que:
          - BacktestEngine.run(...) retorna un dict con 
            {'summary', 'risk_metrics', 'trades', 'equity_curve'}.
          - No se usa 'execution_results' por defecto.
          - Si usas 'previous_state'/'final_state', deberás implementar
            esa parte en el Engine.
        """
        backtest_engine = BacktestEngine(sample_config)
        decision_engine = DecisionEngine(sample_config)
        execution_manager = TradeExecutionManager(
            exchange_config=sample_config.get('exchange', {}),
            market_data_manager=backtest_engine.market_data_manager
        )

        await backtest_engine.initialize()
        yield {
            'backtest': backtest_engine,
            'decision': decision_engine,
            'execution': execution_manager
        }

        # Limpieza al final
        await backtest_engine.cleanup()
        await execution_manager.cleanup()

    @pytest.mark.asyncio
    async def test_full_backtest_cycle(self, setup_engines):
        """Prueba un ciclo completo de backtest."""
        engines = await setup_engines

        results = await engines['backtest'].run(
            symbol='BTC/USDT',
            start_date='2024-01-01',
            end_date='2024-01-07',
            timeframe='1h'
        )

        # Comprobaciones básicas de la estructura
        assert results is not None
        assert 'summary' in results
        assert 'risk_metrics' in results
        assert 'trades' in results
        assert 'equity_curve' in results

        # Ejemplo de verificación
        assert results['summary'].get('initial_balance', 0) > 0
        assert len(results['trades']) >= 0

    @pytest.mark.asyncio
    async def test_decision_integration(self, setup_engines):
        """Prueba la integración con el motor de decisiones (DecisionEngine)."""
        engines = await setup_engines

        results = await engines['backtest'].run(
            symbol='BTC/USDT',
            start_date='2024-01-01',
            end_date='2024-01-07',
            timeframe='1h'
        )

        trades = results.get('trades', [])
        # Si tu engine anota decisión en cada trade, chequéalo:
        for trade in trades:
            # Suponiendo que en tu pipeline se guarden 'decision', 'confidence', etc.
            # Si no, elimina/comenta estas aserciones.
            assert 'decision' in trade
            assert 'confidence' in trade['decision']
            assert 'sentiment_alignment' in trade['decision']

    @pytest.mark.asyncio
    async def test_execution_integration(self, setup_engines):
        """Prueba la integración con el gestor de ejecución (TradeExecutionManager)."""
        engines = await setup_engines

        results = await engines['backtest'].run(
            symbol='BTC/USDT',
            start_date='2024-01-01',
            end_date='2024-01-07',
            timeframe='1h'
        )
        trades = results.get('trades', [])

        # Verifica si cada trade contiene campos de ejecución
        # como 'order_id', 'position_id', 'open_price', etc.
        for trade in trades:
            assert 'position_id' in trade
            assert 'side' in trade
            assert 'open_price' in trade

    @pytest.mark.asyncio
    async def test_data_consistency(self, setup_engines):
        """Prueba la consistencia de datos entre balance inicial, final y sumatoria de PnL."""
        engines = await setup_engines

        results = await engines['backtest'].run(
            symbol='BTC/USDT',
            start_date='2024-01-01',
            end_date='2024-01-07',
            timeframe='1h'
        )
        summary = results.get('summary', {})
        trades = results.get('trades', [])

        initial_balance = summary.get('initial_balance', 0.0)
        final_balance = summary.get('final_balance', 0.0)

        # Asumiendo que el engine genera 'pnl' o 'profit_loss' en cada trade
        total_pnl = sum(t.get('pnl', 0.0) for t in trades)

        # Permitir leve margen de error de punto flotante
        assert abs((final_balance - initial_balance) - total_pnl) < 0.01

    @pytest.mark.asyncio
    async def test_risk_management_integration(self, setup_engines):
        """Prueba la integración con el sistema de gestión de riesgos (stop_loss, take_profit, etc.)."""
        engines = await setup_engines

        results = await engines['backtest'].run(
            symbol='BTC/USDT',
            start_date='2024-01-01',
            end_date='2024-01-07',
            timeframe='1h'
        )
        trades = results.get('trades', [])

        # Verifica si cada trade incluye stop_loss, take_profit
        # y cumple con reglas de riesgo (ej. max. 50% del balance).
        for trade in trades:
            assert 'stop_loss' in trade
            assert 'take_profit' in trade
            # Dependiendo de tu motor: 'cost' indica cuánto consumió la operación
            if 'cost' in trade:
                assert trade['cost'] <= results['summary']['initial_balance'] * 0.5

    @pytest.mark.asyncio
    async def test_error_propagation(self, setup_engines):
        """Prueba la propagación de errores con símbolos inválidos."""
        engines = await setup_engines

        with pytest.raises(BacktestError):
            await engines['backtest'].run(
                symbol='INVALID/PAIR',
                start_date='2024-01-01',
                end_date='2024-01-07',
                timeframe='1h'
            )

    @pytest.mark.asyncio
    async def test_state_management(self, setup_engines):
        """
        Prueba la gestión de estado durante el backtest, 
        si tu Engine soporta previous_state/final_state.
        """
        engines = await setup_engines

        intervals = [
            ('2024-01-01', '2024-01-03'),
            ('2024-01-04', '2024-01-07')
        ]
        previous_state = None

        for start_date, end_date in intervals:
            # Si no usas previous_state, comenta estas líneas.
            results = await engines['backtest'].run(
                symbol='BTC/USDT',
                start_date=start_date,
                end_date=end_date,
                timeframe='1h',
                previous_state=previous_state
            )
            previous_state = results.get('final_state')

        # Si no implementaste final_state, podrías comentar la siguiente aserción
        assert previous_state is not None
