# core/backtest/analyzers/visualization.py

"""
Módulo core.backtest.analyzers.visualization: Herramientas avanzadas para visualización
de resultados de backtesting, incluyendo gráficos interactivos, heatmaps y otras
visualizaciones especializadas para análisis de rendimiento.
"""

import logging
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from typing import Dict, Any, List, Optional, Union, Tuple
from datetime import datetime, timedelta
import seaborn as sns
from matplotlib.figure import Figure
from matplotlib.axes import Axes
from io import BytesIO
import base64
import json

from utils.logger import setup_module_logger

logger = setup_module_logger('backtest_visualization')


class BacktestVisualizer:
    """
    Clase principal para generar visualizaciones avanzadas de resultados de backtest.
    Proporciona métodos para crear gráficos de equity, drawdown, distribución de trades,
    y otras visualizaciones útiles para analizar el rendimiento de estrategias.
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        Inicializa el visualizador con configuración opcional.
        
        Args:
            config (Dict[str, Any], optional): Configuración para personalizar visualizaciones
        """
        self.config = config or {}
        self.logger = logging.getLogger(__name__)
        
        # Configuración visual
        self.style = self.config.get('style', 'darkgrid')
        self.palette = self.config.get('palette', 'muted')
        self.figsize = self.config.get('figsize', (12, 8))
        self.dpi = self.config.get('dpi', 100)
        
        # Aplicar estilo
        sns.set_style(self.style)
        sns.set_palette(self.palette)
        
        self.logger.info("BacktestVisualizer inicializado")
    
    def create_equity_curve(self, 
                         equity_data: List[Dict[str, Any]], 
                         drawdown: bool = True,
                         benchmark_data: Optional[List[Dict[str, Any]]] = None) -> Tuple[Figure, Dict[str, Any]]:
        """
        Crea un gráfico de la curva de equity con drawdown opcional.
        
        Args:
            equity_data (List[Dict[str, Any]]): Lista de diccionarios con 'timestamp' y 'balance'
            drawdown (bool): Si es True, incluye un subgráfico de drawdown
            benchmark_data (Optional[List[Dict[str, Any]]]): Datos de benchmark para comparación
            
        Returns:
            Tuple[Figure, Dict[str, Any]]: Figura y estadísticas
        """
        try:
            # Preparar datos
            if not equity_data:
                self.logger.warning("Sin datos para crear curva de equity")
                return self._create_empty_figure(), {}
            
            # Crear DataFrame
            equity_df = pd.DataFrame(equity_data)
            equity_df['timestamp'] = pd.to_datetime(equity_df['timestamp'])
            equity_df.set_index('timestamp', inplace=True)
            
            # Calcular drawdown si se solicita
            if drawdown:
                equity_df['peak'] = equity_df['balance'].cummax()
                equity_df['drawdown'] = (equity_df['peak'] - equity_df['balance']) / equity_df['peak']
                max_dd = equity_df['drawdown'].max()
                max_dd_date = equity_df['drawdown'].idxmax()
            else:
                max_dd = 0
                max_dd_date = None
            
            # Preparar benchmark si existe
            if benchmark_data:
                benchmark_df = pd.DataFrame(benchmark_data)
                benchmark_df['timestamp'] = pd.to_datetime(benchmark_df['timestamp'])
                benchmark_df.set_index('timestamp', inplace=True)
                # Normalizar para comparación
                initial_equity = equity_df['balance'].iloc[0]
                initial_benchmark = benchmark_df['balance'].iloc[0]
                equity_df['normalized'] = equity_df['balance'] / initial_equity
                benchmark_df['normalized'] = benchmark_df['balance'] / initial_benchmark
            
            # Crear figura
            if drawdown:
                fig, (ax1, ax2) = plt.subplots(2, 1, figsize=self.figsize, 
                                               gridspec_kw={'height_ratios': [3, 1]}, 
                                               sharex=True, dpi=self.dpi)
            else:
                fig, ax1 = plt.subplots(figsize=self.figsize, dpi=self.dpi)
            
            # Graficar equity
            equity_df['balance'].plot(ax=ax1, linewidth=2, color='#0066cc', label='Estrategia')
            
            # Graficar benchmark si existe
            if benchmark_data:
                ax1_right = ax1.twinx()
                equity_df['normalized'].plot(ax=ax1, linewidth=2, color='#0066cc', alpha=0)
                benchmark_df['normalized'].plot(ax=ax1_right, linewidth=1.5, color='#cc0000', 
                                               linestyle='--', label='Benchmark')
                ax1_right.set_ylabel('Benchmark Normalizado')
                ax1_right.grid(False)
                lines1, labels1 = ax1.get_legend_handles_labels()
                lines2, labels2 = ax1_right.get_legend_handles_labels()
                ax1.legend(lines1 + lines2, labels1 + labels2, loc='upper left')
            else:
                ax1.legend(loc='upper left')
            
            # Formatear eje X
            time_range = (equity_df.index[-1] - equity_df.index[0]).days
            if time_range <= 30:  # menos de un mes
                ax1.xaxis.set_major_formatter(mdates.DateFormatter('%d %b'))
                ax1.xaxis.set_major_locator(mdates.DayLocator(interval=5))
            elif time_range <= 180:  # menos de 6 meses
                ax1.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))
                ax1.xaxis.set_major_locator(mdates.MonthLocator())
            else:  # más de 6 meses
                ax1.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))
                ax1.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
            
            # Configuración del gráfico principal
            ax1.set_title('Curva de Equity y Drawdown', fontsize=14)
            ax1.set_ylabel('Balance', fontsize=12)
            ax1.grid(True, alpha=0.3)
            
            # Graficar drawdown si se solicita
            if drawdown:
                equity_df['drawdown'].plot(ax=ax2, color='#e74c3c', linewidth=1.5)
                # Marcar máximo drawdown
                if max_dd > 0 and max_dd_date:
                    ax2.axvline(x=max_dd_date, color='#e74c3c', linestyle='--', alpha=0.7)
                    ax2.annotate(f'Max DD: {max_dd:.2%}', 
                                xy=(max_dd_date, max_dd),
                                xytext=(10, 20), 
                                textcoords='offset points',
                                arrowprops=dict(arrowstyle='->', color='#e74c3c'),
                                bbox=dict(boxstyle='round,pad=0.3', fc='white', alpha=0.7))
                ax2.set_ylim(0, min(1, max_dd * 1.5) if max_dd > 0 else 0.1)
                ax2.invert_yaxis()
                ax2.set_ylabel('Drawdown %', fontsize=12)
                ax2.grid(True, alpha=0.3)
                
                # Llenar área bajo la curva de drawdown
                ax2.fill_between(equity_df.index, 0, equity_df['drawdown'], 
                                color='#e74c3c', alpha=0.3)
            
            # Ajustar espacio
            fig.tight_layout()
            
            # Calcular estadísticas
            stats = {
                'initial_balance': equity_df['balance'].iloc[0],
                'final_balance': equity_df['balance'].iloc[-1],
                'return': (equity_df['balance'].iloc[-1] / equity_df['balance'].iloc[0]) - 1,
                'max_drawdown': max_dd if drawdown else None,
                'max_drawdown_date': max_dd_date.strftime('%Y-%m-%d') if drawdown and max_dd_date else None,
                'days': time_range
            }
            
            if benchmark_data:
                benchmark_return = (benchmark_df['balance'].iloc[-1] / benchmark_df['balance'].iloc[0]) - 1
                stats['benchmark_return'] = benchmark_return
                stats['alpha'] = stats['return'] - benchmark_return
            
            return fig, stats
            
        except Exception as e:
            self.logger.error(f"Error creando curva de equity: {e}")
            return self._create_empty_figure(), {}
    
    def create_drawdown_underwater_plot(self, equity_data: List[Dict[str, Any]]) -> Tuple[Figure, Dict[str, Any]]:
        """
        Crea un gráfico underwater de drawdown que muestra períodos de drawdown a lo largo del tiempo.
        
        Args:
            equity_data (List[Dict[str, Any]]): Lista de diccionarios con 'timestamp' y 'balance'
            
        Returns:
            Tuple[Figure, Dict[str, Any]]: Figura y estadísticas
        """
        try:
            # Preparar datos
            if not equity_data:
                self.logger.warning("Sin datos para crear gráfico underwater")
                return self._create_empty_figure(), {}
            
            # Crear DataFrame
            equity_df = pd.DataFrame(equity_data)
            equity_df['timestamp'] = pd.to_datetime(equity_df['timestamp'])
            equity_df.set_index('timestamp', inplace=True)
            
            # Calcular drawdown
            equity_df['peak'] = equity_df['balance'].cummax()
            equity_df['drawdown'] = (equity_df['peak'] - equity_df['balance']) / equity_df['peak']
            
            # Calcular estadísticas de drawdown
            max_dd = equity_df['drawdown'].max()
            max_dd_date = equity_df['drawdown'].idxmax()
            
            # Identificar períodos de drawdown
            is_recovery = equity_df['drawdown'] < equity_df['drawdown'].shift(1).fillna(0)
            recovery_starts = equity_df.index[is_recovery & ~is_recovery.shift(1).fillna(False)]
            
            # Crear figura
            fig, ax = plt.subplots(figsize=self.figsize, dpi=self.dpi)
            
            # Graficar drawdown underwater
            ax.fill_between(equity_df.index, 0, -equity_df['drawdown'], color='#e74c3c', alpha=0.7)
            ax.plot(equity_df.index, -equity_df['drawdown'], color='#e74c3c', linewidth=1)
            
            # Marcar máximo drawdown
            if max_dd > 0 and max_dd_date:
                ax.axvline(x=max_dd_date, color='black', linestyle='--', alpha=0.7)
                ax.annotate(f'Max DD: {max_dd:.2%}', 
                           xy=(max_dd_date, -max_dd),
                           xytext=(10, -20), 
                           textcoords='offset points',
                           arrowprops=dict(arrowstyle='->', color='black'),
                           bbox=dict(boxstyle='round,pad=0.3', fc='white', alpha=0.7))
            
            # Configuración del gráfico
            ax.set_title('Underwater Plot - Períodos de Drawdown', fontsize=14)
            ax.set_ylabel('Drawdown %', fontsize=12)
            ax.grid(True, alpha=0.3)
            
            # Formatear eje Y como porcentaje
            ax.set_ylim(-max(max_dd * 1.2, 0.1), 0.01)
            ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda y, _: f'{-y:.0%}'))
            
            # Formatear eje X
            time_range = (equity_df.index[-1] - equity_df.index[0]).days
            if time_range <= 30:  # menos de un mes
                ax.xaxis.set_major_formatter(mdates.DateFormatter('%d %b'))
                ax.xaxis.set_major_locator(mdates.DayLocator(interval=5))
            elif time_range <= 180:  # menos de 6 meses
                ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))
                ax.xaxis.set_major_locator(mdates.MonthLocator())
            else:  # más de 6 meses
                ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))
                ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
            
            # Calcular drawdown durations
            drawdown_periods = []
            in_drawdown = False
            start_date = None
            
            for i, (date, dd) in enumerate(zip(equity_df.index, equity_df['drawdown'])):
                if not in_drawdown and dd > 0.01:  # Umbral de 1%
                    in_drawdown = True
                    start_date = date
                elif in_drawdown and dd <= 0.01:
                    in_drawdown = False
                    duration = (date - start_date).days
                    max_dd_in_period = equity_df['drawdown'][equity_df.index.slice_indexer(start_date, date)].max()
                    drawdown_periods.append({
                        'start': start_date,
                        'end': date,
                        'duration': duration,
                        'max_drawdown': max_dd_in_period
                    })
            
            # Si todavía estamos en drawdown al final de los datos
            if in_drawdown:
                duration = (equity_df.index[-1] - start_date).days
                max_dd_in_period = equity_df['drawdown'][equity_df.index.slice_indexer(start_date, None)].max()
                drawdown_periods.append({
                    'start': start_date,
                    'end': equity_df.index[-1],
                    'duration': duration,
                    'max_drawdown': max_dd_in_period
                })
            
            # Ordenar por duración
            drawdown_periods.sort(key=lambda x: x['duration'], reverse=True)
            
            # Calcular estadísticas
            stats = {
                'max_drawdown': max_dd,
                'max_drawdown_date': max_dd_date.strftime('%Y-%m-%d') if max_dd_date else None,
                'drawdown_periods': len(drawdown_periods),
                'longest_drawdown': drawdown_periods[0] if drawdown_periods else None
            }
            
            fig.tight_layout()
            return fig, stats
            
        except Exception as e:
            self.logger.error(f"Error creando gráfico underwater: {e}")
            return self._create_empty_figure(), {}
    
    def create_trades_distribution(self, trades: List[Dict[str, Any]]) -> Tuple[Figure, Dict[str, Any]]:
        """
        Crea un gráfico de distribución de trades mostrando histograma de retornos.
        
        Args:
            trades (List[Dict[str, Any]]): Lista de trades cerrados
            
        Returns:
            Tuple[Figure, Dict[str, Any]]: Figura y estadísticas
        """
        try:
            if not trades:
                self.logger.warning("Sin datos para crear distribución de trades")
                return self._create_empty_figure(), {}
            
            # Crear DataFrame
            trades_df = pd.DataFrame(trades)
            
            # Preparar datos para histograma
            returns = trades_df['return_pct'] if 'return_pct' in trades_df else trades_df['profit_loss']
            
            # Crear figura con 2 subplots: histograma y boxplot
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=self.figsize, 
                                          gridspec_kw={'height_ratios': [3, 1]}, 
                                          dpi=self.dpi)
            
            # Histograma de retornos
            n_bins = min(int(len(returns) / 5) + 5, 50)  # Número adaptativo de bins
            
            # Separar ganancias y pérdidas
            gains = returns[returns > 0]
            losses = returns[returns <= 0]
            
            if not gains.empty:
                ax1.hist(gains, bins=int(n_bins/2), color='#2ecc71', alpha=0.7, label='Ganancias')
            
            if not losses.empty:
                ax1.hist(losses, bins=int(n_bins/2), color='#e74c3c', alpha=0.7, label='Pérdidas')
            
            # Añadir línea de media y mediana
            ax1.axvline(returns.mean(), color='blue', linestyle='dashed', linewidth=1, label=f'Media: {returns.mean():.2f}%')
            ax1.axvline(returns.median(), color='green', linestyle='dashed', linewidth=1, label=f'Mediana: {returns.median():.2f}%')
            ax1.axvline(0, color='black', linestyle='solid', linewidth=1)
            
            # Configuración del histograma
            ax1.set_title('Distribución de Retornos de Trades', fontsize=14)
            ax1.set_xlabel('Retorno %', fontsize=12)
            ax1.set_ylabel('Frecuencia', fontsize=12)
            ax1.legend()
            ax1.grid(True, alpha=0.3)
            
            # Boxplot
            ax2.boxplot(returns, vert=False, patch_artist=True, 
                       boxprops=dict(facecolor='#3498db', alpha=0.7),
                       medianprops=dict(color='#e74c3c', linewidth=2))
            
            # Añadir puntos jitter al boxplot
            y_jitter = np.random.normal(1, 0.04, size=len(returns))
            ax2.scatter(returns, y_jitter, alpha=0.4, color='#3498db', s=20)
            
            # Configuración del boxplot
            ax2.set_yticks([])
            ax2.set_xlabel('Retorno %', fontsize=12)
            ax2.grid(True, axis='x', alpha=0.3)
            
            # Calcular estadísticas
            stats = {
                'total_trades': len(trades),
                'winning_trades': len(gains),
                'losing_trades': len(losses),
                'win_rate': len(gains) / len(trades) if trades else 0,
                'mean_return': returns.mean(),
                'median_return': returns.median(),
                'std_dev': returns.std(),
                'min_return': returns.min(),
                'max_return': returns.max(),
                'skewness': returns.skew(),
                'kurtosis': returns.kurtosis()
            }
            
            # Añadir anotaciones estadísticas
            text_stats = (
                f"Total Trades: {stats['total_trades']}\n"
                f"Win Rate: {stats['win_rate']:.2%}\n"
                f"Mean Return: {stats['mean_return']:.2f}%\n"
                f"Median Return: {stats['median_return']:.2f}%\n"
                f"Std Dev: {stats['std_dev']:.2f}%"
            )
            
            ax1.text(0.02, 0.98, text_stats, transform=ax1.transAxes, fontsize=10,
                    verticalalignment='top', horizontalalignment='left',
                    bbox=dict(boxstyle='round,pad=0.5', facecolor='white', alpha=0.7))
            
            fig.tight_layout()
            return fig, stats
            
        except Exception as e:
            self.logger.error(f"Error creando distribución de trades: {e}")
            return self._create_empty_figure(), {}
    
    def create_monthly_returns_heatmap(self, equity_data: List[Dict[str, Any]]) -> Tuple[Figure, Dict[str, Any]]:
        """
        Crea un heatmap de retornos mensuales por año.
        
        Args:
            equity_data (List[Dict[str, Any]]): Lista de diccionarios con 'timestamp' y 'balance'
            
        Returns:
            Tuple[Figure, Dict[str, Any]]: Figura y estadísticas
        """
        try:
            if not equity_data:
                self.logger.warning("Sin datos para crear heatmap de retornos mensuales")
                return self._create_empty_figure(), {}
            
            # Crear DataFrame
            equity_df = pd.DataFrame(equity_data)
            equity_df['timestamp'] = pd.to_datetime(equity_df['timestamp'])
            equity_df.set_index('timestamp', inplace=True)
            
            # Resamplear a fin de mes
            monthly_equity = equity_df['balance'].resample('M').last()
            
            # Calcular retornos mensuales
            monthly_returns = monthly_equity.pct_change().dropna()
            
            # Crear tabla de retornos por año y mes
            returns_table = pd.DataFrame()
            
            # Preparar datos para heatmap
            for date, ret in monthly_returns.items():
                year = date.year
                month = date.month
                
                if year not in returns_table.columns:
                    returns_table[year] = pd.Series(dtype=float)
                
                returns_table.loc[month, year] = ret
            
            # Ordenar por mes
            returns_table = returns_table.reindex(range(1, 13))
            
            # Convertir índice numérico de meses a nombres
            month_names = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic']
            returns_table.index = month_names
            
            # Crear figura
            fig, ax = plt.subplots(figsize=self.figsize, dpi=self.dpi)
            
            # Crear heatmap
            ax = sns.heatmap(returns_table, annot=True, cmap='RdYlGn', center=0,
                            fmt='.2%', linewidths=0.5, ax=ax, cbar_kws={'label': 'Retorno Mensual'})
            
            # Configuración del heatmap
            ax.set_title('Retornos Mensuales por Año', fontsize=14)
            ax.set_ylabel('')
            ax.set_xlabel('')
            
            # Calcular estadísticas
            stats = {
                'best_month': monthly_returns.max(),
                'best_month_date': monthly_returns.idxmax().strftime('%Y-%m') if not monthly_returns.empty else None,
                'worst_month': monthly_returns.min(),
                'worst_month_date': monthly_returns.idxmin().strftime('%Y-%m') if not monthly_returns.empty else None,
                'avg_monthly_return': monthly_returns.mean(),
                'positive_months': (monthly_returns > 0).sum(),
                'negative_months': (monthly_returns <= 0).sum(),
                'positive_months_pct': (monthly_returns > 0).mean()
            }
            
            # Calcular promedios por año y mes
            yearly_means = returns_table.mean(axis=0)
            monthly_means = returns_table.mean(axis=1)
            
            # Añadir año promedio
            if not returns_table.empty:
                returns_table['Prom'] = monthly_means
                ax = sns.heatmap(returns_table, annot=True, cmap='RdYlGn', center=0,
                                fmt='.2%', linewidths=0.5, ax=ax, cbar_kws={'label': 'Retorno Mensual'})
            
            fig.tight_layout()
            return fig, stats
            
        except Exception as e:
            self.logger.error(f"Error creando heatmap de retornos mensuales: {e}")
            return self._create_empty_figure(), {}
    
    def create_rolling_returns(self, equity_data: List[Dict[str, Any]]) -> Tuple[Figure, Dict[str, Any]]:
        """
        Crea un gráfico de retornos móviles para diferentes periodos (1M, 3M, 6M, 1Y).
        
        Args:
            equity_data (List[Dict[str, Any]]): Lista de diccionarios con 'timestamp' y 'balance'
            
        Returns:
            Tuple[Figure, Dict[str, Any]]: Figura y estadísticas
        """
        try:
            if not equity_data:
                self.logger.warning("Sin datos para crear gráfico de retornos móviles")
                return self._create_empty_figure(), {}
            
            # Crear DataFrame
            equity_df = pd.DataFrame(equity_data)
            equity_df['timestamp'] = pd.to_datetime(equity_df['timestamp'])
            equity_df.set_index('timestamp', inplace=True)
            
            # Calcular retornos diarios
            daily_returns = equity_df['balance'].pct_change().fillna(0)
            
            # Verificar si hay suficientes datos
            if len(daily_returns) < 30:  # Al menos necesitamos 1 mes de datos
                self.logger.warning("Datos insuficientes para retornos móviles")
                return self._create_empty_figure(), {'error': 'Datos insuficientes'}
            
            # Calcular retornos móviles acumulativos
            windows = {
                '1M': 21,  # ~21 días de trading en un mes
                '3M': 63,  # ~63 días de trading en tres meses
                '6M': 126,  # ~126 días de trading en seis meses
                '1Y': 252   # ~252 días de trading en un año
            }
            
            rolling_returns = pd.DataFrame(index=daily_returns.index)
            
            for period, window in windows.items():
                if len(daily_returns) >= window:
                    rolling_returns[period] = (1 + daily_returns).rolling(window=window).apply(
                        lambda x: x.prod() - 1, raw=True
                    )
            
            # Crear figura
            fig, ax = plt.subplots(figsize=self.figsize, dpi=self.dpi)
            
            # Colores para cada período
            colors = {
                '1M': '#3498db',
                '3M': '#2ecc71',
                '6M': '#f39c12',
                '1Y': '#9b59b6'
            }
            
            # Graficar retornos móviles
            for period in rolling_returns.columns:
                rolling_returns[period].plot(ax=ax, label=period, linewidth=2, color=colors.get(period))
            
            # Añadir línea horizontal en cero
            ax.axhline(y=0, color='black', linestyle='-', linewidth=0.5)
            
            # Configuración del gráfico
            ax.set_title('Retornos Móviles por Período', fontsize=14)
            ax.set_ylabel('Retorno Acumulativo', fontsize=12)
            ax.legend(loc='upper left')
            ax.grid(True, alpha=0.3)
            
            # Formatear eje Y como porcentaje
            ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda y, _: f'{y:.0%}'))
            
            # Calcular estadísticas
            stats = {}
            for period in rolling_returns.columns:
                stats[f'{period}_last'] = rolling_returns[period].iloc[-1] if not rolling_returns[period].empty else None
                stats[f'{period}_mean'] = rolling_returns[period].mean() if not rolling_returns[period].empty else None
                stats[f'{period}_min'] = rolling_returns[period].min() if not rolling_returns[period].empty else None
                stats[f'{period}_max'] = rolling_returns[period].max() if not rolling_returns[period].empty else None
                stats[f'{period}_positive_pct'] = (rolling_returns[period] > 0).mean() if not rolling_returns[period].empty else None
            
            fig.tight_layout()
            return fig, stats
            
        except Exception as e:
            self.logger.error(f"Error creando gráfico de retornos móviles: {e}")
            return self._create_empty_figure(), {}
    
    def create_risk_metrics_radar(self, risk_metrics: Dict[str, Any]) -> Tuple[Figure, Dict[str, Any]]:
        """
        Crea un gráfico de radar (spider chart) para métricas de riesgo.
        
        Args:
            risk_metrics (Dict[str, Any]): Diccionario con métricas de riesgo
            
        Returns:
            Tuple[Figure, Dict[str, Any]]: Figura y estadísticas
        """
        try:
            # Verificar métricas requeridas
            required_metrics = [
                'sharpe_ratio', 'sortino_ratio', 'max_drawdown', 
                'volatility', 'value_at_risk', 'calmar_ratio'
            ]
            
            for metric in required_metrics:
                if metric not in risk_metrics:
                    self.logger.warning(f"Falta métrica requerida: {metric}")
                    return self._create_empty_figure(), {}
            
            # Preparar datos
            # Normalizar métricas para gráfico de radar
            # Algunas métricas se invierten (drawdown, volatility, var) para que valores más altos sean mejores
            metrics_values = {
                'Sharpe': max(0, min(risk_metrics['sharpe_ratio'], 3)) / 3,
                'Sortino': max(0, min(risk_metrics.get('sortino_ratio', 0), 5)) / 5,
                'Drawdown': 1 - min(1, risk_metrics['max_drawdown'] / 0.5),  # Invertido, normalizado a 50%
                'Volatilidad': 1 - min(1, risk_metrics['volatility'] / 0.4),  # Invertido, normalizado a 40%
                'VaR': 1 - min(1, risk_metrics['value_at_risk'] / 0.05),  # Invertido, normalizado a 5%
                'Calmar': max(0, min(risk_metrics.get('calmar_ratio', 0), 2)) / 2
            }
            
            # Preparar gráfico
            categories = list(metrics_values.keys())
            values = list(metrics_values.values())
            
            # Cerrar el polígono repitiendo el primer valor
            values += values[:1]
            categories += categories[:1]
            
            # Ángulos para cada eje
            angles = np.linspace(0, 2 * np.pi, len(categories), endpoint=False).tolist()
            angles += angles[:1]  # Cerrar el círculo
            
            # Crear figura
            fig, ax = plt.subplots(figsize=(10, 8), subplot_kw=dict(polar=True), dpi=self.dpi)
            
            # Graficar el radar
            ax.plot(angles, values, 'o-', linewidth=2, color='#3498db')
            ax.fill(angles, values, color='#3498db', alpha=0.25)
            
            # Configuración del gráfico
            ax.set_theta_offset(np.pi / 2)  # Comenzar desde arriba
            ax.set_theta_direction(-1)  # Sentido horario
            
            # Establecer etiquetas de ejes
            ax.set_xticks(angles[:-1])
            ax.set_xticklabels(categories[:-1])
            
            # Añadir círculos de referencia y etiquetas
            ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
            ax.set_yticklabels(['0.2', '0.4', '0.6', '0.8', '1.0'])
            ax.set_ylim(0, 1)
            
            # Añadir título
            ax.set_title('Perfil de Riesgo y Retorno', fontsize=14)
            
            # Añadir grid
            ax.grid(True, alpha=0.3)
            
            # Añadir valores originales como anotaciones
            for i, metric in enumerate(metrics_values.keys()):
                angle = angles[i]
                value = values[i]
                
                # Convertir valor normalizado a original para mostrar
                original_value = self._get_original_metric_value(risk_metrics, metric)
                
                ha = 'center'
                va = 'center'
                if angle == 0:  # Arriba
                    va = 'bottom'
                elif angle == np.pi:  # Abajo
                    va = 'top'
                elif 0 < angle < np.pi:  # Derecha
                    ha = 'left'
                else:  # Izquierda
                    ha = 'right'
                
                ax.annotate(
                    f"{original_value:.2f}",
                    xy=(angle, value),
                    xytext=(angle, value + 0.1),
                    ha=ha,
                    va=va,
                    bbox=dict(boxstyle='round,pad=0.3', facecolor='white', alpha=0.7)
                )
            
            # Calcular estadísticas
            stats = {
                'risk_score': sum(values[:-1]) / len(values[:-1]),  # Promedio de métricas normalizadas
                'strongest_metric': max(metrics_values.items(), key=lambda x: x[1])[0],
                'weakest_metric': min(metrics_values.items(), key=lambda x: x[1])[0],
                'original_metrics': {k: risk_metrics.get(self._get_metric_key(k), 0) for k in metrics_values.keys()}
            }
            
            fig.tight_layout()
            return fig, stats
            
        except Exception as e:
            self.logger.error(f"Error creando gráfico de radar de métricas: {e}")
            return self._create_empty_figure(), {}
    
    def create_entry_exit_analysis(self, trades: List[Dict[str, Any]], price_data: pd.DataFrame) -> Tuple[Figure, Dict[str, Any]]:
        """
        Crea gráficos para analizar la calidad de entradas y salidas.
        
        Args:
            trades (List[Dict[str, Any]]): Lista de trades cerrados
            price_data (pd.DataFrame): DataFrame con datos OHLCV
            
        Returns:
            Tuple[Figure, Dict[str, Any]]: Figura y estadísticas
        """
        try:
            if not trades or price_data.empty:
                self.logger.warning("Sin datos para análisis de entradas/salidas")
                return self._create_empty_figure(), {}
            
            # Crear DataFrame de trades
            trades_df = pd.DataFrame(trades)
            
            # Verificar campos necesarios
            required_fields = ['open_time', 'close_time', 'open_price', 'close_price', 'side', 'profit_loss']
            for field in required_fields:
                if field not in trades_df.columns:
                    self.logger.warning(f"Falta campo requerido: {field}")
                    return self._create_empty_figure(), {}
            
            # Convertir fechas
            trades_df['open_time'] = pd.to_datetime(trades_df['open_time'])
            trades_df['close_time'] = pd.to_datetime(trades_df['close_time'])
            
            # Asegurar que price_data tenga índice timestamp
            if not isinstance(price_data.index, pd.DatetimeIndex):
                price_data.index = pd.to_datetime(price_data.index)
            
            # Crear figura con 3 subplots
            fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(12, 15), dpi=self.dpi)
            
            # 1. Gráfico de precio con entradas y salidas
            price_data['close'].plot(ax=ax1, color='black', alpha=0.7, label='Precio de Cierre')
            
            # Marcar entradas y salidas
            for _, trade in trades_df.iterrows():
                entry_color = '#2ecc71' if trade['side'] == 'BUY' else '#e74c3c'
                exit_color = '#e74c3c' if trade['side'] == 'BUY' else '#2ecc71'
                
                # Obtener precios exactos del trade
                entry_price = trade['open_price']
                exit_price = trade['close_price']
                
                # Entrada
                ax1.scatter(trade['open_time'], entry_price, marker='^' if trade['side'] == 'BUY' else 'v', 
                           color=entry_color, s=100, alpha=0.7)
                
                # Salida
                ax1.scatter(trade['close_time'], exit_price, marker='o', 
                           color=exit_color, s=80, alpha=0.7)
                
                # Conectar entrada y salida
                ax1.plot([trade['open_time'], trade['close_time']], [entry_price, exit_price], 
                        color='#3498db' if trade['profit_loss'] > 0 else '#e74c3c', 
                        linestyle='--', alpha=0.5)
            
            # Configuración del gráfico de precio
            ax1.set_title('Entradas y Salidas en Precio', fontsize=14)
            ax1.set_ylabel('Precio', fontsize=12)
            ax1.grid(True, alpha=0.3)
            ax1.legend()
            
            # 2. Gráfico de precisión de entrada vs ATR
            entry_errors = []
            atr_values = []
            
            for _, trade in trades_df.iterrows():
                # Encontrar mínimo/máximo durante la vida del trade
                trade_data = price_data.loc[trade['open_time']:trade['close_time']]
                
                if not trade_data.empty:
                    if trade['side'] == 'BUY':
                        optimal_entry = trade_data['low'].min()
                        entry_error = (trade['open_price'] - optimal_entry) / optimal_entry
                    else:  # SELL
                        optimal_entry = trade_data['high'].max()
                        entry_error = (optimal_entry - trade['open_price']) / optimal_entry
                    
                    # ATR en el momento de entrada
                    if 'atr' in price_data.columns:
                        nearest_idx = price_data.index.get_indexer([trade['open_time']], method='nearest')[0]
                        atr = price_data['atr'].iloc[nearest_idx]
                    else:
                        # Calcular ATR aproximado si no está en los datos
                        atr = price_data['high'].rolling(14).max() - price_data['low'].rolling(14).min()
                        nearest_idx = price_data.index.get_indexer([trade['open_time']], method='nearest')[0]
                        atr = atr.iloc[nearest_idx]
                    
                    entry_errors.append(entry_error)
                    atr_values.append(atr)
            
            # Scatter plot: Entry error vs ATR
            for i, (error, atr) in enumerate(zip(entry_errors, atr_values)):
                profit = trades_df['profit_loss'].iloc[i]
                color = '#2ecc71' if profit > 0 else '#e74c3c'
                ax2.scatter(atr, error, color=color, alpha=0.7, s=50)
            
            # Añadir línea de tendencia
            if entry_errors and atr_values:
                z = np.polyfit(atr_values, entry_errors, 1)
                p = np.poly1d(z)
                x_range = np.linspace(min(atr_values), max(atr_values), 100)
                ax2.plot(x_range, p(x_range), linestyle='--', color='#3498db', alpha=0.8)
                
                # Añadir ecuación
                ax2.text(0.02, 0.95, f'Error = {z[0]:.4f}*ATR + {z[1]:.4f}', 
                        transform=ax2.transAxes, fontsize=10, 
                        bbox=dict(boxstyle='round,pad=0.3', facecolor='white', alpha=0.7))
            
            # Configuración del gráfico de error de entrada
            ax2.set_title('Precisión de Entrada vs ATR', fontsize=14)
            ax2.set_xlabel('ATR en el Momento de Entrada', fontsize=12)
            ax2.set_ylabel('Error de Entrada (% del Óptimo)', fontsize=12)
            ax2.grid(True, alpha=0.3)
            ax2.axhline(y=0, color='black', linestyle='-', linewidth=0.5)
            
            # 3. Gráfico de eficiencia de salida
            exit_efficiency = []
            trade_duration = []
            
            for _, trade in trades_df.iterrows():
                # Encontrar máximo potencial durante la vida del trade
                trade_data = price_data.loc[trade['open_time']:trade['close_time']]
                
                if not trade_data.empty:
                    if trade['side'] == 'BUY':
                        max_potential = trade_data['high'].max() - trade['open_price']
                        realized_profit = trade['close_price'] - trade['open_price']
                    else:  # SELL
                        max_potential = trade['open_price'] - trade_data['low'].min()
                        realized_profit = trade['open_price'] - trade['close_price']
                    
                    if max_potential > 0:
                        efficiency = realized_profit / max_potential
                    else:
                        efficiency = 0
                    
                    # Duración del trade en días
                    duration = (trade['close_time'] - trade['open_time']).days + (
                        (trade['close_time'] - trade['open_time']).seconds / 86400
                    )
                    
                    exit_efficiency.append(efficiency)
                    trade_duration.append(duration)
            
            # Scatter plot: Exit efficiency vs Duration
            for i, (efficiency, duration) in enumerate(zip(exit_efficiency, trade_duration)):
                profit = trades_df['profit_loss'].iloc[i]
                color = '#2ecc71' if profit > 0 else '#e74c3c'
                size = 30 + min(abs(profit) / 10, 100)  # Tamaño basado en profit
                ax3.scatter(duration, efficiency, color=color, alpha=0.7, s=size)
            
            # Configuración del gráfico de eficiencia de salida
            ax3.set_title('Eficiencia de Salida vs Duración de Trade', fontsize=14)
            ax3.set_xlabel('Duración del Trade (Días)', fontsize=12)
            ax3.set_ylabel('Eficiencia de Salida (% del Máximo Potencial)', fontsize=12)
            ax3.grid(True, alpha=0.3)
            ax3.axhline(y=1.0, color='green', linestyle='--', linewidth=1, alpha=0.5)
            ax3.axhline(y=0.0, color='red', linestyle='--', linewidth=1, alpha=0.5)
            ax3.set_ylim(-0.5, 1.5)
            
            # Calcular estadísticas
            stats = {
                'avg_entry_error': np.mean(entry_errors) if entry_errors else 0,
                'avg_exit_efficiency': np.mean(exit_efficiency) if exit_efficiency else 0,
                'avg_trade_duration': np.mean(trade_duration) if trade_duration else 0,
                'max_entry_error': max(entry_errors) if entry_errors else 0,
                'min_entry_error': min(entry_errors) if entry_errors else 0,
                'exit_efficiency_correlation': np.corrcoef(trade_duration, exit_efficiency)[0, 1] if len(exit_efficiency) > 1 else 0
            }
            
            fig.tight_layout()
            return fig, stats
            
        except Exception as e:
            self.logger.error(f"Error creando análisis de entradas/salidas: {e}")
            return self._create_empty_figure(), {}
    
    def create_trade_time_distribution(self, trades: List[Dict[str, Any]]) -> Tuple[Figure, Dict[str, Any]]:
        """
        Crea un gráfico que muestra la distribución de trades por día de la semana y hora del día.
        
        Args:
            trades (List[Dict[str, Any]]): Lista de trades cerrados
            
        Returns:
            Tuple[Figure, Dict[str, Any]]: Figura y estadísticas
        """
        try:
            if not trades:
                self.logger.warning("Sin datos para distribución de trades por tiempo")
                return self._create_empty_figure(), {}
            
            # Crear DataFrame de trades
            trades_df = pd.DataFrame(trades)
            
            # Verificar campos necesarios
            if 'open_time' not in trades_df.columns or 'profit_loss' not in trades_df.columns:
                self.logger.warning("Faltan campos requeridos: open_time, profit_loss")
                return self._create_empty_figure(), {}
            
            # Convertir fechas
            trades_df['open_time'] = pd.to_datetime(trades_df['open_time'])
            
            # Extraer día de la semana y hora
            trades_df['day_of_week'] = trades_df['open_time'].dt.day_name()
            trades_df['hour'] = trades_df['open_time'].dt.hour
            
            # Crear figura con 2 subplots
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=self.figsize, dpi=self.dpi)
            
            # 1. Distribución por día de la semana
            days_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
            days_data = trades_df.groupby('day_of_week').agg({
                'profit_loss': ['count', 'mean', 'sum']
            })
            days_data.columns = ['count', 'avg_profit', 'total_profit']
            
            # Ordenar por días de la semana
            days_data = days_data.reindex(days_order)
            
            # Graficar conteo por día
            ax1_bars = ax1.bar(days_data.index, days_data['count'], color='#3498db', alpha=0.7)
            
            # Añadir etiquetas de conteo
            for bar in ax1_bars:
                height = bar.get_height()
                ax1.text(bar.get_x() + bar.get_width() / 2, height + 0.1,
                       f'{int(height)}',
                       ha='center', va='bottom')
            
            # Crear eje secundario para promedio de ganancia
            ax1_right = ax1.twinx()
            
            # Graficar promedio de ganancia por día
            days_data['avg_profit'].plot(ax=ax1_right, kind='line', marker='o', color='#e74c3c')
            
            # Configuración del gráfico de días
            ax1.set_title('Distribución de Trades por Día de la Semana', fontsize=14)
            ax1.set_xlabel('')
            ax1.set_ylabel('Número de Trades', fontsize=12)
            ax1_right.set_ylabel('Ganancia Promedio', fontsize=12, color='#e74c3c')
            ax1.grid(True, axis='y', alpha=0.3)
            
            # 2. Distribución por hora del día
            hour_data = trades_df.groupby('hour').agg({
                'profit_loss': ['count', 'mean', 'sum']
            })
            hour_data.columns = ['count', 'avg_profit', 'total_profit']
            
            # Graficar conteo por hora
            ax2_bars = ax2.bar(hour_data.index, hour_data['count'], color='#3498db', alpha=0.7)
            
            # Añadir etiquetas de conteo
            for bar in ax2_bars:
                height = bar.get_height()
                if height > 0:
                    ax2.text(bar.get_x() + bar.get_width() / 2, height + 0.1,
                           f'{int(height)}',
                           ha='center', va='bottom')
            
            # Crear eje secundario para promedio de ganancia
            ax2_right = ax2.twinx()
            
            # Graficar promedio de ganancia por hora
            hour_data['avg_profit'].plot(ax=ax2_right, kind='line', marker='o', color='#e74c3c')
            
            # Configuración del gráfico de horas
            ax2.set_title('Distribución de Trades por Hora del Día', fontsize=14)
            ax2.set_xlabel('Hora del Día (0-23)', fontsize=12)
            ax2.set_ylabel('Número de Trades', fontsize=12)
            ax2_right.set_ylabel('Ganancia Promedio', fontsize=12, color='#e74c3c')
            ax2.set_xticks(range(24))
            ax2.grid(True, axis='y', alpha=0.3)
            
            # Calcular estadísticas
            stats = {
                'best_day': days_data['avg_profit'].idxmax() if not days_data.empty else None,
                'best_day_avg_profit': days_data['avg_profit'].max() if not days_data.empty else 0,
                'worst_day': days_data['avg_profit'].idxmin() if not days_data.empty else None,
                'worst_day_avg_profit': days_data['avg_profit'].min() if not days_data.empty else 0,
                'best_hour': int(hour_data['avg_profit'].idxmax()) if not hour_data.empty else None,
                'best_hour_avg_profit': hour_data['avg_profit'].max() if not hour_data.empty else 0,
                'worst_hour': int(hour_data['avg_profit'].idxmin()) if not hour_data.empty else None,
                'worst_hour_avg_profit': hour_data['avg_profit'].min() if not hour_data.empty else 0,
                'day_distribution': days_data['count'].to_dict(),
                'hour_distribution': hour_data['count'].to_dict()
            }
            
            fig.tight_layout()
            return fig, stats
            
        except Exception as e:
            self.logger.error(f"Error creando distribución de trades por tiempo: {e}")
            return self._create_empty_figure(), {}
    
    def generate_complete_report(self, 
                              backtest_results: Dict[str, Any], 
                              price_data: Optional[pd.DataFrame] = None,
                              save_path: Optional[str] = None) -> Dict[str, Any]:
        """
        Genera un informe completo con todos los gráficos y métricas.
        
        Args:
            backtest_results (Dict[str, Any]): Resultados del backtest
            price_data (Optional[pd.DataFrame]): Datos OHLCV para análisis adicionales
            save_path (Optional[str]): Ruta para guardar el informe
            
        Returns:
            Dict[str, Any]: Diccionario con figuras y estadísticas
        """
        try:
            # Verificar datos mínimos
            if not backtest_results or 'trades' not in backtest_results or 'equity_curve' not in backtest_results:
                self.logger.warning("Resultados de backtest insuficientes para generar informe")
                return {'error': 'Resultados insuficientes'}
            
            # Preparar contenedor para resultados
            report = {
                'figures': {},
                'stats': {},
                'summary': {}
            }
            
            # 1. Curva de Equity
            fig, stats = self.create_equity_curve(backtest_results['equity_curve'], drawdown=True)
            if save_path:
                fig.savefig(f"{save_path}/equity_curve.png", bbox_inches='tight')
            report['figures']['equity_curve'] = fig
            report['stats']['equity_curve'] = stats
            
            # 2. Underwater Plot
            fig, stats = self.create_drawdown_underwater_plot(backtest_results['equity_curve'])
            if save_path:
                fig.savefig(f"{save_path}/underwater_plot.png", bbox_inches='tight')
            report['figures']['underwater_plot'] = fig
            report['stats']['drawdown'] = stats
            
            # 3. Distribución de Trades
            fig, stats = self.create_trades_distribution(backtest_results['trades'])
            if save_path:
                fig.savefig(f"{save_path}/trade_distribution.png", bbox_inches='tight')
            report['figures']['trade_distribution'] = fig
            report['stats']['trade_metrics'] = stats
            
            # 4. Heatmap de Retornos Mensuales
            fig, stats = self.create_monthly_returns_heatmap(backtest_results['equity_curve'])
            if save_path:
                fig.savefig(f"{save_path}/monthly_returns.png", bbox_inches='tight')
            report['figures']['monthly_returns'] = fig
            report['stats']['monthly_returns'] = stats
            
            # 5. Retornos Móviles
            fig, stats = self.create_rolling_returns(backtest_results['equity_curve'])
            if save_path:
                fig.savefig(f"{save_path}/rolling_returns.png", bbox_inches='tight')
            report['figures']['rolling_returns'] = fig
            report['stats']['rolling_returns'] = stats
            
            # 6. Radar de Métricas de Riesgo
            if 'risk_metrics' in backtest_results:
                fig, stats = self.create_risk_metrics_radar(backtest_results['risk_metrics'])
                if save_path:
                    fig.savefig(f"{save_path}/risk_radar.png", bbox_inches='tight')
                report['figures']['risk_radar'] = fig
                report['stats']['risk_profile'] = stats
            
            # 7. Análisis de Entradas/Salidas (si hay datos de precio)
            if price_data is not None and not price_data.empty:
                fig, stats = self.create_entry_exit_analysis(backtest_results['trades'], price_data)
                if save_path:
                    fig.savefig(f"{save_path}/entry_exit_analysis.png", bbox_inches='tight')
                report['figures']['entry_exit_analysis'] = fig
                report['stats']['entry_exit_metrics'] = stats
            
            # 8. Distribución de Trades por Tiempo
            fig, stats = self.create_trade_time_distribution(backtest_results['trades'])
            if save_path:
                fig.savefig(f"{save_path}/trade_time_distribution.png", bbox_inches='tight')
            report['figures']['trade_time_distribution'] = fig
            report['stats']['time_metrics'] = stats
            
            # Crear resumen unificado
            summary = {
                'initial_balance': backtest_results['summary']['initial_balance'],
                'final_balance': backtest_results['summary']['final_balance'],
                'total_return': backtest_results['summary']['total_return'],
                'total_trades': backtest_results['summary']['total_trades'],
                'win_rate': backtest_results['summary'].get('win_rate', 0),
                'sharpe_ratio': backtest_results['risk_metrics'].get('sharpe_ratio', 0),
                'max_drawdown': backtest_results['risk_metrics'].get('max_drawdown', 0),
                'avg_trade_return': stats['mean_return'] if 'mean_return' in stats else 0,
                'best_month': report['stats']['monthly_returns'].get('best_month', 0),
                'worst_month': report['stats']['monthly_returns'].get('worst_month', 0)
            }
            
            report['summary'] = summary
            
            # Guardar resumen como JSON si se proporciona ruta
            if save_path:
                with open(f"{save_path}/summary.json", 'w') as f:
                    json.dump(summary, f, indent=4)
            
            return report
            
        except Exception as e:
            self.logger.error(f"Error generando informe completo: {e}")
            return {'error': str(e)}
    
    def _create_empty_figure(self) -> Figure:
        """
        Crea una figura vacía para casos de error.
        
        Returns:
            Figure: Figura vacía con mensaje
        """
        fig, ax = plt.subplots(figsize=self.figsize, dpi=self.dpi)
        ax.text(0.5, 0.5, "No hay datos suficientes para generar este gráfico",
               ha='center', va='center', fontsize=14)
        ax.set_axis_off()
        return fig
    
    def _get_metric_key(self, metric_name: str) -> str:
        """
        Convierte nombre de métrica a clave en el diccionario de métricas.
        
        Args:
            metric_name (str): Nombre de la métrica
            
        Returns:
            str: Clave correspondiente
        """
        mapping = {
            'Sharpe': 'sharpe_ratio',
            'Sortino': 'sortino_ratio',
            'Drawdown': 'max_drawdown',
            'Volatilidad': 'volatility',
            'VaR': 'value_at_risk',
            'Calmar': 'calmar_ratio'
        }
        return mapping.get(metric_name, metric_name.lower())
    
    def _get_original_metric_value(self, metrics: Dict[str, Any], metric_name: str) -> float:
        """
        Obtiene el valor original de una métrica a partir de su nombre.
        
        Args:
            metrics (Dict[str, Any]): Diccionario con métricas
            metric_name (str): Nombre de la métrica
            
        Returns:
            float: Valor original de la métrica
        """
        key = self._get_metric_key(metric_name)
        value = metrics.get(key, 0)
        
        # Algunos valores necesitan ser recuperados de la normalización
        if metric_name == 'Drawdown':
            return metrics.get('max_drawdown', 0)
        elif metric_name == 'Volatilidad':
            return metrics.get('volatility', 0)
        elif metric_name == 'VaR':
            return metrics.get('value_at_risk', 0)
        
        return value


