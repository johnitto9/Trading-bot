"""
Advanced Analyzer - Provides advanced sentiment analysis capabilities.

This module implements the AdvancedAnalyzer class that combines multiple
sources of information to generate sophisticated trading recommendations.
"""

import logging
from typing import Dict, List, Optional, Any
from datetime import datetime
import json
import openai
from functools import lru_cache
from threading import Lock
import uuid
import pandas as pd
import asyncio

from utils.logger import setup_module_logger, log_method_calls, MetricLogger
from utils.error_handling import AnalysisError

# Import the NewsScraper, HuggingFaceAnalyzer and Patterns for advanced analysis
from core.analysis.sentiment.news_scraper import NewsScraper
from core.analysis.sentiment.hf_analyzer import HuggingFaceAnalyzer
from core.analysis.technical.patterns import Patterns

logger = setup_module_logger('advanced_analyzer')
metrics = MetricLogger('advanced_analyzer')


@log_method_calls
class AdvancedAnalyzer:
    """
    Advanced analyzer that integrates multiple sources of information to generate trading recommendations.

    Main features:
      - analyze_news_content(...)          : Analyzes news articles using GPT.
      - analyze_social_sentiment(...)      : Analyzes sentiment in social networks using GPT.
      - analyze_critical_situation(...)    : Deep analysis combining technical data, advanced sentiment and news.
      - analyze_trade_opportunity(...)     : Evaluates specific trading opportunities.
      - provide_advice(...)                : Provides trading recommendations.
      - analyze_and_select_strategy(...)   : Combines all analyses to recommend strategy, leverage and risk.
      - Integration with Patterns for technical pattern detection.
      - Dynamic strategy selection based on AI.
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
        """
        Args:
            config (Dict): General configuration. Should include 'api.openai.api_key' for GPT
                           and 'analysis.newsapi_key' for news (if required).
        """
        if getattr(self, '_initialized', False):
            return  # Avoid re-initializing if already done

        self.config = config

        # AI config: always use Hyperbolic/DeepSeek R1
        self.hyperbolic_endpoint = os.environ.get("HYPERBOLIC_ENDPOINT", "https://api.hyperbolic.xyz/v1/chat/completions")
        self.hyperbolic_token = os.environ.get("HYPERBOLIC_TOKEN", "YOUR_HYPERBOLIC_TOKEN")
        self.use_news = config.get("use_news", True)
        self.use_social = config.get("use_social", True)
        self.update_interval = config.get("update_interval", 1800)
        self.threshold = config.get("advanced", {}).get("threshold", 0.8)
        self.additional_sources = config.get("advanced", {}).get("additional_sources", ["reddit", "twitter"])

        # Initialize Hyperbolic/DeepSeek R1 if there's an API token
        if self.hyperbolic_token:
            logger.info("Hyperbolic/DeepSeek R1 initialized correctly.")
            metrics.add_metric('hyperbolic_initialization', 'success')
        else:
            logger.warning("Hyperbolic/DeepSeek R1 not configured (no token).")
            metrics.add_metric('hyperbolic_initialization', 'failed')

        # ----------- NewsScraper for obtaining real news (optional) -----------
        self.news_api_key = config.get("analysis", {}).get("newsapi_key", "")
        self.news_scraper = NewsScraper(api_key=self.news_api_key)

        # ----------- HuggingFaceAnalyzer for advanced sentiment analysis -----------
        self.hf_analyzer = HuggingFaceAnalyzer(config=config)

        # ----------- Patterns for technical pattern detection -----------
        self.patterns_detector = Patterns()

        # Strategies will be initialized lazily on first use
        self.strategies = {}
        
        # Defer loading strategies to prevent circular imports
        self._strategies_initialized = False

        self._initialized = True

    def _initialize_strategies(self):
        """Initialize strategies lazily to avoid circular imports."""
        if self._strategies_initialized:
            return
            
        # Import strategies here to avoid circular imports
        from core.analysis.decision.strategies import (
            BaseStrategy,
            TrendStrategy,
            MeanReversionStrategy,
            PatternStrategy,
            RangeTradingStrategy,
            BreakoutStrategy,
            MomentumStrategy
        )
        
        # Initialize strategies
        self.strategies = {
            "TREND_FOLLOWING": TrendStrategy(config=self.config.get('strategies', {}).get('trend', {})),
            "MEAN_REVERSION": MeanReversionStrategy(config=self.config.get('strategies', {}).get('mean_reversion', {})),
            "PATTERN_BASED": PatternStrategy(config=self.config.get('strategies', {}).get('pattern', {})),
            "RANGE_TRADING": RangeTradingStrategy(config=self.config.get('strategies', {}).get('range_trading', {})),
            "BREAKOUT": BreakoutStrategy(config=self.config.get('strategies', {}).get('breakout', {})),
            "MOMENTUM": MomentumStrategy(config=self.config.get('strategies', {}).get('momentum', {}))
        }
        
        self._strategies_initialized = True
        logger.info("Strategies initialized successfully")

    # -------------------------------------------------------------------------
    # NEWS / SOCIAL NETWORKS METHODS
    # -------------------------------------------------------------------------
    @lru_cache(maxsize=1000)
    async def analyze_news_content(self, articles: List[Dict]) -> Dict:
        """
        Analyzes news articles using GPT.

        Expects 'articles' to be a list of dicts with:
        {
          "title": "title",
          "content": "news content"
        }

        Returns a dict with the resulting analysis.
        """
        try:
            if not articles:
                return self._get_empty_news_analysis()

            prompt = self._create_news_analysis_prompt(articles[:self.max_articles])
            logger.debug("Creating prompt for news analysis (DeepSeek R1).")

            payload = {
                "model": "deepseek-ai/DeepSeek-R1",
                "messages": [
                    {"role": "system", "content": "Analyze financial news concisely and objectively. Respond in JSON as described in the prompt."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.3
            }
            headers = {
                "Authorization": f"Bearer {self.hyperbolic_token}",
                "Content-Type": "application/json"
            }
            response = requests.post(self.hyperbolic_endpoint, json=payload, headers=headers, timeout=30)
            response.raise_for_status()
            result_json = response.json()
            content = result_json["choices"][0]["message"]["content"]
            result = self._parse_news_analysis({"choices": [{"message": {"content": content}}]})
            metrics.add_metric('news_analysis_completed', 1)
            logger.debug("News analysis completed successfully.")
            return result

        except Exception as e:
            logger.error(f"Error analyzing news: {e}", exc_info=True)
            return self._get_empty_news_analysis()

    @lru_cache(maxsize=1000)
    async def analyze_social_sentiment(self, tweets: List[Dict]) -> Dict:
        """
        Analyzes sentiment in social networks using GPT. 
        Assumes 'tweets' is a list of dict with {'text': "..."}.

        Returns a dict with the structure expected in the prompt.
        """
        try:
            if not tweets:
                return self._get_empty_social_analysis()

            prompt = self._create_social_analysis_prompt(tweets[:self.max_tweets])
            logger.debug("Creating prompt for social sentiment analysis (GPT).")

            payload = {
                "model": "deepseek-ai/DeepSeek-R1",
                "messages": [
                    {"role": "system", "content": "Analyze social sentiment and market trends. Respond in JSON as described in the prompt."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.3
            }
            headers = {
                "Authorization": f"Bearer {self.hyperbolic_token}",
                "Content-Type": "application/json"
            }
            response = requests.post(self.hyperbolic_endpoint, json=payload, headers=headers, timeout=30)
            response.raise_for_status()
            result_json = response.json()
            content = result_json["choices"][0]["message"]["content"]
            result = self._parse_social_analysis({"choices": [{"message": {"content": content}}]})
            metrics.add_metric('social_analysis_completed', 1)
            logger.debug("Social sentiment analysis completed.")
            return result

        except Exception as e:
            logger.error(f"Error analyzing tweets: {e}", exc_info=True)
            return self._get_empty_social_analysis()

    # -------------------------------------------------------------------------
    # CRITICAL ANALYSIS METHODS (GPT-4 fine-tuned vs normal)
    # -------------------------------------------------------------------------
    async def analyze_critical_situation(self,
                                       df: pd.DataFrame,
                                       technical_signals: Dict,
                                       hf_analysis: Dict,
                                       news_data: Optional[List[str]] = None) -> Dict:
        """
        Deep analysis (critical situation) using fine-tuned GPT-4 if available, or normal GPT.

        Args:
            df (pd.DataFrame): OHLCV DataFrame
            technical_signals (Dict): dict with technical signals
            hf_analysis (Dict): dict with HuggingFace sentiment analysis
            news_data (Optional[List[str]]): list of strings with news headlines, if desired

        Returns:
            Dict: Complete critical situation analysis.
        """
        try:
            logger.info("Starting critical situation analysis (AdvancedAnalyzer).")
            market_context = self._prepare_market_context(df, technical_signals)

            # Detect technical patterns
            patterns = self.patterns_detector.detect_all_patterns(df)

            if self.fine_tuned_model:
                # Using fine-tuned model (e.g. GPT-4)
                gpt_analysis = await self._get_fine_tuned_analysis(
                    market_context,
                    technical_signals,
                    hf_analysis,
                    news_data,
                    patterns
                )
                logger.info("Fine-tuned model analysis completed.")
                metrics.add_metric('fine_tuned_analysis_used', 1)
            else:
                # Normal GPT (3.5-turbo or configured one)
                gpt_analysis = await self._get_gpt_analysis(
                    market_context,
                    technical_signals,
                    hf_analysis,
                    news_data,
                    patterns
                )
                logger.info("Normal GPT analysis completed.")
                metrics.add_metric('gpt_analysis_used', 1)

            # Specific trading opportunity
            trade_opportunity = await self.analyze_trade_opportunity({
                'market_context': market_context,
                'technical_signals': technical_signals,
                'sentiment': hf_analysis,
                'patterns': patterns
            })

            # Final advice
            trading_advice = await self.provide_advice(
                market_context,
                hf_analysis,
                patterns
            )

            # Combine confidence
            confidence = self._calculate_confidence(gpt_analysis, trading_advice)

            logger.info("Critical situation analysis completed successfully.")
            return {
                'timestamp': datetime.now(),
                'market_context': market_context,
                'patterns': patterns,
                'gpt_analysis': gpt_analysis,
                'trade_opportunity': trade_opportunity,
                'trading_advice': trading_advice,
                'confidence': confidence
            }

        except Exception as e:
