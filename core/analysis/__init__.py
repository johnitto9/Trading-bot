"""
Módulo core.analysis: Funcionalidades de análisis técnico y de sentimiento para el bot de trading.
"""

from .technical.indicators import Indicators
from .technical.patterns import Patterns
# Temporary bypass for AdvancedAnalyzer due to syntax issue
try:
    from .sentiment.advanced_analyzer import AdvancedAnalyzer
except (SyntaxError, ImportError) as e:
    print(f"Warning: AdvancedAnalyzer not available: {e}")
    AdvancedAnalyzer = None
from .sentiment.basic_analyzer import BasicSentimentAnalyzer
from .sentiment.hf_analyzer import HuggingFaceAnalyzer
from .market_data import MarketDataManager
from .decision.engine import DecisionEngine
from .exceptions import (
    AnalysisError,
    MarketDataError,
    DecisionEngineError,
    ValidationError,
    DataProcessingError
)

__all__ = [
    # Technical Analysis
    "Indicators",
    "Patterns",

    # Sentiment Analysis
    "BasicSentimentAnalyzer",
    "HuggingFaceAnalyzer",
    "AdvancedAnalyzer",

    # Market Data
    "MarketDataManager",

    # Decision Engine
    "DecisionEngine",

    # Exceptions
    "AnalysisError",
    "MarketDataError",
    "DecisionEngineError",
    "ValidationError",
    "DataProcessingError"
]
