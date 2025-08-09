# core/risk/calculations.py

"""
Módulo core.risk.calculations: Funciones para cálculos de riesgo financiero.
"""

import logging
import numpy as np
import pandas as pd
from typing import Dict, Any, List, Optional, Union
from datetime import datetime, timezone
from core.risk.models import RiskMetrics
from core.risk.exceptions import RiskCalculationError

logger = logging.getLogger(__name__)


def calculate_sharpe_ratio(returns: Union[List[float], pd.Series], 
                         risk_free_rate: float = 0.02, 
                         trading_days: int = 252) -> float:
    """
    Calcula el ratio de Sharpe para una serie de retornos.

    Args:
        returns (Union[List[float], pd.Series]): Lista o Series de retornos diarios
        risk_free_rate (float, optional): Tasa libre de riesgo anual. Default: 0.02 (2%)
        trading_days (int, optional): Número de días de trading por año. Default: 252

    Returns:
        float: Ratio de Sharpe anualizado
    """
    try:
        if isinstance(returns, list):
            returns = pd.Series(returns)
        
        if returns.empty:
            return 0.0
        
        # Convertir tasa anual a diaria
        daily_risk_free = (1 + risk_free_rate) ** (1 / trading_days) - 1
        
        # Calcular exceso de retorno
        excess_returns = returns - daily_risk_free
        
        # Calcular ratio
        if excess_returns.std() == 0:
            return 0.0
        
        sharpe = excess_returns.mean() / excess_returns.std() * np.sqrt(trading_days)
        return sharpe
    except Exception as e:
        logger.error(f"Error calculando Sharpe Ratio: {e}")
        raise RiskCalculationError(f"Error calculando Sharpe Ratio: {e}") from e


def calculate_sortino_ratio(returns: Union[List[float], pd.Series], 
                         risk_free_rate: float = 0.02, 
                         trading_days: int = 252) -> float:
    """
    Calcula el ratio de Sortino para una serie de retornos.

    Args:
        returns (Union[List[float], pd.Series]): Lista o Series de retornos diarios
        risk_free_rate (float, optional): Tasa libre de riesgo anual. Default: 0.02 (2%)
        trading_days (int, optional): Número de días de trading por año. Default: 252

    Returns:
        float: Ratio de Sortino anualizado
    """
    try:
        if isinstance(returns, list):
            returns = pd.Series(returns)
        
        if returns.empty:
            return 0.0
        
        # Convertir tasa anual a diaria
        daily_risk_free = (1 + risk_free_rate) ** (1 / trading_days) - 1
        
        # Calcular exceso de retorno
        excess_returns = returns - daily_risk_free
        
        # Calcular desviación downside
        negative_returns = excess_returns[excess_returns < 0]
        if len(negative_returns) == 0 or negative_returns.std() == 0:
            return 0.0
        
        downside_deviation = negative_returns.std()
        
        # Calcular ratio
        sortino = excess_returns.mean() / downside_deviation * np.sqrt(trading_days)
        return sortino
    except Exception as e:
        logger.error(f"Error calculando Sortino Ratio: {e}")
        raise RiskCalculationError(f"Error calculando Sortino Ratio: {e}") from e


def calculate_drawdown(returns: Union[List[float], pd.Series]) -> float:
    """
    Calcula el máximo drawdown para una serie de retornos.

    Args:
        returns (Union[List[float], pd.Series]): Lista o Series de retornos diarios

    Returns:
        float: Máximo drawdown como porcentaje (0.0-1.0)
    """
    try:
        if isinstance(returns, list):
            returns = pd.Series(returns)
        
        if returns.empty:
            return 0.0
        
        # Calcular valor acumulado
        cumulative_return = (1 + returns).cumprod()
        
        # Calcular máximo previo
        running_max = cumulative_return.expanding().max()
        
        # Calcular drawdown
        drawdown = (cumulative_return / running_max - 1)
        
        # Obtener el drawdown máximo (valor absoluto)
        max_drawdown = abs(drawdown.min())
        
        return max_drawdown
    except Exception as e:
        logger.error(f"Error calculando drawdown: {e}")
        raise RiskCalculationError(f"Error calculando drawdown: {e}") from e


