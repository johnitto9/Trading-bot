# gui/widgets/order_panel.py

"""
Panel para gestionar órdenes directamente desde la GUI del bot de trading.
Incorpora la visualización de órdenes ejecutadas (antes en order_execution_panel).
"""

import tkinter as tk
from tkinter import ttk, messagebox
from typing import Dict, Any, List

class OrderPanel(ttk.Frame):
    """
    Panel para gestionar y mostrar órdenes desde la GUI.
    Incluye:
    - Crear nuevas órdenes manualmente.
    - Mostrar y cancelar órdenes existentes (pendientes).
    - Mostrar órdenes ejecutadas por el bot.
    """

    def __init__(self, master: tk.Frame, config: Dict[str, Any]):
        super().__init__(master)
        self.configure(style='TFrame')
        self.config = config

        self.create_widgets()

    def create_widgets(self):
        """
        Crea y posiciona los widgets de gestión de órdenes.
        """
        # Frame para crear nueva orden
        new_order_frame = ttk.LabelFrame(self, text="Crear Nueva Orden", style='TLabelframe')
        new_order_frame.pack(fill=tk.X, expand=False, padx=5, pady=5)

        # Símbolo
        ttk.Label(new_order_frame, text="Símbolo:").grid(column=0, row=0, sticky=tk.W, pady=5, padx=5)
        self.symbol_var = tk.StringVar()
        symbol_entry = ttk.Entry(new_order_frame, textvariable=self.symbol_var)
        symbol_entry.grid(column=1, row=0, pady=5, padx=5)

        # Tipo de Orden
        ttk.Label(new_order_frame, text="Tipo de Orden:").grid(column=0, row=1, sticky=tk.W, pady=5, padx=5)
        self.order_type_var = tk.StringVar(value="BUY")
        order_type_combobox = ttk.Combobox(new_order_frame, textvariable=self.order_type_var, values=["BUY", "SELL"], state="readonly")
        order_type_combobox.grid(column=1, row=1, pady=5, padx=5)

        # Precio
        ttk.Label(new_order_frame, text="Precio:").grid(column=0, row=2, sticky=tk.W, pady=5, padx=5)
        self.price_var = tk.StringVar()
        price_entry = ttk.Entry(new_order_frame, textvariable=self.price_var)
        price_entry.grid(column=1, row=2, pady=5, padx=5)

        # Cantidad
        ttk.Label(new_order_frame, text="Cantidad:").grid(column=0, row=3, sticky=tk.W, pady=5, padx=5)
        self.amount_var = tk.StringVar()
        amount_entry = ttk.Entry(new_order_frame, textvariable=self.amount_var)
        amount_entry.grid(column=1, row=3, pady=5, padx=5)

        # Botón para crear orden
        create_order_button = ttk.Button(new_order_frame, text="Crear Orden", command=self.create_order)
        create_order_button.grid(column=0, row=4, columnspan=2, pady=10)

        # Separador
        separator = ttk.Separator(self, orient='horizontal')
        separator.pack(fill=tk.X, padx=5, pady=10)

        # Notebook para Órdenes Pendientes y Ejecutadas
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Frame Órdenes Pendientes
        pending_frame = ttk.Frame(self.notebook, style='TFrame')
        self.notebook.add(pending_frame, text="Órdenes Pendientes")

        # Treeview para órdenes pendientes
        columns = ('order_id', 'symbol', 'type', 'price', 'amount', 'status')
        self.pending_tree = ttk.Treeview(pending_frame, columns=columns, show='headings', selectmode='browse')

        for col in columns:
            self.pending_tree.heading(col, text=col.capitalize())
            self.pending_tree.column(col, anchor=tk.CENTER, width=100)

        self.pending_tree.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Scrollbar para pendientes
        scrollbar_pending = ttk.Scrollbar(pending_frame, orient=tk.VERTICAL, command=self.pending_tree.yview)
        self.pending_tree.configure(yscroll=scrollbar_pending.set)
        scrollbar_pending.pack(side=tk.RIGHT, fill=tk.Y)

        # Botón para cancelar orden pendiente
        cancel_order_button = ttk.Button(pending_frame, text="Cancelar Orden", command=self.cancel_order)
        cancel_order_button.pack(pady=5)

        # Frame Órdenes Ejecutadas
        executed_frame = ttk.Frame(self.notebook, style='TFrame')
        self.notebook.add(executed_frame, text="Órdenes Ejecutadas")

        executed_columns = ('order_id', 'symbol', 'action', 'price', 'amount', 'status', 'timestamp')
        self.executed_tree = ttk.Treeview(executed_frame, columns=executed_columns, show='headings')

        for col in executed_columns:
            self.executed_tree.heading(col, text=col.capitalize())
            self.executed_tree.column(col, anchor=tk.CENTER, width=100)

        self.executed_tree.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        scrollbar_executed = ttk.Scrollbar(executed_frame, orient=tk.VERTICAL, command=self.executed_tree.yview)
        self.executed_tree.configure(yscroll=scrollbar_executed.set)
        scrollbar_executed.pack(side=tk.RIGHT, fill=tk.Y)

    def create_order(self):
        """
        Crea una nueva orden con los datos ingresados por el usuario.
        """
        symbol = self.symbol_var.get().strip()
        order_type = self.order_type_var.get()
        price = self.price_var.get().strip()
        amount = self.amount_var.get().strip()

        # Validar entradas
        if not symbol:
            messagebox.showerror("Error", "El símbolo no puede estar vacío.")
            return
        try:
            price = float(price)
            amount = float(amount)
            if price <= 0 or amount <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Error", "Precio y Cantidad deben ser números positivos.")
            return

        # Simular creación de orden
        order_id = "ORD" + str(len(self.pending_tree.get_children()) + 1).zfill(4)
        status = "PENDING"

        # Insertar en el Treeview de órdenes pendientes
        self.pending_tree.insert('', tk.END, values=(
            order_id,
            symbol,
            order_type,
            price,
            amount,
            status
        ))

        # Limpiar entradas
        self.symbol_var.set('')
        self.price_var.set('')
        self.amount_var.set('')

        messagebox.showinfo("Éxito", f"Orden {order_id} creada exitosamente.")

    def cancel_order(self):
        """
        Cancela la orden seleccionada en el Treeview de órdenes pendientes.
        """
        selected_item = self.pending_tree.selection()
        if not selected_item:
            messagebox.showerror("Error", "No se ha seleccionado ninguna orden para cancelar.")
            return

        order_id = self.pending_tree.item(selected_item)['values'][0]
        status = self.pending_tree.item(selected_item)['values'][5]

        if status == "CANCELLED":
            messagebox.showinfo("Información", f"La orden {order_id} ya está cancelada.")
            return

        # Actualizar estado de la orden
        self.pending_tree.set(selected_item, 'status', 'CANCELLED')
        messagebox.showinfo("Éxito", f"Orden {order_id} cancelada exitosamente.")

    def update_executed_orders(self, orders: List[Dict]):
        """
        Actualiza la lista de órdenes ejecutadas.
        Cada orden es un dict con: order_id, symbol, action, price, amount, status, timestamp.
        """
        for i in self.executed_tree.get_children():
            self.executed_tree.delete(i)

        for o in orders:
            self.executed_tree.insert('', tk.END, values=(
                o.get('order_id'),
                o.get('symbol'),
                o.get('action'),
                o.get('price'),
                o.get('amount'),
                o.get('status'),
                o.get('timestamp')
            ))
