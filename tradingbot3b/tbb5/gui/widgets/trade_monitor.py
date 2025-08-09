# gui/widgets/trade_monitor.py

"""
Widget para monitorizar trades en tiempo real en la GUI del bot de trading.
"""

import tkinter as tk
from tkinter import ttk
from typing import Dict, Any

class TradeMonitor(ttk.Frame):
    """
    Widget para monitorizar trades en tiempo real.
    """

    def __init__(self, master: tk.Frame):
        super().__init__(master)
        self.configure(style='TFrame')

        # Crear Treeview para mostrar los trades
        columns = ('symbol', 'side', 'price', 'amount', 'timestamp', 'profit_loss', 'fees')
        self.tree = ttk.Treeview(self, columns=columns, show='headings', selectmode='browse')

        # Definir encabezados
        for col in columns:
            self.tree.heading(col, text=col.capitalize())
            self.tree.column(col, anchor=tk.CENTER, width=100)

        self.tree.pack(fill=tk.BOTH, expand=True)

        # Scrollbar
        scrollbar = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    def add_trade(self, trade: Dict[str, Any]):
        """
        Añade un nuevo trade al monitor.

        Args:
            trade (Dict[str, Any]): Información del trade.
        """
        try:
            self.tree.insert('', tk.END, values=(
                trade['symbol'],
                trade['side'],
                trade['price'],
                trade['amount'],
                trade['timestamp'].strftime("%Y-%m-%d %H:%M:%S"),
                trade['profit_loss'],
                trade['fees']
            ))
        except Exception as e:
            print(f"Error al añadir trade al monitor: {e}")

    def clear_trades(self):
        """
        Limpia todos los trades del monitor.
        """
        for item in self.tree.get_children():
            self.tree.delete(item)
