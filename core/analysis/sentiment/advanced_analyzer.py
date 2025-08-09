"""
Advanced Analyzer - Provides advanced sentiment analysis capabilities.

This module implements the AdvancedAnalyzer class that combines multiple
sources of information to generate sophisticated trading recommendations.
"""

import logging
import os
import requests
from typing import Dict, List, Optional, Any
from datetime import datetime
import json
try:
    import openai
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False
    openai = None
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
        
        # Model configuration
        self.model = "deepseek-ai/DeepSeek-R1"  # Default model
        self.fine_tuned_model = None  # No fine-tuned model by default
        self.max_tokens = config.get("max_tokens", 2000)
        self.max_articles = config.get("max_articles", 10)
        self.max_tweets = config.get("max_tweets", 50)

        # Initialize Hyperbolic/DeepSeek R1 if there's an API token
        if self.hyperbolic_token and OPENAI_AVAILABLE:
            logger.info("Hyperbolic/DeepSeek R1 initialized correctly.")
            metrics.add_metric('hyperbolic_initialization', 'success')
        else:
            if not OPENAI_AVAILABLE:
                logger.warning("OpenAI library not available - AdvancedAnalyzer running in limited mode.")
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
        """
        Initialize strategies lazily to avoid circular imports.
        """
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

    async def analyze_trade_opportunity(self, trade_data: Dict) -> Optional[Dict]:
        """
        Analyzes specific trading opportunities (risk/reward).

        Args:
            trade_data (Dict): Combined market data, technical signals, sentiment and patterns.

        Returns:
            Optional[Dict]: Trading opportunity analysis.
        """
        try:
            # Placeholder implementation for trade opportunity analysis
            return {
                "opportunity_score": 0.5,
                "risk_reward_ratio": 1.5,
                "confidence": 0.7
            }
        except Exception as e:
            logger.error(f"Error in trade opportunity analysis: {e}")
            return None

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
            response: GPT model response.

        Returns:
            Dict: News analysis.
        """
        try:
            content = response["choices"][0]["message"]["content"]
            return json.loads(content)
        except Exception as e:
            logger.error(f"Error parsing news analysis response: {e}", exc_info=True)
            return self._get_empty_news_analysis()

    def _parse_social_analysis(self, response) -> Dict:
        """
        Parses the GPT model response for social sentiment analysis.

        Args:
            response: GPT model response.

        Returns:
            Dict: Social sentiment analysis.
        """
        try:
            content = response["choices"][0]["message"]["content"]
            return json.loads(content)
        except Exception as e:
            logger.error(f"Error parsing social analysis response: {e}", exc_info=True)
            return self._get_empty_social_analysis()

    def _parse_advice_response(self, response) -> Optional[Dict]:
        """
        Parses the model response for trading recommendations (BUY/SELL/HOLD, etc.).

        Args:
            response: GPT model response.

        Returns:
            Optional[Dict]: Trading recommendation.
        """
        try:
            content = response["choices"][0]["message"]["content"]
            return json.loads(content)
        except Exception as e:
            logger.error(f"Error parsing trading recommendations response: {e}", exc_info=True)
            return None

    def _parse_opportunity_analysis(self, response) -> Optional[Dict]:
        """
        Parses the GPT model response for trading opportunity analysis.

        Args:
            response: GPT model response.

        Returns:
            Optional[Dict]: Trading opportunity analysis.
        """
        try:
            content = response["choices"][0]["message"]["content"]
            return json.loads(content)
        except Exception as e:
            logger.error(f"Error parsing trading opportunity analysis response: {e}", exc_info=True)
            return None

    def _parse_strategy_recommendation(self, response) -> Dict[str, Any]:
        """
        Parses the GPT model response for strategy recommendation.

        Args:
            response: GPT model response.

        Returns:
            Dict[str, Any]: Strategy recommendation.
        """
        try:
            content = response["choices"][0]["message"]["content"]
            recommendation = json.loads(content)
            return recommendation
        except Exception as e:
            logger.error(f"Error parsing strategy recommendation response: {e}", exc_info=True)
            return self._get_safe_default_strategy()

    def _parse_gpt_analysis_response(self, response) -> Dict:
        """
        Parses the GPT model response for critical analysis.

        Args:
            response: GPT model response.

        Returns:
            Dict: Critical analysis.
        """
        try:
            content = response["choices"][0]["message"]["content"]
            return json.loads(content)
        except Exception as e:
            logger.error(f"Error parsing GPT critical analysis response: {e}", exc_info=True)
            return {}

    # -------------------------------------------------------------------------
    # FORMAT HELPERS
    # -------------------------------------------------------------------------
    def _prepare_market_context(self, df: pd.DataFrame, technical_signals: Dict) -> Dict:
        """
        Prepares market context (e.g.: latest price, average volume, etc.).

        Args:
            df (pd.DataFrame): DataFrame with OHLCV data.
            technical_signals (Dict): Technical market signals.

        Returns:
            Dict: Prepared market context.
        """
        try:
            market_context = {
                "latest_close": df["close"].iloc[-1] if not df.empty else None,
                "average_volume": df["volume"].mean() if "volume" in df.columns else None,
                "technical_signals": technical_signals
            }
            logger.debug(f"Market context prepared: {market_context}")
            return market_context
        except Exception as e:
            logger.error(f"Error preparing market context: {e}", exc_info=True)
            return {}

    def _format_market_data(self, market_context: Dict) -> str:
        """
        Converts market_context into a string with line breaks for the prompt.

        Args:
            market_context (Dict): Market context.

        Returns:
            str: Formatted text.
        """
        lines = []
        try:
            for k, v in market_context.items():
                lines.append(f"{k}: {v}")
            return "\n".join(lines)
        except Exception as e:
            logger.error(f"Error formatting market_context: {e}", exc_info=True)
            return "Market Data: Error"

    def _format_sentiment_data(self, hf_analysis: Dict) -> str:
        """
        Converts a dict (e.g. from HuggingFaceAnalyzer) into text for the prompt.

        Args:
            hf_analysis (Dict): Sentiment analysis.

        Returns:
            str: Formatted text.
        """
        lines = []
        try:
            for k, v in hf_analysis.items():
                if isinstance(v, dict):
                    lines.append(f"{k}: {json.dumps(v, ensure_ascii=False)}")
                else:
                    lines.append(f"{k}: {v}")
            return "\n".join(lines)
        except Exception as e:
            logger.error(f"Error formatting hf_analysis: {e}", exc_info=True)
            return "Sentiment Data: Error"

    def _format_technical_signals(self, technical_signals: Dict) -> str:
        """
        Converts technical signals into text for the prompt.

        Args:
            technical_signals (Dict): Technical market signals.

        Returns:
            str: Formatted text.
        """
        lines = []
        try:
            for k, v in technical_signals.items():
                lines.append(f"{k}: {v}")
            return "\n".join(lines)
        except Exception as e:
            logger.error(f"Error formatting technical_signals: {e}", exc_info=True)
            return "Technical Signals: Error"

    # -------------------------------------------------------------------------
    # PROMPTS
    # -------------------------------------------------------------------------
    def _create_news_analysis_prompt(self, articles: List[Dict]) -> str:
        """
        Prompt for analyzing financial news with GPT.

        Args:
            articles (List[Dict]): List of articles with 'title' and 'content'.

        Returns:
            str: Formatted prompt.
        """
        formatted_articles = "\n".join(
            [f"- {a.get('title', '')}: {a.get('content', '')}" for a in articles]
        )
        prompt = f"""
