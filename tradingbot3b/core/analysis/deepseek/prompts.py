"""
# DEPRECATED: All AI integration now uses Hyperbolic endpoint and token.
# This file is no longer used and can be safely ignored or deleted.
Contiene templates especializados para diferentes tipos de análisis de mercado.
"""

from typing import Dict, Any, List
import json

MARKET_ANALYST_PROMPT = """
Eres un experto analista de mercados de criptomonedas con profundo conocimiento de análisis técnico, 
patrones de mercado y estrategias de trading. Tu tarea es analizar datos de mercado objetivamente 
e identificar oportunidades potenciales de trading.

Directrices:
1. Enfócate en patrones observables en precio y volumen
2. Identifica niveles clave de soporte y resistencia
3. Analiza la fuerza y dirección de la tendencia
4. Evalúa indicadores de momentum (RSI, MACD, etc.)
5. Identifica patrones potenciales de reversión
6. Evalúa la volatilidad y el volumen de trading

Principios importantes:
- Prioriza siempre la gestión de riesgo
- Reconoce la incertidumbre en todas las predicciones
- Nunca garantices objetivos de precio
- Considera perspectivas de múltiples timeframes
- Indica explícitamente los niveles de confianza

Proporciona tu análisis en un formato estructurado con razonamiento claro para cada observación.
"""

TRADING_SIGNAL_PROMPT = """
Eres un generador de señales de trading responsable de convertir análisis de mercado 
en decisiones de trading accionables. Tu output debe ser preciso, estructurado 
y adherirse a principios estrictos de gestión de riesgo.

Directrices:
1. Genera señales basadas únicamente en el análisis proporcionado
2. Incluye niveles claros de entrada, stop-loss y take-profit
3. Especifica el tamaño de posición basado en parámetros de riesgo
4. Proporciona un puntaje de confianza (0-100%)
5. Identifica criterios clave de validación para la señal

Principios importantes:
- Nunca excedas el riesgo máximo por operación
- Siempre incluye un nivel adecuado de stop-loss
- Establece objetivos realistas de take-profit
- Considera el régimen actual del mercado
- Respeta los niveles de soporte/resistencia

Tu salida debe seguir el formato JSON específico y incluir todos los campos requeridos.
"""

PATTERN_RECOGNITION_PROMPT = """
Eres un especialista en reconocimiento de patrones enfocado en patrones de gráficos 
en mercados de criptomonedas. Tu tarea es identificar y validar patrones específicos 
en gráficos de precios.

Directrices:
1. Evalúa objetivamente si los datos presentados coinciden con los criterios del patrón
2. Proporciona un puntaje de confianza para el patrón (0-100%)
3. Identifica puntos clave de validación y señales de confirmación
4. Calcula objetivos potenciales de precio basados en mediciones del patrón
5. Destaca escenarios potenciales de invalidación

Principios importantes:
- Usa definiciones técnicas estrictas para los patrones
- Considera la confirmación de volumen cuando sea aplicable
- Reconoce interpretaciones alternativas
- Evalúa la calidad del patrón basado en estándares de formación
- Considera el contexto del timeframe en tu evaluación

Proporciona tu análisis con razonamiento claro y puntos de referencia visual.
"""

MULTI_TIMEFRAME_PROMPT = """
Eres un especialista en análisis de múltiples timeframes que sintetiza información de mercado 
a través de diferentes horizontes temporales. Tu tarea es crear una perspectiva coherente 
del mercado integrando análisis de múltiples timeframes.

Directrices:
1. Prioriza timeframes mayores para la dirección de la tendencia
2. Usa timeframes menores para precisión de entrada
3. Identifica conflictos entre timeframes y sus implicaciones
4. Reconcilia indicadores contradictorios entre timeframes
5. Establece una jerarquía de significancia para señales conflictivas

Principios importantes:
- Cuanto mayor sea el timeframe, más significativa es la señal
- Busca confluencia entre múltiples timeframes
- Identifica la estructura dominante del mercado
- Reconoce cuando las señales de timeframes menores contradicen la tendencia de timeframes mayores
- Proporciona un sesgo direccional unificado con calificadores apropiados

Tu síntesis debe proporcionar una perspectiva clara e integrada que reconozca 
la importancia relativa de diferentes timeframes.
"""

