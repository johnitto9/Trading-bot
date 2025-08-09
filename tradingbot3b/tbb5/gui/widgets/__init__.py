# gui/widgets/__init__.py

"""
Subpaquete de widgets personalizados para la interfaz gráfica de usuario (GUI) del bot de trading.
Incluye monitor de trades y panel de órdenes.
"""

from gui.widgets.trade_monitor import TradeMonitor
from gui.widgets.order_panel import OrderPanel

__all__ = ['TradeMonitor', 'OrderPanel']