Analyze the following financial news. Respond in JSON with the following fields:
{{
    "overall_sentiment": "POSITIVE" | "NEGATIVE" | "NEUTRAL",
    "key_topics": [list of main topics],
    "catalysts": [list of market catalysts],
    "impact_level": "HIGH" | "MEDIUM" | "LOW"
}}

News:
{formatted_articles}
"""
        return prompt

    def _create_social_analysis_prompt(self, tweets: List[Dict]) -> str:
        """
        Prompt for social sentiment analysis (e.g. tweets).

        Args:
            tweets (List[Dict]): List of tweets with 'text'.

        Returns:
            str: Formatted prompt.
        """
        formatted_tweets = "\n".join([f"- {t['text']}" for t in tweets])
        prompt = f"""
Analyze the following social sentiment and market trends. Respond in JSON with the following fields:
{{
    "overall_sentiment": "POSITIVE" | "NEGATIVE" | "NEUTRAL",
    "key_trends": [list of trends],
    "consensus_level": "HIGH" | "MEDIUM" | "LOW",
    "sentiment_change": "INCREASING" | "DECREASING" | "NONE"
}}

Tweets:
{formatted_tweets}
"""
        return prompt

    def _create_opportunity_analysis_prompt(self, trade_data: Dict) -> str:
        """
        Prompt for analyzing trading opportunities.

        Args:
            trade_data (Dict): Combined market data, technical signals, sentiment and patterns.

        Returns:
            str: Formatted prompt.
        """
        data_json = json.dumps(trade_data, indent=2, ensure_ascii=False)
        return f"""
Evaluate this trading opportunity. Respond in JSON with the following fields:
{{
    "viability": "HIGH" | "MEDIUM" | "LOW",
    "risk_reward_ratio": float,
    "key_factors": [list of factors],
    "recommendation": "ENTER" | "WAIT" | "SKIP",
    "confidence": float between 0 and 1
}}

Trading Data:
{data_json}
"""

    def _create_advice_prompt(self, market_data: Dict, sentiment_analysis: Dict, patterns: Dict) -> str:
        """
        Prompt for trading recommendations (e.g.: BUY/SELL/HOLD, leverage, etc.).

        Args:
            market_data (Dict): Market context.
            sentiment_analysis (Dict): Sentiment analysis.
            patterns (Dict): Detected technical patterns.

        Returns:
            str: Formatted prompt.
        """
        return f"""
Provide trading recommendation in JSON with the following fields:
{{
    "action": "BUY" | "SELL" | "HOLD",
    "confidence": float between 0 and 1,
    "reason": "short string",
    "risk_level": "HIGH" | "MEDIUM" | "LOW",
    "position_size": optional float between 0 and 1
}}

Market Data:
{self._format_market_data(market_data)}

Sentiment Analysis:
{self._format_sentiment_data(sentiment_analysis)}

Technical Patterns:
{json.dumps(patterns, indent=2, ensure_ascii=False)}
"""

    def _create_critical_analysis_prompt(self,
                                     market_context: Dict,
                                     technical_signals: Dict,
                                     hf_analysis: Dict,
                                     news_data: Optional[List[str]],
                                     patterns: Dict) -> str:
        """
        Prompt for critical analysis, combining market, technical signals, advanced sentiment, news and patterns.

        Args:
            market_context (Dict): Market context.
            technical_signals (Dict): Technical market signals.
            hf_analysis (Dict): Advanced sentiment analysis.
            news_data (Optional[List[str]]): News texts.
            patterns (Dict): Detected technical patterns.

        Returns:
            str: Formatted prompt.
        """
        news_section = ""
        if news_data:
            joined_news = "\n".join(news_data)
            news_section = f"\nRelevant News:\n{joined_news}"

        return f"""
Analyze this critical situation. Respond in JSON with the following fields:
{{
    "risk_level": "CRITICAL" | "HIGH" | "MEDIUM" | "LOW",
    "main_factors": [main factors],
    "recommendation": "BUY" | "SELL" | "HOLD",
    "confidence": float between 0 and 1,
    "stop_loss": optional float,
    "take_profit": optional float
}}

Market Context:
{self._format_market_data(market_context)}

Technical Signals:
{self._format_technical_signals(technical_signals)}

Sentiment Analysis:
{self._format_sentiment_data(hf_analysis)}

