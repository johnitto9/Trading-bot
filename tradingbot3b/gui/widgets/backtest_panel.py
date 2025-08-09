import tkinter as tk
from tkinter import ttk, messagebox
from typing import Dict, Any
import threading
from datetime import datetime
import queue
import asyncio

class BacktestPanel(ttk.Frame):
    """Panel para configurar y ejecutar el backtest."""

    def __init__(self, parent: tk.Frame, config: Dict[str, Any], db_manager: Any, logger: Any):
        super().__init__(parent, style='TFrame')
        self.config = config
        self.db_manager = db_manager
        self.logger = logger
        self.running = False
        self.results_queue = queue.Queue()
        self.message_queue = queue.Queue()
        
        self._create_widgets()
        self._start_queue_check()

    def _create_widgets(self):
        """Crea los widgets de la interfaz."""
        # Symbol input
        ttk.Label(self, text="Símbolo:", style='TLabel').grid(column=0, row=0, sticky=tk.W, padx=5, pady=5)
        self.symbol_entry = ttk.Entry(self)
        self.symbol_entry.insert(0, self.config.get('backtest.symbol', 'BTC/USDT'))
        self.symbol_entry.grid(column=1, row=0, padx=5, pady=5)

        # Timeframe input
        ttk.Label(self, text="Timeframe:", style='TLabel').grid(column=0, row=1, sticky=tk.W, padx=5, pady=5)
        self.timeframe_entry = ttk.Entry(self)
        self.timeframe_entry.insert(0, self.config.get('backtest.timeframe', '1h'))
        self.timeframe_entry.grid(column=1, row=1, padx=5, pady=5)

        # Date inputs
        ttk.Label(self, text="Fecha Inicio:", style='TLabel').grid(column=0, row=2, sticky=tk.W, padx=5, pady=5)
        self.start_date_entry = ttk.Entry(self)
        self.start_date_entry.insert(0, self.config.get('backtest.start_date', '2024-01-01'))
        self.start_date_entry.grid(column=1, row=2, padx=5, pady=5)

        ttk.Label(self, text="Fecha Fin:", style='TLabel').grid(column=0, row=3, sticky=tk.W, padx=5, pady=5)
        self.end_date_entry = ttk.Entry(self)
        self.end_date_entry.insert(0, self.config.get('backtest.end_date', '2024-03-01'))
        self.end_date_entry.grid(column=1, row=3, padx=5, pady=5)

        # Progress bar
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(self, variable=self.progress_var, maximum=100)
        self.progress_bar.grid(column=0, row=4, columnspan=2, sticky='ew', padx=5, pady=5)

        # Status label
        self.status_label = ttk.Label(self, text="", style='TLabel')
        self.status_label.grid(column=0, row=5, columnspan=2, sticky='ew', padx=5, pady=5)

        # Control buttons
        button_frame = ttk.Frame(self)
        button_frame.grid(column=0, row=6, columnspan=2, pady=10)
        
        self.start_button = ttk.Button(button_frame, text="Iniciar Backtest", command=self.start_backtest)
        self.start_button.pack(side=tk.LEFT, padx=5)
        
        self.stop_button = ttk.Button(button_frame, text="Detener", command=self.stop_backtest, state='disabled')
        self.stop_button.pack(side=tk.LEFT, padx=5)

        # Results text
        self.results_text = tk.Text(self, height=20, width=80)
        self.results_text.grid(column=0, row=7, columnspan=2, sticky='nsew', padx=5, pady=5)
        
        # Configure grid weights
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(7, weight=1)

    def _start_queue_check(self):
        """Inicia el chequeo periódico de la cola de mensajes."""
        self.after(100, self._check_queues)

    def _check_queues(self):
        """Procesa los mensajes en las colas."""
        try:
            # Procesar cola de mensajes
            while True:
                try:
                    msg_type, msg_data = self.message_queue.get_nowait()
                    if msg_type == 'status':
                        self.status_label.config(text=msg_data)
                    elif msg_type == 'progress':
                        self.progress_var.set(msg_data)
                    elif msg_type == 'enable_buttons':
                        self.start_button.config(state='normal')
                        self.stop_button.config(state='disabled')
                except queue.Empty:
                    break

            # Procesar cola de resultados
            while True:
                try:
                    result = self.results_queue.get_nowait()
                    self._display_results(result)
                except queue.Empty:
                    break
        finally:
            self.after(100, self._check_queues)

    def start_backtest(self):
        """Inicia el backtest en un hilo separado."""
        if self.running:
            return

        # Validar entradas
        try:
            params = {
                'symbol': self.symbol_entry.get().strip(),
                'timeframe': self.timeframe_entry.get().strip(),
                'start_date': self.start_date_entry.get().strip(),
                'end_date': self.end_date_entry.get().strip(),
            }
            datetime.strptime(params['start_date'], '%Y-%m-%d')
            datetime.strptime(params['end_date'], '%Y-%m-%d')
        except ValueError as e:
            messagebox.showerror("Error", f"Formato de fecha inválido: {str(e)}")
            return

        self.running = True
        self.start_button.config(state='disabled')
        self.stop_button.config(state='normal')
        self.results_text.delete('1.0', tk.END)
        self.progress_var.set(0)

        # Crear un nuevo event loop para el hilo de backtest
        def run_backtest_thread():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(self._run_backtest(params))
            finally:
                loop.close()

        thread = threading.Thread(target=run_backtest_thread, daemon=True)
        thread.start()

    async def _run_backtest(self, params: Dict[str, Any]):
        """Ejecuta el backtest de manera asíncrona."""
        try:
            # Configurar callback de progreso
            def progress_callback(progress: float, status: str):
                self.message_queue.put(('progress', progress))
                self.message_queue.put(('status', status))

            # Ejecutar backtest
            from core.backtest.engine import BacktestEngine
            backtest_engine = BacktestEngine(self.config)
            results = await backtest_engine.run_backtest(params, progress_callback=progress_callback)
            
            # Enviar resultados
            self.results_queue.put(results)
            
        except Exception as e:
            self.logger.error(f"Error en backtest: {e}", exc_info=True)
            self.message_queue.put(('status', f"Error: {str(e)}"))
        finally:
            self.running = False
            self.message_queue.put(('enable_buttons', None))

    def stop_backtest(self):
        """Detiene el backtest en ejecución."""
        if self.running:
            self.running = False
            self.status_label.config(text="Deteniendo backtest...")
            self.stop_button.config(state='disabled')

    def _display_results(self, results: Dict[str, Any]):
        """Muestra los resultados del backtest."""
        try:
            self.results_text.delete('1.0', tk.END)
            
            # Mostrar resumen
            self.results_text.insert(tk.END, "=== Resumen del Backtest ===\n\n")
            summary = results.get('summary', {})
            self.results_text.insert(tk.END, f"Balance Inicial: ${summary.get('initial_balance', 0):,.2f}\n")
            self.results_text.insert(tk.END, f"Balance Final: ${summary.get('final_balance', 0):,.2f}\n")
            self.results_text.insert(tk.END, f"Retorno Total: {summary.get('total_return', 0):.2%}\n")
            self.results_text.insert(tk.END, f"Número de Trades: {summary.get('total_trades', 0)}\n")
            self.results_text.insert(tk.END, f"Trades Ganadores: {summary.get('winning_trades', 0)}\n")
            self.results_text.insert(tk.END, f"Trades Perdedores: {summary.get('losing_trades', 0)}\n\n")
            
            if summary.get('total_trades', 0) > 0:
                win_rate = summary.get('winning_trades', 0) / summary.get('total_trades', 1) * 100
                self.results_text.insert(tk.END, f"Win Rate: {win_rate:.2f}%\n")
            
            # Mostrar métricas de riesgo
            self.results_text.insert(tk.END, "\n=== Métricas de Riesgo ===\n\n")
            risk = results.get('risk_metrics', {})
            self.results_text.insert(tk.END, f"Ratio de Sharpe: {risk.get('sharpe_ratio', 0):.2f}\n")
            self.results_text.insert(tk.END, f"Máximo Drawdown: {risk.get('max_drawdown', 0):.2%}\n")
            self.results_text.insert(tk.END, f"Volatilidad: {risk.get('volatility', 0):.2%}\n")
            
            # Mostrar últimos trades
            self.results_text.insert(tk.END, "\n=== Últimos Trades ===\n\n")
            trades = results.get('trades', [])[-10:]  # últimos 10 trades
            for trade in trades:
                self.results_text.insert(tk.END, 
                    f"{trade.get('timestamp', '')}: {trade.get('action', '')} "
                    f"{trade.get('amount', 0)} @ ${trade.get('price', 0):,.2f}\n"
                    f"P&L: ${trade.get('pnl', 0):,.2f}\n\n"
                )

        except Exception as e:
            self.logger.error(f"Error mostrando resultados: {e}")
            self.message_queue.put(('status', f"Error mostrando resultados: {str(e)}"))

    def cleanup(self):
        """Limpia recursos al cerrar."""
        if self.running:
            self.stop_backtest()