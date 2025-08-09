# gui/charts/enhanced_chart.py

import tkinter as tk
from tkinter import ttk
from typing import Dict, Any, List, Optional, Tuple, Callable
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
import mplfinance as mpf
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

class CompactToolbar(NavigationToolbar2Tk):
    """A more compact matplotlib toolbar."""
    
    # Only show these buttons
    toolitems = [t for t in NavigationToolbar2Tk.toolitems if
                 t[0] in ('Home', 'Pan', 'Zoom', 'Save')]
    
    def __init__(self, canvas, parent):
        super().__init__(canvas, parent, pack_toolbar=False)
        self.configure(background='#2E3440')
        for button in self.winfo_children():
            if not isinstance(button, tk.Frame):
                button.configure(background='#3B4252', activebackground='#4C566A')


class TimeframeSelector(ttk.Frame):
    """Selector for chart timeframes."""
    
    def __init__(self, parent, callback: Callable[[str], None]):
        super().__init__(parent, style='TFrame')
        self.callback = callback
        self.selected_tf = tk.StringVar(value="1h")
        
        # Create timeframe buttons
        timeframes = [("5m", "5m"), ("15m", "15m"), ("1h", "1h"), ("4h", "4h"), ("1d", "1d")]
        
        for tf_value, tf_text in timeframes:
            btn = ttk.Radiobutton(
                self, 
                text=tf_text,
                value=tf_value,
                variable=self.selected_tf,
                command=self._on_selection_changed,
                style='TRadiobutton'
            )
            btn.pack(side=tk.LEFT, padx=2)
    
    def _on_selection_changed(self):
        """Handle timeframe selection change."""
        self.callback(self.selected_tf.get())
        
    def get_selected_timeframe(self) -> str:
        """Get the currently selected timeframe."""
        return self.selected_tf.get()


class IndicatorSelector(ttk.Frame):
    """Selector for technical indicators to display."""
    
    def __init__(self, parent, callback: Callable[[Dict[str, bool]], None]):
        super().__init__(parent, style='TFrame')
        self.callback = callback
        
        # Create indicator checkbuttons
        self.indicators = {
            "sma": tk.BooleanVar(value=True),
            "ema": tk.BooleanVar(value=False),
            "bollinger": tk.BooleanVar(value=False),
            "rsi": tk.BooleanVar(value=True),
            "macd": tk.BooleanVar(value=True),
            "volume": tk.BooleanVar(value=True)
        }
        
        # Create a header
        ttk.Label(self, text="Indicators:", style='TLabel').pack(side=tk.LEFT, padx=5)
        
        for indicator, var in self.indicators.items():
            btn = ttk.Checkbutton(
                self,
                text=indicator.upper(),
                variable=var,
                command=self._on_selection_changed,
                style='TCheckbutton'
            )
            btn.pack(side=tk.LEFT, padx=5)
    
    def _on_selection_changed(self):
        """Handle indicator selection change."""
        state = {ind: var.get() for ind, var in self.indicators.items()}
        self.callback(state)
        
    def get_indicator_state(self) -> Dict[str, bool]:
        """Get the current indicator selection state."""
        return {ind: var.get() for ind, var in self.indicators.items()}


