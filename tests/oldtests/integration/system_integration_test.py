"""
System Integration Testing - Tests the complete trading system integration.

Tests the integration of all system components including exchange, data pipeline,
risk management, decision engine, and AI components.
"""

import unittest
import asyncio
import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta, timezone
from unittest.mock import patch, MagicMock, AsyncMock
from typing import Dict, Any, List, Optional

from config.config import Config
from core.integration.system_integrator import SystemIntegrator
from core.analysis.market_data.data_manager import MarketDataManager
from core.execution.trade_execution_manager import TradeExecutionManager
from core.risk.advanced_risk_manager import AdvancedRiskManager
from core.risk.ai_risk_analyzer import AIRiskAnalyzer
from core.analysis.decision.engine import DecisionEngine
from core.risk.ai_risk_analyzer import AIRiskAnalyzer

@pytest.mark.integration
class TestSystemIntegration:
    """Integration tests for the complete trading system."""
    
    @pytest.fixture
    def config(self):
        """Test configuration fixture."""
        return {
            'paper_trading': True,
            'initial_balance': 10000,
            'commission_rate': 0.001,
            'slippage_factor': 0.0005,
            'trading_loop_interval': 0.1,  # Fast updates for testing
            'watched_symbols': ['BTC/USDT', 'ETH/USDT'],
            'default_timeframe': '1h',
            'exchange': {
                'exchange': 'binance',
                'api_key': 'test_key',
                'secret': 'test_secret',
                'default_leverage': 1
            },
            'risk': {
                'circuit_breaker': {
                    'volatility_threshold': 0.05,
                    'drawdown_threshold': 0.15,
                    'cooldown_period_minutes': 60
                },
                'position_sizing': {
                    'default_risk_per_trade': 0.02,
                    'max_position_size_pct': 0.1
                }
            },
            'ai_risk': {
                'cache_ttl': 300  # 5 minutes
            }
        }
    
    @pytest.fixture
    def mock_market_data_manager(self):
        """Mock market data manager fixture."""
        mock = AsyncMock(spec=MarketDataManager)
        
        # Set up sample data for testing
        sample_price = 50000.0
        
        async def get_current_price(symbol):
            if symbol == 'BTC/USDT':
                return sample_price
            elif symbol == 'ETH/USDT':
                return 3000.0
            return None
        
        async def get_current_price_data(symbol):
            if symbol == 'BTC/USDT':
                return {
                    'price': sample_price,
                    'change_24h': 1.5,
                    'volume_24h': 1000000.0,
                    'high': sample_price * 1.02,
                    'low': sample_price * 0.98,
                    'bid': sample_price * 0.999,
                    'ask': sample_price * 1.001,
                    'timestamp': datetime.now(timezone.utc).isoformat()
                }
            elif symbol == 'ETH/USDT':
                return {
                    'price': 3000.0,
                    'change_24h': 2.5,
                    'volume_24h': 500000.0,
                    'high': 3050.0,
                    'low': 2950.0,
                    'bid': 2999.0,
                    'ask': 3001.0,
                    'timestamp': datetime.now(timezone.utc).isoformat()
                }
            return None
        
        async def get_historical_data(symbol, timeframe='1h', start_date=None, end_date=None, limit=100):
            """Generate sample historical data."""
            dates = pd.date_range(end=datetime.now(), periods=limit, freq=timeframe)
            
            if symbol == 'BTC/USDT':
                base_price = 50000.0
            elif symbol == 'ETH/USDT':
                base_price = 3000.0
            else:
                return None
                
            # Create a realistic price series with some randomness
            price_series = base_price + np.cumsum(np.random.normal(0, base_price * 0.01, limit))
            
            # Create OHLCV dataframe
            df = pd.DataFrame({
                'open': price_series,
                'high': price_series * (1 + np.random.uniform(0, 0.02, limit)),
                'low': price_series * (1 - np.random.uniform(0, 0.02, limit)),
                'close': price_series * (1 + np.random.normal(0, 0.005, limit)),
                'volume': np.random.uniform(100000, 1000000, limit)
            }, index=dates)
            
            # Add some indicators
            df['sma_20'] = df['close'].rolling(window=20).mean()
            df['ema_50'] = df['close'].ewm(span=50).mean()
            
            return df
        
        mock.get_current_price = get_current_price
        mock.get_current_price_data = get_current_price_data
        mock.get_historical_data = get_historical_data
        
        return mock
    
    @pytest.fixture
    def mock_deepseek_api(self):
        """Mock DeepSeek API fixture."""
        mock = AsyncMock(spec=AIRiskAnalyzer)
        
        def generate_completion(messages, **kwargs):
            """Mock response for DeepSeek API."""
            # Check the type of request based on the system prompt
            if any("market regime analysis" in m.get('content', '') for m in messages if m.get('role') == 'system'):
                # Market regime analysis response
                return {
                    "choices": [{
                        "message": {
                            "content": """
                            {
                                "regime": "trending",
                                "confidence": 0.85,
                                "volatility_level": "moderate",
                                "trend_strength": 0.7,
                                "risk_adjustment": 1.2,
                                "description": "Market is in a strong uptrend with moderate volatility",
                                "optimal_strategies": ["momentum", "trend_following"],
                                "position_sizing_recommendation": "normal",
                                "stop_loss_recommendation": "moderate"
                            }
                            """
                        }
                    }]
                }
            elif any("anomaly detection" in m.get('content', '') for m in messages if m.get('role') == 'system'):
                # Anomaly detection response
                return {
                    "choices": [{
                        "message": {
                            "content": """
                            {
                                "anomalies": [],
                                "overall_market_stress": 0.3,
                                "analysis": "No significant anomalies detected in current market conditions."
                            }
                            """
                        }
                    }]
                }
            elif any("position sizing" in m.get('content', '') for m in messages if m.get('role') == 'system'):
                # Position sizing response
                return {
                    "choices": [{
                        "message": {
                            "content": """
                            {
                                "recommended_position_size": 0.05,
                                "recommended_leverage": 1.0,
                                "confidence": 0.8,
                                "reasoning": "Market conditions are favorable with moderate volatility",
                                "risk_factor": 1.2,
                                "stop_loss_distance": "2.5%",
                                "cautions": []
                            }
                            """
                        }
                    }]
                }
            else:
                # Generic response
                return {
                    "choices": [{
                        "message": {
                            "content": "This is a test response from DeepSeek API"
                        }
                    }]
                }
        
        mock.generate_completion = MagicMock(side_effect=generate_completion)
        
        return mock
    
    @pytest.fixture
    def event_queue(self):
        """Event queue for testing."""
        class MockQueue:
            def __init__(self):
                self.events = []
            
            def put(self, event):
                self.events.append(event)
            
            def get_nowait(self):
                if not self.events:
                    raise asyncio.QueueEmpty()
                return self.events.pop(0)
            
            def empty(self):
                return len(self.events) == 0
        
        return MockQueue()
    
    @pytest.mark.asyncio
    async def test_system_initialization(self, config, mock_market_data_manager, mock_deepseek_api, event_queue):
        """Test system initialization."""
        with patch('core.analysis.market_data.data_manager.MarketDataManager', return_value=mock_market_data_manager), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_ai_risk_analyzer):
            
            # Initialize the system integrator
            system = SystemIntegrator(Config(config))
            system.gui_event_queue = event_queue
            
            # Test initialization
            success = await system.initialize()
            
            # Assertions
            assert success is True
            assert system.initialized is True
            assert system.paper_trading is True
            assert system.market_data_manager is not None
            assert system.risk_repository is not None
            assert system.advanced_risk_manager is not None
            assert system.ai_risk_analyzer is not None
            assert system.decision_engine is not None
            assert system.trade_execution_manager is not None
            assert system.deepseek_api is not None
    
    @pytest.mark.asyncio
    async def test_start_stop_cycle(self, config, mock_market_data_manager, mock_deepseek_api, event_queue):
        """Test starting and stopping the trading system."""
        with patch('core.analysis.market_data.data_manager.MarketDataManager', return_value=mock_market_data_manager), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_ai_risk_analyzer):
            
            # Initialize the system integrator
            system = SystemIntegrator(Config(config))
            system.gui_event_queue = event_queue
            
            # Initialize the system
            success = await system.initialize()
            assert success is True
            
            # Start the system
            await system.start()
            assert system.running is True
            
            # Let it run for a short time
            await asyncio.sleep(0.5)
            
            # Stop the system
            await system.stop()
            assert system.running is False
            
            # Check if events were generated
            assert len(event_queue.events) > 0
    
    @pytest.mark.asyncio
    async def test_get_system_status(self, config, mock_market_data_manager, mock_deepseek_api):
        """Test getting system status."""
        with patch('core.analysis.market_data.data_manager.MarketDataManager', return_value=mock_market_data_manager), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_ai_risk_analyzer):
            
            # Initialize the system integrator
            system = SystemIntegrator(Config(config))
            
            # Get status before initialization
            status = await system.get_system_status()
            assert status['initialized'] is False
            assert status['running'] is False
            assert status['paper_trading'] is True
            
            # Initialize and get status
            await system.initialize()
            status = await system.get_system_status()
            assert status['initialized'] is True
            assert 'market_data' in status
            assert 'risk' in status
            assert 'ai' in status
            assert 'exchange' in status
    
    @pytest.mark.asyncio
    async def test_execute_trade_decision(self, config, mock_market_data_manager, mock_deepseek_api):
        """Test executing a trade decision."""
        with patch('core.analysis.market_data.data_manager.MarketDataManager', return_value=mock_market_data_manager), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_ai_risk_analyzer):
            
            # Initialize the system integrator
            system = SystemIntegrator(Config(config))
            
            # Initialize and start the system
            await system.initialize()
            await system.start()
            
            # Create a sample trade decision
            decision = {
                'symbol': 'BTC/USDT',
                'action': 'BUY',
                'price': 50000,
                'confidence': 0.8,
                'strategy': 'test_strategy',
                'risk_level': 'LOW',
                'sentiment_alignment': True
            }
            
            # Execute the decision
            result = await system.execute_trade_decision(decision)
            
            # Assertions
            assert result is not None
            assert 'status' in result
            assert 'risk_validation' in result
            
            # Stop the system
            await system.stop()
    
    @pytest.mark.asyncio
    async def test_paper_trading_setup(self, config, mock_market_data_manager, mock_deepseek_api):
        """Test paper trading setup."""
        with patch('core.analysis.market_data.data_manager.MarketDataManager', return_value=mock_market_data_manager), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_ai_risk_analyzer):
            
            # Initialize the system integrator
            system = SystemIntegrator(Config(config))
            
            # Initialize the system
            await system.initialize()
            
            # Configure for paper trading
            backtest_config = {
                'symbol': 'BTC/USDT',
                'timeframe': '1h',
                'start_date': (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d'),
                'end_date': datetime.now().strftime('%Y-%m-%d'),
                'initial_balance': 10000,
                'commission': 0.001,
                'slippage': 0.0005
            }
            
            success = await system.setup_backtest_environment(backtest_config)
            assert success is True
            
            # Execute a trade in paper trading
            decision = {
                'symbol': 'BTC/USDT',
                'action': 'BUY',
                'price': 50000,
                'confidence': 0.8,
                'strategy': 'test_strategy',
                'risk_level': 'LOW',
                'sentiment_alignment': True
            }
            
            # Start the system
            await system.start()
            
            # Execute the decision
            result = await system.execute_trade_decision(decision)
            assert result is not None
            assert 'status' in result
            
            # Get backtest results
            await asyncio.sleep(0.5)  # Let the system process the trade
            results = await system.get_backtest_results()
            assert results is not None
            
            # Clean up
            await system.stop()


@pytest.mark.integration
class TestEndToEndTrading:
    """End-to-end trading flow tests."""
    
    @pytest.fixture
    def sample_ohlcv_data(self):
        """Generate sample OHLCV data for testing."""
        # Create 100 hours of data
        dates = pd.date_range(end=datetime.now(), periods=100, freq='1h')
        np.random.seed(42)  # For reproducibility
        
        # Create a trending price series with noise
        trend = np.linspace(0, 5, 100)  # Linear uptrend
        noise = np.random.normal(0, 1, 100)  # Random noise
        price = 50000 + 1000 * (trend + noise)  # Scale to realistic BTC prices
        
        # Create OHLCV dataframe
        df = pd.DataFrame({
            'open': price,
            'high': price * (1 + np.random.uniform(0, 0.01, 100)),
            'low': price * (1 - np.random.uniform(0, 0.01, 100)),
            'close': price * (1 + np.random.normal(0, 0.002, 100)),
            'volume': np.random.uniform(500000, 2000000, 100)
        }, index=dates)
        
        return df
    
    @pytest.fixture
    def mock_market_data_manager(self, sample_ohlcv_data):
        """Create mock market data manager with predefined data."""
        mock = AsyncMock(spec=MarketDataManager)
        
        # Define current price behavior
        current_price_index = 0
        
        async def get_current_price(symbol):
            nonlocal current_price_index
            if symbol == 'BTC/USDT':
                if current_price_index < len(sample_ohlcv_data):
                    price = sample_ohlcv_data.iloc[current_price_index]['close']
                    return price
            return None
        
        async def get_current_price_data(symbol):
            nonlocal current_price_index
            if symbol == 'BTC/USDT':
                if current_price_index < len(sample_ohlcv_data):
                    row = sample_ohlcv_data.iloc[current_price_index]
                    current_price_index += 1  # Advance to next candle
                    return {
                        'price': row['close'],
                        'open': row['open'],
                        'high': row['high'],
                        'low': row['low'],
                        'volume': row['volume'],
                        'change_24h': ((row['close'] / sample_ohlcv_data.iloc[max(0, current_price_index-24)]['close']) - 1) * 100,
                        'timestamp': row.name.isoformat()
                    }
            return None
        
        async def get_historical_data(symbol, timeframe='1h', start_date=None, end_date=None, limit=100):
            if symbol == 'BTC/USDT':
                return sample_ohlcv_data.copy()
            return None
        
        mock.get_current_price = get_current_price
        mock.get_current_price_data = get_current_price_data
        mock.get_historical_data = get_historical_data
        
        # Method to reset the current price index for testing
        def reset_price_index():
            nonlocal current_price_index
            current_price_index = 0
            
        mock.reset_price_index = reset_price_index
        
        return mock
    
    @pytest.mark.asyncio
    async def test_end_to_end_trading_cycle(self, config, mock_market_data_manager, mock_deepseek_api):
        """Test a complete end-to-end trading cycle with multiple updates."""
        with patch('core.analysis.market_data.data_manager.MarketDataManager', return_value=mock_market_data_manager), \
             patch('core.risk.ai_risk_analyzer.AIRiskAnalyzer', return_value=mock_ai_risk_analyzer):
            
            # Reset the price index
            mock_market_data_manager.reset_price_index()
            
            # Initialize the system integrator
            system = SystemIntegrator(Config(config))
            
            # Initialize and start the system
            await system.initialize()
            await system.start()
            
            # Run multiple trading cycles
            for _ in range(10):
                # Update market data (this will advance the price)
                market_data = await system._update_market_data()
                
                # Process a trading cycle
                await system._trading_loop.__wrapped__(system)
                
                # Let async operations complete
                await asyncio.sleep(0.1)
            
            # Get the current positions
            positions = []
            if system.trade_execution_manager and hasattr(system.trade_execution_manager, 'position_manager'):
                positions = system.trade_execution_manager.position_manager.list_open_positions()
            
            # Get backtest results
            results = await system.get_backtest_results()
            
            # Clean up
            await system.stop()
            
            # Assertions
            assert results is not None
            # Note: We don't assert specific trading outcomes as they depend on 
            # the decision engine's behavior with the sample data