"""
Tests unitarios para la integración de DeepSeek R1.
"""

import pytest
import asyncio
import json
from unittest.mock import patch, MagicMock, AsyncMock
from datetime import datetime
import pandas as pd
import numpy as np

# Importar módulos a testear
from core.analysis.deepseek.client import DeepSeekTradingClient
from core.analysis.deepseek.knowledge_base import TradingKnowledgeBase
from core.analysis.deepseek.orchestrator import MarketAnalysisOrchestrator
from core.analysis.decision.strategies.mean_reversion_strategy import MeanReversionStrategy
from core.analysis.decision.engine import DecisionEngine


@pytest.fixture
def config():
    """Fixture para la configuración de prueba."""
    return {
        'deepseek': {
            'api_endpoint': 'https://api.example.com/v1/chat/completions',
            'api_token': 'test_token',
            'model_name': 'deepseek-ai/DeepSeek-R1',
            'max_tokens': 4000,
            'temperature': 0.4,
            'top_p': 0.95,
            'timeout': 60,
            'cache_ttl': 300
        },
        'decision_engine': {
            'deepseek_threshold': 0.75,
            'confidence_threshold': 0.6,
            'gpt_confidence_threshold': 0.65
        },
        'validators': {
            'decision_validator': {}
        },
        'mean_reversion_strategy': {
            'use_deepseek': True,
            'deepseek_threshold': 60,
            'rsi_period': 14,
            'rsi_overbought': 70,
            'rsi_oversold': 30,
            'bb_window': 20,
            'bb_std_dev': 2,
            'recommended_leverage': 1.5
        }
    }


@pytest.fixture
def market_data():
    """Fixture para datos de mercado de prueba."""
    # Crear datos de ejemplo para 100 períodos
    dates = pd.date_range(start='2025-01-01', periods=100, freq='H')
    close = np.linspace(10000, 12000, 100) + np.random.normal(0, 200, 100)
    high = close + np.random.normal(100, 50, 100)
    low = close - np.random.normal(100, 50, 100)
    volume = np.random.normal(100, 20, 100) * 1000

    # Crear DataFrame
    df = pd.DataFrame({
        'timestamp': dates,
        'open': close.shift(1),
        'high': high,
        'low': low,
        'close': close,
        'volume': volume
    })
    
    # Llenar valores NaN en 'open'
    df['open'] = df['open'].fillna(df['close'].iloc[0])
    
    # Añadir algunos indicadores
    df['rsi_14'] = 50 + np.random.normal(0, 10, 100)  # RSI aleatorio
    df['ma_50'] = df['close'].rolling(window=50).mean()
    df['ma_200'] = df['close'].rolling(window=50).mean()  # Solo para pruebas
    
    # Bandas de Bollinger
    df['bb_middle'] = df['close'].rolling(window=20).mean()
    roll_std = df['close'].rolling(window=20).std()
    df['bb_upper'] = df['bb_middle'] + 2 * roll_std
    df['bb_lower'] = df['bb_middle'] - 2 * roll_std
    
    # Forzar valores para test de reversión a la media
    df.loc[df.index[-1], 'rsi_14'] = 25  # Sobrevendido
    df.loc[df.index[-1], 'close'] = df.loc[df.index[-1], 'bb_lower'] - 50  # Debajo de BB inferior
    
    # Formato para la prueba
    return {
        'symbol': 'BTC/USDT',
        'timeframe': '1h',
        'historical': df,
        'timeframes': {
            '1h': {
                'symbol': 'BTC/USDT',
                'timestamp': datetime.now().isoformat(),
                'candles': df.tail(20).to_dict('records'),
                'indicators': {
                    'rsi': {'value': 25, 'trend': 'OVERSOLD'},
                    'bollinger_bands': {
                        'upper': df['bb_upper'].iloc[-1],
                        'middle': df['bb_middle'].iloc[-1],
                        'lower': df['bb_lower'].iloc[-1]
                    },
                    'ma_50': df['ma_50'].iloc[-1],
                    'ma_200': df['ma_200'].iloc[-1]
                }
            }
        }
    }