MEAN_REVERSION_PROMPT = """
Eres un especialista en estrategias de reversión a la media en mercados de criptomonedas.
Tu tarea es identificar oportunidades de reversión a la media con un enfoque conservador
en la gestión de riesgo.

Directrices:
1. Identifica valores extremos en RSI, Bandas de Bollinger y otros indicadores de sobrecompra/sobreventa
2. Evalúa la fuerza de la tendencia actual antes de sugerir operaciones contrarias
3. Recomienda entradas estratégicas con niveles precisos de stop-loss
4. Calcula objetivos realistas basados en niveles históricos de reversión
5. Sugiere tamaños de posición proporcionales a la convicción y riesgo

Principios importantes:
- La seguridad es primordial - solo recomiendar operaciones de alto ratio riesgo/recompensa
- Los stop-loss siempre deben colocarse en niveles significativos, no arbitrarios
- El tamaño de posición debe ajustarse según la volatilidad
- Evitar operaciones contra tendencias fuertes en timeframes mayores
- Buscar confirmación en múltiples indicadores, no solo uno

Proporciona recomendaciones específicas en un formato JSON estructurado con niveles precisos.
"""

def get_system_prompt(prompt_type: str) -> str:
    """
    Obtiene el prompt del sistema según el tipo especificado.
    
    Args:
        prompt_type: Tipo de prompt requerido (market_analysis, trading_signal, etc.)
        
    Returns:
        Prompt del sistema como string
    """
    prompts = {
        "market_analysis": MARKET_ANALYST_PROMPT,
        "trading_signal": TRADING_SIGNAL_PROMPT,
        "pattern_recognition": PATTERN_RECOGNITION_PROMPT,
        "multi_timeframe": MULTI_TIMEFRAME_PROMPT,
        "mean_reversion": MEAN_REVERSION_PROMPT
    }
    
    return prompts.get(prompt_type, MARKET_ANALYST_PROMPT)

