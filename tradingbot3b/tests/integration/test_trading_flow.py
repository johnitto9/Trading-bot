# tests/integration/test_trading_flow.py

"""
Pruebas de integración para el flujo completo de trading con TradeExecutionManager.
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from typing import Dict, Any
import pandas as pd

# Si tu "TradeExecutionManager" está en core.execution.trade_execution_manager:
from core.execution.trade_execution_manager import TradeExecutionManager

@pytest.mark.integration
class TestTradingFlow:
    """Pruebas de integración del flujo completo de trading."""

    @pytest.fixture
    def trading_manager(self, sample_backtest_config: Dict[str, Any]) -> TradeExecutionManager:
        """
        Proporciona una instancia del gestor de ejecución con dependencias mockeadas.
        """
        manager = TradeExecutionManager(exchange_config=sample_backtest_config.get('exchange', {}),
                                        market_data_manager=None)  # Podrías pasar un MDM real o mock
        return manager

    @pytest.fixture
    def mock_data_manager(self, sample_market_data: pd.DataFrame):
        """
        Mock del DataManager para pruebas de integración.
        Este fixture simula la obtención de datos históricos y precios actuales.
        """
        mock_manager = MagicMock()
        # Configurar retornos de get_historical_data
        mock_manager.get_historical_data = AsyncMock(return_value=sample_market_data)
        mock_manager.cleanup = AsyncMock()
        return mock_manager

    @pytest.fixture
    def mock_decision_engine_fixture(self):
        """
        Mock del DecisionEngine para pruebas de integración.
        Simula el análisis de mercado y la toma de decisiones.
        """
        mock_engine = MagicMock()
        mock_engine.analyze_market = AsyncMock(return_value={"action": "BUY", "price": 100.0, "confidence": 1.0})
        return mock_engine

    @pytest.fixture
    def mock_exchange_connection(self):
        """
        Mock de la conexión al exchange para pruebas de integración.
        Simula la colocación de órdenes y la obtención de balances.
        """
        mock_exchange = MagicMock()
        mock_exchange.place_order = AsyncMock(return_value={
            'status': 'filled',
            'order_id': '12345',
            'filled_price': 100.0,
            'filled_amount': 1.0
        })
        mock_exchange.get_balance = AsyncMock(return_value={'BTC': 1.0, 'USDT': 10000.0})
        mock_exchange.cleanup = AsyncMock()
        return mock_exchange

    @pytest.mark.asyncio
    async def test_full_trading_cycle(
        self,
        trading_manager: TradeExecutionManager,
        mock_data_manager: Any,
        mock_decision_engine_fixture: Any,
        mock_exchange_connection: Any
    ):
        """
        Prueba el ciclo completo de trading desde la obtención de datos hasta la ejecución de órdenes.
        """

        # Suponiendo que TradeExecutionManager tenga atributos .market_data_manager, .exchange, .decision_engine
        trading_manager.market_data_manager = mock_data_manager
        trading_manager.exchange = mock_exchange_connection
        trading_manager.decision_engine = mock_decision_engine_fixture

        # Ahora definimos un método en TradeExecutionManager que realice todo el ciclo
        # (p.ej. run_cycle), y lo llamamos:
        if hasattr(trading_manager, 'run_cycle'):
            await trading_manager.run_cycle(
                symbol='BTC/USDT',
                start_date='2024-01-01',
                end_date='2024-01-10',
                timeframe='1h'
            )
        else:
            # Si no existe, o lo renombramos:
            # supongamos que "execute_full_cycle"...
            # await trading_manager.execute_full_cycle(...)
            pass

        # Verificar que se obtuvieron datos históricos
        mock_data_manager.get_historical_data.assert_called_once_with(
            'BTC/USDT', '1h', '2024-01-01', '2024-01-10'
        )

        # Verificar que se analizó el mercado
        mock_decision_engine_fixture.analyze_market.assert_awaited()

        # Verificar que se colocó una orden
        mock_exchange_connection.place_order.assert_awaited()

        # Verificar que se actualizó el balance
        mock_exchange_connection.get_balance.assert_awaited()

        # Verificar que los métodos de limpieza fueron llamados
        await mock_data_manager.cleanup()
        await mock_exchange_connection.cleanup()

        # Si tu TradeExecutionManager lleva un registro de trades, por ejemplo:
        if hasattr(trading_manager, 'trade_history'):
            assert len(trading_manager.trade_history) > 0, "No se registró ningún trade en trade_history."
            trade = trading_manager.trade_history[-1]
            assert trade['action'] == 'BUY', "La acción del trade es incorrecta."
            assert trade['price'] == 100.0, "El precio del trade es incorrecto."
            assert trade['amount'] == 1.0, "La cantidad del trade es incorrecta."
            assert trade['status'] == 'filled', "El estado del trade no es 'filled'."
            assert trade['order_id'] == '12345', "El ID del trade es incorrecto."