class EnhancedChart(ttk.Frame):
    """
    Advanced chart visualization component with multiple features:
    - Interactive candlestick charts with zoom and pan
    - Multiple timeframes
    - Technical indicators
    - Pattern visualization
    - Volume profile
    """
    
    def __init__(self, parent):
        super().__init__(parent, style='TFrame')
        
        # Chart settings
        self.current_symbol = "BTC/USDT"
        self.chart_data = None
        self.current_timeframe = "1h"
        self.selected_indicators = {"sma": True, "ema": False, "bollinger": False, 
                                    "rsi": True, "macd": True, "volume": True}
        self.detected_patterns = []
        
        # Setup the layout
        self._setup_ui()
        
    def _setup_ui(self):
        """Set up the user interface components."""
        # Top controls frame
        controls_frame = ttk.Frame(self, style='TFrame')
        controls_frame.pack(fill=tk.X, side=tk.TOP, padx=5, pady=5)
        
        # Symbol selector
        symbol_frame = ttk.Frame(controls_frame, style='TFrame')
        symbol_frame.pack(side=tk.LEFT, padx=5)
        
        ttk.Label(symbol_frame, text="Symbol:", style='TLabel').pack(side=tk.LEFT)
        self.symbol_var = tk.StringVar(value=self.current_symbol)
        self.symbol_dropdown = ttk.Combobox(
            symbol_frame, 
            textvariable=self.symbol_var,
            values=["BTC/USDT", "ETH/USDT", "SOL/USDT", "BNB/USDT", "XRP/USDT"],
            width=10
        )
        self.symbol_dropdown.pack(side=tk.LEFT, padx=5)
        self.symbol_dropdown.bind("<<ComboboxSelected>>", self._on_symbol_changed)
        
        # Timeframe selector
        self.timeframe_selector = TimeframeSelector(controls_frame, self._on_timeframe_changed)
        self.timeframe_selector.pack(side=tk.LEFT, padx=10)
        
        # Indicator selector
        self.indicator_selector = IndicatorSelector(controls_frame, self._on_indicators_changed)
        self.indicator_selector.pack(side=tk.LEFT, padx=10)
        
        # Chart area
        chart_frame = ttk.Frame(self, style='TFrame')
        chart_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Create figure and subplots
        self.fig = plt.figure(figsize=(12, 8), dpi=100)
        self.fig.patch.set_facecolor('#2E3440')
        
        # Main price chart (using gridspec for better layout control)
        gs = self.fig.add_gridspec(6, 1)
        self.price_ax = self.fig.add_subplot(gs[0:3, 0])
        self.volume_ax = self.fig.add_subplot(gs[3, 0], sharex=self.price_ax)
        self.indicator_ax1 = self.fig.add_subplot(gs[4, 0], sharex=self.price_ax)
        self.indicator_ax2 = self.fig.add_subplot(gs[5, 0], sharex=self.price_ax)
        
        # Style the axes
        for ax in [self.price_ax, self.volume_ax, self.indicator_ax1, self.indicator_ax2]:
            ax.set_facecolor('#2E3440')
            ax.grid(True, linestyle='--', alpha=0.3, color='#4C566A')
            for spine in ax.spines.values():
                spine.set_color('#4C566A')
            ax.tick_params(colors='#D8DEE9', labelsize=8)
        
        # Add canvas and toolbar to the frame
        self.canvas = FigureCanvasTkAgg(self.fig, master=chart_frame)
        self.canvas.draw()
        
        toolbar_frame = ttk.Frame(chart_frame)
        toolbar_frame.pack(side=tk.TOP, fill=tk.X)
        
        self.toolbar = CompactToolbar(self.canvas, toolbar_frame)
        self.toolbar.update()
        self.toolbar.pack(side=tk.LEFT, fill=tk.X)
        
        self.canvas.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        
        # Adjust layout for better spacing
        self.fig.tight_layout()
        self.fig.subplots_adjust(hspace=0.1)
        
        # Initial plot
        self._plot_empty_chart()
        
    def _plot_empty_chart(self):
        """Plot an empty chart with grid and placeholders."""
        for ax in [self.price_ax, self.volume_ax, self.indicator_ax1, self.indicator_ax2]:
            ax.clear()
            ax.grid(True, linestyle='--', alpha=0.3, color='#4C566A')
            
        self.price_ax.set_title(f"{self.current_symbol} - {self.current_timeframe}", 
                               color='#D8DEE9', fontsize=10)
        self.price_ax.text(0.5, 0.5, "No data available", 
                          horizontalalignment='center', verticalalignment='center',
                          transform=self.price_ax.transAxes, color='#D8DEE9')
        
        # Set labels for axes
        self.volume_ax.set_title("Volume", color='#D8DEE9', fontsize=8)
        self.indicator_ax1.set_title("RSI", color='#D8DEE9', fontsize=8)
        self.indicator_ax2.set_title("MACD", color='#D8DEE9', fontsize=8)
        
        self.canvas.draw()
        
    def _on_symbol_changed(self, event):
        """Handle symbol selection change."""
        self.current_symbol = self.symbol_var.get()
        # Trigger data update and redraw
        if self.chart_data is not None:
            self.update_chart({
                'symbol': self.current_symbol,
                'data': self.chart_data
            })
        
    def _on_timeframe_changed(self, timeframe: str):
        """Handle timeframe selection change."""
        self.current_timeframe = timeframe
        # Trigger data update and redraw
        if self.chart_data is not None:
            self.update_chart({
                'symbol': self.current_symbol,
                'data': self.chart_data
            })
        
    def _on_indicators_changed(self, indicator_state: Dict[str, bool]):
        """Handle indicator selection change."""
        self.selected_indicators = indicator_state
        # Trigger redraw with current data
        if self.chart_data is not None:
            self.update_chart({
                'symbol': self.current_symbol,
                'data': self.chart_data
            })
        
    def update_chart(self, market_data: Dict[str, Any]):
        """
        Update the chart with new market data.
        
        Args:
            market_data: Dictionary containing symbol and OHLCV data
        """
        try:
            symbol = market_data.get('symbol', self.current_symbol)
            self.current_symbol = symbol
            self.symbol_var.set(symbol)
            
            data = market_data.get('data')
            if data is None or len(data) < 2:
                self._plot_empty_chart()
                return
                
            self.chart_data = data
            
            # Clear all axes
            for ax in [self.price_ax, self.volume_ax, self.indicator_ax1, self.indicator_ax2]:
                ax.clear()
                ax.grid(True, linestyle='--', alpha=0.3, color='#4C566A')
            
            # Set titles
            self.price_ax.set_title(f"{self.current_symbol} - {self.current_timeframe}", 
                                  color='#D8DEE9', fontsize=10)
            
            # Create the mplfinance style
            mc = mpf.make_marketcolors(
                up='#A3BE8C', down='#BF616A',
                wick={'up': '#A3BE8C', 'down': '#BF616A'},
                edge={'up': '#A3BE8C', 'down': '#BF616A'},
                volume={'up': '#A3BE8C', 'down': '#BF616A'}
            )
            s = mpf.make_mpf_style(
                marketcolors=mc,
                facecolor='#2E3440',
                figcolor='#2E3440',
                gridcolor='#4C566A',
                gridstyle='--',
                gridaxis='both',
                edgecolor='#4C566A',
                y_on_right=False
            )
            
            # Plot candlestick chart
            mpf.plot(data, type='candle', ax=self.price_ax, volume=False, style=s)
            
            # Add overlays to price chart
            if self.selected_indicators['sma']:
                if 'sma_20' in data.columns:
                    self.price_ax.plot(data.index, data['sma_20'], label='SMA 20', linewidth=0.8, color='#81A1C1')
                if 'sma_50' in data.columns:
                    self.price_ax.plot(data.index, data['sma_50'], label='SMA 50', linewidth=0.8, color='#88C0D0')
                self.price_ax.legend(loc='upper left', fontsize=8)
                
            if self.selected_indicators['ema']:
                # Calculate EMAs if not present
                if 'ema_9' not in data.columns:
                    data['ema_9'] = data['close'].ewm(span=9).mean()
                if 'ema_21' not in data.columns:
                    data['ema_21'] = data['close'].ewm(span=21).mean()
                
                self.price_ax.plot(data.index, data['ema_9'], label='EMA 9', linewidth=0.8, color='#B48EAD')
                self.price_ax.plot(data.index, data['ema_21'], label='EMA 21', linewidth=0.8, color='#D08770')
                self.price_ax.legend(loc='upper left', fontsize=8)
                
            if self.selected_indicators['bollinger']:
                # Calculate Bollinger Bands if not present
                if 'bb_middle' not in data.columns:
                    window = 20
                    data['bb_middle'] = data['close'].rolling(window=window).mean()
                    std = data['close'].rolling(window=window).std()
                    data['bb_upper'] = data['bb_middle'] + (std * 2)
                    data['bb_lower'] = data['bb_middle'] - (std * 2)
                
                self.price_ax.plot(data.index, data['bb_middle'], label='BB Middle', linewidth=0.8, color='#81A1C1')
                self.price_ax.plot(data.index, data['bb_upper'], label='BB Upper', linewidth=0.8, color='#A3BE8C')
                self.price_ax.plot(data.index, data['bb_lower'], label='BB Lower', linewidth=0.8, color='#BF616A')
                self.price_ax.fill_between(data.index, data['bb_upper'], data['bb_lower'], alpha=0.1, color='#81A1C1')
                self.price_ax.legend(loc='upper left', fontsize=8)
            
            # Add volume chart
            if self.selected_indicators['volume']:
                self.volume_ax.set_title("Volume", color='#D8DEE9', fontsize=8)
                colors = np.where(data['close'] >= data['open'], '#A3BE8C', '#BF616A')
                self.volume_ax.bar(data.index, data['volume'], color=colors, alpha=0.7, width=0.8)
                self.volume_ax.set_ylabel('Volume', color='#D8DEE9', fontsize=8)
            else:
                self.volume_ax.set_visible(False)
            
            # Add RSI indicator
            if self.selected_indicators['rsi']:
                self.indicator_ax1.set_visible(True)
                self.indicator_ax1.set_title("RSI (14)", color='#D8DEE9', fontsize=8)
                
                if 'rsi_14' not in data.columns:
                    # Calculate RSI if not present
                    delta = data['close'].diff()
                    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
                    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
                    rs = gain / loss
                    data['rsi_14'] = 100 - (100 / (1 + rs))
                
                self.indicator_ax1.plot(data.index, data['rsi_14'], color='#EBCB8B', linewidth=0.8)
                self.indicator_ax1.axhline(70, color='#BF616A', linestyle='--', linewidth=0.8, alpha=0.5)
                self.indicator_ax1.axhline(30, color='#A3BE8C', linestyle='--', linewidth=0.8, alpha=0.5)
                self.indicator_ax1.set_ylim(0, 100)
                self.indicator_ax1.set_ylabel('RSI', color='#D8DEE9', fontsize=8)
            else:
                self.indicator_ax1.set_visible(False)
            
            # Add MACD indicator
            if self.selected_indicators['macd']:
                self.indicator_ax2.set_visible(True)
                self.indicator_ax2.set_title("MACD", color='#D8DEE9', fontsize=8)
                
                if 'macd' not in data.columns:
                    # Calculate MACD if not present
                    exp1 = data['close'].ewm(span=12, adjust=False).mean()
                    exp2 = data['close'].ewm(span=26, adjust=False).mean()
                    data['macd'] = exp1 - exp2
                    data['macd_signal'] = data['macd'].ewm(span=9, adjust=False).mean()
                    data['macd_hist'] = data['macd'] - data['macd_signal']
                
                self.indicator_ax2.plot(data.index, data['macd'], color='#88C0D0', linewidth=0.8, label='MACD')
                self.indicator_ax2.plot(data.index, data['macd_signal'], color='#D08770', linewidth=0.8, label='Signal')
                
                # Plot histogram with correct colors
                colors = np.where(data['macd_hist'] >= 0, '#A3BE8C', '#BF616A')
                self.indicator_ax2.bar(data.index, data['macd_hist'], color=colors, alpha=0.5, width=0.6)
                
                self.indicator_ax2.axhline(0, color='#4C566A', linestyle='-', linewidth=0.8)
                self.indicator_ax2.legend(loc='upper left', fontsize=8)
                self.indicator_ax2.set_ylabel('MACD', color='#D8DEE9', fontsize=8)
            else:
                self.indicator_ax2.set_visible(False)
            
            # Add trading signals or patterns if available
            patterns = market_data.get('patterns', [])
            if patterns:
                self._add_pattern_markers(patterns)
                
            # Add trade markers if available
            trades = market_data.get('trades', [])
            if trades:
                self._add_trade_markers(trades)
            
            # Adjust layout for better spacing
            self.fig.tight_layout()
            self.fig.subplots_adjust(hspace=0.1)
            
            # Draw the updated chart
            self.canvas.draw()
            
        except Exception as e:
            print(f"Error updating chart: {e}")
            # Display error message on chart
            self.price_ax.clear()
            self.price_ax.set_title(f"Error updating chart", color='#BF616A', fontsize=10)
            self.price_ax.text(0.5, 0.5, f"Error: {str(e)}", 
                              horizontalalignment='center', verticalalignment='center',
                              transform=self.price_ax.transAxes, color='#BF616A')
            self.canvas.draw()
    
    def _add_pattern_markers(self, patterns: List[Dict[str, Any]]):
        """Add pattern markers to the chart."""
        for pattern in patterns:
            index = pattern.get('index')
            pattern_type = pattern.get('type', '')
            direction = pattern.get('direction', 'bullish')
            
            if index is not None:
                # Determine marker properties based on pattern type and direction
                if direction.lower() == 'bullish':
                    marker = '^'
                    color = '#A3BE8C'
                else:
                    marker = 'v'
                    color = '#BF616A'
                
                # Get price points
                if isinstance(index, int) and 0 <= index < len(self.chart_data):
                    price = self.chart_data['high'].iloc[index] if direction.lower() == 'bullish' else self.chart_data['low'].iloc[index]
                    self.price_ax.scatter(index, price, marker=marker, s=50, color=color, alpha=0.8, zorder=5)
                    
                    # Add annotation
                    self.price_ax.annotate(
                        pattern_type,
                        (index, price),
                        xytext=(0, 10 if direction.lower() == 'bullish' else -10),
                        textcoords='offset points',
                        fontsize=8,
                        color=color,
                        horizontalalignment='center'
                    )
    
    def _add_trade_markers(self, trades: List[Dict[str, Any]]):
        """Add trade markers to the chart."""
        for trade in trades:
            # Extract trade info
            timestamp = trade.get('timestamp')
            side = trade.get('side', '').lower()
            price = trade.get('price')
            
            # Find the nearest index in the dataframe
            if timestamp is not None and price is not None:
                if isinstance(timestamp, str):
                    timestamp = pd.to_datetime(timestamp)
                
                # Find the index closest to this timestamp
                idx = None
                for i, time in enumerate(self.chart_data.index):
                    if time >= timestamp:
                        idx = i
                        break
                
                if idx is not None:
                    # Determine marker based on trade side
                    if side == 'buy':
                        marker = '^'
                        color = '#A3BE8C'
                    elif side == 'sell':
                        marker = 'v'
                        color = '#BF616A'
                    else:
                        marker = 'o'
                        color = '#81A1C1'
                    
                    # Add marker
                    self.price_ax.scatter(idx, price, marker=marker, s=80, color=color, 
                                         edgecolors='white', linewidth=1, alpha=0.8, zorder=5)