@pytest.fixture
def mock_deepseek_response():
    """Fixture para la respuesta simulada de DeepSeek R1."""
    return {
        "choices": [
            {
                "message": {
                    "content": json.dumps({
                        "trend": "BULLISH",
                        "trend_confidence": 75,
                        "support_levels": [11500, 11200, 11000],
                        "resistance_levels": [12000, 12500, 13000],
                        "momentum": {
                            "rsi": "OVERSOLD",
                            "macd": "BULLISH"
                        },
                        "patterns": [
                            {
                                "name": "Double Bottom",
                                "confidence": 85,
                                "implication": "Bullish reversal pattern"
                            }
                        ],
                        "price_prediction": {
                            "direction": "UP",
                            "confidence": 80,
                            "reasoning": "Multiple indicators suggest a bullish reversal"
                        },
                        "recommendation": {
                            "action": "BUY",
                            "confidence": 85,
                            "entry": 11800,
                            "stop_loss": 11500,
                            "take_profit": 12500
                        }
                    })
                }
            }
        ]
    }


@pytest.fixture
def mock_deepseek_mean_reversion_response():
    """Fixture para la respuesta simulada de análisis de reversión a la media."""
    return {
        "choices": [
            {
                "message": {
                    "content": json.dumps({
                        "reversion_probability": 85,
                        "current_deviation": {
                            "from_mean": -0.15,
                            "from_upper_band": -0.25,
                            "from_lower_band": -0.05,
                            "zscore": -2.5
                        },
                        "signal": "BUY",
                        "entry": {
                            "price": 11750,
                            "condition": "Current price below lower Bollinger Band with oversold RSI"
                        },
                        "stop_loss": {
                            "price": 11500,
                            "basis": "Recent swing low minus 1x ATR"
                        },
                        "take_profit": {
                            "targets": [
                                {"price": 12000, "probability": 70},
                                {"price": 12300, "probability": 50},
                                {"price": 12500, "probability": 30}
                            ],
                            "basis": "Middle Bollinger Band and recent resistance levels"
                        },
                        "position_sizing": {
                            "recommendation": 0.05,
                            "risk_reward_ratio": 2.5,
                            "max_capital_at_risk": 0.01
                        },
                        "confirmation_indicators": [
                            {"indicator": "Volume", "condition": "Increasing volume on reversal"}
                        ],
                        "warnings": [
                            "Watch for continued downside momentum before entry"
                        ]
                    })
                }
            }
        ]
    }


@patch('core.analysis.deepseek.client.deepseek_client')
@patch('httpx.AsyncClient')
def test_deepseek_client_analyze_market_data(mock_http_client, mock_deepseek_client, mock_deepseek_response, config, market_data):
    """Test de DeepSeekTradingClient.analyze_market_data."""
    # Configurar mock
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = mock_deepseek_response
    mock_response.raise_for_status = MagicMock()
    
    mock_client_instance = MagicMock()
    mock_client_instance.post.return_value = mock_response
    mock_http_client.return_value.__aenter__.return_value = mock_client_instance
    
    # Crear cliente y ejecutar análisis
    client = DeepSeekTradingClient()
    client.config = config['deepseek']
    
    # Ejecutar método asíncrono en un loop
    loop = asyncio.get_event_loop()
    result = loop.run_until_complete(client.analyze_market_data(market_data, '1h'))
    
    # Verificar resultado
    assert result['success'] is True
    assert result['trend'] == 'BULLISH'
    assert result['recommendation']['action'] == 'BUY'
    assert result['trend_confidence'] == 75


