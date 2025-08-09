# gui/widgets/news_widget.py

import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, List

class NewsWidget(ttk.Frame):
    """
    Widget para mostrar noticias del mercado.
    """

    def __init__(self, parent: tk.Frame, config: Dict[str, Any]):
        super().__init__(parent, style='TFrame')
        self.config = config
        self.configure(style='TFrame')

        self.news_listbox = tk.Listbox(self, bg='#3B4252', fg='#D8DEE9', font=('Arial', 12))
        self.news_listbox.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

    def update_news(self, news_items: List[Dict[str, Any]]):
        """
        Actualiza la lista de noticias con titulares nuevos.
        """
        self.news_listbox.delete(0, tk.END)
        if not news_items:
            self.news_listbox.insert(tk.END, "No hay noticias disponibles en este momento.")
            return

        for item in news_items:
            title = item.get('title', 'Sin título')
            source = item.get('source', 'Desconocido')
            time = item.get('time', '')
            self.news_listbox.insert(tk.END, f"{time} - {source}: {title}")
