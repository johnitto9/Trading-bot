"""
Unit Tests for Paper Trading - Tests the paper trading simulation functionality.
"""

import unittest
import asyncio
import pytest
from unittest.mock import patch, MagicMock, AsyncMock
import pandas as pd
import numpy as np
from datetime import datetime, timedelta, timezone

from core.integration.paper_trading import PaperTradingExchange
from core.analysis.market_data.data_manager import MarketDataManager

class TestPaperTradingUnit:
    """Unit tests for the PaperTradingExchange class."""
    
    @pytest.fixture
    def config(self):
        """Test configuration fixture."""
        return {
            'initial_balance': 10000.0,
            'commission_rate': 0.001,
            'slippage_factor': 0.0005,
            'partial_fill_probability': 0.2,
            'execution_delay': 0.01,  # Fast for testing
            'market_impact_factor': 0.0002,
            'slippage_model': 'basic'
        }
    
    @pytest.fixture
    def mock_market_data_manager(self):
        """Mock market data manager fixture."""
        mock = AsyncMock(spec=MarketDataManager)
        
        # Set up price data
        btc_price = 50000.0
        eth_price = 3000.0
        
        async def get_current_price(symbol):
            if symbol == 'BTC/USDT':
                return btc_price
            elif symbol == 'ETH/USDT':
                return eth_price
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
            
            return df
        
        mock.get_current_price = get_current_price
        mock.get_historical_data = get_historical_data
        
        return mock
    
    @pytest.mark.asyncio
    async def test_initialization(self, config, mock_market_data_manager):
        """Test initialization of the paper trading exchange."""
        exchange = PaperTradingExchange(config, mock_market_data_manager)
        
        # Check initial state
        assert exchange.balance == 10000.0
        assert exchange.positions == {}
        assert exchange.open_orders == {}
        assert exchange.order_history == []
        assert exchange.trade_history == []
        assert exchange.commission_rate == 0.001
        assert exchange.slippage_factor == 0.0005
    
    @pytest.mark.asyncio
    async def test_get_balance(self, config, mock_market_data_manager):
        """Test getting account balance."""
        exchange = PaperTradingExchange(config, mock_market_data_manager)
        
        # Get initial balance
        balance = await exchange.get_balance()
        
        # Assertions
        assert balance['balance'] == 10000.0
        assert balance['equity'] == 10000.0
        assert balance['positions'] == 0
        assert balance['open_orders'] == 0
    
    @pytest.mark.asyncio
    async def test_create_market_order(self, config, mock_market_data_manager):
        """Test creating a market order."""
        exchange = PaperTradingExchange(config, mock_market_data_manager)
        
        # Create a market buy order
        order = await exchange.create_order(
            symbol='BTC/USDT',
            order_type='MARKET',
            side='BUY',
            amount=0.1
        )
        
        # Assertions
        assert order['symbol'] == 'BTC/USDT'
        assert order['type'] == 'MARKET'
        assert order['side'] == 'BUY'
        assert order['amount'] == 0.1
        assert order['status'] in ['closed', 'partially_filled']
        assert order['filled'] > 0
        
        # Check balance was updated
        balance = await exchange.get_balance()
        assert balance['balance'] < 10000.0  # Balance should decrease after buy
        
        # Check position was updated
        assert 'BTC/USDT' in exchange.positions
        assert exchange.positions['BTC/USDT']['size'] > 0
        
        # Check order is in history
        assert len(exchange.order_history) == 1
        assert len(exchange.trade_history) == 1
    
    @pytest.mark.asyncio
    async def test_create_limit_order(self, config, mock_market_data_manager):
        """Test creating a limit order."""
        exchange = PaperTradingExchange(config, mock_market_data_manager)
        
        # Create a limit buy order below current price
        current_price = await mock_market_data_manager.get_current_price('BTC/USDT')
        limit_price = current_price * 0.98  # 2% below current price
        
        order = await exchange.create_order(
            symbol='BTC/USDT',
            order_type='LIMIT',
            side='BUY',
            amount=0.1,
            price=limit_price
        )
        
        # Assertions
        assert order['symbol'] == 'BTC/USDT'
        assert order['type'] == 'LIMIT'
        assert order['side'] == 'BUY'
        assert order['amount'] == 0.1
        assert order['price'] == limit_price
        assert order['status'] == 'open'
        assert order['filled'] == 0.0
        
        # Check order is in open orders
        assert len(exchange.open_orders) == 1
        assert order['id'] in exchange.open_orders
        
        # Check balance is not yet updated (limit order not filled)
        balance = await exchange.get_balance()
        assert balance['balance'] == 10000.0
        
        # Simulate market price drop to trigger the limit order
        price_updates = {'BTC/USDT': limit_price * 0.99}
        await exchange.update_market(price_updates)
        
        # Check if order is filled
        updated_order = await exchange.fetch_order(order['id'])
        if updated_order['status'] == 'closed':
            # Order was filled
            assert updated_order['filled'] == 0.1
            assert 'BTC/USDT' in exchange.positions
            assert exchange.positions['BTC/USDT']['size'] > 0
            
            # Check balance was updated
            balance = await exchange.get_balance()
            assert balance['balance'] < 10000.0
        
        # Check order is in history regardless of fill status
        assert len(exchange.order_history) == 1
    
    @pytest.mark.asyncio
    async def test_cancel_order(self, config, mock_market_data_manager):
        """Test canceling an order."""
        exchange = PaperTradingExchange(config, mock_market_data_manager)
        
        # Create a limit order
        order = await exchange.create_order(
            symbol='BTC/USDT',
            order_type='LIMIT',
            side='BUY',
            amount=0.1,
            price=49000.0  # Below current price
        )
        
        # Cancel the order
        cancel_result = await exchange.cancel_order(order['id'])
        
        # Assertions
        assert cancel_result['status'] == 'canceled'
        assert cancel_result['id'] == order['id']
        
        # Check order is no longer in open orders
        assert len(exchange.open_orders) == 0
        
        # Check order status
        order = await exchange.fetch_order(order['id'])
        assert order['status'] == 'canceled'
    
    @pytest.mark.asyncio
    async def test_complete_trade_cycle(self, config, mock_market_data_manager):
        """Test a complete trade cycle (buy and sell)."""
        exchange = PaperTradingExchange(config, mock_market_data_manager)
        initial_balance = 10000.0
        
        # 1. Create a buy order
        buy_order = await exchange.create_order(
            symbol='BTC/USDT',
            order_type='MARKET',
            side='BUY',
            amount=0.1
        )
        
        # Check position was created
        assert 'BTC/USDT' in exchange.positions
        buy_position = exchange.positions['BTC/USDT']
        assert buy_position['size'] > 0
        entry_price = buy_position['entry_price']
        
        # 2. Create a sell order to close position
        sell_order = await exchange.create_order(
            symbol='BTC/USDT',
            order_type='MARKET',
            side='SELL',
            amount=buy_position['size']  # Sell exactly what we bought
        )
        
        # Assertions
        assert sell_order['status'] in ['closed', 'partially_filled']
        assert sell_order['filled'] > 0
        
        # Check position should be closed or nearly closed
        if 'BTC/USDT' in exchange.positions:
            assert abs(exchange.positions['BTC/USDT']['size']) < 0.0001
        
        # Check realized PnL was tracked
        realized_pnl = 0
        if 'BTC/USDT' in exchange.positions:
            realized_pnl = exchange.positions['BTC/USDT']['realized_pnl']
        
        # Check final balance reflects commissions and any PnL
        final_balance = await exchange.get_balance()
        assert abs(final_balance['balance'] - (initial_balance + realized_pnl)) < 0.01
        
        # Check trade history
        assert len(exchange.trade_history) == 2  # Buy and sell
    
    @pytest.mark.asyncio
    async def test_trigger_order(self, config, mock_market_data_manager):
        """Test creating and triggering a stop loss order."""
        exchange = PaperTradingExchange(config, mock_market_data_manager)
        
        # 1. Create a buy position
        await exchange.create_order(
            symbol='BTC/USDT',
            order_type='MARKET',
            side='BUY',
            amount=0.1
        )
        
        # Get current position
        position = exchange.positions['BTC/USDT']
        entry_price = position['entry_price']
        
        # 2. Create a stop loss 5% below entry
        stop_price = entry_price * 0.95
        stop_loss_order = await exchange.create_trigger_order(
            symbol='BTC/USDT',
            side='SELL',
            amount=position['size'],
            trigger_price=stop_price,
            order_type='MARKET',
            stop_loss=True
        )
        
        # Check stop loss order was created
        assert stop_loss_order['id'] in exchange.open_orders
        assert stop_loss_order['status'] == 'open'
        assert stop_loss_order['stop_loss'] is True
        
        # 3. Simulate price drop to trigger stop loss
        price_updates = {'BTC/USDT': stop_price * 0.99}
        await exchange.update_market(price_updates)
        
        # Check if stop loss was triggered
        assert stop_loss_order['id'] not in exchange.open_orders
        
        # Check position should have been closed
        if 'BTC/USDT' in exchange.positions:
            assert abs(exchange.positions['BTC/USDT']['size']) < 0.0001
        
        # Check trade history
        assert len(exchange.trade_history) >= 2  # Initial buy and stop loss sell
    
    @pytest.mark.asyncio
    async def test_realistic_slippage(self, config, mock_market_data_manager):
        """Test realistic slippage implementation."""
        # Test different slippage models
        configs = [
            {'slippage_model': 'basic', 'slippage_factor': 0.001},
            {'slippage_model': 'volatility', 'slippage_factor': 0.001},
            {'slippage_model': 'market_impact', 'slippage_factor': 0.001, 'market_impact_factor': 0.001}
        ]
        
        for test_config in configs:
            # Use the base config but override slippage settings
            test_config = {**config, **test_config}
            exchange = PaperTradingExchange(test_config, mock_market_data_manager)
            
            # Load historical data to calculate volatility for slippage
            await exchange.load_historical_data(
                symbol='BTC/USDT',
                timeframe='1h',
                start_date=(datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d'),
                end_date=datetime.now().strftime('%Y-%m-%d')
            )
            
            # Create market orders with different sizes
            small_order = await exchange.create_order(
                symbol='BTC/USDT',
                order_type='MARKET',
                side='BUY',
                amount=0.01  # Small order
            )
            
            # Reset balance
            exchange.balance = 10000.0
            
            large_order = await exchange.create_order(
                symbol='BTC/USDT',
                order_type='MARKET',
                side='BUY',
                amount=0.5  # Larger order
            )
            
            # Check if larger orders have more slippage
            if test_config['slippage_model'] == 'market_impact':
                # Market impact model should show more slippage for larger orders
                current_price = await mock_market_data_manager.get_current_price('BTC/USDT')
                small_slippage = (small_order['price'] / current_price) - 1
                large_slippage = (large_order['price'] / current_price) - 1
                
                # Larger orders should have more slippage
                assert abs(large_slippage) >= abs(small_slippage)