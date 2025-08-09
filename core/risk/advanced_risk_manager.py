# core/risk/advanced_risk_manager.py

"""
Módulo core.risk.advanced_risk_manager: Sistema avanzado de gestión de riesgos 
con posicionamiento dinámico, protección de drawdown, monitoreo de portfolio
y circuit breakers para condiciones extremas de mercado.
"""

import logging
import asyncio
from typing import Dict, Any, List, Optional, Callable, Tuple, Union
from datetime import datetime, timezone, timedelta
import numpy as np
import pandas as pd

from core.risk.models import RiskMetrics, RiskSettings, CircuitBreakerEvent, PositionSizeResult
from core.risk.calculations import generate_risk_metrics, calculate_volatility_adjusted_position_size, calculate_value_at_risk
from core.risk.repository import RiskRepository
from core.risk.exceptions import RiskServiceError, CircuitBreakerTriggeredError
from core.risk.utils import format_percentage
from utils.logger import setup_module_logger, log_method_calls
from utils.logger.metric_logger import MetricLogger
from utils.error_handling.decorators import async_retry, log_exceptions, async_timing_decorator

logger = setup_module_logger('advanced_risk_manager')
metrics = MetricLogger('advanced_risk_manager')


class CircuitBreaker:
    """
    Implementa un sistema de circuit breakers para pausar operaciones 
    automáticamente ante condiciones extremas de mercado.
    """

    def __init__(self, config: Dict[str, Any], risk_repository: RiskRepository):
        """
        Inicializa el sistema de circuit breakers.

        Args:
            config (Dict[str, Any]): Configuración del circuit breaker
            risk_repository (RiskRepository): Repositorio para almacenar eventos
        """
        self.config = config.get('circuit_breaker', {})
        self.risk_repository = risk_repository
        self.logger = logging.getLogger(__name__)
        
        # Configuración de umbrales
        self.volatility_threshold = self.config.get('volatility_threshold', 0.05)
        self.drawdown_threshold = self.config.get('drawdown_threshold', 0.15)
        self.correlation_threshold = self.config.get('correlation_threshold', 0.85)
        self.rapid_movement_threshold = self.config.get('rapid_movement_threshold', 0.05)
        self.volume_spike_threshold = self.config.get('volume_spike_threshold', 3.0)
        
        # Estado del circuit breaker
        self.is_triggered = False
        self.last_reset = datetime.now(timezone.utc)
        self.cooldown_period = self.config.get('cooldown_period_minutes', 60)
        self.triggered_reasons = []
        
        # Condiciones para reinicio automático
        self.auto_reset_enabled = self.config.get('auto_reset_enabled', True)
        
        self.logger.info("Circuit Breaker inicializado con configuración: "
                        f"volatility={self.volatility_threshold}, "
                        f"drawdown={self.drawdown_threshold}, "
                        f"correlation={self.correlation_threshold}")
        metrics.increment('circuit_breaker_initialized')

    @log_method_calls
    async def check_conditions(self, market_data: Dict[str, Any]) -> bool:
        """
        Verifica si se deben activar los circuit breakers basado en condiciones de mercado.
        
        Args:
            market_data (Dict[str, Any]): Datos actuales del mercado

        Returns:
            bool: True si alguna condición se activó, False de lo contrario
        """
        if self.is_triggered:
            cooldown_elapsed = (datetime.now(timezone.utc) - self.last_reset).total_seconds() / 60
            if cooldown_elapsed < self.cooldown_period:
                self.logger.warning(f"Circuit Breaker sigue activado. Tiempo restante de cooldown: "
                                   f"{self.cooldown_period - cooldown_elapsed:.1f} minutos")
                return True
            
            if self.auto_reset_enabled:
                await self.reset("Período de enfriamiento completado")
            
        # Verificar condiciones que pueden activar el circuit breaker
        reasons = []
        
        # 1. Volatilidad extrema
        volatility = market_data.get('volatility', 0)
        if volatility > self.volatility_threshold:
            reasons.append(f"Volatilidad extrema detectada: {format_percentage(volatility)}")
        
        # 2. Drawdown rápido
        drawdown = market_data.get('current_drawdown', 0)
        if drawdown > self.drawdown_threshold:
            reasons.append(f"Drawdown crítico detectado: {format_percentage(drawdown)}")
        
        # 3. Alta correlación en movimientos bajistas
        correlation = market_data.get('correlation_risk', 0)
        if correlation > self.correlation_threshold:
            reasons.append(f"Alta correlación en activos: {correlation:.2f}")
        
        # 4. Movimiento rápido de precio
        price_movement = market_data.get('price_change_pct', 0)
        if abs(price_movement) > self.rapid_movement_threshold:
            reasons.append(f"Movimiento rápido de precio: {format_percentage(price_movement)}")
        
        # 5. Pico inusual de volumen
        volume_spike = market_data.get('volume_ratio', 1.0)
        if volume_spike > self.volume_spike_threshold:
            reasons.append(f"Pico inusual de volumen: {volume_spike:.2f}x promedio")
        
        if reasons:
            await self.trigger(reasons)
            return True
        
        return False

    @log_method_calls
    async def trigger(self, reasons: List[str]) -> None:
        """
        Activa el circuit breaker y registra el evento.
        
        Args:
            reasons (List[str]): Lista de razones que activaron el circuit breaker
        """
        self.is_triggered = True
        self.triggered_reasons = reasons
        self.last_reset = datetime.now(timezone.utc)
        
        event = CircuitBreakerEvent(
            timestamp=self.last_reset,
            reasons=reasons,
            expected_reset_time=self.last_reset + timedelta(minutes=self.cooldown_period)
        )
        
        try:
            await self.risk_repository.add_circuit_breaker_event(event)
            
            self.logger.error(f"¡CIRCUIT BREAKER ACTIVADO! Razones: {'; '.join(reasons)}")
            self.logger.error(f"Operaciones suspendidas hasta: "
                             f"{event.expected_reset_time.strftime('%Y-%m-%d %H:%M:%S UTC')}")
            
            metrics.increment('circuit_breaker_triggered')
        except Exception as e:
            self.logger.error(f"Error al registrar evento de Circuit Breaker: {e}")

    @log_method_calls
    async def reset(self, reason: str = "Reset manual") -> None:
        """
        Restablece el circuit breaker.
        
        Args:
            reason (str): Razón para el restablecimiento
        """
        if not self.is_triggered:
            return
        
        self.is_triggered = False
        self.triggered_reasons = []
        previous_reset = self.last_reset
        self.last_reset = datetime.now(timezone.utc)
        
        event = CircuitBreakerEvent(
            timestamp=self.last_reset,
            reasons=[f"Circuit Breaker restablecido: {reason}"],
            expected_reset_time=None,
            is_reset=True
        )
        
        try:
            await self.risk_repository.add_circuit_breaker_event(event)
            
            duration = (self.last_reset - previous_reset).total_seconds() / 60
            self.logger.info(f"Circuit Breaker restablecido después de {duration:.1f} minutos. Razón: {reason}")
            metrics.increment('circuit_breaker_reset')
        except Exception as e:
            self.logger.error(f"Error al registrar restablecimiento de Circuit Breaker: {e}")

    def is_active(self) -> bool:
        """
        Verifica si el circuit breaker está actualmente activado.
        
        Returns:
            bool: True si está activado, False de lo contrario
        """
        return self.is_triggered

    def get_status(self) -> Dict[str, Any]:
        """
        Obtiene el estado actual del circuit breaker.
        
        Returns:
            Dict[str, Any]: Estado del circuit breaker
        """
        status = {
            "is_triggered": self.is_triggered,
            "triggered_reasons": self.triggered_reasons,
            "last_reset": self.last_reset.isoformat(),
            "cooldown_period_minutes": self.cooldown_period
        }
        
        if self.is_triggered:
            cooldown_elapsed = (datetime.now(timezone.utc) - self.last_reset).total_seconds() / 60
            time_remaining = max(0, self.cooldown_period - cooldown_elapsed)
            expected_reset = (self.last_reset + timedelta(minutes=self.cooldown_period)).isoformat()
            
            status.update({
                "time_remaining_minutes": time_remaining,
                "expected_reset_time": expected_reset
            })
        
        return status


