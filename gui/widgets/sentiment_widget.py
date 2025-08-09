# gui/widgets/sentiment_widget.py

import tkinter as tk
from tkinter import ttk
from typing import Any, Dict

class SentimentWidget(ttk.Frame):
    """
    Widget para mostrar el estado de sentimiento del mercado.
    """

    def __init__(self, parent: tk.Frame, config: Dict[str, Any]):
        super().__init__(parent, style='TFrame')
        self.config = config
        self.configure(style='TFrame')

        self.sentiment_label = ttk.Label(self, text="Cargando sentimiento...", style='TLabel')
        self.sentiment_label.pack(padx=10, pady=10)

    def update_sentiment(self, sentiment_data: Dict[str, Any]):
        """
        Actualiza el widget con el sentimiento actual del mercado.
        """
        score = sentiment_data.get('score', 0.0)
        label = sentiment_data.get('label', 'Neutro')
        text = f"Sentimiento: {label} (Score: {score})"
        self.sentiment_label.config(text=text)
