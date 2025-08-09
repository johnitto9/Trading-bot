# core/exchange/validators/order_validator.py

"""
Módulo core.exchange.validators.order_validator: Validador de órdenes antes de enviarlas al exchange.
"""

import logging
from typing import Dict, Any
from utils.error_handling import OrderValidationError

class OrderValidator:
    """
    Clase para validar órdenes antes de enviarlas al exchange.
    """

    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)

    def validate(self, order_data: Dict[str, Any]) -> bool:
        """
        Valida los datos de una orden.

        Args:
            order_data (Dict[str, Any]): Datos de la orden.

        Returns:
            bool: True si la orden es válida, False en caso contrario.
        """
        required_fields = ["symbol", "side", "order_type", "quantity"]
        try:
            for field in required_fields:
                if field not in order_data:
                    self.logger.error(f"Falta el campo requerido: {field}")
                    raise OrderValidationError(f"Falta el campo requerido: {field}")

            symbol = order_data["symbol"]
            side = order_data["side"].upper()
            order_type = order_data["order_type"].upper()
            quantity = order_data["quantity"]
            price = order_data.get("price")

            if side not in ["BUY", "SELL"]:
                self.logger.error(f"Valor inválido para 'side': {side}")
                raise OrderValidationError(f"Valor inválido para 'side': {side}")

            if order_type not in ["LIMIT", "MARKET"]:
                self.logger.error(f"Tipo de orden no soportado: {order_type}")
                raise OrderValidationError(f"Tipo de orden no soportado: {order_type}")

            if not isinstance(quantity, (int, float)) or quantity <= 0:
                self.logger.error(f"Cantidad inválida: {quantity}")
                raise OrderValidationError(f"Cantidad inválida: {quantity}")

            if order_type == "LIMIT":
                if price is None:
                    self.logger.error("El precio es obligatorio para órdenes LIMIT.")
                    raise OrderValidationError("El precio es obligatorio para órdenes LIMIT.")
                if not isinstance(price, (int, float)) or price <= 0:
                    self.logger.error(f"Precio inválido: {price}")
                    raise OrderValidationError(f"Precio inválido: {price}")

            self.logger.info("Orden validada exitosamente.")
            return True

        except OrderValidationError as e:
            self.logger.error(f"Validación de orden fallida: {e}")
            return False
        except Exception as e:
            self.logger.error(f"Error inesperado durante la validación de orden: {e}")
            return False
