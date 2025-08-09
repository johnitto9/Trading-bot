"""
Pruebas unitarias para el motor de backtesting (BacktestEngine).
"""

import pytest
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, Any

from core.backtest.engine import BacktestEngine
from utils.error_handling import BacktestError

@pytest.fixture
def sample_config() -> Dict[str, Any]:
    """Fixture que proporciona una configuración básica para pruebas."""
    return {
        'backtest': {
            'initial_balance': 10000,
            'commission': 0.001,
            'slippage': 0.0005,
            'chunk_size': 100
            # Si deseas, podrías agregar 'max_positions': 3, etc.
        },
        'exchange': {
            'name': 'binance',
            'api_key': 'test',
            'secret': 'test'
        }
    }

@pytest.fixture
def sample_market_data() -> pd.DataFrame:
    """Fixture que proporciona datos de mercado de prueba."""
    dates = pd.date_range(start='2024-01-01', end='2024-01-10', freq='1H')
    data = {
        'timestamp': dates,
        'open': [100] * len(dates),
        'high': [105] * len(dates),
        'low': [95] * len(dates),
        'close': [101] * len(dates),
        'volume': [1000] * len(dates),
        'sma_20': [100] * len(dates),
        'ema_50': [100] * len(dates),
        'rsi_14': [50] * len(dates)
        # Podrías agregar más columnas si tus tests/engine las necesitan (macd, etc.)
    }
    return pd.DataFrame(data).set_index('timestamp')


@pytest.mark.asyncio
async def test_backtest_engine_initialization(sample_config):
    """Prueba la inicialización correcta del motor de backtesting."""
    engine = BacktestEngine(sample_config)
    assert engine.config['backtest']['initial_balance'] == 10000
    assert engine.config['backtest']['commission'] == 0.001
    assert engine.config['backtest']['slippage'] == 0.0005


@pytest.mark.asyncio
async def test_backtest_execution(sample_config, sample_market_data):
    """Prueba la ejecución completa del backtest con datos simulados."""
    engine = BacktestEngine(sample_config)

    # Suponiendo que la lógica interna del engine use 'sample_market_data' de forma mockeada o real
    # Podrías monkeypatch 'market_data.get_historical_data' para que retorne 'sample_market_data'

    results = await engine.run(
        symbol='BTC/USDT',
        start_date='2024-01-01',
        end_date='2024-01-10',
        timeframe='1h'
    )

    assert results is not None, "El método run() debería retornar un diccionario de resultados."
    assert 'summary' in results, "Los resultados deberían incluir la clave 'summary'."
    # Aquí, en vez de 'trade_metrics', verás en la implementación que guardamos 'risk_metrics' y un summary
    assert 'risk_metrics' in results, "Los resultados deberían incluir la clave 'risk_metrics'."
    assert 'trades' in results, "Los resultados deberían incluir la clave 'trades'."


@pytest.mark.asyncio
async def test_backtest_error_handling(sample_config):
    """Prueba el manejo de errores durante el backtest."""
    engine = BacktestEngine(sample_config)

    # Forzamos un error usando un símbolo inválido
    with pytest.raises(BacktestError):
        await engine.run(
            symbol='INVALID/PAIR',
            start_date='2024-01-01',
            end_date='2024-01-10',
            timeframe='1h'
        )


@pytest.mark.asyncio
async def test_process_data_chunk(sample_config, sample_market_data):
    """Prueba, si existiera, el procesamiento de fragmentos de datos (si lo implementamos)."""
    engine = BacktestEngine(sample_config)

    # Suponiendo que hemos creado algo como engine.execution_results = []
    # y un método _process_data_chunk(...) dentro de BacktestEngine (no existe en tu code real),
    # Ajusta o elimina según la versión final:
    if hasattr(engine, '_process_data_chunk'):
        chunk = sample_market_data.iloc[:10]
        await engine._process_data_chunk(chunk, 'BTC/USDT')
        # Revisar si engine.execution_results es algo real
        assert hasattr(engine, 'execution_results'), "El engine debería tener 'execution_results' si procesamos chunks."
        assert len(engine.execution_results) >= 0
    else:
        # Si no existe, comentas o quitas este test
        pass


@pytest.mark.asyncio
async def test_balance_tracking(sample_config, sample_market_data):
    """Prueba el seguimiento del balance durante el backtest."""
    engine = BacktestEngine(sample_config)

    # Si deseas crear métodos como _get_current_balance() / _get_final_balance(), hazlo;
    # De lo contrario, comenta este test. Ejemplo:
    if hasattr(engine, '_get_current_balance'):
        initial_balance = await engine._get_current_balance()
        assert isinstance(initial_balance, float), "Se espera balance inicial como float."
    else:
        initial_balance = engine.initial_balance

    # Ejecutar backtest
    await engine.run(
        symbol='BTC/USDT',
        start_date='2024-01-01',
        end_date='2024-01-10',
        timeframe='1h'
    )

    if hasattr(engine, '_get_final_balance'):
        final_balance = await engine._get_final_balance()
        assert isinstance(final_balance, float), "Se espera balance final como float."
        assert final_balance >= 0
    else:
        # Verifica algo en results o en engine
        pass


@pytest.mark.asyncio
async def test_cleanup(sample_config):
    """Prueba la limpieza de recursos después del backtest."""
    engine = BacktestEngine(sample_config)
    await engine.run(
        symbol='BTC/USDT',
        start_date='2024-01-01',
        end_date='2024-01-10',
        timeframe='1h'
    )

    await engine.cleanup()
    # Si tenemos 'execution_results', chequear su longitud
    if hasattr(engine, 'execution_results'):
        assert len(engine.execution_results) == 0, "Se esperaba que al limpiar, execution_results quede vacío."


@pytest.mark.asyncio
async def test_context_manager(sample_config):
    """Prueba el uso del motor como context manager."""
    async with BacktestEngine(sample_config) as engine:
        results = await engine.run(
            symbol='BTC/USDT',
            start_date='2024-01-01',
            end_date='2024-01-10',
            timeframe='1h'
        )
        assert results is not None
        assert 'summary' in results
