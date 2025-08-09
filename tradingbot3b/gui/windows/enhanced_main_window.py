# gui/windows/enhanced_main_window.py

import tkinter as tk
from tkinter import ttk, messagebox
from typing import Dict, Any, Optional, List
import asyncio
import threading
import queue
from datetime import datetime, timedelta
import pandas as pd
import numpy as np

from gui.widgets.dashboard_panel import DashboardPanel
from gui.charts.enhanced_chart import EnhancedChart
from gui.widgets.system_monitor import SystemMonitor
from gui.widgets.backtest_panel import BacktestPanel
from gui.widgets.config_panel import ConfigPanel
from gui.windows.settings_window import SettingsWindow

from config.config import Config
from core.analysis.market_data.data_manager import MarketDataManager
from utils.logger.base_logger import setup_module_logger

class EnhancedTradingBotGUI(tk.Tk):
    """
    Enhanced main window for the trading bot with improved UI and monitoring capabilities.
    """
    
    def __init__(self, config: Config, db_manager: MarketDataManager):
        super().__init__()
        self.title("Advanced Trading Bot")
        self.geometry("1500x900")
        self.minsize(1200, 800)  # Set minimum window size
        self.config_obj = config
        self.db_manager = db_manager
        
        self.configure(bg='#2E3440')
        
        self.logger = setup_module_logger('TradingBotGUI')
        
        # Set up queues for thread-safe communication
        self.dashboard_queue = queue.Queue()
        self.chart_queue = queue.Queue()
        self.system_queue = queue.Queue()
        
        # Bot state
        self.is_running = False
        
        # Create main interface
        self.create_menu()
        self.setup_notebook()
        
        # Start periodic updates
        self.update_data()
        
    def create_menu(self):
        """Create application menu."""
        menubar = tk.Menu(self)
        
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Settings", command=self.open_settings)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.quit_application)
        menubar.add_cascade(label="File", menu=file_menu)
        
        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label="Dashboard", command=lambda: self.notebook.select(0))
        view_menu.add_command(label="Charts", command=lambda: self.notebook.select(1))
        view_menu.add_command(label="System Monitor", command=lambda: self.notebook.select(2))
        view_menu.add_command(label="Backtest", command=lambda: self.notebook.select(3))
        view_menu.add_command(label="Configuration", command=lambda: self.notebook.select(4))
        menubar.add_cascade(label="View", menu=view_menu)
        
        action_menu = tk.Menu(menubar, tearoff=0)
        action_menu.add_command(label="Start Bot", command=self.start_bot)
        action_menu.add_command(label="Stop Bot", command=self.stop_bot)
        action_menu.add_separator()
        action_menu.add_command(label="Run Backtest", command=self.run_backtest)
        menubar.add_cascade(label="Actions", menu=action_menu)
        
        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="About", command=self.show_about)
        menubar.add_cascade(label="Help", menu=help_menu)
        
        self.config(menu=menubar)
        
    def setup_notebook(self):
        """Set up the tabbed interface."""
        self.notebook = ttk.Notebook(self, style='TNotebook')
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Create tabs
        self.create_dashboard_tab()
        self.create_chart_tab()
        self.create_monitor_tab()
        self.create_backtest_tab()
        self.create_config_tab()
        
    def create_dashboard_tab(self):
        """Create the dashboard tab."""
        dashboard_frame = ttk.Frame(self.notebook, style='TFrame')
        self.notebook.add(dashboard_frame, text="Dashboard")
        
        self.dashboard_panel = DashboardPanel(dashboard_frame)
        self.dashboard_panel.pack(fill=tk.BOTH, expand=True)
        
    def create_chart_tab(self):
        """Create the chart visualization tab."""
        chart_frame = ttk.Frame(self.notebook, style='TFrame')
        self.notebook.add(chart_frame, text="Charts")
        
        self.chart_panel = EnhancedChart(chart_frame)
        self.chart_panel.pack(fill=tk.BOTH, expand=True)
        
    def create_monitor_tab(self):
        """Create the system monitoring tab."""
        monitor_frame = ttk.Frame(self.notebook, style='TFrame')
        self.notebook.add(monitor_frame, text="System Monitor")
        
        self.system_monitor = SystemMonitor(
            monitor_frame,
            start_callback=self.start_bot,
            stop_callback=self.stop_bot,
            reset_callback=self.reset_bot,
            settings_callback=self.open_settings
        )
        self.system_monitor.pack(fill=tk.BOTH, expand=True)
        
    def create_backtest_tab(self):
        """Create the backtesting tab."""
        backtest_frame = ttk.Frame(self.notebook, style='TFrame')
        self.notebook.add(backtest_frame, text="Backtest")
        
        self.backtest_panel = BacktestPanel(backtest_frame, self.config_obj, self.db_manager, self.logger)
        self.backtest_panel.pack(fill=tk.BOTH, expand=True)
        
    def create_config_tab(self):
        """Create the configuration tab."""
        config_frame = ttk.Frame(self.notebook, style='TFrame')
        self.notebook.add(config_frame, text="Configuration")
        
        self.config_panel = ConfigPanel(config_frame, self.config_obj, self.save_config)
        self.config_panel.pack(fill=tk.BOTH, expand=True)
        
    def open_settings(self):
        """Open the detailed settings window."""
        settings_window = SettingsWindow(self, self.config_obj)
        settings_window.grab_set()
        
    def show_about(self):
        """Show the about dialog."""
        about_window = tk.Toplevel(self)
        about_window.title("About")
        about_window.geometry("300x200")
        about_window.configure(bg='#2E3440')
        
        ttk.Label(
            about_window, 
            text="Advanced Trading Bot\nVersion 2.0",
            background='#2E3440', 
            foreground='#D8DEE9',
            font=('Arial', 14)
        ).pack(pady=20)
        
        ttk.Label(
            about_window,
            text="A lightweight and efficient trading bot\nfor cryptocurrency markets",
            background='#2E3440',
            foreground='#D8DEE9'
        ).pack(pady=10)
        
        ttk.Button(about_window, text="Close", command=about_window.destroy).pack(pady=20)
        
    def quit_application(self):
        """Exit the application."""
        if messagebox.askokcancel("Exit", "Are you sure you want to exit?"):
            self.logger.info("Closing application from GUI.")
            self.destroy()
            
    def start_bot(self):
        """Start the trading bot."""
        if self.is_running:
            return
            
        self.logger.info("Starting trading bot...")
        self.system_monitor.add_log("Starting trading bot...", "INFO")
        
        # This would be replaced with actual startup code
        self.is_running = True
        
        # Update system status
        self.system_monitor.update_system_status({
            'trading': {'status': 'OK', 'message': 'Running'},
            'exchange': {'status': 'OK', 'message': 'Connected'},
            'database': {'status': 'OK', 'message': 'Connected'},
            'ai': {'status': 'OK', 'message': 'Active'},
            'risk': {'status': 'OK', 'message': 'Monitoring'},
            'order': {'status': 'OK', 'message': 'Ready'}
        })
        
        self.system_monitor.add_log("Trading bot started successfully", "INFO")
        
    def stop_bot(self):
        """Stop the trading bot."""
        if not self.is_running:
            return
            
        self.logger.info("Stopping trading bot...")
        self.system_monitor.add_log("Stopping trading bot...", "INFO")
        
        # This would be replaced with actual shutdown code
        self.is_running = False
        
        # Update system status
        self.system_monitor.update_system_status({
            'trading': {'status': 'INACTIVE', 'message': 'Stopped'},
            'exchange': {'status': 'OK', 'message': 'Connected'},
            'database': {'status': 'OK', 'message': 'Connected'},
            'ai': {'status': 'INACTIVE', 'message': 'Idle'},
            'risk': {'status': 'INACTIVE', 'message': 'Idle'},
            'order': {'status': 'INACTIVE', 'message': 'Idle'}
        })
        
        self.system_monitor.add_log("Trading bot stopped", "INFO")
        
    def reset_bot(self):
        """Reset the trading bot state."""
        self.logger.info("Resetting trading bot...")
        self.system_monitor.add_log("Resetting trading bot state...", "WARNING")
        
        # Update system status
        self.system_monitor.update_system_status({
            'trading': {'status': 'INACTIVE', 'message': 'Reset'},
            'exchange': {'status': 'UNKNOWN', 'message': 'Disconnected'},
            'database': {'status': 'UNKNOWN', 'message': 'Disconnected'},
            'ai': {'status': 'UNKNOWN', 'message': 'Not initialized'},
            'risk': {'status': 'UNKNOWN', 'message': 'Not initialized'},
            'order': {'status': 'UNKNOWN', 'message': 'Not initialized'}
        })
        
        self.system_monitor.add_log("Trading bot reset completed", "INFO")
        
    def run_backtest(self):
        """Shortcut to run backtest from menu."""
        self.notebook.select(3)  # Switch to backtest tab
        self.backtest_panel.start_backtest()
        
    def save_config(self, new_config: Dict[str, Any]):
        """Save configuration changes."""
        self.config_obj.update(new_config)
        messagebox.showinfo("Configuration", "Configuration saved successfully.")
        self.system_monitor.add_log("Configuration saved", "INFO")
        
    def update_data(self):
        """
        Process queued updates and schedule the next update.
        This is called periodically to update UI components with fresh data.
        """
        # Process dashboard updates
        self._process_dashboard_queue()
        
        # Process chart updates
        self._process_chart_queue()
        
        # Process system updates
        self._process_system_queue()
        
        # Generate some simulated data for demo purposes
        self._generate_demo_data()
        
        # Schedule next update
        self.after(5000, self.update_data)
        
    def _process_dashboard_queue(self):
        """Process any pending dashboard updates."""
        try:
            while True:
                data = self.dashboard_queue.get_nowait()
                self.dashboard_panel.update_dashboard(data)
        except queue.Empty:
            pass
            
    def _process_chart_queue(self):
        """Process any pending chart updates."""
        try:
            while True:
                data = self.chart_queue.get_nowait()
                self.chart_panel.update_chart(data)
        except queue.Empty:
            pass
            
    def _process_system_queue(self):
        """Process any pending system updates."""
        try:
            while True:
                data = self.system_queue.get_nowait()
                
                if 'status' in data:
                    self.system_monitor.update_system_status(data['status'])
                    
                if 'log' in data:
                    self.system_monitor.add_log(
                        data['log'].get('message', ''),
                        data['log'].get('level', 'INFO')
                    )
        except queue.Empty:
            pass
            
    def _generate_demo_data(self):
        """Generate sample data for demonstration purposes."""
        # Only generate data if bot is running
        if not self.is_running:
            return
            
        # Generate dashboard data
        dashboard_data = {
            'performance_metrics': {
                'balance': 10000 + np.random.normal(0, 100),
                'pnl_24h': np.random.normal(50, 30),
                'win_rate': 65 + np.random.normal(0, 5),
                'drawdown': 0.03 + np.random.normal(0, 0.01),
                'risk_level': np.random.choice(['LOW', 'MEDIUM', 'HIGH'], p=[0.7, 0.2, 0.1]),
                'trades_today': np.random.randint(5, 20),
                'balance_history': [
                    {'timestamp': datetime.now() - timedelta(hours=24-i), 
                     'balance': 10000 + np.cumsum(np.random.normal(0, 50, 25))[i]} 
                    for i in range(25)
                ]
            },
            'active_trades': [
                {
                    'symbol': 'BTC/USDT',
                    'side': 'BUY',
                    'entry_price': 50000 + np.random.normal(0, 100),
                    'current_price': 50200 + np.random.normal(0, 100),
                    'unrealized_pnl': 200 + np.random.normal(0, 50),
                    'entry_time': datetime.now() - timedelta(hours=np.random.randint(1, 12))
                },
                {
                    'symbol': 'ETH/USDT',
                    'side': 'SELL',
                    'entry_price': 3000 + np.random.normal(0, 20),
                    'current_price': 2950 + np.random.normal(0, 20),
                    'unrealized_pnl': 50 + np.random.normal(0, 10),
                    'entry_time': datetime.now() - timedelta(hours=np.random.randint(1, 8))
                }
            ],
            'market_data': {
                'symbol': 'BTC/USDT',
                'price': 50150 + np.random.normal(0, 50),
                'change_24h': 1.2 + np.random.normal(0, 0.5),
                'volume_24h': 5000000 + np.random.normal(0, 1000000),
                'market_regime': np.random.choice(['Trending', 'Ranging', 'Volatile']),
                'volatility_level': np.random.choice(['Low', 'Moderate', 'High']),
                'sentiment': np.random.choice(['Bullish', 'Neutral', 'Bearish']),
                'sentiment_score': np.random.uniform(0.3, 0.7),
                'ai_status': 'Active'
            },
            'alerts': [
                {
                    'message': f"Price alert: BTC/USDT {50150 + np.random.normal(0, 50):.2f}",
                    'level': 'info'
                }
            ] if np.random.random() < 0.3 else []  # Only add alert occasionally
        }
        self.dashboard_queue.put(dashboard_data)
        
        # Generate chart data
        dates = pd.date_range(end=datetime.now(), periods=50, freq='h')
        
        # Create price trend with random walk
        prices = np.cumsum(np.random.normal(0, 1, 50)) + 100
        
        # Create OHLC data
        chart_data = pd.DataFrame({
            'open': prices + np.random.normal(0, 0.5, 50),
            'high': prices + np.abs(np.random.normal(0, 1, 50)),
            'low': prices - np.abs(np.random.normal(0, 1, 50)),
            'close': prices + np.random.normal(0, 0.5, 50),
            'volume': np.abs(np.random.normal(1000, 200, 50))
        }, index=dates)
        
        # Calculate some indicators
        chart_data['sma_20'] = chart_data['close'].rolling(window=20).mean()
        chart_data['sma_50'] = chart_data['close'].rolling(window=50).mean()
        chart_data['rsi_14'] = self._calculate_rsi(chart_data['close'], 14)
        
        macd, signal, hist = self._calculate_macd(chart_data['close'])
        chart_data['macd'] = macd
        chart_data['macd_signal'] = signal
        chart_data['macd_hist'] = hist
        
        # Add some patterns occasionally
        patterns = []
        if np.random.random() < 0.3:
            pattern_idx = np.random.randint(10, 40)
            patterns.append({
                'index': pattern_idx,
                'type': np.random.choice(['Hammer', 'Doji', 'Engulfing']),
                'direction': np.random.choice(['bullish', 'bearish'])
            })
        
        # Add some trades occasionally
        trades = []
        if np.random.random() < 0.2:
            trade_idx = np.random.randint(10, 40)
            trades.append({
                'timestamp': dates[trade_idx],
                'side': np.random.choice(['buy', 'sell']),
                'price': chart_data['close'].iloc[trade_idx],
                'amount': np.random.uniform(0.1, 1.0)
            })
        
        chart_data = {
            'symbol': 'BTC/USDT',
            'data': chart_data,
            'patterns': patterns,
            'trades': trades
        }
        self.chart_queue.put(chart_data)
        
        # Generate some system logs occasionally
        if np.random.random() < 0.2:
            log_types = [
                ('INFO', "Processing market data updates"),
                ('INFO', "Checking for trading signals"),
                ('DEBUG', "Signal strength: 0.72, confidence: 0.65"),
                ('WARNING', "Approaching maximum position size"),
                ('INFO', "Order executed successfully")
            ]
            log_entry = np.random.choice(log_types, p=[0.5, 0.2, 0.1, 0.1, 0.1])
            self.system_queue.put({'log': {'message': log_entry[1], 'level': log_entry[0]}})
        
    def _calculate_rsi(self, series: pd.Series, window: int) -> pd.Series:
        """Calculate the RSI indicator."""
        delta = series.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))
        
    def _calculate_macd(self, series: pd.Series):
        """Calculate the MACD indicator."""
        exp1 = series.ewm(span=12, adjust=False).mean()
        exp2 = series.ewm(span=26, adjust=False).mean()
        macd = exp1 - exp2
        signal = macd.ewm(span=9, adjust=False).mean()
        hist = macd - signal
        return macd, signal, hist