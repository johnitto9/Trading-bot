# gui/widgets/config_panel.py

import tkinter as tk
from tkinter import ttk, messagebox
from typing import Dict, Any

class ConfigPanel(ttk.Frame):
    """
    Panel para mostrar y modificar configuraciones del bot.
    """

    def __init__(self, parent: tk.Frame, config: Dict[str, Any], save_config_callback):
        super().__init__(parent, style='TFrame')
        self.config = config
        self.save_config_callback = save_config_callback
        self.configure(style='TFrame')

        ttk.Label(self, text="Balance Inicial Backtest:", style='TLabel').grid(column=0, row=0, sticky=tk.W, padx=5, pady=5)
        self.initial_balance_var = tk.StringVar(value=str(self.config.get('backtest.initial_balance', 10000)))
        ttk.Entry(self, textvariable=self.initial_balance_var).grid(column=1, row=0, padx=5, pady=5)

        ttk.Label(self, text="Comisión Backtest:", style='TLabel').grid(column=0, row=1, sticky=tk.W, padx=5, pady=5)
        self.commission_var = tk.StringVar(value=str(self.config.get('backtest.commission', 0.001)))
        ttk.Entry(self, textvariable=self.commission_var).grid(column=1, row=1, padx=5, pady=5)

        save_button = ttk.Button(self, text="Guardar Config", command=self.save_config)
        save_button.grid(column=0, row=2, columnspan=2, pady=10)

        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=3)

    def save_config(self):
        try:
            initial_balance = float(self.initial_balance_var.get())
            commission = float(self.commission_var.get())

            if initial_balance <= 0:
                raise ValueError("El balance inicial debe ser mayor a 0.")
            if not (0 <= commission <= 1):
                raise ValueError("La comisión debe estar entre 0 y 1.")

            self.config['backtest.initial_balance'] = initial_balance
            self.config['backtest.commission'] = commission

            self.save_config_callback(self.config)
            messagebox.showinfo("Éxito", "Configuración guardada correctamente.")
        except ValueError as e:
            messagebox.showerror("Error", str(e))
