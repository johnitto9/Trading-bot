# core/analysis/sentiment/hf_analyzer.py

"""
Mock version of HuggingFaceAnalyzer to avoid external dependencies
"""

import logging
from typing import Dict, List, Optional
import pandas as pd
from datetime import datetime
from threading import Lock

# Set up logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('hf_analyzer')


class HuggingFaceAnalyzer:
    """
    Mock version of HuggingFaceAnalyzer to avoid torch/transformers dependencies.
    """

    _instance = None
    _lock = Lock()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self, config: Dict):
        if getattr(self, '_initialized', False):
            return

        self.config = config
        self.finbert_model_name = config.get('sentiment.hf_model_name', "ProsusAI/finbert")
        logger.info(f"Mock HuggingFaceAnalyzer initialized (no actual model loaded)")
        self._initialized = True

    def analyze_sentiment(self, text: str) -> Dict:
        """
        Mock analysis - returns neutral sentiment
        """
        logger.debug(f"Mock sentiment analysis for text: '{text[:30]}...'")
        return {"label": "Neutral", "score": 0.5}

    def analyze_sentiments_batch(self, texts: List[str]) -> List[Dict]:
        """
        Mock batch analysis - returns neutral sentiment for all texts
        """
        logger.debug(f"Mock batch sentiment analysis for {len(texts)} texts")
        return [{"label": "Neutral", "score": 0.5} for _ in texts]

    async def analyze_market_state(self, 
                                   df: pd.DataFrame,  
                                   news_data: Optional[List[str]] = None) -> Dict:
        """
        Mock market state analysis
        """
        logger.info("Mock market state analysis")
        return {
            'timestamp': datetime.now(),
            'market_sentiment': 0.0,
            'technical_forecast': None,
            'confidence': 0.5,
            'sentiment_details': [],
            'sentiment_price_correlation': 0.0
        }

    def cleanup(self):
        """
        Mock cleanup
        """
        logger.info("Mock cleanup - no resources to release")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cleanup()