Technical Patterns:
{json.dumps(patterns, indent=2, ensure_ascii=False)}
{news_section}
"""

    # -------------------------------------------------------------------------
    # DEFAULTS
    # -------------------------------------------------------------------------
    def _get_empty_news_analysis(self) -> Dict:
        """
        Returns an empty dict for news analysis.

        Returns:
            Dict: Default news analysis.
        """
        return {
            'overall_sentiment': 'NEUTRAL',
            'key_topics': [],
            'catalysts': [],
            'impact_level': 'LOW'
        }

    def _get_empty_social_analysis(self) -> Dict:
        """
        Returns an empty dict for social analysis.

        Returns:
            Dict: Default social analysis.
        """
        return {
            'overall_sentiment': 'NEUTRAL',
            'key_trends': [],
            'consensus_level': 'LOW',
            'sentiment_change': 'NONE'
        }

    def _get_safe_default(self) -> Dict:
        """
        Returns a dict with safe values in case of analysis error.

        Returns:
            Dict: Safe default results.
        """
        return {
            'timestamp': datetime.now(),
            'risk_level': 'UNKNOWN',
            'recommendation': 'HOLD',
            'confidence': 0.0,
            'analysis': {}
        }

    def _get_safe_default_strategy(self) -> Dict:
        """
        Returns a dict with safe values in case of strategy recommendation error.

        Returns:
            Dict: Safe default recommendation.
        """
        return {
            "estrategia_elegida": "HOLD",
            "apalancamiento_sugerido": 1.0,
            "nivel_riesgo": "MEDIO"
        }

    # -------------------------------------------------------------------------
    # COMBINING GPT + ADVICE CONFIDENCES
    # -------------------------------------------------------------------------
    def _calculate_confidence(self, gpt_analysis: Dict, trading_advice: Dict) -> float:
        """
        Calculates a combined confidence level (simple average).

        Args:
            gpt_analysis (Dict): GPT analysis results.
            trading_advice (Dict): Trading recommendations results.

        Returns:
            float: Combined confidence.
        """
        try:
            gpt_conf = gpt_analysis.get('confidence', 0.0)
            advice_conf = trading_advice.get('confidence', 0.0)
            combined_confidence = (gpt_conf + advice_conf) / 2
            logger.debug(f"Combined confidence: {combined_confidence:.3f}")
            return combined_confidence
        except Exception as e:
            logger.error(f"Error calculating confidence: {e}", exc_info=True)
            return 0.0

    # -------------------------------------------------------------------------
    # CLEANUP
    # -------------------------------------------------------------------------
    async def cleanup(self):
        """
        Cleans up async resources if needed.
        """
        try:
            logger.info("Cleaning up AdvancedAnalyzer resources.")
            await self.news_scraper.close()
            await self.hf_analyzer.cleanup()
            logger.info("AdvancedAnalyzer resources released correctly.")
        except Exception as e:
            logger.error(f"Error during advanced analyzer cleanup: {e}", exc_info=True)

    # -------------------------------------------------------------------------
    # PRIVATE METHODS FOR GPT
    # -------------------------------------------------------------------------
    async def _get_fine_tuned_analysis(self,
                                   market_context: Dict,
                                   technical_signals: Dict,
                                   hf_analysis: Dict,
                                   news_data: Optional[List[str]],
                                   patterns: Dict) -> Dict:
        """
        Gets analysis using the fine-tuned GPT model (e.g. GPT-4).

        Args:
            market_context (Dict): Market context.
            technical_signals (Dict): Technical market signals.
            hf_analysis (Dict): Advanced sentiment analysis.
            news_data (Optional[List[str]]): News texts.
            patterns (Dict): Detected technical patterns.

        Returns:
            Dict: Analysis provided by GPT.
        """
        try:
            prompt = self._create_critical_analysis_prompt(
                market_context,
                technical_signals,
                hf_analysis,
                news_data,
                patterns
            )
            logger.debug("Creating prompt for critical analysis (DeepSeek R1 via Hyperbolic endpoint).")

            payload = {
                "model": "deepseek-ai/DeepSeek-R1",
                "messages": [
                    {
                        "role": "system",
                        "content": "Perform a critical analysis of the market situation based on the provided data."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                "temperature": 0.3,
                "max_tokens": self.max_tokens
            }
            headers = {
                "Authorization": f"Bearer {self.hyperbolic_token}",
                "Content-Type": "application/json"
            }
            import requests
            response = requests.post(self.hyperbolic_endpoint, json=payload, headers=headers, timeout=30)
            response.raise_for_status()
            result_json = response.json()
            content = result_json["choices"][0]["message"]["content"]
            # Use the same parsing as other methods
            result = self._parse_gpt_analysis_response({"choices": [{"message": {"content": content}}]})
            return result

        except Exception as e:
            logger.error(f"Error in fine-tuned analysis: {e}", exc_info=True)
            return {}

    def _get_gpt_analysis(self,
                            market_context: Dict,
                            technical_signals: Dict,
                            hf_analysis: Dict,
                            news_data: Optional[List[str]],
                            patterns: Dict) -> Dict:
        """Gets analysis using the standard GPT model."""
        try:
            prompt = self._create_critical_analysis_prompt(
                market_context, technical_signals, hf_analysis, news_data, patterns
            )
            logger.debug("Creating prompt for critical analysis (DeepSeek R1 via Hyperbolic endpoint).")
            
            payload = {
                "model": "deepseek-ai/DeepSeek-R1",
                "messages": [
                    {"role": "system", "content": "Perform a critical analysis of the market situation based on the provided data."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.3,
                "max_tokens": self.max_tokens
            }
            headers = {
                "Authorization": f"Bearer {self.hyperbolic_token}",
                "Content-Type": "application/json"
            }
            import requests
            response = requests.post(self.hyperbolic_endpoint, json=payload, headers=headers, timeout=30)
            response.raise_for_status()
            result_json = response.json()
            content = result_json["choices"][0]["message"]["content"]
            result = self._parse_gpt_analysis_response({"choices": [{"message": {"content": content}}]})
            return result
        except Exception as e:
            logger.error(f"Error in standard GPT analysis: {e}", exc_info=True)
            return {}