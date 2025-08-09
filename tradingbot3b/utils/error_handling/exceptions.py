# utils/error_handling/exceptions.py

"""
Excepciones personalizadas para el trading bot.
"""

class TradingBotError(Exception):
    """Clase base para excepciones del trading bot."""
    def __init__(self, message: str = "", *args, **kwargs):
        super().__init__(message, *args, **kwargs)
        self.message = message

class ValidationError(TradingBotError):
    """Error de validación de datos o configuración."""
    pass

class ExchangeError(TradingBotError):
    """Error en la comunicación con el exchange."""
    pass

class DatabaseError(TradingBotError):
    """Error en operaciones de base de datos."""
    pass

class ConfigurationError(TradingBotError):
    """Error en la configuración del bot."""
    pass

class ExecutionError(TradingBotError):
    """Error en la ejecución de órdenes."""
    pass

class StrategyError(TradingBotError):
    """Error en la lógica de estrategia de trading."""
    pass

class MonitoringError(TradingBotError):
    """Error en el sistema de monitoreo."""
    pass

class BacktestError(TradingBotError):
    """Excepción personalizada para errores en el backtest."""
    pass

class AnalysisError(TradingBotError):
    """Error relacionado con el análisis."""
    pass