"""
Pruebas de integración para el flujo de datos en el sistema de backtesting.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, Any, List
import asyncio

from core.backtest.engine import BacktestEngine
from core.analysis.market_data import MarketDataManager
from core.analysis.decision.engine import DecisionEngine
from core.execution import TradeExecutionManager
from utils.error_handling import BacktestError

@pytest.mark.integration
class TestBacktestDataFlow:
    """Pruebas para el flujo de datos entre componentes del backtest."""

    @pytest.fixture
    async def setup_components(self, sample_config):
        """
        Configura los componentes necesarios para las pruebas de integración:
          - MarketDataManager
          - DecisionEngine
          - TradeExecutionManager
          - BacktestEngine
        """
        market_data_manager = MarketDataManager(sample_config)
        decision_engine = DecisionEngine(sample_config)
        execution_manager = TradeExecutionManager(
            exchange_config=sample_config.get('exchange', {}),
            market_data_manager=market_data_manager
        )
        backtest_engine = BacktestEngine(sample_config)

        # Inicializar de forma asíncrona
        await market_data_manager.initialize()
        await execution_manager.initialize_exchange()
        # Si se requiere inicializar el backtest_engine, se hace aquí (por si necesita algo extra)
        # await backtest_engine.initialize()  # <- Solo si tu motor lo requiere

        yield {
            'market_data': market_data_manager,
            'decision': decision_engine,
            'execution': execution_manager,
            'backtest': backtest_engine
        }

        # Limpieza
        await market_data_manager.cleanup()
        await execution_manager.cleanup()
        await backtest_engine.cleanup()

    @pytest.mark.asyncio
    async def test_market_data_flow(self, setup_components):
        """
        Prueba el flujo de datos de mercado:
          1. Se obtienen datos históricos desde MarketDataManager.
          2. Se asegura que las columnas esenciales existen.
          3. Se prueba que el DecisionEngine pueda procesarlos.
        """
        components = await setup_components

        # Obtener datos históricos
        data = await components['market_data'].get_historical_data(
            symbol='BTC/USDT',
            timeframe='1h',
            start_date='2024-01-01',
            end_date='2024-01-07'
        )

        assert not data.empty, "No se obtuvieron datos históricos (dataframe vacío)."
        expected_cols = ['open', 'high', 'low', 'close', 'volume']
        for col in expected_cols:
            assert col in data.columns, f"Falta la columna {col} en los datos."

        # Verificar que el DecisionEngine puede procesar cada fila
        for timestamp, row in data.iterrows():
            market_data = {
                'symbol': 'BTC/USDT',
                'timestamp': timestamp,
                # Se asume que la decisión engine recibe algo con 'data'
                'data': row.to_dict()
            }
            decision = await components['decision'].analyze_market(market_data)
            assert 'action' in decision, "El motor de decisión no retornó 'action'."
            assert 'confidence' in decision, "El motor de decisión no retornó 'confidence'."

    @pytest.mark.asyncio
    async def test_decision_to_execution_flow(self, setup_components):
        """
        Prueba el flujo desde el DecisionEngine hasta la ejecución con TradeExecutionManager:
          - Se simula una decisión de trading.
          - Se llama a execute_trade_decision del TradeExecutionManager.
          - Se verifica que el resultado incluya un estado ('status').
        """
        components = await setup_components

        # Simular una decisión de trading
        decision = {
            'action': 'BUY',
            'amount': 1.0,
            'confidence': 0.8,
            'sentiment_alignment': True
        }

        # Intentar ejecutar la decisión
        result = await components['execution'].execute_trade_decision(
            symbol='BTC/USDT',
            action=decision['action'],
            amount=decision['amount'],
            sentiment_alignment=decision['sentiment_alignment']
        )

        assert result is not None, "La ejecución de la decisión retornó None."
        assert 'status' in result, "No se encontró 'status' en la respuesta de ejecución."

    @pytest.mark.asyncio
    async def test_data_processing_pipeline(self, setup_components):
        """
        Prueba el pipeline completo de procesamiento de datos:
          - Se ejecuta un backtest desde BacktestEngine.
          - Se verifica que retorne trades y risk_metrics (o summary).
        """
        components = await setup_components

        # Ejecutar backtest
        results = await components['backtest'].run(
            symbol='BTC/USDT',
            start_date='2024-01-01',
            end_date='2024-01-07',
            timeframe='1h'
        )

        assert results is not None, "El backtest debería retornar un diccionario de resultados."
        # Verificamos la presencia de 'trades' y 'risk_metrics' (o 'summary'), según la implementación real
        assert 'trades' in results, "No se encontró 'trades' en los resultados."
        assert 'risk_metrics' in results, "No se encontró 'risk_metrics' en los resultados."

        # Comprobamos que cada trade tenga campos mínimos
        for trade in results['trades']:
            assert 'timestamp' in trade, "Falta 'timestamp' en uno de los trades."
            # Dependiendo de tu nomenclatura (puede ser 'side' o 'action')
            assert 'side' in trade or 'action' in trade, "Falta 'side'/'action' en un trade."
            assert 'close_price' in trade or 'price' in trade, "Falta 'close_price'/'price' en un trade."
            assert 'amount' in trade, "Falta 'amount' en un trade."

    @pytest.mark.asyncio
    async def test_data_consistency(self, setup_components):
        """
        Prueba la consistencia de datos entre el MarketDataManager y los resultados del BacktestEngine:
          - Los timestamps de las trades deberían existir en el dataframe de market data.
        """
        components = await setup_components

        # Obtener datos de MDM
        market_data = await components['market_data'].get_historical_data(
            symbol='BTC/USDT',
            timeframe='1h',
            start_date='2024-01-01',
            end_date='2024-01-07'
        )

        backtest_results = await components['backtest'].run(
            symbol='BTC/USDT',
            start_date='2024-01-01',
            end_date='2024-01-07',
            timeframe='1h'
        )

        market_data_timestamps = set(market_data.index)
        # Suponiendo que cada trade tiene un 'timestamp' 
        trade_timestamps = set(pd.to_datetime([t['timestamp'] for t in backtest_results['trades']]))

        assert trade_timestamps.issubset(market_data_timestamps), \
            "Algunos trades tienen timestamps que no coinciden con el market data."

    @pytest.mark.asyncio
    async def test_error_propagation(self, setup_components):
        """
        Prueba la propagación de errores a través del sistema:
          - Se fuerza un símbolo inválido en el backtest para disparar BacktestError.
        """
        components = await setup_components

        with pytest.raises(BacktestError):
            await components['backtest'].run(
                symbol='INVALID/PAIR',
                start_date='2024-01-01',
                end_date='2024-01-07',
                timeframe='1h'
            )

    @pytest.mark.asyncio
    async def test_data_transformation(self, setup_components):
        """
        Prueba las transformaciones de datos entre componentes:
          - Se revisa que el _prepare_market_data(...) del BacktestEngine funcione (si existe).
        """
        components = await setup_components

        raw_data = await components['market_data'].get_historical_data(
            symbol='BTC/USDT',
            timeframe='1h',
            start_date='2024-01-01',
            end_date='2024-01-07'
        )

        # Suponiendo que _prepare_market_data existe en backtest engine:
        if hasattr(components['backtest'], '_prepare_market_data'):
            for timestamp, row in raw_data.iterrows():
                market_data = components['backtest']._prepare_market_data(row, 'BTC/USDT')
                assert isinstance(market_data, dict), "La data transformada debería ser un dict."
                assert 'symbol' in market_data, "Falta 'symbol' en la data transformada."
                assert 'close' in market_data, "Falta 'close' en la data transformada."
                assert 'timestamp' in market_data, "Falta 'timestamp' en la data transformada."
        else:
            # Si no existe, lo comentas o lo adaptas a tu realidad
            pass

    @pytest.mark.asyncio
    async def test_data_caching(self, setup_components):
        """
        Prueba la funcionalidad de caché de datos:
          - Se corre el backtest dos veces con los mismos parámetros.
          - La segunda ejecución debería ser más rápida por la caché (si se implementó).
        """
        components = await setup_components

        start_time = datetime.now()
        results1 = await components['backtest'].run(
            symbol='BTC/USDT',
            start_date='2024-01-01',
            end_date='2024-01-07',
            timeframe='1h'
        )
        first_execution_time = (datetime.now() - start_time).total_seconds()

        # Segunda ejecución
        start_time = datetime.now()
        results2 = await components['backtest'].run(
            symbol='BTC/USDT',
            start_date='2024-01-01',
            end_date='2024-01-07',
            timeframe='1h'
        )
        second_execution_time = (datetime.now() - start_time).total_seconds()

        # Verificar que no son None
        assert results1 is not None
        assert results2 is not None

        # La segunda ejecución debería ser más rápida si la caché está implementada
        # (esto es muy relativo, podrías hacer un assert second < first * 0.8 o algo menos estricto)
        assert second_execution_time < first_execution_time, \
            "La segunda ejecución no fue más rápida; se sospecha que no hay caché."

    @pytest.mark.asyncio
    async def test_data_validation(self, setup_components):
        """
        Prueba la validación de datos entre componentes:
          - Se verifica que no haya nulos, que high>=low, etc.
        """
        components = await setup_components

        market_data = await components['market_data'].get_historical_data(
            symbol='BTC/USDT',
            timeframe='1h',
            start_date='2024-01-01',
            end_date='2024-01-07'
        )

        assert not market_data.empty, "No hay datos de mercado."
        assert not market_data.isnull().any().any(), "Existen valores nulos en los datos de mercado."

        assert all(market_data['high'] >= market_data['low']), "Se detectaron filas donde high < low."
        assert all(market_data['volume'] >= 0), "Se detectaron volúmenes negativos."

    @pytest.mark.asyncio
    async def test_concurrent_data_access(self, setup_components):
        """
        Prueba la ejecución concurrente de múltiples backtests:
          - Lanza varias corridas en paralelo y verifica que todas completen.
        """
        components = await setup_components

        symbols = ['BTC/USDT', 'ETH/USDT', 'XRP/USDT']

        tasks = [
            components['backtest'].run(
                symbol=symbol,
                start_date='2024-01-01',
                end_date='2024-01-07',
                timeframe='1h'
            )
            for symbol in symbols
        ]

        results = await asyncio.gather(*tasks)

        # Verificar que todos los backtests se completaron correctamente
        for r in results:
            assert r is not None, "Uno de los backtests retornó None."
            assert 'trades' in r, "Faltan 'trades' en los resultados de un backtest concurrente."

    @pytest.mark.asyncio
    async def test_data_cleanup(self, setup_components):
        """
        Prueba la limpieza de datos después del backtest:
          - Corre el backtest y luego llama a cleanup.
          - Se verifica si execution_results (si existe) queda vacío.
        """
        components = await setup_components

        await components['backtest'].run(
            symbol='BTC/USDT',
            start_date='2024-01-01',
            end_date='2024-01-07',
            timeframe='1h'
        )

        # Limpieza
        await components['backtest'].cleanup()

        # Solo si definiste engine.execution_results = [] en tu BacktestEngine
        if hasattr(components['backtest'], 'execution_results'):
            assert len(components['backtest'].execution_results) == 0, \
                "Se esperaba que execution_results quedase vacío tras cleanup."
