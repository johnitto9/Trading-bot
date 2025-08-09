# gui/__init__.py

"""
Paquete de interfaz gráfica de usuario (GUI) para el bot de trading.
Incluye inicializaciones específicas para asegurar la correcta integración con el bot.
"""

import tkinter as tk
from typing import Dict, Any

from gui.styles import apply_styles
from gui.windows.main_window import TradingBotGUI

def initialize_gui(config: Dict[str, Any]) -> TradingBotGUI:
    """
    Inicializa y retorna la ventana principal de la GUI.

    Args:
        config (Dict[str, Any]): Configuración del bot de trading.

    Returns:
        MainWindow: Instancia de la ventana principal.
    """
    root = tk.Tk()
    root.withdraw()  # Ocultar la ventana principal hasta que esté completamente configurada
    apply_styles(root)
    main_window = TradingBotGUI(root, config)
    return main_window