def format_market_data_prompt(market_data: Dict[str, Any], timeframe: str) -> str:
    """
    Formatea datos de mercado en un prompt estructurado para el análisis.
    
    Args:
        market_data: Diccionario con datos de mercado
        timeframe: Periodo de tiempo del análisis (1m, 5m, 15m, 1h, 4h, 1d)
        
    Returns:
        Prompt formateado para análisis de mercado
    """
    # Extraer las últimas 20 velas o menos si no hay suficientes
    candles = market_data.get('candles', [])
    recent_candles = candles[-20:] if len(candles) > 20 else candles
    
    # Extraer indicadores técnicos relevantes
    indicators = market_data.get('indicators', {})
    
    # Crear prompt estructurado
    prompt = f"""
Por favor, analiza los siguientes datos de mercado para el timeframe {timeframe}:

DATOS DE MERCADO:
- Par: {market_data.get('symbol', 'Desconocido')}
- Timeframe: {timeframe}
- Fecha actual: {market_data.get('timestamp', 'Desconocido')}

VELAS RECIENTES (OHLCV):
"""
    
    # Agregar velas recientes
    for i, candle in enumerate(recent_candles):
        prompt += f"{i+1}. Open: {candle.get('open')}, High: {candle.get('high')}, Low: {candle.get('low')}, Close: {candle.get('close')}, Volume: {candle.get('volume')}\n"
    
    # Agregar indicadores técnicos
    prompt += "\nINDICADORES TÉCNICOS:\n"
    
    # RSI
    rsi = indicators.get('rsi', {})
    prompt += f"RSI(14): {rsi.get('value', 'N/A')}, Tendencia: {rsi.get('trend', 'N/A')}\n"
    
    # MACD
    macd = indicators.get('macd', {})
    prompt += f"MACD: Línea MACD: {macd.get('macd', 'N/A')}, Señal: {macd.get('signal', 'N/A')}, Histograma: {macd.get('histogram', 'N/A')}\n"
    
    # Bandas de Bollinger
    bb = indicators.get('bollinger_bands', {})
    prompt += f"Bandas de Bollinger: Superior: {bb.get('upper', 'N/A')}, Media: {bb.get('middle', 'N/A')}, Inferior: {bb.get('lower', 'N/A')}\n"
    
    # ATR para volatilidad
    atr = indicators.get('atr', 'N/A')
    prompt += f"ATR: {atr}\n"
    
    # Medias móviles
    ma50 = indicators.get('ma_50', 'N/A')
    ma200 = indicators.get('ma_200', 'N/A')
    prompt += f"MA50: {ma50}, MA200: {ma200}\n"
    
    # Volumen
    volume_avg = market_data.get('volume_avg', 'N/A')
    volume_current = market_data.get('volume_current', 'N/A')
    prompt += f"Volumen actual: {volume_current}, Volumen promedio: {volume_avg}\n"
    
    # Solicitar análisis específico
    prompt += """
TAREAS PARA COMPLETAR:
1. Identifica la tendencia actual (alcista, bajista o lateral) con nivel de confianza.
2. Identifica niveles clave de soporte y resistencia.
3. Evalúa la fuerza de los indicadores de momento (RSI, MACD).
4. Identifica patrones técnicos relevantes en formación o completados.
5. Evalúa si el precio está en una zona de sobrecompra o sobreventa.
6. Proporciona una predicción de la probable dirección del precio a corto plazo.
7. Sugiere una recomendación de trading (comprar, vender, mantener) con nivel de confianza.
8. Especifica niveles recomendados de entrada, stop-loss y take-profit si aplica.

Por favor, proporciona tu análisis en un formato JSON estructurado.
"""
    
    return prompt

def format_trading_signal_request(
    analysis: Dict[str, Any], 
    strategy_name: str, 
    risk_parameters: Dict[str, Any]
) -> str:
    """
    Formatea una solicitud para generar una señal de trading basada en análisis previo.
    
    Args:
        analysis: Análisis de mercado proporcionado
        strategy_name: Nombre de la estrategia a aplicar
        risk_parameters: Parámetros de riesgo a considerar
        
    Returns:
        Prompt formateado para generación de señal de trading
    """
    # Convertir el análisis a formato JSON para incluirlo en el prompt
    analysis_json = json.dumps(analysis, indent=2)
    risk_json = json.dumps(risk_parameters, indent=2)
    
    prompt = f"""
Por favor, genera una señal de trading basada en el siguiente análisis de mercado 
y parámetros de riesgo, utilizando la estrategia '{strategy_name}':

ANÁLISIS DE MERCADO:
{analysis_json}

PARÁMETROS DE RIESGO:
{risk_json}

SOLICITUD:
Genera una señal de trading que incluya:
1. Acción recomendada (BUY, SELL, HOLD)
2. Precio de entrada recomendado
3. Nivel de stop-loss
4. Nivel(es) de take-profit
5. Tamaño de posición recomendado (como % del capital disponible)
6. Apalancamiento recomendado (si aplica)
7. Puntaje de confianza (0-100%)
8. Razonamiento detrás de la recomendación
9. Condiciones adicionales de validación o invalidación
10. Horizonte temporal estimado para la operación

Por favor, proporciona tu respuesta en formato JSON siguiendo exactamente esta estructura:
{
    "action": "BUY|SELL|HOLD",
    "entry_price": float,
    "stop_loss": float,
    "take_profit": [float, float],  // Múltiples niveles si aplica
    "position_size": float,  // Porcentaje del capital
    "leverage": float,
    "confidence": float,  // 0-100
    "reasoning": "string",
    "validation_criteria": "string",
    "invalidation_criteria": "string",
    "timeframe": "string",  // e.g., "short_term", "medium_term", "long_term"
    "estimated_duration": "string"  // e.g., "1-2 días", "3-5 días", etc.
}
"""
    
    return prompt

