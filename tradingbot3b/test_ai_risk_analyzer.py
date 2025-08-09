import asyncio
import json
import logging
from datetime import datetime, timedelta
import pandas as pd
import numpy as np

from core.risk.ai_risk_analyzer import AIRiskAnalyzer
from core.risk.ai_risk_analyzer import AIRiskAnalyzer
from core.risk.models import MarketRegimeAnalysis

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("test_ai_risk_analyzer")

# Sample configuration
config = {
    "cache_ttl": 3600,
    "confidence_threshold": 0.7,
    "market_regime_weight": 0.6,
    "anomaly_detection_interval": 15,
}

# Generate sample market data
def generate_sample_market_data():
    """Generate sample market data for testing."""
    # Current timestamp
    now = datetime.now()
    
    # Generate sample OHLC data for the last 20 periods
    ohlc_data = []
    price = 50000.0  # Starting price
    
    for i in range(20):
        timestamp = now - timedelta(hours=20-i)
        # Add some random price movement
        change = np.random.normal(0, 500)
        price += change
        
        open_price = price
        high_price = price * (1 + abs(np.random.normal(0, 0.01)))
        low_price = price * (1 - abs(np.random.normal(0, 0.01)))
        close_price = price * (1 + np.random.normal(0, 0.005))
        volume = np.random.randint(100, 10000)
        
        ohlc_data.append({
            "timestamp": timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            "open": round(open_price, 2),
            "high": round(high_price, 2),
            "low": round(low_price, 2),
            "close": round(close_price, 2),
            "volume": volume
        })
    
    # Generate some technical indicators
    rsi = np.random.randint(30, 70)
    atr = np.random.uniform(100, 500)
    bb_width = np.random.uniform(0.02, 0.05)
    ma_50 = price * (1 + np.random.normal(0, 0.02))
    ma_200 = price * (1 + np.random.normal(0, 0.05))
    
    # Create market data dictionary
    market_data = {
        "symbol": "BTC/USDT",
        "price": round(price, 2),
        "change_24h": round(np.random.normal(0, 0.03) * 100, 2),
        "volume_24h": np.random.randint(1000000, 10000000),
        "volatility": round(np.random.uniform(0.01, 0.05), 4),
        "ohlc": ohlc_data,
        "rsi": rsi,
        "atr": round(atr, 2),
        "bb_width": round(bb_width, 4),
        "ma_50": round(ma_50, 2),
        "ma_200": round(ma_200, 2),
    }
    
    return market_data