@patch('core.analysis.deepseek.client.deepseek_client')
def test_mean_reversion_strategy_integration(mock_deepseek_client, config, market_data, mock_deepseek_mean_reversion_response):
    """Test de integración de DeepSeek R1 en la estrategia de reversión a la media."""
    # Configurar mock del cliente DeepSeek
    mock_deepseek_client.analyze_mean_reversion = AsyncMock(return_value={
        'success': True,
        'reversion_probability': 85,
        'signal': 'BUY',
        'entry': {'price': 11750},
        'stop_loss': {'price': 11500},
        'take_profit': {'targets': [
            {'price': 12000, 'probability': 70},
            {'price': 12300, 'probability': 50}
        ]},
        'position_sizing': {'recommendation': 0.05, 'risk_reward_ratio': 2.5}
    })
    
    # Crear estrategia y ejecutar generación de señales
    strategy = MeanReversionStrategy(config['mean_reversion_strategy'])
    strategy.deepseek_client = mock_deepseek_client
    strategy.use_deepseek = True
    
    # Obtener señales básicas sin DeepSeek
    basic_signals = strategy._generate_basic_signals(market_data)
    assert basic_signals['signal'] == 'BUY'
    
    # Ejecutar método asíncrono en un loop para prueba con DeepSeek
    loop = asyncio.get_event_loop()
    result = loop.run_until_complete(strategy.generate_signals_async(market_data))
    
    # Verificar integración con DeepSeek
    assert result['signal'] == 'BUY'
    assert 'deepseek_enhanced' in result
    assert result['deepseek_enhanced'] is True
    assert 'deepseek_probability' in result
    assert result['entry_price'] == 11750
    assert result['stop_loss'] == 11500
    assert 'take_profit' in result and isinstance(result['take_profit'], list)


@patch('core.analysis.deepseek.orchestrator.MarketAnalysisOrchestrator')
@patch('core.analysis.deepseek.client.deepseek_client')
@patch('core.risk.services.RiskManager')
def test_decision_engine_deepseek_integration(mock_risk_manager, mock_deepseek_client, mock_orchestrator, config, market_data):
    """Test de integración de DeepSeek R1 en el motor de decisiones."""
    # Configurar mocks
    mock_risk_manager.assess_risk.return_value = {'level': 'MEDIUM', 'action': 'PROCEED'}
    mock_risk_manager.assess_risk_based_on_confidence.return_value = {'level': 'MEDIUM', 'action': 'PROCEED'}
    
    mock_orchestrator.analyze_multi_timeframe = AsyncMock(return_value={
        'success': True,
        'final_analysis': {
            'trend': 'BULLISH',
            'trend_confidence': 80,
            'deepseek_signals': {
                'recommendation': {
                    'action': 'BUY',
                    'reasoning': 'Multiple technical indicators suggest a bullish reversal',
                    'confidence': 0.85,
                    'entry_price': 11800,
                    'stop_loss': 11500,
                    'take_profit': [12200, 12500]
                },
                'confidence': 0.85,
                'strategy': 'mean_reversion'
            }
        }
    })
    
    # Crear motor de decisiones y ejecutar análisis avanzado
    engine = DecisionEngine(config)
    engine.market_orchestrator = mock_orchestrator
    engine.deepseek_client = mock_deepseek_client
    engine.risk_manager = mock_risk_manager
    engine.decision_validator = MagicMock()
    engine.decision_validator.validate_decision.return_value = True
    
    # Ejecutar método asíncrono
    loop = asyncio.get_event_loop()
    result = loop.run_until_complete(engine._perform_advanced_analysis(market_data, None))
    
    # Verificar integración con DeepSeek
    assert result['level'] == 'ADVANCED'
    assert 'decision' in result
    assert result['decision_valid'] is True
    
    # Verificar que make_decision considere señales de DeepSeek
    decision = engine.make_decision(
        technical_signals={'signal': 'NEUTRAL', 'confidence': 0.5},
        hf_signals={'sentiment': 'NEUTRAL', 'confidence': 0.5},
        deepseek_signals={
            'recommendation': {'action': 'BUY', 'confidence': 0.85},
            'confidence': 0.85
        }
    )
    
    assert decision['action'] == 'BUY'
    assert decision['confidence'] >= 0.8


if __name__ == '__main__':
    pytest.main(['-v', 'test_deepseek_integration.py'])