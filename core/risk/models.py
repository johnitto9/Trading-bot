# core/risk/models.py

"""
Módulo core.risk.models: Modelos de datos para la gestión de riesgos.
"""

from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List, Union
from datetime import datetime, timezone


class RiskSettings(BaseModel):
    """
    Configuración de riesgos para el sistema de trading.
    """
    max_drawdown_percentage: float = Field(
        ...,
        gt=0,
        lt=100,
        description="Porcentaje máximo de drawdown permitido."
    )
    max_position_size: float = Field(
        ...,
        gt=0,
        description="Tamaño máximo de posición permitido."
    )
    leverage: float = Field(
        ...,
        gt=0,
        description="Apalancamiento utilizado en las operaciones."
    )
    sentiment_risk_threshold: float = Field(
        ...,
        ge=0,
        le=1,
        description="Umbral de riesgo basado en el análisis de sentimiento."
    )
    advanced_risk_threshold: float = Field(
        ...,
        ge=0,
        le=1,
        description="Umbral de riesgo avanzado para análisis combinado."
    )
    circuit_breaker_enabled: bool = Field(
        default=True,
        description="Habilita o deshabilita el system de circuit breaker."
    )
    dynamic_position_sizing: bool = Field(
        default=True,
        description="Habilita o deshabilita el dimensionamiento dinámico de posiciones."
    )
    trailing_stop_enabled: bool = Field(
        default=True,
        description="Habilita o deshabilita los trailing stops."
    )
    portfolio_risk_monitoring: bool = Field(
        default=True,
        description="Habilita o deshabilita el monitoreo de riesgo de portafolio."
    )


class RiskMetrics(BaseModel):
    """
    Métricas de riesgo calculadas para el sistema de trading.
    """
    current_drawdown: float = Field(
        ...,
        ge=0,
        lt=100,
        description="Drawdown actual en porcentaje."
    )
    value_at_risk: float = Field(
        ...,
        ge=0,
        description="Valor en Riesgo (VaR) en la moneda base."
    )
    sharpe_ratio: float = Field(
        ...,
        description="Ratio de Sharpe actual."
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Marca de tiempo de las métricas."
    )
    level: str = Field(
        ...,
        description="Nivel de riesgo ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')."
    )
    actions: List[str] = Field(
        default_factory=list,
        description="Acciones de mitigación recomendadas."
    )
    details: Dict[str, Any] = Field(
        default_factory=dict,
        description="Detalles adicionales de la evaluación de riesgo."
    )


class CircuitBreakerEvent(BaseModel):
    """
    Evento de activación o reset de circuit breaker.
    """
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Marca de tiempo del evento."
    )
    reasons: List[str] = Field(
        ...,
        description="Razones para la activación o reset del circuit breaker."
    )
    expected_reset_time: Optional[datetime] = Field(
        None,
        description="Tiempo esperado para el reset automático."
    )
    is_reset: bool = Field(
        default=False,
        description="Indica si este es un evento de reset."
    )


class PositionSizeResult(BaseModel):
    """
    Resultado del cálculo de tamaño de posición dinámico.
    """
    symbol: str = Field(
        ...,
        description="Símbolo del activo."
    )
    base_price: float = Field(
        ...,
        gt=0,
        description="Precio base para el cálculo."
    )
    account_balance: float = Field(
        ...,
        ge=0,
        description="Balance de la cuenta."
    )
    position_size: float = Field(
        ...,
        ge=0,
        description="Tamaño de la posición en unidades del activo."
    )
    position_value: float = Field(
        ...,
        ge=0,
        description="Valor de la posición en moneda base."
    )
    stop_loss_price: float = Field(
        ...,
        ge=0,
        description="Precio del stop loss."
    )
    take_profit_price: float = Field(
        ...,
        ge=0,
        description="Precio del take profit."
    )
    risk_percent: float = Field(
        ...,
        ge=0,
        le=1,
        description="Porcentaje de riesgo de la operación."
    )
    risk_amount: float = Field(
        ...,
        ge=0,
        description="Cantidad monetaria en riesgo."
    )
    risk_reward_ratio: float = Field(
        ...,
        ge=0,
        description="Ratio riesgo:recompensa."
    )
    effective_leverage: float = Field(
        ...,
        ge=0,
        description="Apalancamiento efectivo utilizado."
    )
    max_leverage: float = Field(
        ...,
        ge=0,
        description="Apalancamiento máximo permitido."
    )
    volatility: Optional[float] = Field(
        None,
        ge=0,
        description="Volatilidad del activo."
    )
    atr: Optional[float] = Field(
        None,
        ge=0,
        description="ATR (Average True Range) del activo."
    )
    factors: Dict[str, float] = Field(
        default_factory=dict,
        description="Factores utilizados en el cálculo."
    )
    error: Optional[str] = Field(
        None,
        description="Error durante el cálculo, si lo hubo."
    )
    ai_adjusted: bool = Field(
        default=False,
        description="Indica si ha sido ajustado por IA."
    )
    ai_confidence: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Nivel de confianza de las recomendaciones de IA."
    )
    market_regime: Optional[str] = Field(
        None,
        description="Régimen de mercado detectado."
    )
    volatility_level: Optional[str] = Field(
        None,
        description="Nivel de volatilidad del mercado."
    )
    warnings: List[str] = Field(
        default_factory=list,
        description="Advertencias sobre la posición."
    )
    ai_reasoning: Optional[str] = Field(
        None,
        description="Razonamiento de la IA para ajustes realizados."
    )


