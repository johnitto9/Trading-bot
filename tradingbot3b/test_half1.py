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
            logger.error(f"Error in critical analysis: {e}", exc_info=True)
            return self._get_safe_default()

    @lru_cache(maxsize=1000)
    async def analyze_trade_opportunity(self, trade_data: Dict) -> Optional[Dict]:
        """
        Analyzes specific trading opportunities (risk/reward).

        Args:
            trade_data (Dict): Combined market data, technical signals, sentiment and patterns.

        Returns:
            Optional[Dict]: Trading opportunity analysis.
            )
            is_valid = strategy.validate_signals(signals)
            if is_valid:
                recommendation.update(signals)
                recommendation['selected_strategy'] = selected_strategy_name
                logger.debug(f"Strategy {selected_strategy_name} applied with signals: {signals}")
    @lru_cache(maxsize=1000)
    async def provide_advice(self, market_data: Dict, sentiment_analysis: Dict, patterns: Dict) -> Optional[Dict]:
        """
        Provides trading recommendations (e.g. BUY/SELL/HOLD, leverage, etc.).

        Args:
            market_data (Dict): Market context.
            sentiment_analysis (Dict): Sentiment analysis.
            patterns (Dict): Detected technical patterns.

        Returns:
            Optional[Dict]: Trading recommendations.
        """
        try:
            prompt = self._create_advice_prompt(market_data, sentiment_analysis, patterns)
            logger.debug("Creating prompt for trading recommendations (GPT).")

            response = await openai.ChatCompletion.acreate(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "Provide concise, data-based trading recommendations."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.3,
                max_tokens=self.max_tokens
            )

            result = self._parse_advice_response(response)
            metrics.add_metric('trading_advice_completed', 1)
            logger.debug("Trading recommendation completed.")
            return result

        except Exception as e:
            logger.error(f"Error generating trading recommendation: {e}", exc_info=True)
            return None

    # -------------------------------------------------------------------------
    # ADVANCED STRATEGY METHODS
    # -------------------------------------------------------------------------
    async def analyze_and_select_strategy(self,
                                        df: pd.DataFrame,
                                        technical_signals: Dict,
                                        basic_sentiment: Dict,
                                        hf_sentiment: Dict,
                                        news_data: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Combines multiple analyses to recommend trading strategy, leverage and risk level.

        Args:
            df (pd.DataFrame): DataFrame with OHLCV data.
            technical_signals (Dict): Technical market signals.
            basic_sentiment (Dict): Basic sentiment analysis (BasicSentimentAnalyzer).
            hf_sentiment (Dict): Advanced sentiment analysis (HuggingFaceAnalyzer).
            news_data (Optional[List[str]]): Optional list of news texts.

        Returns:
            Dict[str, Any]: Recommendations for strategy, leverage and risk level.
        """
        try:
            # Make sure strategies are initialized
            self._initialize_strategies()
            
            logger.info("Starting advanced strategy analysis and selection.")

            # Combine sentiment analysis
            combined_sentiment = self._combine_sentiments(basic_sentiment, hf_sentiment)
            logger.debug(f"Combined sentiment: {combined_sentiment}")

            # Detect technical patterns
            patterns = self.patterns_detector.detect_all_patterns(df)

            # Analyze technical indicators
            technical_analysis = self._analyze_technical_indicators(technical_signals)

            # Calculate volatility
            volatility = self._calculate_volatility(df)

            # Integrate news sentiment
            news_sentiment = await self.hf_analyzer.analyze_market_state(df, news_data)

            # Create prompt for strategy recommendation
            prompt = self._create_strategy_recommendation_prompt(
                combined_sentiment,
                technical_analysis,
                patterns,
                volatility,
                news_sentiment
            )

            # Use fine-tuned model if available
            model_to_use = self.fine_tuned_model if self.fine_tuned_model else self.model

            response = await openai.ChatCompletion.acreate(
                model=model_to_use,
                messages=[
                    {
                        "role": "system",
                        "content": "Based on the following analyses, recommend a trading strategy, leverage and risk level."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.3,
                max_tokens=self.max_tokens
            )

            recommendation = self._parse_strategy_recommendation(response)
            metrics.add_metric('strategy_recommendation_completed', 1)
            logger.debug("Strategy recommendation completed.")

            # Select and apply the recommended strategy
            selected_strategy_name = recommendation.get('estrategia_elegida', 'HOLD').upper()
            strategy = self._select_strategy(selected_strategy_name)

            if strategy and selected_strategy_name in self.strategies:
                # Prepare market_data for the strategy
                strategy_market_data = {
                    'historical': df,
                    'patterns': patterns
                }
                signals = strategy.generate_signals(
                    market_data=strategy_market_data
                )
                is_valid = strategy.validate_signals(signals)
                if is_valid:
                    recommendation.update(signals)
                    recommendation['selected_strategy'] = selected_strategy_name
                    logger.debug(f"Strategy {selected_strategy_name} applied with signals: {signals}")
                else:
                    logger.warning(f"Signals generated by {selected_strategy_name} are invalid. Holding position.")
                    recommendation.update({
                        'signal': 'HOLD',
                        'reason': 'Invalid signals generated by the selected strategy.'
                    })
            else:
                logger.warning(f"Strategy {selected_strategy_name} not recognized or not available. Holding position.")
                recommendation.update({
                    'signal': 'HOLD',
                    'reason': 'Strategy not recognized or not available.'
                })

            return recommendation

        except Exception as e:
            logger.error(f"Error in strategy analysis and selection: {e}", exc_info=True)
            return self._get_safe_default_strategy()

    # -------------------------------------------------------------------------
    # PRIVATE METHODS FOR STRATEGIES
    # -------------------------------------------------------------------------
    def _select_strategy(self, strategy_name: str) -> Optional[Any]:
        """
        Selects the strategy based on the provided name.

        Args:
            strategy_name (str): Name of the strategy to select.

        Returns:
            Optional[Any]: Instance of the selected strategy or None if not found.
        """
        self._initialize_strategies()
        return self.strategies.get(strategy_name, None)

    def _combine_sentiments(self, basic_sentiment: Dict, hf_sentiment: Dict) -> float:
        """
        Combines basic and advanced sentiment analyses to get a composite score.

        Args:
            basic_sentiment (Dict): Basic sentiment analysis.
            hf_sentiment (Dict): Advanced sentiment analysis.

        Returns:
            float: Combined sentiment score.
        """
        try:
            basic_score = basic_sentiment.get('sentiment_score', 0.0)
            hf_score = hf_sentiment.get('market_sentiment', 0.0)
            combined = (basic_score + hf_score) / 2
            return combined
        except Exception as e:
            logger.error(f"Error combining sentiments: {e}", exc_info=True)
            return 0.0

    def _analyze_technical_indicators(self, technical_signals: Dict) -> Dict:
        """
        Analyzes technical signals to extract relevant information.

        Args:
            technical_signals (Dict): Technical market signals.

        Returns:
            Dict: Technical signals analysis.
        """
        try:
            # Here you can process technical signals like trends, supports, resistances, etc.
            # For simplicity, we assume technical_signals already contains the necessary information.
            logger.debug(f"Analyzing technical signals: {technical_signals}")
            return technical_signals
        except Exception as e:
            logger.error(f"Error analyzing technical signals: {e}", exc_info=True)
            return {}

    def _calculate_volatility(self, df: pd.DataFrame) -> float:
        """
        Calculates volatility based on returns standard deviation.

        Args:
            df (pd.DataFrame): Market data (OHLCV).

        Returns:
            float: Volatility indicator.
        """
        try:
            if 'volume' not in df.columns:
                df['volume'] = 0  # Assign 0 if there's no volume column
            returns = df['close'].pct_change().dropna()
            volatility = returns.rolling(window=20).std().iloc[-1] if len(returns) >= 20 else 0.0
            return volatility
        except Exception as e:
            logger.error(f"Error calculating volatility: {e}", exc_info=True)
            return 0.0

    def _create_strategy_recommendation_prompt(self,
                                           combined_sentiment: float,
                                           technical_analysis: Dict,
                                           patterns: Dict,
                                           volatility: float,
                                           news_sentiment: Dict) -> str:
        """
        Creates the prompt for trading strategy recommendation.

        Args:
            combined_sentiment (float): Combined sentiment score.
            technical_analysis (Dict): Technical signals analysis.
            patterns (Dict): Detected technical patterns with confidence.
            volatility (float): Volatility indicator.
            news_sentiment (Dict): News sentiment analysis.

        Returns:
            str: Prompt for the GPT model.
        """
        return f"""
Combined Data:
Combined Sentiment: {combined_sentiment}

Technical Analysis:
{json.dumps(technical_analysis, indent=2)}

Detected Technical Patterns:
{json.dumps(patterns, indent=2)}

Market Volatility: {volatility}

News Sentiment Analysis:
{json.dumps(news_sentiment, indent=2)}

Based on this data, recommend a trading strategy, suggested leverage and risk level.
Respond in JSON format with the following fields:
{{
    "estrategia_elegida": "TREND_FOLLOWING" | "MEAN_REVERSION" | "PATTERN_BASED" | "RANGE_TRADING" | "BREAKOUT" | "MOMENTUM" | "OTHER",
    "apalancamiento_sugerido": float between 1 and 10,
    "nivel_riesgo": "ALTO" | "MEDIO" | "BAJO"
}}
"""

    # -------------------------------------------------------------------------
    # RESPONSE PARSING
    # -------------------------------------------------------------------------
    def _parse_news_analysis(self, response) -> Dict:
        """
        Parses the GPT model response for news analysis.

        Args:
