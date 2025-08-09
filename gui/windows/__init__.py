# gui/windows/__init__.py

"""
Subpaquete de ventanas de la interfaz gráfica de usuario (GUI) para el bot de trading.
Incluye la ventana principal y la ventana de configuración.
"""

from gui.windows.main_window import TradingBotGUI
from gui.windows.settings_window import SettingsWindow

__all__ = ['MainWindow', 'SettingsWindow']
