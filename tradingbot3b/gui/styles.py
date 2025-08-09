# gui/styles.py

"""
Definición de estilos y temas para la GUI del bot de trading.
"""

import tkinter as tk
from tkinter import ttk

def setup_styles():
    """
    Configura los estilos personalizados para la GUI.
    """
    style = ttk.Style()
    style.theme_use('clam')  # Puedes cambiar a 'default', 'vista', 'xpnative', etc.

    # Configuración de colores
    style.configure('TFrame', background='#2E3440')
    style.configure('TLabel', background='#2E3440', foreground='#D8DEE9', font=('Arial', 12))
    style.configure('TButton', background='#4C566A', foreground='#D8DEE9', font=('Arial', 12))
    style.configure('TEntry', fieldbackground='#3B4252', foreground='#D8DEE9', font=('Arial', 12))

    # Configuración de estilos para Treeview
    style.configure("Treeview",
                    background="#3B4252",
                    foreground="#D8DEE9",
                    fieldbackground="#3B4252",
                    font=('Arial', 12))
    style.configure("Treeview.Heading",
                    background="#434C5E",
                    foreground="#ECEFF4",
                    font=('Arial', 12, 'bold'))
    style.map("Treeview",
              background=[('selected', '#81A1C1')],
              foreground=[('selected', '#2E3440')])

    # Configuración de estilos para Combobox
    style.configure('TCombobox',
                    fieldbackground='#3B4252',
                    foreground='#D8DEE9',
                    font=('Arial', 12))

    # Estilos adicionales
    # Asegúrate de usar 'TLabelframe' en lugar de 'TLabelFrame'
    style.configure('TLabelframe', background='#2E3440', foreground='#D8DEE9', font=('Arial', 12, 'bold'))
    style.configure('TLabelframe.Label', background='#2E3440', foreground='#D8DEE9', font=('Arial', 12, 'bold'))
    
    style.configure('TNotebook.Tab', background='#3B4252', foreground='#ECEFF4', font=('Arial', 12))
    style.map('TNotebook.Tab', background=[('selected', '#81A1C1')])

def apply_styles(root: tk.Tk):
    """
    Aplica los estilos configurados al root de Tkinter.

    Args:
        root (tk.Tk): La ventana raíz de Tkinter.
    """
    setup_styles()
    # Puedes realizar más configuraciones si es necesario
