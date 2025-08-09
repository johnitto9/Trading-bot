# gui/windows/main_window.py

"""
Definición de la ventana principal de la GUI para el bot de trading.
Incluye una interfaz organizada en pestañas (Notebook):
- Dashboard: Datos en tiempo real, gráficos, monitor de trades
- Noticias & Sentimiento: Paneles para ver noticias y análisis de sentimiento 
- Backtest: Herramientas para configurar y ejecutar backtesting, mostrar resultados
- Configuración: Panel para ajustar parámetros del bot y su entorno
- Órdenes Manuales: Panel para crear y gestionar órdenes manuales
"""

import tkinter as tk
from tkinter import ttk, messagebox
from typing import Dict, Any, Tuple
import asyncio
from datetime import datetime

from gui.charts.candlestick_chart import CandlestickChart
from gui.charts.indicators_chart import IndicatorsChart
from gui.widgets.trade_monitor import TradeMonitor
from gui.widgets.order_panel import OrderPanel
from gui.widgets.news_widget import NewsWidget
from gui.widgets.sentiment_widget import SentimentWidget
from gui.widgets.backtest_panel import BacktestPanel
from gui.widgets.config_panel import ConfigPanel
from gui.windows.settings_window import SettingsWindow

from core.analysis.market_data.data_manager import MarketDataManager
from config.config import Config
from utils.logger.base_logger import setup_module_logger
from utils.logger.metric_logger import MetricLogger
import pandas as pd
import numpy as np

