"""
Módulo core.backtest: Proporciona un entorno de simulación para probar
el bot de trading con datos históricos, reutilizando los componentes
existentes del sistema.
"""

from .engine import BacktestEngine
from .analyzers import PerformanceAnalyzer

__all__ = [
    "BacktestEngine",
    "PerformanceAnalyzer"
]