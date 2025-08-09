# core/risk/services.py

"""
Módulo core.risk.services: Servicios para la gestión de riesgos.
"""

import logging
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime, timezone
import asyncio

from core.risk.models import RiskMetrics, RiskSettings
from core.risk.calculations import generate_risk_metrics, RiskCalculationError
from core.risk.repository import RiskRepository
from core.risk.exceptions import RiskServiceError
from utils.logger import setup_module_logger
from utils.logger.metric_logger import MetricLogger
from utils.error_handling.decorators import async_retry, log_exceptions

logger = setup_module_logger('risk_services')
metrics = MetricLogger('risk_services')


class RiskManager:
    """
    Servicio para evaluar y gestionar el riesgo basado en análisis de mercado.
    Integra con ParameterOptimizer y PerformanceMonitor para optimizar estrategias y ajustar riesgos dinámicamente.
    """

    def __init__(self, risk_repository: RiskRepository, config: Dict[str, Any],
                 parameter_optimizer: Optional['ParameterOptimizer'] = None,
                 performance_monitor: Optional['PerformanceMonitor'] = None):
        """
        Inicializa el RiskManager con la configuración y el repositorio de riesgos.

        Args:
            risk_repository (RiskRepository): Repositorio para interactuar con la base de datos de riesgos.
            config (Dict[str, Any]): Configuración del gestor de riesgos.
            parameter_optimizer (Optional[ParameterOptimizer], optional): Optimizador de parámetros. Por defecto es None.
            performance_monitor (Optional[PerformanceMonitor], optional): Monitor de rendimiento. Por defecto es None.
        """
        self.risk_repository = risk_repository
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.parameter_optimizer = parameter_optimizer
        self.performance_monitor = performance_monitor

    @async_retry(
        max_attempts=5,
        delay=2,
        backoff_factor=2,
        exceptions=(RiskCalculationError,),
        logger=logger
    )
    @log_exceptions(logger, reraise_as=RiskServiceError)
    async def evaluate_risk_basic(self, analysis: Dict[str, Any]) -> RiskMetrics:
        """
        Evalúa el riesgo básico basado en el análisis proporcionado.

        Args:
            analysis (Dict[str, Any]): Resultados del análisis de mercado.

        Returns:
            RiskMetrics: Métricas de riesgo calculadas.
        """
        try:
            self.logger.debug("Evaluando riesgo básico")
            current_balance = analysis.get('current_balance', 0.0)
            peak_balance = analysis.get('peak_balance', current_balance)
            returns = analysis.get('returns', [])
            if not returns:
                self.logger.warning("Lista de retornos vacía en análisis básico")

            risk_level = 'LOW'
            actions = []
            details = {}

            # Asegurarse de que 'risk_settings' es un diccionario
            risk_settings = self.config.get('risk_settings', {})
            sentiment_risk_threshold = risk_settings.get('sentiment_risk_threshold', -0.5)
            advanced_risk_threshold = risk_settings.get('advanced_risk_threshold', 0.6)

            sentiment_score = analysis.get('sentiment_score', 0.0)
            confidence = analysis.get('confidence', 0.5)
            volatility = analysis.get('volatility', 0.0)
            correlation_risk = analysis.get('correlation_risk', 0.0)

            # Evaluación basada en sentimiento
            if sentiment_score < sentiment_risk_threshold and confidence > 0.6:
                risk_level = 'MEDIUM'
                actions.append('MONITOR_POSITIONS')
                self.logger.info("Riesgo medio detectado basado en sentimiento negativo")

            # Evaluación basada en volatilidad
            if volatility > 0.05:
                risk_level = 'MEDIUM'
                actions.append('ADJUST_STOP_LOSSES')
                self.logger.info("Riesgo medio detectado basado en alta volatilidad")

            # Evaluación basada en riesgo de correlación
            if correlation_risk > advanced_risk_threshold:
                risk_level = 'HIGH'
                actions.append('REDUCE_POSITIONS')
                self.logger.info("Riesgo alto detectado basado en riesgo de correlación")

            metrics_data = generate_risk_metrics(
                current_balance=current_balance,
                peak_balance=peak_balance,
                returns=returns,
                level=risk_level,
                actions=actions,
                details={
                    'sentiment_score': sentiment_score,
                    'confidence': confidence,
                    'volatility': volatility,
                    'correlation_risk': correlation_risk
                }
            )

            metric_id = await self.risk_repository.add_risk_metrics(metrics_data)
            self.logger.debug(f"Métricas de riesgo básico almacenadas con ID: {metric_id}")
            metrics.increment('risk_basic_evaluated')

            return metrics_data

        except RiskCalculationError as e:
            self.logger.error(f"Error en evaluación de riesgo básico: {e}")
            raise RiskServiceError(f"Error en evaluación de riesgo básico: {e}") from e
        except Exception as e:
            self.logger.error(f"Error inesperado en evaluación de riesgo básico: {e}")
            raise RiskServiceError(f"Error inesperado en evaluación de riesgo básico: {e}") from e

    @async_retry(
        max_attempts=5,
        delay=2,
        backoff_factor=2,
        exceptions=(RiskCalculationError,),
        logger=logger
    )
    @log_exceptions(logger, reraise_as=RiskServiceError)
    async def evaluate_risk_critical(
        self,
        base_analysis: Dict[str, Any],
        hf_analysis: Dict[str, Any],
        advanced_analysis: Dict[str, Any]
    ) -> RiskMetrics:
        """
        Evalúa el riesgo crítico basado en análisis avanzado.

        Args:
            base_analysis (Dict[str, Any]): Resultados del análisis básico.
            hf_analysis (Dict[str, Any]): Resultados del análisis intermedio (HuggingFace).
            advanced_analysis (Dict[str, Any]): Resultados del análisis avanzado (GPT).

        Returns:
            RiskMetrics: Métricas de riesgo críticas calculadas.
        """
        try:
            self.logger.debug("Evaluando riesgo crítico")
            combined_sentiment = advanced_analysis.get('sentiment_score', 0.0) + hf_analysis.get('sentiment_score', 0.0)
            combined_confidence = (advanced_analysis.get('confidence', 0.5) + hf_analysis.get('confidence', 0.5)) / 2
            combined_volatility = max(
                base_analysis.get('volatility', 0.0),
                hf_analysis.get('volatility', 0.0),
                advanced_analysis.get('volatility', 0.0)
            )
            combined_correlation_risk = max(
                base_analysis.get('correlation_risk', 0.0),
                hf_analysis.get('correlation_risk', 0.0),
                advanced_analysis.get('correlation_risk', 0.0)
            )

            self.logger.debug(
                f"Sentimiento combinado: {combined_sentiment}, Confianza: {combined_confidence}"
            )
            self.logger.debug(
                f"Volatilidad combinada: {combined_volatility}, Riesgo de correlación combinado: {combined_correlation_risk}"
            )

            risk_level = 'MEDIUM'
            actions = []
            details = {
                'combined_sentiment': combined_sentiment,
                'combined_confidence': combined_confidence,
                'combined_volatility': combined_volatility,
                'combined_correlation_risk': combined_correlation_risk
            }

            # Asegurarse de que 'risk_settings' es un diccionario
            risk_settings = self.config.get('risk_settings', {})
            advanced_risk_threshold = risk_settings.get('advanced_risk_threshold', 0.6)
            sentiment_risk_threshold = risk_settings.get('sentiment_risk_threshold', -0.5)

            if (combined_sentiment < sentiment_risk_threshold and combined_confidence > 0.7):
                risk_level = 'HIGH'
                actions.append('CLOSE_ALL_POSITIONS')
                self.logger.info("Riesgo alto detectado basado en sentimiento combinado negativo")

            if combined_volatility > 0.07:
                risk_level = 'HIGH'
                actions.append('PAUSE_TRADING')
                self.logger.info("Riesgo alto detectado basada en alta volatilidad combinada")

            if combined_correlation_risk > advanced_risk_threshold:
                risk_level = 'CRITICAL'
                actions.extend(['CLOSE_ALL_POSITIONS', 'PAUSE_TRADING', 'NOTIFY_ADMIN'])
                self.logger.info("Riesgo crítico detectado basado en riesgo de correlación combinado")

            metrics_data = generate_risk_metrics(
                current_balance=advanced_analysis.get('current_balance', 0.0),
                peak_balance=advanced_analysis.get('peak_balance', advanced_analysis.get('current_balance', 0.0)),
                returns=advanced_analysis.get('returns', []),
                level=risk_level,
                actions=actions,
                details=details
            )

            metric_id = await self.risk_repository.add_risk_metrics(metrics_data)
            self.logger.debug(f"Métricas de riesgo crítico almacenadas con ID: {metric_id}")
            metrics.increment('risk_critical_evaluated')

            # Integración con PerformanceMonitor para ajustar riesgos si es necesario
            if self.performance_monitor:
                await self.performance_monitor.update_metrics_trade(metrics_data)

            return metrics_data

        except RiskCalculationError as e:
            self.logger.error(f"Error en evaluación de riesgo crítico: {e}")
            raise RiskServiceError(f"Error en evaluación de riesgo crítico: {e}") from e
        except Exception as e:
            self.logger.error(f"Error inesperado en evaluación de riesgo crítico: {e}")
            raise RiskServiceError(f"Error inesperado en evaluación de riesgo crítico: {e}") from e

    @async_retry(
        max_attempts=5,
        delay=2,
        backoff_factor=2,
        exceptions=(RiskCalculationError,),
        logger=logger
    )
    @log_exceptions(logger, reraise_as=RiskServiceError)
    async def validate_order_risk(self, symbol: str, action: str, amount: float, price: Optional[float] = None) -> bool:
        """
        Valida si una orden cumple con los límites de riesgo establecidos.

        Args:
            symbol (str): Par de mercado, e.g., 'BTC/USDT'.
            action (str): Acción de la orden ('BUY', 'SELL').
            amount (float): Cantidad de la orden.
            price (Optional[float], optional): Precio de la orden. Por defecto es None.

        Returns:
            bool: True si la orden es válida, False de lo contrario.
        """
        try:
            self.logger.debug(f"Validando riesgo para orden: {action} {amount} {symbol} at {price}")
            # Implementar lógica de validación de riesgo según sea necesario
            # Por ejemplo, verificar que el amount no exceda un porcentaje del balance
            current_balance = await self.risk_repository.get_current_balance(symbol)
            risk_per_trade = self.config.get('risk_settings', {}).get('risk_per_trade', 0.02)
            max_amount = current_balance * risk_per_trade

            if amount > max_amount:
                self.logger.warning(f"Cantidad de la orden {amount} excede el máximo permitido {max_amount}")
                metrics.increment('order_rejected_amount_exceeds')
                return False

            self.logger.debug(f"Orden válida: {action} {amount} {symbol} at {price}")
            metrics.increment('order_validated')
            return True

        except Exception as e:
            self.logger.error(f"Error validando riesgo de la orden: {e}")
            raise RiskServiceError(f"Error validando riesgo de la orden: {e}") from e

    async def handle_optimize_parameters(self, performance_metrics: Dict[str, Any], market_conditions: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Maneja la solicitud de optimización de parámetros de la IA.

        Args:
            performance_metrics (Dict[str, Any]): Métricas de rendimiento actuales.
            market_conditions (Dict[str, Any]): Condiciones actuales del mercado.

        Returns:
            Optional[Dict[str, Any]]: Parámetros optimizados si la optimización fue exitosa, None de lo contrario.
        """
        try:
            if self.parameter_optimizer:
                self.logger.debug("Solicitando optimización de parámetros")
                optimized_params = await self.parameter_optimizer.optimize_parameters(performance_metrics, market_conditions)
                self.logger.info("Optimización de parámetros completada")
                metrics.increment('parameters_optimized')
                return optimized_params
            else:
                self.logger.warning("ParameterOptimizer no está configurado en RiskManager")
                metrics.increment('parameter_optimizer_not_configured')
                return None
        except RiskServiceError as e:
            self.logger.error(f"Error al optimizar parámetros: {e}")
            metrics.increment('parameter_optimizer_error')
            return None
        except Exception as e:
            self.logger.error(f"Error inesperado al optimizar parámetros: {e}")
            metrics.increment('parameter_optimizer_unexpected_error')
            return None

    async def monitor_and_adjust_risk(self, strategy: str, drawdown: float) -> None:
        """
        Verifica si el PerformanceMonitor está monitoreando la estrategia actual y ajusta el riesgo si es necesario.

        Args:
            strategy (str): Nombre de la estrategia a monitorear.
            drawdown (float): Drawdown actual de la estrategia.
        """
        try:
            if self.performance_monitor:
                self.logger.debug(f"Verificando monitoreo y ajuste de riesgo para la estrategia: {strategy}")
                needs_adjustment = await self.performance_monitor.should_adjust_risk(strategy, drawdown)
                if needs_adjustment:
                    self.logger.info(f"Realizando ajuste de riesgo para la estrategia: {strategy}")
                    # Implementar lógica para ajustar el riesgo, por ejemplo, reducir apalancamiento
                    adjusted_risk_settings = self._calculate_adjusted_risk(strategy, drawdown)
                    await self.risk_repository.update_risk_settings(strategy, adjusted_risk_settings)
                    self.logger.info(f"Ajuste de riesgo realizado para la estrategia: {strategy}")
                    metrics.increment('risk_adjusted')
            else:
                self.logger.warning("PerformanceMonitor no está configurado en RiskManager")
                metrics.increment('performance_monitor_not_configured')
        except Exception as e:
            self.logger.error(f"Error monitoreando y ajustando riesgo: {e}")
            metrics.increment('risk_monitor_adjust_error')

    def _calculate_adjusted_risk(self, strategy: str, drawdown: float) -> Dict[str, Any]:
        """
        Calcula los ajustes de riesgo necesarios basado en el drawdown actual.

        Args:
            strategy (str): Nombre de la estrategia.
            drawdown (float): Drawdown actual de la estrategia.

        Returns:
            Dict[str, Any]: Configuración de riesgo ajustada.
        """
        # Implementar lógica para calcular ajustes de riesgo
        # Por ejemplo, reducir el apalancamiento o el tamaño de posición
        adjusted_settings = {}
        if drawdown > self.config['risk_settings'].get('max_drawdown_threshold', 0.2):
            adjusted_settings['leverage'] = max(1, self.config['risk_settings'].get('leverage', 2) - 1)
            adjusted_settings['position_size'] = max(0.05, self.config['risk_settings'].get('position_size', 0.1) * 0.9)
            self.logger.debug(f"Ajustes de riesgo calculados para {strategy}: {adjusted_settings}")
            metrics.increment('risk_settings_adjusted')
        return adjusted_settings

    async def cleanup(self):
        """Limpia recursos del gestor de riesgos."""
        try:
            if hasattr(self.risk_repository, 'cleanup'):
                await self.risk_repository.cleanup()
            if self.parameter_optimizer:
                await self.parameter_optimizer.cleanup()
            if self.performance_monitor:
                await self.performance_monitor.cleanup()
            self.logger.info("RiskManager recursos liberados correctamente")
            metrics.increment('risk_manager_cleaned')
        except Exception as e:
            self.logger.error(f"Error durante limpieza de RiskManager: {e}")
            metrics.increment('risk_manager_cleanup_error')


class ParameterOptimizer:
    """
    Servicio para optimizar parámetros de trading basado en rendimiento histórico.
    """

    def __init__(self, risk_repository: RiskRepository, config: Dict[str, Any]):
        self.risk_repository = risk_repository
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.current_parameters = self._get_default_parameters()

    def _get_default_parameters(self) -> Dict[str, Any]:
        return {
            'risk_per_trade': 0.02,
            'position_size': 0.1,
            'stop_loss_multiplier': 1.0,
            'take_profit_multiplier': 2.0,
            'trailing_stop': True,
            'trailing_distance': 0.01
        }

    @async_retry(
        max_attempts=5,
        delay=2,
        backoff_factor=2,
        exceptions=(RiskServiceError,),
        logger=logger
    )
    @log_exceptions(logger, reraise_as=RiskServiceError)
    async def optimize_parameters(
        self,
        performance_metrics: Dict[str, Any],
        market_conditions: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Optimiza los parámetros de trading basado en métricas de rendimiento y condiciones del mercado.

        Args:
            performance_metrics (Dict[str, Any]): Métricas de rendimiento actuales.
            market_conditions (Dict[str, Any]): Condiciones actuales del mercado.

        Returns:
            Dict[str, Any]: Parámetros optimizados.
        """
        try:
            self.logger.debug("Iniciando optimización de parámetros")
            if self._needs_optimization(performance_metrics):
                optimized_params = self._calculate_optimal_parameters(performance_metrics, market_conditions)
                self.current_parameters = self._apply_gradual_changes(self.current_parameters, optimized_params)
                self.logger.info("Parámetros optimizados con éxito")
                metrics.increment('parameters_optimized')
                return self.current_parameters

            self.logger.info("No se requiere optimización de parámetros")
            metrics.increment('parameters_not_optimized')
            return self.current_parameters
        except Exception as e:
            self.logger.error(f"Error en optimización de parámetros: {e}")
            raise RiskServiceError(f"Error en optimización de parámetros: {e}") from e

    def _needs_optimization(self, metrics: Dict[str, Any]) -> bool:
        """
        Determina si se necesita optimizar los parámetros basado en las métricas de rendimiento.

        Args:
            metrics (Dict[str, Any]): Métricas de rendimiento actuales.

        Returns:
            bool: True si se necesita optimizar, False de lo contrario.
        """
        try:
            win_rate = metrics.get('win_rate', 1.0)
            profit_ratio = metrics.get('profit_ratio', 2.0)
            needs_optimization = (
                win_rate < self.config['parameter_optimizer'].get('min_win_rate', 0.50) or
                profit_ratio < self.config['parameter_optimizer'].get('min_profit_ratio', 2.0)
            )
            self.logger.debug(f"Necesita optimización: {needs_optimization}")
            return needs_optimization
        except Exception as e:
            self.logger.error(f"Error evaluando necesidad de optimización: {e}")
            return False

    def _calculate_optimal_parameters(
        self,
        performance: Dict[str, Any],
        market_conditions: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Calcula los parámetros óptimos basado en el rendimiento y condiciones del mercado.

        Args:
            performance (Dict[str, Any]): Métricas de rendimiento actuales.
            market_conditions (Dict[str, Any]): Condiciones actuales del mercado.

        Returns:
            Dict[str, Any]: Parámetros óptimos calculados.
        """
        try:
            optimal_params = self.current_parameters.copy()
            win_rate = performance.get('win_rate', 0.5)
            if win_rate < self.config['parameter_optimizer'].get('min_win_rate', 0.50):
                optimal_params['risk_per_trade'] *= 0.8
                optimal_params['position_size'] *= 0.9
                self.logger.debug("Ajuste de riesgo basado en baja tasa de ganancias")

            profit_ratio = performance.get('profit_ratio', 2.0)
            if profit_ratio < self.config['parameter_optimizer'].get('min_profit_ratio', 2.0):
                optimal_params['take_profit_multiplier'] *= 1.1
                self.logger.debug("Ajuste de take profit basado en bajo ratio de ganancias")

            volatility = market_conditions.get('volatility', 'NORMAL')
            if volatility == 'HIGH':
                optimal_params['stop_loss_multiplier'] *= 1.2
                optimal_params['trailing_distance'] *= 1.2
                self.logger.debug("Ajuste basado en alta volatilidad del mercado")

            return optimal_params
        except Exception as e:
            self.logger.error(f"Error calculando parámetros óptimos: {e}")
            return self.current_parameters

    def _apply_gradual_changes(
        self,
        current: Dict[str, Any],
        target: Dict[str, Any],
        max_change: float = 0.2
    ) -> Dict[str, Any]:
        """
        Aplica cambios graduales a los parámetros para evitar ajustes bruscos.

        Args:
            current (Dict[str, Any]): Parámetros actuales.
            target (Dict[str, Any]): Parámetros objetivo.
            max_change (float, optional): Máximo cambio permitido por parámetro. Por defecto es 0.2.

        Returns:
            Dict[str, Any]: Parámetros ajustados gradualmente.
        """
        try:
            result = {}
            for key, current_value in current.items():
                target_value = target.get(key, current_value)
                max_delta = current_value * max_change
                delta = target_value - current_value

                if abs(delta) > max_delta:
                    delta = max_delta if delta > 0 else -max_delta

                result[key] = current_value + delta

            self.logger.debug(f"Cambios graduales aplicados: {result}")
            metrics.increment('gradual_changes_applied')
            return result
        except Exception as e:
            self.logger.error(f"Error aplicando cambios graduales: {e}")
            return current

    async def cleanup(self):
        """Limpia recursos del optimizador de parámetros."""
        try:
            # Implementar limpieza si es necesario
            self.logger.info("ParameterOptimizer recursos liberados")
            metrics.increment('parameter_optimizer_cleaned')
        except Exception as e:
            self.logger.error(f"Error durante limpieza de ParameterOptimizer: {e}")
            metrics.increment('parameter_optimizer_cleanup_error')


class PerformanceMonitor:
    """
    Servicio para monitorear y analizar el rendimiento del trading.
    """

    def __init__(self, risk_repository: RiskRepository, config: Dict[str, Any]):
        self.risk_repository = risk_repository
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.trades_window = self.config['performance_monitor'].get('trades_window', 100)
        self.metrics_history: List[RiskMetrics] = []
        self.daily_stats = self._init_daily_stats()
        self.lock = asyncio.Lock()
        logger.info("PerformanceMonitor inicializado correctamente.")
        metrics.increment('performance_monitor_initialized')

    def _init_daily_stats(self) -> Dict[str, Any]:
        return {
            'trades': 0,
            'winning_trades': 0,
            'total_profit': 0.0,
            'max_drawdown': 0.0,
            'current_drawdown': 0.0,
            'peak_balance': 0.0
        }

    @async_retry(
        max_attempts=5,
        delay=2,
        backoff_factor=2,
        exceptions=(RiskServiceError,),
        logger=logger
    )
    @log_exceptions(logger, reraise_as=RiskServiceError)
    async def update_metrics_trade(self, trade_metrics: RiskMetrics) -> RiskMetrics:
        """
        Actualiza las métricas de rendimiento basadas en un trade.

        Args:
            trade_metrics (RiskMetrics): Métricas de riesgo del trade.

        Returns:
            RiskMetrics: Métricas de rendimiento actualizadas.
        """
        try:
            self.logger.debug("Actualizando métricas de rendimiento con nuevo trade")
            async with self.lock:
                # Supongamos que trade_metrics contiene 'current_balance' y 'pnl'
                current_balance = trade_metrics.details.get('current_balance', 0.0)
                pnl = trade_metrics.details.get('pnl', 0.0)

                self.daily_stats['trades'] += 1
                if pnl > 0:
                    self.daily_stats['winning_trades'] += 1
                self.daily_stats['total_profit'] += pnl

                if current_balance > self.daily_stats['peak_balance']:
                    self.daily_stats['peak_balance'] = current_balance
                    self.daily_stats['current_drawdown'] = 0.0
                else:
                    if self.daily_stats['peak_balance'] > 0:
                        current_drawdown = (self.daily_stats['peak_balance'] - current_balance) / self.daily_stats['peak_balance']
                    else:
                        current_drawdown = 0.0
                    self.daily_stats['current_drawdown'] = current_drawdown
                    self.daily_stats['max_drawdown'] = max(self.daily_stats['max_drawdown'], current_drawdown)

                metrics_data = self._calculate_metrics()
                self.metrics_history.append(metrics_data)
                if len(self.metrics_history) > self.trades_window:
                    self.metrics_history.pop(0)

                metric_id = await self.risk_repository.add_risk_metrics(metrics_data)
                self.logger.debug(f"Métricas de rendimiento almacenadas con ID: {metric_id}")
                metrics.increment('performance_trade_updated')

                # Verificar si se necesita ajustar el riesgo basado en el rendimiento
                await self._check_performance_adjustments()

                return metrics_data

        except Exception as e:
            self.logger.error(f"Error actualizando métricas: {e}")
            raise RiskServiceError(f"Error actualizando métricas: {e}") from e

    def _calculate_metrics(self) -> RiskMetrics:
        """
        Calcula las métricas de rendimiento actuales.

        Returns:
            RiskMetrics: Métricas de rendimiento calculadas.
        """
        try:
            total_trades = self.daily_stats['trades']
            if total_trades == 0:
                return self._get_default_metrics()

            win_rate = self.daily_stats['winning_trades'] / total_trades
            profit_ratio = abs(self.daily_stats['total_profit']) / max(abs(self.daily_stats['max_drawdown']), 1.0)

            metrics_data = generate_risk_metrics(
                current_balance=self.daily_stats.get('current_balance', 0.0),
                peak_balance=self.daily_stats.get('peak_balance', 0.0),
                returns=[],  # Asumiendo que los retornos se manejan en otro lugar
                level='LOW',
                actions=[],  # Acciones específicas pueden añadirse aquí si es necesario
                details={
                    'win_rate': win_rate,
                    'profit_ratio': profit_ratio,
                    'total_trades': total_trades,
                    'winning_trades': self.daily_stats['winning_trades'],
                    'total_profit': self.daily_stats['total_profit'],
                    'max_drawdown': self.daily_stats['max_drawdown'],
                    'current_drawdown': self.daily_stats['current_drawdown']
                }
            )

            return metrics_data

        except Exception as e:
            self.logger.error(f"Error calculando métricas: {e}")
            return self._get_default_metrics()

    def _get_default_metrics(self) -> RiskMetrics:
        return RiskMetrics(
            current_drawdown=0.0,
            value_at_risk=0.0,
            sharpe_ratio=0.0,
            level='LOW',
            actions=[],
            details={},
            timestamp=datetime.now(timezone.utc)
        )

    def reset_daily_stats(self):
        self.daily_stats = self._init_daily_stats()
        self.logger.info("Estadísticas diarias reseteadas")
        metrics.increment('daily_stats_reset')

    def get_trading_metrics(self) -> RiskMetrics:
        return self._calculate_metrics()

    def get_metrics_history(self) -> List[RiskMetrics]:
        return self.metrics_history

    async def should_adjust_risk(self, strategy: str, drawdown: float) -> bool:
        """
        Determina si se necesita ajustar el riesgo basado en el drawdown actual de una estrategia.

        Args:
            strategy (str): Nombre de la estrategia.
            drawdown (float): Drawdown actual de la estrategia.

        Returns:
            bool: True si se necesita ajustar el riesgo, False de lo contrario.
        """
        try:
            threshold = self.config['performance_monitor'].get('drawdown_threshold', 0.2)
            if drawdown > threshold:
                self.logger.debug(f"Drawdown {drawdown} excede el umbral {threshold} para la estrategia {strategy}")
                metrics.increment('risk_adjustment_needed')
                return True
            self.logger.debug(f"Drawdown {drawdown} dentro del umbral {threshold} para la estrategia {strategy}")
            return False
        except Exception as e:
            self.logger.error(f"Error determinando ajuste de riesgo: {e}")
            metrics.increment('risk_adjustment_error')
            return False

    async def _check_performance_adjustments(self):
        """
        Verifica el rendimiento y realiza ajustes de riesgo si es necesario.
        """
        try:
            # Implementar lógica para verificar y ajustar el riesgo
            # Por ejemplo, iterar sobre las estrategias y sus drawdowns
            strategies = self.config.get('strategies', [])
            for strategy in strategies:
                strategy_metrics = await self.risk_repository.get_latest_metrics(strategy)
                if strategy_metrics:
                    drawdown = strategy_metrics.current_drawdown
                    needs_adjustment = await self.should_adjust_risk(strategy, drawdown)
                    if needs_adjustment:
                        self.logger.info(f"Ajustando riesgo para la estrategia: {strategy}")
                        # Implementar lógica para ajustar el riesgo, por ejemplo, reducir apalancamiento
                        adjusted_risk_settings = self._calculate_adjusted_risk(strategy, drawdown)
                        await self.risk_repository.update_risk_settings(strategy, adjusted_risk_settings)
                        self.logger.info(f"Ajuste de riesgo realizado para la estrategia: {strategy}")
                        metrics.increment('risk_adjusted_per_strategy')
        except Exception as e:
            self.logger.error(f"Error en chequeo y ajuste de rendimiento: {e}")
            metrics.increment('performance_adjustment_error')

    def _calculate_adjusted_risk(self, strategy: str, drawdown: float) -> Dict[str, Any]:
        """
        Calcula los ajustes de riesgo necesarios basado en el drawdown actual.

        Args:
            strategy (str): Nombre de la estrategia.
            drawdown (float): Drawdown actual de la estrategia.

        Returns:
            Dict[str, Any]: Configuración de riesgo ajustada.
        """
        # Implementar lógica para calcular ajustes de riesgo
        # Por ejemplo, reducir el apalancamiento o el tamaño de posición
        adjusted_settings = {}
        if drawdown > self.config['risk_settings'].get('max_drawdown_threshold', 0.2):
            adjusted_settings['leverage'] = max(1, self.config['risk_settings'].get('leverage', 2) - 1)
            adjusted_settings['position_size'] = max(0.05, self.config['risk_settings'].get('position_size', 0.1) * 0.9)
            self.logger.debug(f"Ajustes de riesgo calculados para {strategy}: {adjusted_settings}")
            metrics.increment('risk_settings_calculated')
        return adjusted_settings


class ParameterOptimizer:
    """
    Servicio para optimizar parámetros de trading basado en rendimiento histórico.
    """

    def __init__(self, risk_repository: RiskRepository, config: Dict[str, Any]):
        self.risk_repository = risk_repository
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.current_parameters = self._get_default_parameters()

    def _get_default_parameters(self) -> Dict[str, Any]:
        return {
            'risk_per_trade': 0.02,
            'position_size': 0.1,
            'stop_loss_multiplier': 1.0,
            'take_profit_multiplier': 2.0,
            'trailing_stop': True,
            'trailing_distance': 0.01
        }

    @async_retry(
        max_attempts=5,
        delay=2,
        backoff_factor=2,
        exceptions=(RiskServiceError,),
        logger=logger
    )
    @log_exceptions(logger, reraise_as=RiskServiceError)
    async def optimize_parameters(
        self,
        performance_metrics: Dict[str, Any],
        market_conditions: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Optimiza los parámetros de trading basado en métricas de rendimiento y condiciones del mercado.

        Args:
            performance_metrics (Dict[str, Any]): Métricas de rendimiento actuales.
            market_conditions (Dict[str, Any]): Condiciones actuales del mercado.

        Returns:
            Dict[str, Any]: Parámetros optimizados.
        """
        try:
            self.logger.debug("Iniciando optimización de parámetros")
            if self._needs_optimization(performance_metrics):
                optimized_params = self._calculate_optimal_parameters(performance_metrics, market_conditions)
                self.current_parameters = self._apply_gradual_changes(self.current_parameters, optimized_params)
                self.logger.info("Parámetros optimizados con éxito")
                metrics.increment('parameters_optimized')
                return self.current_parameters

            self.logger.info("No se requiere optimización de parámetros")
            metrics.increment('parameters_not_optimized')
            return self.current_parameters
        except Exception as e:
            self.logger.error(f"Error en optimización de parámetros: {e}")
            raise RiskServiceError(f"Error en optimización de parámetros: {e}") from e

    def _needs_optimization(self, metrics: Dict[str, Any]) -> bool:
        """
        Determina si se necesita optimizar los parámetros basado en las métricas de rendimiento.

        Args:
            metrics (Dict[str, Any]): Métricas de rendimiento actuales.

        Returns:
            bool: True si se necesita optimizar, False de lo contrario.
        """
        try:
            win_rate = metrics.get('win_rate', 1.0)
            profit_ratio = metrics.get('profit_ratio', 2.0)
            needs_optimization = (
                win_rate < self.config['parameter_optimizer'].get('min_win_rate', 0.50) or
                profit_ratio < self.config['parameter_optimizer'].get('min_profit_ratio', 2.0)
            )
            self.logger.debug(f"Necesita optimización: {needs_optimization}")
            return needs_optimization
        except Exception as e:
            self.logger.error(f"Error evaluando necesidad de optimización: {e}")
            return False

    def _calculate_optimal_parameters(
        self,
        performance: Dict[str, Any],
        market_conditions: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Calcula los parámetros óptimos basado en el rendimiento y condiciones del mercado.

        Args:
            performance (Dict[str, Any]): Métricas de rendimiento actuales.
            market_conditions (Dict[str, Any]): Condiciones actuales del mercado.

        Returns:
            Dict[str, Any]: Parámetros óptimos calculados.
        """
        try:
            optimal_params = self.current_parameters.copy()
            win_rate = performance.get('win_rate', 0.5)
            if win_rate < self.config['parameter_optimizer'].get('min_win_rate', 0.50):
                optimal_params['risk_per_trade'] *= 0.8
                optimal_params['position_size'] *= 0.9
                self.logger.debug("Ajuste de riesgo basado en baja tasa de ganancias")

            profit_ratio = performance.get('profit_ratio', 2.0)
            if profit_ratio < self.config['parameter_optimizer'].get('min_profit_ratio', 2.0):
                optimal_params['take_profit_multiplier'] *= 1.1
                self.logger.debug("Ajuste de take profit basado en bajo ratio de ganancias")

            volatility = market_conditions.get('volatility', 'NORMAL')
            if volatility == 'HIGH':
                optimal_params['stop_loss_multiplier'] *= 1.2
                optimal_params['trailing_distance'] *= 1.2
                self.logger.debug("Ajuste basado en alta volatilidad del mercado")

            return optimal_params
        except Exception as e:
            self.logger.error(f"Error calculando parámetros óptimos: {e}")
            return self.current_parameters

    def _apply_gradual_changes(
        self,
        current: Dict[str, Any],
        target: Dict[str, Any],
        max_change: float = 0.2
    ) -> Dict[str, Any]:
        """
        Aplica cambios graduales a los parámetros para evitar ajustes bruscos.

        Args:
            current (Dict[str, Any]): Parámetros actuales.
            target (Dict[str, Any]): Parámetros objetivo.
            max_change (float, optional): Máximo cambio permitido por parámetro. Por defecto es 0.2.

        Returns:
            Dict[str, Any]: Parámetros ajustados gradualmente.
        """
        try:
            result = {}
            for key, current_value in current.items():
                target_value = target.get(key, current_value)
                max_delta = current_value * max_change
                delta = target_value - current_value

                if abs(delta) > max_delta:
                    delta = max_delta if delta > 0 else -max_delta

                result[key] = current_value + delta

            self.logger.debug(f"Cambios graduales aplicados: {result}")
            metrics.increment('gradual_changes_applied')
            return result
        except Exception as e:
            self.logger.error(f"Error aplicando cambios graduales: {e}")
            return current

    async def cleanup(self):
        """Limpia recursos del optimizador de parámetros."""
        try:
            # Implementar limpieza si es necesario
            self.logger.info("ParameterOptimizer recursos liberados")
            metrics.increment('parameter_optimizer_cleaned')
        except Exception as e:
            self.logger.error(f"Error durante limpieza de ParameterOptimizer: {e}")
            metrics.increment('parameter_optimizer_cleanup_error')


class PerformanceMonitor:
    """
    Servicio para monitorear y analizar el rendimiento del trading.
    """

    def __init__(self, risk_repository: RiskRepository, config: Dict[str, Any]):
        self.risk_repository = risk_repository
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.trades_window = self.config['performance_monitor'].get('trades_window', 100)
        self.metrics_history: List[RiskMetrics] = []
        self.daily_stats = self._init_daily_stats()
        self.lock = asyncio.Lock()
        logger.info("PerformanceMonitor inicializado correctamente.")
        metrics.increment('performance_monitor_initialized')

    def _init_daily_stats(self) -> Dict[str, Any]:
        return {
            'trades': 0,
            'winning_trades': 0,
            'total_profit': 0.0,
            'max_drawdown': 0.0,
            'current_drawdown': 0.0,
            'peak_balance': 0.0
        }

    @async_retry(
        max_attempts=5,
        delay=2,
        backoff_factor=2,
        exceptions=(RiskServiceError,),
        logger=logger
    )
    @log_exceptions(logger, reraise_as=RiskServiceError)
    async def update_metrics_trade(self, trade_metrics: RiskMetrics) -> RiskMetrics:
        """
        Actualiza las métricas de rendimiento basadas en un trade.

        Args:
            trade_metrics (RiskMetrics): Métricas de riesgo del trade.

        Returns:
            RiskMetrics: Métricas de rendimiento actualizadas.
        """
        try:
            self.logger.debug("Actualizando métricas de rendimiento con nuevo trade")
            async with self.lock:
                # Supongamos que trade_metrics contiene 'current_balance' y 'pnl'
                current_balance = trade_metrics.details.get('current_balance', 0.0)
                pnl = trade_metrics.details.get('pnl', 0.0)

                self.daily_stats['trades'] += 1
                if pnl > 0:
                    self.daily_stats['winning_trades'] += 1
                self.daily_stats['total_profit'] += pnl

                if current_balance > self.daily_stats['peak_balance']:
                    self.daily_stats['peak_balance'] = current_balance
                    self.daily_stats['current_drawdown'] = 0.0
                else:
                    if self.daily_stats['peak_balance'] > 0:
                        current_drawdown = (self.daily_stats['peak_balance'] - current_balance) / self.daily_stats['peak_balance']
                    else:
                        current_drawdown = 0.0
                    self.daily_stats['current_drawdown'] = current_drawdown
                    self.daily_stats['max_drawdown'] = max(self.daily_stats['max_drawdown'], current_drawdown)

                metrics_data = self._calculate_metrics()
                self.metrics_history.append(metrics_data)
                if len(self.metrics_history) > self.trades_window:
                    self.metrics_history.pop(0)

                metric_id = await self.risk_repository.add_risk_metrics(metrics_data)
                self.logger.debug(f"Métricas de rendimiento almacenadas con ID: {metric_id}")
                metrics.increment('performance_trade_updated')

                # Verificar si se necesita ajustar el riesgo basado en el rendimiento
                await self._check_performance_adjustments()

                return metrics_data

        except Exception as e:
            self.logger.error(f"Error actualizando métricas: {e}")
            raise RiskServiceError(f"Error actualizando métricas: {e}") from e

    def _calculate_metrics(self) -> RiskMetrics:
        """
        Calcula las métricas de rendimiento actuales.

        Returns:
            RiskMetrics: Métricas de rendimiento calculadas.
        """
        try:
            total_trades = self.daily_stats['trades']
            if total_trades == 0:
                return self._get_default_metrics()

            win_rate = self.daily_stats['winning_trades'] / total_trades
            profit_ratio = abs(self.daily_stats['total_profit']) / max(abs(self.daily_stats['max_drawdown']), 1.0)

            metrics_data = generate_risk_metrics(
                current_balance=self.daily_stats.get('current_balance', 0.0),
                peak_balance=self.daily_stats.get('peak_balance', 0.0),
                returns=[],  # Asumiendo que los retornos se manejan en otro lugar
                level='LOW',
                actions=[],  # Acciones específicas pueden añadirse aquí si es necesario
                details={
                    'win_rate': win_rate,
                    'profit_ratio': profit_ratio,
                    'total_trades': total_trades,
                    'winning_trades': self.daily_stats['winning_trades'],
                    'total_profit': self.daily_stats['total_profit'],
                    'max_drawdown': self.daily_stats['max_drawdown'],
                    'current_drawdown': self.daily_stats['current_drawdown']
                }
            )

            return metrics_data

        except Exception as e:
            self.logger.error(f"Error calculando métricas: {e}")
            return self._get_default_metrics()

    def _get_default_metrics(self) -> RiskMetrics:
        return RiskMetrics(
            current_drawdown=0.0,
            value_at_risk=0.0,
            sharpe_ratio=0.0,
            level='LOW',
            actions=[],
            details={},
            timestamp=datetime.now(timezone.utc)
        )

    def reset_daily_stats(self):
        self.daily_stats = self._init_daily_stats()
        self.logger.info("Estadísticas diarias reseteadas")
        metrics.increment('daily_stats_reset')

    def get_trading_metrics(self) -> RiskMetrics:
        return self._calculate_metrics()

    def get_metrics_history(self) -> List[RiskMetrics]:
        return self.metrics_history

    async def should_adjust_risk(self, strategy: str, drawdown: float) -> bool:
        """
        Determina si se necesita ajustar el riesgo basado en el drawdown actual de una estrategia.

        Args:
            strategy (str): Nombre de la estrategia.
            drawdown (float): Drawdown actual de la estrategia.

        Returns:
            bool: True si se necesita ajustar el riesgo, False de lo contrario.
        """
        try:
            threshold = self.config['performance_monitor'].get('drawdown_threshold', 0.2)
            if drawdown > threshold:
                self.logger.debug(f"Drawdown {drawdown} excede el umbral {threshold} para la estrategia {strategy}")
                metrics.increment('risk_adjustment_needed')
                return True
            self.logger.debug(f"Drawdown {drawdown} dentro del umbral {threshold} para la estrategia {strategy}")
            return False
        except Exception as e:
            self.logger.error(f"Error determinando ajuste de riesgo: {e}")
            metrics.increment('risk_adjustment_error')
            return False

    async def _check_performance_adjustments(self):
        """
        Verifica el rendimiento y realiza ajustes de riesgo si es necesario.
        """
        try:
            # Implementar lógica para verificar y ajustar el riesgo
            # Por ejemplo, iterar sobre las estrategias y sus drawdowns
            strategies = self.config.get('strategies', [])
            for strategy in strategies:
                strategy_metrics = await self.risk_repository.get_latest_metrics(strategy)
                if strategy_metrics:
                    drawdown = strategy_metrics.current_drawdown
                    needs_adjustment = await self.should_adjust_risk(strategy, drawdown)
                    if needs_adjustment:
                        self.logger.info(f"Ajustando riesgo para la estrategia: {strategy}")
                        # Implementar lógica para ajustar el riesgo, por ejemplo, reducir apalancamiento
                        adjusted_risk_settings = self._calculate_adjusted_risk(strategy, drawdown)
                        await self.risk_repository.update_risk_settings(strategy, adjusted_risk_settings)
                        self.logger.info(f"Ajuste de riesgo realizado para la estrategia: {strategy}")
                        metrics.increment('risk_adjusted_per_strategy')
        except Exception as e:
            self.logger.error(f"Error en chequeo y ajuste de rendimiento: {e}")
            metrics.increment('performance_adjustment_error')

    def _calculate_adjusted_risk(self, strategy: str, drawdown: float) -> Dict[str, Any]:
        """
        Calcula los ajustes de riesgo necesarios basado en el drawdown actual.

        Args:
            strategy (str): Nombre de la estrategia.
            drawdown (float): Drawdown actual de la estrategia.

        Returns:
            Dict[str, Any]: Configuración de riesgo ajustada.
        """
        # Implementar lógica para calcular ajustes de riesgo
        # Por ejemplo, reducir el apalancamiento o el tamaño de posición
        adjusted_settings = {}
        if drawdown > self.config['risk_settings'].get('max_drawdown_threshold', 0.2):
            adjusted_settings['leverage'] = max(1, self.config['risk_settings'].get('leverage', 2) - 1)
            adjusted_settings['position_size'] = max(0.05, self.config['risk_settings'].get('position_size', 0.1) * 0.9)
            self.logger.debug(f"Ajustes de riesgo calculados para {strategy}: {adjusted_settings}")
            metrics.increment('risk_settings_calculated')
        return adjusted_settings


class RiskServices:
    """
    Clase contenedora que expone métodos estáticos para acceder a funciones de RiskManager, ParameterOptimizer,
    PerformanceMonitor u otros servicios de riesgo de manera unificada, si se requiere.
    """
    @staticmethod
    def create_risk_manager(risk_repository: RiskRepository, config: Dict[str, Any],
                            parameter_optimizer: Optional['ParameterOptimizer'] = None,
                            performance_monitor: Optional['PerformanceMonitor'] = None) -> RiskManager:
        return RiskManager(risk_repository, config, parameter_optimizer, performance_monitor)

    @staticmethod
    def create_parameter_optimizer(risk_repository: RiskRepository, config: Dict[str, Any]) -> ParameterOptimizer:
        return ParameterOptimizer(risk_repository, config)

    @staticmethod
    def create_performance_monitor(risk_repository: RiskRepository, config: Dict[str, Any]) -> PerformanceMonitor:
        """
        Crea e inicializa una instancia de PerformanceMonitor.

        Args:
            risk_repository (RiskRepository): Repositorio para métricas de riesgo.
            config (Dict[str, Any]): Configuración del monitor de rendimiento.

        Returns:
            PerformanceMonitor: Instancia del monitor de rendimiento.
        """
        return PerformanceMonitor(risk_repository, config)