class TradingBotGUI(tk.Tk):
    """
    Ventana principal de la GUI del bot de trading.
    Incluye un Notebook con varias pestañas para dividir funcionalidad.
    """

    def __init__(self, config: Config, db_manager: MarketDataManager):
        super().__init__()
        self.title("Advanced Trading Bot")
        self.geometry("1400x900")
        self.config_obj = config
        self.db_manager = db_manager

        self.configure(bg='#2E3440')

        self.logger = setup_module_logger('TradingBotGUI')
        self.metrics = MetricLogger('TradingBotGUI')

        self.create_menu()

        self.notebook = ttk.Notebook(self, style='TNotebook')
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.create_dashboard_tab()
        self.create_news_sentiment_tab() 
        self.create_backtest_tab()
        self.create_config_tab()
        self.create_order_panel_tab()

        # Iniciar actualización periódica de datos
        self.update_data()

    def create_menu(self):
        menubar = tk.Menu(self)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Configuración Detallada", command=self.open_settings)
        file_menu.add_separator()
        file_menu.add_command(label="Salir", command=self.quit_application)
        menubar.add_cascade(label="Archivo", menu=file_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="Acerca de", command=self.show_about)
        menubar.add_cascade(label="Ayuda", menu=help_menu)

        self.config(menu=menubar)

    def create_dashboard_tab(self):
        dashboard_frame = ttk.Frame(self, style='TFrame')
        self.notebook.add(dashboard_frame, text="Dashboard")

        charts_frame = ttk.Frame(dashboard_frame, style='TFrame')
        charts_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.candlestick_chart = CandlestickChart(charts_frame)
        self.candlestick_chart.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.indicators_chart = IndicatorsChart(charts_frame)
        self.indicators_chart.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=5, pady=5)

        bottom_frame = ttk.Frame(dashboard_frame, style='TFrame')
        bottom_frame.pack(side=tk.BOTTOM, fill=tk.X, padx=5, pady=5)

        self.trade_monitor = TradeMonitor(bottom_frame)
        self.trade_monitor.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)

        ticker_frame = ttk.LabelFrame(bottom_frame, text="Info de Mercado", style='TLabelframe')
        ticker_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=5, pady=5)

        self.ticker_label = ttk.Label(ticker_frame, text="Cargando datos...", style='TLabel')
        self.ticker_label.pack(padx=10, pady=10)

    def create_news_sentiment_tab(self):
        news_sentiment_frame = ttk.Frame(self.notebook, style='TFrame')
        self.notebook.add(news_sentiment_frame, text="Noticias & Sentimiento")

        top_frame = ttk.Frame(news_sentiment_frame, style='TFrame')
        top_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=5, pady=5)

        bottom_frame = ttk.Frame(news_sentiment_frame, style='TFrame')
        bottom_frame.pack(side=tk.BOTTOM, fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.news_widget = NewsWidget(top_frame, self.config_obj)
        self.news_widget.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.sentiment_widget = SentimentWidget(bottom_frame, self.config_obj)
        self.sentiment_widget.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

    def create_backtest_tab(self):
        backtest_frame = ttk.Frame(self.notebook, style='TFrame')
        self.notebook.add(backtest_frame, text="Backtest")

        self.backtest_panel = BacktestPanel(backtest_frame, self.config_obj, self.db_manager, self.logger)
        self.backtest_panel.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

    def create_config_tab(self):
        config_frame = ttk.Frame(self.notebook, style='TFrame')
        self.notebook.add(config_frame, text="Configuración")

        self.config_panel = ConfigPanel(config_frame, self.config_obj, self.save_config)
        self.config_panel.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

    def create_order_panel_tab(self):
        orders_frame = ttk.Frame(self.notebook, style='TFrame')
        self.notebook.add(orders_frame, text="Órdenes Manuales")

        self.order_panel = OrderPanel(orders_frame, self.config_obj)
        self.order_panel.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

    def open_settings(self):
        settings_window = SettingsWindow(self, self.config_obj)
        settings_window.grab_set()

    def show_about(self):
        about_window = tk.Toplevel(self)
        about_window.title("Acerca de")
        about_window.geometry("300x150")
        about_window.configure(bg='#2E3440')

        ttk.Label(about_window, text="Advanced Trading Bot\nVersión 2.0",
                  background='#2E3440', foreground='#D8DEE9',
                  font=('Arial', 14)).pack(expand=True)
        ttk.Button(about_window, text="Cerrar", command=about_window.destroy).pack(pady=10)

    def quit_application(self):
        if messagebox.askokcancel("Salir", "¿Estás seguro de que deseas salir?"):
            self.logger.info("Cerrando la aplicación desde la GUI.")
            self.destroy()

    def update_ticker_info(self, ticker_data: Dict[str, Any]):
        text = (f"Precio Last: {ticker_data.get('last', 'N/A')}\n"
                f"Bid: {ticker_data.get('bid', 'N/A')} - Ask: {ticker_data.get('ask', 'N/A')}\n"
                f"Volume: {ticker_data.get('volume', 'N/A')}\n"
                f"High: {ticker_data.get('high', 'N/A')} - Low: {ticker_data.get('low', 'N/A')}\n"
                f"Change: {ticker_data.get('change', 'N/A')}")
        self.ticker_label.config(text=text)

    def update_data(self):
        # Actualizar ticker, noticias, sentimiento, gráficos
        ticker_data = self.get_ticker_data()
        self.update_ticker_info(ticker_data)

        news_data = self.get_latest_news()
        self.news_widget.update_news(news_data)

        sentiment_data = self.get_latest_sentiment()
        self.sentiment_widget.update_sentiment(sentiment_data)

        market_data = self.get_market_data()
        self.candlestick_chart.update_chart(market_data)
        self.indicators_chart.update_chart(market_data)

        self.after(5000, self.update_data)

    def get_ticker_data(self) -> Dict[str, Any]:
        return {
            'last': 100.5,
            'bid': 100.4,
            'ask': 100.6,
            'volume': 1234,
            'high': 102.0,
            'low': 99.0,
            'change': 0.5
        }

    def get_latest_news(self) -> list:
        return [
            {
                "title": "BTC sube tras anuncio de nueva adopción institucional",
                "source": "CoinDesk",
                "time": "2024-12-18 10:00"
            },
            {
                "title": "Ethereum se consolida en $2000",
                "source": "CoinTelegraph",
                "time": "2024-12-18 09:45"
            }
        ]

    def get_latest_sentiment(self) -> Dict[str, Any]:
        return {"score": 0.7, "label": "Positivo"}

    def get_market_data(self) -> Dict[str, Any]:
        """Genera datos de mercado simulados con indicadores técnicos."""
        dates = pd.date_range(end=datetime.now(), periods=50, freq='h')
        df = pd.DataFrame({
            'open': np.random.normal(100, 1, size=50),
            'high': np.random.normal(101, 1, size=50),
            'low': np.random.normal(99, 1, size=50),
            'close': np.random.normal(100, 1, size=50),
            'volume': np.random.normal(1000, 100, size=50)
        }, index=dates)
        
        # Calcular indicadores técnicos
        df['sma_20'] = df['close'].rolling(window=20).mean()
        df['sma_50'] = df['close'].rolling(window=50).mean()
        df['rsi_14'] = self._calculate_rsi(df['close'], 14)
        macd, signal, hist = self._calculate_macd(df['close'])
        df['macd'] = macd
        df['macd_signal'] = signal
        df['macd_hist'] = hist
        
        return {'data': df}

    def _calculate_rsi(self, series: pd.Series, window: int) -> pd.Series:
        """Calcula el RSI."""
        delta = series.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))

    def _calculate_macd(self, series: pd.Series) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """Calcula el MACD."""
        exp1 = series.ewm(span=12, adjust=False).mean()
        exp2 = series.ewm(span=26, adjust=False).mean()
        macd = exp1 - exp2
        signal = macd.ewm(span=9, adjust=False).mean()
        hist = macd - signal
        return macd, signal, hist

    def save_config(self, new_config: Dict[str, Any]):
        """
        Callback para guardar la configuración actualizada.
        Puedes implementar la lógica de guardado real aquí.
        """
        self.config_obj.update(new_config)
        messagebox.showinfo("Configuración", "La configuración ha sido guardada.")