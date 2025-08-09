"""
Adaptador para integración con el exchange Binance.
"""

import logging
import time
from typing import Any, Dict, List, Optional, Tuple, Union
from decimal import Decimal

from core.exchange.adapters.base_adapter import BaseAdapter
from core.exchange.adapters.binance_websocket import BinanceWebSocketManager
from core.exchange.connection import ExchangeConnection
from core.exchange.validators.order_validator import OrderValidator
from utils.error_handling import ExchangeAdapterError
from utils.error_handling.decorators import async_retry, log_exceptions, async_timing_decorator
from utils.timing.decorators import rate_limit

from binance import AsyncClient, BinanceAPIException, BinanceRequestException
from binance.enums import (
    ORDER_TYPE_LIMIT, ORDER_TYPE_MARKET, SIDE_BUY, SIDE_SELL,
    ORDER_TYPE_STOP_LOSS_LIMIT, ORDER_TYPE_TAKE_PROFIT_LIMIT,
    TIME_IN_FORCE_GTC, ORDER_STATUS_FILLED
)

# Estado compartido para control de tasa
RATE_LIMIT_STATE = {
    'calls': [],
    'current_weight': 0,
    'lock': None  # Se inicializará en tiempo de ejecución
}

class BinanceAdapter(BaseAdapter):
    """
    Adaptador concreto para interactuar con Binance de manera real,
    usando credenciales (API Key / Secret) y testnet o mainnet.
    """

    def __init__(self, connection: ExchangeConnection):
        """
        Inicializa el adaptador de Binance.
        
        Args:
            connection: Conexión al exchange con credenciales.
        """
        super().__init__(connection)
        self.client: Optional[AsyncClient] = None
        self.ws_manager: Optional[BinanceWebSocketManager] = None
        
        # Inicializar estado de límite de tasa si es necesario
        global RATE_LIMIT_STATE
        if RATE_LIMIT_STATE['lock'] is None:
            import asyncio
            RATE_LIMIT_STATE['lock'] = asyncio.Lock()
        
        # Rastreo de órdenes activas
        self.active_orders: Dict[str, Dict[str, Any]] = {}

    @async_retry(
        max_attempts=3,
        delay=2,
        backoff_factor=2,
        exceptions=(BinanceAPIException, BinanceRequestException),
        logger=logging.getLogger(__name__)
    )
    @log_exceptions(logging.getLogger(__name__))
    @async_timing_decorator(logger=logging.getLogger(__name__))
    async def initialize_client(self):
        """
        Inicializa el cliente de Binance utilizando la conexión existente,
        ya configurada con testnet o mainnet.
        """
        try:
            if not self.connection.api_key or not self.connection.api_secret:
                raise ExchangeAdapterError("API Key/Secret inválidos; verificar en la GUI.")

            # Construcción de AsyncClient con testnet
            self.client = await AsyncClient.create(
                api_key=self.connection.api_key,
                api_secret=self.connection.api_secret,
                testnet=self.connection.testnet,
                requests_params={"timeout": 20}
            )
            
            # Inicializar WebSocket manager
            self.ws_manager = BinanceWebSocketManager(
                api_key=self.connection.api_key,
                api_secret=self.connection.api_secret,
                testnet=self.connection.testnet
            )
            await self.ws_manager.start()
            
            self.logger.info(f"Cliente de Binance inicializado. (Testnet={self.connection.testnet})")

        except Exception as e:
            self.logger.error(f"Error inicializando cliente de Binance: {e}")
            raise ExchangeAdapterError(f"Error inicializando cliente de Binance: {e}") from e

    @rate_limit(
        calls_per_minute=1200,  # Límite general de Binance (1200 solicitudes por minuto)
        weight=1,
        shared_state=RATE_LIMIT_STATE,
        logger=logging.getLogger(__name__)
    )
    @async_retry(
        max_attempts=3,
        delay=2,
        backoff_factor=2,
        exceptions=(BinanceAPIException, BinanceRequestException),
        logger=logging.getLogger(__name__)
    )
    @log_exceptions(logging.getLogger(__name__))
    @async_timing_decorator(logger=logging.getLogger(__name__))
    async def get_account_balance(self) -> Dict[str, float]:
        """
        Obtiene el balance de la cuenta en Binance.
        
        Returns:
            Dict[str, float]: Diccionario con balance por activo.
        """
        if not self.client:
            await self.initialize_client()
        try:
            account_info = await self.client.get_account()
            balances = {}
            for asset in account_info.get('balances', []):
                free_amt = float(asset['free'])
                locked_amt = float(asset['locked'])
                total = free_amt + locked_amt
                if total > 0:
                    balances[asset['asset']] = total
            self.logger.info("Balance de cuenta obtenido correctamente.")
            return balances
        except (BinanceAPIException, BinanceRequestException) as e:
            self.logger.error(f"Error obteniendo balance de cuenta en Binance: {e}")
            raise ExchangeAdapterError(f"Error obteniendo balance de cuenta en Binance: {e}") from e
        except Exception as e:
            self.logger.error(f"Error inesperado obteniendo balance de cuenta en Binance: {e}")
            raise ExchangeAdapterError(f"Error inesperado obteniendo balance de cuenta en Binance: {e}") from e

    @rate_limit(
        calls_per_minute=1200,
        weight=1,
        shared_state=RATE_LIMIT_STATE,
        logger=logging.getLogger(__name__)
    )
    @async_retry(
        max_attempts=3,
        delay=2,
        backoff_factor=2,
        exceptions=(BinanceAPIException, BinanceRequestException),
        logger=logging.getLogger(__name__)
    )
    @log_exceptions(logging.getLogger(__name__))
    @async_timing_decorator(logger=logging.getLogger(__name__))
    async def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: Optional[float] = None,
        time_in_force: str = TIME_IN_FORCE_GTC,
        stop_price: Optional[float] = None,
        iceberg_qty: Optional[float] = None,
        client_order_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Coloca una orden real en Binance.
        
        Args:
            symbol: Símbolo de trading (e.g., "BTCUSDT").
            side: "BUY" o "SELL".
            order_type: Tipo de orden ("LIMIT", "MARKET", "STOP_LOSS_LIMIT", etc.).
            quantity: Cantidad a comprar o vender.
            price: Precio para órdenes limitadas.
            time_in_force: Tiempo en vigor para órdenes limitadas.
            stop_price: Precio de activación para órdenes stop.
            iceberg_qty: Cantidad visible para órdenes iceberg.
            client_order_id: ID de orden personalizado.
            
        Returns:
            Dict[str, Any]: Respuesta de la orden colocada.
        """
        if not self.client:
            await self.initialize_client()

        # Validar la orden antes de enviarla
        order_data = {
            "symbol": symbol,
            "side": side,
            "order_type": order_type,
            "quantity": quantity,
            "price": price
        }
        if not await self.validate_order(order_data):
            raise ExchangeAdapterError("La orden no pasó la validación.")

        try:
            params = {
                "symbol": symbol,
                "side": side.upper(),
                "quantity": quantity
            }
            
            # Añadir parámetros específicos según el tipo de orden
            if client_order_id:
                params["newClientOrderId"] = client_order_id
                
            if order_type.upper() == ORDER_TYPE_LIMIT:
                if price is None:
                    raise ValueError("El precio es obligatorio para órdenes LIMIT.")
                params.update({
                    "type": ORDER_TYPE_LIMIT,
                    "timeInForce": time_in_force,
                    "price": f"{price:.8f}"
                })
                
            elif order_type.upper() == ORDER_TYPE_MARKET:
                params["type"] = ORDER_TYPE_MARKET
                
            elif order_type.upper() == ORDER_TYPE_STOP_LOSS_LIMIT:
                if price is None or stop_price is None:
                    raise ValueError("Precio y stop_price son obligatorios para órdenes STOP_LOSS_LIMIT.")
                params.update({
                    "type": ORDER_TYPE_STOP_LOSS_LIMIT,
                    "timeInForce": time_in_force,
                    "price": f"{price:.8f}",
                    "stopPrice": f"{stop_price:.8f}"
                })
                
            elif order_type.upper() == ORDER_TYPE_TAKE_PROFIT_LIMIT:
                if price is None or stop_price is None:
                    raise ValueError("Precio y stop_price son obligatorios para órdenes TAKE_PROFIT_LIMIT.")
                params.update({
                    "type": ORDER_TYPE_TAKE_PROFIT_LIMIT,
                    "timeInForce": time_in_force,
                    "price": f"{price:.8f}",
                    "stopPrice": f"{stop_price:.8f}"
                })
                
            else:
                raise ValueError(f"Tipo de orden no soportado: {order_type}")
            
            # Añadir parámetros opcionales
            if iceberg_qty is not None:
                params["icebergQty"] = iceberg_qty
            
            # Crear la orden
            order_response = await self.client.create_order(**params)
            
            # Guardar la orden activa
            if "orderId" in order_response:
                self.active_orders[order_response["orderId"]] = order_response

            self.logger.info(f"Orden colocada correctamente: {order_response}")
            return order_response

        except BinanceAPIException as e:
            self.logger.error(f"Error al colocar orden en Binance: {e}")
            raise ExchangeAdapterError(f"Error al colocar orden en Binance: {e}") from e
        except Exception as e:
            self.logger.error(f"Error inesperado al colocar orden en Binance: {e}")
            raise ExchangeAdapterError(f"Error inesperado al colocar orden en Binance: {e}") from e

    @rate_limit(
        calls_per_minute=1200,
        weight=1,
        shared_state=RATE_LIMIT_STATE,
        logger=logging.getLogger(__name__)
    )
    @async_retry(
        max_attempts=3,
        delay=2,
        backoff_factor=2,
        exceptions=(BinanceAPIException, BinanceRequestException),
        logger=logging.getLogger(__name__)
    )
    @log_exceptions(logging.getLogger(__name__))
    @async_timing_decorator(logger=logging.getLogger(__name__))
    async def cancel_order(self, symbol: str, order_id: str) -> bool:
        """
        Cancela una orden existente en Binance.
        
        Args:
            symbol: Símbolo de trading.
            order_id: ID de la orden a cancelar.
            
        Returns:
            bool: True si la orden fue cancelada.
        """
        if not self.client:
            await self.initialize_client()
        try:
            result = await self.client.cancel_order(symbol=symbol, orderId=order_id)
            
            # Eliminar de órdenes activas
            if order_id in self.active_orders:
                del self.active_orders[order_id]
                
            self.logger.info(f"Orden cancelada correctamente: {result}")
            return True
        except BinanceAPIException as e:
            # Si la orden ya está ejecutada, considerar como éxito
            if "Unknown order" in str(e):
                self.logger.warning(f"Orden {order_id} no encontrada, posiblemente ya ejecutada o cancelada")
                # Eliminar de órdenes activas por si acaso
                if order_id in self.active_orders:
                    del self.active_orders[order_id]
                return True
            
            self.logger.error(f"Error al cancelar orden en Binance: {e}")
            raise ExchangeAdapterError(f"Error al cancelar orden en Binance: {e}") from e
        except Exception as e:
            self.logger.error(f"Error inesperado al cancelar orden en Binance: {e}")
            raise ExchangeAdapterError(f"Error inesperado al cancelar orden en Binance: {e}") from e
    
    @rate_limit(
        calls_per_minute=1200,
        weight=1,
        shared_state=RATE_LIMIT_STATE,
        logger=logging.getLogger(__name__)
    )
    @async_retry(
        max_attempts=3,
        delay=2,
        backoff_factor=2,
        exceptions=(BinanceAPIException, BinanceRequestException),
        logger=logging.getLogger(__name__)
    )
    @log_exceptions(logging.getLogger(__name__))
    @async_timing_decorator(logger=logging.getLogger(__name__))
    async def get_order_status(self, symbol: str, order_id: str) -> Dict[str, Any]:
        """
        Obtiene el estado de una orden en Binance.
        
        Args:
            symbol: Símbolo de trading.
            order_id: ID de la orden.
            
        Returns:
            Dict[str, Any]: Estado y detalles de la orden.
        """
        if not self.client:
            await self.initialize_client()
        try:
            order = await self.client.get_order(symbol=symbol, orderId=order_id)
            
            # Actualizar órdenes activas
            if order["status"] == ORDER_STATUS_FILLED:
                if order_id in self.active_orders:
                    del self.active_orders[order_id]
            else:
                self.active_orders[order_id] = order
                
            self.logger.info(f"Estado de la orden obtenido: {order}")
            return order
        except (BinanceAPIException, BinanceRequestException) as e:
            self.logger.error(f"Error al obtener estado de orden en Binance: {e}")
            raise ExchangeAdapterError(f"Error al obtener estado de orden en Binance: {e}") from e
        except Exception as e:
            self.logger.error(f"Error inesperado al obtener estado de orden en Binance: {e}")
            raise ExchangeAdapterError(f"Error inesperado al obtener estado de orden en Binance: {e}") from e

    @rate_limit(
        calls_per_minute=1200,
        weight=5,  # Las operaciones de historial suelen tener mayor peso
        shared_state=RATE_LIMIT_STATE,
        logger=logging.getLogger(__name__)
    )
    @async_retry(
        max_attempts=3,
        delay=2,
        backoff_factor=2,
        exceptions=(BinanceAPIException, BinanceRequestException),
        logger=logging.getLogger(__name__)
    )
    @log_exceptions(logging.getLogger(__name__))
    @async_timing_decorator(logger=logging.getLogger(__name__))
    async def get_recent_trades(self, symbol: str, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Obtiene las últimas operaciones en Binance.
        
        Args:
            symbol: Símbolo de trading.
            limit: Número de operaciones a obtener.
            
        Returns:
            List[Dict[str, Any]]: Lista de operaciones de trading.
        """
        if not self.client:
            await self.initialize_client()
        try:
            recent_trades = await self.client.get_recent_trades(symbol=symbol, limit=limit)
            self.logger.info(f"Obtenidas {len(recent_trades)} operaciones para {symbol}.")
            return recent_trades
        except (BinanceAPIException, BinanceRequestException) as e:
            self.logger.error(f"Error al obtener operaciones recientes: {e}")
            raise ExchangeAdapterError(f"Error al obtener operaciones recientes: {e}") from e
        except Exception as e:
            self.logger.error(f"Error inesperado: {e}")
            raise ExchangeAdapterError(f"Error inesperado al obtener operaciones recientes: {e}") from e
    
    @rate_limit(
        calls_per_minute=1200,
        weight=10,  # OHLCV suele tener mayor peso
        shared_state=RATE_LIMIT_STATE,
        logger=logging.getLogger(__name__)
    )
    @async_retry(
        max_attempts=3,
        delay=2,
        backoff_factor=2,
        exceptions=(BinanceAPIException, BinanceRequestException),
        logger=logging.getLogger(__name__)
    )
    @log_exceptions(logging.getLogger(__name__))
    @async_timing_decorator(logger=logging.getLogger(__name__))
    async def get_historical_klines(
        self, 
        symbol: str, 
        interval: str, 
        start_time: Optional[int] = None, 
        end_time: Optional[int] = None,
        limit: int = 500
    ) -> List[List[Union[int, str]]]:
        """
        Obtiene datos históricos de velas (OHLCV) de Binance.
        
        Args:
            symbol: Símbolo de trading.
            interval: Intervalo de tiempo ("1m", "5m", "1h", etc.).
            start_time: Tiempo de inicio en milisegundos.
            end_time: Tiempo de fin en milisegundos.
            limit: Número máximo de velas a obtener.
            
        Returns:
            List[List[Union[int, str]]]: Lista de velas OHLCV.
        """
        if not self.client:
            await self.initialize_client()
        try:
            klines = await self.client.get_historical_klines(
                symbol=symbol,
                interval=interval,
                start_str=start_time,
                end_str=end_time,
                limit=limit
            )
            self.logger.info(f"Obtenidas {len(klines)} velas para {symbol} con intervalo {interval}.")
            return klines
        except (BinanceAPIException, BinanceRequestException) as e:
            self.logger.error(f"Error al obtener velas históricas: {e}")
            raise ExchangeAdapterError(f"Error al obtener velas históricas: {e}") from e
        except Exception as e:
            self.logger.error(f"Error inesperado al obtener velas históricas: {e}")
            raise ExchangeAdapterError(f"Error inesperado al obtener velas históricas: {e}") from e
            
    @rate_limit(
        calls_per_minute=1200,
        weight=1,
        shared_state=RATE_LIMIT_STATE,
        logger=logging.getLogger(__name__)
    )
    @async_retry(
        max_attempts=3,
        delay=2,
        backoff_factor=2,
        exceptions=(BinanceAPIException, BinanceRequestException),
        logger=logging.getLogger(__name__)
    )
    @log_exceptions(logging.getLogger(__name__))
    @async_timing_decorator(logger=logging.getLogger(__name__))
    async def get_exchange_info(self) -> Dict[str, Any]:
        """
        Obtiene información del exchange (símbolos, límites, etc.).
        
        Returns:
            Dict[str, Any]: Información del exchange.
        """
        if not self.client:
            await self.initialize_client()
        try:
            exchange_info = await self.client.get_exchange_info()
            return exchange_info
        except (BinanceAPIException, BinanceRequestException) as e:
            self.logger.error(f"Error al obtener información del exchange: {e}")
            raise ExchangeAdapterError(f"Error al obtener información del exchange: {e}") from e
        except Exception as e:
            self.logger.error(f"Error inesperado al obtener información del exchange: {e}")
            raise ExchangeAdapterError(f"Error inesperado al obtener información del exchange: {e}") from e
    
    async def get_symbol_info(self, symbol: str) -> Dict[str, Any]:
        """
        Obtiene información específica de un símbolo de trading.
        
        Args:
            symbol: Símbolo de trading.
            
        Returns:
            Dict[str, Any]: Información del símbolo.
        """
        if not self.client:
            await self.initialize_client()
        try:
            exchange_info = await self.get_exchange_info()
            for sym_info in exchange_info['symbols']:
                if sym_info['symbol'] == symbol:
                    return sym_info
            raise ExchangeAdapterError(f"Símbolo {symbol} no encontrado")
        except Exception as e:
            if not isinstance(e, ExchangeAdapterError):
                self.logger.error(f"Error al obtener información del símbolo {symbol}: {e}")
                raise ExchangeAdapterError(f"Error al obtener información del símbolo {symbol}: {e}") from e
            raise
    
    async def subscribe_to_user_data(self, callback):
        """
        Suscribe a datos de usuario en tiempo real (balances, órdenes, etc.).
        
        Args:
            callback: Función a llamar cuando se reciben datos.
        """
        if not self.ws_manager:
            if not self.client:
                await self.initialize_client()
            # El ws_manager debería inicializarse en initialize_client
        
        try:
            await self.ws_manager.subscribe_user_data(callback)
            self.logger.info(f"Suscripción a datos de usuario iniciada correctamente")
        except Exception as e:
            self.logger.error(f"Error suscribiéndose a datos de usuario: {e}")
            raise ExchangeAdapterError(f"Error suscribiéndose a datos de usuario: {e}") from e
    
    async def subscribe_to_market_data(self, symbol: str, streams: List[str], callback):
        """
        Suscribe a datos de mercado en tiempo real.
        
        Args:
            symbol: Símbolo de trading.
            streams: Lista de streams ("ticker", "kline_1m", "depth", "trade").
            callback: Función a llamar cuando se reciben datos.
        """
        if not self.ws_manager:
            if not self.client:
                await self.initialize_client()
        
        try:
            for stream in streams:
                if stream == "ticker":
                    await self.ws_manager.subscribe_symbol_ticker(symbol, callback)
                elif stream.startswith("kline_"):
                    interval = stream.split("_")[1]
                    await self.ws_manager.subscribe_kline(symbol, interval, callback)
                elif stream == "depth":
                    await self.ws_manager.subscribe_depth(symbol, callback=callback)
                elif stream == "trade":
                    await self.ws_manager.subscribe_trades(symbol, callback)
                else:
                    self.logger.warning(f"Stream desconocido: {stream}")
            
            self.logger.info(f"Suscripción a datos de mercado iniciada correctamente para {symbol}")
        except Exception as e:
            self.logger.error(f"Error suscribiéndose a datos de mercado: {e}")
            raise ExchangeAdapterError(f"Error suscribiéndose a datos de mercado: {e}") from e

    async def close_client(self):
        """
        Cierra el cliente de Binance y WebSocket.
        """
        try:
            if self.ws_manager:
                await self.ws_manager.stop()
                self.logger.info("WebSocket manager cerrado correctamente.")
            
            if self.client:
                await self.client.close_connection()
                self.logger.info("Cliente de Binance cerrado correctamente.")
            
            self.client = None
            self.ws_manager = None
        except Exception as e:
            self.logger.error(f"Error cerrando cliente de Binance: {e}")
            raise ExchangeAdapterError(f"Error cerrando cliente de Binance: {e}") from e