class DrawdownProtectionEvent(BaseModel):
    """
    Evento de protección contra drawdown.
    """
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Marca de tiempo del evento."
    )
    type: str = Field(
        ...,
        description="Tipo de evento ('PROTECTION' o 'RECOVERY')."
    )
    current_drawdown: float = Field(
        ...,
        ge=0,
        description="Drawdown actual en el momento del evento."
    )
    threshold_level: float = Field(
        ...,
        ge=0,
        description="Nivel de umbral que activó la protección."
    )
    action: str = Field(
        ...,
        description="Acción tomada."
    )
    reduce_exposure: float = Field(
        ...,
        ge=0,
        le=1,
        description="Reducción de exposición recomendada."
    )


class PortfolioAnalysis(BaseModel):
    """
    Análisis de riesgo de portfolio.
    """
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Marca de tiempo del análisis."
    )
    total_value: float = Field(
        ...,
        ge=0,
        description="Valor total del portfolio."
    )
    asset_count: int = Field(
        ...,
        ge=0,
        description="Número de activos en el portfolio."
    )
    diversification_score: float = Field(
        ...,
        ge=0,
        le=1,
        description="Puntuación de diversificación."
    )
    asset_weights: Dict[str, float] = Field(
        ...,
        description="Pesos de cada activo en el portfolio."
    )
    sector_allocations: Dict[str, float] = Field(
        default_factory=dict,
        description="Asignación por sector."
    )
    portfolio_var: float = Field(
        ...,
        ge=0,
        description="Value at Risk del portfolio."
    )
    over_allocated_assets: List[str] = Field(
        default_factory=list,
        description="Activos con sobre-asignación."
    )
    over_allocated_sectors: List[str] = Field(
        default_factory=list,
        description="Sectores con sobre-asignación."
    )
    high_correlations: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Pares de activos con alta correlación."
    )
    risk_level: str = Field(
        ...,
        description="Nivel de riesgo del portfolio."
    )


class MarketRegimeAnalysis(BaseModel):
    """Análisis de régimen de mercado proporcionado por IA."""
    regime: str = Field(
        ...,
        description="Tipo de régimen de mercado: trending, ranging, transitioning, etc."
    )
    confidence: float = Field(
        ...,
        description="Confianza en la determinación del régimen (0-1)."
    )
    volatility_level: str = Field(
        ...,
        description="Nivel de volatilidad: very_low, low, moderate, high, extreme."
    )
    trend_strength: float = Field(
        ..., 
        description="Fuerza de la tendencia (0-1)."
    )
    risk_adjustment: float = Field(
        1.0,
        description="Factor de ajuste de riesgo para condiciones actuales (0-2)."
    )
    description: str = Field(
        "",
        description="Descripción detallada del régimen de mercado."
    )
    optimal_strategies: List[str] = Field(
        default_factory=list,
        description="Estrategias óptimas para el régimen actual."
    )
    position_sizing_recommendation: str = Field(
        "normal",
        description="Recomendación de tamaño de posición: aggressive, normal, conservative, very_conservative."
    )
    stop_loss_recommendation: str = Field(
        "moderate",
        description="Recomendación de stop loss: tight, moderate, wide."
    )


class RiskAnalysisResult(BaseModel):
    """Resultado de análisis de riesgo con componente de IA."""
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Marca de tiempo del análisis."
    )
    market_regime: MarketRegimeAnalysis = Field(
        ...,
        description="Análisis de régimen de mercado."
    )
    anomalies_detected: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Anomalías detectadas por el sistema."
    )
    risk_adjustment_factor: float = Field(
        1.0,
        description="Factor de ajuste de riesgo recomendado (0-2)."
    )
    ai_confidence: float = Field(
        0.0,
        description="Confianza general en el análisis de IA (0-1)."
    )
    warnings: List[str] = Field(
        default_factory=list,
        description="Advertencias específicas sobre riesgos detectados."
    )
    position_sizing_recommendations: Dict[str, Any] = Field(
        default_factory=dict,
        description="Recomendaciones de tamaño de posición."
    )