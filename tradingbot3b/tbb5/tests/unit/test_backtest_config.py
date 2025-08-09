"""
Pruebas para la validación y gestión de configuraciones de backtest.
"""

import pytest
from datetime import datetime
from typing import Dict, Any

from core.backtest.engine import BacktestEngine
from utils.error_handling import BacktestError

def test_validate_timeframe():
    """Prueba la validación de timeframes."""
    valid_timeframes = ['1m', '3m', '5m', '15m', '30m', '1h', '2h', '4h', '6h', '8h', '12h', '1d']
    invalid_timeframes = ['2m', '7m', '2d', 'invalid']

    engine = BacktestEngine({})

    for timeframe in valid_timeframes:
        assert engine._validate_timeframe(timeframe) is True

    for timeframe in invalid_timeframes:
        assert engine._validate_timeframe(timeframe) is False

def test_validate_dates():
    """Prueba la validación de fechas."""
    engine = BacktestEngine({})

    # Fechas válidas
    assert engine._validate_dates('2024-01-01', '2024-01-31') is True
    
    # Fecha de inicio posterior a fecha de fin
    assert engine._validate_dates('2024-02-01', '2024-01-01') is False
    
    # Fechas inválidas
    with pytest.raises(ValueError):
        engine._validate_dates('invalid', '2024-01-01')
    
    with pytest.raises(ValueError):
        engine._validate_dates('2024-01-01', 'invalid')

def test_validate_parameters():
    """Prueba la validación de parámetros de trading."""
    engine = BacktestEngine({})

    valid_params = {
        'initial_balance': 10000,
        'commission': 0.001,
        'slippage': 0.0005
    }

    invalid_params = [
        {'initial_balance': -1000},
        {'initial_balance': 0},
        {'commission': -0.001},
        {'commission': 1.5},
        {'slippage': -0.0005},
        {'slippage': 1.0}
    ]

    assert engine._validate_parameters(valid_params) is True

    for params in invalid_params:
        test_params = valid_params.copy()
        test_params.update(params)
        assert engine._validate_parameters(test_params) is False

def test_config_persistence():
    """Prueba la persistencia de la configuración durante el backtest."""
    initial_config = {
        'backtest': {
            'initial_balance': 10000,
            'commission': 0.001,
            'slippage': 0.0005
        }
    }

    engine = BacktestEngine(initial_config)

    # Verificar que la configuración no cambie durante modificaciones
    modified_config = initial_config.copy()
    modified_config['backtest']['initial_balance'] = 20000

    assert engine.config['backtest']['initial_balance'] == 10000

@pytest.mark.asyncio
async def test_config_updates():
    """Prueba las actualizaciones de configuración durante el backtest."""
    engine = BacktestEngine({})
    
    updates = [
        {'timeframe': '1h'},
        {'timeframe': '4h'},
        {'initial_balance': 20000},
        {'commission': 0.002}
    ]

    for update in updates:
        await engine.update_config(update)
        for key, value in update.items():
            assert engine.config['backtest'].get(key) == value

def test_config_validation():
    """Prueba la validación completa de la configuración."""
    valid_config = {
        'backtest': {
            'initial_balance': 10000,
            'commission': 0.001,
            'slippage': 0.0005,
            'symbol': 'BTC/USDT',
            'timeframe': '1h',
            'start_date': '2024-01-01',
            'end_date': '2024-01-31'
        }
    }

    engine = BacktestEngine(valid_config)
    assert engine._validate_config(valid_config) is True

    # Probar configuraciones inválidas
    invalid_configs = [
        {'backtest': {'initial_balance': -1000}},
        {'backtest': {'commission': 1.5}},
        {'backtest': {'timeframe': 'invalid'}},
        {'backtest': {'start_date': '2024-13-01'}},
        {'backtest': {'symbol': ''}}
    ]

    for config in invalid_configs:
        with pytest.raises(BacktestError):
            engine._validate_config(config)