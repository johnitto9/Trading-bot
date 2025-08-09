# core/execution/order/order_executor.py

import logging
from typing import Dict, Any, Optional, List
import asyncio
from utils.logger import setup_module_logger, log_method_calls
from utils.logger.metric_logger import MetricLogger
from core.analysis.market_data.data_manager import MarketDataManager
from core.execution.order.order_manager import OrderManager
import ccxt.async_support as ccxt  # Asegúrate de tener la versión asíncrona de ccxt instalada
import backoff

logger = setup_module_logger('order_executor')
metrics = MetricLogger('order_executor')


@log_method_calls
class OrderExecutor:
    """
    Ejecuta órdenes de trading a través del exchange utilizando el MarketDataManager.
    Maneja reintentos y errores de manera robusta.
    """

    def __init__(self, 
                 market_data_manager: MarketDataManager, 
                 order_manager: OrderManager):
        """
        Inicializa el OrderExecutor con los gestores necesarios.

        Args:
            market_data_manager (MarketDataManager): Gestor de datos de mercado.
            order_manager (OrderManager): Gestor de órdenes.
        """
        self.market_data_manager = market_data_manager
        self.order_manager = order_manager
        logger.info("OrderExecutor inicializado correctamente.")

    @backoff.on_exception(backoff.expo, (ccxt.NetworkError, ccxt.ExchangeError), max_tries=5, jitter=backoff.full_jitter)
    async def submit_order(self, 
                           symbol: str, 
                           order_type: str, 
                           side: str, 
                           amount: float, 
                           price: Optional[float] = None) -> Optional[str]:
        """
        Envía una orden al exchange y la registra en el OrderManager.

        Args:
            symbol (str): Símbolo de trading (e.g., 'BTC/USDT').
            order_type (str): Tipo de orden ('LIMIT' o 'MARKET').
            side (str): Lado de la orden ('BUY' o 'SELL').
            amount (float): Cantidad a comprar o vender.
            price (Optional[float], optional): Precio para órdenes LIMIT. Ignorado para órdenes MARKET.

        Returns:
            Optional[str]: ID de la orden si se envía exitosamente, de lo contrario None.
        """
        try:
            exchange = self.market_data_manager.get_exchange()

            # Preparar parámetros de la orden
            if order_type.upper() == 'LIMIT':
                if price is None:
                    logger.error("El precio debe ser proporcionado para órdenes LIMIT.")
                    return None
                params = {
                    'type': 'limit',
                    'side': side.lower(),
                    'amount': amount,
                    'price': price
                }
            elif order_type.upper() == 'MARKET':
                params = {
                    'type': 'market',
                    'side': side.lower(),
                    'amount': amount
                }
            else:
                logger.error(f"Tipo de orden desconocido: {order_type}")
                return None

            logger.info(f"Enviando orden: {side} {amount} {symbol} {order_type} at {price}")
            metrics.increment('orders_submitted')

            # Enviar la orden al exchange
            order = await exchange.create_order(symbol, **params)
            logger.debug(f"Respuesta del exchange para la orden: {order}")
            metrics.increment('exchange_order_success')

            # Registrar la orden en OrderManager
            order_id = order.get('id')
            if order_id:
                self.order_manager.add_order(order_id, {
                    'symbol': symbol,
                    'type': order_type.upper(),
                    'side': side.upper(),
                    'amount': amount,
                    'price': price,
                    'status': order.get('status'),
                    'timestamp': order.get('timestamp'),
                    'info': order
                })
                return order_id
            else:
                logger.error("No se pudo obtener el ID de la orden del exchange.")
                return None

        except (ccxt.NetworkError, ccxt.ExchangeError) as e:
            logger.error(f"Error enviando orden al exchange: {e}")
            metrics.increment('exchange_order_error')
            raise  # backoff manejará el reintento
        except Exception as e:
            logger.error(f"Error inesperado enviando orden: {e}")
            metrics.increment('order_submission_unexpected_error')
            return None

    @backoff.on_exception(backoff.expo, (ccxt.NetworkError, ccxt.ExchangeError), max_tries=5, jitter=backoff.full_jitter)
    async def cancel_order(self, order_id: str, symbol: str) -> bool:
        """
        Cancela una orden existente en el exchange.

        Args:
            order_id (str): Identificador único de la orden.
            symbol (str): Símbolo de trading asociado a la orden.

        Returns:
            bool: True si la orden se cancela exitosamente, False de lo contrario.
        """
        try:
            exchange = self.market_data_manager.get_exchange()
            response = await exchange.cancel_order(order_id, symbol)
            logger.debug(f"Respuesta del exchange para la cancelación de la orden {order_id}: {response}")
            metrics.increment('exchange_order_cancellation_success')
            return True
        except (ccxt.NetworkError, ccxt.ExchangeError) as e:
            logger.error(f"Error cancelando orden en el exchange: {e}")
            metrics.increment('exchange_order_cancellation_error')
            raise  # backoff manejará el reintento
        except Exception as e:
            logger.error(f"Error inesperado cancelando orden: {e}")
            metrics.increment('order_cancellation_unexpected_error')
            return False

    async def fetch_order_status(self, order_id: str, symbol: str) -> Optional[str]:
        """
        Obtiene el estado actual de una orden desde el exchange.

        Args:
            order_id (str): Identificador único de la orden.
            symbol (str): Símbolo de trading asociado.

        Returns:
            Optional[str]: Estado de la orden ('open', 'closed', 'canceled', etc.) si existe, de lo contrario None.
        """
        try:
            exchange = self.market_data_manager.get_exchange()
            order = await exchange.fetch_order(order_id, symbol)
            status = order.get('status')
            logger.debug(f"Estado actual de la orden {order_id}: {status}")
            metrics.increment('exchange_order_status_fetched')
            return status
        except (ccxt.NetworkError, ccxt.ExchangeError) as e:
            logger.error(f"Error obteniendo estado de la orden en el exchange: {e}")
            metrics.increment('exchange_order_status_error')
            raise  # backoff manejará el reintento
        except Exception as e:
            logger.error(f"Error inesperado obteniendo estado de la orden: {e}")
            metrics.increment('order_status_unexpected_error')
            return None

    async def fetch_balance(self) -> Optional[Dict[str, Any]]:
        """
        Obtiene el balance de la cuenta en el exchange.

        Returns:
            Optional[Dict[str, Any]]: Información del balance si se obtiene exitosamente, de lo contrario None.
        """
        try:
            exchange = self.market_data_manager.get_exchange()
            balance = await exchange.fetch_balance()
            logger.debug(f"Balance obtenido del exchange: {balance}")
            metrics.increment('exchange_balance_fetched')
            return balance
        except (ccxt.NetworkError, ccxt.ExchangeError) as e:
            logger.error(f"Error obteniendo balance del exchange: {e}")
            metrics.increment('exchange_balance_error')
            raise  # backoff manejará el reintento
        except Exception as e:
            logger.error(f"Error inesperado obteniendo balance del exchange: {e}")
            metrics.increment('balance_unexpected_error')
            return None

    async def fetch_open_orders(self, symbol: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Obtiene todas las órdenes abiertas en el exchange, opcionalmente filtrando por símbolo.

        Args:
            symbol (Optional[str], optional): Símbolo de trading para filtrar órdenes. Por defecto es None.

        Returns:
            List[Dict[str, Any]]: Lista de órdenes abiertas.
        """
        try:
            exchange = self.market_data_manager.get_exchange()
            orders = await exchange.fetch_open_orders(symbol)
            logger.debug(f"Órdenes abiertas obtenidas del exchange: {orders}")
            metrics.increment('exchange_open_orders_fetched', len(orders))
            return orders
        except (ccxt.NetworkError, ccxt.ExchangeError) as e:
            logger.error(f"Error obteniendo órdenes abiertas del exchange: {e}")
            metrics.increment('exchange_open_orders_error')
            raise  # backoff manejará el reintento
        except Exception as e:
            logger.error(f"Error inesperado obteniendo órdenes abiertas: {e}")
            metrics.increment('open_orders_unexpected_error')
            return []
