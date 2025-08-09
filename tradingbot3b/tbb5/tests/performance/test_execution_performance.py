"""
Pruebas de rendimiento para la ejecución del backtest.
"""

import pytest
import time
import asyncio
import psutil
import os
from datetime import datetime, timedelta
from typing import Dict, Any

from core.backtest.engine import BacktestEngine
from utils.error_handling import BacktestError

@pytest.mark.performance
class TestBacktestPerformance:
    """Pruebas de rendimiento para el motor de backtest."""

    @pytest.fixture
    def backtest_params(self) -> Dict[str, Any]:
        """Fixture con parámetros configurables del backtest."""
        return {
            'symbol': 'BTC/USDT',
            'timeframe': '1h',
            'start_date': '2024-01-01',
            'end_date': '2024-01-31',
            'initial_balance': 10000,
            'commission': 0.001,
            'slippage': 0.0005
        }

    @pytest.mark.asyncio
    async def test_timeframe_performance(self, sample_backtest_config, mock_market_data_manager):
        """Prueba el rendimiento con diferentes timeframes."""
        timeframes = ['1m', '5m', '15m', '30m', '1h', '4h']
        results = {}

        for timeframe in timeframes:
            engine = BacktestEngine(sample_backtest_config)
            engine.market_data_manager = mock_market_data_manager

            start_time = time.time()
            await engine.run(
                symbol='BTC/USDT',
                start_date='2024-01-01',
                end_date='2024-01-07',  # Una semana de datos
                timeframe=timeframe
            )
            execution_time = time.time() - start_time
            results[timeframe] = execution_time

            # Verificar que el tiempo de ejecución sea proporcional al timeframe
            expected_datapoints = {
                '1m': 10080,  # 7 días * 24 horas * 60 minutos
                '5m': 2016,
                '15m': 672,
                '30m': 336,
                '1h': 168,
                '4h': 42
            }
            
            max_time_per_point = 0.01  # 10ms por punto de datos
            assert execution_time < expected_datapoints[timeframe] * max_time_per_point

            await engine.cleanup()

    @pytest.mark.asyncio
    async def test_parameter_impact(self, backtest_params, mock_market_data_manager):
        """Prueba el impacto de diferentes parámetros en el rendimiento."""
        variations = [
            {'initial_balance': 1000},
            {'initial_balance': 100000},
            {'commission': 0.0005},
            {'commission': 0.002},
            {'slippage': 0.0001},
            {'slippage': 0.001}
        ]

        base_config = {
            'backtest': backtest_params,
            'market_data': {'type': 'mock'}
        }

        for variation in variations:
            modified_config = base_config.copy()
            modified_config['backtest'].update(variation)
            
            engine = BacktestEngine(modified_config)
            engine.market_data_manager = mock_market_data_manager

            start_time = time.time()
            results = await engine.run(
                symbol=backtest_params['symbol'],
                start_date=backtest_params['start_date'],
                end_date=backtest_params['end_date'],
                timeframe=backtest_params['timeframe']
            )
            execution_time = time.time() - start_time

            # Verificar que los cambios de parámetros no afecten significativamente el rendimiento
            assert execution_time < 60  # No más de 60 segundos por configuración
            await engine.cleanup()

    @pytest.mark.asyncio
    async def test_date_range_scaling(self, backtest_params, mock_market_data_manager):
        """Prueba el escalado del rendimiento con diferentes rangos de fechas."""
        date_ranges = [
            ('2024-01-01', '2024-01-07'),  # 1 semana
            ('2024-01-01', '2024-01-31'),  # 1 mes
            ('2024-01-01', '2024-03-31'),  # 3 meses
            ('2024-01-01', '2024-06-30')   # 6 meses
        ]

        for start_date, end_date in date_ranges:
            engine = BacktestEngine({
                'backtest': {**backtest_params, 'start_date': start_date, 'end_date': end_date}
            })
            engine.market_data_manager = mock_market_data_manager

            start_time = time.time()
            await engine.run(
                symbol=backtest_params['symbol'],
                start_date=start_date,
                end_date=end_date,
                timeframe=backtest_params['timeframe']
            )
            execution_time = time.time() - start_time

            # Calcular tiempo máximo esperado basado en el rango de fechas
            days_difference = (
                datetime.strptime(end_date, '%Y-%m-%d') - 
                datetime.strptime(start_date, '%Y-%m-%d')
            ).days
            max_allowed_time = days_difference * 0.5  # 0.5 segundos por día

            assert execution_time < max_allowed_time
            await engine.cleanup()

    @pytest.mark.asyncio
    async def test_memory_scaling(self, backtest_params, mock_market_data_manager):
        """Prueba el uso de memoria con diferentes configuraciones."""
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss

        # Probar diferentes tamaños de datos
        timeframes = ['1m', '5m', '15m', '30m', '1h', '4h']
        memory_usage = {}

        for timeframe in timeframes:
            engine = BacktestEngine({
                'backtest': {**backtest_params, 'timeframe': timeframe}
            })
            engine.market_data_manager = mock_market_data_manager

            await engine.run(
                symbol=backtest_params['symbol'],
                start_date=backtest_params['start_date'],
                end_date=backtest_params['end_date'],
                timeframe=timeframe
            )

            current_memory = process.memory_info().rss
            memory_usage[timeframe] = (current_memory - initial_memory) / 1024 / 1024  # MB
            
            # Verificar que el uso de memoria sea proporcional al timeframe
            assert memory_usage[timeframe] < 500  # No más de 500MB por timeframe
            await engine.cleanup()

    @pytest.mark.asyncio
    async def test_error_handling_performance(self, backtest_params, mock_market_data_manager):
        """Prueba el rendimiento del manejo de errores."""
        engine = BacktestEngine({
            'backtest': backtest_params
        })
        engine.market_data_manager = mock_market_data_manager

        # Prueba con datos inválidos
        invalid_configs = [
            {'timeframe': 'invalid'},
            {'symbol': 'INVALID/PAIR'},
            {'start_date': 'invalid_date'},
            {'end_date': '2023-13-45'}
        ]

        for invalid_config in invalid_configs:
            start_time = time.time()
            test_params = backtest_params.copy()
            test_params.update(invalid_config)

            with pytest.raises(BacktestError):
                await engine.run(
                    symbol=test_params.get('symbol', backtest_params['symbol']),
                    start_date=test_params.get('start_date', backtest_params['start_date']),
                    end_date=test_params.get('end_date', backtest_params['end_date']),
                    timeframe=test_params.get('timeframe', backtest_params['timeframe'])
                )

            error_handling_time = time.time() - start_time
            # El manejo de errores debe ser rápido
            assert error_handling_time < 1.0  # No más de 1 segundo para manejar errores

        await engine.cleanup()