"""
Pruebas de rendimiento para el módulo de backtest.
"""

import pytest
import time
import asyncio
from datetime import datetime, timedelta

from core.backtest.engine import BacktestEngine

@pytest.mark.performance
@pytest.mark.asyncio
async def test_backtest_execution_time(sample_config):
    """
    Prueba el tiempo de ejecución del backtest para diferentes períodos.
    """
    engine = BacktestEngine(sample_config)
    
    periods = [
        ('2024-01-01', '2024-01-07'),  # 1 semana
        ('2024-01-01', '2024-01-31'),  # 1 mes
        ('2024-01-01', '2024-03-31')   # 3 meses
    ]
    
    for start_date, end_date in periods:
        start_time = time.time()
        
        await engine.run(
            symbol='BTC/USDT',
            start_date=start_date,
            end_date=end_date,
            timeframe='1h'
        )
        
        execution_time = time.time() - start_time
        print(f"Período {start_date} a {end_date}: {execution_time:.2f} segundos")
        
        # El backtest no debería tomar más de 60 segundos por mes de datos
        max_allowed_time = (
            (datetime.strptime(end_date, '%Y-%m-%d') - 
             datetime.strptime(start_date, '%Y-%m-%d')).days / 30 * 60
        )
        assert execution_time < max_allowed_time

@pytest.mark.performance
@pytest.mark.asyncio
async def test_memory_usage(sample_config):
    """
    Prueba el uso de memoria durante el backtest.
    """
    import psutil
    import os
    
    process = psutil.Process(os.getpid())
    initial_memory = process.memory_info().rss / 1024 / 1024  # MB
    
    engine = BacktestEngine(sample_config)
    await engine.run(
        symbol='BTC/USDT',
        start_date='2024-01-01',
        end_date='2024-03-31',
        timeframe='1h'
    )
    
    final_memory = process.memory_info().rss / 1024 / 1024  # MB
    memory_increase = final_memory - initial_memory
    
    print(f"Incremento de memoria: {memory_increase:.2f} MB")
    # No debería incrementar más de 500MB
    assert memory_increase < 500

@pytest.mark.performance
@pytest.mark.asyncio
async def test_concurrent_backtests(sample_config):
    """
    Prueba la ejecución concurrente de múltiples backtests.
    """
    symbols = ['BTC/USDT', 'ETH/USDT', 'XRP/USDT']
    start_time = time.time()
    
    engines = [BacktestEngine(sample_config) for _ in symbols]
    tasks = [
        engine.run(
            symbol=symbol,
            start_date='2024-01-01',
            end_date='2024-01-31',
            timeframe='1h'
        )
        for engine, symbol in zip(engines, symbols)
    ]
    
    results = await asyncio.gather(*tasks)
    execution_time = time.time() - start_time
    
    print(f"Tiempo de ejecución concurrente: {execution_time:.2f} segundos")
    assert all(result is not None for result in results)
    # El tiempo de ejecución concurrente no debería ser más de 2 veces
    # el tiempo de un solo backtest
    assert execution_time < 120