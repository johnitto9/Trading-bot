"""
Paper Trading Implementation - Provides simulated trading functionality.

This module implements a paper trading environment that simulates real trading
without making actual exchange API calls. It simulates order execution, 
fills, slippage, and position management for testing strategies.
"""

import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Tuple, Union
import pandas as pd
import numpy as np

from core.exchange.adapters.base_adapter import BaseExchangeAdapter
from core.analysis.market_data.data_manager import MarketDataManager
from utils.logger.base_logger import setup_module_logger
from utils.logger.metric_logger import MetricLogger

logger = setup_module_logger('paper_trading')
metrics = MetricLogger('paper_trading')

class PaperTradingExchange(BaseExchangeAdapter):
    """
    Simulated exchange adapter for paper trading.
    Implements BaseExchangeAdapter interface to simulate real exchange behavior.
    """
    
    def __init__(self, config: Dict[str, Any], market_data_manager: MarketDataManager):
        """
        Initialize the paper trading exchange.
        
        Args:
            config: Exchange configuration
            market_data_manager: Market data manager for price information
        """
        super().__init__(config)
        self.market_data_manager = market_data_manager
        
        # Initialize paper trading state
        self.balance = config.get('initial_balance', 10000.0)
        self.positions = {}
        self.open_orders = {}
        self.order_history = []
        self.trade_history = []
        
        # Configure simulation parameters
        self.slippage_model = config.get('slippage_model', 'basic')
        self.slippage_factor = config.get('slippage_factor', 0.0005)  # 0.05% by default
        self.commission_rate = config.get('commission_rate', 0.001)  # 0.1% by default
        self.partial_fill_probability = config.get('partial_fill_probability', 0.2)
        self.execution_delay = config.get('execution_delay', 0.5)  # Seconds
        self.market_impact_factor = config.get('market_impact_factor', 0.0002)
        
        # Volatility data for realistic execution
        self.volatility_data = {}
        self.volume_data = {}
        
        logger.info(f"Paper trading exchange initialized with ${self.balance} balance")
        metrics.increment('paper_trading_initialized')
    
    async def connect(self) -> bool:
        """Connect to the simulated exchange."""
        logger.info("Paper trading exchange connected")
        return True
    
    async def disconnect(self) -> bool:
        """Disconnect from the simulated exchange."""
        logger.info("Paper trading exchange disconnected")
        return True
    
    async def get_balance(self) -> Dict[str, Any]:
        """Get the current account balance."""
        # Calculate equity including unrealized P&L
        equity = self.balance
        for symbol, position in self.positions.items():
            if position['size'] == 0:
                continue
                
            current_price = await self.market_data_manager.get_current_price(symbol)
            if current_price:
                unrealized_pnl = self._calculate_pnl(
                    symbol, 
                    position['size'], 
                    position['entry_price'], 
                    current_price
                )
                equity += unrealized_pnl
        
        return {
            'balance': self.balance,
            'equity': equity,
            'positions': len(self.positions),
            'open_orders': len(self.open_orders)
        }
    
    async def get_open_orders(self, symbol: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get open orders, optionally filtered by symbol."""
        if symbol:
            return [order for order in self.open_orders.values() if order['symbol'] == symbol]
        else:
            return list(self.open_orders.values())
    
    async def create_order(self, 
                      symbol: str, 
                      order_type: str, 
                      side: str, 
                      amount: float,
                      price: Optional[float] = None,
                      params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Create a simulated order.
        
        Args:
            symbol: Trading pair
            order_type: Order type (limit, market)
            side: Buy or sell
            amount: Order quantity
            price: Order price (optional for market orders)
            params: Additional parameters
            
        Returns:
            Order information
        """
        # Generate order ID
        order_id = f"paper_{int(time.time() * 1000)}_{len(self.order_history)}"
        timestamp = datetime.now(timezone.utc).isoformat()
        
        # For market orders, get current price
        if order_type.upper() == 'MARKET' or not price:
            current_price = await self.market_data_manager.get_current_price(symbol)
            if not current_price:
                logger.error(f"Failed to get current price for {symbol}")
                return {
                    'status': 'error',
                    'error': f"No price data available for {symbol}"
                }
            price = current_price
        
        # Create the order
        order = {
            'id': order_id,
            'symbol': symbol,
            'type': order_type.upper(),
            'side': side.upper(),
            'price': price,
            'amount': amount,
            'filled': 0.0,
            'remaining': amount,
            'cost': 0.0,
            'status': 'open',
            'timestamp': timestamp,
            'params': params or {}
        }
        
        # For market orders, execute immediately
        if order_type.upper() == 'MARKET':
            # Add execution delay to simulate network and exchange processing
            await asyncio.sleep(self.execution_delay)
            
            # Apply slippage to get execution price
            execution_price = self._apply_slippage(symbol, price, side, amount)
            
            # Check if we'd get a partial fill
            filled_amount, filled_price = self._simulate_fill(symbol, amount, execution_price, side)
            
            # Calculate commission
            commission = filled_amount * filled_price * self.commission_rate
            
            # Update order
            order['filled'] = filled_amount
            order['remaining'] = amount - filled_amount
            order['price'] = filled_price
            order['cost'] = filled_amount * filled_price
            order['commission'] = commission
            order['status'] = 'closed' if order['filled'] == amount else 'partially_filled'
            
            # Update position
            self._update_position(symbol, side, filled_amount, filled_price, commission)
            
            # Update balance
            total_cost = order['cost'] + commission
            if side.upper() == 'BUY':
                self.balance -= total_cost
            else:
                self.balance += order['cost'] - commission
            
            # Record the trade
            self.trade_history.append({
                'order_id': order_id,
                'symbol': symbol,
                'side': side.upper(),
                'amount': filled_amount,
                'price': filled_price,
                'cost': order['cost'],
                'commission': commission,
                'timestamp': timestamp
            })
            
            # If partially filled, add to open orders
            if order['status'] == 'partially_filled':
                self.open_orders[order_id] = order
            
            logger.info(f"Market order executed: {side.upper()} {filled_amount} {symbol} at {filled_price}")
            
        else:
            # For limit orders, add to open orders
            self.open_orders[order_id] = order
            logger.info(f"Limit order created: {side.upper()} {amount} {symbol} at {price}")
        
        # Add to order history
        self.order_history.append(order)
        
        return order
    
    async def cancel_order(self, order_id: str, symbol: Optional[str] = None) -> Dict[str, Any]:
        """Cancel an open order."""
        if order_id not in self.open_orders:
            return {
                'status': 'error',
                'error': f"Order {order_id} not found"
            }
        
        order = self.open_orders[order_id]
        order['status'] = 'canceled'
        
        # Remove from open orders
        del self.open_orders[order_id]
        
        logger.info(f"Order {order_id} canceled")
        
        return {
            'id': order_id,
            'status': 'canceled',
            'symbol': order['symbol']
        }
    
    async def fetch_order(self, order_id: str, symbol: Optional[str] = None) -> Dict[str, Any]:
        """Fetch order details by ID."""
        # Check open orders first
        if order_id in self.open_orders:
            return self.open_orders[order_id]
        
        # Check order history
        for order in self.order_history:
            if order['id'] == order_id:
                return order
        
        return {
            'status': 'error',
            'error': f"Order {order_id} not found"
        }
    
    async def create_trigger_order(self, 
                             symbol: str,
                             side: str,
                             amount: float,
                             trigger_price: float,
                             order_type: str = 'MARKET',
                             price: Optional[float] = None,
                             stop_loss: bool = True) -> Dict[str, Any]:
        """Create a trigger order (stop loss or take profit)."""
        # Generate order ID
        order_id = f"paper_trigger_{int(time.time() * 1000)}_{len(self.order_history)}"
        timestamp = datetime.now(timezone.utc).isoformat()
        
        # Create the trigger order
        trigger_order = {
            'id': order_id,
            'symbol': symbol,
            'type': 'TRIGGER_' + order_type,
            'side': side.upper(),
            'amount': amount,
            'trigger_price': trigger_price,
            'price': price,  # Limit price if applicable
            'filled': 0.0,
            'remaining': amount,
            'status': 'open',
            'stop_loss': stop_loss,  # True for stop loss, False for take profit
            'timestamp': timestamp
        }
        
        # Add to open orders
        self.open_orders[order_id] = trigger_order
        
        # Add to order history
        self.order_history.append(trigger_order)
        
        logger.info(f"Trigger order created: {side.upper()} {amount} {symbol} at {trigger_price}")
        
        return trigger_order
    
    async def update_market(self, price_updates: Dict[str, float]) -> None:
        """
        Update market prices and process any triggered orders.
        
        Args:
            price_updates: Dictionary mapping symbols to updated prices
        """
        try:
            # Process open orders based on new prices
            triggered_orders = []
            
            for order_id, order in list(self.open_orders.items()):
                symbol = order['symbol']
                
                if symbol not in price_updates:
                    continue
                    
                new_price = price_updates[symbol]
                
                # Check if limit orders can be filled
                if order['type'] == 'LIMIT':
                    if (order['side'] == 'BUY' and new_price <= order['price']) or \
                       (order['side'] == 'SELL' and new_price >= order['price']):
                        # Can be filled
                        filled_amount, filled_price = self._simulate_fill(
                            symbol, order['remaining'], order['price'], order['side']
                        )
                        
                        await self._process_order_fill(order, filled_amount, filled_price)
                        
                        if order['status'] == 'closed':
                            # Remove from open orders if fully filled
                            del self.open_orders[order_id]
                
                # Check if trigger orders should be activated
                elif 'TRIGGER' in order['type']:
                    # Stop loss trigger condition
                    if order['stop_loss'] and (
                        (order['side'] == 'SELL' and new_price <= order['trigger_price']) or
                        (order['side'] == 'BUY' and new_price >= order['trigger_price'])
                    ):
                        triggered_orders.append(order)
                        
                    # Take profit trigger condition
                    elif not order['stop_loss'] and (
                        (order['side'] == 'SELL' and new_price >= order['trigger_price']) or
                        (order['side'] == 'BUY' and new_price <= order['trigger_price'])
                    ):
                        triggered_orders.append(order)
            
            # Process triggered orders
            for order in triggered_orders:
                order_id = order['id']
                
                # Update order status
                order['status'] = 'triggered'
                
                # Remove from open orders
                if order_id in self.open_orders:
                    del self.open_orders[order_id]
                
                # Create a new order to execute the triggered order
                if order['type'] == 'TRIGGER_MARKET':
                    # Execute as market order
                    await self.create_order(
                        symbol=order['symbol'],
                        order_type='MARKET',
                        side=order['side'],
                        amount=order['amount']
                    )
                elif order['type'] == 'TRIGGER_LIMIT' and order['price']:
                    # Execute as limit order
                    await self.create_order(
                        symbol=order['symbol'],
                        order_type='LIMIT',
                        side=order['side'],
                        amount=order['amount'],
                        price=order['price']
                    )
                
                logger.info(f"Trigger order {order_id} activated")
        
        except Exception as e:
            logger.error(f"Error updating market prices: {str(e)}")
    
    async def get_positions(self) -> List[Dict[str, Any]]:
        """Get all open positions."""
        positions = []
        
        for symbol, position in self.positions.items():
            if position['size'] == 0:
                continue
                
            # Get current price
            current_price = await self.market_data_manager.get_current_price(symbol)
            
            # Calculate unrealized P&L
            unrealized_pnl = 0
            if current_price:
                unrealized_pnl = self._calculate_pnl(
                    symbol, 
                    position['size'], 
                    position['entry_price'], 
                    current_price
                )
            
            positions.append({
                'symbol': symbol,
                'size': position['size'],
                'side': 'LONG' if position['size'] > 0 else 'SHORT',
                'entry_price': position['entry_price'],
                'current_price': current_price,
                'unrealized_pnl': unrealized_pnl,
                'realized_pnl': position['realized_pnl'],
                'timestamp': position['timestamp']
            })
        
        return positions
    
    async def get_trade_history(self) -> List[Dict[str, Any]]:
        """Get trade execution history."""
        return self.trade_history
    
    async def set_leverage(self, symbol: str, leverage: float) -> Dict[str, Any]:
        """Set leverage for a symbol (simulation only)."""
        logger.info(f"Setting leverage for {symbol} to {leverage}x (simulated)")
        return {
            'symbol': symbol,
            'leverage': leverage,
            'status': 'ok'
        }
    
    async def load_historical_data(self, symbol: str, timeframe: str, start_date: str, end_date: str) -> None:
        """Load historical data for backtesting."""
        try:
            # Load historical OHLCV data
            ohlcv_data = await self.market_data_manager.get_historical_data(
                symbol=symbol,
                timeframe=timeframe,
                start_date=start_date,
                end_date=end_date
            )
            
            if ohlcv_data is None or len(ohlcv_data) == 0:
                logger.error(f"No historical data available for {symbol}")
                return
                
            # Calculate and store volatility for realistic slippage simulation
            if isinstance(ohlcv_data, pd.DataFrame):
                # Calculate rolling volatility (standard deviation of returns)
                returns = ohlcv_data['close'].pct_change().dropna()
                volatility = returns.rolling(window=20).std().fillna(0.02)  # Default to 2%
                self.volatility_data[symbol] = volatility.to_dict()
                
                # Store volume data for liquidity simulation
                if 'volume' in ohlcv_data.columns:
                    volume = ohlcv_data['volume']
                    avg_volume = volume.rolling(window=20).mean().fillna(volume.mean())
                    self.volume_data[symbol] = avg_volume.to_dict()
            
            logger.info(f"Loaded historical data for {symbol} from {start_date} to {end_date}")
            
        except Exception as e:
            logger.error(f"Error loading historical data: {str(e)}")
    
    # Private helper methods
    
    def _update_position(self, symbol: str, side: str, amount: float, price: float, commission: float) -> None:
        """Update the position for a symbol."""
        # Initialize position if it doesn't exist
        if symbol not in self.positions:
            self.positions[symbol] = {
                'size': 0.0,
                'entry_price': 0.0,
                'realized_pnl': 0.0,
                'timestamp': datetime.now(timezone.utc).isoformat()
            }
        
        position = self.positions[symbol]
        
        # Calculate effective amount (positive for buy, negative for sell)
        effective_amount = amount if side.upper() == 'BUY' else -amount
        
        # Calculate realized P&L if reducing position
        realized_pnl = 0.0
        if (position['size'] > 0 and effective_amount < 0) or \
           (position['size'] < 0 and effective_amount > 0):
            # Calculate P&L for the closed portion
            closing_amount = min(abs(position['size']), abs(effective_amount))
            if position['size'] * effective_amount < 0:  # If closing position (signs differ)
                pnl_per_unit = price - position['entry_price'] if position['size'] > 0 else position['entry_price'] - price
                realized_pnl = pnl_per_unit * closing_amount - commission
                position['realized_pnl'] += realized_pnl
        
        # Update position size
        new_size = position['size'] + effective_amount
        
        # Update entry price if increasing position
        if (position['size'] >= 0 and effective_amount > 0) or \
           (position['size'] <= 0 and effective_amount < 0):
            # Weighted average for entry price
            if position['size'] == 0:
                position['entry_price'] = price
            else:
                position['entry_price'] = (
                    (position['entry_price'] * abs(position['size'])) + 
                    (price * abs(effective_amount))
                ) / (abs(position['size']) + abs(effective_amount))
        
        # Update position
        position['size'] = new_size
        position['timestamp'] = datetime.now(timezone.utc).isoformat()
        
        logger.debug(f"Position updated: {symbol} size={new_size}, entry_price={position['entry_price']:.4f}")
    
    async def _process_order_fill(self, order: Dict[str, Any], filled_amount: float, filled_price: float) -> None:
        """Process an order fill (partial or complete)."""
        symbol = order['symbol']
        side = order['side']
        timestamp = datetime.now(timezone.utc).isoformat()
        
        # Calculate commission
        commission = filled_amount * filled_price * self.commission_rate
        
        # Update order
        previous_filled = order['filled']
        order['filled'] += filled_amount
        order['remaining'] -= filled_amount
        order['cost'] += filled_amount * filled_price
        order['commission'] = order.get('commission', 0) + commission
        
        if order['remaining'] <= 0:
            order['status'] = 'closed'
        else:
            order['status'] = 'partially_filled'
        
        # Update position
        self._update_position(symbol, side, filled_amount, filled_price, commission)
        
        # Update balance
        fill_cost = filled_amount * filled_price
        if side == 'BUY':
            self.balance -= (fill_cost + commission)
        else:
            self.balance += (fill_cost - commission)
        
        # Record the trade
        self.trade_history.append({
            'order_id': order['id'],
            'symbol': symbol,
            'side': side,
            'amount': filled_amount,
            'price': filled_price,
            'cost': fill_cost,
            'commission': commission,
            'timestamp': timestamp
        })
        
        logger.info(f"Order {order['id']} filled: {filled_amount} at {filled_price}")
    
    def _apply_slippage(self, symbol: str, price: float, side: str, amount: float) -> float:
        """Apply realistic slippage to execution price."""
        # Get volatility for this symbol if available
        volatility = 0.02  # Default volatility (2%)
        if symbol in self.volatility_data:
            # Use the latest volatility value
            volatility = list(self.volatility_data[symbol].values())[-1]
        
        # Apply slippage based on the model
        if self.slippage_model == 'basic':
            # Basic slippage model - fixed percentage
            slippage = price * self.slippage_factor
            if side.upper() == 'BUY':
                return price * (1 + self.slippage_factor)
            else:
                return price * (1 - self.slippage_factor)
        
        elif self.slippage_model == 'volatility':
            # Volatility-based slippage
            slippage_factor = self.slippage_factor * volatility / 0.02  # Scale based on volatility
            if side.upper() == 'BUY':
                return price * (1 + slippage_factor)
            else:
                return price * (1 - slippage_factor)
        
        elif self.slippage_model == 'market_impact':
            # Market impact model - larger orders have more slippage
            # Get average volume for this symbol
            avg_volume = 1000  # Default if not available
            if symbol in self.volume_data:
                avg_volume = list(self.volume_data[symbol].values())[-1]
            
            # Calculate market impact based on order size relative to average volume
            volume_ratio = min(1, amount / avg_volume if avg_volume > 0 else 0.1)
            impact_factor = self.market_impact_factor * volume_ratio * (volatility / 0.02)
            
            if side.upper() == 'BUY':
                return price * (1 + impact_factor)
            else:
                return price * (1 - impact_factor)
        
        else:
            # Fallback to no slippage
            return price
    
    def _simulate_fill(self, symbol: str, amount: float, price: float, side: str) -> Tuple[float, float]:
        """
        Simulate a realistic order fill, possibly partial.
        
        Returns:
            Tuple of (filled_amount, filled_price)
        """
        # Determine if we get a partial fill
        if np.random.random() < self.partial_fill_probability:
            # Calculate a partial fill amount (between 60-99% of requested)
            fill_percentage = np.random.uniform(0.6, 0.99)
            filled_amount = amount * fill_percentage
        else:
            filled_amount = amount
        
        # Apply slippage to get execution price
        filled_price = self._apply_slippage(symbol, price, side, filled_amount)
        
        return filled_amount, filled_price
    
    def _calculate_pnl(self, symbol: str, size: float, entry_price: float, current_price: float) -> float:
        """Calculate P&L for a position."""
        if size > 0:  # Long position
            return size * (current_price - entry_price)
        elif size < 0:  # Short position
            return abs(size) * (entry_price - current_price)
        else:
            return 0.0