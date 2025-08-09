#!/usr/bin/env python
"""
Trading Bot Launcher - Integrates and starts all components of the trading system.

This script serves as the entry point for the trading bot, loading configuration,
initializing all components, and launching the GUI.
"""

import os
import sys
import asyncio
import logging
import argparse
import queue
import signal
from typing import Dict, Any, Optional, List

from config.config import Config, load_config
from core.integration.system_integrator import SystemIntegrator
from utils.logger.base_logger import setup_module_logger

# Set up root logger
logger = setup_module_logger("main")

# Global variables
system_integrator = None
gui_app = None

def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description='Advanced Trading Bot')
    
    parser.add_argument('--config', type=str, default='config/config.yaml',
                      help='Path to configuration file')
    
    parser.add_argument('--paper-trading', action='store_true', default=True,
                      help='Enable paper trading mode (default: enabled)')
    
    parser.add_argument('--live', action='store_true',
                      help='Enable live trading (disables paper trading)')
    
    parser.add_argument('--backtest', action='store_true',
                      help='Run in backtest mode')
    
    parser.add_argument('--headless', action='store_true',
                      help='Run in headless mode (no GUI)')
    
    parser.add_argument('--debug', action='store_true',
                      help='Enable debug logging')
    
    parser.add_argument('--symbol', type=str, default='BTC/USDT',
                      help='Trading symbol (default: BTC/USDT)')
    
    parser.add_argument('--timeframe', type=str, default='1h',
                      help='Trading timeframe (default: 1h)')
    
    return parser.parse_args()

def handle_gui_events(gui_app, system: SystemIntegrator):
    """Process events from system to GUI."""
    try:
        # Process any pending events
        events = system.process_gui_events()
        
        for event in events:
            event_type = event.get('type')
            
            if event_type == 'dashboard_update':
                gui_app.dashboard_queue.put(event.get('data', {}))
            
            elif event_type == 'chart_update':
                gui_app.chart_queue.put(event.get('data', {}))
            
            elif event_type == 'system_status':
                gui_app.system_queue.put(event.get('data', {}))
            
            elif event_type == 'log':
                gui_app.system_queue.put(event.get('data', {}))
            
            elif event_type == 'trade_notification':
                # Handle trade notifications (show alert, update dashboard, etc.)
                gui_app.dashboard_queue.put({
                    'alerts': [{
                        'message': f"Trade executed: {event.get('data', {}).get('action')} "
                                  f"{event.get('data', {}).get('symbol')}",
                        'level': 'info',
                        'timestamp': event.get('data', {}).get('timestamp')
                    }]
                })
        
        # Schedule next check
        gui_app.after(100, handle_gui_events, gui_app, system)
        
    except Exception as e:
        logger.error(f"Error processing GUI events: {e}")
        # Reschedule even on error
        gui_app.after(100, handle_gui_events, gui_app, system)

def gui_event_callback(event: Dict[str, Any]):
    """Callback for GUI events."""
    if system_integrator:
        system_integrator.gui_event_queue.put(event)

def signal_handler(sig, frame):
    """Handle system signals for clean shutdown."""
    logger.info("Signal received, shutting down...")
    
    # Stop the system integrator
    if system_integrator:
        loop = asyncio.get_event_loop()
        loop.run_until_complete(system_integrator.stop())
    
    # Close the GUI
    if gui_app:
        gui_app.destroy()
    
    sys.exit(0)

async def initialize_system(config: Config, paper_trading: bool = True) -> SystemIntegrator:
    """Initialize the trading system."""
    # Create the system integrator
    system = SystemIntegrator(config, event_callback=gui_event_callback)
    
    # Set paper trading mode
    if not paper_trading:
        await system.enable_paper_trading(False)
    
    # Initialize system components
    success = await system.initialize()
    if not success:
        logger.error("Failed to initialize system components")
        return None
    
    logger.info("System initialization complete")
    return system

def run_gui(config: Config, system: SystemIntegrator):
    """Run the GUI application."""
    global gui_app
    
    # Import GUI components when needed
    try:
        import tkinter as tk
        from gui.windows.enhanced_main_window import EnhancedTradingBotGUI
    except ImportError as e:
        logger.error(f"Failed to import GUI components: {e}")
        logger.error("GUI mode requires tkinter. Please install with 'sudo apt-get install python3-tk'")
        return False
    
    # Create the GUI
    from gui.windows.main_window import TradingBotGUI
    gui_app = TradingBotGUI(config, system.market_data_manager)
    
    # Set up GUI event handling
    gui_app.after(100, handle_gui_events, gui_app, system)
    
    # Hook up GUI controls to system actions
    def start_bot_callback():
        asyncio.run_coroutine_threadsafe(system.start(), asyncio.get_event_loop())
    
    def stop_bot_callback():
        asyncio.run_coroutine_threadsafe(system.stop(), asyncio.get_event_loop())
    
    def reset_bot_callback():
        asyncio.run_coroutine_threadsafe(system.reset(), asyncio.get_event_loop())
    
    # Connect callbacks
    gui_app.start_bot = start_bot_callback
    gui_app.stop_bot = stop_bot_callback
    gui_app.reset_bot = reset_bot_callback
    
    # Start the main loop
    gui_app.mainloop()
    return True

