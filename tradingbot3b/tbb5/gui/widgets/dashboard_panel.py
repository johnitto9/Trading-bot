# gui/widgets/dashboard_panel.py

import tkinter as tk
from tkinter import ttk
from typing import Dict, Any, List, Optional
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import numpy as np
from datetime import datetime

class PerformanceMetricsPanel(ttk.LabelFrame):
    """Panel for displaying performance metrics."""
    
    def __init__(self, parent):
        super().__init__(parent, text="Performance Metrics", style='TLabelframe')
        
        # Create metrics display
        metrics_frame = ttk.Frame(self)
        metrics_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Balance
        ttk.Label(metrics_frame, text="Balance:", style='TLabel').grid(row=0, column=0, sticky=tk.W, padx=5, pady=2)
        self.balance_label = ttk.Label(metrics_frame, text="$0.00", style='TLabel')
        self.balance_label.grid(row=0, column=1, sticky=tk.E, padx=5, pady=2)
        
        # P&L
        ttk.Label(metrics_frame, text="P&L (24h):", style='TLabel').grid(row=1, column=0, sticky=tk.W, padx=5, pady=2)
        self.pnl_label = ttk.Label(metrics_frame, text="$0.00", style='TLabel')
        self.pnl_label.grid(row=1, column=1, sticky=tk.E, padx=5, pady=2)
        
        # Win Rate
        ttk.Label(metrics_frame, text="Win Rate:", style='TLabel').grid(row=2, column=0, sticky=tk.W, padx=5, pady=2)
        self.win_rate_label = ttk.Label(metrics_frame, text="0.0%", style='TLabel')
        self.win_rate_label.grid(row=2, column=1, sticky=tk.E, padx=5, pady=2)
        
        # Drawdown
        ttk.Label(metrics_frame, text="Drawdown:", style='TLabel').grid(row=3, column=0, sticky=tk.W, padx=5, pady=2)
        self.drawdown_label = ttk.Label(metrics_frame, text="0.0%", style='TLabel')
        self.drawdown_label.grid(row=3, column=1, sticky=tk.E, padx=5, pady=2)
        
        # Risk Level
        ttk.Label(metrics_frame, text="Risk Level:", style='TLabel').grid(row=4, column=0, sticky=tk.W, padx=5, pady=2)
        self.risk_level_label = ttk.Label(metrics_frame, text="LOW", style='TLabel')
        self.risk_level_label.grid(row=4, column=1, sticky=tk.E, padx=5, pady=2)
        
        # Trades Today
        ttk.Label(metrics_frame, text="Trades Today:", style='TLabel').grid(row=5, column=0, sticky=tk.W, padx=5, pady=2)
        self.trades_today_label = ttk.Label(metrics_frame, text="0", style='TLabel')
        self.trades_today_label.grid(row=5, column=1, sticky=tk.E, padx=5, pady=2)
        
        # Column width configuration
        metrics_frame.columnconfigure(0, weight=1)
        metrics_frame.columnconfigure(1, weight=1)
        
        # Mini performance chart
        self.fig, self.ax = plt.subplots(figsize=(4, 1.5), tight_layout=True)
        self.ax.set_facecolor('#2E3440')
        self.fig.patch.set_facecolor('#2E3440')
        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        self.canvas.get_tk_widget().pack(fill=tk.X, expand=True, padx=5, pady=5)
        
        # Initial chart
        self._plot_empty_chart()
        
    def _plot_empty_chart(self):
        """Plot an empty chart with grid."""
        self.ax.clear()
        self.ax.grid(True, linestyle='--', alpha=0.6, color='#4C566A')
        self.ax.set_title("Balance History", color='#D8DEE9', fontsize=10)
        self.ax.set_xticklabels([])
        for spine in self.ax.spines.values():
            spine.set_color('#4C566A')
        self.ax.tick_params(colors='#D8DEE9')
        self.canvas.draw()
        
    def update_metrics(self, metrics: Dict[str, Any]):
        """Update performance metrics."""
        # Update labels
        self.balance_label.config(text=f"${metrics.get('balance', 0):,.2f}")
        
        pnl = metrics.get('pnl_24h', 0)
        pnl_color = '#A3BE8C' if pnl >= 0 else '#BF616A'
        self.pnl_label.config(text=f"${pnl:,.2f}", foreground=pnl_color)
        
        self.win_rate_label.config(text=f"{metrics.get('win_rate', 0):.1f}%")
        
        drawdown = metrics.get('drawdown', 0)
        drawdown_color = '#D8DEE9' if drawdown < 0.05 else '#EBCB8B' if drawdown < 0.1 else '#BF616A'
        self.drawdown_label.config(text=f"{drawdown:.1%}", foreground=drawdown_color)
        
        risk_level = metrics.get('risk_level', 'LOW')
        risk_color = {'LOW': '#A3BE8C', 'MEDIUM': '#EBCB8B', 'HIGH': '#D08770', 'CRITICAL': '#BF616A'}.get(risk_level, '#D8DEE9')
        self.risk_level_label.config(text=risk_level, foreground=risk_color)
        
        self.trades_today_label.config(text=str(metrics.get('trades_today', 0)))
        
        # Update chart
        if 'balance_history' in metrics and len(metrics['balance_history']) > 1:
            self._update_balance_chart(metrics['balance_history'])
            
    def _update_balance_chart(self, history: List[Dict[str, Any]]):
        """Update the balance chart with new data."""
        self.ax.clear()
        
        # Extract data
        timestamps = [item['timestamp'] for item in history]
        balances = [item['balance'] for item in history]
        
        # Plot data
        self.ax.plot(timestamps, balances, color='#81A1C1', linewidth=2)
        
        # Fill under the curve
        self.ax.fill_between(timestamps, balances, min(balances), color='#81A1C1', alpha=0.2)
        
        # Style the chart
        self.ax.grid(True, linestyle='--', alpha=0.6, color='#4C566A')
        self.ax.set_title("Balance History (24h)", color='#D8DEE9', fontsize=10)
        self.ax.set_facecolor('#2E3440')
        self.ax.set_xticklabels([])
        
        # Style the spines and ticks
        for spine in self.ax.spines.values():
            spine.set_color('#4C566A')
        self.ax.tick_params(colors='#D8DEE9')
        
        self.canvas.draw()


