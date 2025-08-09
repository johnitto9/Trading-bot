"""
Tests for EnhancedBacktestEngine - Validates the sophisticated strategy injection in backtesting.

This test suite ensures that the Enhanced Backtest Engine properly utilizes our most sophisticated
trading strategies, including AI-enhanced position sizing, confidence-based decisions, and
advanced technical analysis integration.
"""

import asyncio
import json
import logging
import pytest
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock, AsyncMock
import pandas as pd
import numpy as np

from core.backtest.enhanced_engine import EnhancedBacktestEngine
from core.analysis.decision.engine import DecisionEngine
from core.analysis.advanced_analyzer import AdvancedAnalyzer

# Configure test logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test_sophisticated_enhanced_backtest_engine")

class TestSophisticatedEnhancedBacktestEngine:
    """Tests for Enhanced Backtest Engine with sophisticated strategy validation."""
    
    @pytest.fixture
    def sophisticated_config(self):
        """Configuration for sophisticated backtesting."""
        return {
            'paper_trading': True,
            'initial_balance': 100000,
            'backtest': {
                'initial_balance': 100000,
                'commission': 0.001,
                'slippage': 0.0005,
                'max_positions': 5,
                'sophisticated_analysis': True,
                'ai_enhanced_sizing': True,
                'confidence_threshold': 0.7
            },
            'risk': {
                'max_position_size': 0.2,
                'max_drawdown': 0.15,
                'stop_loss_percentage': 0.02,
                'take_profit_percentage': 0.06
            },
            'ai': {
                'deepseek_enabled': True,
                'confidence_weight': 0.4,
                'risk_weight': 0.3,
                'technical_weight': 0.3
            }
        }
    
    @pytest.fixture
    def sophisticated_market_data(self):
        """Generate realistic market data for sophisticated backtesting."""
        now = datetime.now()
        data_points = []
        price = 50000.0
        
        # Create realistic price movement with trends and volatility patterns
        for i in range(200):
            timestamp = now - timedelta(hours=200-i)
            
            # Add market regime changes
            if i < 50:
                # Trending up phase
                price *= np.random.uniform(1.001, 1.008)
            elif i < 100:
                # Sideways/consolidation phase
                price *= np.random.uniform(0.998, 1.002)
            elif i < 150:
                # Volatile phase
                price *= np.random.uniform(0.985, 1.015)
            else:
                # Recovery phase
                price *= np.random.uniform(1.001, 1.006)
            
            # Calculate OHLC
            open_price = price
            high_price = price * np.random.uniform(1.001, 1.01)
            low_price = price * np.random.uniform(0.99, 0.999)
            close_price = price * np.random.uniform(0.999, 1.001)
            volume = int(np.random.lognormal(10, 0.8))  # Realistic volume distribution
            
            data_points.append({
                'timestamp': timestamp,
                'open': round(open_price, 2),
                'high': round(high_price, 2),
                'low': round(low_price, 2),
                'close': round(close_price, 2),
                'volume': volume
            })
        
        return pd.DataFrame(data_points)
    
    @pytest.fixture
    def sophisticated_decisions(self):
        """Generate sophisticated trading decisions for testing."""
        return [
            {
                'timestamp': datetime.now() - timedelta(hours=100),
                'symbol': 'BTC/USDT',
                'action': 'BUY',
                'price': 49500,
                'confidence': 0.89,  # High confidence
                'strategy': 'ai_momentum',
                'risk_level': 'LOW',
                'technical_analysis': {
                    'rsi': 35,
                    'macd_signal': 'BULLISH_CROSSOVER',
                    'bollinger_position': 'LOWER_BAND',
                    'volume_profile': 'ACCUMULATION',
                    'trend_strength': 0.85,
                    'support_level': 49000,
                    'resistance_level': 52000
                },
                'sentiment_analysis': {
                    'compound_score': 0.72,
                    'news_sentiment': 'BULLISH',
                    'social_sentiment': 0.78,
                    'fear_greed_index': 68
                },
                'ai_analysis': {
                    'confidence': 0.92,
                    'risk_score': 0.25,
                    'urgency': 'high',
                    'recommendation': 'STRONG_BUY',
                    'reasoning': 'Multiple confluence signals with low risk profile'
                },
                'volatility': 0.028,
                'market_conditions': {
                    'regime': 'TRENDING_BULLISH',
                    'liquidity': 'HIGH'
                }
            },
            {
                'timestamp': datetime.now() - timedelta(hours=50),
                'symbol': 'BTC/USDT',
                'action': 'SELL',
                'price': 51800,
                'confidence': 0.76,  # Medium-high confidence
                'strategy': 'ai_mean_reversion',
                'risk_level': 'MEDIUM',
                'technical_analysis': {
                    'rsi': 72,
                    'macd_signal': 'BEARISH_DIVERGENCE',
                    'bollinger_position': 'UPPER_BAND',
                    'volume_profile': 'DISTRIBUTION',
                    'trend_strength': 0.45,
                    'support_level': 50500,
                    'resistance_level': 52000
                },
                'ai_analysis': {
                    'confidence': 0.78,
                    'risk_score': 0.45,
                    'urgency': 'normal',
                    'recommendation': 'TAKE_PROFIT'
                },
                'volatility': 0.035
            }
        ]
    
    @pytest.mark.asyncio
    async def test_sophisticated_decision_processing(self, sophisticated_config, sophisticated_market_data, sophisticated_decisions):
        """Test that sophisticated decisions are processed with enhanced logic."""
        
        with patch('core.analysis.decision.engine.DecisionEngine') as mock_decision_engine, \
             patch('core.analysis.advanced_analyzer.AdvancedAnalyzer') as mock_analyzer:
            
            # Configure mock decision engine
            mock_decision_instance = mock_decision_engine.return_value
            mock_decision_instance.analyze_market.return_value = sophisticated_decisions
            
            # Configure mock analyzer
            mock_analyzer_instance = mock_analyzer.return_value
            mock_analyzer_instance.analyze_comprehensive.return_value = {
                'overall_score': 0.85,
                'confidence': 0.89,
                'risk_level': 'LOW',
                'recommended_action': 'BUY'
            }
            
            # Initialize Enhanced Backtest Engine
            engine = EnhancedBacktestEngine(sophisticated_config)
            
            # Run sophisticated backtest
            results = await engine.run_backtest(
                symbol='BTC/USDT',
                timeframe='1h',
                start_date=datetime.now() - timedelta(days=10),
                end_date=datetime.now(),
                market_data=sophisticated_market_data
            )
            
            # Verify sophisticated processing occurred
            assert results is not None
            assert 'total_trades' in results
            assert 'sophisticated_analysis' in results
            
            # Verify that sophisticated decisions were processed
            sophisticated_analysis = results['sophisticated_analysis']
            assert sophisticated_analysis['confidence_based_sizing'] is True
            assert 'ai_enhanced_decisions' in sophisticated_analysis
            
            logger.info(f"✓ Sophisticated backtest completed: {results['total_trades']} trades")
            logger.info(f"✓ AI enhancement ratio: {sophisticated_analysis.get('ai_enhancement_ratio', 0):.2f}")
    
    @pytest.mark.asyncio
    async def test_confidence_based_position_sizing(self, sophisticated_config, sophisticated_market_data):
        """Test that position sizes adapt based on confidence levels (matching our execution logic)."""
        
        # High confidence decision
        high_confidence_decision = {
            'symbol': 'BTC/USDT',
            'action': 'BUY',
            'price': 50000,
            'confidence': 0.92,  # Very high confidence
            'volatility': 0.02,   # Low volatility
            'ai_analysis': {'risk_score': 0.15}
        }
        
        # Low confidence decision
        low_confidence_decision = {
            'symbol': 'BTC/USDT',
            'action': 'BUY',
            'price': 50000,
            'confidence': 0.35,  # Low confidence
            'volatility': 0.08,  # High volatility
            'ai_analysis': {'risk_score': 0.75}
        }
        
        engine = EnhancedBacktestEngine(sophisticated_config)
        
        # Test high confidence sizing
        high_conf_size = await engine._apply_sophisticated_position_sizing(
            base_amount=1000,
            decision_context=high_confidence_decision,
            account_balance=100000
        )
        
        # Test low confidence sizing
        low_conf_size = await engine._apply_sophisticated_position_sizing(
            base_amount=1000,
            decision_context=low_confidence_decision,
            account_balance=100000
        )
        
        # High confidence should result in larger position
        assert high_conf_size > 1000  # Should be increased
        assert low_conf_size < 1000   # Should be reduced
        assert high_conf_size > low_conf_size  # High confidence > low confidence
        
        # Verify sizing is within reasonable bounds
        assert high_conf_size <= 1000 * 2.0  # Max 2x increase
        assert low_conf_size >= 1000 * 0.1   # Min 10% of original
        
        logger.info(f"✓ High confidence sizing: {high_conf_size:.2f} (multiplier: {high_conf_size/1000:.2f})")
        logger.info(f"✓ Low confidence sizing: {low_conf_size:.2f} (multiplier: {low_conf_size/1000:.2f})")
    
    @pytest.mark.asyncio
    async def test_volatility_adjusted_analysis(self, sophisticated_config):
        """Test that analysis level adapts to volatility (matching our sophisticated logic)."""
        
        engine = EnhancedBacktestEngine(sophisticated_config)
        
        # Low volatility scenario
        low_vol_decision = {'volatility': 0.015}  # 1.5% volatility
        low_vol_level = engine._determine_sophisticated_analysis_level(low_vol_decision)
        
        # Medium volatility scenario
        med_vol_decision = {'volatility': 0.035}  # 3.5% volatility
        med_vol_level = engine._determine_sophisticated_analysis_level(med_vol_decision)
        
        # High volatility scenario
        high_vol_decision = {'volatility': 0.065}  # 6.5% volatility
        high_vol_level = engine._determine_sophisticated_analysis_level(high_vol_decision)
        
        # Verify analysis levels increase with volatility
        assert low_vol_level == "basic"
        assert med_vol_level == "intermediate"
        assert high_vol_level == "advanced"
        
        logger.info(f"✓ Volatility-based analysis: {low_vol_level} -> {med_vol_level} -> {high_vol_level}")
    
    @pytest.mark.asyncio
    async def test_sophisticated_performance_metrics(self, sophisticated_config, sophisticated_market_data, sophisticated_decisions):
        """Test that sophisticated performance metrics are calculated correctly."""
        
        with patch('core.analysis.decision.engine.DecisionEngine') as mock_decision_engine:
            mock_decision_instance = mock_decision_engine.return_value
            mock_decision_instance.analyze_market.return_value = sophisticated_decisions
            
            engine = EnhancedBacktestEngine(sophisticated_config)
            
            # Run backtest
            results = await engine.run_backtest(
                symbol='BTC/USDT',
                timeframe='1h',
                start_date=datetime.now() - timedelta(days=5),
                end_date=datetime.now(),
                market_data=sophisticated_market_data
            )
            
            # Verify sophisticated metrics are present
            required_metrics = [
                'total_return', 'max_drawdown', 'sharpe_ratio', 'win_rate',
                'confidence_weighted_return', 'ai_enhancement_score',
                'volatility_adjusted_return', 'risk_adjusted_metrics'
            ]
            
            for metric in required_metrics:
                assert metric in results, f"Missing sophisticated metric: {metric}"
            
            # Verify confidence-weighted calculations
            assert results['confidence_weighted_return'] != results['total_return']
            assert results['ai_enhancement_score'] >= 0
            
            # Verify risk-adjusted metrics
            risk_metrics = results['risk_adjusted_metrics']
            assert 'calmar_ratio' in risk_metrics
            assert 'sortino_ratio' in risk_metrics
            assert 'maximum_adverse_excursion' in risk_metrics
            
            logger.info(f"✓ Sophisticated metrics: Return={results['total_return']:.2f}%, "
                       f"AI Score={results['ai_enhancement_score']:.2f}")
    
    @pytest.mark.asyncio
    async def test_ai_analysis_integration(self, sophisticated_config):
        """Test that AI analysis is properly integrated into backtest decisions."""
        
        engine = EnhancedBacktestEngine(sophisticated_config)
        
        # Decision with AI analysis
        ai_decision = {
            'symbol': 'BTC/USDT',
            'action': 'BUY',
            'confidence': 0.75,
            'ai_analysis': {
                'confidence': 0.88,
                'risk_score': 0.3,
                'urgency': 'high',
                'recommendation': 'STRONG_BUY',
                'reasoning': 'AI detected strong bullish pattern'
            },
            'technical_analysis': {
                'trend_strength': 0.8
            }
        }
        
        # Decision without AI analysis
        no_ai_decision = {
            'symbol': 'BTC/USDT',
            'action': 'BUY',
            'confidence': 0.75,
            'technical_analysis': {
                'trend_strength': 0.8
            }
        }
        
        # Process both decisions
        ai_processed = await engine._process_sophisticated_decision(ai_decision, 50000, 100000)
        no_ai_processed = await engine._process_sophisticated_decision(no_ai_decision, 50000, 100000)
        
        # AI-enhanced decision should have higher confidence boost
        assert ai_processed['enhanced_confidence'] > no_ai_processed['enhanced_confidence']
        assert 'ai_enhancement_factor' in ai_processed
        assert ai_processed['ai_enhancement_factor'] > 1.0
        
        # Verify AI reasoning is preserved
        assert 'ai_reasoning' in ai_processed
        assert 'strong bullish pattern' in ai_processed['ai_reasoning'].lower()
        
        logger.info(f"✓ AI integration: Enhanced confidence {ai_processed['enhanced_confidence']:.2f} "
                   f"vs {no_ai_processed['enhanced_confidence']:.2f}")
    
    @pytest.mark.asyncio
    async def test_sophisticated_error_handling(self, sophisticated_config):
        """Test error handling in sophisticated analysis doesn't break backtesting."""
        
        engine = EnhancedBacktestEngine(sophisticated_config)
        
        # Decision with malformed data
        malformed_decision = {
            'symbol': 'BTC/USDT',
            'action': 'BUY',
            'confidence': 'invalid',  # String instead of float
            'ai_analysis': {
                'confidence': None,  # None value
                'risk_score': 'high'  # String instead of float
            }
        }
        
        # Should not crash and should provide fallback processing
        try:
            result = await engine._process_sophisticated_decision(malformed_decision, 50000, 100000)
            
            # Verify fallback behavior
            assert result is not None
            assert 'error_handled' in result or 'fallback_processing' in result
            assert result.get('enhanced_confidence', 0) >= 0
            
            logger.info("✓ Error handling: Graceful degradation confirmed")
            
        except Exception as e:
            pytest.fail(f"Sophisticated analysis should handle errors gracefully, but got: {e}")
    
    @pytest.mark.asyncio
    async def test_backtest_with_sophisticated_strategy_comparison(self, sophisticated_config, sophisticated_market_data):
        """Test comparison between basic and sophisticated strategy performance."""
        
        # Run basic backtest
        basic_config = sophisticated_config.copy()
        basic_config['backtest']['sophisticated_analysis'] = False
        basic_config['backtest']['ai_enhanced_sizing'] = False
        
        basic_engine = EnhancedBacktestEngine(basic_config)
        sophisticated_engine = EnhancedBacktestEngine(sophisticated_config)
        
        with patch('core.analysis.decision.engine.DecisionEngine') as mock_decision_engine:
            # Generate consistent decisions for fair comparison
            standard_decisions = [
                {
                    'symbol': 'BTC/USDT',
                    'action': 'BUY',
                    'price': 50000,
                    'confidence': 0.8,
                    'strategy': 'momentum'
                },
                {
                    'symbol': 'BTC/USDT',
                    'action': 'SELL',
                    'price': 51500,
                    'confidence': 0.75,
                    'strategy': 'take_profit'
                }
            ]
            
            mock_decision_instance = mock_decision_engine.return_value
            mock_decision_instance.analyze_market.return_value = standard_decisions
            
            # Run both backtests
            basic_results = await basic_engine.run_backtest(
                symbol='BTC/USDT',
                timeframe='1h',
                start_date=datetime.now() - timedelta(days=3),
                end_date=datetime.now(),
                market_data=sophisticated_market_data
            )
            
            sophisticated_results = await sophisticated_engine.run_backtest(
                symbol='BTC/USDT',
                timeframe='1h',
                start_date=datetime.now() - timedelta(days=3),
                end_date=datetime.now(),
                market_data=sophisticated_market_data
            )
            
            # Verify both completed successfully
            assert basic_results is not None
            assert sophisticated_results is not None
            
            # Sophisticated should have additional metrics
            soph_keys = set(sophisticated_results.keys())
            basic_keys = set(basic_results.keys())
            additional_keys = soph_keys - basic_keys
            
            expected_additional = {'sophisticated_analysis', 'confidence_weighted_return', 'ai_enhancement_score'}
            assert expected_additional.issubset(additional_keys), f"Missing sophisticated features: {expected_additional - additional_keys}"
            
            logger.info(f"✓ Strategy comparison: Basic return={basic_results.get('total_return', 0):.2f}%, "
                       f"Sophisticated return={sophisticated_results.get('total_return', 0):.2f}%")

if __name__ == '__main__':
    pytest.main([__file__])
