"""
Módulo core.analysis.exceptions: Excepciones específicas para el módulo de análisis.
"""

from typing import Optional, Dict, Any
from datetime import datetime

class AnalysisError(Exception):
    """Clase base para excepciones de análisis."""
    
    def __init__(self, 
                 message: str, 
                 error_code: Optional[str] = None,
                 details: Optional[Dict[str, Any]] = None):
        self.message = message
        self.error_code = error_code or 'ANALYSIS_ERROR'
        self.details = details or {}
        self.timestamp = datetime.utcnow()
        super().__init__(self.message)

class MarketDataError(AnalysisError):
    """Errores relacionados con datos de mercado."""
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, 'MARKET_DATA_ERROR', details)

class DecisionEngineError(AnalysisError):
    """Errores relacionados con el motor de decisiones."""
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, 'DECISION_ENGINE_ERROR', details)

class ValidationError(AnalysisError):
    """Errores de validación en el análisis."""
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, 'VALIDATION_ERROR', details)

class DataProcessingError(AnalysisError):
    """Errores en el procesamiento de datos."""
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, 'DATA_PROCESSING_ERROR', details)