async def run_headless(config: Config, system: SystemIntegrator):
    """Run in headless mode (no GUI)."""
    # Start the system
    await system.start()
    
    # Keep running until interrupted
    try:
        while True:
            await asyncio.sleep(1)
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received, shutting down...")
    finally:
        await system.stop()

async def run_backtest(config: Config, system: SystemIntegrator, symbol: str, timeframe: str):
    """Run in backtest mode."""
    try:
        # Set up backtest configuration
        from datetime import datetime, timedelta
        
        backtest_config = {
            'symbol': symbol,
            'timeframe': timeframe,
            'start_date': (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d'),
            'end_date': datetime.now().strftime('%Y-%m-%d'),
            'initial_balance': config.get('initial_balance', 10000),
            'commission': config.get('commission_rate', 0.001),
            'slippage': config.get('slippage_factor', 0.0005)
        }
        
        # Initialize backtest environment
        logger.info(f"Setting up backtest for {symbol} from {backtest_config['start_date']} to {backtest_config['end_date']}")
        success = await system.setup_backtest_environment(backtest_config)
        if not success:
            logger.error("Failed to set up backtest environment")
            return
        
        # Start the system
        await system.start()
        
        # Wait for completion
        logger.info("Backtest running...")
        await asyncio.sleep(10)  # Allow some time for processing
        
        # Get results
        results = await system.get_backtest_results()
        
        # Display results
        print("\n=== Backtest Results ===")
        print(f"Initial Balance: ${results.get('initial_balance', 0):.2f}")
        print(f"Final Balance: ${results.get('final_balance', 0):.2f}")
        
        metrics = results.get('metrics', {})
        print(f"Total Trades: {metrics.get('total_trades', 0)}")
        print(f"Win Rate: {metrics.get('win_rate', 0) * 100:.2f}%")
        print(f"Profit Factor: {metrics.get('profit_factor', 0):.2f}")
        print(f"Max Drawdown: {metrics.get('max_drawdown', 0) * 100:.2f}%")
        print(f"Sharpe Ratio: {metrics.get('sharpe_ratio', 0):.2f}")
        print(f"Commission Paid: ${results.get('commission_paid', 0):.2f}")
        print(f"Slippage Impact: ${results.get('slippage_impact', 0):.2f}")
        print("========================\n")
        
    except Exception as e:
        logger.error(f"Error in backtest: {e}")
    finally:
        # Stop the system
        await system.stop()

async def main_async():
    """Async entry point."""
    global system_integrator
    
    # Parse command line arguments
    args = parse_arguments()
    
    # Configure logging
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Load configuration
    config_path = args.config
    config = load_config(config_path)
    
    # Override config with command line arguments
    paper_trading = not args.live if args.live else args.paper_trading
    
    # Add to config dictionary
    if isinstance(config, dict):
        config['paper_trading'] = paper_trading
    else:
        # Try to set attribute if it's an object
        try:
            config.paper_trading = paper_trading
        except AttributeError:
            # Create a dict if attribute setting fails
            config = {'paper_trading': paper_trading}
    
    # Initialize system
    paper_trading_mode = paper_trading  # Use the variable we already created
    logger.info(f"Initializing trading system (Paper Trading: {paper_trading_mode})")
    system_integrator = await initialize_system(config, paper_trading_mode)
    
    if system_integrator is None:
        logger.error("System initialization failed, exiting.")
        return
    
    # Register signal handlers for clean shutdown
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Run in the appropriate mode
    if args.backtest:
        logger.info("Running in backtest mode")
        await run_backtest(config, system_integrator, args.symbol, args.timeframe)
    elif args.headless:
        logger.info("Running in headless mode")
        await run_headless(config, system_integrator)
    else:
        logger.info("Starting GUI")
        try:
            # Create a thread for the GUI
            import threading
            gui_thread = threading.Thread(target=run_gui, args=(config, system_integrator))
            gui_thread.daemon = True
            gui_thread.start()
            
            # Keep the event loop running
            while gui_thread.is_alive():
                await asyncio.sleep(0.1)
        except Exception as e:
            logger.error(f"Error starting GUI: {e}")
            logger.info("Falling back to headless mode due to GUI initialization failure")
            await run_headless(config, system_integrator)

def main():
    """Main entry point."""
    try:
        # Set up asyncio event loop
        loop = asyncio.get_event_loop()
        loop.run_until_complete(main_async())
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received, shutting down...")
    except Exception as e:
        logger.error(f"Error in main function: {e}")
    finally:
        # Clean shutdown
        if system_integrator:
            loop = asyncio.get_event_loop()
            loop.run_until_complete(system_integrator.stop())

if __name__ == "__main__":
    main()