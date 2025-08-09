"""
System Integration Manager - Connects all components of the trading bot system.

This module serves as the central integration point that connects:
- Exchange adapters
- Data pipeline
- Decision engine
- Risk management
- DeepSeek R1 AI integration
- GUI components
"""

import asyncio
import logging
import queue
import threading
import time
from typing import Dict, Any, List, Optional, Callable, Tuple, Union
from datetime import datetime, timezone

from config.config import Config
from core.analysis.market_data.data_manager import MarketDataManager
from core.execution.trade_execution_manager import TradeExecutionManager
from core.risk.advanced_risk_manager import AdvancedRiskManager
from core.risk.ai_risk_analyzer import AIRiskAnalyzer
from core.risk.repository import RiskRepository
from core.analysis.decision.engine import DecisionEngine
from core.risk.ai_risk_analyzer import AIRiskAnalyzer
from utils.logger.base_logger import setup_module_logger
from utils.logger.metric_logger import MetricLogger
from utils.error_handling.decorators import async_retry, log_exceptions

logger = setup_module_logger('system_integrator')
metrics = MetricLogger('system_integrator')

class SystemIntegrator:
    """
    Central integration manager that connects all system components.
    Manages data flow, error handling, and communication between modules.
    """
    
    def __init__(self, config: Config, event_callback: Optional[Callable[[Dict[str, Any]], None]] = None):
        """
        Initialize the system integrator with application configuration.
        
        Args:
            config: Application configuration
            event_callback: Optional callback for system events to be displayed in UI
        """
        self.config = config
        self.event_callback = event_callback
        
        # Initialize component states
        self.initialized = False
        self.running = False
        self.paper_trading = config.get('paper_trading', True)
        
        # Setup event queues for thread-safe communication
        self.gui_event_queue = queue.Queue()
        self.command_queue = queue.Queue()
        
        # Components will be initialized in start method
        self.market_data_manager = None
        self.risk_repository = None
        self.advanced_risk_manager = None
        self.ai_risk_analyzer = None
        self.decision_engine = None
        self.trade_execution_manager = None
        self.deepseek_api = None
        
        # Threading and async related attributes
        self.main_event_loop = None
        self.thread_pool = None
        self._shutdown_event = asyncio.Event()
        
        logger.info("System Integrator initialized")
        metrics.increment('system_integrator_initialized')
        
    async def initialize(self):
        """Initialize all system components."""
        try:
            logger.info("Initializing all system components...")
            
            # Initialize critical components first
            self.risk_repository = RiskRepository(config=self.config)
            self.market_data_manager = MarketDataManager(config=self.config)
            
            
            # Initialize AI risk analyzer with DeepSeek integration
            self.ai_risk_analyzer = AIRiskAnalyzer(config=self.config.get('ai_risk', {}))
            
            # Initialize advanced risk management system
            self.advanced_risk_manager = AdvancedRiskManager(
                config=self.config.get('risk', {}),
                risk_repository=self.risk_repository
            )
            
            # Initialize exchange connection through the execution manager
            self.trade_execution_manager = TradeExecutionManager(
                exchange_config=self.config.get('exchange', {}),
                market_data_manager=self.market_data_manager,
                risk_manager=self.advanced_risk_manager,
                notification_callbacks=[self._handle_trade_notification]
            )
            
            # Initialize decision engine with configuration only (matches DecisionEngine constructor)
            self.decision_engine = DecisionEngine(
                config=self.config.get('decision_engine', {})
            )
            
            # Initialize exchange connections
            if not self.paper_trading:
                await self.trade_execution_manager.initialize_exchange()
                logger.info("Live trading mode: Exchange connection initialized")
            else:
                logger.info("Paper trading mode active: Using simulated exchange")
            
            # Exchange components to the advanced risk manager
            account_data = await self._get_account_data()
            await self.advanced_risk_manager.initialize(account_data)
            
            self.initialized = True
            logger.info("All system components initialized successfully")
            metrics.increment('system_initialization_completed')
            
            # Send system status update
            self._send_system_status({
                'trading': {'status': 'READY', 'message': 'Initialized'},
                'exchange': {'status': 'OK', 'message': 'Connected' if not self.paper_trading else 'Simulation'},
                'database': {'status': 'OK', 'message': 'Connected'},
                'ai': {'status': 'OK', 'message': 'Ready'},
                'risk': {'status': 'OK', 'message': 'Monitoring'},
                'order': {'status': 'READY', 'message': 'Ready'}
            })
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to initialize system components: {str(e)}")
            metrics.increment('system_initialization_failed')
            
            # Send system status update with error
            self._send_system_status({
                'trading': {'status': 'ERROR', 'message': 'Initialization failed'},
                'exchange': {'status': 'ERROR', 'message': str(e)},
                'database': {'status': 'UNKNOWN', 'message': 'Unknown'},
                'ai': {'status': 'UNKNOWN', 'message': 'Unknown'},
                'risk': {'status': 'UNKNOWN', 'message': 'Unknown'},
                'order': {'status': 'ERROR', 'message': 'Initialization failed'}
            })
            
            return False
    
    async def start(self):
        """Start the trading system."""
        if self.running:
            logger.warning("System is already running")
            return
            
        if not self.initialized:
            success = await self.initialize()
            if not success:
                logger.error("Cannot start system: initialization failed")
                return
        
        try:
            logger.info("Starting trading system...")
            self._send_log("Starting trading system...", "INFO")
            
            # Set up the main trading loop
            self.running = True
            asyncio.create_task(self._trading_loop())
            
            # Start monitoring orders if not in paper trading mode
            if not self.paper_trading:
                await self.trade_execution_manager.start_monitoring_orders()
            
            # Send system status update
            self._send_system_status({
                'trading': {'status': 'OK', 'message': 'Running'},
                'exchange': {'status': 'OK', 'message': 'Connected' if not self.paper_trading else 'Simulation'},
                'database': {'status': 'OK', 'message': 'Connected'},
                'ai': {'status': 'OK', 'message': 'Active'},
                'risk': {'status': 'OK', 'message': 'Monitoring'},
                'order': {'status': 'OK', 'message': 'Ready'}
            })
            
            logger.info("Trading system started successfully")
            self._send_log("Trading system started successfully", "INFO")
            metrics.increment('system_started')
            
        except Exception as e:
            self.running = False
            logger.error(f"Failed to start trading system: {str(e)}")
            self._send_log(f"Failed to start trading system: {str(e)}", "ERROR")
            metrics.increment('system_start_failed')
            
            # Send system status update with error
            self._send_system_status({
                'trading': {'status': 'ERROR', 'message': 'Start failed'},
                'exchange': {'status': 'UNKNOWN', 'message': 'Unknown'},
                'database': {'status': 'UNKNOWN', 'message': 'Unknown'},
                'ai': {'status': 'UNKNOWN', 'message': 'Unknown'},
                'risk': {'status': 'UNKNOWN', 'message': 'Unknown'},
                'order': {'status': 'ERROR', 'message': 'Start failed'}
            })
    
    async def stop(self):
        """Stop the trading system."""
        if not self.running:
            logger.warning("System is not running")
            return
            
        try:
            logger.info("Stopping trading system...")
            self._send_log("Stopping trading system...", "INFO")
            
            # Signal shutdown to all loops
            self._shutdown_event.set()
            self.running = False
            
            # Stop the trade execution manager
            if self.trade_execution_manager:
                await self.trade_execution_manager.cleanup()
            
            # Send system status update
            self._send_system_status({
                'trading': {'status': 'INACTIVE', 'message': 'Stopped'},
                'exchange': {'status': 'OK', 'message': 'Connected' if not self.paper_trading else 'Simulation'},
                'database': {'status': 'OK', 'message': 'Connected'},
                'ai': {'status': 'INACTIVE', 'message': 'Idle'},
                'risk': {'status': 'INACTIVE', 'message': 'Idle'},
                'order': {'status': 'INACTIVE', 'message': 'Idle'}
            })
            
            logger.info("Trading system stopped successfully")
            self._send_log("Trading system stopped successfully", "INFO")
            metrics.increment('system_stopped')
            
        except Exception as e:
            logger.error(f"Error stopping trading system: {str(e)}")
            self._send_log(f"Error stopping trading system: {str(e)}", "ERROR")
            metrics.increment('system_stop_failed')
    
    async def reset(self):
        """Reset the trading system to initial state."""
        try:
            logger.info("Resetting trading system...")
            self._send_log("Resetting trading system...", "WARNING")
            
            # Stop if running
            if self.running:
                await self.stop()
            
            # Reset initialized flag
            self.initialized = False
            
            # Clear any queued events
            while not self.gui_event_queue.empty():
                self.gui_event_queue.get_nowait()
                
            while not self.command_queue.empty():
                self.command_queue.get_nowait()
            
            # Clear shutdown event
            self._shutdown_event.clear()
            
            # Send system status update
            self._send_system_status({
                'trading': {'status': 'INACTIVE', 'message': 'Reset'},
                'exchange': {'status': 'UNKNOWN', 'message': 'Disconnected'},
                'database': {'status': 'UNKNOWN', 'message': 'Disconnected'},
                'ai': {'status': 'UNKNOWN', 'message': 'Not initialized'},
                'risk': {'status': 'UNKNOWN', 'message': 'Not initialized'},
                'order': {'status': 'UNKNOWN', 'message': 'Not initialized'}
            })
            
            logger.info("Trading system reset completed")
            self._send_log("Trading system reset completed", "INFO")
            metrics.increment('system_reset')
            
        except Exception as e:
            logger.error(f"Error resetting trading system: {str(e)}")
            self._send_log(f"Error resetting trading system: {str(e)}", "ERROR")
            metrics.increment('system_reset_failed')
    
    async def enable_paper_trading(self, enabled: bool = True):
        """Enable or disable paper trading mode."""
        if self.running:
            logger.warning("Cannot change paper trading mode while system is running")
            return False
            
        try:
            self.paper_trading = enabled
            logger.info(f"Paper trading mode set to: {enabled}")
            self._send_log(f"Paper trading mode set to: {enabled}", "INFO")
            
            # Reinitialize components if needed
            if self.initialized:
                await self.reset()
                await self.initialize()
                
            return True
            
        except Exception as e:
            logger.error(f"Error changing paper trading mode: {str(e)}")
            self._send_log(f"Error changing paper trading mode: {str(e)}", "ERROR")
            return False
    
    async def get_system_status(self) -> Dict[str, Any]:
        """Get the current status of all system components."""
        status = {
            'initialized': self.initialized,
            'running': self.running,
            'paper_trading': self.paper_trading,
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
        
        # Add component statuses if initialized
        if self.initialized:
            # Market data status
            if self.market_data_manager:
                market_data_status = await self._get_market_data_status()
                status['market_data'] = market_data_status
            
            # Risk management status
            if self.advanced_risk_manager:
                risk_status = await self._get_risk_management_status()
                status['risk'] = risk_status
            
            # AI status
            if self.ai_risk_analyzer:
                status['ai'] = {
                    'ai_enabled': True,
                    'ai_available': self.ai_risk_analyzer is not None
                }
            
            # Exchange status
            if self.trade_execution_manager:
                exchange_status = {
                    'connected': not self.paper_trading and hasattr(self.trade_execution_manager, 'exchange') and self.trade_execution_manager.exchange is not None,
                    'paper_trading': self.paper_trading
                }
                status['exchange'] = exchange_status
        
        return status
    
    async def execute_trade_decision(self, decision: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute a trading decision.
        
        Args:
            decision: Trading decision with symbol, action, etc.
            
        Returns:
            Execution result
        """
        if not self.initialized or not self.running:
            return {"status": "ERROR", "message": "System not initialized or not running"}
            
        try:
            logger.info(f"Executing trade decision: {decision.get('action')} {decision.get('symbol')}")
            
            # Validate the decision with risk management
            validation_result = await self.advanced_risk_manager.validate_new_position(
                symbol=decision.get('symbol'),
                side=decision.get('action'),
                price=decision.get('price'),
                confidence=decision.get('confidence', 0.5),
                volatility=decision.get('volatility'),
                market_data=decision.get('market_data')
            )
            
            if not validation_result.get('is_valid', False):
                logger.warning(f"Trade decision rejected by risk management: {validation_result.get('reason')}")
                self._send_log(f"Trade rejected: {validation_result.get('reason')}", "WARNING")
                return {
                    "status": "REJECTED",
                    "message": f"Risk management rejection: {validation_result.get('reason')}",
                    "validation": validation_result
                }
            
            # Get adjusted position size and stops from risk management
            position_size = validation_result.get('position_size')
            stop_loss = validation_result.get('stop_loss')
            take_profit = validation_result.get('take_profit')
            
            # Execute the trade through the execution manager with full decision context
            execution_result = await self.trade_execution_manager.execute_trade_decision(
                symbol=decision.get('symbol'),
                action=decision.get('action'),
                amount=position_size,
                sentiment_alignment=decision.get('sentiment_alignment', True),
                strategy=decision.get('strategy'),
                risk=decision.get('risk_level'),
                price=decision.get('price'),  # Use market price if None
                # Aquí, la gota de datos, enriquecida por la conciencia del océano informativo, se prepara para su viaje.
                # Inject sophisticated analysis context
                full_decision_context={
                    'confidence': decision.get('confidence', 0.5),
                    'technical_analysis': decision.get('technical_analysis', {}),
                    'sentiment_analysis': decision.get('sentiment_analysis', {}),
                    'ai_analysis': decision.get('ai_analysis', {}),
                    'pattern_analysis': decision.get('pattern_analysis', {}),
                    'multi_timeframe': decision.get('multi_timeframe_analysis', {}),
                    'volatility': decision.get('volatility'),
                    'market_conditions': decision.get('market_conditions', {}),
                    'risk_assessment': decision.get('risk_assessment', {}),
                    'dynamic_stops': {
                        'stop_loss': stop_loss,
                        'take_profit': take_profit
                    }
                }
            )
            
            # Log the execution result
            if execution_result.get('status') == 'ORDER_EXECUTED':
                logger.info(f"Trade executed: {decision.get('action')} {position_size} {decision.get('symbol')}")
                self._send_log(f"Trade executed: {decision.get('action')} {position_size} {decision.get('symbol')}", "INFO")
                metrics.increment('trade_executed')
            else:
                logger.warning(f"Trade execution failed: {execution_result.get('error')}")
                self._send_log(f"Trade execution failed: {execution_result.get('error')}", "WARNING")
                metrics.increment('trade_execution_failed')
            
            # Add risk management info to the result
            execution_result['risk_validation'] = validation_result
            
            return execution_result
            
        except Exception as e:
            logger.error(f"Error executing trade decision: {str(e)}")
            self._send_log(f"Error executing trade decision: {str(e)}", "ERROR")
            metrics.increment('trade_execution_error')
            return {"status": "ERROR", "message": str(e)}
    
    def process_gui_events(self) -> List[Dict[str, Any]]:
        """Process and return events for GUI display."""
        events = []
        try:
            while not self.gui_event_queue.empty():
                event = self.gui_event_queue.get_nowait()
                events.append(event)
                
        except Exception as e:
            logger.error(f"Error processing GUI events: {str(e)}")
            
        return events
    
    def add_command(self, command: Dict[str, Any]):
        """Add a command to the command queue for processing in the main loop."""
        try:
            self.command_queue.put(command)
            logger.debug(f"Command added to queue: {command.get('type')}")
        except Exception as e:
            logger.error(f"Error adding command to queue: {str(e)}")
    
    # Paper trading methods
    async def setup_backtest_environment(self, config: Dict[str, Any]) -> bool:
        """
        Set up the environment for backtesting or paper trading.
        
        Args:
            config: Backtest configuration including symbols, time range, etc.
            
        Returns:
            Success flag
        """
        try:
            if not self.initialized:
                success = await self.initialize()
                if not success:
                    return False
            
            # Ensure paper trading mode is enabled
            self.paper_trading = True
            
            # Configure the trade execution manager for backtest
            if self.trade_execution_manager:
                self.trade_execution_manager.set_backtest_mode(True)
                await self.trade_execution_manager.initialize_backtest(config)
            
            logger.info(f"Backtest environment set up for {config.get('symbol')} from {config.get('start_date')} to {config.get('end_date')}")
            self._send_log(f"Backtest environment ready: {config.get('symbol')}, {config.get('start_date')} to {config.get('end_date')}", "INFO")
            return True
            
        except Exception as e:
            logger.error(f"Error setting up backtest environment: {str(e)}")
            self._send_log(f"Error setting up backtest: {str(e)}", "ERROR")
            return False
    
    async def get_backtest_results(self) -> Dict[str, Any]:
        """Get results from backtesting."""
        if not self.paper_trading or not self.trade_execution_manager:
            return {"error": "Not in backtest mode or trade execution manager not initialized"}
            
        try:
            results = self.trade_execution_manager.get_backtest_results()
            return results
        except Exception as e:
            logger.error(f"Error getting backtest results: {str(e)}")
            return {"error": str(e)}
    
    # Private methods
    async def _preprocess_data_for_ai(self, market_data: dict) -> dict:
        """
        Centralized preprocessing for AI-driven pipeline. Gather and normalize all relevant data.
        Args:
            market_data (dict): Raw market data
        Returns:
            dict: Preprocessed data for AI
        """
        try:
            account_data = await self._get_account_data()
            # You can add more preprocessing as needed (feature engineering, normalization, etc.)
            preprocessed = {
                'market': market_data,
                'account': account_data,
                'timestamp': datetime.now(timezone.utc).isoformat()
            }
            return preprocessed
        except Exception as e:
            logger.error(f"Error in data preprocessing for AI: {e}")
            raise

    async def _trading_loop(self):
        """Main trading loop to analyze markets and execute trades (AI-centralized)."""
        try:
            logger.info("Trading loop started (AI-centralized)")
            while self.running and not self._shutdown_event.is_set():
                try:
                    # Process any pending commands
                    await self._process_commands()

                    # Update market data
                    market_data = await self._update_market_data()

                    # Centralized preprocessing for AI
                    ai_input = await self._preprocess_data_for_ai(market_data)

                    # Route through AI risk analyzer
                    try:
                        ai_risk_result = await self.ai_risk_analyzer.analyze_risk(ai_input)
                        logger.info(f"AI risk analysis complete: {ai_risk_result.get('risk_level', 'N/A')}")
                        # Persist risk metrics
                        if self.risk_repository:
                            await self.risk_repository.add_risk_metrics(ai_risk_result)
                    except Exception as ai_err:
                        logger.error(f"AI risk analyzer failed: {ai_err}")
                        ai_risk_result = {'risk_level': 'UNKNOWN', 'error': str(ai_err)}

                    # Evaluate market risk using advanced risk manager (can use AI output)
                    risk_evaluation = await self.advanced_risk_manager.evaluate_market_risk(market_data, ai_risk=ai_risk_result)

                    # Check if circuit breaker is triggered
                    if risk_evaluation.get('circuit_breaker_active', False):
                        logger.warning("Circuit breaker active - skipping trading cycle")
                        self._send_log("Circuit breaker active - trading paused", "WARNING")
                        self._send_system_status({
                            'trading': {'status': 'WARNING', 'message': 'Circuit breaker active'},
                            'risk': {'status': 'WARNING', 'message': 'Circuit breaker active'}
                        })
                        await asyncio.sleep(self.config.get('circuit_breaker_check_interval', 60))
                        continue

                    # Route through AI-driven decision engine (can use AI risk output)
                    try:
                        decisions = await self.decision_engine.analyze_market(market_data, ai_risk=ai_risk_result)
                    except Exception as dec_err:
                        logger.error(f"Decision engine failed: {dec_err}")
                        decisions = []

                    # Process any valid trading decisions
                    for decision in decisions:
                        if decision.get('action') != 'HOLD':
                            try:
                                execution_result = await self.execute_trade_decision(decision)
                                logger.info(f"Decision: {decision.get('action')} {decision.get('symbol')} - Execution: {execution_result.get('status')}")
                            except Exception as exec_err:
                                logger.error(f"Trade execution failed: {exec_err}")
                                self._send_log(f"Trade execution failed: {exec_err}", "ERROR")

                    # Update GUI with latest market data and positions
                    await self._update_gui_data(market_data)

                    # Wait before next cycle
                    await asyncio.sleep(self.config.get('trading_loop_interval', 10))

                except asyncio.CancelledError:
                    logger.info("Trading loop cancelled")
                    break
                except Exception as e:
                    logger.error(f"Error in trading loop: {str(e)}")
                    self._send_log(f"Error in trading cycle: {str(e)}", "ERROR")
                    metrics.increment('trading_loop_error')
                    await asyncio.sleep(5)
            logger.info("Trading loop stopped")
        except Exception as e:
            logger.critical(f"Fatal error in trading loop: {str(e)}")
            self._send_log(f"Fatal error in trading loop: {str(e)}", "ERROR")
            metrics.increment('trading_loop_fatal_error')
            self.running = False

    
    async def _process_commands(self):
        """Process commands from the command queue."""
        try:
            # Process up to 10 commands per cycle to avoid getting stuck
            for _ in range(10):
                if self.command_queue.empty():
                    break
                    
                command = self.command_queue.get_nowait()
                command_type = command.get('type')
                
                if command_type == 'manual_trade':
                    # Process manual trade from UI
                    execution_result = await self.execute_trade_decision(command.get('data', {}))
                    logger.info(f"Manual trade execution: {execution_result.get('status')}")
                    
                elif command_type == 'cancel_order':
                    # Cancel a pending order
                    if self.trade_execution_manager:
                        order_id = command.get('order_id')
                        symbol = command.get('symbol')
                        result = await self.trade_execution_manager.cancel_order(order_id, symbol)
                        logger.info(f"Order cancellation: {result.get('status')}")
                
                elif command_type == 'update_config':
                    # Update configuration
                    config_updates = command.get('data', {})
                    self._update_config(config_updates)
                    logger.info("Configuration updated")
                
                else:
                    logger.warning(f"Unknown command type: {command_type}")
        
        except queue.Empty:
            pass
        except Exception as e:
            logger.error(f"Error processing commands: {str(e)}")
    
    async def _update_market_data(self) -> Dict[str, Any]:
        """Update and return the latest market data."""
        try:
            if not self.market_data_manager:
                return {}
                
            # Symbols to monitor (from config)
            symbols = self.config.get('watched_symbols', ['BTC/USDT', 'ETH/USDT'])
            timeframe = self.config.get('default_timeframe', '1h')
            
            market_data = {}
            
            # Get current prices and add to market data
            for symbol in symbols:
                price_data = await self.market_data_manager.get_current_price_data(symbol)
                if price_data:
                    market_data[symbol] = price_data
            
            # Get recent OHLCV data for technical indicators
            for symbol in symbols:
                from datetime import datetime, timedelta
                end_date = datetime.now().strftime('%Y-%m-%d')
                start_date = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
                
                # Call with correct parameters
                ohlcv_data = await self.market_data_manager.get_historical_data(
                    symbol=symbol, 
                    timeframes=[timeframe],
                    start_date=start_date,
                    end_date=end_date
                )
                
                if symbol in market_data and ohlcv_data is not None:
                    market_data[symbol]['ohlcv'] = ohlcv_data
            
            # Add account data if available
            account_data = await self._get_account_data()
            if account_data:
                market_data['account'] = account_data
            
            # Add positions if available
            if self.trade_execution_manager:
                positions = await self.trade_execution_manager.position_manager.list_open_positions()
                market_data['positions'] = positions
            
            # For paper trading, ensure we have the simulated balance
            if self.paper_trading and self.trade_execution_manager:
                market_data['account_balance'] = getattr(self.trade_execution_manager, 'initial_balance', 10000)
                market_data['account_equity'] = self._calculate_paper_equity(
                    market_data['account_balance'], 
                    market_data.get('positions', [])
                )
            
            return market_data
            
        except Exception as e:
            logger.error(f"Error updating market data: {str(e)}")
            metrics.increment('market_data_update_error')
            return {}
    
    async def _update_gui_data(self, market_data: Dict[str, Any]):
        """Update GUI with latest data."""
        try:
            if not self.event_callback:
                return
                
            # Format data for the dashboard
            dashboard_data = {
                'performance_metrics': {
                    'balance': market_data.get('account', {}).get('balance', 0),
                    'equity': market_data.get('account', {}).get('equity', 0),
                    'pnl_24h': market_data.get('account', {}).get('daily_pnl', 0),
                    'win_rate': self._calculate_win_rate(market_data.get('account', {})),
                    'drawdown': market_data.get('account', {}).get('drawdown', 0),
                    'risk_level': self._get_current_risk_level(market_data),
                    'trades_today': len(market_data.get('account', {}).get('today_trades', [])),
                    'balance_history': market_data.get('account', {}).get('balance_history', [])
                },
                'active_trades': self._format_active_positions(market_data.get('positions', [])),
                'market_data': self._format_market_overview(market_data),
                'alerts': self._get_current_alerts(market_data)
            }
            
            # Add to GUI event queue
            self.gui_event_queue.put({'type': 'dashboard_update', 'data': dashboard_data})
            
            # Format data for charts if we have OHLCV data
            for symbol in market_data:
                if isinstance(market_data[symbol], dict) and 'ohlcv' in market_data[symbol]:
                    chart_data = {
                        'symbol': symbol,
                        'data': market_data[symbol]['ohlcv']
                    }
                    self.gui_event_queue.put({'type': 'chart_update', 'data': chart_data})
                    
        except Exception as e:
            logger.error(f"Error updating GUI data: {str(e)}")
    
    async def _get_account_data(self) -> Dict[str, Any]:
        """Get current account data."""
        try:
            if self.paper_trading:
                # Return simulated account data for paper trading
                positions = []
                if self.trade_execution_manager:
                    positions = await self.trade_execution_manager.position_manager.list_open_positions()
                
                initial_balance = getattr(self.trade_execution_manager, 'initial_balance', 10000)
                
                return {
                    'balance': initial_balance,
                    'equity': self._calculate_paper_equity(initial_balance, positions),
                    'positions': positions,
                    'is_paper_trading': True
                }
            else:
                # Get real account data from exchange
                if self.trade_execution_manager:
                    balance = await self.trade_execution_manager.get_balance()
                    positions = await self.trade_execution_manager.position_manager.list_open_positions()
                    
                    return {
                        'balance': balance,
                        'positions': positions,
                        'is_paper_trading': False
                    }
                
            return {}
            
        except Exception as e:
            logger.error(f"Error getting account data: {str(e)}")
            return {}
    
    async def _get_market_data_status(self) -> Dict[str, Any]:
        """Get status of market data component."""
        try:
            if not self.market_data_manager:
                return {'status': 'NOT_INITIALIZED'}
                
            symbols = self.config.get('watched_symbols', ['BTC/USDT', 'ETH/USDT'])
            status = {'symbols': {}}
            
            for symbol in symbols:
                try:
                    price = await self.market_data_manager.get_current_price(symbol)
                    status['symbols'][symbol] = {
                        'price': price,
                        'available': price is not None
                    }
                except Exception:
                    status['symbols'][symbol] = {
                        'price': None,
                        'available': False
                    }
            
            status['status'] = 'OK' if any(s.get('available', False) for s in status['symbols'].values()) else 'ERROR'
            
            return status
            
        except Exception as e:
            logger.error(f"Error getting market data status: {str(e)}")
            return {'status': 'ERROR', 'message': str(e)}
    
    async def _get_risk_management_status(self) -> Dict[str, Any]:
        """Get status of risk management component."""
        try:
            if not self.advanced_risk_manager:
                return {'status': 'NOT_INITIALIZED'}
                
            # Get circuit breaker status
            circuit_breaker_status = self.advanced_risk_manager.circuit_breaker.get_status()
            
            # Basic risk management status
            risk_status = {
                'circuit_breaker': circuit_breaker_status,
                'circuit_breaker_active': circuit_breaker_status.get('is_triggered', False)
            }
            
            # Overall status
            if circuit_breaker_status.get('is_triggered', False):
                risk_status['status'] = 'WARNING'
                risk_status['message'] = 'Circuit breaker active'
            else:
                risk_status['status'] = 'OK'
                risk_status['message'] = 'Monitoring'
            
            return risk_status
            
        except Exception as e:
            logger.error(f"Error getting risk management status: {str(e)}")
            return {'status': 'ERROR', 'message': str(e)}
    
    def _send_system_status(self, status: Dict[str, Any]):
        """Send system status update to GUI."""
        try:
            if not self.event_callback:
                return
                
            self.gui_event_queue.put({'type': 'system_status', 'data': {'status': status}})
            
        except Exception as e:
            logger.error(f"Error sending system status: {str(e)}")
    
    def _send_log(self, message: str, level: str = "INFO"):
        """Send log message to GUI."""
        try:
            if not self.event_callback:
                return
                
            self.gui_event_queue.put({
                'type': 'log', 
                'data': {
                    'log': {
                        'message': message,
                        'level': level,
                        'timestamp': datetime.now(timezone.utc).isoformat()
                    }
                }
            })
            
        except Exception as e:
            logger.error(f"Error sending log: {str(e)}")
    
    async def _handle_trade_notification(self, event: Dict[str, Any]):
        """Handle trade notifications from the execution manager."""
        try:
            # Log the event
            event_type = event.get('status', 'unknown')
            symbol = event.get('symbol', 'unknown')
            
            if event_type == 'submitted':
                logger.info(f"Order submitted: {event.get('action')} {event.get('amount')} {symbol}")
                self._send_log(f"Order submitted: {event.get('action')} {event.get('amount')} {symbol}", "INFO")
            elif event_type == 'closed':
                logger.info(f"Order completed: {symbol}")
                self._send_log(f"Order completed: {symbol}", "INFO")
            elif event_type == 'canceled':
                logger.info(f"Order canceled: {symbol}")
                self._send_log(f"Order canceled: {symbol}", "INFO")
            
            # Send to GUI
            self.gui_event_queue.put({'type': 'trade_notification', 'data': event})
            
        except Exception as e:
            logger.error(f"Error handling trade notification: {str(e)}")
    
    def _update_config(self, updates: Dict[str, Any]):
        """Update configuration with new values."""
        try:
            for key, value in updates.items():
                # Only update existing keys
                if hasattr(self.config, key):
                    setattr(self.config, key, value)
                elif isinstance(self.config, dict) and key in self.config:
                    self.config[key] = value
            
            logger.info(f"Configuration updated with {len(updates)} values")
            
        except Exception as e:
            logger.error(f"Error updating configuration: {str(e)}")
    
    def _calculate_paper_equity(self, balance: float, positions: List[Dict[str, Any]]) -> float:
        """Calculate equity for paper trading."""
        equity = balance
        
        for position in positions:
            if not position.get('is_open', True):
                continue
                
            symbol = position.get('symbol', '')
            amount = position.get('amount', 0)
            entry_price = position.get('entry_price', 0)
            current_price = position.get('current_price', 0)
            
            if not current_price and hasattr(self, 'market_data_manager'):
                # Try to get current price from market data manager
                loop = asyncio.get_event_loop()
                current_price = loop.run_until_complete(
                    self.market_data_manager.get_current_price(symbol)
                ) or entry_price
            
            # Calculate position P&L
            if position.get('side', '').upper() == 'BUY':
                pnl = (current_price - entry_price) * amount
            else:
                pnl = (entry_price - current_price) * amount
                
            equity += pnl
        
        return equity
    
    def _calculate_win_rate(self, account_data: Dict[str, Any]) -> float:
        """Calculate win rate from account data."""
        closed_trades = account_data.get('closed_trades', [])
        
        if not closed_trades:
            return 0.0
            
        winning_trades = sum(1 for trade in closed_trades if trade.get('pnl', 0) > 0)
        return (winning_trades / len(closed_trades)) * 100 if closed_trades else 0
    
    def _get_current_risk_level(self, market_data: Dict[str, Any]) -> str:
        """Get current risk level from market data."""
        if not market_data:
            return "UNKNOWN"
            
        # Check for risk evaluation in market data
        if 'risk_evaluation' in market_data:
            return market_data['risk_evaluation'].get('risk_level', "UNKNOWN")
            
        return "UNKNOWN"
    
    def _format_active_positions(self, positions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Format active positions for GUI display."""
        formatted = []
        
        for position in positions:
            if not position.get('is_open', True):
                continue
                
            formatted.append({
                'symbol': position.get('symbol', ''),
                'side': position.get('side', ''),
                'entry_price': position.get('entry_price', 0),
                'current_price': position.get('current_price', 0),
                'amount': position.get('amount', 0),
                'unrealized_pnl': position.get('unrealized_pnl', 0),
                'entry_time': position.get('entry_time', ''),
                'stop_loss': position.get('stop_loss', 0),
                'take_profit': position.get('take_profit', 0),
                'id': position.get('id', '')
            })
        
        return formatted
    
    def _format_market_overview(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """Format market overview for GUI display."""
        if not market_data:
            return {}
            
        # Get the first symbol as primary
        symbols = [s for s in market_data.keys() if s != 'account' and s != 'positions' and s != 'risk_evaluation']
        
        if not symbols:
            return {}
            
        primary_symbol = symbols[0]
        primary_data = market_data.get(primary_symbol, {})
        
        return {
            'symbol': primary_symbol,
            'price': primary_data.get('price', 0),
            'change_24h': primary_data.get('change_24h', 0),
            'volume_24h': primary_data.get('volume_24h', 0),
            'market_regime': primary_data.get('market_regime', 'Unknown'),
            'volatility_level': primary_data.get('volatility_level', 'Unknown'),
            'sentiment': primary_data.get('sentiment', 'Neutral'),
            'sentiment_score': primary_data.get('sentiment_score', 0.5),
            'ai_status': 'Active' if self.ai_risk_analyzer else 'Inactive'
        }
    
    def _get_current_alerts(self, market_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Get current alerts from market data."""
        alerts = []
        
        # Check risk alerts
        if 'risk_evaluation' in market_data:
            risk_eval = market_data['risk_evaluation']
            
            # Add circuit breaker alert
            if risk_eval.get('circuit_breaker_active', False):
                alerts.append({
                    'message': "Circuit breaker active - trading paused",
                    'level': 'warning',
                    'timestamp': datetime.now(timezone.utc).isoformat()
                })
            
            # Add risk level alerts
            if risk_eval.get('risk_level') == 'HIGH':
                alerts.append({
                    'message': f"High risk detected: {risk_eval.get('recommended_actions', ['Reduce exposure'])[0]}",
                    'level': 'warning',
                    'timestamp': datetime.now(timezone.utc).isoformat()
                })
            elif risk_eval.get('risk_level') == 'CRITICAL':
                alerts.append({
                    'message': f"Critical risk detected: {risk_eval.get('recommended_actions', ['Close positions'])[0]}",
                    'level': 'error',
                    'timestamp': datetime.now(timezone.utc).isoformat()
                })
        
        # Check for position alerts
        positions = market_data.get('positions', [])
        for position in positions:
            # Check for positions close to stop loss
            if position.get('current_price') and position.get('stop_loss'):
                price = position.get('current_price')
                stop = position.get('stop_loss')
                symbol = position.get('symbol', '')
                
                if position.get('side', '').upper() == 'BUY':
                    distance = (price - stop) / price if price else 0
                else:
                    distance = (stop - price) / price if price else 0
                    
                if 0 < distance < 0.01:  # Within 1% of stop loss
                    alerts.append({
                        'message': f"{symbol} close to stop loss ({distance:.2%} away)",
                        'level': 'warning',
                        'timestamp': datetime.now(timezone.utc).isoformat()
                    })
        
        return alerts