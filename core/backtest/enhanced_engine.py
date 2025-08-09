# core/backtest/enhanced_engine.py

"""
M�dulo core.backtest.enhanced_engine: Motor de backtesting mejorado 
con simulaci�n realista de slippage, comisiones, impacto de mercado, 
ejecuciones parciales y visualizaci�n avanzada.
"""

import logging
import asyncio
from typing import Dict, Any, Optional, Callable, List, Tuple, Union
import pandas as pd
import numpy as np
from datetime import datetime, timezone
import time
import uuid

from core.analysis.market_data.data_manager import MarketDataManager
from core.analysis.decision.engine import DecisionEngine
from core.risk.advanced_risk_manager import AdvancedRiskManager
from core.backtest.analyzers.performance_analyzer import PerformanceAnalyzer
from core.risk.calculations import (
    calculate_sharpe_ratio, calculate_drawdown, calculate_sortino_ratio,
    calculate_calmar_ratio, calculate_portfolio_var
)
from utils.error_handling import BacktestError
from utils.error_handling.decorators import async_retry, log_exceptions
from utils.error_handling.decorators import async_timing_decorator
from utils.logger import setup_module_logger

logger = setup_module_logger('enhanced_backtest')


class MarketImpactModel:
    """
    Modelo para simular el impacto de mercado basado en el volumen y la liquidez.
    Calcula el deslizamiento de precio causado por �rdenes grandes en relaci�n
    al volumen de mercado.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa el modelo de impacto de mercado.
        
        Args:
            config (Dict[str, Any]): Configuraci�n del modelo
        """
        self.config = config.get('market_impact', {})
        self.logger = logging.getLogger(__name__)
        
        # Factores de impacto
        self.base_impact = self.config.get('base_impact', 0.0001)  # 1 punto base por defecto
        self.volume_threshold = self.config.get('volume_threshold', 0.01)  # 1% del volumen
        self.impact_exponent = self.config.get('impact_exponent', 0.5)  # Ra�z cuadrada por defecto
        
        self.logger.info("Modelo de impacto de mercado inicializado")
    
    def calculate_impact(self, 
                       order_volume: float, 
                       market_volume: float, 
                       asset_volatility: float = 0.02) -> float:
        """
        Calcula el impacto de mercado de una orden.
        
        Args:
            order_volume (float): Volumen de la orden
            market_volume (float): Volumen del mercado en el periodo relevante
            asset_volatility (float): Volatilidad del activo (opcional)
            
        Returns:
            float: Impacto de precio como porcentaje (ej. 0.001 = 0.1%)
        """
        if market_volume <= 0 or order_volume <= 0:
            return 0.0
        
        # Calcular ratio de volumen
        volume_ratio = order_volume / market_volume
        
        # Aplicar modelo de impacto no lineal
        # Una versi�n simple de la ley de la ra�z cuadrada para impacto de mercado
        if volume_ratio <= self.volume_threshold:
            impact = self.base_impact * (volume_ratio / self.volume_threshold)
        else:
            # Modelo no lineal para �rdenes grandes
            impact = self.base_impact * (
                self.volume_threshold + 
                (volume_ratio - self.volume_threshold) ** self.impact_exponent
            )
        
        # Ajustar por volatilidad
        impact *= (asset_volatility / 0.02)  # Normalizado a 2% de volatilidad
        
        return impact


class SlippageModel:
    """
    Modelo avanzado de slippage que simula condiciones realistas de mercado
    basado en volatilidad, volumen y spread.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa el modelo de slippage.
        
        Args:
            config (Dict[str, Any]): Configuraci�n del modelo
        """
        self.config = config.get('slippage', {})
        self.logger = logging.getLogger(__name__)
        
        # Tipo de modelo
        self.model_type = self.config.get('model_type', 'volume_based')  # ['fixed', 'random', 'volume_based']
        
        # Par�metros seg�n modelo
        self.fixed_rate = self.config.get('fixed_rate', 0.0005)  # 0.05% por defecto
        
        # Para modelo aleatorio
        self.min_rate = self.config.get('min_rate', 0.0001)  # 0.01% m�nimo
        self.max_rate = self.config.get('max_rate', 0.001)   # 0.1% m�ximo
        
        # Para modelo basado en volumen
        self.base_spread = self.config.get('base_spread', 0.0002)  # 0.02% spread base
        self.volume_factor = self.config.get('volume_factor', 0.5)  # Impacto del volumen
        self.volatility_factor = self.config.get('volatility_factor', 0.3)  # Impacto de volatilidad
        
        self.logger.info(f"Modelo de slippage inicializado: {self.model_type}")
    
    def calculate_slippage(self, 
                         side: str, 
                         price: float, 
                         volume: float = None, 
                         avg_volume: float = None, 
                         volatility: float = None) -> float:
        """
        Calcula el precio con slippage para una orden.
        
        Args:
            side (str): Direcci�n de la orden ('BUY' o 'SELL')
            price (float): Precio base
            volume (float, optional): Volumen de la orden
            avg_volume (float, optional): Volumen promedio del mercado
            volatility (float, optional): Volatilidad del activo
            
        Returns:
            float: Precio ajustado con slippage
        """
        if self.model_type == 'fixed':
            # Modelo fijo: slippage constante
            slippage_pct = self.fixed_rate
            
        elif self.model_type == 'random':
            # Modelo aleatorio: slippage entre min y max
            slippage_pct = np.random.uniform(self.min_rate, self.max_rate)
            
        elif self.model_type == 'volume_based':
            # Modelo avanzado basado en volumen, volatilidad y spread
            
            # Si no hay datos de volumen o volatilidad, usar valores por defecto
            if volume is None or avg_volume is None:
                volume_ratio = 0.1  # 10% por defecto
            else:
                volume_ratio = min(1.0, volume / avg_volume if avg_volume > 0 else 0.1)
            
            volatility = volatility if volatility is not None else 0.02  # 2% por defecto
            
            # Calcular slippage
            spread_component = self.base_spread
            volume_component = self.volume_factor * volume_ratio
            volatility_component = self.volatility_factor * (volatility / 0.02)  # Normalizado a 2%
            
            slippage_pct = spread_component + volume_component + volatility_component
            
        else:
            # En caso de modelo no reconocido, usar fijo
            self.logger.warning(f"Tipo de modelo de slippage no reconocido: {self.model_type}")
            slippage_pct = self.fixed_rate
        
        # Aplicar slippage seg�n el lado de la orden
        if side == 'BUY':
            adjusted_price = price * (1 + slippage_pct)
        else:  # SELL
            adjusted_price = price * (1 - slippage_pct)
        
        return adjusted_price


