"""
Unit Tests for SystemIntegrator - Tests the central integration manager component.
"""

import unittest
import asyncio
import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from typing import Dict, Any, List, Optional

from config.config import Config
from core.integration.system_integrator import SystemIntegrator

class TestSystemIntegratorUnit:
    """Unit tests for the SystemIntegrator class."""
    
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
        """Set up mocked components for testing."""
        mocks = {
            'market_data_manager': AsyncMock(),
            'risk_repository': AsyncMock(),
            'advanced_risk_manager': AsyncMock(),
            'ai_risk_analyzer': AsyncMock(),
            'decision_engine': AsyncMock(),
            'trade_execution_manager': AsyncMock(),
            'deepseek_api': MagicMock()
        }
        
        # Set up some specific behaviors
        mocks['market_data_manager'].get_current_price.return_value = 50000
        mocks['market_data_manager'].get_current_price_data.return_value = {
            'price': 50000,
            'change_24h': 1.5,
            'volume_24h': 1000000
        }
        
        mocks['advanced_risk_manager'].evaluate_market_risk.return_value = {
            'risk_level': 'LOW',
            'circuit_breaker_active': False,
            'recommended_actions': ['NORMAL_TRADING']
        }
        
        mocks['decision_engine'].analyze_market.return_value = []
        
        mocks['trade_execution_manager'].get_balance.return_value = {
            'balance': 10000,
            'equity': 10000
        }
        
        return mocks
    
    @pytest.mark.asyncio
    async def test_initialization(self, config, mock_components):
        """Test the initialization of the SystemIntegrator."""
        # Create a system integrator
        system = SystemIntegrator(Config(config))
        
        # Patch all component initializations
        with patch('core.risk.repository.RiskRepository', return_value=mock_components['risk_repository']), \
             patch('core.analysis.market_data.data_manager.MarketDataManager', return_value=mock_components['market_data_manager']), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_components['ai_risk_analyzer']), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_components['ai_risk_analyzer']), \
             patch('core.risk.advanced_risk_manager.AdvancedRiskManager', return_value=mock_components['advanced_risk_manager']), \
             patch('core.analysis.decision.engine.DecisionEngine', return_value=mock_components['decision_engine']), \
             patch('core.execution.trade_execution_manager.TradeExecutionManager', return_value=mock_components['trade_execution_manager']):
            
            # Initialize the system
            success = await system.initialize()
            
            # Assertions
            assert success is True
            assert system.initialized is True
            assert system.market_data_manager is mock_components['market_data_manager']
            assert system.risk_repository is mock_components['risk_repository']
            assert system.advanced_risk_manager is mock_components['advanced_risk_manager']
            assert system.ai_risk_analyzer is mock_components['ai_risk_analyzer']
            assert system.decision_engine is mock_components['decision_engine']
            assert system.trade_execution_manager is mock_components['trade_execution_manager']
            assert system.deepseek_api is mock_components['deepseek_api']
    
    @pytest.mark.asyncio
    async def test_start_stop(self, config, mock_components):
        """Test starting and stopping the system."""
        # Create a system integrator
        system = SystemIntegrator(Config(config))
        
        # Patch all components
        with patch('core.risk.repository.RiskRepository', return_value=mock_components['risk_repository']), \
             patch('core.analysis.market_data.data_manager.MarketDataManager', return_value=mock_components['market_data_manager']), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_components['ai_risk_analyzer']), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_components['ai_risk_analyzer']), \
             patch('core.risk.advanced_risk_manager.AdvancedRiskManager', return_value=mock_components['advanced_risk_manager']), \
             patch('core.analysis.decision.engine.DecisionEngine', return_value=mock_components['decision_engine']), \
             patch('core.execution.trade_execution_manager.TradeExecutionManager', return_value=mock_components['trade_execution_manager']):
            
            # Initialize the system
            await system.initialize()
            
            # Start the system
            await system.start()
            assert system.running is True
            
            # Stop the system
            await system.stop()
            assert system.running is False
    
    @pytest.mark.asyncio
    async def test_execute_trade_decision(self, config, mock_components):
        """Test executing a trade decision."""
        # Configure mock responses
        mock_components['advanced_risk_manager'].validate_new_position.return_value = {
            'is_valid': True,
            'position_size': 0.1,
            'stop_loss': 49000,
            'take_profit': 52000
        }
        
        mock_components['trade_execution_manager'].execute_trade_decision.return_value = {
            'status': 'ORDER_EXECUTED',
            'order_id': 'test_order_1',
            'position_id': 'test_position_1'
        }
        
        # Create a system integrator
        system = SystemIntegrator(Config(config))
        
        # Patch all components
        with patch('core.risk.repository.RiskRepository', return_value=mock_components['risk_repository']), \
             patch('core.analysis.market_data.data_manager.MarketDataManager', return_value=mock_components['market_data_manager']), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_components['ai_risk_analyzer']), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_components['ai_risk_analyzer']), \
             patch('core.risk.advanced_risk_manager.AdvancedRiskManager', return_value=mock_components['advanced_risk_manager']), \
             patch('core.analysis.decision.engine.DecisionEngine', return_value=mock_components['decision_engine']), \
             patch('core.execution.trade_execution_manager.TradeExecutionManager', return_value=mock_components['trade_execution_manager']):
            
            # Initialize and start the system
            await system.initialize()
            await system.start()
            
            # Create a test decision
            decision = {
                'symbol': 'BTC/USDT',
                'action': 'BUY',
                'price': 50000,
                'confidence': 0.8,
                'strategy': 'test_strategy',
                'risk_level': 'LOW'
            }
            
            # Execute the decision
            result = await system.execute_trade_decision(decision)
            
            # Assertions
            assert result['status'] == 'ORDER_EXECUTED'
            assert result['order_id'] == 'test_order_1'
            assert result['position_id'] == 'test_position_1'
            assert 'risk_validation' in result
            
            # Verify the validation and execution calls
            mock_components['advanced_risk_manager'].validate_new_position.assert_called_once()
            mock_components['trade_execution_manager'].execute_trade_decision.assert_called_once()
            
            # Stop the system
            await system.stop()
    
    @pytest.mark.asyncio
    async def test_risk_rejection(self, config, mock_components):
        """Test risk management rejecting a trade."""
        # Configure mock responses for risk rejection
        mock_components['advanced_risk_manager'].validate_new_position.return_value = {
            'is_valid': False,
            'reason': 'CIRCUIT_BREAKER_ACTIVE'
        }
        
        # Create a system integrator
        system = SystemIntegrator(Config(config))
        
        # Patch all components
        with patch('core.risk.repository.RiskRepository', return_value=mock_components['risk_repository']), \
             patch('core.analysis.market_data.data_manager.MarketDataManager', return_value=mock_components['market_data_manager']), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_components['ai_risk_analyzer']), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_components['ai_risk_analyzer']), \
             patch('core.risk.advanced_risk_manager.AdvancedRiskManager', return_value=mock_components['advanced_risk_manager']), \
             patch('core.analysis.decision.engine.DecisionEngine', return_value=mock_components['decision_engine']), \
             patch('core.execution.trade_execution_manager.TradeExecutionManager', return_value=mock_components['trade_execution_manager']):
            
            # Initialize and start the system
            await system.initialize()
            await system.start()
            
            # Create a test decision
            decision = {
                'symbol': 'BTC/USDT',
                'action': 'BUY',
                'price': 50000,
                'confidence': 0.8,
                'strategy': 'test_strategy',
                'risk_level': 'LOW'
            }
            
            # Execute the decision
            result = await system.execute_trade_decision(decision)
            
            # Assertions
            assert result['status'] == 'REJECTED'
            assert 'validation' in result
            assert result['validation']['is_valid'] is False
            assert result['validation']['reason'] == 'CIRCUIT_BREAKER_ACTIVE'
            
            # Verify no trade execution happened
            mock_components['advanced_risk_manager'].validate_new_position.assert_called_once()
            mock_components['trade_execution_manager'].execute_trade_decision.assert_not_called()
            
            # Stop the system
            await system.stop()
    
    @pytest.mark.asyncio
    async def test_trading_loop(self, config, mock_components):
        """Test the trading loop functionality."""
        # Configure mock for decision engine to return a trade signal
        mock_components['decision_engine'].analyze_market.return_value = [{
            'symbol': 'BTC/USDT',
            'action': 'BUY',
            'price': 50000,
            'confidence': 0.9,
            'strategy': 'momentum',
            'risk_level': 'LOW'
        }]
        
        # Configure risk validation to approve
        mock_components['advanced_risk_manager'].validate_new_position.return_value = {
            'is_valid': True,
            'position_size': 0.2,
            'stop_loss': 48000,
            'take_profit': 54000
        }
        
        # Configure execution result
        mock_components['trade_execution_manager'].execute_trade_decision.return_value = {
            'status': 'ORDER_EXECUTED',
            'order_id': 'test_order_1',
            'position_id': 'test_position_1'
        }
        
        # Create a system integrator
        system = SystemIntegrator(Config(config))
        
        # Replace the actual trading loop with our test function
        original_trading_loop = system._trading_loop
        
        async def test_loop_iteration():
            # Only run one iteration then exit
            await original_trading_loop.__wrapped__(system)
            system.running = False  # Stop after one iteration
        
        system._trading_loop = test_loop_iteration
        
        # Patch all components
        with patch('core.risk.repository.RiskRepository', return_value=mock_components['risk_repository']), \
             patch('core.analysis.market_data.data_manager.MarketDataManager', return_value=mock_components['market_data_manager']), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_components['ai_risk_analyzer']), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_components['ai_risk_analyzer']), \
             patch('core.risk.advanced_risk_manager.AdvancedRiskManager', return_value=mock_components['advanced_risk_manager']), \
             patch('core.analysis.decision.engine.DecisionEngine', return_value=mock_components['decision_engine']), \
             patch('core.execution.trade_execution_manager.TradeExecutionManager', return_value=mock_components['trade_execution_manager']):
            
            # Initialize and start the system
            await system.initialize()
            await system.start()
            
            # Wait for the test loop to complete
            await asyncio.sleep(0.5)
            
            # Verify the expected flow of calls
            mock_components['market_data_manager'].get_current_price_data.assert_called()
            mock_components['advanced_risk_manager'].evaluate_market_risk.assert_called_once()
            mock_components['decision_engine'].analyze_market.assert_called_once()
            mock_components['advanced_risk_manager'].validate_new_position.assert_called_once()
            mock_components['trade_execution_manager'].execute_trade_decision.assert_called_once()
            
            # Clean up
            await system.stop()
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_active(self, config, mock_components):
        """Test trading loop behavior when circuit breaker is active."""
        # Configure circuit breaker to be active
        mock_components['advanced_risk_manager'].evaluate_market_risk.return_value = {
            'risk_level': 'CRITICAL',
            'circuit_breaker_active': True,
            'circuit_breaker_status': {
                'is_triggered': True,
                'triggered_reasons': ['Volatility extreme detected: 6.5%'],
                'time_remaining_minutes': 45.0
            },
            'recommended_actions': ['PAUSE_TRADING', 'CLOSE_ALL_POSITIONS']
        }
        
        # Create a system integrator
        system = SystemIntegrator(Config(config))
        
        # Replace the actual trading loop with our test function
        original_trading_loop = system._trading_loop
        
        async def test_loop_iteration():
            # Only run one iteration then exit
            await original_trading_loop.__wrapped__(system)
            system.running = False  # Stop after one iteration
        
        system._trading_loop = test_loop_iteration
        
        # Patch all components
        with patch('core.risk.repository.RiskRepository', return_value=mock_components['risk_repository']), \
             patch('core.analysis.market_data.data_manager.MarketDataManager', return_value=mock_components['market_data_manager']), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_components['ai_risk_analyzer']), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_components['ai_risk_analyzer']), \
             patch('core.risk.advanced_risk_manager.AdvancedRiskManager', return_value=mock_components['advanced_risk_manager']), \
             patch('core.analysis.decision.engine.DecisionEngine', return_value=mock_components['decision_engine']), \
             patch('core.execution.trade_execution_manager.TradeExecutionManager', return_value=mock_components['trade_execution_manager']):
            
            # Initialize and start the system
            await system.initialize()
            await system.start()
            
            # Wait for the test loop to complete
            await asyncio.sleep(0.5)
            
            # Verify the circuit breaker path
            mock_components['advanced_risk_manager'].evaluate_market_risk.assert_called_once()
            # Should not proceed to decision engine when circuit breaker is active
            mock_components['decision_engine'].analyze_market.assert_not_called()
            
            # Clean up
            await system.stop()
    
    @pytest.mark.asyncio
    async def test_paper_trading_mode(self, config, mock_components):
        """Test the paper trading mode configuration."""
        # Create a system integrator with paper trading enabled
        paper_config = config.copy()
        paper_config['paper_trading'] = True
        system = SystemIntegrator(Config(paper_config))
        
        # Patch all components
        with patch('core.risk.repository.RiskRepository', return_value=mock_components['risk_repository']), \
             patch('core.analysis.market_data.data_manager.MarketDataManager', return_value=mock_components['market_data_manager']), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_components['ai_risk_analyzer']), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_components['ai_risk_analyzer']), \
             patch('core.risk.advanced_risk_manager.AdvancedRiskManager', return_value=mock_components['advanced_risk_manager']), \
             patch('core.analysis.decision.engine.DecisionEngine', return_value=mock_components['decision_engine']), \
             patch('core.execution.trade_execution_manager.TradeExecutionManager', return_value=mock_components['trade_execution_manager']):
            
            # Initialize the system
            await system.initialize()
            
            # Verify paper trading is enabled
            assert system.paper_trading is True
            
            # Change to live trading (should be blocked while running)
            await system.start()
            success = await system.enable_paper_trading(False)
            assert success is False  # Should fail because system is running
            
            # Stop the system and try again
            await system.stop()
            success = await system.enable_paper_trading(False)
            assert success is True
            assert system.paper_trading is False
            
            # Initialize and enable paper trading again
            await system.reset()
            success = await system.enable_paper_trading(True)
            assert success is True
            assert system.paper_trading is True