class InteractiveVisualization:
    """
    Clase para generar visualizaciones interactivas y exportables 
    usando bibliotecas como Plotly o Bokeh.
    
    Esta implementación es un placeholder para una implementación
    completa que puede ser desarrollada según las necesidades.
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        Inicializa el visualizador interactivo.
        
        Args:
            config (Dict[str, Any], optional): Configuración para visualizaciones
        """
        self.config = config or {}
        self.logger = logging.getLogger(__name__)
        
        # Aquí se podrían importar bibliotecas como plotly o bokeh
        # e inicializar opciones específicas
        
        self.logger.info("InteractiveVisualization inicializado")
    
    def figure_to_html(self, fig: Figure) -> str:
        """
        Convierte una figura de matplotlib a HTML.
        
        Args:
            fig (Figure): Figura de matplotlib
            
        Returns:
            str: Código HTML para mostrar la figura
        """
        try:
            # Conversión básica usando BytesIO y base64
            buf = BytesIO()
            fig.savefig(buf, format='png', bbox_inches='tight')
            buf.seek(0)
            img_str = base64.b64encode(buf.read()).decode('utf-8')
            
            html = f'<img src="data:image/png;base64,{img_str}" />'
            return html
            
        except Exception as e:
            self.logger.error(f"Error convirtiendo figura a HTML: {e}")
            return "<p>Error generando visualización</p>"
    
    def generate_interactive_report(self, report: Dict[str, Any], output_path: str) -> str:
        """
        Genera un informe HTML interactivo a partir de un reporte de visualización.
        
        Args:
            report (Dict[str, Any]): Reporte con figuras y estadísticas
            output_path (str): Ruta para guardar el informe HTML
            
        Returns:
            str: Ruta al archivo HTML generado
        """
        try:
            # Aquí se implementaría la generación de un informe interactivo
            # usando bibliotecas como plotly, bokeh o incluso solo HTML+CSS+JS
            
            # Implementación básica como ejemplo
            html_parts = [
                "<!DOCTYPE html>",
                "<html>",
                "<head>",
                "    <title>Informe de Backtest</title>",
                "    <style>",
                "        body { font-family: Arial, sans-serif; margin: 20px; }",
                "        .report-section { margin-bottom: 30px; }",
                "        h1 { color: #333; }",
                "        h2 { color: #555; }",
                "        .metrics-table { border-collapse: collapse; width: 100%; }",
                "        .metrics-table th, .metrics-table td { padding: 8px; text-align: left; border-bottom: 1px solid #ddd; }",
                "        .metrics-table th { background-color: #f2f2f2; }",
                "    </style>",
                "</head>",
                "<body>",
                "    <h1>Informe de Backtest</h1>"
            ]
            
            # Resumen
            html_parts.append("<div class='report-section'>")
            html_parts.append("<h2>Resumen</h2>")
            html_parts.append("<table class='metrics-table'>")
            html_parts.append("<tr><th>Métrica</th><th>Valor</th></tr>")
            
            for key, value in report['summary'].items():
                formatted_value = f"{value:.2%}" if 'return' in key or 'rate' in key or 'drawdown' in key else f"{value:.2f}"
                html_parts.append(f"<tr><td>{key.replace('_', ' ').title()}</td><td>{formatted_value}</td></tr>")
            
            html_parts.append("</table>")
            html_parts.append("</div>")
            
            # Figuras
            for name, fig in report['figures'].items():
                html_parts.append(f"<div class='report-section'>")
                html_parts.append(f"<h2>{name.replace('_', ' ').title()}</h2>")
                html_parts.append(self.figure_to_html(fig))
                html_parts.append("</div>")
            
            # Cerrar HTML
            html_parts.append("</body>")
            html_parts.append("</html>")
            
            # Escribir a archivo
            html_content = "\n".join(html_parts)
            with open(output_path, 'w') as f:
                f.write(html_content)
            
            return output_path
            
        except Exception as e:
            self.logger.error(f"Error generando informe interactivo: {e}")
            return ""