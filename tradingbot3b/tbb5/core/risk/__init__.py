# core/risk/__init__.py

"""
Paquete core.risk: Gestión de riesgos para el sistema de trading.
"""

from .models import RiskSettings, RiskMetrics
from .calculations import (
    calculate_drawdown,
    calculate_value_at_risk,
    calculate_sharpe_ratio,
    generate_risk_metrics
)
from .exceptions import RiskCalculationError, RiskRepositoryError

from .services import RiskManager

__all__ = [
    "RiskSettings",
    "RiskMetrics",
    "calculate_drawdown",
    "calculate_value_at_risk",
    "calculate_sharpe_ratio",
    "generate_risk_metrics",
    "RiskCalculationError",
    "RiskRepositoryError",
    "RiskManager"
]