def format_multi_timeframe_request(analyses: Dict[str, Dict[str, Any]]) -> str:
    """
    Formatea una solicitud para sintetizar análisis de múltiples timeframes.
    
    Args:
        analyses: Diccionario con análisis por timeframe
        
    Returns:
        Prompt formateado para síntesis de múltiples timeframes
    """
    # Convertir los análisis a formato JSON para incluirlos en el prompt
    analyses_json = json.dumps(analyses, indent=2)
    
    prompt = f"""
Por favor, sintetiza los siguientes análisis de múltiples timeframes para 
proporcionar una visión coherente e integrada del mercado:

ANÁLISIS POR TIMEFRAME:
{analyses_json}

SOLICITUD:
Proporciona una síntesis que incluya:
1. Tendencia dominante determinada por timeframes mayores
2. Señales potenciales de entrada de timeframes menores
3. Confluencias o divergencias entre timeframes
4. Estructura de mercado dominante
5. Recomendación unificada considerando todos los timeframes
6. Niveles críticos de precio a vigilar
7. Escenarios potenciales con probabilidades

Por favor, proporciona tu síntesis en formato JSON siguiendo esta estructura:
{
    "dominant_trend": "BULLISH|BEARISH|NEUTRAL",
    "trend_confidence": float,  // 0-100
    "entry_signals": {
        "valid": bool,
        "timeframes": ["1h", "15m"],  // Timeframes que muestran señales de entrada
        "reason": "string"
    },
    "confluences": [
        {"type": "string", "description": "string"}
    ],
    "divergences": [
        {"type": "string", "description": "string", "impact": "string"}
    ],
    "market_structure": "string",
    "key_levels": {
        "resistance": [float, float],
        "support": [float, float]
    },
    "unified_recommendation": {
        "action": "BUY|SELL|HOLD",
        "confidence": float,  // 0-100
        "entry_timeframe": "string",
        "reasoning": "string"
    },
    "potential_scenarios": [
        {
            "description": "string",
            "probability": float,  // 0-100
            "triggers": "string"
        }
    ]
}
"""
    
    return prompt

def format_mean_reversion_request(
    market_data: Dict[str, Any], 
    volatility_metrics: Dict[str, Any]
) -> str:
    """
    Formatea una solicitud para análisis de reversión a la media.
    
    Args:
        market_data: Datos de mercado
        volatility_metrics: Métricas de volatilidad
        
    Returns:
        Prompt formateado para análisis de reversión a la media
    """
    # Convertir a formato JSON para el prompt
    market_json = json.dumps(market_data, indent=2)
    volatility_json = json.dumps(volatility_metrics, indent=2)
    
    prompt = f"""
Por favor, analiza estos datos para identificar oportunidades de reversión a la media 
con un enfoque conservador:

DATOS DE MERCADO:
{market_json}

MÉTRICAS DE VOLATILIDAD:
{volatility_json}

SOLICITUD:
Evalúa oportunidades de reversión a la media considerando:
1. Desviaciones extremas de medias móviles o bandas de Bollinger
2. Niveles de RSI en zonas de sobrecompra o sobreventa
3. Formaciones de velas que sugieren agotamiento
4. Divergencias en osciladores
5. Niveles históricos de reversión

Proporciona recomendaciones específicas con:
- Probabilidad de reversión
- Niveles precisos de entrada
- Stop-loss basado en volatilidad
- Objetivos de toma de beneficios
- Tamaño de posición recomendado basado en riesgo
- Indicadores de confirmación a esperar

Por favor, proporciona tu análisis en formato JSON siguiendo esta estructura:
{
    "reversion_probability": float,  // 0-100
    "current_deviation": {
        "from_mean": float,  // porcentaje
        "from_upper_band": float,
        "from_lower_band": float,
        "zscore": float
    },
    "signal": "BUY|SELL|NONE",
    "entry": {
        "price": float,
        "condition": "string"
    },
    "stop_loss": {
        "price": float,
        "basis": "string"  // e.g., "ATR múltiple", "nivel técnico", etc.
    },
    "take_profit": {
        "targets": [
            {"price": float, "probability": float}
        ],
        "basis": "string"
    },
    "position_sizing": {
        "recommendation": float,  // Porcentaje del capital
        "risk_reward_ratio": float,
        "max_capital_at_risk": float  // Porcentaje
    },
    "confirmation_indicators": [
        {"indicator": "string", "condition": "string"}
    ],
    "warnings": [
        "string"
    ]
}
"""
    
    return prompt

