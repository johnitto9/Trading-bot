# core/analysis/sentiment/__init__.py

"""
Módulo core.analysis.sentiment: Análisis de sentimiento para el bot de trading.
"""

from .basic_analyzer import BasicSentimentAnalyzer
from .hf_analyzer import HuggingFaceAnalyzer
# Importación condicional para evitar errores de sintaxis
try:
    from .advanced_analyzer import AdvancedAnalyzer
except (SyntaxError, ImportError) as e:
    print(f"Warning: Could not import AdvancedAnalyzer in sentiment module: {e}")
    AdvancedAnalyzer = None

__all__ = [
    "BasicSentimentAnalyzer",
    "HuggingFaceAnalyzer",
    "AdvancedAnalyzer"
]