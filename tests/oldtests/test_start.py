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
