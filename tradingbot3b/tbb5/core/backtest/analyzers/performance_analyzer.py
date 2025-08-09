"""
Módulo core.backtest.analyzers.performance_analyzer: Análisis detallado del rendimiento
del backtest, incluyendo métricas financieras y estadísticas.
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
import pandas as pd
import numpy as np
from dataclasses import dataclass

from utils.logger import setup_module_logger, log_method_calls
from utils.error_handling import BacktestError

logger = setup_module_logger('performance_analyzer')

@dataclass
class TradeMetrics:
    """Métricas básicas de trading."""
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    avg_profit: float
    avg_loss: float
    profit_factor: float
    total_profit: float

@dataclass
class RiskMetrics:
    """Métricas de riesgo."""
    max_drawdown: float
    sharpe_ratio: float
    sortino_ratio: float
    volatility: float
    value_at_risk: float
    calmar_ratio: float

@log_method_calls
class PerformanceAnalyzer:
    """
    Analiza el rendimiento de una estrategia de trading durante el backtest,
    calculando métricas financieras y estadísticas detalladas.
    """

    def __init__(self):
        """Inicializa el analizador de rendimiento."""
        logger.info("PerformanceAnalyzer inicializado")

    async def analyze(self, 
                     trades: List[Dict[str, Any]],
                     balance_history: List[Dict[str, Any]],
                     initial_balance: float,
                     final_balance: float,
                     risk_free_rate: float = 0.02) -> Dict[str, Any]:
        """
        Realiza un análisis completo del rendimiento del backtest.

        Args:
            trades (List[Dict[str, Any]]): Lista de operaciones realizadas.
            balance_history (List[Dict[str, Any]]): Historial del balance.
            initial_balance (float): Balance inicial.
            final_balance (float): Balance final.
            risk_free_rate (float): Tasa libre de riesgo anual.

        Returns:
            Dict[str, Any]: Análisis completo del rendimiento.
        """
        try:
            # Convertir datos a DataFrames para análisis
            df_trades = pd.DataFrame(trades)
            df_balance = pd.DataFrame(balance_history)
            
            # Calcular retornos
            returns = self._calculate_returns(df_balance)
            
            # Calcular métricas principales
            trade_metrics = self._calculate_trade_metrics(df_trades)
            risk_metrics = self._calculate_risk_metrics(returns, risk_free_rate)
            period_metrics = self._calculate_period_metrics(
                initial_balance, 
                final_balance, 
                df_balance
            )
            
            analysis = {
                'summary': {
                    'initial_balance': initial_balance,
                    'final_balance': final_balance,
                    'total_return': (final_balance - initial_balance) / initial_balance,
                    'total_trades': len(trades)
                },
                'trade_metrics': self._format_trade_metrics(trade_metrics),
                'risk_metrics': self._format_risk_metrics(risk_metrics),
                'period_metrics': period_metrics,
                'equity_curve': self._prepare_equity_curve(df_balance),
                'trade_distribution': self._analyze_trade_distribution(df_trades),
                'drawdown_analysis': self._analyze_drawdowns(df_balance)
            }
            
            logger.info("Análisis de rendimiento completado")
            return analysis
            
        except Exception as e:
            logger.error(f"Error realizando análisis de rendimiento: {e}")
            raise BacktestError(f"Error en análisis de rendimiento: {e}")

    def _calculate_returns(self, df_balance: pd.DataFrame) -> pd.Series:
        """Calcula los retornos a partir del historial de balance."""
        try:
            returns = df_balance['balance'].pct_change().dropna()
            return returns
        except Exception as e:
            logger.error(f"Error calculando retornos: {e}")
            return pd.Series()

    def _calculate_trade_metrics(self, df_trades: pd.DataFrame) -> TradeMetrics:
        """Calcula métricas relacionadas con las operaciones."""
        try:
            if df_trades.empty:
                return TradeMetrics(0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0)

            winning_trades = df_trades[df_trades['execution'].apply(
                lambda x: x.get('profit_loss', 0) > 0
            )]
            losing_trades = df_trades[df_trades['execution'].apply(
                lambda x: x.get('profit_loss', 0) <= 0
            )]
            
            total_trades = len(df_trades)
            winning_count = len(winning_trades)
            losing_count = len(losing_trades)
            
            avg_profit = winning_trades['execution'].apply(
                lambda x: x.get('profit_loss', 0)
            ).mean() if not winning_trades.empty else 0.0
            
            avg_loss = abs(losing_trades['execution'].apply(
                lambda x: x.get('profit_loss', 0)
            ).mean()) if not losing_trades.empty else 0.0
            
            total_profit = df_trades['execution'].apply(
                lambda x: x.get('profit_loss', 0)
            ).sum()
            
            profit_factor = (
                abs(winning_trades['execution'].apply(lambda x: x.get('profit_loss', 0)).sum()) /
                abs(losing_trades['execution'].apply(lambda x: x.get('profit_loss', 0)).sum())
                if not losing_trades.empty and losing_trades['execution'].apply(
                    lambda x: x.get('profit_loss', 0)
                ).sum() != 0
                else float('inf')
            )
            
            return TradeMetrics(
                total_trades=total_trades,
                winning_trades=winning_count,
                losing_trades=losing_count,
                win_rate=winning_count / total_trades if total_trades > 0 else 0,
                avg_profit=avg_profit,
                avg_loss=avg_loss,
                profit_factor=profit_factor,
                total_profit=total_profit
            )
            
        except Exception as e:
            logger.error(f"Error calculando métricas de trading: {e}")
            return TradeMetrics(0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0)

    def _calculate_risk_metrics(self, 
                              returns: pd.Series,
                              risk_free_rate: float) -> RiskMetrics:
        """Calcula métricas relacionadas con el riesgo."""
        try:
            if returns.empty:
                return RiskMetrics(0.0, 0.0, 0.0, 0.0, 0.0, 0.0)

            # Anualizar tasa libre de riesgo
            daily_rf = (1 + risk_free_rate) ** (1/252) - 1
            
            # Calcular métricas
            volatility = returns.std() * np.sqrt(252)  # Anualizada
            excess_returns = returns - daily_rf
            downside_returns = returns[returns < 0]
            
            sharpe = (
                np.sqrt(252) * (returns.mean() - daily_rf) / returns.std()
                if returns.std() > 0
                else 0.0
            )
            
            sortino = (
                np.sqrt(252) * (returns.mean() - daily_rf) / downside_returns.std()
                if len(downside_returns) > 0 and downside_returns.std() > 0
                else 0.0
            )
            
            max_drawdown = self._calculate_max_drawdown(returns)
            
            calmar = (
                (returns.mean() * 252) / abs(max_drawdown)
                if max_drawdown != 0
                else 0.0
            )
            
            var_95 = np.percentile(returns, 5)  # 95% VaR
            
            return RiskMetrics(
                max_drawdown=max_drawdown,
                sharpe_ratio=sharpe,
                sortino_ratio=sortino,
                volatility=volatility,
                value_at_risk=var_95,
                calmar_ratio=calmar
            )
            
        except Exception as e:
            logger.error(f"Error calculando métricas de riesgo: {e}")
            return RiskMetrics(0.0, 0.0, 0.0, 0.0, 0.0, 0.0)

    def _calculate_max_drawdown(self, returns: pd.Series) -> float:
        """Calcula el máximo drawdown de la serie de retornos."""
        try:
            cumulative = (1 + returns).cumprod()
            running_max = cumulative.expanding().max()
            drawdowns = cumulative / running_max - 1
            return abs(drawdowns.min())
        except Exception as e:
            logger.error(f"Error calculando máximo drawdown: {e}")
            return 0.0

    def _calculate_period_metrics(self,
                                initial_balance: float,
                                final_balance: float,
                                df_balance: pd.DataFrame) -> Dict[str, Any]:
        """Calcula métricas relacionadas con el período de trading."""
        try:
            total_days = (df_balance['timestamp'].max() - 
                         df_balance['timestamp'].min()).days
            
            total_return = (final_balance - initial_balance) / initial_balance
            annual_return = (1 + total_return) ** (365 / total_days) - 1
            
            return {
                'total_days': total_days,
                'trading_days': len(df_balance),
                'total_return': total_return,
                'annual_return': annual_return,
                'avg_daily_return': df_balance['balance'].pct_change().mean()
            }
            
        except Exception as e:
            logger.error(f"Error calculando métricas del período: {e}")
            return {}

    def _format_trade_metrics(self, metrics: TradeMetrics) -> Dict[str, Any]:
        """Formatea las métricas de trading para el reporte."""
        return {
            'total_trades': metrics.total_trades,
            'winning_trades': metrics.winning_trades,
            'losing_trades': metrics.losing_trades,
            'win_rate': metrics.win_rate,
            'avg_profit': metrics.avg_profit,
            'avg_loss': metrics.avg_loss,
            'profit_factor': metrics.profit_factor,
            'total_profit': metrics.total_profit
        }

    def _format_risk_metrics(self, metrics: RiskMetrics) -> Dict[str, Any]:
        """Formatea las métricas de riesgo para el reporte."""
        return {
            'max_drawdown': metrics.max_drawdown,
            'sharpe_ratio': metrics.sharpe_ratio,
            'sortino_ratio': metrics.sortino_ratio,
            'volatility': metrics.volatility,
            'value_at_risk': metrics.value_at_risk,
            'calmar_ratio': metrics.calmar_ratio
        }

    def _prepare_equity_curve(self, df_balance: pd.DataFrame) -> List[Dict[str, Any]]:
        """Prepara los datos de la curva de equity para visualización."""
        try:
            return [
                {
                    'timestamp': row['timestamp'].isoformat(),
                    'balance': row['balance']
                }
                for _, row in df_balance.iterrows()
            ]
        except Exception as e:
            logger.error(f"Error preparando curva de equity: {e}")
            return []

    def _analyze_trade_distribution(self, df_trades: pd.DataFrame) -> Dict[str, Any]:
        """Analiza la distribución de las operaciones."""
        try:
            if df_trades.empty:
                return {}

            profits = df_trades['execution'].apply(
                lambda x: x.get('profit_loss', 0)
            )
            
            return {
                'profit_distribution': {
                    'mean': profits.mean(),
                    'std': profits.std(),
                    'min': profits.min(),
                    'max': profits.max(),
                    'quartiles': profits.quantile([0.25, 0.5, 0.75]).to_dict()
                }
            }
            
        except Exception as e:
            logger.error(f"Error analizando distribución de trades: {e}")
            return {}

    def _analyze_drawdowns(self, df_balance: pd.DataFrame) -> Dict[str, Any]:
        """Analiza los drawdowns durante el período de trading."""
        try:
            if df_balance.empty:
                return {}

            balance = df_balance['balance']
            peak = balance.expanding().max()
            drawdowns = (balance - peak) / peak
            
            return {
                'max_drawdown': abs(drawdowns.min()),
                'avg_drawdown': abs(drawdowns[drawdowns < 0].mean()),
                'drawdown_periods': len(drawdowns[drawdowns < 0])
            }
            
        except Exception as e:
            logger.error(f"Error analizando drawdowns: {e}")
            return {}