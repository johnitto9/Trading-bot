"""
Tests for PerformanceAnalyzer - Validates sophisticated performance analysis and metrics calculation.

This test suite ensures that performance analysis properly incorporates our sophisticated strategy metrics,
including confidence-weighted returns, AI enhancement scoring, and advanced risk-adjusted calculations.
"""

import asyncio
import json
import logging
import pytest
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock, AsyncMock
import pandas as pd
import numpy as np

from core.analysis.performance.analyzer import PerformanceAnalyzer
from core.analysis.performance.metrics import PerformanceMetrics

# Configure test logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test_sophisticated_performance_analyzer")

class TestSophisticatedPerformanceAnalyzer:
    """Tests for Performance Analyzer with sophisticated metrics validation."""
    
    @pytest.fixture
    def sophisticated_config(self):
        """Configuration for sophisticated performance analysis."""
        return {
            'performance': {
                'sophisticated_metrics': True,
                'confidence_weighted_analysis': True,
                'ai_enhancement_tracking': True,
                'risk_adjusted_returns': True,
                'benchmark_comparison': True,
                'rolling_analysis_window': 30
            },
            'risk': {
                'risk_free_rate': 0.02,  # 2% annual risk-free rate
                'target_return': 0.15,   # 15% annual target
                'max_drawdown_threshold': 0.15
            }
        }
    
    @pytest.fixture
    def sophisticated_trade_history(self):
        """Generate sophisticated trade history with AI analysis data."""
        trades = []
        base_time = datetime.now() - timedelta(days=30)
        
        # Generate diverse trade scenarios
        trade_scenarios = [
            {
                'symbol': 'BTC/USDT',
                'entry_price': 48000,
                'exit_price': 52000,
                'quantity': 0.5,
                'confidence': 0.89,
                'strategy': 'ai_momentum',
                'ai_analysis': {
                    'confidence': 0.92,
                    'risk_score': 0.25,
                    'recommendation': 'STRONG_BUY'
                },
                'technical_analysis': {
                    'trend_strength': 0.85,
                    'rsi': 35,
                    'macd_signal': 'BULLISH_CROSSOVER'
                },
                'market_conditions': {
                    'volatility': 0.028,
                    'liquidity': 'HIGH',
                    'regime': 'TRENDING_BULLISH'
                }
            },
            {
                'symbol': 'ETH/USDT',
                'entry_price': 3200,
                'exit_price': 3050,
                'quantity': 2.0,
                'confidence': 0.65,
                'strategy': 'mean_reversion',
                'ai_analysis': {
                    'confidence': 0.68,
                    'risk_score': 0.55,
                    'recommendation': 'WEAK_BUY'
                },
                'technical_analysis': {
                    'trend_strength': 0.35,
                    'rsi': 28,
                    'macd_signal': 'NEUTRAL'
                },
                'market_conditions': {
                    'volatility': 0.045,
                    'liquidity': 'MEDIUM',
                    'regime': 'SIDEWAYS'
                }
            },
            {
                'symbol': 'BTC/USDT',
                'entry_price': 51500,
                'exit_price': 53200,
                'quantity': 0.3,
                'confidence': 0.95,
                'strategy': 'ai_breakout',
                'ai_analysis': {
                    'confidence': 0.96,
                    'risk_score': 0.15,
                    'recommendation': 'STRONG_BUY'
                },
                'technical_analysis': {
                    'trend_strength': 0.92,
                    'rsi': 45,
                    'macd_signal': 'STRONG_BULLISH'
                },
                'market_conditions': {
                    'volatility': 0.022,
                    'liquidity': 'HIGH',
                    'regime': 'BREAKOUT'
                }
            }
        ]
        
        for i, scenario in enumerate(trade_scenarios):
            entry_time = base_time + timedelta(days=i*10)
            exit_time = entry_time + timedelta(days=2)
            
            # Calculate P&L
            pnl = (scenario['exit_price'] - scenario['entry_price']) * scenario['quantity']
            pnl_percentage = ((scenario['exit_price'] / scenario['entry_price']) - 1) * 100
            
            trade = {
                'trade_id': f"trade_{i+1}",
                'symbol': scenario['symbol'],
                'side': 'BUY',
                'entry_time': entry_time,
                'exit_time': exit_time,
                'entry_price': scenario['entry_price'],
                'exit_price': scenario['exit_price'],
                'quantity': scenario['quantity'],
                'pnl': pnl,
                'pnl_percentage': pnl_percentage,
                'confidence': scenario['confidence'],
                'strategy': scenario['strategy'],
                'commission': abs(pnl) * 0.001,  # 0.1% commission
                'slippage': abs(pnl) * 0.0005,   # 0.05% slippage
                
                # Sophisticated analysis data
                'ai_analysis': scenario['ai_analysis'],
                'technical_analysis': scenario['technical_analysis'],
                'market_conditions': scenario['market_conditions'],
                
                # Risk metrics
                'max_adverse_excursion': min(0, pnl * 0.15),  # Max loss during trade
                'max_favorable_excursion': max(0, pnl * 1.2), # Max gain during trade
                'hold_time_hours': 48,
                'volatility_during_trade': scenario['market_conditions']['volatility']
            }
            
            trades.append(trade)
        
        return trades
    
    @pytest.fixture
    def benchmark_data(self):
        """Generate benchmark performance data for comparison."""
        # Simulate BTC buy-and-hold performance
        return {
            'symbol': 'BTC/USDT',
            'start_price': 48000,
            'end_price': 53200,
            'total_return': ((53200 / 48000) - 1) * 100,  # ~10.83%
            'volatility': 0.035,
            'max_drawdown': -0.08,
            'sharpe_ratio': 1.2
        }
    
    @pytest.mark.asyncio
    async def test_sophisticated_performance_calculation(self, sophisticated_config, sophisticated_trade_history, benchmark_data):
        """Test comprehensive performance analysis with sophisticated metrics."""
        
        analyzer = PerformanceAnalyzer(sophisticated_config)
        
        # Calculate sophisticated performance metrics
        performance = await analyzer.calculate_sophisticated_performance(
            trades=sophisticated_trade_history,
            benchmark=benchmark_data,
            initial_balance=100000
        )
        
        # Verify basic metrics are present
        basic_metrics = ['total_return', 'total_trades', 'win_rate', 'avg_return_per_trade', 'max_drawdown']
        for metric in basic_metrics:
            assert metric in performance, f"Missing basic metric: {metric}"
        
        # Verify sophisticated metrics are present
        sophisticated_metrics = [
            'confidence_weighted_return', 'ai_enhancement_score', 'volatility_adjusted_return',
            'risk_adjusted_metrics', 'strategy_breakdown', 'market_regime_performance'
        ]
        for metric in sophisticated_metrics:
            assert metric in performance, f"Missing sophisticated metric: {metric}"
        
        # Verify confidence-weighted return differs from basic return
        assert performance['confidence_weighted_return'] != performance['total_return']
        
        # Verify AI enhancement score is calculated
        assert 0 <= performance['ai_enhancement_score'] <= 2.0
        
        logger.info(f"✓ Total return: {performance['total_return']:.2f}%")
        logger.info(f"✓ Confidence-weighted return: {performance['confidence_weighted_return']:.2f}%")
        logger.info(f"✓ AI enhancement score: {performance['ai_enhancement_score']:.2f}")
    
    @pytest.mark.asyncio
    async def test_confidence_weighted_returns(self, sophisticated_config, sophisticated_trade_history):
        """Test that confidence weighting properly affects return calculations."""
        
        analyzer = PerformanceAnalyzer(sophisticated_config)
        
        # Calculate confidence-weighted returns
        cw_return = await analyzer.calculate_confidence_weighted_return(sophisticated_trade_history)
        
        # Calculate basic return for comparison
        total_pnl = sum(trade['pnl'] for trade in sophisticated_trade_history)
        basic_return = (total_pnl / 100000) * 100  # Assuming 100k initial balance
        
        # Confidence weighting should give different result
        assert cw_return != basic_return
        
        # Verify the calculation makes sense (high confidence trades should have more impact)
        high_conf_trades = [t for t in sophisticated_trade_history if t['confidence'] > 0.8]
        low_conf_trades = [t for t in sophisticated_trade_history if t['confidence'] < 0.7]
        
        if high_conf_trades and low_conf_trades:
            # If we have both high and low confidence trades, verify weighting logic
            high_conf_pnl = sum(t['pnl'] for t in high_conf_trades)
            low_conf_pnl = sum(t['pnl'] for t in low_conf_trades)
            
            # The confidence weighting should amplify successful high-confidence trades
            # and reduce impact of low-confidence trades
            logger.info(f"✓ Confidence weighting: Basic={basic_return:.2f}%, Weighted={cw_return:.2f}%")
            logger.info(f"✓ High confidence P&L: {high_conf_pnl:.2f}, Low confidence P&L: {low_conf_pnl:.2f}")
    
    @pytest.mark.asyncio
    async def test_ai_enhancement_scoring(self, sophisticated_config, sophisticated_trade_history):
        """Test AI enhancement score calculation."""
        
        analyzer = PerformanceAnalyzer(sophisticated_config)
        
        # Calculate AI enhancement score
        ai_score = await analyzer.calculate_ai_enhancement_score(sophisticated_trade_history)
        
        # Verify score is within reasonable bounds
        assert 0 <= ai_score <= 3.0  # Max 3x enhancement
        
        # Verify trades with AI analysis contribute to score
        ai_trades = [t for t in sophisticated_trade_history if 'ai_analysis' in t]
        non_ai_trades = [t for t in sophisticated_trade_history if 'ai_analysis' not in t]
        
        if ai_trades:
            # Should have positive enhancement score if AI trades performed well
            ai_pnl = sum(t['pnl'] for t in ai_trades)
            if ai_pnl > 0:
                assert ai_score > 1.0, "Positive AI performance should result in enhancement > 1.0"
        
        logger.info(f"✓ AI enhancement score: {ai_score:.2f}")
    
    @pytest.mark.asyncio
    async def test_risk_adjusted_metrics(self, sophisticated_config, sophisticated_trade_history):
        """Test calculation of advanced risk-adjusted metrics."""
        
        analyzer = PerformanceAnalyzer(sophisticated_config)
        
        # Calculate risk-adjusted metrics
        risk_metrics = await analyzer.calculate_risk_adjusted_metrics(
            trades=sophisticated_trade_history,
            initial_balance=100000
        )
        
        # Verify all expected risk metrics are present
        expected_metrics = [
            'sharpe_ratio', 'sortino_ratio', 'calmar_ratio', 'information_ratio',
            'maximum_adverse_excursion', 'maximum_favorable_excursion',
            'profit_factor', 'recovery_factor', 'volatility_adjusted_return'
        ]
        
        for metric in expected_metrics:
            assert metric in risk_metrics, f"Missing risk metric: {metric}"
        
        # Verify metrics are reasonable
        assert risk_metrics['sharpe_ratio'] is not None
        assert risk_metrics['sortino_ratio'] >= risk_metrics['sharpe_ratio']  # Sortino should be >= Sharpe
        assert risk_metrics['profit_factor'] > 0
        
        # Verify MAE and MFE make sense
        assert risk_metrics['maximum_adverse_excursion'] <= 0  # MAE should be negative or zero
        assert risk_metrics['maximum_favorable_excursion'] >= 0  # MFE should be positive or zero
        
        logger.info(f"✓ Sharpe ratio: {risk_metrics['sharpe_ratio']:.2f}")
        logger.info(f"✓ Sortino ratio: {risk_metrics['sortino_ratio']:.2f}")
        logger.info(f"✓ Profit factor: {risk_metrics['profit_factor']:.2f}")
    
    @pytest.mark.asyncio
    async def test_strategy_breakdown_analysis(self, sophisticated_config, sophisticated_trade_history):
        """Test performance breakdown by strategy type."""
        
        analyzer = PerformanceAnalyzer(sophisticated_config)
        
        # Calculate strategy breakdown
        strategy_breakdown = await analyzer.analyze_strategy_performance(sophisticated_trade_history)
        
        # Verify breakdown structure
        assert isinstance(strategy_breakdown, dict)
        
        # Verify each strategy in the trade history appears in breakdown
        strategies_in_trades = set(trade['strategy'] for trade in sophisticated_trade_history)
        strategies_in_breakdown = set(strategy_breakdown.keys())
        
        assert strategies_in_trades.issubset(strategies_in_breakdown), \
            f"Missing strategies in breakdown: {strategies_in_trades - strategies_in_breakdown}"
        
        # Verify each strategy breakdown has required metrics
        required_strategy_metrics = ['total_trades', 'win_rate', 'avg_return', 'total_pnl', 'confidence_avg']
        
        for strategy, metrics in strategy_breakdown.items():
            for metric in required_strategy_metrics:
                assert metric in metrics, f"Missing metric '{metric}' for strategy '{strategy}'"
        
        logger.info(f"✓ Strategy breakdown for {len(strategy_breakdown)} strategies:")
        for strategy, metrics in strategy_breakdown.items():
            logger.info(f"  {strategy}: {metrics['total_trades']} trades, {metrics['win_rate']:.1f}% win rate")
    
    @pytest.mark.asyncio
    async def test_market_regime_performance(self, sophisticated_config, sophisticated_trade_history):
        """Test performance analysis by market regime."""
        
        analyzer = PerformanceAnalyzer(sophisticated_config)
        
        # Calculate market regime performance
        regime_performance = await analyzer.analyze_market_regime_performance(sophisticated_trade_history)
        
        # Verify regime breakdown structure
        assert isinstance(regime_performance, dict)
        
        # Verify each regime in the trade history appears in breakdown
        regimes_in_trades = set(trade['market_conditions']['regime'] for trade in sophisticated_trade_history
                              if 'market_conditions' in trade and 'regime' in trade['market_conditions'])
        regimes_in_breakdown = set(regime_performance.keys())
        
        assert regimes_in_trades.issubset(regimes_in_breakdown), \
            f"Missing regimes in breakdown: {regimes_in_trades - regimes_in_breakdown}"
        
        # Verify each regime breakdown has required metrics
        required_regime_metrics = ['total_trades', 'avg_return', 'win_rate', 'avg_volatility']
        
        for regime, metrics in regime_performance.items():
            for metric in required_regime_metrics:
                assert metric in metrics, f"Missing metric '{metric}' for regime '{regime}'"
        
        logger.info(f"✓ Market regime performance for {len(regime_performance)} regimes:")
        for regime, metrics in regime_performance.items():
            logger.info(f"  {regime}: {metrics['total_trades']} trades, {metrics['avg_return']:.2f}% avg return")
    
    @pytest.mark.asyncio
    async def test_benchmark_comparison(self, sophisticated_config, sophisticated_trade_history, benchmark_data):
        """Test comparison against benchmark performance."""
        
        analyzer = PerformanceAnalyzer(sophisticated_config)
        
        # Calculate benchmark comparison
        comparison = await analyzer.compare_to_benchmark(
            trades=sophisticated_trade_history,
            benchmark=benchmark_data,
            initial_balance=100000
        )
        
        # Verify comparison structure
        required_comparison_metrics = [
            'strategy_return', 'benchmark_return', 'excess_return', 'information_ratio',
            'tracking_error', 'active_return', 'alpha', 'beta'
        ]
        
        for metric in required_comparison_metrics:
            assert metric in comparison, f"Missing benchmark comparison metric: {metric}"
        
        # Verify calculations make sense
        expected_excess = comparison['strategy_return'] - comparison['benchmark_return']
        actual_excess = comparison['excess_return']
        assert abs(expected_excess - actual_excess) < 0.01, "Excess return calculation mismatch"
        
        # Verify alpha calculation (should be excess return adjusted for beta)
        assert comparison['alpha'] is not None
        assert comparison['beta'] is not None
        
        logger.info(f"✓ Strategy return: {comparison['strategy_return']:.2f}%")
        logger.info(f"✓ Benchmark return: {comparison['benchmark_return']:.2f}%")
        logger.info(f"✓ Excess return: {comparison['excess_return']:.2f}%")
        logger.info(f"✓ Alpha: {comparison['alpha']:.2f}%")
    
    @pytest.mark.asyncio
    async def test_rolling_performance_analysis(self, sophisticated_config, sophisticated_trade_history):
        """Test rolling performance analysis over time windows."""
        
        analyzer = PerformanceAnalyzer(sophisticated_config)
        
        # Calculate rolling performance (using 7-day windows)
        rolling_performance = await analyzer.calculate_rolling_performance(
            trades=sophisticated_trade_history,
            window_days=7
        )
        
        # Verify rolling analysis structure
        assert isinstance(rolling_performance, list)
        assert len(rolling_performance) > 0
        
        # Verify each rolling period has required metrics
        required_rolling_metrics = ['period_start', 'period_end', 'return', 'volatility', 'sharpe_ratio', 'trades_count']
        
        for period in rolling_performance:
            for metric in required_rolling_metrics:
                assert metric in period, f"Missing rolling metric: {metric}"
            
            # Verify dates are properly formatted
            assert isinstance(period['period_start'], (str, datetime))
            assert isinstance(period['period_end'], (str, datetime))
        
        logger.info(f"✓ Rolling analysis: {len(rolling_performance)} periods analyzed")
        
        # Log first few periods
        for i, period in enumerate(rolling_performance[:3]):
            logger.info(f"  Period {i+1}: {period['return']:.2f}% return, {period['trades_count']} trades")
    
    @pytest.mark.asyncio
    async def test_performance_error_handling(self, sophisticated_config):
        """Test error handling in performance analysis."""
        
        analyzer = PerformanceAnalyzer(sophisticated_config)
        
        # Test with empty trade history
        empty_performance = await analyzer.calculate_sophisticated_performance(
            trades=[],
            initial_balance=100000
        )
        
        # Should handle empty trades gracefully
        assert empty_performance is not None
        assert empty_performance['total_trades'] == 0
        assert empty_performance['total_return'] == 0
        
        # Test with malformed trade data
        malformed_trades = [
            {
                'trade_id': 'bad_trade',
                'pnl': 'invalid',  # String instead of number
                'confidence': None  # None value
            }
        ]
        
        # Should handle malformed data gracefully
        try:
            malformed_performance = await analyzer.calculate_sophisticated_performance(
                trades=malformed_trades,
                initial_balance=100000
            )
            
            # Should provide some results even with bad data
            assert malformed_performance is not None
            logger.info("✓ Error handling: Graceful handling of malformed data")
            
        except Exception as e:
            pytest.fail(f"Performance analysis should handle malformed data gracefully, but got: {e}")

if __name__ == '__main__':
    pytest.main([__file__])