class CommissionModel:
    """
    Modelo flexible de comisiones que soporta diferentes estructuras
    como tasa fija, basada en volumen y escalonada.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa el modelo de comisiones.
        
        Args:
            config (Dict[str, Any]): Configuraci�n del modelo
        """
        self.config = config.get('commission', {})
        self.logger = logging.getLogger(__name__)
        
        # Tipo de modelo
        self.model_type = self.config.get('model_type', 'percentage')  # ['fixed', 'percentage', 'tiered']
        
        # Par�metros seg�n modelo
        self.fixed_fee = self.config.get('fixed_fee', 0)  # Comisi�n fija por operaci�n
        self.percentage_fee = self.config.get('percentage_fee', 0.001)  # 0.1% por defecto
        self.min_fee = self.config.get('min_fee', 0)  # Comisi�n m�nima
        
        # Para modelo escalonado
        self.tiers = self.config.get('tiers', [
            {"volume": 10000, "fee": 0.0020},  # 0.20% para volumen <= 10,000
            {"volume": 100000, "fee": 0.0015},  # 0.15% para volumen <= 100,000
            {"volume": 1000000, "fee": 0.0010},  # 0.10% para volumen <= 1,000,000
            {"volume": float('inf'), "fee": 0.0005}  # 0.05% para volumen > 1,000,000
        ])
        
        self.logger.info(f"Modelo de comisiones inicializado: {self.model_type}")
    
    def calculate_commission(self, 
                           order_volume: float, 
                           price: float, 
                           side: str = None) -> float:
        """
        Calcula la comisi�n para una orden.
        
        Args:
            order_volume (float): Volumen de la orden en unidades
            price (float): Precio de la orden
            side (str, optional): Direcci�n de la orden ('BUY' o 'SELL')
            
        Returns:
            float: Comisi�n en la moneda base
        """
        value = order_volume * price
        
        if self.model_type == 'fixed':
            # Comisi�n fija por operaci�n
            commission = self.fixed_fee
            
        elif self.model_type == 'percentage':
            # Comisi�n porcentual
            commission = value * self.percentage_fee
            
        elif self.model_type == 'tiered':
            # Comisi�n escalonada basada en volumen
            tier_fee = self.percentage_fee  # Valor por defecto
            
            for tier in self.tiers:
                if value <= tier["volume"]:
                    tier_fee = tier["fee"]
                    break
            
            commission = value * tier_fee
            
        else:
            # En caso de modelo no reconocido
            self.logger.warning(f"Tipo de modelo de comisi�n no reconocido: {self.model_type}")
            commission = value * self.percentage_fee
        
        # Aplicar comisi�n m�nima si es necesario
        commission = max(commission, self.min_fee)
        
        return commission


class PartialFillModel:
    """
    Modelo para simular ejecuciones parciales de �rdenes basado en
    el volumen disponible en el mercado.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa el modelo de ejecuciones parciales.
        
        Args:
            config (Dict[str, Any]): Configuraci�n del modelo
        """
        self.config = config.get('partial_fills', {})
        self.logger = logging.getLogger(__name__)
        
        # Habilitar/deshabilitar modelo
        self.enabled = self.config.get('enabled', True)
        
        # Par�metros
        self.volume_threshold = self.config.get('volume_threshold', 0.2)  # 20% del volumen promedio
        self.min_fill_rate = self.config.get('min_fill_rate', 0.3)  # M�nimo 30% de la orden
        self.max_attempts = self.config.get('max_attempts', 3)  # Intentos m�ximos
        self.retry_delay = self.config.get('retry_delay', 1)  # Retraso entre intentos (en periodos)
        
        self.logger.info(f"Modelo de ejecuciones parciales inicializado: {'habilitado' if self.enabled else 'deshabilitado'}")
    
    def calculate_fill(self, 
                    order_volume: float, 
                    available_volume: float, 
                    price: float) -> Tuple[float, float, bool]:
        """
        Calcula cu�nto de la orden se ejecuta en base al volumen disponible.
        
        Args:
            order_volume (float): Volumen solicitado en la orden
            available_volume (float): Volumen disponible en el mercado
            price (float): Precio de ejecuci�n
            
        Returns:
            Tuple[float, float, bool]: (volumen ejecutado, precio promedio, orden completada)
        """
        if not self.enabled or available_volume >= order_volume:
            # Si el modelo est� deshabilitado o hay suficiente volumen, ejecuci�n completa
            return order_volume, price, True
        
        # Calcular ratio de disponibilidad
        availability_ratio = available_volume / order_volume
        
        # Aplicar llenado m�nimo
        fill_ratio = max(availability_ratio, self.min_fill_rate)
        
        # Calcular volumen ejecutado
        executed_volume = order_volume * fill_ratio
        
        # Determinar si la orden est� completa
        is_complete = abs(executed_volume - order_volume) < 0.0001  # Tolerancia para errores de punto flotante
        
        return executed_volume, price, is_complete


