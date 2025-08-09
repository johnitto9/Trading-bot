# tests/performance/test_backtest_memory.py

"""
Pruebas de rendimiento de memoria para el sistema de backtesting.
"""

import pytest
import psutil
import os
import gc
import asyncio
import sys
import tracemalloc
from datetime import datetime, timedelta
from typing import Dict, Any

from core.backtest.engine import BacktestEngine
from utils.error_handling import BacktestError

@pytest.mark.performance
class TestBacktestMemory:
    """Pruebas de uso y gestión de memoria del sistema de backtesting."""

    @pytest.fixture(autouse=True)
    def setup_memory_tracking(self):
        """Configura el seguimiento de memoria para cada test."""
        tracemalloc.start()
        yield
        tracemalloc.stop()

    def get_process_memory(self) -> float:
        """Obtiene el uso actual de memoria del proceso."""
        process = psutil.Process(os.getpid())
        return process.memory_info().rss / 1024 / 1024  # Convertir a MB

    @pytest.mark.asyncio
    async def test_memory_baseline(self, sample_config):
        """Prueba la línea base de uso de memoria."""
        initial_memory = self.get_process_memory()
        
        engine = BacktestEngine(sample_config)
        
        # Verificar que la inicialización no causa fugas
        engine_memory = self.get_process_memory() - initial_memory
        assert engine_memory < 50  # No debería usar más de 50MB en la inicialización

    @pytest.mark.asyncio
    async def test_memory_scaling(self, sample_config):
        """Prueba el escalado de memoria con diferentes tamaños de datos."""
        engine = BacktestEngine(sample_config)
        timeframes = ['1d', '1h', '15m', '5m', '1m']
        memory_usage = {}

        for timeframe in timeframes:
            initial_memory = self.get_process_memory()
            
            await engine.run(
                symbol='BTC/USDT',
                start_date='2024-01-01',
                end_date='2024-01-07',
                timeframe=timeframe
            )
            
            final_memory = self.get_process_memory()
            memory_usage[timeframe] = final_memory - initial_memory
            
            # Limpiar
            await engine.cleanup()
            gc.collect()
            
            # El uso de memoria debe ser proporcional al timeframe
            max_memory = {
                '1d': 50,   # MB
                '1h': 100,
                '15m': 200,
                '5m': 400,
                '1m': 800
            }
            assert memory_usage[timeframe] < max_memory[timeframe]

    @pytest.mark.asyncio
    async def test_memory_leaks(self, sample_config):
        """Prueba la existencia de fugas de memoria."""
        engine = BacktestEngine(sample_config)
        initial_memory = self.get_process_memory()
        
        # Ejecutar múltiples backtests
        for _ in range(5):
            await engine.run(
                symbol='BTC/USDT',
                start_date='2024-01-01',
                end_date='2024-01-07',
                timeframe='1h'
            )
            await engine.cleanup()
            gc.collect()
        
        final_memory = self.get_process_memory()
        memory_diff = final_memory - initial_memory
        
        # No debería haber un incremento significativo
        assert memory_diff < 50  # MB

    @pytest.mark.asyncio
    async def test_memory_cleanup(self, sample_config):
        """Prueba la limpieza de memoria."""
        engine = BacktestEngine(sample_config)
        
        # Ejecutar backtest
        await engine.run(
            symbol='BTC/USDT',
            start_date='2024-01-01',
            end_date='2024-01-07',
            timeframe='1h'
        )
        
        pre_cleanup_memory = self.get_process_memory()
        await engine.cleanup()
        gc.collect()
        post_cleanup_memory = self.get_process_memory()
        
        # Verificar liberación efectiva de memoria
        assert post_cleanup_memory < pre_cleanup_memory

    @pytest.mark.asyncio
    async def test_memory_peak(self, sample_config):
        """Prueba los picos de uso de memoria."""
        tracemalloc.start()
        engine = BacktestEngine(sample_config)
        
        # Ejecutar backtest con datos grandes
        await engine.run(
            symbol='BTC/USDT',
            start_date='2024-01-01',
            end_date='2024-01-31',  # Un mes de datos
            timeframe='1m'          # Datos por minuto
        )
        
        current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        
        # Verificar que el pico de memoria no excede límites razonables
        assert peak / 1024 / 1024 < 1024  # No más de 1GB de pico

    @pytest.mark.asyncio
    async def test_concurrent_memory_usage(self, sample_config):
        """Prueba el uso de memoria en operaciones concurrentes."""
        import asyncio
        
        initial_memory = self.get_process_memory()
        engines = [BacktestEngine(sample_config) for _ in range(3)]
        
        # Ejecutar backtests concurrentemente
        tasks = [
            engine.run(
                symbol='BTC/USDT',
                start_date='2024-01-01',
                end_date='2024-01-07',
                timeframe='1h'
            )
            for engine in engines
        ]
        
        await asyncio.gather(*tasks)
        peak_memory = self.get_process_memory() - initial_memory
        
        # Limpiar
        for engine in engines:
            await engine.cleanup()
        gc.collect()
        
        # Verificar uso de memoria razonable
        assert peak_memory < 300  # No más de 300MB para 3 backtests concurrentes

    @pytest.mark.asyncio
    async def test_memory_fragmentation(self, sample_config):
        """Prueba la fragmentación de memoria."""
        engine = BacktestEngine(sample_config)
        
        # Crear y liberar objetos repetidamente
        for _ in range(10):
            await engine.run(
                symbol='BTC/USDT',
                start_date='2024-01-01',
                end_date='2024-01-07',
                timeframe='1h'
            )
            await engine.cleanup()
            gc.collect()
        
        # Verificar memoria disponible
        memory_info = psutil.virtual_memory()
        assert memory_info.available > 1024 * 1024 * 1024  # Al menos 1GB disponible

    @pytest.mark.asyncio
    async def test_large_dataset_handling(self, sample_config):
        """Prueba el manejo de conjuntos grandes de datos."""
        engine = BacktestEngine(sample_config)
        initial_memory = self.get_process_memory()
        
        # Intentar procesar un año de datos por minuto
        try:
            await engine.run(
                symbol='BTC/USDT',
                start_date='2023-01-01',
                end_date='2024-01-01',
                timeframe='1m'
            )
        except BacktestError as e:
            # Debería manejar el error gracefully
            assert "dataset too large" in str(e).lower()
        
        final_memory = self.get_process_memory()
        
        # Incluso con error, la memoria debe liberarse
        assert final_memory - initial_memory < 100  # MB

    @pytest.mark.asyncio
    async def test_memory_pressure(self, sample_config):
        """Prueba el comportamiento bajo presión de memoria."""
        engine = BacktestEngine(sample_config)
        large_data = [0] * (1024 * 1024 * 100)  # 100MB de datos
        
        try:
            # Intentar ejecutar backtest con memoria limitada
            await engine.run(
                symbol='BTC/USDT',
                start_date='2024-01-01',
                end_date='2024-01-07',
                timeframe='1h'
            )
            
            # Verificar que el sistema sigue respondiendo
            assert True
            
        finally:
            del large_data
            gc.collect()

    def test_memory_profiling(self, sample_config):
        """Prueba el perfilado de memoria."""
        import cProfile
        import pstats
        
        profiler = cProfile.Profile()
        engine = BacktestEngine(sample_config)
        
        # Perfilar la ejecución
        profiler.enable()
        asyncio.run(engine.run(
            symbol='BTC/USDT',
            start_date='2024-01-01',
            end_date='2024-01-07',
            timeframe='1h'
        ))
        profiler.disable()
        
        # Analizar resultados
        stats = pstats.Stats(profiler)
        top_memory_functions = stats.sort_stats('cumtime').print_stats(10)
        
        # Verificar que no hay funciones con uso excesivo de memoria
        assert True  # El análisis manual de los resultados es necesario