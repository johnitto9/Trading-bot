# gui/windows/settings_window.py

"""
Definición de la ventana de configuración de la GUI para el bot de trading.
"""

import tkinter as tk
from tkinter import ttk, messagebox
from typing import Dict, Any
from datetime import datetime  # Importación añadida
from utils.error_handling import BacktestError
import threading

class SettingsWindow(tk.Toplevel):
    """
    Ventana de configuración para ajustar parámetros del backtest y del bot.
    """

    def __init__(self, master: tk.Tk, config: Dict[str, Any]):
        super().__init__(master)
        self.title("Configuración")
        self.geometry("500x700")  # Aumentado para acomodar más widgets
        self.config = config
        self.master = master

        self.configure(bg='#2E3440')

        # Crear componentes de configuración
        self.create_widgets()

    def create_widgets(self):
        """
        Crea y posiciona los widgets de configuración de backtest.
        """
        # Frame principal
        main_frame = ttk.Frame(self, padding="10 10 10 10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # --- Configuración de Backtest ---
        ttk.Label(main_frame, text="Configuración de Backtest", font=('Arial', 14, 'bold')).grid(column=0, row=0, columnspan=2, pady=10)

        # Configuración de Balance Inicial
        ttk.Label(main_frame, text="Balance Inicial (USDT):").grid(column=0, row=1, sticky=tk.W, pady=5, padx=5)
        self.initial_balance_var = tk.StringVar(value=str(self.config.get('backtest.initial_balance', 10000)))
        initial_balance_entry = ttk.Entry(main_frame, textvariable=self.initial_balance_var)
        initial_balance_entry.grid(column=1, row=1, pady=5, padx=5, sticky=tk.EW)

        # Configuración de Comisión
        ttk.Label(main_frame, text="Comisión (%):").grid(column=0, row=2, sticky=tk.W, pady=5, padx=5)
        self.commission_var = tk.StringVar(value=str(self.config.get('backtest.commission', 0.001)))
        commission_entry = ttk.Entry(main_frame, textvariable=self.commission_var)
        commission_entry.grid(column=1, row=2, pady=5, padx=5, sticky=tk.EW)

        # Configuración de Deslizamiento
        ttk.Label(main_frame, text="Deslizamiento (%):").grid(column=0, row=3, sticky=tk.W, pady=5, padx=5)
        self.slippage_var = tk.StringVar(value=str(self.config.get('backtest.slippage', 0.0005)))
        slippage_entry = ttk.Entry(main_frame, textvariable=self.slippage_var)
        slippage_entry.grid(column=1, row=3, pady=5, padx=5, sticky=tk.EW)

        # Configuración de Tamaño de Chunk
        ttk.Label(main_frame, text="Tamaño de Chunk:").grid(column=0, row=4, sticky=tk.W, pady=5, padx=5)
        self.chunk_size_var = tk.StringVar(value=str(self.config.get('backtest.chunk_size', 100)))
        chunk_size_entry = ttk.Entry(main_frame, textvariable=self.chunk_size_var)
        chunk_size_entry.grid(column=1, row=4, pady=5, padx=5, sticky=tk.EW)

        # Configuración de Posiciones Máximas
        ttk.Label(main_frame, text="Posiciones Máximas:").grid(column=0, row=5, sticky=tk.W, pady=5, padx=5)
        self.max_positions_var = tk.StringVar(value=str(self.config.get('backtest.max_positions', 3)))
        max_positions_entry = ttk.Entry(main_frame, textvariable=self.max_positions_var)
        max_positions_entry.grid(column=1, row=5, pady=5, padx=5, sticky=tk.EW)

        # --- Configuración del Exchange ---
        ttk.Label(main_frame, text="Configuración del Exchange", font=('Arial', 14, 'bold')).grid(column=0, row=6, columnspan=2, pady=10)

        # Configuración del Exchange API Key
        ttk.Label(main_frame, text="Exchange API Key:").grid(column=0, row=7, sticky=tk.W, pady=5, padx=5)
        self.api_key_var = tk.StringVar(value=str(self.config.get('exchange.api_key', '')))
        api_key_entry = ttk.Entry(main_frame, textvariable=self.api_key_var)
        api_key_entry.grid(column=1, row=7, pady=5, padx=5, sticky=tk.EW)

        # Configuración del Exchange Secret Key
        ttk.Label(main_frame, text="Exchange Secret Key:").grid(column=0, row=8, sticky=tk.W, pady=5, padx=5)
        self.secret_key_var = tk.StringVar(value=str(self.config.get('exchange.secret_key', '')))
        secret_key_entry = ttk.Entry(main_frame, textvariable=self.secret_key_var, show='*')
        secret_key_entry.grid(column=1, row=8, pady=5, padx=5, sticky=tk.EW)

        # --- Configuración de Indicadores Técnicos ---
        ttk.Label(main_frame, text="Configuración de Indicadores Técnicos", font=('Arial', 14, 'bold')).grid(column=0, row=9, columnspan=2, pady=10)

        # Configuración de SMA Periodos
        ttk.Label(main_frame, text="Periodos SMA (separados por comas):").grid(column=0, row=10, sticky=tk.W, pady=5, padx=5)
        self.sma_periods_var = tk.StringVar(value="20,50")
        sma_periods_entry = ttk.Entry(main_frame, textvariable=self.sma_periods_var)
        sma_periods_entry.grid(column=1, row=10, pady=5, padx=5, sticky=tk.EW)

        # Configuración de RSI Periodo
        ttk.Label(main_frame, text="Periodo RSI:").grid(column=0, row=11, sticky=tk.W, pady=5, padx=5)
        self.rsi_period_var = tk.StringVar(value="14")
        rsi_period_entry = ttk.Entry(main_frame, textvariable=self.rsi_period_var)
        rsi_period_entry.grid(column=1, row=11, pady=5, padx=5, sticky=tk.EW)

        # Configuración de MACD Fast Span
        ttk.Label(main_frame, text="MACD Fast Span:").grid(column=0, row=12, sticky=tk.W, pady=5, padx=5)
        self.macd_fast_var = tk.StringVar(value="12")
        macd_fast_entry = ttk.Entry(main_frame, textvariable=self.macd_fast_var)
        macd_fast_entry.grid(column=1, row=12, pady=5, padx=5, sticky=tk.EW)

        # Configuración de MACD Slow Span
        ttk.Label(main_frame, text="MACD Slow Span:").grid(column=0, row=13, sticky=tk.W, pady=5, padx=5)
        self.macd_slow_var = tk.StringVar(value="26")
        macd_slow_entry = ttk.Entry(main_frame, textvariable=self.macd_slow_var)
        macd_slow_entry.grid(column=1, row=13, pady=5, padx=5, sticky=tk.EW)

        # Configuración de MACD Signal Span
        ttk.Label(main_frame, text="MACD Signal Span:").grid(column=0, row=14, sticky=tk.W, pady=5, padx=5)
        self.macd_signal_var = tk.StringVar(value="9")
        macd_signal_entry = ttk.Entry(main_frame, textvariable=self.macd_signal_var)
        macd_signal_entry.grid(column=1, row=14, pady=5, padx=5, sticky=tk.EW)

        # Botón para guardar configuraciones
        save_button = ttk.Button(main_frame, text="Guardar Configuraciones", command=self.save_settings)
        save_button.grid(column=0, row=15, columnspan=2, pady=20)

        # --- Sección de Backtest dentro de esta ventana (opcional) ---
        self.backtest_frame = ttk.LabelFrame(main_frame, text="Backtest", style='TLabelframe')
        self.backtest_frame.grid(column=0, row=16, columnspan=2, sticky=tk.EW, pady=10)

        ttk.Label(self.backtest_frame, text="Símbolo:").grid(column=0, row=0, sticky=tk.W, padx=5, pady=5)
        self.bt_symbol_var = tk.StringVar(value=self.config.get('backtest.symbol', 'BTC/USDT'))
        ttk.Entry(self.backtest_frame, textvariable=self.bt_symbol_var).grid(column=1, row=0, padx=5, pady=5)

        ttk.Label(self.backtest_frame, text="Timeframe:").grid(column=0, row=1, sticky=tk.W, padx=5, pady=5)
        self.bt_timeframe_var = tk.StringVar(value=self.config.get('backtest.timeframe', '1h'))
        ttk.Entry(self.backtest_frame, textvariable=self.bt_timeframe_var).grid(column=1, row=1, padx=5, pady=5)

        ttk.Label(self.backtest_frame, text="Start Date (YYYY-MM-DD):").grid(column=0, row=2, sticky=tk.W, padx=5, pady=5)
        self.bt_start_var = tk.StringVar(value=self.config.get('backtest.start_date', '2024-01-01'))
        ttk.Entry(self.backtest_frame, textvariable=self.bt_start_var).grid(column=1, row=2, padx=5, pady=5)

        ttk.Label(self.backtest_frame, text="End Date (YYYY-MM-DD):").grid(column=0, row=3, sticky=tk.W, padx=5, pady=5)
        self.bt_end_var = tk.StringVar(value=self.config.get('backtest.end_date', '2024-03-01'))
        ttk.Entry(self.backtest_frame, textvariable=self.bt_end_var).grid(column=1, row=3, padx=5, pady=5)

        run_button = ttk.Button(self.backtest_frame, text="Ejecutar Backtest", command=self.run_backtest_thread)
        run_button.grid(column=0, row=4, columnspan=2, pady=10)

        self.bt_results_text = tk.Text(self.backtest_frame, height=10, width=60, bg='#3B4252', fg='#D8DEE9', borderwidth=0, state=tk.NORMAL)
        self.bt_results_text.grid(column=0, row=5, columnspan=2, pady=5, padx=5, sticky=tk.EW)

        for i in range(18):
            main_frame.rowconfigure(i, weight=0)
        main_frame.columnconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=3)

    def save_settings(self):
        """
        Guarda las configuraciones ingresadas por el usuario.
        """
        try:
            # Validar y guardar Balance Inicial
            initial_balance = float(self.initial_balance_var.get())
            if initial_balance <= 0:
                raise BacktestError("El balance inicial debe ser mayor que cero.")
            self.config['backtest.initial_balance'] = initial_balance

            # Validar y guardar Comisión
            commission = float(self.commission_var.get())
            if not (0 <= commission <= 1):
                raise BacktestError("La comisión debe estar entre 0 y 1.")
            self.config['backtest.commission'] = commission

            # Validar y guardar Deslizamiento
            slippage = float(self.slippage_var.get())
            if not (0 <= slippage <= 1):
                raise BacktestError("El deslizamiento debe estar entre 0 y 1.")
            self.config['backtest.slippage'] = slippage

            # Validar y guardar Tamaño de Chunk
            chunk_size = int(self.chunk_size_var.get())
            if chunk_size <= 0:
                raise BacktestError("El tamaño de chunk debe ser un entero positivo.")
            self.config['backtest.chunk_size'] = chunk_size

            # Validar y guardar Posiciones Máximas
            max_positions = int(self.max_positions_var.get())
            if max_positions <= 0:
                raise BacktestError("Las posiciones máximas deben ser un entero positivo.")
            self.config['backtest.max_positions'] = max_positions

            # Guardar Exchange API Key y Secret Key
            api_key = self.api_key_var.get().strip()
            secret_key = self.secret_key_var.get().strip()
            if not api_key or not secret_key:
                raise BacktestError("Las claves de API y Secret Key no pueden estar vacías.")
            self.config['exchange.api_key'] = api_key
            self.config['exchange.secret_key'] = secret_key

            self.display_message("Configuraciones guardadas exitosamente.", success=True)
            self.after(2000, self.destroy)  # Cerrar la ventana después de 2 segundos

        except ValueError as ve:
            self.display_message(f"Error de validación: {ve}", success=False)
        except BacktestError as be:
            self.display_message(f"Error: {be}", success=False)

    def run_backtest_thread(self):
        """Ejecuta el backtest en un hilo separado, evitamos asyncio.run()."""
        t = threading.Thread(target=self.execute_backtest_sync)
        t.daemon = True
        t.start()

    def execute_backtest_sync(self):
        """
        Ejecuta el backtest de forma simulada y muestra resultados.
        """
        self.bt_results_text.config(state=tk.NORMAL)
        self.bt_results_text.delete('1.0', tk.END)
        self.bt_results_text.insert(tk.END, "Iniciando backtest...\n")
        self.bt_results_text.config(state=tk.DISABLED)

        # Simulación de backtest
        try:
            symbol = self.bt_symbol_var.get()
            timeframe = self.bt_timeframe_var.get()
            start_date = self.bt_start_var.get()
            end_date = self.bt_end_var.get()

            # Simulamos resultados
            results = {
                'summary': {
                    'initial_balance': 10000,
                    'final_balance': 11000,
                    'total_trades': 50
                },
                'trades': [
                    {'timestamp': '2024-01-10 10:00:00', 'action': 'BUY', 'price': 100, 'amount': 1},
                    {'timestamp': '2024-01-10 11:00:00', 'action': 'SELL', 'price': 110, 'amount': 1}
                ],
                'metrics': {'sharpe_ratio': 1.5, 'max_drawdown': 0.1}
            }

            self.bt_results_text.config(state=tk.NORMAL)
            self.bt_results_text.delete('1.0', tk.END)
            self.bt_results_text.insert(tk.END, f"Backtest completado.\nResultados:\n{results}\n")
            self.bt_results_text.config(state=tk.DISABLED)

        except Exception as e:
            self.bt_results_text.config(state=tk.NORMAL)
            self.bt_results_text.insert(tk.END, f"Error al ejecutar el backtest: {e}\n")
            self.bt_results_text.config(state=tk.DISABLED)

    def _validate_inputs(self) -> bool:
        """
        Valida los inputs de configuración antes de guardar.

        Returns:
            bool: True si todos los inputs son válidos, False de lo contrario.
        """
        try:
            # Validar Balance Inicial
            initial_balance = float(self.initial_balance_var.get())
            if initial_balance <= 0:
                return False

            # Validar Comisión
            commission = float(self.commission_var.get())
            if not (0 <= commission <= 1):
                return False

            # Validar Deslizamiento
            slippage = float(self.slippage_var.get())
            if not (0 <= slippage <= 1):
                return False

            # Validar Tamaño de Chunk
            chunk_size = int(self.chunk_size_var.get())
            if chunk_size <= 0:
                return False

            # Validar Posiciones Máximas
            max_positions = int(self.max_positions_var.get())
            if max_positions <= 0:
                return False

            # Validar Exchange API Key y Secret Key
            api_key = self.api_key_var.get().strip()
            secret_key = self.secret_key_var.get().strip()
            if not api_key or not secret_key:
                return False

            # Validar SMA Periodos
            sma_periods_input = self.sma_periods_var.get()
            sma_periods = [int(period.strip()) for period in sma_periods_input.split(',') if period.strip().isdigit()]
            if not sma_periods:
                return False

            # Validar RSI Periodo
            rsi_period = int(self.rsi_period_var.get())
            if rsi_period <= 0:
                return False

            # Validar MACD Fast Span
            macd_fast = int(self.macd_fast_var.get())
            if macd_fast <= 0:
                return False

            # Validar MACD Slow Span
            macd_slow = int(self.macd_slow_var.get())
            if macd_slow <= 0:
                return False

            # Validar MACD Signal Span
            macd_signal = int(self.macd_signal_var.get())
            if macd_signal <= 0:
                return False

            return True
        except:
            return False

    def _display_results(self, results: Dict[str, Any]):
        """
        Muestra los resultados del backtest en la GUI.
        """
        summary = results.get('summary', {})
        trades = results.get('trades', [])
        equity_curve = results.get('equity_curve', [])

        display_text = f"Balance Inicial: {summary.get('initial_balance', 0)}\n"
        display_text += f"Balance Final: {summary.get('final_balance', 0)}\n"
        display_text += f"Total de Trades: {summary.get('total_trades', 0)}\n\n"
        display_text += "Trades:\n"
        for trade in trades:
            display_text += f"{trade['timestamp']}: {trade['action']} {trade['amount']} @ {trade['price']}\n"
        display_text += "\nEquity Curve:\n"
        for entry in equity_curve:
            display_text += f"{entry['timestamp']}: {entry['balance']}\n"

        self.bt_results_text.config(state=tk.NORMAL)
        self.bt_results_text.delete('1.0', tk.END)
        self.bt_results_text.insert(tk.END, display_text)
        self.bt_results_text.config(state=tk.DISABLED)

    def _display_error(self, error_message: str):
        """
        Muestra un mensaje de error en la GUI.
        """
        pass  # Ya no se usa en esta versión simplificada

    def display_message(self, message: str, success: bool = True):
        """
        Muestra un mensaje de éxito o error en la GUI.

        Args:
            message (str): Mensaje a mostrar.
            success (bool): Indica si el mensaje es de éxito o error.
        """
        if success:
            messagebox.showinfo("Información", message)
        else:
            messagebox.showerror("Error", message)
