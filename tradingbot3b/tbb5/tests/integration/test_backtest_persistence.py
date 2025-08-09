"""
Pruebas de integración para la persistencia de datos en el backtesting.
"""

import pytest
import json
import os
from datetime import datetime
from typing import Dict, Any
import pandas as pd

from core.backtest.engine import BacktestEngine
from utils.error_handling import BacktestError

@pytest.mark.integration
class TestBacktestPersistence:
    """
    Pruebas para la persistencia de datos del backtest.
    Asumen que BacktestEngine implementa (o mockea) métodos como:
      - save_state(state_file, state)
      - load_state(state_file, migrate=False)
      - save_config(config_file)
      - load_config(config_file)
      - save_results(results_file, results)
      - load_results(results_file)
      - save_version(base_dir, version_name, results)
      - load_version(base_dir, version_name)
      - list_versions(base_dir)
    """

    @pytest.fixture
    def temp_results_dir(self, tmpdir):
        """Fixture que proporciona un directorio temporal para guardar resultados."""
        results_dir = tmpdir.mkdir("backtest_results")
        yield str(results_dir)

    @pytest.fixture
    def sample_backtest_state(self):
        """Fixture que proporciona un estado de backtest ejemplo."""
        return {
            'current_balance': 10500.0,
            'open_positions': [
                {
                    'symbol': 'BTC/USDT',
                    'entry_price': 100.0,
                    'amount': 1.0,
                    'timestamp': datetime(2024, 1, 1).isoformat()
                }
            ],
            'last_processed_timestamp': datetime(2024, 1, 1).isoformat(),
            'metrics': {
                'running_pnl': 500.0,
                'max_drawdown': 0.05
            }
        }

    @pytest.mark.asyncio
    async def test_save_load_state(self, temp_results_dir, sample_backtest_state, sample_config):
        """Prueba el guardado y carga del estado del backtest."""
        engine = BacktestEngine(sample_config)

        # Guardar estado
        state_file = os.path.join(temp_results_dir, "backtest_state.json")
        await engine.save_state(state_file, sample_backtest_state)

        # Cargar estado
        loaded_state = await engine.load_state(state_file)

        # Verificar
        assert loaded_state['current_balance'] == sample_backtest_state['current_balance']
        assert len(loaded_state['open_positions']) == len(sample_backtest_state['open_positions'])
        assert loaded_state['metrics']['running_pnl'] == sample_backtest_state['metrics']['running_pnl']

    @pytest.mark.asyncio
    async def test_state_recovery(self, temp_results_dir, sample_config):
        """Prueba la recuperación del estado después de una interrupción."""
        engine = BacktestEngine(sample_config)

        # Primer run
        results_1 = await engine.run(
            symbol='BTC/USDT',
            start_date='2024-01-01',
            end_date='2024-01-03',
            timeframe='1h',
            save_state=True,
            state_dir=temp_results_dir
        )

        # Segundo run continuando desde el estado anterior
        results_2 = await engine.run(
            symbol='BTC/USDT',
            start_date='2024-01-04',
            end_date='2024-01-07',
            timeframe='1h',
            load_state=True,
            state_dir=temp_results_dir
        )

        # Verificar que el balance inicial del segundo coincide con el final del primero
        assert results_2['summary']['initial_balance'] == results_1['summary']['final_balance']

    @pytest.mark.asyncio
    async def test_config_persistence(self, temp_results_dir, sample_config):
        """Prueba la persistencia de la configuración del backtest."""
        engine = BacktestEngine(sample_config)

        # Guardar configuración
        config_file = os.path.join(temp_results_dir, "backtest_config.json")
        await engine.save_config(config_file)

        # Cargar en otro engine
        new_engine = BacktestEngine({})
        await new_engine.load_config(config_file)

        # Confirmar que coincide
        assert new_engine.config['backtest']['initial_balance'] == sample_config['backtest']['initial_balance']

    @pytest.mark.asyncio
    async def test_results_persistence(self, temp_results_dir, sample_config):
        """Prueba la persistencia de resultados del backtest."""
        engine = BacktestEngine(sample_config)

        # Ejecutar backtest y guardar resultados
        results = await engine.run(
            symbol='BTC/USDT',
            start_date='2024-01-01',
            end_date='2024-01-07',
            timeframe='1h'
        )

        results_file = os.path.join(temp_results_dir, "backtest_results.json")
        await engine.save_results(results_file, results)

        # Cargar y verificar
        loaded_results = await engine.load_results(results_file)
        assert loaded_results['summary']['initial_balance'] == results['summary']['initial_balance']
        assert len(loaded_results['trades']) == len(results['trades'])

    @pytest.mark.asyncio
    async def test_data_versioning(self, temp_results_dir, sample_config):
        """Prueba el versionado de datos persistentes."""
        engine = BacktestEngine(sample_config)

        # Ejecutar múltiples versiones
        versions_created = []
        for i in range(3):
            results = await engine.run(
                symbol='BTC/USDT',
                start_date='2024-01-01',
                end_date='2024-01-07',
                timeframe='1h',
                version=f"v{i+1}"
            )
            versions_created.append(f"v{i+1}")
            # Guardar la versión
            await engine.save_version(temp_results_dir, f"v{i+1}", results)

        # Verificar versiones disponibles
        available_versions = await engine.list_versions(temp_results_dir)
        assert set(versions_created) == set(available_versions)

        # Cargar una versión específica
        loaded_results = await engine.load_version(temp_results_dir, "v1")
        assert loaded_results is not None

    @pytest.mark.asyncio
    async def test_partial_state_recovery(self, temp_results_dir, sample_backtest_state, sample_config):
        """Prueba la recuperación parcial del estado."""
        engine = BacktestEngine(sample_config)

        # Guardar un estado parcial
        partial_state = {
            'current_balance': sample_backtest_state['current_balance'],
            'metrics': sample_backtest_state['metrics']
        }
        state_file = os.path.join(temp_results_dir, "partial_state.json")
        await engine.save_state(state_file, partial_state)

        # Cargar estado parcial
        loaded_state = await engine.load_state(state_file)
        assert loaded_state['current_balance'] == partial_state['current_balance']
        assert loaded_state['metrics'] == partial_state['metrics']
        # Verifica que no existan 'open_positions' si no estaba en partial_state
        assert 'open_positions' not in loaded_state

    @pytest.mark.asyncio
    async def test_state_migration(self, temp_results_dir, sample_backtest_state, sample_config):
        """Prueba la migración de estados entre versiones."""
        engine = BacktestEngine(sample_config)

        # Simular un estado antiguo (con campos viejos 'balance'/'positions')
        old_state = {
            'balance': sample_backtest_state['current_balance'],  # Renombrado
            'positions': sample_backtest_state['open_positions'],  # Renombrado
            'timestamp': sample_backtest_state['last_processed_timestamp']
        }

        state_file = os.path.join(temp_results_dir, "old_state.json")
        with open(state_file, 'w', encoding='utf-8') as f:
            json.dump(old_state, f)

        # Cargar y migrar
        loaded_state = await engine.load_state(state_file, migrate=True)
        # Verificar migración
        assert 'current_balance' in loaded_state
        assert 'open_positions' in loaded_state
        assert loaded_state['current_balance'] == old_state['balance']

    @pytest.mark.asyncio
    async def test_concurrent_state_access(self, temp_results_dir, sample_backtest_state, sample_config):
        """Prueba el acceso concurrente al estado."""
        import asyncio

        engine1 = BacktestEngine(sample_config)
        engine2 = BacktestEngine(sample_config)

        state_file = os.path.join(temp_results_dir, "shared_state.json")

        # Guardar estado inicial
        await engine1.save_state(state_file, sample_backtest_state)

        # Función asíncrona para modificar el estado
        async def modify_state(engine, modification):
            state = await engine.load_state(state_file)
            state['current_balance'] += modification
            await engine.save_state(state_file, state)
            return state['current_balance']

        # Ejecutar modificaciones concurrentes
        results = await asyncio.gather(
            modify_state(engine1, 100),
            modify_state(engine2, 200)
        )

        # Verificar que no haya pérdida de datos
        final_state = await engine1.load_state(state_file)
        assert final_state['current_balance'] == sample_backtest_state['current_balance'] + 300