def calculate_value_at_risk(returns: Union[List[float], pd.Series], 
                         confidence: float = 0.95, 
                         window: int = 100) -> float:
    """
    Calcula el Value at Risk (VaR) histórico.

    Args:
        returns (Union[List[float], pd.Series]): Lista o Series de retornos diarios
        confidence (float, optional): Nivel de confianza (0.0-1.0). Default: 0.95 (95%)
        window (int, optional): Tamaño de la ventana para VaR. Default: 100

    Returns:
        float: Value at Risk como porcentaje positivo
    """
    try:
        if isinstance(returns, list):
            returns = pd.Series(returns)
        
        if returns.empty or len(returns) < 10:
            return 0.0
        
        # Limitar a la ventana especificada
        if len(returns) > window:
            returns = returns.iloc[-window:]
        
        # Calcular el percentil correspondiente (ej. 5% para 95% confianza)
        percentile = 1 - confidence
        var = abs(np.percentile(returns, percentile * 100))
        
        return var
    except Exception as e:
        logger.error(f"Error calculando VaR: {e}")
        raise RiskCalculationError(f"Error calculando VaR: {e}") from e


def calculate_calmar_ratio(returns: Union[List[float], pd.Series], 
                         window_years: float = 3.0, 
                         trading_days: int = 252) -> float:
    """
    Calcula el ratio de Calmar (retorno anualizado / max drawdown).

    Args:
        returns (Union[List[float], pd.Series]): Lista o Series de retornos diarios
        window_years (float, optional): Ventana de años para el cálculo. Default: 3.0
        trading_days (int, optional): Número de días de trading por año. Default: 252

    Returns:
        float: Ratio de Calmar
    """
    try:
        if isinstance(returns, list):
            returns = pd.Series(returns)
        
        if returns.empty:
            return 0.0
        
        # Limitar a la ventana especificada
        window_days = int(window_years * trading_days)
        if len(returns) > window_days:
            returns = returns.iloc[-window_days:]
        
        # Calcular retorno anualizado
        annualized_return = (1 + returns.mean()) ** trading_days - 1
        
        # Calcular max drawdown
        max_dd = calculate_drawdown(returns)
        
        # Evitar división por cero
        if max_dd == 0:
            return 0.0
        
        calmar = annualized_return / max_dd
        return calmar
    except Exception as e:
        logger.error(f"Error calculando Calmar Ratio: {e}")
        raise RiskCalculationError(f"Error calculando Calmar Ratio: {e}") from e


def calculate_volatility(returns: Union[List[float], pd.Series], 
                       annualize: bool = True, 
                       trading_days: int = 252) -> float:
    """
    Calcula la volatilidad (desviación estándar) de una serie de retornos.

    Args:
        returns (Union[List[float], pd.Series]): Lista o Series de retornos diarios
        annualize (bool, optional): Si se debe anualizar el resultado. Default: True
        trading_days (int, optional): Número de días de trading por año. Default: 252

    Returns:
        float: Volatilidad (anualizada si annualize=True)
    """
    try:
        if isinstance(returns, list):
            returns = pd.Series(returns)
        
        if returns.empty:
            return 0.0
        
        # Calcular desviación estándar
        volatility = returns.std()
        
        # Anualizar si es necesario
        if annualize:
            volatility = volatility * np.sqrt(trading_days)
        
        return volatility
    except Exception as e:
        logger.error(f"Error calculando volatilidad: {e}")
        raise RiskCalculationError(f"Error calculando volatilidad: {e}") from e


def calculate_max_loss(returns: Union[List[float], pd.Series]) -> float:
    """
    Calcula la mayor pérdida en una serie de retornos.

    Args:
        returns (Union[List[float], pd.Series]): Lista o Series de retornos diarios

    Returns:
        float: Máxima pérdida como porcentaje positivo
    """
    try:
        if isinstance(returns, list):
            returns = pd.Series(returns)
        
        if returns.empty:
            return 0.0
        
        # Obtener la mayor pérdida (valor absoluto)
        max_loss = abs(min(0, returns.min()))
        
        return max_loss
    except Exception as e:
        logger.error(f"Error calculando máxima pérdida: {e}")
        raise RiskCalculationError(f"Error calculando máxima pérdida: {e}") from e


