# gui/charts/candlestick_chart.py

import tkinter as tk
from tkinter import ttk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.pyplot as plt
import mplfinance as mpf
from typing import Dict, Any

class CandlestickChart(ttk.Frame):
    """
    Widget para mostrar gráficos de velas (Candlestick).
    """

    def __init__(self, master: tk.Frame):
        super().__init__(master)
        self.configure(style='TFrame')

        self.fig, self.ax = plt.subplots(figsize=(8, 4))
        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        self.canvas.draw()
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    def update_chart(self, market_data: Dict[str, Any]):
        """
        Actualiza el gráfico de velas con nuevos datos de mercado.

        Args:
            market_data (Dict[str, Any]): Datos de mercado con OHLCV.
        """
        try:
            df = market_data['data']
            self.ax.clear()

            # Asegurar que el DataFrame tenga al menos las columnas open, high, low, close
            if not all(col in df.columns for col in ['open', 'high', 'low', 'close']):
                print("Datos insuficientes para el gráfico de velas.")
                return

            # Configurar el estilo de mplfinance
            mpf_style = mpf.make_mpf_style(base_mpf_style='nightclouds', rc={'font.size': 10})

            mpf.plot(df, type='candle', ax=self.ax, style=mpf_style, volume=False, show_nontrading=False)
            self.ax.set_title("Gráfico de Velas")
            self.canvas.draw()

        except Exception as e:
            print(f"Error al actualizar el gráfico de velas: {e}")