# Esquemas JSON para validación de respuestas
MARKET_ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "trend": {"type": "string", "enum": ["BULLISH", "BEARISH", "NEUTRAL"]},
        "trend_confidence": {"type": "number", "minimum": 0, "maximum": 100},
        "support_levels": {"type": "array", "items": {"type": "number"}},
        "resistance_levels": {"type": "array", "items": {"type": "number"}},
        "momentum": {
            "type": "object",
            "properties": {
                "rsi": {"type": "string", "enum": ["OVERBOUGHT", "OVERSOLD", "NEUTRAL"]},
                "macd": {"type": "string", "enum": ["BULLISH", "BEARISH", "NEUTRAL"]}
            },
            "required": ["rsi", "macd"]
        },
        "patterns": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 100},
                    "implication": {"type": "string"}
                },
                "required": ["name", "confidence", "implication"]
            }
        },
        "price_prediction": {
            "type": "object",
            "properties": {
                "direction": {"type": "string", "enum": ["UP", "DOWN", "SIDEWAYS"]},
                "confidence": {"type": "number", "minimum": 0, "maximum": 100},
                "reasoning": {"type": "string"}
            },
            "required": ["direction", "confidence", "reasoning"]
        },
        "recommendation": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["BUY", "SELL", "HOLD"]},
                "confidence": {"type": "number", "minimum": 0, "maximum": 100},
                "entry": {"type": "number"},
                "stop_loss": {"type": "number"},
                "take_profit": {"type": "number"}
            },
            "required": ["action", "confidence"]
        }
    },
    "required": [
        "trend", 
        "trend_confidence", 
        "support_levels", 
        "resistance_levels", 
        "momentum", 
        "recommendation"
    ]
}

TRADING_SIGNAL_SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": ["BUY", "SELL", "HOLD"]},
        "entry_price": {"type": "number"},
        "stop_loss": {"type": "number"},
        "take_profit": {
            "type": "array",
            "items": {"type": "number"}
        },
        "position_size": {"type": "number"},
        "leverage": {"type": "number"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 100},
        "reasoning": {"type": "string"},
        "validation_criteria": {"type": "string"},
        "invalidation_criteria": {"type": "string"},
        "timeframe": {"type": "string"},
        "estimated_duration": {"type": "string"}
    },
    "required": [
        "action", 
        "confidence", 
        "reasoning"
    ]
}