def calculate_winning_days(returns: Union[List[float], pd.Series]) -> float:
    """
    Calcula el porcentaje de días con retorno positivo.

    Args:
        returns (Union[List[float], pd.Series]): Lista o Series de retornos diarios

    Returns:
        float: Porcentaje de días ganadores (0.0-1.0)
    """
    try:
        if isinstance(returns, list):
            returns = pd.Series(returns)
        
        if returns.empty:
            return 0.0
        
        # Contar días con retorno positivo
        winning_days = (returns > 0).sum()
        
        # Calcular porcentaje
        win_rate = winning_days / len(returns)
        
        return win_rate
    except Exception as e:
        logger.error(f"Error calculando días ganadores: {e}")
        raise RiskCalculationError(f"Error calculando días ganadores: {e}") from e


def calculate_profit_factor(returns: Union[List[float], pd.Series]) -> float:
    """
    Calcula el factor de ganancia (sum(profit) / sum(losses)).

    Args:
        returns (Union[List[float], pd.Series]): Lista o Series de retornos diarios

    Returns:
        float: Factor de ganancia
    """
    try:
        if isinstance(returns, list):
            returns = pd.Series(returns)
        
        if returns.empty:
            return 0.0
        
        # Separar ganancias y pérdidas
        gains = returns[returns > 0].sum()
        losses = abs(returns[returns < 0].sum())
        
        # Evitar división por cero
        if losses == 0:
            return float('inf') if gains > 0 else 0.0
        
        # Calcular factor
        profit_factor = gains / losses
        
        return profit_factor
    except Exception as e:
        logger.error(f"Error calculando factor de ganancia: {e}")
        raise RiskCalculationError(f"Error calculando factor de ganancia: {e}") from e


def calculate_expected_shortfall(returns: Union[List[float], pd.Series], 
                              confidence: float = 0.95) -> float:
    """
    Calcula el Expected Shortfall (Conditional VaR).

    Args:
        returns (Union[List[float], pd.Series]): Lista o Series de retornos diarios
        confidence (float, optional): Nivel de confianza (0.0-1.0). Default: 0.95 (95%)

    Returns:
        float: Expected Shortfall como porcentaje positivo
    """
    try:
        if isinstance(returns, list):
            returns = pd.Series(returns)
        
        if returns.empty or len(returns) < 10:
            return 0.0
        
        # Calcular VaR
        var = calculate_value_at_risk(returns, confidence)
        
        # Seleccionar retornos peores que VaR
        worst_returns = returns[returns <= -var]
        
        # Si no hay retornos peores que VaR, devolver VaR
        if len(worst_returns) == 0:
            return var
        
        # Calcular promedio de peores retornos
        expected_shortfall = abs(worst_returns.mean())
        
        return expected_shortfall
    except Exception as e:
        logger.error(f"Error calculando Expected Shortfall: {e}")
        raise RiskCalculationError(f"Error calculando Expected Shortfall: {e}") from e


def calculate_volatility_adjusted_position_size(account_balance: float, 
                                            volatility: float,
                                            risk_per_trade: float = 0.02,
                                            volatility_reference: float = 0.02) -> float:
    """
    Calcula el tamaño de posición ajustado por volatilidad.

    Args:
        account_balance (float): Balance de la cuenta
        volatility (float): Volatilidad del activo
        risk_per_trade (float, optional): Riesgo por operación. Default: 0.02 (2%)
        volatility_reference (float, optional): Volatilidad de referencia. Default: 0.02 (2%)

    Returns:
        float: Tamaño de posición ajustado en moneda base
    """
    try:
        if volatility <= 0:
            return 0.0
        
        # Calcular factor de ajuste
        volatility_factor = volatility_reference / volatility
        
        # Calcular riesgo monetario base
        base_risk = account_balance * risk_per_trade
        
        # Ajustar por volatilidad
        position_size = base_risk * volatility_factor
        
        return position_size
    except Exception as e:
        logger.error(f"Error calculando tamaño de posición ajustado por volatilidad: {e}")
        raise RiskCalculationError(f"Error calculando tamaño de posición ajustado por volatilidad: {e}") from e


