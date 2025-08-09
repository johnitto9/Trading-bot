"""
Unit Tests for Sophisticated SystemIntegrator - Tests the enhanced integration with sophisticated analysis.

This test suite validates the sophisticated strategy injection we implemented in Phase 2,
including confidence-based position sizing, AI analysis integration, and enhanced decision making.
"""

import unittest
import asyncio
import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from typing import Dict, Any, List, Optional

from config.config import Config
from core.integration.system_integrator import SystemIntegrator

class TestSophisticatedSystemIntegrator:
    """Tests for the enhanced SystemIntegrator with sophisticated strategy logic."""
    
    @pytest.fixture
    def config(self):
        """Test configuration fixture."""
        return {
            'paper_trading': True,
            'initial_balance': 10000,
            'trading_loop_interval': 0.1,
            'watched_symbols': ['BTC/USDT', 'ETH/USDT'],
            'default_timeframe': '1h',
            'risk': {
                'circuit_breaker': {
                    'volatility_threshold': 0.05,
                    'drawdown_threshold': 0.15,
                    'cooldown_period_minutes': 60
                }
            }
        }
    
    @pytest.fixture
    def mock_components(self):
        """Set up mocked components for sophisticated testing."""
        mocks = {
            'market_data_manager': AsyncMock(),
            'risk_repository': AsyncMock(),
            'advanced_risk_manager': AsyncMock(),
            'ai_risk_analyzer': AsyncMock(),
            'decision_engine': AsyncMock(),
            'trade_execution_manager': AsyncMock(),
            'deepseek_api': MagicMock()
        }
        
        # Set up sophisticated market data responses
        mocks['market_data_manager'].get_current_price.return_value = 50000
        mocks['market_data_manager'].get_current_price_data.return_value = {
            'price': 50000,
            'change_24h': 1.5,
            'volume_24h': 1000000
        }
        
        # Set up sophisticated risk management responses
        mocks['advanced_risk_manager'].evaluate_market_risk.return_value = {
            'risk_level': 'LOW',
            'circuit_breaker_active': False,
            'recommended_actions': ['NORMAL_TRADING']
        }
        
        # Configure sophisticated risk validation
        mocks['advanced_risk_manager'].validate_new_position.return_value = {
            'is_valid': True,
            'position_size': 0.1,
            'stop_loss': 49000,
            'take_profit': 52000
        }
        
        # Set up sophisticated decision engine responses
        mocks['decision_engine'].analyze_market.return_value = []
        
        # Set up trade execution manager to accept sophisticated context
        mocks['trade_execution_manager'].execute_trade_decision.return_value = {
            'status': 'ORDER_EXECUTED',
            'order_id': 'test_order_1',
            'position_id': 'test_position_1'
        }
        
        mocks['trade_execution_manager'].get_balance.return_value = {
            'balance': 10000,
            'equity': 10000
        }
        
        return mocks
    
    @pytest.fixture
    def sophisticated_decision(self):
        """Create a sophisticated decision with full analysis context."""
        return {
            'symbol': 'BTC/USDT',
            'action': 'BUY',
            'price': 50000,
            'confidence': 0.85,  # High confidence
            'strategy': 'momentum_ai',
            'risk_level': 'LOW',
            # Sophisticated analysis context
            'technical_analysis': {
                'rsi': 45.5,
                'macd_signal': 'BULLISH',
                'bollinger_position': 'LOWER_BAND',
                'volume_profile': 'HIGH',
                'support_level': 49500,
                'resistance_level': 51500,
                'trend_strength': 0.8
            },
            'sentiment_analysis': {
                'compound_score': 0.75,
                'news_sentiment': 'BULLISH',
                'social_sentiment': 0.8,
                'fear_greed_index': 65
            },
            'ai_analysis': {
                'confidence': 0.9,
                'risk_score': 0.3,
                'urgency': 'normal',
                'recommendation': 'STRONG_BUY',
                'reasoning': 'Multiple bullish signals with low risk'
            },
            'pattern_analysis': {
                'patterns': [
                    {
                        'name': 'ASCENDING_TRIANGLE',
                        'reliability': 0.85,
                        'target': 52000
                    }
                ]
            },
            'volatility': 0.025,
            'market_conditions': {
                'regime': 'TRENDING',
                'liquidity': 'HIGH'
            }
        }
    
    @pytest.mark.asyncio
    async def test_sophisticated_execute_trade_decision(self, config, mock_components, sophisticated_decision):
        """Test executing a sophisticated trade decision with full context."""
        # Mock the Config class for testing
        with patch('config.config.Config') as MockConfig:
            mock_config_instance = MockConfig.return_value
            mock_config_instance.get.side_effect = lambda key, default=None: config.get(key, default)
            
            system = SystemIntegrator(mock_config_instance)
            
            # Patch all components
            with patch('core.risk.repository.RiskRepository', return_value=mock_components['risk_repository']), \
                 patch('core.analysis.market_data.data_manager.MarketDataManager', return_value=mock_components['market_data_manager']), \
                 patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_components['ai_risk_analyzer']), \
                 patch('core.risk.advanced_risk_manager.AdvancedRiskManager', return_value=mock_components['advanced_risk_manager']), \
                 patch('core.analysis.decision.engine.DecisionEngine', return_value=mock_components['decision_engine']), \
                 patch('core.execution.trade_execution_manager.TradeExecutionManager', return_value=mock_components['trade_execution_manager']):
                
                # Initialize and start the system
                await system.initialize()
                await system.start()
                
                # Execute the sophisticated decision
                result = await system.execute_trade_decision(sophisticated_decision)
                
                # Verify the result
                assert result['status'] == 'ORDER_EXECUTED'
                assert result['order_id'] == 'test_order_1'
                assert result['position_id'] == 'test_position_1'
                assert 'risk_validation' in result
                
                # Verify that sophisticated context was passed to execution manager
                call_args = mock_components['trade_execution_manager'].execute_trade_decision.call_args
                assert call_args is not None
                
                # Check that full_decision_context was passed
                kwargs = call_args.kwargs
                assert 'full_decision_context' in kwargs
                
                context = kwargs['full_decision_context']
                assert context['confidence'] == 0.85
                assert 'technical_analysis' in context
                assert 'sentiment_analysis' in context
                assert 'ai_analysis' in context
                assert 'pattern_analysis' in context
                assert context['volatility'] == 0.025
                
                # Verify sophisticated technical analysis was passed
                assert context['technical_analysis']['trend_strength'] == 0.8
                assert context['technical_analysis']['support_level'] == 49500
                
                # Verify AI analysis was passed
                assert context['ai_analysis']['confidence'] == 0.9
                assert context['ai_analysis']['urgency'] == 'normal'
                
                # Stop the system
                await system.stop()
    
    @pytest.mark.asyncio
    async def test_confidence_based_risk_validation(self, config, mock_components):
        """Test that high confidence decisions get proper risk validation."""
        system = SystemIntegrator(Config(config))
        
        # Test high confidence decision
        high_confidence_decision = {
            'symbol': 'BTC/USDT',
            'action': 'BUY',
            'price': 50000,
            'confidence': 0.95,  # Very high confidence
            'strategy': 'ai_momentum',
            'risk_level': 'LOW',
            'volatility': 0.02,
            'technical_analysis': {'trend_strength': 0.9},
            'ai_analysis': {'confidence': 0.95, 'risk_score': 0.2}
        }
        
        with patch('core.risk.repository.RiskRepository', return_value=mock_components['risk_repository']), \
             patch('core.analysis.market_data.data_manager.MarketDataManager', return_value=mock_components['market_data_manager']), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_components['ai_risk_analyzer']), \
             patch('core.risk.advanced_risk_manager.AdvancedRiskManager', return_value=mock_components['advanced_risk_manager']), \
             patch('core.analysis.decision.engine.DecisionEngine', return_value=mock_components['decision_engine']), \
             patch('core.execution.trade_execution_manager.TradeExecutionManager', return_value=mock_components['trade_execution_manager']):
            
            await system.initialize()
            await system.start()
            
            # Execute the high confidence decision
            result = await system.execute_trade_decision(high_confidence_decision)
            
            # Verify risk validation was called with proper confidence
            validation_call = mock_components['advanced_risk_manager'].validate_new_position.call_args
            assert validation_call is not None
            
            kwargs = validation_call.kwargs
            assert kwargs['confidence'] == 0.95
            assert kwargs['volatility'] == 0.02
            
            await system.stop()
    
    @pytest.mark.asyncio
    async def test_low_confidence_risk_handling(self, config, mock_components):
        """Test that low confidence decisions are handled appropriately."""
        system = SystemIntegrator(Config(config))
        
        # Test low confidence decision
        low_confidence_decision = {
            'symbol': 'BTC/USDT',
            'action': 'BUY',
            'price': 50000,
            'confidence': 0.25,  # Very low confidence
            'strategy': 'uncertain_signal',
            'risk_level': 'HIGH',
            'volatility': 0.08,  # High volatility
            'technical_analysis': {'trend_strength': 0.3},
            'ai_analysis': {'confidence': 0.25, 'risk_score': 0.8}
        }
        
        with patch('core.risk.repository.RiskRepository', return_value=mock_components['risk_repository']), \
             patch('core.analysis.market_data.data_manager.MarketDataManager', return_value=mock_components['market_data_manager']), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_components['ai_risk_analyzer']), \
             patch('core.risk.advanced_risk_manager.AdvancedRiskManager', return_value=mock_components['advanced_risk_manager']), \
             patch('core.analysis.decision.engine.DecisionEngine', return_value=mock_components['decision_engine']), \
             patch('core.execution.trade_execution_manager.TradeExecutionManager', return_value=mock_components['trade_execution_manager']):
            
            await system.initialize()
            await system.start()
            
            # Execute the low confidence decision
            result = await system.execute_trade_decision(low_confidence_decision)
            
            # Verify the sophisticated context includes low confidence indicators
            call_args = mock_components['trade_execution_manager'].execute_trade_decision.call_args
            context = call_args.kwargs['full_decision_context']
            
            assert context['confidence'] == 0.25
            assert context['volatility'] == 0.08
            assert context['ai_analysis']['risk_score'] == 0.8
            
            await system.stop()
    
    @pytest.mark.asyncio
    async def test_sophisticated_risk_rejection(self, config, mock_components):
        """Test sophisticated risk rejection with detailed reasoning."""
        # Configure risk manager to reject trade with sophisticated reason
        mock_components['advanced_risk_manager'].validate_new_position.return_value = {
            'is_valid': False,
            'reason': 'HIGH_VOLATILITY_AND_LOW_CONFIDENCE',
            'risk_score': 0.9,
            'details': {
                'volatility_exceeded': True,
                'confidence_too_low': True,
                'market_conditions': 'VOLATILE'
            }
        }
        
        system = SystemIntegrator(Config(config))
        
        risky_decision = {
            'symbol': 'BTC/USDT',
            'action': 'BUY',
            'price': 50000,
            'confidence': 0.15,  # Very low confidence
            'volatility': 0.12,   # Very high volatility
            'risk_level': 'EXTREME',
            'ai_analysis': {'risk_score': 0.95}
        }
        
        with patch('core.risk.repository.RiskRepository', return_value=mock_components['risk_repository']), \
             patch('core.analysis.market_data.data_manager.MarketDataManager', return_value=mock_components['market_data_manager']), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_components['ai_risk_analyzer']), \
             patch('core.risk.advanced_risk_manager.AdvancedRiskManager', return_value=mock_components['advanced_risk_manager']), \
             patch('core.analysis.decision.engine.DecisionEngine', return_value=mock_components['decision_engine']), \
             patch('core.execution.trade_execution_manager.TradeExecutionManager', return_value=mock_components['trade_execution_manager']):
            
            await system.initialize()
            await system.start()
            
            # Execute the risky decision
            result = await system.execute_trade_decision(risky_decision)
            
            # Verify the trade was rejected with sophisticated reasoning
            assert result['status'] == 'REJECTED'
            assert 'HIGH_VOLATILITY_AND_LOW_CONFIDENCE' in result['message']
            assert 'validation' in result
            assert result['validation']['risk_score'] == 0.9
            
            # Verify trade execution manager was NOT called
            mock_components['trade_execution_manager'].execute_trade_decision.assert_not_called()
            
            await system.stop()
    
    @pytest.mark.asyncio
    async def test_sophisticated_context_preservation(self, config, mock_components, sophisticated_decision):
        """Test that all sophisticated analysis context is preserved through the execution chain."""
        system = SystemIntegrator(Config(config))
        
        with patch('core.risk.repository.RiskRepository', return_value=mock_components['risk_repository']), \
             patch('core.analysis.market_data.data_manager.MarketDataManager', return_value=mock_components['market_data_manager']), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_components['ai_risk_analyzer']), \
             patch('core.risk.advanced_risk_manager.AdvancedRiskManager', return_value=mock_components['advanced_risk_manager']), \
             patch('core.analysis.decision.engine.DecisionEngine', return_value=mock_components['decision_engine']), \
             patch('core.execution.trade_execution_manager.TradeExecutionManager', return_value=mock_components['trade_execution_manager']):
            
            await system.initialize()
            await system.start()
            
            # Execute the sophisticated decision
            await system.execute_trade_decision(sophisticated_decision)
            
            # Extract the full context that was passed to execution manager
            call_args = mock_components['trade_execution_manager'].execute_trade_decision.call_args
            context = call_args.kwargs['full_decision_context']
            
            # Verify all sophisticated analysis components are present
            required_keys = [
                'confidence', 'technical_analysis', 'sentiment_analysis', 
                'ai_analysis', 'pattern_analysis', 'multi_timeframe', 
                'volatility', 'market_conditions', 'risk_assessment', 'dynamic_stops'
            ]
            
            for key in required_keys:
                assert key in context, f"Missing key {key} in sophisticated context"
            
            # Verify technical analysis details
            tech_analysis = context['technical_analysis']
            assert tech_analysis['rsi'] == 45.5
            assert tech_analysis['support_level'] == 49500
            assert tech_analysis['trend_strength'] == 0.8
            
            # Verify AI analysis details
            ai_analysis = context['ai_analysis']
            assert ai_analysis['confidence'] == 0.9
            assert ai_analysis['urgency'] == 'normal'
            
            # Verify pattern analysis
            pattern_analysis = context['pattern_analysis']
            assert len(pattern_analysis['patterns']) == 1
            assert pattern_analysis['patterns'][0]['name'] == 'ASCENDING_TRIANGLE'
            assert pattern_analysis['patterns'][0]['reliability'] == 0.85
            
            # Verify dynamic stops from risk management
            dynamic_stops = context['dynamic_stops']
            assert dynamic_stops['stop_loss'] == 49000
            assert dynamic_stops['take_profit'] == 52000
            
            await system.stop()

if __name__ == '__main__':
    pytest.main([__file__])