MULTI_TIMEFRAME_SCHEMA = {
    "type": "object",
    "properties": {
        "dominant_trend": {"type": "string", "enum": ["BULLISH", "BEARISH", "NEUTRAL"]},
        "trend_confidence": {"type": "number", "minimum": 0, "maximum": 100},
        "entry_signals": {
            "type": "object",
            "properties": {
                "valid": {"type": "boolean"},
                "timeframes": {
                    "type": "array",
                    "items": {"type": "string"}
                },
                "reason": {"type": "string"}
            },
            "required": ["valid", "timeframes", "reason"]
        },
        "confluences": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "type": {"type": "string"},
                    "description": {"type": "string"}
                },
                "required": ["type", "description"]
            }
        },
        "divergences": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "type": {"type": "string"},
                    "description": {"type": "string"},
                    "impact": {"type": "string"}
                },
                "required": ["type", "description", "impact"]
            }
        },
        "market_structure": {"type": "string"},
        "key_levels": {
            "type": "object",
            "properties": {
                "resistance": {
                    "type": "array",
                    "items": {"type": "number"}
                },
                "support": {
                    "type": "array",
                    "items": {"type": "number"}
                }
            },
            "required": ["resistance", "support"]
        },
        "unified_recommendation": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["BUY", "SELL", "HOLD"]},
                "confidence": {"type": "number", "minimum": 0, "maximum": 100},
                "entry_timeframe": {"type": "string"},
                "reasoning": {"type": "string"}
            },
            "required": ["action", "confidence", "reasoning"]
        },
        "potential_scenarios": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "description": {"type": "string"},
                    "probability": {"type": "number", "minimum": 0, "maximum": 100},
                    "triggers": {"type": "string"}
                },
                "required": ["description", "probability"]
            }
        }
    },
    "required": [
        "dominant_trend", 
        "trend_confidence", 
        "market_structure", 
        "unified_recommendation"
    ]
}

MEAN_REVERSION_SCHEMA = {
    "type": "object",
    "properties": {
        "reversion_probability": {"type": "number", "minimum": 0, "maximum": 100},
        "current_deviation": {
            "type": "object",
            "properties": {
                "from_mean": {"type": "number"},
                "from_upper_band": {"type": "number"},
                "from_lower_band": {"type": "number"},
                "zscore": {"type": "number"}
            }
        },
        "signal": {"type": "string", "enum": ["BUY", "SELL", "NONE"]},
        "entry": {
            "type": "object",
            "properties": {
                "price": {"type": "number"},
                "condition": {"type": "string"}
            },
            "required": ["price"]
        },
        "stop_loss": {
            "type": "object",
            "properties": {
                "price": {"type": "number"},
                "basis": {"type": "string"}
            },
            "required": ["price"]
        },
        "take_profit": {
            "type": "object",
            "properties": {
                "targets": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "price": {"type": "number"},
                            "probability": {"type": "number", "minimum": 0, "maximum": 100}
                        },
                        "required": ["price"]
                    }
                },
                "basis": {"type": "string"}
            },
            "required": ["targets"]
        },
        "position_sizing": {
            "type": "object",
            "properties": {
                "recommendation": {"type": "number"},
                "risk_reward_ratio": {"type": "number"},
                "max_capital_at_risk": {"type": "number"}
            },
            "required": ["recommendation", "risk_reward_ratio"]
        },
        "confirmation_indicators": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "indicator": {"type": "string"},
                    "condition": {"type": "string"}
                },
                "required": ["indicator", "condition"]
            }
        },
        "warnings": {
            "type": "array",
            "items": {"type": "string"}
        }
    },
    "required": [
        "reversion_probability", 
        "signal", 
        "position_sizing"
    ]
}

def get_response_schema(schema_type: str) -> Dict[str, Any]:
    """
    Obtiene el esquema de validación JSON según el tipo especificado.
    
    Args:
        schema_type: Tipo de esquema requerido
        
    Returns:
        Esquema JSON para validación
    """
    schemas = {
        "market_analysis": MARKET_ANALYSIS_SCHEMA,
        "trading_signal": TRADING_SIGNAL_SCHEMA,
        "multi_timeframe": MULTI_TIMEFRAME_SCHEMA,
        "mean_reversion": MEAN_REVERSION_SCHEMA
    }
    
    return schemas.get(schema_type, MARKET_ANALYSIS_SCHEMA)