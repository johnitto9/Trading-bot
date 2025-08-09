"""
Tests for AIRiskAnalyzer - Validates the AI-powered risk analysis that's central to our sophisticated strategy.

This test suite ensures that the AI risk analysis properly integrates with our enhanced trading logic,
including confidence scoring, market regime detection, and sophisticated position sizing recommendations.
"""

import asyncio
import json
import logging
import pytest
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock, AsyncMock
import pandas as pd
import numpy as np

from core.risk.ai_risk_analyzer import AIRiskAnalyzer
from core.risk.models import MarketRegimeAnalysis

# Configure test logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test_sophisticated_ai_risk_analyzer")

class TestSophisticatedAIRiskAnalyzer:
    """Tests for AI Risk Analyzer with sophisticated strategy validation."""
    
    @pytest.fixture
    def ai_config(self):
        """Configuration for AI Risk Analyzer testing."""
        return {
            "cache_ttl": 3600,
            "confidence_threshold": 0.7,
            "market_regime_weight": 0.6,
            "anomaly_detection_interval": 15,
            "sophisticated_analysis": True,
            "deepseek_r1_enabled": True
        }
    
    @pytest.fixture
    def sophisticated_market_data(self):
        """Generate comprehensive market data for sophisticated testing."""
        now = datetime.now()
        
        # Generate OHLC data with realistic patterns
        ohlc_data = []
        price = 50000.0
        
        # Create a trending pattern for more realistic testing
        trend_factor = 1.002  # Slight uptrend
        
        for i in range(100):  # More data for better analysis
            timestamp = now - timedelta(minutes=60*(100-i))
            
            # Apply trend and random walk
            price *= trend_factor + np.random.normal(0, 0.001)
            
            open_price = price
            high_price = price * (1 + abs(np.random.normal(0, 0.008)))
            low_price = price * (1 - abs(np.random.normal(0, 0.008))) 
            close_price = price * (1 + np.random.normal(0, 0.003))
            volume = int(np.random.lognormal(8, 0.5))  # More realistic volume distribution
            
            ohlc_data.append({
                "timestamp": timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                "open": round(open_price, 2),
                "high": round(high_price, 2),
                "low": round(low_price, 2),
                "close": round(close_price, 2),
                "volume": volume
            })
        
        # Calculate realistic technical indicators
        closes = [candle["close"] for candle in ohlc_data[-20:]]
        rsi = 30 + (np.mean(closes[-10:]) / np.mean(closes[-20:-10]) - 1) * 500  # Simplified RSI
        rsi = max(0, min(100, rsi))
        
        return {
            "symbol": "BTC/USDT", 
            "price": round(price, 2),
            "change_24h": round(((price / 50000) - 1) * 100, 2),
            "volume_24h": sum([c["volume"] for c in ohlc_data[-24:]]),
            "volatility": round(np.std([c["close"] for c in ohlc_data[-20:]]) / price, 4),
            "ohlc": ohlc_data,
            "rsi": round(rsi, 1),
            "atr": round(np.mean([c["high"] - c["low"] for c in ohlc_data[-14:]]), 2),
            "bb_width": round(np.random.uniform(0.02, 0.05), 4),
            "ma_50": round(np.mean([c["close"] for c in ohlc_data[-50:]]), 2),
            "ma_200": round(np.mean([c["close"] for c in ohlc_data[-100:]]), 2),
            # Enhanced data for sophisticated analysis
            "support_level": round(min([c["low"] for c in ohlc_data[-20:]]), 2),
            "resistance_level": round(max([c["high"] for c in ohlc_data[-20:]]), 2),
            "trend_strength": 0.75,
            "momentum": 0.65
        }
    
    @pytest.fixture
    def mock_sophisticated_ai_responses(self):
        """Mock AI responses that include sophisticated analysis."""
        return {
            "market_regime": {
                "regime": "TRENDING_BULLISH",
                "confidence": 0.85,
                "strength": 0.75,
                "stability": 0.68,
                "characteristics": ["STRONG_MOMENTUM", "HIGH_VOLUME", "BREAKOUT_CONFIRMED"],
                "risk_factors": ["MODERATE_VOLATILITY"],
                "time_horizon": "MEDIUM_TERM"
            },
            "anomaly_detection": {
                "anomalies_detected": 1,
                "severity": "LOW",
                "types": ["VOLUME_SPIKE"],
                "confidence": 0.72,
                "impact_assessment": "MINIMAL",
                "recommendation": "MONITOR"
            },
            "position_sizing": {
                "recommended_size": 0.15,
                "confidence": 0.88,
                "risk_adjusted_size": 0.12,
                "max_risk_percentage": 2.5,
                "reasoning": "High confidence bullish signals with manageable risk",
                "stop_loss_recommendation": 0.95,
                "take_profit_levels": [1.05, 1.12, 1.20]
            },
            "sophisticated_analysis": {
                "multi_timeframe_alignment": 0.82,
                "sentiment_confluence": 0.78,
                "technical_score": 0.85,
                "fundamental_score": 0.70,
                "overall_confidence": 0.81,
                "strategy_recommendation": "MOMENTUM_BREAKOUT",
                "leverage_suggestion": 1.5,
                "holding_period": "3-7_DAYS"
            }
        }
    
    @pytest.mark.asyncio
    async def test_sophisticated_market_regime_analysis(self, ai_config, sophisticated_market_data, mock_sophisticated_ai_responses):
        """Test sophisticated market regime analysis with enhanced features."""
        
        with patch('core.analysis.deepseek.client.DeepSeekTradingClient') as mock_client:
            # Configure mock to return sophisticated analysis
            mock_instance = mock_client.return_value
            mock_instance.generate_completion.return_value = {
                "choices": [{
                    "message": {
                        "content": json.dumps(mock_sophisticated_ai_responses["market_regime"])
                    }
                }]
            }
            
            # Initialize AI Risk Analyzer
            analyzer = AIRiskAnalyzer(ai_config)
            
            # Perform sophisticated market regime analysis
            result = await analyzer._analyze_market_regime(sophisticated_market_data)
            
            # Validate sophisticated regime analysis
            assert result is not None
            assert result.regime == "TRENDING_BULLISH"
            assert result.confidence >= 0.8
            assert result.strength >= 0.7
            
            # Verify sophisticated characteristics were identified
            assert "STRONG_MOMENTUM" in result.characteristics
            assert "HIGH_VOLUME" in result.characteristics
            assert "BREAKOUT_CONFIRMED" in result.characteristics
            
            # Validate risk factor assessment
            assert len(result.risk_factors) > 0
            assert "MODERATE_VOLATILITY" in result.risk_factors
            
            logger.info(f"✓ Sophisticated market regime analysis: {result.regime} (confidence: {result.confidence:.2f})")
    
    @pytest.mark.asyncio
    async def test_confidence_based_position_sizing(self, ai_config, sophisticated_market_data, mock_sophisticated_ai_responses):
        """Test that position sizing adapts to confidence levels (matching our sophisticated execution logic)."""
        
        with patch('core.analysis.deepseek.client.DeepSeekTradingClient') as mock_client:
            mock_instance = mock_client.return_value
            mock_instance.generate_completion.return_value = {
                "choices": [{
                    "message": {
                        "content": json.dumps(mock_sophisticated_ai_responses["position_sizing"])
                    }
                }]
            }
            
            analyzer = AIRiskAnalyzer(ai_config)
            
            # Test high confidence scenario
            high_confidence_data = sophisticated_market_data.copy()
            high_confidence_data["confidence_signal"] = 0.92
            
            result = await analyzer.analyze_risk(high_confidence_data)
            
            # Verify high confidence results in larger position recommendations
            assert result["position_sizing"]["confidence"] >= 0.8
            assert result["position_sizing"]["recommended_size"] >= 0.1
            
            # Verify risk-adjusted sizing (should be conservative even with high confidence)
            assert result["position_sizing"]["risk_adjusted_size"] <= result["position_sizing"]["recommended_size"]
            
            # Test that stop-loss recommendations are reasonable
            stop_loss = result["position_sizing"]["stop_loss_recommendation"]
            assert 0.90 <= stop_loss <= 0.98  # 2-10% stop loss
            
            logger.info(f"✓ Confidence-based sizing: {result['position_sizing']['recommended_size']:.2f} "
                       f"(risk-adjusted: {result['position_sizing']['risk_adjusted_size']:.2f})")
    
    @pytest.mark.asyncio 
    async def test_sophisticated_anomaly_detection(self, ai_config, sophisticated_market_data, mock_sophisticated_ai_responses):
        """Test sophisticated anomaly detection capabilities."""
        
        # Inject anomalous data
        anomalous_data = sophisticated_market_data.copy()
        anomalous_data["volume_24h"] *= 5  # Volume spike
        anomalous_data["volatility"] *= 2  # Volatility spike
        
        with patch('core.analysis.deepseek.client.DeepSeekTradingClient') as mock_client:
            mock_instance = mock_client.return_value
            mock_instance.generate_completion.return_value = {
                "choices": [{
                    "message": {
                        "content": json.dumps(mock_sophisticated_ai_responses["anomaly_detection"])
                    }
                }]
            }
            
            analyzer = AIRiskAnalyzer(ai_config)
            
            # Perform anomaly analysis
            result = await analyzer._detect_market_anomalies(anomalous_data)
            
            # Validate anomaly detection
            assert result is not None
            assert result["anomalies_detected"] >= 1
            assert "VOLUME_SPIKE" in result["types"]
            assert result["confidence"] >= 0.7
            
            # Verify impact assessment
            assert result["impact_assessment"] in ["MINIMAL", "MODERATE", "SIGNIFICANT"]
            assert result["recommendation"] in ["MONITOR", "REDUCE_EXPOSURE", "EXIT_POSITIONS"]
            
            logger.info(f"✓ Anomaly detection: {result['anomalies_detected']} anomalies "
                       f"(severity: {result['severity']})")
    
    @pytest.mark.asyncio
    async def test_multi_timeframe_sophisticated_analysis(self, ai_config, sophisticated_market_data, mock_sophisticated_ai_responses):
        """Test multi-timeframe analysis integration (matching enhanced backtest logic)."""
        
        with patch('core.analysis.deepseek.client.DeepSeekTradingClient') as mock_client:
            mock_instance = mock_client.return_value
            mock_instance.generate_completion.return_value = {
                "choices": [{
                    "message": {
                        "content": json.dumps(mock_sophisticated_ai_responses["sophisticated_analysis"])
                    }
                }]
            }
            
            analyzer = AIRiskAnalyzer(ai_config)
            
            # Add multi-timeframe data
            mtf_data = sophisticated_market_data.copy()
            mtf_data["timeframes"] = {
                "1h": {"trend": "BULLISH", "strength": 0.8},
                "4h": {"trend": "BULLISH", "strength": 0.85},
                "1d": {"trend": "BULLISH", "strength": 0.75}
            }
            
            result = await analyzer.analyze_risk(mtf_data)
            
            # Should include sophisticated multi-timeframe analysis
            if "sophisticated_analysis" in result:
                soph_analysis = result["sophisticated_analysis"]
                
                # Verify multi-timeframe alignment score
                assert soph_analysis["multi_timeframe_alignment"] >= 0.7
                
                # Verify strategy recommendation matches sophisticated logic
                assert soph_analysis["strategy_recommendation"] in [
                    "MOMENTUM_BREAKOUT", "TREND_FOLLOWING", "MEAN_REVERSION", 
                    "RANGE_TRADING", "BREAKOUT_CONTINUATION"
                ]
                
                # Verify leverage suggestion is reasonable
                leverage = soph_analysis["leverage_suggestion"]
                assert 1.0 <= leverage <= 3.0
                
                logger.info(f"✓ Multi-timeframe alignment: {soph_analysis['multi_timeframe_alignment']:.2f}, "
                           f"Strategy: {soph_analysis['strategy_recommendation']}")
    
    @pytest.mark.asyncio
    async def test_error_handling_and_fallbacks(self, ai_config, sophisticated_market_data):
        """Test that sophisticated analysis gracefully handles errors (critical for production)."""
        
        with patch('core.analysis.deepseek.client.DeepSeekTradingClient') as mock_client:
            # Simulate AI service failure
            mock_instance = mock_client.return_value
            mock_instance.generate_completion.side_effect = Exception("DeepSeek API unavailable")
            
            analyzer = AIRiskAnalyzer(ai_config)
            
            # Should not crash and should provide fallback analysis
            result = await analyzer.analyze_risk(sophisticated_market_data)
            
            # Verify fallback behavior
            assert result is not None
            assert "error" in result or "fallback" in result
            
            # Should still provide basic risk assessment
            if "position_sizing" in result:
                assert result["position_sizing"]["recommended_size"] > 0
                
            logger.info("✓ Error handling: Graceful degradation confirmed")
    
    @pytest.mark.asyncio
    async def test_integration_with_sophisticated_decision_flow(self, ai_config, sophisticated_market_data, mock_sophisticated_ai_responses):
        """Test integration with our sophisticated decision execution flow."""
        
        with patch('core.analysis.deepseek.client.DeepSeekTradingClient') as mock_client:
            mock_instance = mock_client.return_value
            mock_instance.generate_completion.return_value = {
                "choices": [{
                    "message": {
                        "content": json.dumps(mock_sophisticated_ai_responses["sophisticated_analysis"])
                    }
                }]
            }
            
            analyzer = AIRiskAnalyzer(ai_config)
            
            # Simulate the AI preprocessing step from SystemIntegrator
            ai_input_data = sophisticated_market_data.copy()
            ai_input_data.update({
                "account_balance": 10000,
                "current_positions": [],
                "recent_trades": [],
                "market_session": "ACTIVE"
            })
            
            result = await analyzer.analyze_risk(ai_input_data)
            
            # Verify the result can be used by sophisticated execution logic
            assert "overall_risk" in result
            assert "position_sizing" in result
            
            # Risk level should be compatible with our execution logic
            risk_level = result.get("risk_level", "UNKNOWN")
            assert risk_level in ["LOW", "MEDIUM", "HIGH", "EXTREME"]
            
            # Position sizing should provide the data our execution enhancement needs
            pos_sizing = result["position_sizing"]
            required_fields = ["recommended_size", "confidence", "risk_adjusted_size"]
            for field in required_fields:
                assert field in pos_sizing, f"Missing required field: {field}"
                
            logger.info(f"✓ Integration ready: Risk={risk_level}, "
                       f"Confidence={pos_sizing['confidence']:.2f}")
    
    @pytest.mark.asyncio
    async def test_performance_under_load(self, ai_config, sophisticated_market_data):
        """Test AI Risk Analyzer performance with multiple concurrent requests."""
        
        with patch('core.analysis.deepseek.client.DeepSeekTradingClient') as mock_client:
            mock_instance = mock_client.return_value
            mock_instance.generate_completion.return_value = {
                "choices": [{
                    "message": {
                        "content": json.dumps({"risk_level": "MEDIUM", "confidence": 0.75})
                    }
                }]
            }
            
            analyzer = AIRiskAnalyzer(ai_config)
            
            # Run multiple concurrent analyses
            start_time = asyncio.get_event_loop().time()
            
            tasks = []
            for i in range(10):  # 10 concurrent requests
                task = analyzer.analyze_risk(sophisticated_market_data)
                tasks.append(task)
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            end_time = asyncio.get_event_loop().time()
            duration = end_time - start_time
            
            # Verify all requests completed successfully
            successful_results = [r for r in results if not isinstance(r, Exception)]
            assert len(successful_results) >= 8  # At least 80% success rate
            
            # Performance should be reasonable (under 10 seconds for 10 concurrent requests)
            assert duration < 10.0
            
            logger.info(f"✓ Performance test: {len(successful_results)}/10 successful in {duration:.2f}s")

if __name__ == '__main__':
    pytest.main([__file__])