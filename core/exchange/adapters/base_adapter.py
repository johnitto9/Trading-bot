# core/exchange/adapters/base_adapter.py

"""
Módulo core.exchange.adapters.base_adapter: Definición de la clase base para adaptadores de exchanges.
"""

import abc
import logging
from typing import Any, Dict, List
from core.exchange.connection import ExchangeConnection
from core.exchange.validators.order_validator import OrderValidator
from utils.error_handling import ExchangeAdapterError
from typing import Optional

class BaseAdapter(abc.ABC):
    """
    Clase abstracta base para adaptadores de exchanges.
    Define la interfaz que deben implementar todos los adaptadores concretos.
    """

    def __init__(self, connection: ExchangeConnection):
        self.connection = connection
        self.logger = logging.getLogger(self.__class__.__name__)
        self.order_validator = OrderValidator()

    @abc.abstractmethod
    async def get_account_balance(self) -> Dict[str, float]:
        """
        Obtiene el balance de la cuenta en el exchange.

        Returns:
            Dict[str, float]: Balances de diferentes monedas.
        """
        pass

    @abc.abstractmethod
    async def place_order(self, symbol: str, side: str, order_type: str, quantity: float, price: Optional[float] = None) -> Dict[str, Any]:
        """
        Coloca una orden en el exchange.

        Args:
            symbol (str): Símbolo de trading (e.g., "BTCUSDT").
            side (str): "BUY" o "SELL".
            order_type (str): Tipo de orden (e.g., "LIMIT", "MARKET").
            quantity (float): Cantidad a comprar o vender.
            price (Optional[float]): Precio para órdenes limitadas.

        Returns:
            Dict[str, Any]: Detalles de la orden colocada.
        """
        pass

    @abc.abstractmethod
    async def cancel_order(self, symbol: str, order_id: str) -> bool:
        """
        Cancela una orden existente en el exchange.

        Args:
            symbol (str): Símbolo de trading.
            order_id (str): ID de la orden a cancelar.

        Returns:
            bool: True si la orden fue cancelada, False en caso contrario.
        """
        pass

    @abc.abstractmethod
    async def get_order_status(self, symbol: str, order_id: str) -> Dict[str, Any]:
        """
        Obtiene el estado de una orden específica.

        Args:
            symbol (str): Símbolo de trading.
            order_id (str): ID de la orden.

        Returns:
            Dict[str, Any]: Estado y detalles de la orden.
        """
        pass

    @abc.abstractmethod
    async def get_recent_trades(self, symbol: str, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Obtiene las últimas operaciones de trading realizadas.

        Args:
            symbol (str): Símbolo de trading.
            limit (int): Número de operaciones a obtener.

        Returns:
            List[Dict[str, Any]]: Lista de operaciones de trading.
        """
        pass

    async def validate_order(self, order_data: Dict[str, Any]) -> bool:
        """
        Valida los datos de una orden antes de enviarla al exchange.

        Args:
            order_data (Dict[str, Any]): Datos de la orden.

        Returns:
            bool: True si la orden es válida, False en caso contrario.
        """
        try:
            is_valid = self.order_validator.validate(order_data)
            if is_valid:
                self.logger.info("Orden validada correctamente.")
            else:
                self.logger.warning("La orden no pasó la validación.")
            return is_valid
        except Exception as e:
            self.logger.error(f"Error validando la orden: {e}")
            raise ExchangeAdapterError(f"Error validando la orden: {e}") from e