def calculate_position_size_atr(account_balance: float, 
                             atr: float,
                             price: float,
                             risk_per_trade: float = 0.02,
                             atr_multiplier: float = 2.0) -> float:
    """
    Calcula el tamaño de posición basado en ATR.

    Args:
        account_balance (float): Balance de la cuenta
        atr (float): ATR (Average True Range) del activo
        price (float): Precio actual del activo
        risk_per_trade (float, optional): Riesgo por operación. Default: 0.02 (2%)
        atr_multiplier (float, optional): Multiplicador de ATR. Default: 2.0

    Returns:
        float: Tamaño de posición en unidades del activo
    """
    try:
        if atr <= 0 or price <= 0:
            return 0.0
        
        # Calcular riesgo monetario
        risk_amount = account_balance * risk_per_trade
        
        # Calcular distancia al stop loss
        stop_distance = atr * atr_multiplier
        
        # Calcular tamaño de posición
        position_size_units = risk_amount / stop_distance
        
        return position_size_units
    except Exception as e:
        logger.error(f"Error calculando tamaño de posición con ATR: {e}")
        raise RiskCalculationError(f"Error calculando tamaño de posición con ATR: {e}") from e


def calculate_beta(returns: Union[List[float], pd.Series], 
                market_returns: Union[List[float], pd.Series]) -> float:
    """
    Calcula el beta (sensibilidad al mercado) de una serie de retornos.

    Args:
        returns (Union[List[float], pd.Series]): Lista o Series de retornos del activo
        market_returns (Union[List[float], pd.Series]): Lista o Series de retornos del mercado

    Returns:
        float: Beta del activo
    """
    try:
        if isinstance(returns, list):
            returns = pd.Series(returns)
        
        if isinstance(market_returns, list):
            market_returns = pd.Series(market_returns)
        
        if returns.empty or market_returns.empty:
            return 0.0
        
        # Asegurar que ambas series tengan el mismo índice y longitud
        if len(returns) != len(market_returns):
            min_len = min(len(returns), len(market_returns))
            returns = returns.iloc[-min_len:]
            market_returns = market_returns.iloc[-min_len:]
        
        # Calcular covarianza y varianza
        covariance = returns.cov(market_returns)
        variance = market_returns.var()
        
        # Evitar división por cero
        if variance == 0:
            return 0.0
        
        # Calcular beta
        beta = covariance / variance
        
        return beta
    except Exception as e:
        logger.error(f"Error calculando beta: {e}")
        raise RiskCalculationError(f"Error calculando beta: {e}") from e


def calculate_correlation_matrix(returns_dict: Dict[str, Union[List[float], pd.Series]]) -> pd.DataFrame:
    """
    Calcula la matriz de correlación entre múltiples activos.

    Args:
        returns_dict (Dict[str, Union[List[float], pd.Series]]): Diccionario con retornos por activo

    Returns:
        pd.DataFrame: Matriz de correlación
    """
    try:
        # Convertir listas a Series si es necesario
        for symbol, rets in returns_dict.items():
            if isinstance(rets, list):
                returns_dict[symbol] = pd.Series(rets)
        
        # Crear DataFrame con todos los retornos
        df = pd.DataFrame(returns_dict)
        
        # Calcular matriz de correlación
        correlation_matrix = df.corr()
        
        return correlation_matrix
    except Exception as e:
        logger.error(f"Error calculando matriz de correlación: {e}")
        raise RiskCalculationError(f"Error calculando matriz de correlación: {e}") from e