class PortfolioRiskMonitor:
    """
    Monitorea el riesgo a nivel de portfolio, evaluando correlaciones,
    exposición sectorial, y diversificación de activos.
    """

    def __init__(self, config: Dict[str, Any], risk_repository: RiskRepository):
        """
        Inicializa el monitor de riesgo de portfolio.

        Args:
            config (Dict[str, Any]): Configuración del monitor
            risk_repository (RiskRepository): Repositorio para almacenar métricas
        """
        self.config = config.get('portfolio_risk', {})
        self.risk_repository = risk_repository
        self.logger = logging.getLogger(__name__)
        
        # Configuración de umbrales
        self.max_allocation_pct = self.config.get('max_allocation_pct', 0.25)
        self.max_sector_allocation_pct = self.config.get('max_sector_allocation_pct', 0.40)
        self.correlation_threshold = self.config.get('correlation_threshold', 0.70)
        self.diversification_target = self.config.get('diversification_target', 5)
        
        # Métricas históricas
        self.asset_correlations = {}
        self.sector_allocations = {}
        self.asset_weights = {}
        
        self.logger.info("Portfolio Risk Monitor inicializado")
        metrics.increment('portfolio_risk_monitor_initialized')

    @log_method_calls
    @async_timing_decorator
    async def analyze_portfolio(self, positions: List[Dict[str, Any]], 
                               market_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analiza el riesgo del portfolio completo.
        
        Args:
            positions (List[Dict[str, Any]]): Lista de posiciones abiertas
            market_data (Dict[str, Any]): Datos de mercado actuales

        Returns:
            Dict[str, Any]: Análisis de riesgo del portfolio
        """
        try:
            if not positions:
                return self._empty_portfolio_analysis()
            
            # 1. Calcular allocation por activo
            total_value = sum(p.get('value', 0) for p in positions)
            self.asset_weights = {
                p.get('symbol'): p.get('value', 0) / total_value if total_value > 0 else 0
                for p in positions
            }
            
            # 2. Calcular exposición por sector (si hay información disponible)
            sectors = {}
            for p in positions:
                sector = p.get('sector', 'unknown')
                if sector not in sectors:
                    sectors[sector] = 0
                sectors[sector] += p.get('value', 0) / total_value if total_value > 0 else 0
            self.sector_allocations = sectors
            
            # 3. Actualizar matriz de correlaciones (requerirá datos históricos)
            self._update_correlations(positions, market_data)
            
            # 4. Calcular métricas de portfolio
            over_allocated_assets = [
                symbol for symbol, weight in self.asset_weights.items() 
                if weight > self.max_allocation_pct
            ]
            
            over_allocated_sectors = [
                sector for sector, weight in self.sector_allocations.items() 
                if weight > self.max_sector_allocation_pct
            ]
            
            high_correlations = self._identify_high_correlations()
            
            # 5. Calcular VaR del portfolio
            portfolio_var = self._calculate_portfolio_var(positions, market_data)
            
            # 6. Evaluar diversificación
            diversification_score = min(1.0, len(positions) / self.diversification_target)
            
            analysis = {
                "total_value": total_value,
                "asset_count": len(positions),
                "diversification_score": diversification_score,
                "asset_weights": self.asset_weights,
                "sector_allocations": self.sector_allocations,
                "portfolio_var": portfolio_var,
                "over_allocated_assets": over_allocated_assets,
                "over_allocated_sectors": over_allocated_sectors,
                "high_correlations": high_correlations,
                "risk_level": self._determine_portfolio_risk_level(
                    diversification_score,
                    over_allocated_assets,
                    over_allocated_sectors,
                    high_correlations,
                    portfolio_var
                )
            }
            
            # Guardar análisis en el repositorio
            await self.risk_repository.add_portfolio_analysis(analysis)
            metrics.increment('portfolio_analysis_completed')
            
            self.logger.info(f"Análisis de portfolio completado. "
                            f"Diversificación: {diversification_score:.2f}, "
                            f"Nivel de riesgo: {analysis['risk_level']}")
            
            return analysis
            
        except Exception as e:
            self.logger.error(f"Error analizando portfolio: {e}")
            metrics.increment('portfolio_analysis_error')
            return self._empty_portfolio_analysis()

    def _update_correlations(self, positions: List[Dict[str, Any]], 
                            market_data: Dict[str, Any]) -> None:
        """
        Actualiza la matriz de correlaciones entre activos.
        
        Args:
            positions (List[Dict[str, Any]]): Posiciones actuales
            market_data (Dict[str, Any]): Datos de mercado con información histórica
        """
        try:
            # Esta implementación asume que market_data contiene series históricas de precios
            # para calcular correlaciones. Si no es así, necesitarías adaptar esta lógica.
            
            symbols = [p.get('symbol') for p in positions]
            price_history = {}
            
            # Extraer historiales de precio para cada activo
            for symbol in symbols:
                if symbol in market_data and 'price_history' in market_data[symbol]:
                    price_history[symbol] = market_data[symbol]['price_history']
            
            # Calcular correlaciones si hay suficientes datos
            if len(price_history) >= 2:
                df = pd.DataFrame(price_history)
                correlation_matrix = df.corr()
                
                # Actualizar el diccionario de correlaciones
                for symbol1 in symbols:
                    if symbol1 not in correlation_matrix:
                        continue
                    
                    if symbol1 not in self.asset_correlations:
                        self.asset_correlations[symbol1] = {}
                    
                    for symbol2 in symbols:
                        if symbol2 not in correlation_matrix or symbol1 == symbol2:
                            continue
                        
                        self.asset_correlations[symbol1][symbol2] = correlation_matrix.loc[symbol1, symbol2]
            
        except Exception as e:
            self.logger.error(f"Error actualizando correlaciones: {e}")

    def _identify_high_correlations(self) -> List[Dict[str, Any]]:
        """
        Identifica pares de activos con alta correlación.
        
        Returns:
            List[Dict[str, Any]]: Lista de pares con alta correlación
        """
        high_correlations = []
        
        for symbol1, correlations in self.asset_correlations.items():
            for symbol2, corr_value in correlations.items():
                if corr_value > self.correlation_threshold:
                    high_correlations.append({
                        "pair": (symbol1, symbol2),
                        "correlation": corr_value
                    })
        
        return high_correlations

    def _calculate_portfolio_var(self, positions: List[Dict[str, Any]], 
                                market_data: Dict[str, Any]) -> float:
        """
        Calcula el Value at Risk (VaR) del portfolio.
        
        Args:
            positions (List[Dict[str, Any]]): Posiciones abiertas
            market_data (Dict[str, Any]): Datos de mercado

        Returns:
            float: VaR del portfolio al 95% de confianza
        """
        try:
            # Implementación simplificada de VaR - podría mejorarse con métodos
            # más sofisticados como simulación histórica o Monte Carlo
            portfolio_value = sum(p.get('value', 0) for p in positions)
            
            # Usar volatilidad promedio ponderada como aproximación
            weighted_volatility = 0
            for p in positions:
                symbol = p.get('symbol')
                weight = p.get('value', 0) / portfolio_value if portfolio_value > 0 else 0
                if symbol in market_data and 'volatility' in market_data[symbol]:
                    weighted_volatility += weight * market_data[symbol]['volatility']
                else:
                    # Valor predeterminado si no hay datos disponibles
                    weighted_volatility += weight * 0.03
            
            # Calcular VaR con distribución normal estándar (1.65 para 95% de confianza)
            var_95 = portfolio_value * weighted_volatility * 1.65
            
            return var_95
            
        except Exception as e:
            self.logger.error(f"Error calculando Portfolio VaR: {e}")
            return 0.0

    def _determine_portfolio_risk_level(self, 
                                      diversification_score: float,
                                      over_allocated_assets: List[str],
                                      over_allocated_sectors: List[str],
                                      high_correlations: List[Dict[str, Any]],
                                      portfolio_var: float) -> str:
        """
        Determina el nivel de riesgo del portfolio basado en múltiples factores.
        
        Args:
            diversification_score (float): Puntuación de diversificación
            over_allocated_assets (List[str]): Activos con sobre-asignación
            over_allocated_sectors (List[str]): Sectores con sobre-asignación
            high_correlations (List[Dict[str, Any]]): Pares con alta correlación
            portfolio_var (float): Value at Risk del portfolio

        Returns:
            str: Nivel de riesgo (LOW, MEDIUM, HIGH, CRITICAL)
        """
        risk_points = 0
        
        # Baja diversificación
        if diversification_score < 0.5:
            risk_points += 2
        elif diversification_score < 0.7:
            risk_points += 1
        
        # Sobre-asignación de activos
        risk_points += len(over_allocated_assets)
        
        # Sobre-asignación de sectores
        risk_points += len(over_allocated_sectors) * 2
        
        # Altas correlaciones
        risk_points += min(3, len(high_correlations))
        
        # Interpretar puntuación
        if risk_points >= 7:
            return "CRITICAL"
        elif risk_points >= 5:
            return "HIGH"
        elif risk_points >= 3:
            return "MEDIUM"
        else:
            return "LOW"

    def _empty_portfolio_analysis(self) -> Dict[str, Any]:
        """
        Crea un análisis de portfolio vacío para casos de error o sin posiciones.
        
        Returns:
            Dict[str, Any]: Análisis vacío
        """
        return {
            "total_value": 0,
            "asset_count": 0,
            "diversification_score": 0,
            "asset_weights": {},
            "sector_allocations": {},
            "portfolio_var": 0,
            "over_allocated_assets": [],
            "over_allocated_sectors": [],
            "high_correlations": [],
            "risk_level": "LOW"
        }


class DrawdownProtection:
    """
    Implementa mecanismos de protección contra drawdowns, realizando
    acciones de mitigación cuando se alcanzan ciertos umbrales.
    """

    def __init__(self, config: Dict[str, Any], risk_repository: RiskRepository):
        """
        Inicializa el sistema de protección contra drawdowns.

        Args:
            config (Dict[str, Any]): Configuración del sistema
            risk_repository (RiskRepository): Repositorio para almacenar eventos
        """
        self.config = config.get('drawdown_protection', {})
        self.risk_repository = risk_repository
        self.logger = logging.getLogger(__name__)
        
        # Umbrales de drawdown y acciones correspondientes
        self.thresholds = self.config.get('thresholds', [
            {"level": 0.05, "action": "MONITOR", "reduce_exposure": 0.0},
            {"level": 0.10, "action": "REDUCE_RISK", "reduce_exposure": 0.25},
            {"level": 0.15, "action": "SIGNIFICANT_REDUCTION", "reduce_exposure": 0.50},
            {"level": 0.20, "action": "HEDGE", "reduce_exposure": 0.75},
            {"level": 0.25, "action": "STOP_TRADING", "reduce_exposure": 1.0}
        ])
        
        # Estado actual
        self.current_drawdown = 0.0
        self.current_threshold_index = 0
        self.peak_account_value = 0.0
        self.actions_taken = []
        
        # Configuración de recuperación
        self.recovery_factor = self.config.get('recovery_factor', 0.5)  # % de recuperación necesario para reducir nivel
        
        self.logger.info(f"Drawdown Protection inicializado con {len(self.thresholds)} niveles de protección")
        metrics.increment('drawdown_protection_initialized')

    @log_method_calls
    async def update(self, account_value: float) -> Dict[str, Any]:
        """
        Actualiza el estado del drawdown y determina acciones necesarias.
        
        Args:
            account_value (float): Valor actual de la cuenta

        Returns:
            Dict[str, Any]: Estado actual y acciones recomendadas
        """
        try:
            # Actualizar pico si es un nuevo máximo
            if account_value > self.peak_account_value:
                self.peak_account_value = account_value
                
                # Verificar si hemos recuperado suficiente para reducir nivel de protección
                if self.current_threshold_index > 0:
                    recovery = (account_value - self.peak_account_value * (1 - self.current_drawdown)) / (self.peak_account_value * self.current_drawdown)
                    if recovery > self.recovery_factor:
                        self.current_threshold_index = max(0, self.current_threshold_index - 1)
                        
                        action = {
                            "type": "RECOVERY",
                            "timestamp": datetime.now(timezone.utc),
                            "previous_drawdown": self.current_drawdown,
                            "current_drawdown": 0.0,
                            "threshold_level": self.thresholds[self.current_threshold_index]["level"],
                            "action": self.thresholds[self.current_threshold_index]["action"],
                            "reduce_exposure": self.thresholds[self.current_threshold_index]["reduce_exposure"]
                        }
                        
                        self.actions_taken.append(action)
                        self.logger.info(f"Recuperación detectada. Nivel de protección reducido a {self.current_threshold_index}")
            
            # Calcular drawdown actual
            if self.peak_account_value > 0:
                self.current_drawdown = (self.peak_account_value - account_value) / self.peak_account_value
            else:
                self.current_drawdown = 0.0
            
            # Verificar si necesitamos cambiar nivel de protección
            new_threshold_index = self.current_threshold_index
            for i, threshold in enumerate(self.thresholds):
                if self.current_drawdown >= threshold["level"]:
                    new_threshold_index = i
            
            # Si incrementamos nivel, registrar acción
            if new_threshold_index > self.current_threshold_index:
                self.current_threshold_index = new_threshold_index
                
                action = {
                    "type": "PROTECTION",
                    "timestamp": datetime.now(timezone.utc),
                    "current_drawdown": self.current_drawdown,
                    "threshold_level": self.thresholds[self.current_threshold_index]["level"],
                    "action": self.thresholds[self.current_threshold_index]["action"],
                    "reduce_exposure": self.thresholds[self.current_threshold_index]["reduce_exposure"]
                }
                
                self.actions_taken.append(action)
                
                # Registrar en repositorio
                await self.risk_repository.add_drawdown_protection_event(action)
                
                self.logger.warning(
                    f"Activada protección de drawdown nivel {self.current_threshold_index}: "
                    f"{action['action']} - Reducir exposición: {action['reduce_exposure']*100:.1f}%"
                )
                metrics.increment('drawdown_protection_triggered')
            
            # Resultado con estado actual y acción recomendada
            result = {
                "peak_value": self.peak_account_value,
                "current_value": account_value,
                "current_drawdown": self.current_drawdown,
                "protection_level": self.current_threshold_index,
                "recommended_action": self.thresholds[self.current_threshold_index]["action"],
                "reduce_exposure": self.thresholds[self.current_threshold_index]["reduce_exposure"],
                "last_action": self.actions_taken[-1] if self.actions_taken else None
            }
            
            return result
            
        except Exception as e:
            self.logger.error(f"Error actualizando drawdown protection: {e}")
            metrics.increment('drawdown_protection_error')
            return {
                "peak_value": self.peak_account_value,
                "current_value": account_value,
                "current_drawdown": 0,
                "protection_level": 0,
                "recommended_action": "ERROR",
                "reduce_exposure": 0,
                "error": str(e)
            }

    @log_method_calls
    def get_position_adjustment(self, base_position_size: float) -> float:
        """
        Calcula el ajuste de tamaño de posición basado en el nivel actual de drawdown.
        
        Args:
            base_position_size (float): Tamaño de posición base

        Returns:
            float: Tamaño de posición ajustado
        """
        if self.current_threshold_index < 0:
            return base_position_size
        
        reduction = self.thresholds[self.current_threshold_index]["reduce_exposure"]
        adjusted_size = base_position_size * (1 - reduction)
        
        return adjusted_size

    @log_method_calls
    def reset(self) -> None:
        """
        Restablece la protección de drawdown (normalmente después de cambiar de cuentas o período).
        """
        self.current_drawdown = 0.0
        self.current_threshold_index = 0
        self.peak_account_value = 0.0
        self.actions_taken = []
        self.logger.info("Protección de drawdown restablecida")
        metrics.increment('drawdown_protection_reset')

    def get_history(self) -> List[Dict[str, Any]]:
        """
        Obtiene el historial de acciones de protección.
        
        Returns:
            List[Dict[str, Any]]: Historial de acciones tomadas
        """
        return self.actions_taken


class DynamicPositionSizer:
    """
    Calcula tamaños de posición dinámicamente basado en volatilidad,
    balance de cuenta, y nivel de riesgo actual.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa el calculador de tamaño de posición dinámico.

        Args:
            config (Dict[str, Any]): Configuración del componente
        """
        self.config = config.get('position_sizing', {})
        self.logger = logging.getLogger(__name__)
        
        # Parámetros base
        self.default_risk_per_trade = self.config.get('default_risk_per_trade', 0.02)
        self.atr_multiplier = self.config.get('atr_multiplier', 2.0)
        self.min_position_size = self.config.get('min_position_size', 0.001)
        self.max_position_size_pct = self.config.get('max_position_size_pct', 0.1)
        
        # Factores de ajuste
        self.volatility_scaling = self.config.get('volatility_scaling', True)
        self.confidence_scaling = self.config.get('confidence_scaling', True)
        self.entry_quality_scaling = self.config.get('entry_quality_scaling', True)
        
        # Límites de apalancamiento
        self.max_leverage = self.config.get('max_leverage', 3.0)
        self.leverage_tiers = self.config.get('leverage_tiers', [
            {"volatility": 0.01, "max_leverage": 3.0},
            {"volatility": 0.02, "max_leverage": 2.0},
            {"volatility": 0.03, "max_leverage": 1.5},
            {"volatility": 0.05, "max_leverage": 1.0}
        ])
        
        self.logger.info("Dynamic Position Sizer inicializado")
        metrics.increment('dynamic_position_sizer_initialized')

    @log_method_calls
    def calculate(self, 
                account_balance: float,
                symbol: str,
                price: float,
                atr: Optional[float] = None,
                volatility: Optional[float] = None,
                signal_confidence: float = 0.5,
                entry_quality: float = 0.5,
                max_risk_pct: Optional[float] = None) -> PositionSizeResult:
        """
        Calcula el tamaño de posición óptimo basado en múltiples factores.
        
        Args:
            account_balance (float): Balance actual de la cuenta
            symbol (str): Símbolo del par de trading
            price (float): Precio actual del activo
            atr (Optional[float]): ATR (Average True Range) del activo
            volatility (Optional[float]): Volatilidad del activo
            signal_confidence (float): Confianza de la señal (0.0-1.0)
            entry_quality (float): Calidad de la entrada (0.0-1.0)
            max_risk_pct (Optional[float]): Porcentaje máximo de riesgo opcional

        Returns:
            PositionSizeResult: Resultado detallado con tamaño de posición y cálculos
        """
        try:
            self.logger.debug(f"Calculando tamaño para {symbol} a ${price:.2f}, "
                              f"confianza: {signal_confidence:.2f}, calidad: {entry_quality:.2f}")
            
            # 1. Establecer riesgo base por operación
            risk_per_trade = max_risk_pct if max_risk_pct is not None else self.default_risk_per_trade
            
            # 2. Determinar stop loss (preferencia: ATR, volatilidad, porcentaje fijo)
            stop_distance_pct = 0.02  # Valor predeterminado 2%
            
            if atr is not None and atr > 0:
                stop_distance_pct = (atr * self.atr_multiplier) / price
            elif volatility is not None and volatility > 0:
                stop_distance_pct = volatility * self.atr_multiplier
            
            # 3. Ajustar basado en factores (volatilidad, confianza, calidad)
            risk_adjustment = 1.0
            
            # Escalado por volatilidad
            if self.volatility_scaling and volatility is not None:
                volatility_factor = self._calculate_volatility_factor(volatility)
                risk_adjustment *= volatility_factor
            
            # Escalado por confianza
            if self.confidence_scaling:
                confidence_factor = self._calculate_confidence_factor(signal_confidence)
                risk_adjustment *= confidence_factor
            
            # Escalado por calidad de entrada
            if self.entry_quality_scaling:
                quality_factor = self._calculate_quality_factor(entry_quality)
                risk_adjustment *= quality_factor
            
            # 4. Calcular riesgo monetario y tamaño
            adjusted_risk_pct = risk_per_trade * risk_adjustment
            risk_amount = account_balance * adjusted_risk_pct
            
            # 5. Determinar apalancamiento máximo permitido
            max_leverage = self._get_max_leverage(volatility)
            
            # 6. Calcular tamaño de posición
            position_value = risk_amount / stop_distance_pct
            position_value = min(position_value, account_balance * max_leverage)
            position_value = min(position_value, account_balance * self.max_position_size_pct)
            
            position_size = position_value / price
            position_size = max(position_size, self.min_position_size)
            
            # 7. Calcular stop loss y take profit en precio
            stop_price = price * (1 - stop_distance_pct) 
            take_profit_price = price + (price - stop_price) * 2  # R:R de 1:2 por defecto
            
            # 8. Crear resultado
            result = PositionSizeResult(
                symbol=symbol,
                base_price=price,
                account_balance=account_balance,
                position_size=position_size,
                position_value=position_size * price,
                stop_loss_price=stop_price,
                take_profit_price=take_profit_price,
                risk_percent=adjusted_risk_pct,
                risk_amount=risk_amount,
                risk_reward_ratio=2.0,
                effective_leverage=position_value / account_balance,
                max_leverage=max_leverage,
                volatility=volatility,
                atr=atr,
                factors={
                    "volatility_factor": volatility_factor if self.volatility_scaling and volatility is not None else 1.0,
                    "confidence_factor": confidence_factor if self.confidence_scaling else 1.0,
                    "quality_factor": quality_factor if self.entry_quality_scaling else 1.0
                }
            )
            
            self.logger.debug(f"Tamaño calculado: {position_size:.6f} ({position_value:.2f} USD), "
                             f"stop: ${stop_price:.2f}, riesgo: ${risk_amount:.2f}")
            metrics.increment('position_size_calculated')
            
            return result
            
        except Exception as e:
            self.logger.error(f"Error calculando tamaño de posición: {e}")
            metrics.increment('position_size_calculation_error')
            
            # Devuelve un resultado seguro en caso de error
            return PositionSizeResult(
                symbol=symbol,
                base_price=price,
                account_balance=account_balance,
                position_size=0,
                position_value=0,
                stop_loss_price=0,
                take_profit_price=0,
                risk_percent=0,
                risk_amount=0,
                risk_reward_ratio=0,
                effective_leverage=0,
                max_leverage=0,
                volatility=volatility,
                atr=atr,
                error=str(e)
            )
    
    def _calculate_volatility_factor(self, volatility: float) -> float:
        """
        Calcula el factor de ajuste basado en volatilidad (menor volatilidad, mayor tamaño).
        
        Args:
            volatility (float): Volatilidad del activo

        Returns:
            float: Factor de ajuste (0.2-1.5)
        """
        # Volatilidad baja (< 1%) -> factor 1.5 (posición 50% más grande)
        # Volatilidad normal (1-3%) -> factor 1.0 (sin ajuste)
        # Volatilidad alta (> 5%) -> factor 0.2 (posición 80% más pequeña)
        
        if volatility < 0.01:
            return 1.5
        elif volatility < 0.03:
            return 1.0
        elif volatility < 0.05:
            return 0.5
        else:
            return 0.2

    def _calculate_confidence_factor(self, confidence: float) -> float:
        """
        Calcula el factor de ajuste basado en la confianza de la señal.
        
        Args:
            confidence (float): Confianza de la señal (0.0-1.0)

        Returns:
            float: Factor de ajuste (0.0-2.0)
        """
        # Confianza baja (< 0.3) -> factor 0.2
        # Confianza media (0.3-0.7) -> factor proporcional 0.2-1.0
        # Confianza alta (> 0.7) -> factor 1.0-2.0
        
        if confidence < 0.3:
            return 0.2
        elif confidence < 0.7:
            # Mapeo lineal de 0.3-0.7 a 0.2-1.0
            return 0.2 + (confidence - 0.3) * (0.8 / 0.4)
        else:
            # Mapeo lineal de 0.7-1.0 a 1.0-2.0
            return 1.0 + (confidence - 0.7) * (1.0 / 0.3)

    def _calculate_quality_factor(self, quality: float) -> float:
        """
        Calcula el factor de ajuste basado en la calidad de la entrada.
        
        Args:
            quality (float): Calidad de la entrada (0.0-1.0)

        Returns:
            float: Factor de ajuste (0.25-1.5)
        """
        # Calidad baja (< 0.3) -> factor 0.25
        # Calidad media (0.3-0.7) -> factor proporcional 0.25-1.0
        # Calidad alta (> 0.7) -> factor 1.0-1.5
        
        if quality < 0.3:
            return 0.25
        elif quality < 0.7:
            # Mapeo lineal de 0.3-0.7 a 0.25-1.0
            return 0.25 + (quality - 0.3) * (0.75 / 0.4)
        else:
            # Mapeo lineal de 0.7-1.0 a 1.0-1.5
            return 1.0 + (quality - 0.7) * (0.5 / 0.3)

    def _get_max_leverage(self, volatility: Optional[float]) -> float:
        """
        Determina el apalancamiento máximo permitido basado en volatilidad.
        
        Args:
            volatility (Optional[float]): Volatilidad del activo

        Returns:
            float: Apalancamiento máximo permitido
        """
        if volatility is None:
            return 1.0  # Valor seguro si no hay datos de volatilidad
        
        # Encontrar el tier correspondiente (ordenados de menor a mayor volatilidad)
        for tier in sorted(self.leverage_tiers, key=lambda x: x["volatility"]):
            if volatility <= tier["volatility"]:
                return tier["max_leverage"]
        
        # Para volatilidad mayor que el último tier, usar el valor más bajo
        return self.leverage_tiers[-1]["max_leverage"]


class StopLossManager:
    """
    Gestiona dinámicamente los stop loss para maximizar ganancias y 
    minimizar pérdidas basándose en condiciones de mercado.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa el gestor de stop loss.

        Args:
            config (Dict[str, Any]): Configuración del gestor
        """
        self.config = config.get('stop_loss', {})
        self.logger = logging.getLogger(__name__)
        
        # Parámetros de configuración
        self.atr_multiplier = self.config.get('atr_multiplier', 2.0)
        self.trailing_enabled = self.config.get('trailing_enabled', True)
        self.trailing_activation_pct = self.config.get('trailing_activation_pct', 0.01)
        self.trailing_distance_pct = self.config.get('trailing_distance_pct', 0.02)
        
        # Parámetros para breakeven
        self.breakeven_enabled = self.config.get('breakeven_enabled', True)
        self.breakeven_target_pct = self.config.get('breakeven_target_pct', 0.01)
        self.breakeven_buffer_pct = self.config.get('breakeven_buffer_pct', 0.001)
        
        # Parámetros de take profit
        self.take_profit_ratio = self.config.get('take_profit_ratio', 2.0)
        self.split_take_profit = self.config.get('split_take_profit', False)
        self.take_profit_levels = self.config.get('take_profit_levels', [
            {"target": 1.0, "close_pct": 0.3},
            {"target": 1.5, "close_pct": 0.5},
            {"target": 2.0, "close_pct": 1.0}
        ])
        
        self.logger.info("Stop Loss Manager inicializado con configuración: "
                        f"ATR multiplier={self.atr_multiplier}, "
                        f"trailing={self.trailing_enabled}, "
                        f"breakeven={self.breakeven_enabled}")
        metrics.increment('stop_loss_manager_initialized')

    @log_method_calls
    def calculate_initial_stops(self, 
                             price: float,
                             side: str,
                             atr: Optional[float] = None,
                             volatility: Optional[float] = None) -> Dict[str, float]:
        """
        Calcula los valores iniciales de stop loss y take profit.
        
        Args:
            price (float): Precio de entrada de la posición
            side (str): Dirección de la posición ('BUY' o 'SELL')
            atr (Optional[float]): ATR (Average True Range) del activo
            volatility (Optional[float]): Volatilidad del activo

        Returns:
            Dict[str, float]: Stop loss y take profit calculados
        """
        try:
            # Determinar stop distance (preferencia: ATR, volatilidad, porcentaje fijo)
            stop_distance_pct = 0.02  # Valor predeterminado 2%
            
            if atr is not None and atr > 0:
                stop_distance_pct = (atr * self.atr_multiplier) / price
            elif volatility is not None and volatility > 0:
                stop_distance_pct = volatility * self.atr_multiplier
            
            # Calcular stop loss y take profit basado en side
            if side == "BUY":
                stop_loss = price * (1 - stop_distance_pct)
                take_profit = price + (price - stop_loss) * self.take_profit_ratio
            else:  # SELL
                stop_loss = price * (1 + stop_distance_pct)
                take_profit = price - (stop_loss - price) * self.take_profit_ratio
            
            # Si hay take profit por niveles, calcularlos
            take_profit_levels = []
            if self.split_take_profit:
                for level in self.take_profit_levels:
                    if side == "BUY":
                        tp_price = price + (price - stop_loss) * level["target"]
                    else:
                        tp_price = price - (stop_loss - price) * level["target"]
                    
                    take_profit_levels.append({
                        "price": tp_price,
                        "close_pct": level["close_pct"]
                    })
            
            result = {
                "stop_loss": stop_loss,
                "take_profit": take_profit,
                "stop_distance_pct": stop_distance_pct,
                "initial_price": price,
                "risk_reward_ratio": self.take_profit_ratio
            }
            
            if self.split_take_profit:
                result["take_profit_levels"] = take_profit_levels
            
            self.logger.debug(f"Stops calculados para {side} a {price}: "
                             f"SL={stop_loss:.6f}, TP={take_profit:.6f}")
            metrics.increment('initial_stops_calculated')
            
            return result
            
        except Exception as e:
            self.logger.error(f"Error calculando stops iniciales: {e}")
            metrics.increment('initial_stops_calculation_error')
            
            # Devuelve stops genéricos en caso de error
            if side == "BUY":
                stop_loss = price * 0.98
                take_profit = price * 1.04
            else:
                stop_loss = price * 1.02
                take_profit = price * 0.96
                
            return {
                "stop_loss": stop_loss,
                "take_profit": take_profit,
                "stop_distance_pct": 0.02,
                "initial_price": price,
                "risk_reward_ratio": 2.0,
                "error": str(e)
            }

    @log_method_calls
    def update_stops(self, 
                   position: Dict[str, Any],
                   current_price: float) -> Dict[str, Union[float, str]]:
        """
        Actualiza los stops dinámicamente basado en movimiento de precio.
        
        Args:
            position (Dict[str, Any]): Datos de la posición
            current_price (float): Precio actual del activo

        Returns:
            Dict[str, Union[float, str]]: Stops actualizados y acciones realizadas
        """
        try:
            initial_price = position.get('open_price', position.get('initial_price'))
            current_stop = position.get('stop_loss')
            side = position.get('side', '')
            
            if not initial_price or not current_stop or not side:
                raise ValueError("Datos de posición incompletos")
            
            action = "NO_CHANGE"
            new_stop = current_stop
            
            # Calcular el profit actual (en términos de distancia de precio)
            if side == "BUY":
                profit_distance = current_price - initial_price
                profit_pct = profit_distance / initial_price if initial_price > 0 else 0
            else:  # SELL
                profit_distance = initial_price - current_price
                profit_pct = profit_distance / initial_price if initial_price > 0 else 0
            
            # 1. Verificar trailing stop
            if self.trailing_enabled and profit_pct >= self.trailing_activation_pct:
                if side == "BUY":
                    # Para posiciones largas, el trailing stop se mueve hacia arriba
                    trailing_stop = current_price * (1 - self.trailing_distance_pct)
                    if trailing_stop > current_stop:
                        new_stop = trailing_stop
                        action = "TRAILING_STOP"
                else:  # SELL
                    # Para posiciones cortas, el trailing stop se mueve hacia abajo
                    trailing_stop = current_price * (1 + self.trailing_distance_pct)
                    if trailing_stop < current_stop or current_stop == 0:
                        new_stop = trailing_stop
                        action = "TRAILING_STOP"
            
            # 2. Verificar breakeven si aún no se ha activado el trailing
            elif self.breakeven_enabled and action == "NO_CHANGE" and profit_pct >= self.breakeven_target_pct:
                if side == "BUY":
                    breakeven_stop = initial_price * (1 + self.breakeven_buffer_pct)
                    if breakeven_stop > current_stop:
                        new_stop = breakeven_stop
                        action = "BREAKEVEN"
                else:  # SELL
                    breakeven_stop = initial_price * (1 - self.breakeven_buffer_pct)
                    if breakeven_stop < current_stop or current_stop == 0:
                        new_stop = breakeven_stop
                        action = "BREAKEVEN"
            
            result = {
                "stop_loss": new_stop,
                "take_profit": position.get('take_profit'),
                "action_taken": action,
                "profit_pct": profit_pct
            }
            
            if action != "NO_CHANGE":
                self.logger.info(f"Stop actualizado para {side} ({position.get('symbol', 'unknown')}): "
                                f"{action} de {current_stop:.6f} a {new_stop:.6f}, profit: {profit_pct:.2%}")
                metrics.increment(f'stop_updated_{action.lower()}')
            
            return result
            
        except Exception as e:
            self.logger.error(f"Error actualizando stops: {e}")
            metrics.increment('stop_update_error')
            return {
                "stop_loss": position.get('stop_loss', 0),
                "take_profit": position.get('take_profit', 0),
                "action_taken": "ERROR",
                "error": str(e)
            }

    @log_method_calls
    def check_take_profit_levels(self, 
                               position: Dict[str, Any],
                               current_price: float) -> Dict[str, Any]:
        """
        Verifica si se han alcanzado niveles de take profit para cierre parcial.
        
        Args:
            position (Dict[str, Any]): Datos de la posición
            current_price (float): Precio actual del activo

        Returns:
            Dict[str, Any]: Acción recomendada para take profit
        """
        try:
            if not self.split_take_profit or 'take_profit_levels' not in position:
                return {"action": "NO_ACTION", "close_pct": 0}
            
            initial_price = position.get('open_price', position.get('initial_price'))
            side = position.get('side', '')
            
            if not initial_price or not side:
                raise ValueError("Datos de posición incompletos")
            
            # Verificar niveles de take profit
            for level in position['take_profit_levels']:
                tp_price = level['price']
                close_pct = level['close_pct']
                
                # Verificar si ya se ha tomado parcialmente este nivel
                if level.get('reached', False):
                    continue
                
                # Comprobar si se ha alcanzado el nivel
                if (side == "BUY" and current_price >= tp_price) or \
                   (side == "SELL" and current_price <= tp_price):
                    
                    # Marcar como alcanzado
                    level['reached'] = True
                    
                    self.logger.info(f"Take profit alcanzado para {side}: "
                                    f"nivel {tp_price:.6f}, cerrar {close_pct:.0%}")
                    metrics.increment('take_profit_level_reached')
                    
                    return {
                        "action": "PARTIAL_CLOSE",
                        "close_pct": close_pct,
                        "level_price": tp_price
                    }
            
            return {"action": "NO_ACTION", "close_pct": 0}
            
        except Exception as e:
            self.logger.error(f"Error verificando niveles take profit: {e}")
            metrics.increment('take_profit_check_error')
            return {"action": "ERROR", "close_pct": 0, "error": str(e)}


class AdvancedRiskManager:
    """
    Sistema avanzado de gestión de riesgos que integra posicionamiento dinámico,
    protección de drawdown, circuit breakers, monitoreo de portfolio y 
    gestión de stop loss.
    """

    def __init__(self, config: Dict[str, Any], risk_repository: RiskRepository):
        """
        Inicializa el gestor avanzado de riesgos.

        Args:
            config (Dict[str, Any]): Configuración del gestor de riesgos
            risk_repository (RiskRepository): Repositorio para almacenar métricas
        """
        self.config = config
        self.risk_repository = risk_repository
        self.logger = logging.getLogger(__name__)
        
        # Inicializar componentes
        self.circuit_breaker = CircuitBreaker(config, risk_repository)
        self.portfolio_monitor = PortfolioRiskMonitor(config, risk_repository)
        self.drawdown_protection = DrawdownProtection(config, risk_repository)
        self.position_sizer = DynamicPositionSizer(config)
        self.stop_loss_manager = StopLossManager(config)
        
        # Estado de la cuenta
        self.account_balance = 0.0
        self.account_equity = 0.0
        self.open_positions = []
        
        self.logger.info("Advanced Risk Manager inicializado")
        metrics.increment('advanced_risk_manager_initialized')

    @log_method_calls
    @async_retry(
        max_attempts=5,
        delay=2,
        backoff_factor=2,
        exceptions=(RiskServiceError,),
        logger=logger
    )
    @log_exceptions(logger, reraise_as=RiskServiceError)
    async def initialize(self, account_data: Dict[str, Any]) -> None:
        """
        Inicializa el gestor de riesgos con datos de la cuenta.
        
        Args:
            account_data (Dict[str, Any]): Datos de la cuenta
        """
        try:
            self.account_balance = account_data.get('balance', 0.0)
            self.account_equity = account_data.get('equity', self.account_balance)
            self.open_positions = account_data.get('positions', [])
            
            # Inicializar drawdown protection con el valor pico inicial
            if self.account_equity > 0:
                self.drawdown_protection.peak_account_value = self.account_equity
            
            self.logger.info(f"Risk Manager inicializado con balance: {self.account_balance}, "
                            f"equity: {self.account_equity}, "
                            f"posiciones: {len(self.open_positions)}")
            metrics.increment('risk_manager_initialized')
            
        except Exception as e:
            self.logger.error(f"Error inicializando Risk Manager: {e}")
            raise RiskServiceError(f"Error inicializando Risk Manager: {e}") from e

    @log_method_calls
    @async_timing_decorator
    async def evaluate_market_risk(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Evalúa el riesgo actual del mercado basado en múltiples factores.
        
        Args:
            market_data (Dict[str, Any]): Datos de mercado actuales

        Returns:
            Dict[str, Any]: Evaluación de riesgo del mercado
        """
        try:
            # Verificar circuit breakers antes que nada
            circuit_breaker_triggered = await self.circuit_breaker.check_conditions(market_data)
            if circuit_breaker_triggered:
                self.logger.warning("Circuit breaker activo - operaciones suspendidas")
                
                # Devolver evaluación de alto riesgo en caso de circuit breaker
                return {
                    "risk_level": "CRITICAL",
                    "circuit_breaker_active": True,
                    "circuit_breaker_status": self.circuit_breaker.get_status(),
                    "recommended_actions": ["PAUSE_TRADING", "CLOSE_ALL_POSITIONS"],
                    "timestamp": datetime.now(timezone.utc).isoformat()
                }
            
            # Evaluar riesgo basado en diferentes factores
            risk_factors = {
                "volatility": market_data.get('volatility', 0.0),
                "correlation_risk": market_data.get('correlation_risk', 0.0),
                "sentiment_score": market_data.get('sentiment_score', 0.0),
                "volume_ratio": market_data.get('volume_ratio', 1.0),
                "price_change_pct": market_data.get('price_change_pct', 0.0)
            }
            
            # Actualizar drawdown protection (si tenemos datos de equity)
            drawdown_status = {}
            if 'account_equity' in market_data:
                current_equity = market_data['account_equity']
                drawdown_status = await self.drawdown_protection.update(current_equity)
            
            # Evaluar riesgo del portfolio (si tenemos datos de posiciones)
            portfolio_analysis = {}
            if 'positions' in market_data:
                portfolio_analysis = await self.portfolio_monitor.analyze_portfolio(
                    market_data['positions'],
                    market_data
                )
            
            # Determinar nivel de riesgo general
            risk_level = self._determine_overall_risk_level(
                risk_factors, drawdown_status, portfolio_analysis
            )
            
            # Determinar acciones recomendadas
            recommended_actions = self._determine_recommended_actions(risk_level, drawdown_status)
            
            # Crear métricas de riesgo para persistencia
            risk_metrics = generate_risk_metrics(
                current_balance=market_data.get('account_balance', 0.0),
                peak_balance=market_data.get('peak_balance', 0.0),
                returns=market_data.get('returns', []),
                level=risk_level,
                actions=recommended_actions,
                details={
                    **risk_factors,
                    "drawdown_status": drawdown_status,
                    "portfolio_status": portfolio_analysis.get('risk_level', 'UNKNOWN')
                }
            )
            
            # Guardar métricas
            await self.risk_repository.add_risk_metrics(risk_metrics)
            
            # Componer resultado
            result = {
                "risk_level": risk_level,
                "recommended_actions": recommended_actions,
                "risk_factors": risk_factors,
                "drawdown_status": drawdown_status,
                "portfolio_analysis": portfolio_analysis,
                "circuit_breaker_active": False,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
            self.logger.info(f"Evaluación de riesgo de mercado completada. Nivel: {risk_level}")
            metrics.increment('market_risk_evaluated')
            
            return result
            
        except CircuitBreakerTriggeredError as e:
            self.logger.error(f"Circuit breaker activado: {e}")
            return {
                "risk_level": "CRITICAL",
                "circuit_breaker_active": True,
                "circuit_breaker_status": self.circuit_breaker.get_status(),
                "recommended_actions": ["PAUSE_TRADING"],
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "error": str(e)
            }
        except Exception as e:
            self.logger.error(f"Error evaluando riesgo de mercado: {e}")
            metrics.increment('market_risk_evaluation_error')
            return {
                "risk_level": "UNKNOWN",
                "recommended_actions": ["PAUSE_TRADING"],
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat()
            }

    @log_method_calls
    @async_timing_decorator
    async def validate_new_position(self, 
                                 symbol: str,
                                 side: str,
                                 price: float,
                                 confidence: float = 0.5,
                                 volatility: Optional[float] = None,
                                 market_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Valida si una nueva posición cumple con los criterios de riesgo y calcula el tamaño adecuado.
        
        Args:
            symbol (str): Símbolo del activo
            side (str): Dirección de la posición ('BUY' o 'SELL')
            price (float): Precio de entrada
            confidence (float): Confianza de la señal
            volatility (Optional[float]): Volatilidad del activo
            market_data (Optional[Dict[str, Any]]): Datos adicionales de mercado

        Returns:
            Dict[str, Any]: Resultado de la validación con tamaño calculado
        """
        try:
            # 1. Verificar si hay circuit breaker activo
            if self.circuit_breaker.is_active():
                self.logger.warning(f"Circuit breaker activo - posición rechazada para {symbol}")
                return {
                    "is_valid": False,
                    "reason": "CIRCUIT_BREAKER_ACTIVE",
                    "circuit_breaker_status": self.circuit_breaker.get_status()
                }
            
            # 2. Verificar nivel de drawdown
            drawdown_status = None
            if self.account_equity > 0:
                drawdown_status = await self.drawdown_protection.update(self.account_equity)
                if drawdown_status['recommended_action'] == "STOP_TRADING":
                    self.logger.warning(f"Drawdown crítico - posición rechazada para {symbol}")
                    return {
                        "is_valid": False,
                        "reason": "CRITICAL_DRAWDOWN",
                        "drawdown_status": drawdown_status
                    }
            
            # 3. Verificar exposición del portfolio
            if market_data and 'positions' in market_data:
                portfolio_analysis = await self.portfolio_monitor.analyze_portfolio(
                    market_data['positions'],
                    market_data
                )
                if portfolio_analysis['risk_level'] == "CRITICAL":
                    self.logger.warning(f"Riesgo crítico de portfolio - posición rechazada para {symbol}")
                    return {
                        "is_valid": False,
                        "reason": "CRITICAL_PORTFOLIO_RISK",
                        "portfolio_analysis": portfolio_analysis
                    }
            
            # 4. Verificar riesgo específico del símbolo
            symbol_volatility = volatility
            if market_data and symbol in market_data:
                symbol_data = market_data[symbol]
                if 'volatility' in symbol_data and symbol_volatility is None:
                    symbol_volatility = symbol_data['volatility']
                
                # Verificar si hay advertencias específicas para este símbolo
                if symbol_data.get('high_risk', False):
                    self.logger.warning(f"Alta volatilidad detectada - posición rechazada para {symbol}")
                    return {
                        "is_valid": False,
                        "reason": "HIGH_SYMBOL_RISK",
                        "symbol_data": {
                            "volatility": symbol_volatility,
                            "high_risk": True
                        }
                    }
            
            # 5. Calcular tamaño de posición
            atr = None
            if market_data and symbol in market_data and 'atr' in market_data[symbol]:
                atr = market_data[symbol]['atr']
            
            entry_quality = 0.5  # Valor por defecto si no hay información
            if market_data and symbol in market_data and 'entry_quality' in market_data[symbol]:
                entry_quality = market_data[symbol]['entry_quality']
            
            # Aplicar ajuste de drawdown
            position_size_result = self.position_sizer.calculate(
                account_balance=self.account_balance,
                symbol=symbol,
                price=price,
                atr=atr,
                volatility=symbol_volatility,
                signal_confidence=confidence,
                entry_quality=entry_quality
            )
            
            # Aplicar limitación por drawdown si es necesario
            if drawdown_status and drawdown_status['protection_level'] > 0:
                position_size_result.position_size = self.drawdown_protection.get_position_adjustment(
                    position_size_result.position_size
                )
                position_size_result.position_value = position_size_result.position_size * price
                position_size_result.effective_leverage = position_size_result.position_value / self.account_balance
            
            # 6. Calcular stops
            stops = self.stop_loss_manager.calculate_initial_stops(
                price=price,
                side=side,
                atr=atr,
                volatility=symbol_volatility
            )
            
            # Componer resultado
            result = {
                "is_valid": True,
                "symbol": symbol,
                "side": side,
                "price": price,
                "position_size": position_size_result.position_size,
                "position_value": position_size_result.position_value,
                "risk_amount": position_size_result.risk_amount,
                "risk_percent": position_size_result.risk_percent,
                "effective_leverage": position_size_result.effective_leverage,
                "stop_loss": stops["stop_loss"],
                "take_profit": stops["take_profit"]
            }
            
            # Añadir niveles de take profit si existen
            if "take_profit_levels" in stops:
                result["take_profit_levels"] = stops["take_profit_levels"]
            
            self.logger.info(f"Posición validada para {symbol}: "
                            f"tamaño={position_size_result.position_size:.6f}, "
                            f"valor={position_size_result.position_value:.2f}, "
                            f"SL={stops['stop_loss']:.6f}")
            metrics.increment('position_validated')
            
            return result
            
        except Exception as e:
            self.logger.error(f"Error validando posición: {e}")
            metrics.increment('position_validation_error')
            return {
                "is_valid": False,
                "reason": "VALIDATION_ERROR",
                "error": str(e)
            }

    @log_method_calls
    @async_timing_decorator
    async def update_position_stops(self, 
                                position: Dict[str, Any],
                                current_price: float) -> Dict[str, Any]:
        """
        Actualiza los stops de una posición basado en el movimiento del precio.
        
        Args:
            position (Dict[str, Any]): Datos de la posición
            current_price (float): Precio actual del activo

        Returns:
            Dict[str, Any]: Stops actualizados y acciones recomendadas
        """
        try:
            # Actualizar stop loss
            updated_stops = self.stop_loss_manager.update_stops(position, current_price)
            
            # Verificar si se han alcanzado niveles de take profit
            tp_action = self.stop_loss_manager.check_take_profit_levels(position, current_price)
            
            result = {
                **updated_stops,
                "take_profit_action": tp_action,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
            return result
            
        except Exception as e:
            self.logger.error(f"Error actualizando stops: {e}")
            metrics.increment('update_stops_error')
            return {
                "stop_loss": position.get('stop_loss', 0),
                "take_profit": position.get('take_profit', 0),
                "action_taken": "ERROR",
                "take_profit_action": {"action": "ERROR"},
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat()
            }

    @log_method_calls
    @async_timing_decorator
    async def reset_circuit_breaker(self, reason: str = "Manual reset") -> Dict[str, Any]:
        """
        Restablece manualmente el circuit breaker.
        
        Args:
            reason (str): Razón para el restablecimiento

        Returns:
            Dict[str, Any]: Estado actualizado del circuit breaker
        """
        try:
            await self.circuit_breaker.reset(reason)
            return {
                "success": True,
                "status": self.circuit_breaker.get_status(),
                "message": f"Circuit breaker restablecido. Razón: {reason}"
            }
        except Exception as e:
            self.logger.error(f"Error restableciendo circuit breaker: {e}")
            return {
                "success": False,
                "status": self.circuit_breaker.get_status(),
                "error": str(e)
            }

    def _determine_overall_risk_level(self, 
                                    risk_factors: Dict[str, float],
                                    drawdown_status: Dict[str, Any],
                                    portfolio_analysis: Dict[str, Any]) -> str:
        """
        Determina el nivel general de riesgo basado en múltiples factores.
        
        Args:
            risk_factors (Dict[str, float]): Factores de riesgo del mercado
            drawdown_status (Dict[str, Any]): Estado del drawdown
            portfolio_analysis (Dict[str, Any]): Análisis del portfolio

        Returns:
            str: Nivel de riesgo global (LOW, MEDIUM, HIGH, CRITICAL)
        """
        # Nivel inicial basado en la volatilidad
        risk_level = "LOW"
        
        # Volatilidad
        volatility = risk_factors.get('volatility', 0.0)
        if volatility > 0.05:
            risk_level = "HIGH"
        elif volatility > 0.03:
            risk_level = "MEDIUM"
        
        # Riesgo de correlación
        correlation_risk = risk_factors.get('correlation_risk', 0.0)
        if correlation_risk > 0.8:
            risk_level = max(risk_level, "HIGH")
        elif correlation_risk > 0.6:
            risk_level = max(risk_level, "MEDIUM")
        
        # Sentiment
        sentiment_score = risk_factors.get('sentiment_score', 0.0)
        if sentiment_score < -0.7:
            risk_level = max(risk_level, "HIGH")
        elif sentiment_score < -0.4:
            risk_level = max(risk_level, "MEDIUM")
        
        # Drawdown
        if drawdown_status:
            protection_level = drawdown_status.get('protection_level', 0)
            if protection_level >= 4:  # Nivel más alto
                risk_level = "CRITICAL"
            elif protection_level >= 2:
                risk_level = max(risk_level, "HIGH")
            elif protection_level >= 1:
                risk_level = max(risk_level, "MEDIUM")
        
        # Portfolio
        if portfolio_analysis:
            portfolio_risk = portfolio_analysis.get('risk_level', "LOW")
            if portfolio_risk == "CRITICAL":
                risk_level = "CRITICAL"
            elif portfolio_risk == "HIGH":
                risk_level = max(risk_level, "HIGH")
            elif portfolio_risk == "MEDIUM":
                risk_level = max(risk_level, "MEDIUM")
        
        # Conversión de niveles a valores numéricos para comparación
        risk_levels = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}
        
        # Normalizar a uno de los niveles estándar
        numeric_level = risk_levels.get(risk_level, 0)
        normalized_levels = {v: k for k, v in risk_levels.items()}
        
        return normalized_levels[numeric_level]

    def _determine_recommended_actions(self, 
                                    risk_level: str,
                                    drawdown_status: Dict[str, Any]) -> List[str]:
        """
        Determina las acciones recomendadas basadas en el nivel de riesgo y estado.
        
        Args:
            risk_level (str): Nivel de riesgo global
            drawdown_status (Dict[str, Any]): Estado del drawdown

        Returns:
            List[str]: Lista de acciones recomendadas
        """
        actions = []
        
        # Acciones basadas en nivel de riesgo
        if risk_level == "LOW":
            actions.append("NORMAL_TRADING")
        elif risk_level == "MEDIUM":
            actions.append("ADJUST_POSITION_SIZE")
            actions.append("TIGHTEN_STOP_LOSS")
        elif risk_level == "HIGH":
            actions.append("REDUCE_EXPOSURE")
            actions.append("HEDGE_POSITIONS")
            actions.append("AVOID_NEW_POSITIONS")
        elif risk_level == "CRITICAL":
            actions.append("CLOSE_ALL_POSITIONS")
            actions.append("PAUSE_TRADING")
        
        # Acciones específicas de drawdown si existe
        if drawdown_status:
            recommended_action = drawdown_status.get('recommended_action')
            if recommended_action and recommended_action not in actions:
                actions.append(recommended_action)
        
        return actions

    async def cleanup(self):
        """Limpia recursos del gestor de riesgos."""
        try:
            self.logger.info("Advanced Risk Manager recursos liberados correctamente")
            metrics.increment('advanced_risk_manager_cleaned')
        except Exception as e:
            self.logger.error(f"Error durante limpieza de Advanced Risk Manager: {e}")
            metrics.increment('advanced_risk_manager_cleanup_error')