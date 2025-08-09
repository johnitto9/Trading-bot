# gui/charts/indicators_chart.py

import tkinter as tk
from tkinter import ttk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.pyplot as plt
from typing import Dict, Any

class IndicatorsChart(ttk.Frame):
    """
    Widget para mostrar gráficos de indicadores técnicos.
    """

    def __init__(self, master: tk.Frame):
        super().__init__(master)
        self.configure(style='TFrame')

        self.fig, self.ax = plt.subplots(figsize=(8, 4))
        self.ax2 = None
        self.ax3 = None
        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        self.canvas.draw()
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    def update_chart(self, market_data: Dict[str, Any]):
        """
        Actualiza el gráfico de indicadores técnicos con nuevos datos.

        Args:
            market_data (Dict[str, Any]): Datos de mercado con indicadores técnicos.
        """
        try:
            df = market_data['data']
            self.ax.clear()

            # Verificar que las columnas existan
            if 'sma_20' not in df.columns or 'sma_50' not in df.columns:
                print("Advertencia: No se encontraron columnas sma_20 o sma_50 para el gráfico de indicadores.")
                self.ax.set_title("Indicadores Técnicos - Faltan datos")
                self.canvas.draw()
                return

            # Graficar SMA
            self.ax.plot(df.index, df['sma_20'], label='SMA 20', color='#81A1C1')
            self.ax.plot(df.index, df['sma_50'], label='SMA 50', color='#88C0D0')

            # Graficar RSI si existe
            if 'rsi_14' in df.columns:
                self.ax2 = self.ax.twinx()
                self.ax2.plot(df.index, df['rsi_14'], label='RSI 14', color='#EBCB8B')
                self.ax2.axhline(70, color='#BF616A', linestyle='--')
                self.ax2.axhline(30, color='#A3BE8C', linestyle='--')
                self.ax2.legend(loc='upper right')

            # MACD si existe
            if all(col in df.columns for col in ['macd', 'macd_signal', 'macd_hist']):
                self.ax3 = self.ax.twinx()
                self.ax3.spines['right'].set_position(('outward', 60))
                self.ax3.plot(df.index, df['macd'], label='MACD', color='#D08770')
                self.ax3.plot(df.index, df['macd_signal'], label='MACD Signal', color='#A3BE8C')
                self.ax3.bar(df.index, df['macd_hist'], label='MACD Hist', color='#BF616A')
                self.ax3.legend(loc='lower right')

            self.ax.legend(loc='upper left')
            self.ax.set_title("Indicadores Técnicos")
            self.canvas.draw()
        except Exception as e:
            print(f"Error al actualizar el gráfico de indicadores: {e}")