def calculate_portfolio_var(positions: List[Dict[str, Any]], 
                         returns_dict: Dict[str, pd.Series], 
                         confidence: float = 0.95,
                         lookback_days: int = 100) -> float:
    """
    Calcula el Value at Risk (VaR) de un portfolio.

    Args:
        positions (List[Dict[str, Any]]): Lista con posiciones actuales (dict con 'symbol' y 'value')
        returns_dict (Dict[str, pd.Series]): Diccionario con histórico de retornos por símbolo
        confidence (float, optional): Nivel de confianza. Default: 0.95 (95%)
        lookback_days (int, optional): Días para el cálculo. Default: 100

    Returns:
        float: VaR del portfolio como valor monetario positivo
    """
    try:
        if not positions:
            return 0.0
        
        # Extraer símbolos y valores
        portfolio_value = sum(position.get('value', 0) for position in positions)
        
        if portfolio_value == 0:
            return 0.0
        
        # Calcular pesos
        weights = {
            position.get('symbol'): position.get('value', 0) / portfolio_value
            for position in positions
        }
        
        # Filtrar retornos disponibles
        available_symbols = set(weights.keys()).intersection(set(returns_dict.keys()))
        
        if not available_symbols:
            return 0.0
        
        # Ajustar pesos para símbolos disponibles
        weights_sum = sum(weights[s] for s in available_symbols)
        if weights_sum > 0:
            weights = {s: weights[s] / weights_sum for s in available_symbols}
        
        # Preparar DataFrame para simulación histórica
        df = pd.DataFrame({s: returns_dict[s].iloc[-lookback_days:] if len(returns_dict[s]) > lookback_days 
                          else returns_dict[s] for s in available_symbols})
        
        # Calcular retornos históricos ponderados del portfolio
        portfolio_returns = pd.Series(0.0, index=df.index)
        for symbol, weight in weights.items():
            if symbol in df.columns:
                portfolio_returns += df[symbol] * weight
        
        # Calcular VaR
        percentile = 1 - confidence
        var_pct = abs(np.percentile(portfolio_returns, percentile * 100))
        
        # Convertir a valor monetario
        var_value = portfolio_value * var_pct
        
        return var_value
    except Exception as e:
        logger.error(f"Error calculando VaR de portfolio: {e}")
        raise RiskCalculationError(f"Error calculando VaR de portfolio: {e}") from e


def generate_risk_metrics(current_balance: float, 
                       peak_balance: float,
                       returns: List[float],
                       level: str,
                       actions: List[str] = None,
                       details: Dict[str, Any] = None) -> RiskMetrics:
    """
    Genera un objeto RiskMetrics completo basado en los parámetros.

    Args:
        current_balance (float): Balance actual
        peak_balance (float): Balance pico histórico
        returns (List[float]): Lista de retornos históricos
        level (str): Nivel de riesgo ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')
        actions (List[str], optional): Acciones recomendadas. Default: []
        details (Dict[str, Any], optional): Detalles adicionales. Default: {}

    Returns:
        RiskMetrics: Métricas de riesgo generadas
    """
    try:
        # Asegurar valores por defecto
        if actions is None:
            actions = []
        if details is None:
            details = {}
        
        # Calcular drawdown
        if peak_balance > 0:
            current_drawdown = (peak_balance - current_balance) / peak_balance
        else:
            current_drawdown = 0.0
        
        # Convertir lista a Series
        returns_series = pd.Series(returns) if returns else pd.Series()
        
        # Calcular métricas
        sharpe = calculate_sharpe_ratio(returns_series) if not returns_series.empty else 0.0
        var = calculate_value_at_risk(returns_series) if not returns_series.empty else 0.0
        
        # Crear objeto
        metrics = RiskMetrics(
            current_drawdown=current_drawdown,
            value_at_risk=var,
            sharpe_ratio=sharpe,
            level=level,
            actions=actions,
            details=details,
            timestamp=datetime.now(timezone.utc)
        )
        
        return metrics
    except Exception as e:
        logger.error(f"Error generando métricas de riesgo: {e}")
        raise RiskCalculationError(f"Error generando métricas de riesgo: {e}") from e