class WalkForwardOptimizer:
    """
    Implementa optimizaci�n walk-forward para validar robustez de estrategias
    y evitar overfitting.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa el optimizador walk-forward.
        
        Args:
            config (Dict[str, Any]): Configuraci�n del optimizador
        """
        self.config = config.get('walk_forward', {})
        self.logger = logging.getLogger(__name__)
        
        # Par�metros de configuraci�n
        self.in_sample_pct = self.config.get('in_sample_pct', 0.7)  # 70% para entrenamiento
        self.window_count = self.config.get('window_count', 5)  # N�mero de ventanas
        self.overlap_pct = self.config.get('overlap_pct', 0.5)  # 50% de superposici�n
        
        # Rangos de par�metros
        self.param_ranges = self.config.get('param_ranges', {})
        
        # M�trica a optimizar
        self.optimization_metric = self.config.get('optimization_metric', 'sharpe_ratio')
        
        self.logger.info(f"Optimizador walk-forward inicializado con {self.window_count} ventanas")
    
    def generate_windows(self, start_date: str, end_date: str) -> List[Dict[str, Any]]:
        """
        Genera ventanas de tiempo para optimizaci�n walk-forward.
        
        Args:
            start_date (str): Fecha de inicio del periodo total
            end_date (str): Fecha de fin del periodo total
            
        Returns:
            List[Dict[str, Any]]: Lista de ventanas con fechas de entrenamiento y prueba
        """
        try:
            # Convertir fechas a timestamps
            start_ts = pd.to_datetime(start_date).timestamp()
            end_ts = pd.to_datetime(end_date).timestamp()
            
            # Calcular duraci�n total
            total_duration = end_ts - start_ts
            
            # Calcular duraci�n de cada ventana
            window_duration = total_duration / (self.window_count - (self.window_count - 1) * self.overlap_pct)
            
            # Calcular avance entre ventanas
            window_step = window_duration * (1 - self.overlap_pct)
            
            # Generar ventanas
            windows = []
            
            for i in range(self.window_count):
                # Calcular inicio y fin de la ventana completa
                window_start_ts = start_ts + i * window_step
                window_end_ts = window_start_ts + window_duration
                
                # Asegurar que la �ltima ventana termine en end_date
                if i == self.window_count - 1:
                    window_end_ts = end_ts
                
                # Dividir en entrenamiento y prueba
                train_end_ts = window_start_ts + window_duration * self.in_sample_pct
                
                # Convertir a fechas
                window_start = pd.to_datetime(window_start_ts, unit='s').strftime('%Y-%m-%d')
                window_end = pd.to_datetime(window_end_ts, unit='s').strftime('%Y-%m-%d')
                train_end = pd.to_datetime(train_end_ts, unit='s').strftime('%Y-%m-%d')
                
                windows.append({
                    "window_index": i,
                    "train_start": window_start,
                    "train_end": train_end,
                    "test_start": train_end,
                    "test_end": window_end
                })
            
            return windows
            
        except Exception as e:
            self.logger.error(f"Error generando ventanas walk-forward: {e}")
            return []
    
    async def optimize(self, 
                    backtest_function: Callable, 
                    symbol: str,
                    timeframe: str,
                    start_date: str, 
                    end_date: str,
                    base_params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Ejecuta optimizaci�n walk-forward completa.
        
        Args:
            backtest_function (Callable): Funci�n para ejecutar backtests
            symbol (str): S�mbolo para el backtest
            timeframe (str): Timeframe para el backtest
            start_date (str): Fecha de inicio
            end_date (str): Fecha de fin
            base_params (Dict[str, Any]): Par�metros base
            
        Returns:
            Dict[str, Any]: Resultados de la optimizaci�n
        """
        try:
            # Generar ventanas
            windows = self.generate_windows(start_date, end_date)
            
            if not windows:
                raise ValueError("No se pudieron generar ventanas para la optimizaci�n")
            
            # Resultados por ventana
            window_results = []
            best_params = []
            
            # Procesar cada ventana
            for window in windows:
                self.logger.info(f"Procesando ventana {window['window_index']} de {self.window_count}")
                
                # Optimizar en datos de entrenamiento
                optimal_params = await self._optimize_window(
                    backtest_function,
                    symbol,
                    timeframe,
                    window['train_start'],
                    window['train_end'],
                    base_params
                )
                
                # Validar en datos de prueba
                validation_result = await backtest_function(
                    symbol=symbol,
                    timeframe=timeframe,
                    start_date=window['test_start'],
                    end_date=window['test_end'],
                    **{**base_params, **optimal_params}
                )
                
                # Guardar resultados
                window_results.append({
                    "window": window,
                    "optimal_params": optimal_params,
                    "validation_result": validation_result
                })
                
                best_params.append(optimal_params)
            
            # Calcular estad�sticas cruzadas
            robustness_metrics = self._calculate_robustness(window_results)
            
            # Determinar par�metros �ptimos finales (promedio)
            final_optimal_params = {}
            for param in self.param_ranges.keys():
                values = [params.get(param) for params in best_params if param in params]
                if values:
                    final_optimal_params[param] = sum(values) / len(values)
            
            return {
                "window_results": window_results,
                "robustness_metrics": robustness_metrics,
                "final_optimal_params": final_optimal_params
            }
            
        except Exception as e:
            self.logger.error(f"Error en optimizaci�n walk-forward: {e}")
            raise BacktestError(f"Error en optimizaci�n walk-forward: {e}")
    
    async def _optimize_window(self,
                            backtest_function: Callable,
                            symbol: str,
                            timeframe: str,
                            start_date: str,
                            end_date: str,
                            base_params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Optimiza par�metros para una ventana espec�fica.
        
        Args:
            backtest_function (Callable): Funci�n para ejecutar backtests
            symbol (str): S�mbolo para el backtest
            timeframe (str): Timeframe para el backtest
            start_date (str): Fecha de inicio de entrenamiento
            end_date (str): Fecha de fin de entrenamiento
            base_params (Dict[str, Any]): Par�metros base
            
        Returns:
            Dict[str, Any]: Par�metros �ptimos para la ventana
        """
        # Aqu� se implementar�a un algoritmo de optimizaci�n como grid search,
        # algoritmos gen�ticos, etc. Por simplicidad, implementaremos grid search b�sico.
        
        # Generar combinaciones de par�metros
        param_combinations = self._generate_parameter_combinations(self.param_ranges)
        
        best_metric = float('-inf')
        best_params = {}
        
        # Probar cada combinaci�n
        for params in param_combinations:
            # Ejecutar backtest con estos par�metros
            result = await backtest_function(
                symbol=symbol,
                timeframe=timeframe,
                start_date=start_date,
                end_date=end_date,
                **{**base_params, **params}
            )
            
            # Extraer m�trica relevante
            if self.optimization_metric == 'sharpe_ratio':
                metric_value = result.get('risk_metrics', {}).get('sharpe_ratio', 0)
            elif self.optimization_metric == 'profit_factor':
                metric_value = result.get('trade_metrics', {}).get('profit_factor', 0)
            elif self.optimization_metric == 'total_return':
                metric_value = result.get('summary', {}).get('total_return', 0)
            else:
                metric_value = 0
            
            # Actualizar mejor resultado
            if metric_value > best_metric:
                best_metric = metric_value
                best_params = params
        
        return best_params
    
    def _generate_parameter_combinations(self, param_ranges: Dict[str, List]) -> List[Dict[str, Any]]:
        """
        Genera todas las combinaciones posibles de par�metros.
        
        Args:
            param_ranges (Dict[str, List]): Rangos de par�metros
            
        Returns:
            List[Dict[str, Any]]: Lista de combinaciones de par�metros
        """
        # Implementaci�n simple de grid search
        keys = list(param_ranges.keys())
        combinations = []
        
        # Funci�n recursiva para generar combinaciones
        def generate(index, current):
            if index == len(keys):
                combinations.append(current.copy())
                return
            
            key = keys[index]
            for value in param_ranges[key]:
                current[key] = value
                generate(index + 1, current)
        
        generate(0, {})
        return combinations
    
    def _calculate_robustness(self, window_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Calcula m�tricas de robustez a trav�s de las ventanas.
        
        Args:
            window_results (List[Dict[str, Any]]): Resultados por ventana
            
        Returns:
            Dict[str, Any]: M�tricas de robustness
        """
        # Extraer m�tricas por ventana
        metrics = {
            "sharpe": [],
            "total_return": [],
            "drawdown": []
        }
        
        for result in window_results:
            validation = result.get('validation_result', {})
            
            metrics['sharpe'].append(validation.get('risk_metrics', {}).get('sharpe_ratio', 0))
            metrics['total_return'].append(validation.get('summary', {}).get('total_return', 0))
            metrics['drawdown'].append(validation.get('risk_metrics', {}).get('max_drawdown', 0))
        
        # Calcular estad�sticas
        robustness = {}
        
        for key, values in metrics.items():
            if values:
                robustness[f"{key}_mean"] = sum(values) / len(values)
                robustness[f"{key}_std"] = np.std(values)
                robustness[f"{key}_min"] = min(values)
                robustness[f"{key}_max"] = max(values)
                robustness[f"{key}_median"] = sorted(values)[len(values) // 2]
        
        # Calcular consistencia (% de ventanas con resultados positivos)
        if metrics['total_return']:
            robustness['win_rate'] = sum(1 for r in metrics['total_return'] if r > 0) / len(metrics['total_return'])
        
        return robustness


class EnhancedBacktestEngine:
    """
    Motor de backtesting avanzado con simulaci�n realista de mercado,
    incluyendo slippage variable, comisiones, impacto de mercado, 
    ejecuciones parciales y optimizaci�n walk-forward.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa el motor de backtesting avanzado.
        
        Args:
            config (Dict[str, Any]): Configuraci�n del backtest
        """
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Componentes b�sicos
        self.market_data = MarketDataManager(config)
        self.risk_manager = None
        self.decision_engine = None
        self.performance_analyzer = PerformanceAnalyzer()
        
        # Componentes avanzados
        self.slippage_model = SlippageModel(config)
        self.commission_model = CommissionModel(config)
        self.market_impact_model = MarketImpactModel(config)
        self.partial_fill_model = PartialFillModel(config)
        self.walk_forward_optimizer = WalkForwardOptimizer(config)
        
        # Estado de ejecuci�n
        self.running = False
        self.execution_results = []
        
        # Configuraci�n del backtest
        backtest_cfg = config.get('backtest', {})
        self.initial_balance = backtest_cfg.get('initial_balance', 10000)
        self.max_positions = backtest_cfg.get('max_positions', 3)
        self.max_exposure = backtest_cfg.get('max_exposure', 0.8)
        
        # Datos de simulaci�n
        self.trades = []
        self.balance_history = []
        self.open_positions = {}
        self.open_orders = {}
        self.cancellations = []
        
        # Contador para IDs
        self.order_id_counter = 0
        
        from core.risk.ai_risk_analyzer import AIRiskAnalyzer
        from core.risk.repository import RiskRepository
        self.ai_risk_analyzer = AIRiskAnalyzer(config.get('ai_risk', {}))
        self.risk_repository = RiskRepository(config)
        self.logger.info("Enhanced Backtest Engine inicializado")

    async def _preprocess_data_for_ai(self, market_data: dict, account_data: dict = None) -> dict:
        """
        Centralized preprocessing for AI-driven pipeline in enhanced backtest.
        Args:
            market_data (dict): Raw market data
            account_data (dict): Simulated account data
        Returns:
            dict: Preprocessed data for AI
        """
        try:
            preprocessed = {
                'market': market_data,
                'account': account_data or {},
                'timestamp': datetime.now().isoformat()
            }
            return preprocessed
        except Exception as e:
            self.logger.error(f"Error in data preprocessing for AI (enhanced backtest): {e}")
            raise

    async def run_temporal_cross_validation(self, symbol: str, start_date: str, end_date: str, timeframe: str, n_splits: int = 5, **kwargs) -> dict:
        """
        Run temporal cross-validation for enhanced backtesting.
        Splits data into train/test folds and aggregates results.
        """
        try:
            df = await self.market_data.get_historical_data(symbol, start_date, end_date, timeframe)
            fold_size = len(df) // n_splits
            results = []
            for i in range(n_splits):
                fold_start = i * fold_size
                fold_end = (i + 1) * fold_size if i < n_splits - 1 else len(df)
                fold_df = df.iloc[fold_start:fold_end]
                res = await self._run_on_dataframe(fold_df, symbol, timeframe, **kwargs)
                results.append(res)
            aggregated = self._aggregate_cv_results(results)
            return aggregated
        except Exception as e:
            self.logger.error(f"Error in temporal cross-validation (enhanced): {e}")
            return {'error': str(e)}

    async def run_monte_carlo(self, symbol: str, start_date: str, end_date: str, timeframe: str, n_simulations: int = 100, **kwargs) -> dict:
        """
        Run Monte Carlo simulations for enhanced backtesting.
        Randomizes order/slippage/scenario for robustness testing.
        """
        try:
            df = await self.market_data.get_historical_data(symbol, start_date, end_date, timeframe)
            results = []
            for i in range(n_simulations):
                shuffled_df = df.sample(frac=1, replace=False).reset_index(drop=True)
                res = await self._run_on_dataframe(shuffled_df, symbol, timeframe, **kwargs)
                results.append(res)
            aggregated = self._aggregate_cv_results(results)
            return aggregated
        except Exception as e:
            self.logger.error(f"Error in Monte Carlo simulation (enhanced): {e}")
            return {'error': str(e)}

    def _aggregate_cv_results(self, results: list) -> dict:
        """
        Aggregate results from cross-validation or Monte Carlo.
        """
        try:
            n = len(results)
            if n == 0:
                return {}
            summary_keys = ['final_balance', 'total_return', 'win_rate']
            aggregated = {k: np.mean([r.get('summary', {}).get(k, 0) for r in results]) for k in summary_keys}
            return {'aggregated': aggregated, 'folds': results}
        except Exception as e:
            self.logger.error(f"Error aggregating CV/MC results (enhanced): {e}")
            return {'error': str(e)}

    async def _run_on_dataframe(self, df, symbol, timeframe, **kwargs):
        """
        Run the core enhanced backtest loop on a given DataFrame (used for CV/MC folds).
        """
        try:
            account_data = {'balance': self.initial_balance}
            for idx, row in df.iterrows():
                market_data = self._prepare_market_data(row, symbol)
                ai_input = await self._preprocess_data_for_ai(market_data, account_data)
                try:
                    ai_risk_result = await self.ai_risk_analyzer.analyze_risk(ai_input)
                    if self.risk_repository:
                        await self.risk_repository.add_risk_metrics(ai_risk_result)
                except Exception as ai_err:
                    self.logger.error(f"AI risk analyzer failed (enhanced backtest): {ai_err}")
                    ai_risk_result = {'risk_level': 'UNKNOWN', 'error': str(ai_err)}
                # Risk manager and decision engine
                risk_eval = await self.risk_manager.evaluate_market_risk(market_data, ai_risk=ai_risk_result)
                try:
                    decisions = await self.decision_engine.analyze_market(market_data, ai_risk=ai_risk_result)
                except Exception as dec_err:
                    self.logger.error(f"Decision engine failed (enhanced backtest): {dec_err}")
                    decisions = []
                # Simulate trade execution (advanced logic)
                for decision in decisions:
                    if decision.get('action') != 'HOLD':
                        # Implement advanced trade simulation logic: fills, slippage, commission, etc.
                        pass
            # Return mock results for now
            return {'summary': {'final_balance': account_data['balance'], 'total_return': 0, 'win_rate': 0}}
        except Exception as e:
            self.logger.error(f"Error in enhanced backtest loop (fold): {e}")
            return {'summary': {'final_balance': self.initial_balance, 'total_return': 0, 'win_rate': 0}}

    
    async def initialize(self):
        """
        Inicializa los componentes as�ncronos del motor.
        """
        try:
            await self.market_data.initialize()
            
            from core.database.connection import DatabaseConnection
            from core.risk.repository import RiskRepository
            
            db_connection = DatabaseConnection()
            risk_repository = RiskRepository(db_connection)
            
            # Usar el gestor de riesgos avanzado
            self.risk_manager = AdvancedRiskManager(self.config, risk_repository)
            await self.risk_manager.initialize({
                'balance': self.initial_balance,
                'equity': self.initial_balance,
                'positions': []
            })
            
            self.decision_engine = DecisionEngine(self.config)
            
            self.logger.info("Enhanced Backtest Engine componentes inicializados")
        except Exception as e:
            self.logger.error(f"Error inicializando Enhanced Backtest Engine: {e}", exc_info=True)
            raise BacktestError(f"Error inicializando Enhanced Backtest Engine: {e}")
    
    @async_timing_decorator
    @log_exceptions(logger, reraise_as=BacktestError)
    async def run(self,
                symbol: str,
                start_date: str,
                end_date: str,
                timeframe: str,
                progress_callback: Optional[Callable[[float, str], None]] = None,
                **kwargs) -> Dict[str, Any]:
        """
        Ejecuta el backtest con los par�metros especificados.
        
        Args:
            symbol (str): S�mbolo del par de mercado
            start_date (str): Fecha de inicio
            end_date (str): Fecha de fin
            timeframe (str): Intervalo de tiempo
            progress_callback (Optional[Callable]): Funci�n para reportar progreso
            **kwargs: Par�metros adicionales
            
        Returns:
            Dict[str, Any]: Resultados del backtest
        """
        try:
            # Asegurar inicializaci�n
            if not self.decision_engine or not self.market_data:
                await self.initialize()
            
            # Inicializar estado
            self.running = True
            self.trades = []
            self.balance_history = []
            self.execution_results = []
            self.open_positions = {}
            self.open_orders = {}
            self.cancellations = []
            
            current_balance = self.initial_balance
            current_equity = self.initial_balance
            
            self.logger.info(
                f"Iniciando backtest mejorado para {symbol} desde {start_date} hasta {end_date} "
                f"con timeframe {timeframe}"
            )
            
            if progress_callback:
                progress_callback(0.05, "Cargando datos hist�ricos...")
            
            # Configurar modo backtest
            self.market_data.set_backtest_mode(True)
            
            # Obtener datos hist�ricos
            df = await self.market_data.get_historical_data(
                symbol=symbol,
                timeframe=timeframe,
                start_date=start_date,
                end_date=end_date
            )
            
            if isinstance(df, dict):
                df = pd.DataFrame([df])
            
            if df.empty:
                self.logger.error("No se obtuvieron datos hist�ricos")
                if progress_callback:
                    progress_callback(1.0, "Error: No se pudieron obtener datos hist�ricos")
                return self._get_empty_results()
            
            self.logger.info(f"Datos hist�ricos obtenidos: {len(df)} registros")
            
            if progress_callback:
                progress_callback(0.1, "Preparando datos para backtest...")
            
            # Preparar datos
            df = self._prepare_data(df)
            total_bars = len(df)
            processed_bars = 0
            
            # Variables para partial fills
            pending_orders = {}
            order_retry_count = {}
            
            # Iterar sobre cada barra temporal
            for idx, row in df.iterrows():
                if not self.running:
                    break
                
                processed_bars += 1
                if progress_callback:
                    progress = 0.1 + (0.8 * processed_bars / total_bars)
                    progress_callback(progress, f"Procesando datos... {processed_bars}/{total_bars}")
                
                timestamp = idx
                
                # Actualizar precios de posiciones abiertas
                if self.open_positions:
                    for pos_id, position in list(self.open_positions.items()):
                        # Actualizar precio actual
                        position['current_price'] = row['close']
                        
                        # Verificar stops
                        stop_triggered = self._check_position_exit(position, row)
                        if stop_triggered:
                            await self._close_position(pos_id, position, row, 'stop_triggered')
                
                # Procesar �rdenes pendientes (partial fills)
                if pending_orders:
                    for order_id, order in list(pending_orders.items()):
                        # Procesar orden pendiente
                        retry_count = order_retry_count.get(order_id, 0)
                        
                        if retry_count >= self.partial_fill_model.max_attempts:
                            # Cancelar orden tras agotar intentos
                            self.cancellations.append({
                                'order_id': order_id,
                                'timestamp': timestamp,
                                'reason': 'max_retries_reached'
                            })
                            pending_orders.pop(order_id, None)
                            order_retry_count.pop(order_id, None)
                            self.logger.info(f"Orden {order_id} cancelada tras {retry_count} intentos")
                            continue
                        
                        # Intentar ejecutar el resto de la orden
                        remaining_volume = order['volume'] - order['executed_volume']
                        available_volume = row['volume'] * 0.1  # Simulamos 10% disponible
                        
                        executed_volume, exec_price, is_complete = self.partial_fill_model.calculate_fill(
                            remaining_volume, available_volume, row['close']
                        )
                        
                        if executed_volume > 0:
                            # Actualizar orden
                            order['executed_volume'] += executed_volume
                            
                            # Calcular comisi�n
                            commission = self.commission_model.calculate_commission(
                                executed_volume, exec_price, order['side']
                            )
                            
                            # Actualizar balance
                            if order['side'] == 'BUY':
                                current_balance -= (executed_volume * exec_price + commission)
                            else:
                                current_balance += (executed_volume * exec_price - commission)
                            
                            # Crear o actualizar posici�n
                            position_key = f"{symbol}_{order['side']}"
                            
                            if position_key in self.open_positions:
                                position = self.open_positions[position_key]
                                
                                # Actualizar posici�n existente
                                total_volume = position['amount'] + executed_volume
                                avg_price = (position['amount'] * position['entry_price'] + 
                                           executed_volume * exec_price) / total_volume
                                
                                position['amount'] = total_volume
                                position['entry_price'] = avg_price
                                position['cost'] += executed_volume * exec_price + commission
                            else:
                                # Crear nueva posici�n
                                position_id = str(uuid.uuid4())
                                position = {
                                    'id': position_id,
                                    'symbol': symbol,
                                    'side': order['side'],
                                    'amount': executed_volume,
                                    'entry_price': exec_price,
                                    'current_price': exec_price,
                                    'open_time': timestamp,
                                    'cost': executed_volume * exec_price + commission,
                                    'stop_loss': self._calculate_stop_loss(order['side'], exec_price, row),
                                    'take_profit': self._calculate_take_profit(order['side'], exec_price, row)
                                }
                                self.open_positions[position_key] = position
                            
                            self.logger.debug(
                                f"Ejecuci�n parcial {executed_volume} a {exec_price} para orden {order_id}"
                            )
                        
                        if is_complete or order['executed_volume'] >= order['volume'] * 0.99:  # 99% tolerancia
                            # Orden completada
                            pending_orders.pop(order_id, None)
                            order_retry_count.pop(order_id, None)
                        else:
                            # Incrementar contador de reintentos
                            order_retry_count[order_id] = retry_count + 1
                
                # Generar se�ales
                market_data_point = self._prepare_market_data(row, symbol)
                
                # Actualizar risk_manager
                risk_assessment = await self.risk_manager.evaluate_market_risk({
                    'symbol': symbol,
                    'volatility': row.get('volatility', 0.02),
                    'price_change_pct': row.get('price_change_pct', 0),
                    'volume_ratio': row.get('volume') / row.get('avg_volume') if row.get('avg_volume', 0) > 0 else 1.0,
                    'account_balance': current_balance,
                    'account_equity': current_equity
                })
                
                # Detener trading si hay circuit breaker
                if risk_assessment.get('circuit_breaker_active', False):
                    self.logger.warning("Circuit breaker activo - operaciones suspendidas")
                    continue
                
                # ======== SOPHISTICATED STRATEGY INJECTION FOR BACKTESTING ========
                # Apply sophisticated decision logic with full context (matching paper trading)
                
                # Determine analysis level based on market conditions
                force_level = None
                volatility = row.get('volatility', 0.02)
                if volatility > 0.05:  # High volatility
                    force_level = 'ADVANCED'
                elif volatility > 0.03:
                    force_level = 'INTERMEDIATE' 
                
                # Enhanced decision engine call with sophisticated context
                decision = await self.decision_engine.analyze_market(
                    market_data_point,
                    risk_level=risk_assessment.get('risk_level', 'MEDIUM'),
                    # Inject sophisticated analysis parameters
                    news_data=[],  # News data would be historical for backtest date
                    force_level=force_level,
                    backtest_mode=True,  # Indicate this is backtesting
                    historical_timestamp=row.get('timestamp')
                )
                # ================================================================
                
                # ======== SOPHISTICATED DECISION PROCESSING ========
                # Extract sophisticated analysis components from decision
                action = decision.get('action')
                confidence = decision.get('confidence', 0.5)
                
                # Extract sophisticated analysis context (matching paper trading logic)
                technical_analysis = decision.get('analysis', {}).get('technical_signals', {})
                sentiment_analysis = decision.get('analysis', {}).get('hf_signals', {})
                ai_analysis = decision.get('analysis', {}).get('deepseek_signals', {})
                pattern_analysis = decision.get('analysis', {}).get('pattern_analysis', {})
                
                # Use AI-determined strategy and leverage
                strategy = decision.get('strategy', 'unknown')
                leverage = decision.get('leverage', 1)
                
                self.logger.info(f"Sophisticated backtest decision for {symbol}: {action} "
                               f"(confidence: {confidence:.2f}, strategy: {strategy}, leverage: {leverage})")
                # ================================================
                
                if action in ['BUY', 'SELL']:
                    # Validar nueva posici�n
                    validation_result = await self.risk_manager.validate_new_position(
                        symbol=symbol,
                        side=action,
                        price=row['close'],
                        confidence=confidence,
                        volatility=row.get('volatility'),
                        market_data=market_data_point
                    )
                    
                    if validation_result.get('is_valid', False):
                        # Obtener tama�o de posici�n base
                        base_position_size = validation_result.get('position_size', 0)
                        
                        # ======== SOPHISTICATED POSITION SIZING ========
                        # Apply sophisticated position sizing based on AI analysis
                        position_size = await self._apply_sophisticated_position_sizing(
                            base_position_size,
                            confidence,
                            technical_analysis,
                            sentiment_analysis,
                            ai_analysis,
                            pattern_analysis,
                            volatility,
                            strategy
                        )
                        # ============================================
                        
                        if position_size > 0 and self._validate_new_position(
                            position_size * row['close'], current_balance, self.open_positions
                        ):
                            # Simular impacto de mercado
                            market_impact = self.market_impact_model.calculate_impact(
                                position_size,
                                row['volume'],
                                row.get('volatility', 0.02)
                            )
                            
                            # Aplicar slippage e impacto de mercado
                            execution_price = self.slippage_model.calculate_slippage(
                                action,
                                row['close'],
                                position_size,
                                row.get('avg_volume'),
                                row.get('volatility')
                            )
                            
                            # Ajustar por impacto de mercado
                            if action == 'BUY':
                                execution_price *= (1 + market_impact)
                            else:
                                execution_price *= (1 - market_impact)
                            
                            # Simular ejecuci�n parcial
                            executed_volume, exec_price, is_complete = self.partial_fill_model.calculate_fill(
                                position_size, row['volume'] * 0.1, execution_price
                            )
                            
                            if executed_volume > 0:
                                # Calcular comisi�n
                                commission = self.commission_model.calculate_commission(
                                    executed_volume, exec_price, action
                                )
                                
                                # Crear orden
                                order_id = f"order_{self.order_id_counter}"
                                self.order_id_counter += 1
                                
                                order = {
                                    'id': order_id,
                                    'symbol': symbol,
                                    'side': action,
                                    'volume': position_size,
                                    'executed_volume': executed_volume,
                                    'price': exec_price,
                                    'timestamp': timestamp,
                                    'commission': commission,
                                    'market_impact': market_impact,
                                    'slippage': (execution_price - row['close']) / row['close']
                                }
                                
                                # Guardar orden
                                self.open_orders[order_id] = order
                                
                                # Actualizar balance
                                if action == 'BUY':
                                    current_balance -= (executed_volume * exec_price + commission)
                                else:
                                    current_balance += (executed_volume * exec_price - commission)
                                
                                # Crear posici�n
                                if not is_complete:
                                    # Si no se complet�, guardar para procesar despu�s
                                    pending_orders[order_id] = order
                                    order_retry_count[order_id] = 0
                                
                                position_key = f"{symbol}_{action}"
                                
                                if position_key in self.open_positions:
                                    position = self.open_positions[position_key]
                                    
                                    # Actualizar posici�n existente
                                    total_volume = position['amount'] + executed_volume
                                    avg_price = (position['amount'] * position['entry_price'] + 
                                               executed_volume * exec_price) / total_volume
                                    
                                    position['amount'] = total_volume
                                    position['entry_price'] = avg_price
                                    position['cost'] += executed_volume * exec_price + commission
                                else:
                                    # Crear nueva posici�n
                                    position_id = str(uuid.uuid4())
                                    position = {
                                        'id': position_id,
                                        'symbol': symbol,
                                        'side': action,
                                        'amount': executed_volume,
                                        'entry_price': exec_price,
                                        'current_price': exec_price,
                                        'open_time': timestamp,
                                        'cost': executed_volume * exec_price + commission,
                                        'stop_loss': validation_result.get('stop_loss'),
                                        'take_profit': validation_result.get('take_profit')
                                    }
                                    self.open_positions[position_key] = position
                                
                                self.logger.info(
                                    f"Abierta posici�n {position_key} a {exec_price} "
                                    f"tama�o: {executed_volume:.4f}"
                                )
                                self.execution_results.append({
                                    "type": "position_open",
                                    "position": position
                                })
                
                # Calcular equity actual
                current_equity = current_balance
                for pos in self.open_positions.values():
                    if pos['side'] == 'BUY':
                        current_equity += pos['amount'] * (row['close'] - pos['entry_price'])
                    else:
                        current_equity += pos['amount'] * (pos['entry_price'] - row['close'])
                
                # Registrar balance e equity
                self.balance_history.append({
                    'timestamp': timestamp,
                    'balance': current_balance,
                    'equity': current_equity
                })
            
            # Cerrar posiciones abiertas al final
            if progress_callback:
                progress_callback(0.95, "Cerrando posiciones abiertas...")
            
            if not df.empty:
                final_row = df.iloc[-1]
                for pos_id, position in list(self.open_positions.items()):
                    await self._close_position(pos_id, position, final_row, 'end_of_backtest')
            
            # Calcular m�tricas
            if progress_callback:
                progress_callback(0.98, "Calculando m�tricas finales...")
            
            # Creamos una historia de balance que incluya el equity
            equity_history = [
                {
                    'timestamp': item['timestamp'],
                    'balance': item['equity']  # Usamos equity para c�lculos
                }
                for item in self.balance_history
            ]
            
            # An�lisis de rendimiento
            performance_results = await self.performance_analyzer.analyze(
                self.trades,
                equity_history,  # Usamos equity para an�lisis realista
                self.initial_balance,
                current_equity
            )
            
            self.logger.info("Backtest mejorado completado exitosamente.")
            if progress_callback:
                progress_callback(1.0, "Backtest completado.")
            
            return performance_results
            
        except Exception as e:
            self.logger.error(f"Error durante el backtest mejorado: {e}", exc_info=True)
            if progress_callback:
                progress_callback(1.0, f"Error: {str(e)}")
            return self._get_empty_results()
        finally:
            self.running = False
    
    @async_timing_decorator
    @log_exceptions(logger, reraise_as=BacktestError)
    async def run_walk_forward_optimization(self,
                                         symbol: str,
                                         start_date: str,
                                         end_date: str,
                                         timeframe: str,
                                         base_params: Dict[str, Any],
                                         param_ranges: Dict[str, List],
                                         progress_callback: Optional[Callable[[float, str], None]] = None) -> Dict[str, Any]:
        """
        Ejecuta optimizaci�n walk-forward para probar robustez de estrategias.
        
        Args:
            symbol (str): S�mbolo del par de mercado
            start_date (str): Fecha de inicio
            end_date (str): Fecha de fin
            timeframe (str): Intervalo de tiempo
            base_params (Dict[str, Any]): Par�metros base
            param_ranges (Dict[str, List]): Rangos de par�metros a optimizar
            progress_callback (Optional[Callable]): Funci�n para reportar progreso
            
        Returns:
            Dict[str, Any]: Resultados de la optimizaci�n
        """
        try:
            # Actualizar config del optimizador con los rangos de par�metros
            self.walk_forward_optimizer.param_ranges = param_ranges
            
            # Definir funci�n de backtest
            async def backtest_func(symbol, timeframe, start_date, end_date, **params):
                return await self.run(symbol, start_date, end_date, timeframe, None, **params)
            
            # Ejecutar optimizaci�n
            if progress_callback:
                progress_callback(0.1, "Iniciando optimizaci�n walk-forward...")
            
            optimization_results = await self.walk_forward_optimizer.optimize(
                backtest_func,
                symbol,
                timeframe,
                start_date,
                end_date,
                base_params
            )
            
            # Ejecutar backtest final con los par�metros �ptimos
            if progress_callback:
                progress_callback(0.9, "Ejecutando backtest final con par�metros �ptimos...")
            
            final_params = {**base_params, **optimization_results['final_optimal_params']}
            
            final_result = await self.run(
                symbol,
                start_date,
                end_date,
                timeframe,
                None,
                **final_params
            )
            
            # A�adir resultados finales
            optimization_results['final_backtest'] = final_result
            
            if progress_callback:
                progress_callback(1.0, "Optimizaci�n walk-forward completada.")
            
            return optimization_results
            
        except Exception as e:
            self.logger.error(f"Error durante optimizaci�n walk-forward: {e}", exc_info=True)
            if progress_callback:
                progress_callback(1.0, f"Error: {str(e)}")
            return {
                "error": str(e),
                "window_results": [],
                "robustness_metrics": {},
                "final_optimal_params": {}
            }
    
    async def _close_position(self, 
                           position_id: str, 
                           position: Dict[str, Any], 
                           row: pd.Series,
                           reason: str) -> Dict[str, Any]:
        """
        Cierra una posici�n existente y calcula P&L.
        
        Args:
            position_id (str): ID de la posici�n
            position (Dict[str, Any]): Datos de la posici�n
            row (pd.Series): Datos de la barra actual
            reason (str): Raz�n del cierre
            
        Returns:
            Dict[str, Any]: Detalles del cierre
        """
        try:
            # Aplicar slippage en el cierre
            if position['side'] == 'BUY':
                close_price = self.slippage_model.calculate_slippage(
                    'SELL',
                    row['close'],
                    position['amount'],
                    row.get('avg_volume'),
                    row.get('volatility')
                )
                profit_loss = (close_price - position['entry_price']) * position['amount']
            else:  # SELL
                close_price = self.slippage_model.calculate_slippage(
                    'BUY',
                    row['close'],
                    position['amount'],
                    row.get('avg_volume'),
                    row.get('volatility')
                )
                profit_loss = (position['entry_price'] - close_price) * position['amount']
            
            # Calcular comisi�n
            commission = self.commission_model.calculate_commission(
                position['amount'], close_price, 'SELL' if position['side'] == 'BUY' else 'BUY'
            )
            
            # Aplicar comisi�n al P&L
            profit_loss -= commission
            
            # Crear registro de trade
            trade = {
                'position_id': position['id'],
                'symbol': position['symbol'],
                'side': position['side'],
                'open_time': position['open_time'],
                'open_price': position['entry_price'],
                'close_time': row.name,
                'close_price': close_price,
                'amount': position['amount'],
                'profit_loss': profit_loss,
                'return_pct': (profit_loss / position['cost']) * 100 if position['cost'] > 0 else 0,
                'commission': commission,
                'close_reason': reason
            }
            
            # A�adir a los trades cerrados
            self.trades.append(trade)
            
            # Eliminar de posiciones abiertas
            self.open_positions.pop(position_id, None)
            
            # Actualizar balance en la simulaci�n
            # Nota: El balance ya se actualiza en el m�todo 'run'
            
            self.logger.info(
                f"Cerrada posici�n {position_id} a {close_price} "
                f"Profit/Loss: {profit_loss:.4f} ({trade['return_pct']:.2f}%)"
            )
            self.execution_results.append({
                "type": "position_close",
                "trade": trade
            })
            
            return trade
        except Exception as e:
            self.logger.error(f"Error cerrando posici�n {position_id}: {e}")
            # Manejo de error b�sico para asegurar que la posici�n se cierre
            trade = {
                'position_id': position['id'],
                'symbol': position['symbol'],
                'side': position['side'],
                'open_time': position['open_time'],
                'open_price': position['entry_price'],
                'close_time': row.name,
                'close_price': row['close'],
                'amount': position['amount'],
                'profit_loss': 0,
                'return_pct': 0,
                'commission': 0,
                'close_reason': f"error:{str(e)}"
            }
            
            self.trades.append(trade)
            self.open_positions.pop(position_id, None)
            return trade
    
    def _check_position_exit(self, position: Dict[str, Any], current_bar: pd.Series) -> bool:
        """
        Verifica condiciones de stop_loss / take_profit.
        
        Args:
            position (Dict[str, Any]): Datos de la posici�n
            current_bar (pd.Series): Datos de la barra actual
            
        Returns:
            bool: True si se debe cerrar la posici�n
        """
        if position['side'] == 'BUY':
            stop_hit = (current_bar['low'] <= position.get('stop_loss', 0))
            take_profit_hit = (current_bar['high'] >= position.get('take_profit', float('inf')))
        else:  # SELL
            stop_hit = (current_bar['high'] >= position.get('stop_loss', float('inf')))
            take_profit_hit = (current_bar['low'] <= position.get('take_profit', 0))
        
        return stop_hit or take_profit_hit
    
    def _calculate_stop_loss(self, side: str, price: float, bar: pd.Series) -> float:
        """
        Calcula el precio de stop loss.
        
        Args:
            side (str): Direcci�n de la posici�n ('BUY' o 'SELL')
            price (float): Precio de entrada
            bar (pd.Series): Datos de la barra actual
            
        Returns:
            float: Precio de stop loss
        """
        atr_val = self._calculate_atr(bar)
        
        if side == 'BUY':
            stop_loss = price - (2 * atr_val)
        else:  # SELL
            stop_loss = price + (2 * atr_val)
        
        return stop_loss
    
    def _calculate_take_profit(self, side: str, price: float, bar: pd.Series) -> float:
        """
        Calcula el precio de take profit.
        
        Args:
            side (str): Direcci�n de la posici�n ('BUY' o 'SELL')
            price (float): Precio de entrada
            bar (pd.Series): Datos de la barra actual
            
        Returns:
            float: Precio de take profit
        """
        atr_val = self._calculate_atr(bar)
        
        if side == 'BUY':
            take_profit = price + (3 * atr_val)
        else:  # SELL
            take_profit = price - (3 * atr_val)
        
        return take_profit
    
    def _calculate_atr(self, bar: pd.Series, window: int = 14) -> float:
        """
        Calcula o recupera el ATR.
        
        Args:
            bar (pd.Series): Datos de la barra actual
            window (int): Ventana para el c�lculo
            
        Returns:
            float: Valor de ATR
        """
        try:
            return bar.get('atr', bar['close'] * 0.02)
        except Exception as e:
            self.logger.error(f"Error calculando ATR: {e}")
            return bar['close'] * 0.02
    
    def _validate_new_position(self, position_value: float, current_balance: float, open_positions: Dict[str, Any]) -> bool:
        """
        Valida si se puede abrir una nueva posici�n.
        
        Args:
            position_value (float): Valor de la posici�n a abrir
            current_balance (float): Balance actual
            open_positions (Dict[str, Any]): Posiciones abiertas
            
        Returns:
            bool: True si se puede abrir la posici�n
        """
        if position_value > current_balance:
            return False
        
        if len(open_positions) >= self.max_positions:
            return False
        
        total_exposure = sum(pos.get('cost', 0) for pos in open_positions.values())
        if (total_exposure + position_value) / current_balance > self.max_exposure:
            return False
        
        return True
    
    def _prepare_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Prepara los datos para el backtest.
        
        Args:
            df (pd.DataFrame): DataFrame con datos de mercado
            
        Returns:
            pd.DataFrame: Datos preparados
        """
        try:
            # Verificar indicadores requeridos
            required = ['rsi', 'macd', 'macd_signal', 'macd_diff', 'volatility', 'avg_volume']
            missing = [r for r in required if r not in df.columns]
            
            if missing:
                self.logger.warning(f"Faltan indicadores en los datos: {missing}")
            
            # A�adir indicadores faltantes b�sicos si es necesario
            if 'volatility' not in df.columns:
                df['volatility'] = df['close'].pct_change().rolling(window=20).std()
            
            if 'avg_volume' not in df.columns:
                df['avg_volume'] = df['volume'].rolling(window=20).mean()
            
            # Calcular variaci�n porcentual de precio
            df['price_change_pct'] = df['close'].pct_change()
            
            # Filtrar valores nulos
            df = df.dropna(subset=['volatility', 'avg_volume', 'price_change_pct'])
            
            return df
        except Exception as e:
            self.logger.error(f"Error preparando datos: {e}")
            return pd.DataFrame()
    
    def _prepare_market_data(self, row: pd.Series, symbol: str) -> Dict[str, Any]:
        """
        Convierte una fila en un diccionario de datos de mercado.
        
        Args:
            row (pd.Series): Fila del DataFrame
            symbol (str): S�mbolo del activo
            
        Returns:
            Dict[str, Any]: Datos de mercado
        """
        return {
            'symbol': symbol,
            'timestamp': row.name,
            'open': row['open'],
            'high': row['high'],
            'low': row['low'],
            'close': row['close'],
            'volume': row['volume'],
            'atr': row.get('atr'),
            'avg_volume': row.get('avg_volume'),
            'sma_20': row.get('sma_20'),
            'sma_50': row.get('sma_50'),
            'rsi': row.get('rsi'),
            'macd': row.get('macd'),
            'macd_signal': row.get('macd_signal'),
            'macd_diff': row.get('macd_diff'),
            'volatility': row.get('volatility'),
            'price_change_pct': row.get('price_change_pct', 0),
            'signal_strength': row.get('rsi', 0)
        }
    
    def _get_empty_results(self) -> Dict[str, Any]:
        """
        Retorna resultados vac�os en caso de error.
        
        Returns:
            Dict[str, Any]: Resultados vac�os
        """
        return {
            'summary': {
                'initial_balance': self.initial_balance,
                'final_balance': self.initial_balance,
                'total_return': 0,
                'total_trades': 0,
                'winning_trades': 0,
                'losing_trades': 0,
                'win_rate': 0
            },
            'trade_metrics': {
                'total_trades': 0,
                'winning_trades': 0,
                'losing_trades': 0,
                'win_rate': 0,
                'avg_profit': 0,
                'avg_loss': 0,
                'profit_factor': 0,
                'total_profit': 0
            },
            'risk_metrics': {
                'sharpe_ratio': 0,
                'sortino_ratio': 0,
                'max_drawdown': 0,
                'volatility': 0,
                'value_at_risk': 0,
                'calmar_ratio': 0
            },
            'trades': [],
            'equity_curve': [
                {
                    'timestamp': datetime.now(timezone.utc).isoformat(),
                    'balance': self.initial_balance
                }
            ]
        }
    
    async def cleanup(self):
        """Limpia los recursos del engine."""
        try:
            if self.market_data:
                await self.market_data.cleanup()
            if self.decision_engine:
                await self.decision_engine.cleanup()
            if self.risk_manager:
                await self.risk_manager.cleanup()
            
            self.logger.info("Enhanced Backtest Engine limpiado correctamente.")
        except Exception as e:
            self.logger.error(f"Error durante cleanup del Enhanced Backtest Engine: {e}")
    
    async def __aenter__(self):
        await self.initialize()
        return self
    
    async def _apply_sophisticated_position_sizing(self,
                                                 base_position_size: float,
                                                 confidence: float,
                                                 technical_analysis: Dict[str, Any],
                                                 sentiment_analysis: Dict[str, Any],
                                                 ai_analysis: Dict[str, Any], 
                                                 pattern_analysis: Dict[str, Any],
                                                 volatility: float,
                                                 strategy: str) -> float:
        """
        Apply sophisticated position sizing based on AI analysis and market conditions.
        This mirrors the sophisticated analysis from paper trading but adapted for backtesting.
        
        Args:
            base_position_size: Base position size from risk manager
            confidence: AI confidence level (0-1)
            technical_analysis: Technical analysis results
            sentiment_analysis: Sentiment analysis results
            ai_analysis: DeepSeek R1 AI analysis results
            pattern_analysis: Pattern recognition results
            volatility: Market volatility
            strategy: Strategy name
            
        Returns:
            Enhanced position size based on sophisticated analysis
        """
        try:
            enhanced_size = base_position_size
            
            # 1. Confidence-Based Sizing (same as paper trading logic)
            if confidence > 0.8:  # High confidence
                enhanced_size *= 1.2  # Increase by 20%
                self.logger.info(f"Backtest: High confidence ({confidence:.2f}), increasing position by 20%")
            elif confidence < 0.3:  # Low confidence
                enhanced_size *= 0.5  # Reduce by 50%
                self.logger.info(f"Backtest: Low confidence ({confidence:.2f}), reducing position by 50%")
            
            # 2. Volatility Adjustment
            if volatility > 0.05:  # High volatility
                enhanced_size *= 0.8  # Reduce in volatile conditions
                self.logger.info(f"Backtest: High volatility ({volatility:.3f}), reducing position by 20%")
            elif volatility < 0.01:  # Low volatility
                enhanced_size *= 1.1  # Slightly increase in stable conditions
                
            # 3. Technical Analysis Integration
            if technical_analysis:
                trend_strength = technical_analysis.get('trend_strength', 0.5)
                support_strength = technical_analysis.get('support_strength', 0.5)
                
                if trend_strength > 0.7:  # Strong trend
                    enhanced_size *= 1.15  # Increase for strong trends
                    self.logger.info(f"Backtest: Strong trend detected ({trend_strength:.2f})")
                    
                if support_strength > 0.8:  # Strong support/resistance
                    enhanced_size *= 1.1  # Slightly increase for strong levels
            
            # 4. Sentiment Analysis Integration  
            if sentiment_analysis:
                sentiment_score = sentiment_analysis.get('compound_score', 0)
                if abs(sentiment_score) > 0.7:  # Strong sentiment
                    enhanced_size *= 1.1  # Increase for strong sentiment alignment
                    self.logger.info(f"Backtest: Strong sentiment ({sentiment_score:.2f})")
            
            # 5. AI Analysis Integration (DeepSeek R1)
            if ai_analysis:
                ai_confidence = ai_analysis.get('confidence', 0.5) 
                ai_risk_score = ai_analysis.get('risk_score', 0.5)
                
                if ai_confidence > 0.9:  # Very high AI confidence
                    enhanced_size = min(enhanced_size * 1.3, base_position_size * 2.0)
                    self.logger.info(f"Backtest: Very high AI confidence ({ai_confidence:.2f})")
                    
                if ai_risk_score > 0.7:  # High AI-detected risk
                    enhanced_size *= 0.7  # Reduce for high risk
                    self.logger.info(f"Backtest: High AI risk detected ({ai_risk_score:.2f})")
            
            # 6. Pattern Analysis Integration
            if pattern_analysis:
                patterns = pattern_analysis.get('patterns', [])
                for pattern in patterns:
                    if pattern.get('reliability', 0) > 0.8:
                        enhanced_size *= 1.15  # Increase for reliable patterns
                        self.logger.info(f"Backtest: High reliability pattern: {pattern.get('name', 'Unknown')}")
                        break
            
            # 7. Strategy-Specific Adjustments
            if strategy in ['momentum', 'breakout']:
                enhanced_size *= 1.05  # Slightly more aggressive for momentum strategies
            elif strategy in ['mean_reversion', 'range_trading']:
                enhanced_size *= 0.95  # Slightly more conservative for mean reversion
                
            # Ensure position size stays within reasonable bounds
            enhanced_size = max(enhanced_size, base_position_size * 0.1)  # Minimum 10%
            enhanced_size = min(enhanced_size, base_position_size * 3.0)  # Maximum 300%
            
            # Log the enhancement
            size_change = ((enhanced_size - base_position_size) / base_position_size) * 100
            self.logger.info(f"Backtest sophisticated sizing: {base_position_size:.6f} -> {enhanced_size:.6f} "
                           f"({size_change:+.1f}%) [strategy: {strategy}]")
            
            return enhanced_size
            
        except Exception as e:
            self.logger.error(f"Error in sophisticated position sizing: {str(e)}")
            return base_position_size  # Fallback to base size on error
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.cleanup()