class ActiveTradesPanel(ttk.LabelFrame):
    """Panel for displaying active trades."""
    
    def __init__(self, parent):
        super().__init__(parent, text="Active Trades", style='TLabelframe')
        
        # Create Treeview widget
        columns = ('symbol', 'side', 'entry_price', 'current_price', 'pnl', 'duration')
        self.tree = ttk.Treeview(self, columns=columns, show='headings', height=5)
        
        # Define headings
        self.tree.heading('symbol', text='Symbol')
        self.tree.heading('side', text='Side')
        self.tree.heading('entry_price', text='Entry')
        self.tree.heading('current_price', text='Current')
        self.tree.heading('pnl', text='P&L')
        self.tree.heading('duration', text='Duration')
        
        # Define columns width
        self.tree.column('symbol', width=80, anchor=tk.CENTER)
        self.tree.column('side', width=70, anchor=tk.CENTER)
        self.tree.column('entry_price', width=80, anchor=tk.CENTER)
        self.tree.column('current_price', width=80, anchor=tk.CENTER)
        self.tree.column('pnl', width=80, anchor=tk.CENTER)
        self.tree.column('duration', width=80, anchor=tk.CENTER)
        
        # Add scrollbar
        scrollbar = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)
        
        # Position widgets
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
    def update_trades(self, trades: List[Dict[str, Any]]):
        """Update the active trades display."""
        # Clear current items
        for i in self.tree.get_children():
            self.tree.delete(i)
        
        # Add new items
        for trade in trades:
            symbol = trade.get('symbol', '')
            side = trade.get('side', '')
            entry_price = f"${trade.get('entry_price', 0):,.2f}"
            current_price = f"${trade.get('current_price', 0):,.2f}"
            
            # Calculate P&L and format with color
            pnl = trade.get('unrealized_pnl', 0)
            pnl_text = f"${pnl:,.2f}"
            
            # Calculate duration
            entry_time = trade.get('entry_time', datetime.now())
            if isinstance(entry_time, str):
                try:
                    entry_time = datetime.strptime(entry_time, "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    entry_time = datetime.now()
                    
            duration = datetime.now() - entry_time
            duration_text = f"{duration.days}d {duration.seconds//3600}h {(duration.seconds//60)%60}m"
            
            # Insert with appropriate tag for coloring
            item_id = self.tree.insert('', tk.END, values=(
                symbol, side, entry_price, current_price, pnl_text, duration_text
            ))
            
            # Apply tag based on P&L direction
            if pnl > 0:
                self.tree.tag_configure('profit', foreground='#A3BE8C')
                self.tree.item(item_id, tags=('profit',))
            elif pnl < 0:
                self.tree.tag_configure('loss', foreground='#BF616A')
                self.tree.item(item_id, tags=('loss',))


class MarketOverviewPanel(ttk.LabelFrame):
    """Panel for displaying market overview information."""
    
    def __init__(self, parent):
        super().__init__(parent, text="Market Overview", style='TLabelframe')
        
        # Main container frame
        container = ttk.Frame(self)
        container.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Left column: Ticker info
        ticker_frame = ttk.Frame(container)
        ticker_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Right column: Market conditions
        conditions_frame = ttk.Frame(container)
        conditions_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        # Ticker info widgets
        ttk.Label(ticker_frame, text="Symbol:", style='TLabel').grid(row=0, column=0, sticky=tk.W, padx=5, pady=2)
        self.symbol_label = ttk.Label(ticker_frame, text="BTC/USDT", style='TLabel')
        self.symbol_label.grid(row=0, column=1, sticky=tk.W, padx=5, pady=2)
        
        ttk.Label(ticker_frame, text="Last Price:", style='TLabel').grid(row=1, column=0, sticky=tk.W, padx=5, pady=2)
        self.price_label = ttk.Label(ticker_frame, text="$0.00", style='TLabel')
        self.price_label.grid(row=1, column=1, sticky=tk.W, padx=5, pady=2)
        
        ttk.Label(ticker_frame, text="24h Change:", style='TLabel').grid(row=2, column=0, sticky=tk.W, padx=5, pady=2)
        self.change_label = ttk.Label(ticker_frame, text="0.00%", style='TLabel')
        self.change_label.grid(row=2, column=1, sticky=tk.W, padx=5, pady=2)
        
        ttk.Label(ticker_frame, text="24h Volume:", style='TLabel').grid(row=3, column=0, sticky=tk.W, padx=5, pady=2)
        self.volume_label = ttk.Label(ticker_frame, text="$0.00", style='TLabel')
        self.volume_label.grid(row=3, column=1, sticky=tk.W, padx=5, pady=2)
        
        # Market conditions widgets
        ttk.Label(conditions_frame, text="Market Regime:", style='TLabel').grid(row=0, column=0, sticky=tk.W, padx=5, pady=2)
        self.regime_label = ttk.Label(conditions_frame, text="Unknown", style='TLabel')
        self.regime_label.grid(row=0, column=1, sticky=tk.W, padx=5, pady=2)
        
        ttk.Label(conditions_frame, text="Volatility:", style='TLabel').grid(row=1, column=0, sticky=tk.W, padx=5, pady=2)
        self.volatility_label = ttk.Label(conditions_frame, text="Low", style='TLabel')
        self.volatility_label.grid(row=1, column=1, sticky=tk.W, padx=5, pady=2)
        
        ttk.Label(conditions_frame, text="Sentiment:", style='TLabel').grid(row=2, column=0, sticky=tk.W, padx=5, pady=2)
        self.sentiment_label = ttk.Label(conditions_frame, text="Neutral", style='TLabel')
        self.sentiment_label.grid(row=2, column=1, sticky=tk.W, padx=5, pady=2)
        
        ttk.Label(conditions_frame, text="AI Status:", style='TLabel').grid(row=3, column=0, sticky=tk.W, padx=5, pady=2)
        self.ai_status_label = ttk.Label(conditions_frame, text="Monitoring", style='TLabel')
        self.ai_status_label.grid(row=3, column=1, sticky=tk.W, padx=5, pady=2)
        
    def update_market_info(self, market_data: Dict[str, Any]):
        """Update market information display."""
        # Update ticker info
        self.symbol_label.config(text=market_data.get('symbol', 'BTC/USDT'))
        self.price_label.config(text=f"${market_data.get('price', 0):,.2f}")
        
        change = market_data.get('change_24h', 0)
        change_color = '#A3BE8C' if change >= 0 else '#BF616A'
        self.change_label.config(text=f"{change:+.2f}%", foreground=change_color)
        
        self.volume_label.config(text=f"${market_data.get('volume_24h', 0):,.0f}")
        
        # Update market conditions
        regime = market_data.get('market_regime', 'Unknown')
        self.regime_label.config(text=regime)
        
        volatility = market_data.get('volatility_level', 'Unknown')
        volatility_color = {
            'very_low': '#D8DEE9',
            'low': '#D8DEE9',
            'moderate': '#EBCB8B',
            'high': '#D08770',
            'extreme': '#BF616A'
        }.get(volatility.lower(), '#D8DEE9')
        self.volatility_label.config(text=volatility.capitalize(), foreground=volatility_color)
        
        sentiment = market_data.get('sentiment', 'Neutral')
        sentiment_score = market_data.get('sentiment_score', 0.5)
        sentiment_color = '#A3BE8C' if sentiment_score > 0.6 else '#BF616A' if sentiment_score < 0.4 else '#EBCB8B'
        self.sentiment_label.config(text=sentiment, foreground=sentiment_color)
        
        ai_status = market_data.get('ai_status', 'Monitoring')
        self.ai_status_label.config(text=ai_status)


class AlertsPanel(ttk.LabelFrame):
    """Panel for displaying alerts and notifications."""
    
    def __init__(self, parent):
        super().__init__(parent, text="Alerts & Notifications", style='TLabelframe')
        
        # Create text widget for alerts
        self.alerts_text = tk.Text(self, height=5, wrap=tk.WORD)
        self.alerts_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Add scrollbar
        scrollbar = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.alerts_text.yview)
        self.alerts_text.configure(yscroll=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Configure text widget colors and styles
        self.alerts_text.configure(bg='#3B4252', fg='#D8DEE9')
        
        # Define tags for different alert levels
        self.alerts_text.tag_configure('info', foreground='#81A1C1')
        self.alerts_text.tag_configure('success', foreground='#A3BE8C')
        self.alerts_text.tag_configure('warning', foreground='#EBCB8B')
        self.alerts_text.tag_configure('error', foreground='#BF616A')
        self.alerts_text.tag_configure('critical', foreground='#BF616A', font=('Arial', 12, 'bold'))
        self.alerts_text.tag_configure('timestamp', foreground='#4C566A', font=('Arial', 9))
        
        # Disable editing
        self.alerts_text.configure(state='disabled')
        
    def add_alert(self, message: str, level: str = 'info'):
        """
        Add a new alert to the panel.
        
        Args:
            message: The alert message text
            level: Alert level (info, success, warning, error, critical)
        """
        # Enable editing temporarily
        self.alerts_text.configure(state='normal')
        
        # Insert timestamp
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.alerts_text.insert(tk.END, f"[{timestamp}] ", 'timestamp')
        
        # Insert message with appropriate tag
        self.alerts_text.insert(tk.END, f"{message}\n", level)
        
        # Auto-scroll to bottom
        self.alerts_text.see(tk.END)
        
        # Disable editing again
        self.alerts_text.configure(state='disabled')
        
    def clear_alerts(self):
        """Clear all alerts from the panel."""
        self.alerts_text.configure(state='normal')
        self.alerts_text.delete('1.0', tk.END)
        self.alerts_text.configure(state='disabled')


class DashboardPanel(ttk.Frame):
    """
    Main dashboard panel that combines all dashboard components.
    """
    
    def __init__(self, parent):
        super().__init__(parent, style='TFrame')
        
        # Create layout frames
        top_frame = ttk.Frame(self, style='TFrame')
        top_frame.pack(fill=tk.X, padx=5, pady=5)
        
        middle_frame = ttk.Frame(self, style='TFrame')
        middle_frame.pack(fill=tk.X, padx=5, pady=5)
        
        bottom_frame = ttk.Frame(self, style='TFrame')
        bottom_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Top row: Performance metrics and market overview
        self.performance_panel = PerformanceMetricsPanel(top_frame)
        self.performance_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5)
        
        self.market_panel = MarketOverviewPanel(top_frame)
        self.market_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=5)
        
        # Middle row: Active trades
        self.trades_panel = ActiveTradesPanel(middle_frame)
        self.trades_panel.pack(fill=tk.BOTH, expand=True, padx=5)
        
        # Bottom row: Alerts
        self.alerts_panel = AlertsPanel(bottom_frame)
        self.alerts_panel.pack(fill=tk.BOTH, expand=True, padx=5)
        
        # Add some initial alerts as examples
        self.alerts_panel.add_alert("Trading bot started", "info")
        self.alerts_panel.add_alert("Connected to exchange API", "success")
        
    def update_dashboard(self, data: Dict[str, Any]):
        """
        Update all dashboard components with new data.
        
        Args:
            data: Dictionary containing all necessary data for dashboard updates
        """
        # Update performance metrics
        if 'performance_metrics' in data:
            self.performance_panel.update_metrics(data['performance_metrics'])
        
        # Update active trades
        if 'active_trades' in data:
            self.trades_panel.update_trades(data['active_trades'])
        
        # Update market overview
        if 'market_data' in data:
            self.market_panel.update_market_info(data['market_data'])
        
        # Add new alerts if any
        if 'alerts' in data:
            for alert in data['alerts']:
                self.alerts_panel.add_alert(
                    message=alert.get('message', ''),
                    level=alert.get('level', 'info')
                )