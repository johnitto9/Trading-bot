"""
Módulo core.monitoring.reporting.report_generator: Generación de reportes detallados del sistema.
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
from pathlib import Path
import json

from utils.logger import setup_module_logger, log_method_calls
from utils.error_handling import MonitoringError
from core.database.repositories.metrics_repository import MetricsRepository
from core.database.repositories.trade_repository import TradeRepository

logger = setup_module_logger('report_generator')

@log_method_calls
class ReportGenerator:
    """
    Genera reportes detallados sobre el rendimiento del sistema de trading,
    incluyendo métricas de rendimiento, estadísticas de trading y análisis de riesgo.
    """

    def __init__(self, 
                 metrics_repository: MetricsRepository,
                 trade_repository: TradeRepository,
                 config: Dict[str, Any]):
        """
        Inicializa el generador de reportes.

        Args:
            metrics_repository (MetricsRepository): Repositorio de métricas.
            trade_repository (TradeRepository): Repositorio de operaciones.
            config (Dict[str, Any]): Configuración del generador de reportes.
        """
        self.metrics_repository = metrics_repository
        self.trade_repository = trade_repository
        self.config = config
        self.report_dir = Path(config.get('monitoring.reporting.output_dir', 'reports'))
        self.report_dir.mkdir(parents=True, exist_ok=True)
        logger.info("ReportGenerator inicializado")

    async def generate_performance_report(self,
                                       start_time: datetime,
                                       end_time: datetime,
                                       report_type: str = "full") -> Dict[str, Any]:
        """
        Genera un reporte de rendimiento para un período específico.

        Args:
            start_time (datetime): Inicio del período.
            end_time (datetime): Fin del período.
            report_type (str): Tipo de reporte ('full', 'summary', 'risk').

        Returns:
            Dict[str, Any]: Reporte generado.
        """
        try:
            trades = await self.trade_repository.get_trades_in_range(start_time, end_time)
            metrics = await self.metrics_repository.get_metrics_in_range(start_time, end_time)
            
            report = {
                'period': {
                    'start': start_time.isoformat(),
                    'end': end_time.isoformat()
                },
                'performance_metrics': await self._calculate_performance_metrics(trades),
                'risk_metrics': await self._calculate_risk_metrics(trades),
                'system_metrics': self._analyze_system_metrics(metrics)
            }

            if report_type == "full":
                report.update({
                    'detailed_analysis': await self._generate_detailed_analysis(trades, metrics),
                    'recommendations': await self._generate_recommendations(trades, metrics)
                })

            # Guardar el reporte
            report_path = self.report_dir / f"performance_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            await self._save_report(report, report_path)
            
            logger.info(f"Reporte de rendimiento generado: {report_path}")
            return report
            
        except Exception as e:
            logger.error(f"Error generando reporte de rendimiento: {e}")
            raise MonitoringError(f"Error generando reporte de rendimiento: {e}")

    async def _calculate_performance_metrics(self, trades: List[Dict]) -> Dict[str, Any]:
        """Calcula métricas de rendimiento a partir de las operaciones."""
        try:
            df = pd.DataFrame(trades)
            if df.empty:
                return {}

            total_trades = len(df)
            winning_trades = len(df[df['profit_loss'] > 0])
            
            metrics = {
                'total_trades': total_trades,
                'winning_trades': winning_trades,
                'win_rate': winning_trades / total_trades if total_trades > 0 else 0,
                'total_profit': df['profit_loss'].sum(),
                'average_profit': df['profit_loss'].mean(),
                'profit_factor': abs(df[df['profit_loss'] > 0]['profit_loss'].sum()) / 
                                abs(df[df['profit_loss'] < 0]['profit_loss'].sum())
                                if len(df[df['profit_loss'] < 0]) > 0 else float('inf')
            }
            
            return metrics
            
        except Exception as e:
            logger.error(f"Error calculando métricas de rendimiento: {e}")
            return {}

    async def _calculate_risk_metrics(self, trades: List[Dict]) -> Dict[str, Any]:
        """Calcula métricas de riesgo a partir de las operaciones."""
        try:
            df = pd.DataFrame(trades)
            if df.empty:
                return {}

            returns = df['profit_loss'].pct_change()
            
            metrics = {
                'max_drawdown': self._calculate_max_drawdown(df['profit_loss']),
                'sharpe_ratio': self._calculate_sharpe_ratio(returns),
                'volatility': returns.std(),
                'value_at_risk': returns.quantile(0.05)  # 95% VaR
            }
            
            return metrics
            
        except Exception as e:
            logger.error(f"Error calculando métricas de riesgo: {e}")
            return {}

    def _analyze_system_metrics(self, metrics: List[Dict]) -> Dict[str, Any]:
        """Analiza métricas del sistema."""
        try:
            df = pd.DataFrame(metrics)
            if df.empty:
                return {}

            analysis = {
                'system_uptime': self._calculate_uptime(df),
                'error_rate': self._calculate_error_rate(df),
                'average_latency': self._calculate_average_latency(df)
            }
            
            return analysis
            
        except Exception as e:
            logger.error(f"Error analizando métricas del sistema: {e}")
            return {}

    async def _save_report(self, report: Dict[str, Any], path: Path):
        """Guarda el reporte en disco."""
        try:
            with open(path, 'w') as f:
                json.dump(report, f, indent=2)
        except Exception as e:
            logger.error(f"Error guardando reporte: {e}")
            raise MonitoringError(f"Error guardando reporte: {e}")

    @staticmethod
    def _calculate_max_drawdown(equity_curve: pd.Series) -> float:
        """Calcula el máximo drawdown de una curva de equity."""
        rolling_max = equity_curve.expanding(min_periods=1).max()
        drawdowns = equity_curve / rolling_max - 1
        return abs(drawdowns.min())

    @staticmethod
    def _calculate_sharpe_ratio(returns: pd.Series, risk_free_rate: float = 0.02) -> float:
        """Calcula el ratio de Sharpe de una serie de retornos."""
        excess_returns = returns - risk_free_rate/252  # Asumiendo retornos diarios
        if excess_returns.std() == 0:
            return 0
        return np.sqrt(252) * excess_returns.mean() / excess_returns.std()

    async def cleanup(self):
        """Limpia los recursos del generador de reportes."""
        try:
            logger.info("ReportGenerator limpiado correctamente")
        except Exception as e:
            logger.error(f"Error durante la limpieza de ReportGenerator: {e}")