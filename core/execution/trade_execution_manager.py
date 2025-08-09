# core/execution/trade_execution_manager.py

import logging
from typing import Dict, Any, List, Optional, Callable, Coroutine
from datetime import datetime, timezone
import ccxt.async_support as ccxt  # Usar la versión asíncrona de ccxt
from utils.logger import setup_module_logger, log_method_calls
from utils.logger.metric_logger import MetricLogger
import asyncio
import backoff
import numpy as np
import uuid  # Para generar IDs únicos de posiciones

from core.execution.order.order_executor import OrderExecutor
from core.execution.order.order_manager import OrderManager
from core.execution.position.position_manager import PositionManager
from core.analysis.market_data.data_manager import MarketDataManager
from core.risk.repository import RiskRepository
from core.risk.services import RiskManager 

logger = setup_module_logger('trade_execution_manager')
metrics = MetricLogger('trade_execution_manager')


@log_method_calls
class TradeExecutionManager:
    """Gestor centralizado y avanzado para la ejecución de órdenes y gestión de posiciones."""

    def __init__(self, 
                 exchange_config: Dict[str, Any],
                 market_data_manager: MarketDataManager,
                 risk_manager: Optional[RiskManager] = None,
                 notification_callbacks: Optional[List[Callable[[Dict[str, Any]], Coroutine]]] = None):
        """
        Inicializa el TradeExecutionManager con la configuración del exchange y gestores asociados.

        Args:
            exchange_config (Dict): Configuración de API para el exchange.
            market_data_manager (MarketDataManager): Gestor de datos de mercado.
            risk_manager (Optional[RiskManager], optional): Gestor de riesgos. Por defecto es None.
            notification_callbacks (Optional[List[Callable[[Dict[str, Any]], Coroutine]]], optional):
                Lista de callbacks asíncronos para notificaciones de eventos. Por defecto es None.
        """
        self.exchange_config = exchange_config
        self.market_data_manager = market_data_manager
        
        # Inicializar RiskManager si no se proporciona uno
        if risk_manager is None:
            # Crear RiskRepository - ajusta según tu configuración de base de datos
            risk_repository = RiskRepository(db_connection=None) 
            self.risk_manager = RiskManager(risk_repository, exchange_config)
        else:
            self.risk_manager = risk_manager

        self.exchange = None  # Será inicializado en async init
        self._lock = asyncio.Lock()  # Para operaciones thread-safe

        # Inicializar gestores de órdenes y posiciones
        self.order_manager = OrderManager()
        self.position_manager = PositionManager()
        self.order_executor = OrderExecutor(market_data_manager, self.order_manager)

        # Callbacks para notificaciones
        self.notification_callbacks = notification_callbacks or []

        # Tareas de monitoreo
        self.monitor_task = None

        # Apalancamiento por defecto
        self.default_leverage = self.exchange_config.get('default_leverage', 1)

    async def initialize_exchange(self):
        """Inicializa la conexión con el exchange de manera asíncrona."""
        try:
            exchange_class = getattr(ccxt, self.exchange_config.get('exchange', 'binance'))
            exchange_instance = exchange_class({
                'apiKey': self.exchange_config.get('api_key', ''),
                'secret': self.exchange_config.get('secret', ''),
                'enableRateLimit': True,
                'options': self.exchange_config.get('options', {'defaultType': 'future'})
            })
            await exchange_instance.load_markets()
            self.exchange = exchange_instance
            self.market_data_manager.set_exchange(exchange_instance)
            logger.info("Exchange inicializado correctamente.")
            metrics.increment('exchange_initialized')
        except ccxt.NetworkError as e:
            logger.error(f"Error de red inicializando el exchange: {e}")
            metrics.increment('exchange_init_network_errors')
            raise
        except ccxt.ExchangeError as e:
            logger.error(f"Error del exchange inicializando: {e}")
            metrics.increment('exchange_init_exchange_errors')
            raise
        except Exception as e:
            logger.error(f"Error inesperado inicializando el exchange: {e}")
            metrics.increment('exchange_init_unexpected_errors')
            raise

    async def close_exchange(self):
        """Cierra la conexión con el exchange."""
        try:
            if self.exchange:
                await self.exchange.close()
                logger.info("Exchange cerrado correctamente.")
                metrics.increment('exchange_closed')
        except Exception as e:
            logger.error(f"Error cerrando el exchange: {e}")
            metrics.increment('exchange_close_errors')

    async def start_monitoring_orders(self, interval: float = 5.0):
        """
        Inicia una tarea de monitoreo que actualiza el estado de las órdenes abiertas.

        Args:
            interval (float, optional): Intervalo en segundos para verificar el estado de las órdenes. Por defecto es 5.0 segundos.
        """
        if not self.monitor_task:
            self.monitor_task = asyncio.create_task(self._monitor_orders(interval))
            logger.info("Monitoreo de órdenes iniciado.")

    async def _monitor_orders(self, interval: float):
        """
        Bucle asíncrono que monitorea el estado de las órdenes abiertas.

        Args:
            interval (float): Intervalo en segundos para verificar el estado de las órdenes.
        """
        while True:
            try:
                open_orders = self.order_manager.list_open_orders()
                for order in open_orders:
                    order_id = order.get('order_id')
                    symbol = order.get('symbol')
                    if not order_id or not symbol:
                        continue
                    status = await self.order_executor.fetch_order_status(order_id, symbol)
                    if status in ['closed', 'canceled', 'expired']:
                        # Actualizar OrderManager
                        if status == 'closed':
                            self.order_manager.complete_order(order_id)
                        elif status == 'canceled':
                            self.order_manager.cancel_order(order_id)
                        # Actualizar PositionManager si la orden fue completada
                        if status == 'closed':
                            position_id = order.get('position_id')
                            pnl = self.position_manager.calculate_pnl(position_id)
                            if pnl is not None:
                                # Registrar PnL o realizar otras acciones necesarias
                                logger.info(f"PnL para posición {position_id}: {pnl}")
                        # Notificar a través de callbacks
                        event = {
                            'order_id': order_id,
                            'symbol': symbol,
                            'status': status,
                            'timestamp': datetime.now(timezone.utc).isoformat()
                        }
                        await self._notify(event)
                await asyncio.sleep(interval)
            except Exception as e:
                logger.error(f"Error en el monitoreo de órdenes: {e}")
                metrics.increment('monitoring_errors')
                await asyncio.sleep(interval)  # Esperar antes de reintentar

    async def set_leverage(self, symbol: str, leverage: int) -> bool:
        """
        Establece el apalancamiento para un símbolo específico si el exchange lo admite.

        Args:
            symbol (str): El par de mercado, e.g., 'BTC/USDT'.
            leverage (int): Nivel de apalancamiento a establecer.

        Returns:
            bool: True si se estableció el apalancamiento correctamente, False de lo contrario.
        """
        try:
            # Verificar si el exchange admite la configuración de apalancamiento
            if hasattr(self.exchange, 'set_leverage'):
                # Algunos exchanges requieren el parámetro 'marginMode', ajusta según sea necesario
                response = await self.exchange.set_leverage(leverage, symbol)
                logger.info(f"Apalancamiento establecido a {leverage} para {symbol}. Respuesta: {response}")
                metrics.increment('leverage_set')
                return True
            else:
                logger.warning(f"El exchange {self.exchange.id} no admite la configuración de apalancamiento.")
                return False
        except AttributeError:
            logger.warning(f"El exchange {self.exchange.id} no tiene el método 'set_leverage'.")
            return False
        except Exception as e:
            logger.error(f"Error estableciendo apalancamiento para {symbol}: {e}")
            metrics.increment('leverage_set_errors')
            return False

    async def execute_trade_decision(self, 
                                   symbol: str, 
                                   action: str, 
                                   amount: float, 
                                   sentiment_alignment: bool, 
                                   strategy: Optional[str] = None,
                                   risk: Optional[str] = None,
                                   price: Optional[float] = None,
                                   full_decision_context: Optional[Dict[str, Any]] = None) -> Dict:
        """
        Ejecuta una decisión de trading basada en análisis técnico y de sentimiento.

        Args:
            symbol (str): El par de mercado, e.g., 'BTC/USDT'.
            action (str): Acción a tomar ('BUY', 'SELL', 'HOLD').
            amount (float): Cantidad a comprar o vender.
            sentiment_alignment (bool): Si la acción está alineada con el sentimiento.
            strategy (Optional[str], optional): Nombre de la estrategia utilizada. Por defecto es None.
            risk (Optional[str], optional): Nivel de riesgo asociado. Por defecto es None.
            price (Optional[float], optional): Precio para órdenes limit.

        Returns:
            Dict: Respuesta de la API del exchange o estado de la operación.
        """
        if action.upper() == 'HOLD':
            logger.debug("Acción HOLD seleccionada. No se ejecutará ninguna orden.")
            metrics.increment('hold_actions')
            return {"status": "HOLD"}

        try:
            async with self._lock:
                # Integrar validación de riesgo si RiskManager está disponible
                if self.risk_manager:
                    risk_ok = await self.risk_manager.validate_order_risk(symbol, action, amount, price)
                    if not risk_ok:
                        logger.warning(f"Orden rechazada por evaluación de riesgo: {action} {amount} {symbol} at {price}")
                        metrics.increment('orders_rejected_risk')
                        return {"status": "ORDER_REJECTED_RISK"}

                # ======== SOPHISTICATED STRATEGY INJECTION ========
                # Apply sophisticated decision logic if full context is available
                enhanced_params = await self._apply_sophisticated_analysis(
                    symbol, action, amount, price, strategy, full_decision_context
                )
                
                # Use enhanced parameters from sophisticated analysis
                final_amount = enhanced_params.get('amount', amount)
                final_price = enhanced_params.get('price', price)
                order_type = enhanced_params.get('order_type', 'LIMIT' if price else 'MARKET')
                sophisticated_strategy = enhanced_params.get('strategy', strategy)
                # ===================================================

                # Ejecutar la orden utilizando OrderExecutor with sophisticated parameters
                order_response = await self.order_executor.submit_order(
                    symbol=symbol,
                    order_type=order_type,
                    side=action.upper(),
                    amount=final_amount,  # Use sophisticated amount
                    price=final_price      # Use sophisticated price
                )

                if order_response.get('status') == 'ORDER_EXECUTED':
                    order_id = order_response.get('order_id')
                    position_id = str(uuid.uuid4())
                    # Asociar la orden con una posición using sophisticated parameters
                    self.position_manager.open_position(position_id, {
                        'symbol': symbol,
                        'side': action.upper(),
                        'amount': final_amount,  # Use sophisticated amount
                        'entry_price': final_price if final_price else await self.market_data_manager.get_current_price(symbol),
                        'status': 'open',
                        'strategy': sophisticated_strategy if sophisticated_strategy else "Unknown",
                        'risk': risk if risk else "Unknown",
                        'timestamp': datetime.now(timezone.utc).isoformat(),
                        # Include sophisticated analysis context
                        'decision_context': full_decision_context
                    })

                    # Establecer apalancamiento si es necesario
                    leverage = self.default_leverage
                    leverage_set = await self.set_leverage(symbol, leverage)
                    if not leverage_set:
                        logger.warning(f"No se pudo establecer el apalancamiento a {leverage} para {symbol}")

                    # Notificar a través de callbacks
                    event = {
                        'order_id': order_id,
                        'position_id': position_id,
                        'symbol': symbol,
                        'action': action.upper(),
                        'amount': amount,
                        'price': price,
                        'status': 'submitted',
                        'strategy': strategy if strategy else "Unknown",
                        'risk': risk if risk else "Unknown",
                        'timestamp': datetime.now(timezone.utc).isoformat()
                    }
                    await self._notify(event)

                    logger.info(f"Orden ejecutada y registrada con ID: {order_id}")
                    metrics.increment('orders_executed')
                    return {"status": "ORDER_EXECUTED", "order_id": order_id, "position_id": position_id}
                else:
                    logger.error(f"No se pudo ejecutar la orden: {order_response.get('error')}")
                    metrics.increment('order_execution_failed')
                    return {"status": "ORDER_FAILED", "error": order_response.get('error')}

        except Exception as e:
            logger.error(f"Error ejecutando decisión de trading: {e}")
            metrics.increment('trade_execution_errors')
            return {"error": str(e)}

    async def cancel_order(self, order_id: str, symbol: str) -> Dict:
        """
        Cancela una orden activa en el exchange.

        Args:
            order_id (str): ID de la orden a cancelar.
            symbol (str): El par de mercado asociado a la orden.

        Returns:
            Dict: Respuesta de la API del exchange.
        """
        try:
            response = await self.order_executor.cancel_order(order_id, symbol)
            if response.get('status') == 'CANCELED':
                # Actualizar OrderManager
                self.order_manager.cancel_order(order_id)

                # Actualizar PositionManager si es necesario
                order = self.order_manager.get_order(order_id)
                if order and 'position_id' in order:
                    position_id = order['position_id']
                    self.position_manager.close_position(position_id, {
                        'status': 'canceled',
                        'close_timestamp': datetime.now(timezone.utc).isoformat(),
                        'strategy': order.get('strategy', "Unknown"),
                        'risk': order.get('risk', "Unknown")
                    })

                # Notificar a través de callbacks
                event = {
                    'order_id': order_id,
                    'symbol': symbol,
                    'status': 'canceled',
                    'timestamp': datetime.now(timezone.utc).isoformat()
                }
                await self._notify(event)

                logger.info(f"Orden cancelada: {order_id}")
                metrics.increment('orders_cancelled')
                return {"status": "CANCELED"}
            else:
                logger.error(f"No se pudo cancelar la orden: {order_id}. Error: {response.get('error')}")
                metrics.increment('order_cancellation_failed')
                return {"status": "CANCEL_ORDER_FAILED", "error": response.get('error')}
        except Exception as e:
            logger.error(f"Error cancelando orden {order_id}: {e}")
            metrics.increment('order_cancellation_errors')
            return {"error": str(e)}

    async def fetch_open_orders(self, symbol: Optional[str] = None) -> Dict:
        """
        Obtiene las órdenes abiertas en el exchange.

        Args:
            symbol (Optional[str], optional): El par de mercado para filtrar órdenes. Si no se especifica, se obtienen todas.

        Returns:
            Dict: Lista de órdenes abiertas.
        """
        try:
            orders = await self.order_executor.fetch_open_orders(symbol)
            logger.info(f"Órdenes abiertas obtenidas: {len(orders)} órdenes.")
            metrics.increment('open_orders_fetched', len(orders))
            return {"open_orders": orders}
        except Exception as e:
            logger.error(f"Error obteniendo órdenes abiertas: {e}")
            metrics.increment('open_orders_fetch_errors')
            return {"error": str(e)}

    async def get_balance(self) -> Dict:
        """
        Obtiene el balance de la cuenta en el exchange.

        Returns:
            Dict: Información del balance.
        """
        try:
            balance = await self.order_executor.fetch_balance()
            logger.info(f"Balance obtenido: {balance}")
            metrics.increment('balance_fetched')
            return balance
        except Exception as e:
            logger.error(f"Error obteniendo balance: {e}")
            metrics.increment('balance_fetch_errors')
            return {"error": str(e)}

    async def close_all_positions(self) -> Dict:
        """
        Cierra todas las posiciones abiertas de manera robusta.

        Returns:
            Dict: Resumen del cierre de posiciones.
        """
        try:
            open_positions = self.position_manager.list_open_positions()
            closed_positions = []
            for position in open_positions:
                symbol = position['symbol']
                side = 'SELL' if position.get('side', '').upper() == 'BUY' else 'BUY'  # Invertir el lado para cerrar
                amount = position['amount']
                strategy = position.get('strategy', "Unknown")
                risk = position.get('risk', "Unknown")
                order_response = await self.execute_trade_decision(
                    symbol=symbol,
                    action=side,
                    amount=amount,
                    sentiment_alignment=True,
                    strategy=strategy,
                    risk=risk,
                    price=None  # Orden de mercado para cierre inmediato
                )
                closed_positions.append(order_response)
            logger.info(f"Posiciones cerradas: {closed_positions}")
            metrics.increment('positions_closed', len(closed_positions))
            return {"closed_positions": closed_positions}
        except Exception as e:
            logger.error(f"Error cerrando posiciones: {e}")
            metrics.increment('positions_closure_errors')
            return {"error": str(e)}

    async def adjust_position(self, position_id: str, new_amount: float) -> Dict:
        """
        Ajusta el tamaño de una posición existente.

        Args:
            position_id (str): ID de la posición a ajustar.
            new_amount (float): Nuevo tamaño de la posición.

        Returns:
            Dict: Respuesta de la API del exchange o estado de la operación.
        """
        try:
            async with self._lock:
                position = self.position_manager.get_position(position_id)
                if not position:
                    logger.error(f"Posición no encontrada: {position_id}")
                    return {"status": "POSITION_NOT_FOUND"}

                current_amount = position.get('amount', 0.0)
                if new_amount == current_amount:
                    logger.info(f"No se requiere ajuste para la posición {position_id}. Monto igual.")
                    return {"status": "NO_ADJUSTMENT_NEEDED"}

                action = 'BUY' if new_amount > current_amount else 'SELL'
                amount_diff = abs(new_amount - current_amount)

                logger.info(f"Ajustando posición {position_id}: {action} {amount_diff} unidades")

                # Ejecutar la orden de ajuste
                order_response = await self.order_executor.submit_order(
                    symbol=position['symbol'],
                    order_type='MARKET',
                    side=action,
                    amount=amount_diff
                )

                if order_response.get('status') == 'ORDER_EXECUTED':
                    # Actualizar la posición
                    self.position_manager.update_position(position_id, {
                        'amount': new_amount,
                        'last_adjusted': datetime.now(timezone.utc).isoformat()
                    })

                    # Notificar a través de callbacks
                    event = {
                        'position_id': position_id,
                        'symbol': position['symbol'],
                        'action': action,
                        'amount': amount_diff,
                        'status': 'adjusted',
                        'timestamp': datetime.now(timezone.utc).isoformat()
                    }
                    await self._notify(event)

                    logger.info(f"Posición {position_id} ajustada con éxito. Orden ID: {order_response.get('order_id')}")
                    metrics.increment('positions_adjusted')
                    return {"status": "POSITION_ADJUSTED", "order_id": order_response.get('order_id')}
                else:
                    logger.error(f"Error ejecutando orden de ajuste: {order_response.get('error')}")
                    metrics.increment('position_adjustment_failed')
                    return {"status": "ADJUST_ORDER_FAILED", "error": order_response.get('error')}

        except Exception as e:
            logger.error(f"Error ajustando posición {position_id}: {e}")
            metrics.increment('position_adjustment_errors')
            return {"error": str(e)}

    async def adjust_sl_tp(self, position_id: str, new_sl: float, new_tp: float) -> Dict:
        """
        Ajusta los niveles de Stop Loss (SL) y Take Profit (TP) de una posición existente.

        Args:
            position_id (str): ID de la posición a ajustar.
            new_sl (float): Nuevo nivel de Stop Loss.
            new_tp (float): Nuevo nivel de Take Profit.

        Returns:
            Dict: Respuesta de la API del exchange o estado de la operación.
        """
        try:
            async with self._lock:
                position = self.position_manager.get_position(position_id)
                if not position:
                    logger.error(f"Posición no encontrada: {position_id}")
                    return {"status": "POSITION_NOT_FOUND"}

                symbol = position.get('symbol')
                order_id = position.get('order_id')

                if not order_id:
                    logger.error(f"No hay una orden asociada a la posición: {position_id}")
                    return {"status": "NO_ASSOCIATED_ORDER"}

                # Cancelar la orden existente
                cancel_response = await self.order_executor.cancel_order(order_id, symbol)
                if cancel_response.get('status') != 'CANCELED':
                    logger.error(f"No se pudo cancelar la orden existente: {order_id}")
                    return {"status": "CANCEL_ORDER_FAILED"}

                # Ejecutar una nueva orden con los nuevos niveles de SL y TP
                # Nota: La implementación de SL/TP puede variar según el exchange
                # Asegúrate de que tu exchange soporte órdenes con SL y TP
                new_order_response = await self.order_executor.submit_order(
                    symbol=symbol,
                    order_type='STOP_LIMIT',  # O el tipo que tu exchange soporte para SL/TP
                    side=position['action'],
                    amount=position['amount'],
                    stop_price=new_sl,
                    limit_price=new_tp
                )

                if new_order_response.get('status') == 'ORDER_EXECUTED':
                    # Actualizar la posición con los nuevos SL y TP
                    self.position_manager.update_position(position_id, {
                        'stop_loss': new_sl,
                        'take_profit': new_tp,
                        'order_id': new_order_response.get('order_id'),
                        'last_adjusted': datetime.now(timezone.utc).isoformat()
                    })

                    # Notificar a través de callbacks
                    event = {
                        'position_id': position_id,
                        'symbol': symbol,
                        'stop_loss': new_sl,
                        'take_profit': new_tp,
                        'order_id': new_order_response.get('order_id'),
                        'status': 'sl_tp_adjusted',
                        'timestamp': datetime.now(timezone.utc).isoformat()
                    }
                    await self._notify(event)

                    logger.info(f"Nuevos niveles de SL y TP establecidos para posición {position_id}. Nueva Orden ID: {new_order_response.get('order_id')}")
                    metrics.increment('sl_tp_adjusted')
                    return {"status": "SL_TP_ADJUSTED", "new_order_id": new_order_response.get('order_id')}
                else:
                    logger.error(f"Error ejecutando nueva orden con SL y TP ajustados: {new_order_response.get('error')}")
                    metrics.increment('sl_tp_adjustment_failed')
                    return {"status": "NEW_ORDER_FAILED", "error": new_order_response.get('error')}

        except Exception as e:
            logger.error(f"Error ajustando SL/TP para posición {position_id}: {e}")
            metrics.increment('sl_tp_adjustment_errors')
            return {"error": str(e)}

    async def _notify(self, event: Dict[str, Any]):
        """
        Envía notificaciones a través de los callbacks registrados.

        Args:
            event (Dict[str, Any]): Datos del evento a notificar.
        """
        for callback in self.notification_callbacks:
            try:
                await callback(event)
            except Exception as e:
                logger.error(f"Error en callback de notificación: {e}")
                metrics.increment('notification_callback_errors')

    async def cleanup(self):
        """Limpia recursos y cierra conexiones."""
        try:
            if self.monitor_task:
                self.monitor_task.cancel()
                try:
                    await self.monitor_task
                except asyncio.CancelledError:
                    logger.info("Tarea de monitoreo cancelada.")
            await self.close_exchange()
            logger.info("Recursos del TradeExecutionManager liberados correctamente.")
            metrics.increment('trade_execution_manager_cleanup')
        except Exception as e:
            logger.error(f"Error durante la limpieza: {e}")
            metrics.increment('trade_execution_manager_cleanup_errors')

    async def __aenter__(self):
        """Soporte para context manager asíncrono."""
        await self.initialize_exchange()
        await self.start_monitoring_orders()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Limpieza al salir del context manager asíncrono."""
        await self.cleanup()

    # Métodos adicionales para soporte de backtest
    def set_backtest_mode(self, enabled: bool = True):
        """
        Activa o desactiva el modo backtest.
        
        Args:
            enabled (bool): True para activar modo backtest, False para modo live.
        """
        self.is_backtest = enabled
        # Configurar componentes para modo backtest
        if enabled:
            self.market_data_manager.set_backtest_mode(True)
            self.order_executor.set_backtest_mode(True)
            self.position_manager.set_backtest_mode(True)
            logger.info("Modo backtest activado")
        else:
            self.market_data_manager.set_backtest_mode(False)
            self.order_executor.set_backtest_mode(False)
            self.position_manager.set_backtest_mode(False)
            logger.info("Modo backtest desactivado")

    async def initialize_backtest(self, config: Dict[str, Any]):
        """
        Inicializa el entorno para backtest.
        
        Args:
            config (Dict[str, Any]): Configuración específica para backtest.
        """
        try:
            self.set_backtest_mode(True)
            
            # Configurar balance inicial y otros parámetros de backtest
            self.initial_balance = config.get('initial_balance', 10000)
            self.commission = config.get('commission', 0.001)
            self.slippage = config.get('slippage', 0.0005)
            
            # Inicializar datos históricos
            await self.market_data_manager.initialize_backtest_data(
                symbol=config.get('symbol'),
                timeframe=config.get('timeframe'),
                start_date=config.get('start_date'),
                end_date=config.get('end_date')
            )
            
            logger.info("Entorno de backtest inicializado correctamente")
            
        except Exception as e:
            logger.error(f"Error inicializando entorno de backtest: {e}")
            raise

    def get_backtest_results(self) -> Dict[str, Any]:
        """
        Obtiene los resultados del backtest.
        
        Returns:
            Dict[str, Any]: Resultados detallados del backtest.
        """
        if not getattr(self, 'is_backtest', False):
            return {"error": "No está en modo backtest"}
            
        try:
            trades = self.position_manager.get_closed_positions()
            metrics_backtest = self._calculate_backtest_metrics(trades)
            
            return {
                "trades": trades,
                "metrics": metrics_backtest,
                "initial_balance": self.initial_balance,
                "final_balance": self._calculate_final_balance(trades),
                "commission_paid": self._calculate_total_commission(trades),
                "slippage_impact": self._calculate_slippage_impact(trades)
            }
        except Exception as e:
            logger.error(f"Error obteniendo resultados de backtest: {e}")
            return {"error": str(e)}

    def _calculate_backtest_metrics(self, trades: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Calcula métricas detalladas del backtest.
        
        Args:
            trades (List[Dict[str, Any]]): Lista de operaciones realizadas.
            
        Returns:
            Dict[str, Any]: Métricas calculadas.
        """
        try:
            if not trades:
                return {}
                
            winning_trades = [t for t in trades if t['pnl'] > 0]
            losing_trades = [t for t in trades if t['pnl'] <= 0]
            
            return {
                "total_trades": len(trades),
                "winning_trades": len(winning_trades),
                "losing_trades": len(losing_trades),
                "win_rate": len(winning_trades) / len(trades) if trades else 0,
                "average_profit": sum(t['pnl'] for t in winning_trades) / len(winning_trades) if winning_trades else 0,
                "average_loss": sum(t['pnl'] for t in losing_trades) / len(losing_trades) if losing_trades else 0,
                "largest_win": max(t['pnl'] for t in trades) if trades else 0,
                "largest_loss": min(t['pnl'] for t in trades) if trades else 0,
                "profit_factor": self._calculate_profit_factor(winning_trades, losing_trades),
                "max_drawdown": self._calculate_max_drawdown(trades),
                "sharpe_ratio": self._calculate_sharpe_ratio(trades)
            }
        except Exception as e:
            logger.error(f"Error calculando métricas de backtest: {e}")
            return {}

    def _calculate_profit_factor(self, winning_trades: List[Dict], losing_trades: List[Dict]) -> float:
        """Calcula el factor de beneficio."""
        total_profit = sum(t['pnl'] for t in winning_trades)
        total_loss = abs(sum(t['pnl'] for t in losing_trades))
        return total_profit / total_loss if total_loss != 0 else float('inf')

    def _calculate_max_drawdown(self, trades: List[Dict]) -> float:
        """Calcula el máximo drawdown."""
        try:
            balance = self.initial_balance
            peak = balance
            max_drawdown = 0
            
            for trade in trades:
                balance += trade['pnl']
                if balance > peak:
                    peak = balance
                drawdown = (peak - balance) / peak
                max_drawdown = max(max_drawdown, drawdown)
                
            return max_drawdown
        except Exception as e:
            logger.error(f"Error calculando máximo drawdown: {e}")
            return 0.0

    def _calculate_sharpe_ratio(self, trades: List[Dict], risk_free_rate: float = 0.02) -> float:
        """Calcula el ratio de Sharpe."""
        try:
            if not trades:
                return 0.0
                
            returns = []
            balance = self.initial_balance
            
            for trade in trades:
                returns.append(trade['pnl'] / balance)
                balance += trade['pnl']
                
            if not returns:
                return 0.0
                
            returns_std = np.std(returns)
            if returns_std == 0:
                return 0.0
                
            returns_mean = np.mean(returns)
            sharpe = (returns_mean - risk_free_rate / 252) / returns_std * np.sqrt(252)
            
            return sharpe
        except Exception as e:
            logger.error(f"Error calculando ratio de Sharpe: {e}")
            return 0.0

    def _calculate_final_balance(self, trades: List[Dict[str, Any]]) -> float:
        """Calcula el balance final después de todas las operaciones."""
        try:
            balance = self.initial_balance
            for trade in trades:
                balance += trade['pnl']
            return balance
        except Exception as e:
            logger.error(f"Error calculando balance final: {e}")
            return self.initial_balance

    def _calculate_total_commission(self, trades: List[Dict[str, Any]]) -> float:
        """Calcula la comisión total pagada en todas las operaciones."""
        try:
            total_commission = sum(t.get('commission', 0) for t in trades)
            return total_commission
        except Exception as e:
            logger.error(f"Error calculando comisión total: {e}")
            return 0.0

    def _calculate_slippage_impact(self, trades: List[Dict[str, Any]]) -> float:
        """Calcula el impacto del deslizamiento (slippage) en las operaciones."""
        try:
            total_slippage = sum(t.get('slippage', 0) for t in trades)
            return total_slippage
        except Exception as e:
            logger.error(f"Error calculando impacto del slippage: {e}")
            return 0.0

    async def _apply_sophisticated_analysis(self, 
                                          symbol: str, 
                                          action: str, 
                                          amount: float, 
                                          price: Optional[float], 
                                          strategy: Optional[str],
                                          full_decision_context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Apply sophisticated analysis from DecisionEngine to enhance trade execution.
        This is where the superior strategy logic is injected into execution.
        
        Args:
            symbol: Trading pair
            action: Trade action (BUY/SELL)
            amount: Base amount
            price: Base price
            strategy: Strategy name
            full_decision_context: Full decision context from DecisionEngine
            
        Returns:
            Enhanced execution parameters with sophisticated adjustments
        """
        try:
            # Initialize enhanced parameters with defaults
            enhanced_params = {
                'amount': amount,
                'price': price,
                'order_type': 'LIMIT' if price else 'MARKET',
                'strategy': strategy
            }
            
            # If no sophisticated context is available, return basic parameters
            if not full_decision_context:
                logger.debug("No sophisticated decision context available, using basic execution")
                return enhanced_params
            
            # ======== SOPHISTICATED ANALYSIS APPLICATION ========
            
            # 1. Confidence-Based Position Sizing
            confidence = full_decision_context.get('confidence', 0.5)
            if confidence > 0.8:  # High confidence
                enhanced_params['amount'] = amount * 1.2  # Increase position by 20%
                logger.info(f"High confidence ({confidence:.2f}): Increasing position size by 20%")
            elif confidence < 0.3:  # Low confidence
                enhanced_params['amount'] = amount * 0.5  # Reduce position by 50%
                logger.info(f"Low confidence ({confidence:.2f}): Reducing position size by 50%")
            
            # 2. Market Conditions Adjustment
            market_conditions = full_decision_context.get('market_conditions', {})
            volatility = full_decision_context.get('volatility', 0.02)
            
            if volatility > 0.05:  # High volatility
                enhanced_params['order_type'] = 'LIMIT'  # Use limit orders in volatile markets
                # Adjust price based on direction to improve fill rate
                current_price = await self.market_data_manager.get_current_price(symbol)
                if current_price and action.upper() == 'BUY':
                    enhanced_params['price'] = current_price * 1.001  # Slightly above market
                elif current_price and action.upper() == 'SELL':
                    enhanced_params['price'] = current_price * 0.999  # Slightly below market
                logger.info(f"High volatility ({volatility:.3f}): Using LIMIT order with adjusted price")
            
            # 3. Technical Analysis Integration
            technical_analysis = full_decision_context.get('technical_analysis', {})
            if technical_analysis:
                # Use technical levels for better execution
                support_level = technical_analysis.get('support_level')
                resistance_level = technical_analysis.get('resistance_level')
                
                if action.upper() == 'BUY' and support_level:
                    # For buys, try to get price closer to support
                    enhanced_params['price'] = min(enhanced_params.get('price', float('inf')), support_level * 1.002)
                elif action.upper() == 'SELL' and resistance_level:
                    # For sells, try to get price closer to resistance  
                    enhanced_params['price'] = max(enhanced_params.get('price', 0), resistance_level * 0.998)
                
                logger.info(f"Technical analysis applied: support={support_level}, resistance={resistance_level}")
            
            # 4. Sentiment Analysis Integration
            sentiment_analysis = full_decision_context.get('sentiment_analysis', {})
            sentiment_score = sentiment_analysis.get('compound_score', 0)
            
            if abs(sentiment_score) > 0.7:  # Strong sentiment
                # In strong sentiment, use market orders for quick execution
                enhanced_params['order_type'] = 'MARKET'
                logger.info(f"Strong sentiment ({sentiment_score:.2f}): Using MARKET order for quick execution")
            
            # 5. AI Analysis Integration (DeepSeek R1)
            ai_analysis = full_decision_context.get('ai_analysis', {})
            if ai_analysis:
                ai_confidence = ai_analysis.get('confidence', 0.5)
                ai_urgency = ai_analysis.get('urgency', 'normal')
                
                if ai_urgency == 'high':
                    enhanced_params['order_type'] = 'MARKET'
                    logger.info("AI indicates high urgency: Using MARKET order")
                elif ai_confidence > 0.9:
                    # Very high AI confidence allows for larger positions
                    enhanced_params['amount'] = min(enhanced_params['amount'] * 1.5, amount * 2.0)
                    logger.info(f"Very high AI confidence ({ai_confidence:.2f}): Increasing position further")
            
            # 6. Pattern Analysis Integration
            pattern_analysis = full_decision_context.get('pattern_analysis', {})
            detected_patterns = pattern_analysis.get('patterns', [])
            
            for pattern in detected_patterns:
                if pattern.get('reliability', 0) > 0.8:
                    # High reliability patterns deserve more aggressive positioning
                    enhanced_params['amount'] = min(enhanced_params['amount'] * 1.1, amount * 1.5)
                    logger.info(f"High reliability pattern detected: {pattern.get('name', 'Unknown')}")
                    break
            
            # 7. Risk Assessment Integration
            risk_assessment = full_decision_context.get('risk_assessment', {})
            risk_score = risk_assessment.get('overall_risk', 0.5)
            
            if risk_score > 0.7:  # High risk
                enhanced_params['amount'] = enhanced_params['amount'] * 0.7  # Reduce position
                logger.warning(f"High risk detected ({risk_score:.2f}): Reducing position size")
            
            # Ensure amount doesn't go below minimum threshold
            enhanced_params['amount'] = max(enhanced_params['amount'], amount * 0.1)
            
            # Log the sophisticated enhancements applied
            logger.info(f"Sophisticated analysis applied to {symbol} {action}:")
            logger.info(f"  Original amount: {amount}, Enhanced: {enhanced_params['amount']:.6f}")
            logger.info(f"  Order type: {enhanced_params['order_type']}")
            logger.info(f"  Confidence: {confidence:.2f}, Volatility: {volatility:.3f}")
            
            # Aquí, la gota de datos, habiendo recorrido todos los afluentes de información, se prepara para volver al océano del mercado.
            
            metrics.increment('sophisticated_analysis_applied')
            return enhanced_params
            
        except Exception as e:
            logger.error(f"Error in sophisticated analysis: {str(e)}")
            # Return basic parameters on error
            return {
                'amount': amount,
                'price': price,
                'order_type': 'LIMIT' if price else 'MARKET',
                'strategy': strategy
            }