# Mock DeepSeek API responses for testing
class MockAIRiskAnalyzer:
    """Mock version of DeepSeekAPI for testing without actual API calls."""
    
    def generate_completion(self, messages, **kwargs):
        """Generate mock completion responses."""
        # Check which type of prompt is being sent
        prompt = messages[1]["content"]
        
        if "anomalies" in prompt:
            # This is an anomaly detection prompt
            return self._mock_anomaly_response()
        elif "market regime" in prompt:
            # This is a market regime analysis prompt
            return self._mock_market_regime_response()
        elif "position sizing" in prompt:
            # This is a position sizing prompt
            return self._mock_position_sizing_response()
        else:
            # Default response
            return {
                "choices": [
                    {
                        "message": {
                            "content": "I'm not sure how to respond to this prompt."
                        }
                    }
                ]
            }
    
    def _mock_anomaly_response(self):
        """Generate a mock anomaly detection response."""
        anomalies = []
        
        # Sometimes include anomalies
        if np.random.random() < 0.3:
            anomalies = [
                {
                    "type": np.random.choice(["volatility_spike", "volume_surge", "price_gap"]),
                    "severity": round(np.random.uniform(0.5, 0.9), 2),
                    "description": "Significant market movement detected.",
                    "action_recommended": np.random.choice(["circuit_breaker", "reduce_position_size", "adjust_stops"]),
                    "confidence": round(np.random.uniform(0.6, 0.9), 2)
                }
            ]
        
        response = {
            "anomalies": anomalies,
            "overall_market_stress": round(np.random.uniform(0.1, 0.8), 2),
            "analysis": "Market conditions appear to be within expected parameters."
        }
        
        return {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(response, indent=2)
                    }
                }
            ]
        }
    
    def _mock_market_regime_response(self):
        """Generate a mock market regime analysis response."""
        regimes = ["trending", "ranging", "transitioning", "reversal", "breakout", "breakdown"]
        volatility_levels = ["very_low", "low", "moderate", "high", "extreme"]
        
        response = {
            "regime": np.random.choice(regimes),
            "confidence": round(np.random.uniform(0.7, 0.95), 2),
            "volatility_level": np.random.choice(volatility_levels),
            "trend_strength": round(np.random.uniform(0.3, 0.9), 2),
            "risk_adjustment": round(np.random.uniform(0.6, 1.4), 2),
            "description": "This is a simulated market regime analysis.",
            "optimal_strategies": ["mean_reversion", "momentum", "breakout"],
            "position_sizing_recommendation": np.random.choice(["aggressive", "normal", "conservative"]),
            "stop_loss_recommendation": np.random.choice(["tight", "moderate", "wide"])
        }
        
        return {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(response, indent=2)
                    }
                }
            ]
        }
    
    def _mock_position_sizing_response(self):
        """Generate a mock position sizing recommendation response."""
        response = {
            "recommended_position_size": round(np.random.uniform(0.02, 0.1), 3),
            "recommended_leverage": round(np.random.uniform(1.0, 5.0), 1),
            "confidence": round(np.random.uniform(0.7, 0.9), 2),
            "reasoning": "Based on current market conditions and risk parameters.",
            "risk_factor": round(np.random.uniform(0.7, 1.3), 2),
            "stop_loss_distance": f"{round(np.random.uniform(1.5, 3.0), 1)} ATR",
            "cautions": ["Market volatility is elevated", "Maintain strict risk management"]
        }
        
        return {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(response, indent=2)
                    }
                }
            ]
        }

# Patch the AIRiskAnalyzer to use our mock API
import pytest

@pytest.mark.asyncio
async def test_ai_risk_analyzer():
    """Test the AIRiskAnalyzer with mock data."""
    logger.info("Starting AI Risk Analyzer test")
    
    # Create analyzer instance
    analyzer = AIRiskAnalyzer(config)
    
    # Replace DeepSeek client with mock
    analyzer.ai_risk_analyzer = MockAIRiskAnalyzer()
    
    # Generate sample market data
    market_data = generate_sample_market_data()
    logger.info(f"Generated sample market data for {market_data['symbol']}")
    
    # Test market regime analysis
    logger.info("Testing market regime analysis...")
    market_regime = await analyzer.analyze_market_regime(market_data)
    logger.info(f"Market regime analysis result: {market_regime.regime} (confidence: {market_regime.confidence})")
    logger.info(f"Volatility level: {market_regime.volatility_level}, Risk adjustment: {market_regime.risk_adjustment}")
    
    # Test anomaly detection
    logger.info("Testing anomaly detection...")
    anomalies = await analyzer.detect_anomalies(market_data)
    if anomalies:
        logger.info(f"Detected {len(anomalies)} anomalies:")
        for i, anomaly in enumerate(anomalies):
            logger.info(f"  Anomaly {i+1}: {anomaly['type']} (severity: {anomaly['severity']})")
    else:
        logger.info("No anomalies detected")
    
    # Test position sizing recommendations
    strategy_signal = {
        "direction": "LONG",
        "strength": 0.75,
        "strategy_type": "momentum",
        "entry_price": market_data["price"],
        "stop_loss": market_data["price"] * 0.95,
        "take_profit": market_data["price"] * 1.1
    }
    
    account_info = {
        "balance": 100000,
        "current_risk_level": "MEDIUM",
        "max_position_size": 0.1,
        "risk_per_trade": 0.02
    }
    
    logger.info("Testing position sizing recommendations...")
    position_sizing = await analyzer.get_position_sizing_recommendation(
        market_data, strategy_signal, account_info
    )
    
    logger.info(f"Position sizing recommendation: {position_sizing['recommended_position_size']} " +
               f"(confidence: {position_sizing['confidence']})")
    logger.info(f"Reasoning: {position_sizing['reasoning']}")
    
    logger.info("AI Risk Analyzer tests completed successfully")

if __name__ == "__main__":
    # Run the test
    asyncio.run(test_ai_risk_analyzer())