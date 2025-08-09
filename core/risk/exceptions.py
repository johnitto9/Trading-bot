# core/risk/exceptions.py

"""
Módulo core.risk.exceptions: Excepciones específicas para la gestión de riesgos.
"""


class RiskError(Exception):
    """
    Excepción base para errores relacionados con la gestión de riesgos.
    """
    pass


class RiskServiceError(RiskError):
    """
    Excepción para errores en los servicios de gestión de riesgos.
    """
    pass


class RiskValidationError(RiskError):
    """
    Excepción para errores de validación en la gestión de riesgos.
    """
    pass


class RiskCalculationError(RiskError):
    """
    Excepción para errores en los cálculos de métricas de riesgo.
    """
    pass


class RiskLimitExceededError(RiskError):
    """
    Excepción para errores de límites excedidos en la gestión de riesgos.
    """
    def __init__(self, message: str, limit_type: str, current_value: float, threshold: float):
        super().__init__(message)
        self.limit_type = limit_type
        self.current_value = current_value
        self.threshold = threshold


class CircuitBreakerTriggeredError(RiskError):
    """
    Excepción para cuando un circuit breaker ha sido activado.
    """
    def __init__(self, message: str, reasons: list, expected_reset_time: str = None):
        super().__init__(message)
        self.reasons = reasons
        self.expected_reset_time = expected_reset_time


class PortfolioRiskLimitExceededError(RiskError):
    """
    Excepción para límites de riesgo de portfolio excedidos.
    """
    def __init__(self, message: str, risk_type: str, portfolio_details: dict):
        super().__init__(message)
        self.risk_type = risk_type
        self.portfolio_details = portfolio_details


class DrawdownLimitExceededError(RiskError):
    """
    Excepción para cuando se excede el límite de drawdown.
    """
    def __init__(self, message: str, current_drawdown: float, threshold: float):
        super().__init__(message)
        self.current_drawdown = current_drawdown
        self.threshold = threshold


class RiskRepositoryError(RiskError):
    """
    Excepción para errores relacionados con el repositorio de gestión de riesgos.
    """
    pass