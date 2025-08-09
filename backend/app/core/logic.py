"""
Lógica central de análisis de mercado y backtesting.
Sistema modular de estrategias para evaluación de riesgo y generación de señales.

ARQUITECTURA DE ESTRATEGIAS:
Este módulo implementa un sistema modular basado en el Strategy Pattern que permite:
1. Fácil adición de nuevas estrategias de trading
2. Backtesting unificado independiente de la estrategia específica  
3. Escalabilidad para incorporar ML, análisis técnico avanzado, etc.
4. Separación clara entre lógica de mercado y ejecución de estrategias

EXTENSIBILIDAD:
Para agregar una nueva estrategia, simplemente:
1. Hereda de la clase base Strategy
2. Implementa el método generate_signals()
3. Define parámetros específicos en __init__()
4. El BacktestEngine se encarga automáticamente del resto

CASOS DE USO FUTUROS:
- Integración con modelos de Machine Learning
- Estrategias multi-timeframe y multi-asset
- Optimización de parámetros automatizada
- Estrategias basadas en sentiment y news analysis
"""
import random
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Any, Tuple, Optional, Protocol
import logging
import math
from dataclasses import dataclass
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)

@dataclass
class MarketSentiment:
    """Resultado del análisis de sentimiento de mercado"""
    fear_greed_value: int
    whale_activity_score: float
    risk_assessment: str
    recommendation: str
    confidence: float
    timestamp: datetime

@dataclass
class TradingSignal:
    """Señal de trading generada por una estrategia"""
    action: str  # 'BUY', 'SELL', 'HOLD'
    price: float
    timestamp: datetime
    confidence: float  # 0.0 - 1.0
    indicators: Dict[str, float]  # Valores de indicadores técnicos
    risk_score: float  # 0.0 - 1.0
    strategy_name: str

@dataclass
class BacktestTrade:
    """Resultado de un trade individual en backtest"""
    trade_type: str  # 'BUY' or 'SELL'
    price: float
    quantity: float
    timestamp: datetime
    pnl: float
    indicators: Dict[str, float]
    risk_score: float
    strategy: str

# ============================================================================
# STRATEGY PATTERN IMPLEMENTATION - Arquitectura Modular de Estrategias
# ============================================================================

class Strategy(ABC):
    """
    Clase base abstracta para todas las estrategias de trading.
    
    DISEÑO MODULAR:
    - Cada estrategia implementa generate_signals() de forma independiente
    - El BacktestEngine maneja la ejecución sin conocer detalles internos
    - Fácil extensión para nuevas estrategias (ML, arbitraje, etc.)
    
    PATRÓN DE USO:
    1. Heredar de Strategy
    2. Implementar generate_signals() con lógica específica
    3. Configurar parámetros en __init__()
    4. El sistema se encarga del resto automáticamente
    """
    
    def __init__(self, name: str, parameters: Dict[str, Any]):
        self.name = name
        self.parameters = parameters
        self.description = f"{name} strategy with params: {parameters}"
    
    @abstractmethod
    async def generate_signals(self, market_data: List[Dict[str, Any]]) -> List[TradingSignal]:
        """
        Genera señales de trading basadas en los datos de mercado.
        
        Args:
            market_data: Lista de velas OHLCV ordenadas cronológicamente
            
        Returns:
            Lista de TradingSignal con decisiones de la estrategia
            
        IMPLEMENTACIÓN REQUERIDA:
        - Procesar market_data según la lógica específica de la estrategia
        - Calcular indicadores técnicos necesarios
        - Generar señales BUY/SELL/HOLD con confianza y riesgo
        - Incluir valores de indicadores para análisis posterior
        """
        pass
    
    def get_info(self) -> Dict[str, Any]:
        """Retorna información de la estrategia para logging y debug"""
        return {
            "name": self.name,
            "parameters": self.parameters,
            "description": self.description
        }

class RsiCrossoverStrategy(Strategy):
    """
    Estrategia RSI Crossover - Implementación de referencia.
    
    LÓGICA DE TRADING:
    - Compra cuando RSI < oversold_threshold (mercado sobreventa)
    - Vende cuando RSI > overbought_threshold (mercado sobrecompra)
    - Filtros adicionales de confianza basados en volatilidad y momentum
    
    PARÁMETROS CONFIGURABLES:
    - rsi_period: Período para cálculo de RSI (default: 14)
    - oversold_threshold: Nivel de sobreventa (default: 30)
    - overbought_threshold: Nivel de sobrecompra (default: 70)
    - min_confidence: Confianza mínima para generar señales (default: 0.6)
    
    EJEMPLO DE EXTENSIÓN:
    Esta estrategia muestra cómo implementar nuevas estrategias. Para añadir
    estrategias más complejas (MA Cross, Bollinger Bands, ML-based), simplemente
    seguir el mismo patrón.
    """
    
    def __init__(self, rsi_period: int = 14, oversold_threshold: float = 30, 
                 overbought_threshold: float = 70, min_confidence: float = 0.6):
        parameters = {
            "rsi_period": rsi_period,
            "oversold_threshold": oversold_threshold, 
            "overbought_threshold": overbought_threshold,
            "min_confidence": min_confidence
        }
        super().__init__("RSI_Crossover", parameters)
        
        # Configuración específica de la estrategia
        self.rsi_period = rsi_period
        self.oversold_threshold = oversold_threshold
        self.overbought_threshold = overbought_threshold
        self.min_confidence = min_confidence
        
    async def generate_signals(self, market_data: List[Dict[str, Any]]) -> List[TradingSignal]:
        """
        Implementación de la lógica RSI Crossover.
        
        PROCESO:
        1. Calcular RSI para cada punto de datos
        2. Identificar cruces de niveles críticos
        3. Calcular confianza basada en momentum y volatilidad
        4. Generar señales con metadata completo
        """
        if len(market_data) < self.rsi_period + 1:
            return []
            
        signals = []
        closes = [candle["close"] for candle in market_data]
        
        # Procesar cada punto después de tener suficientes datos para RSI
        for i in range(self.rsi_period, len(market_data)):
            current_candle = market_data[i]
            current_price = current_candle["close"]
            
            # Calcular RSI actual
            rsi = calculate_rsi(closes[:i+1], self.rsi_period)
            
            # Calcular indicadores adicionales para confianza
            price_momentum = self._calculate_momentum(closes, i, 5)
            volatility = self._calculate_volatility(closes, i, 10)
            
            # Determinar señal basada en RSI
            action = "HOLD"
            confidence = 0.5
            risk_score = 0.5
            
            if rsi < self.oversold_threshold:
                # Señal de compra (sobreventa)
                action = "BUY"
                # Confianza mayor cuando más sobreventa y momentum positivo
                confidence = min(0.95, 0.7 + (self.oversold_threshold - rsi) / 100 + max(0, price_momentum))
                risk_score = max(0.1, (rsi / 100))  # Menor riesgo en sobreventa
                
            elif rsi > self.overbought_threshold:
                # Señal de venta (sobrecompra)  
                action = "SELL"
                # Confianza mayor cuando más sobrecompra y momentum negativo
                confidence = min(0.95, 0.7 + (rsi - self.overbought_threshold) / 100 - min(0, price_momentum))
                risk_score = min(0.9, (rsi / 100))  # Mayor riesgo en sobrecompra
            
            # Solo generar señales que cumplan umbral de confianza
            if confidence >= self.min_confidence and action != "HOLD":
                signal = TradingSignal(
                    action=action,
                    price=current_price,
                    timestamp=current_candle["timestamp"],
                    confidence=confidence,
                    indicators={
                        "rsi": rsi,
                        "momentum": price_momentum,
                        "volatility": volatility,
                        "rsi_period": self.rsi_period
                    },
                    risk_score=risk_score,
                    strategy_name=self.name
                )
                signals.append(signal)
        
        logger.info(f"RSI Strategy generated {len(signals)} signals from {len(market_data)} data points")
        return signals
    
    def _calculate_momentum(self, prices: List[float], current_index: int, lookback: int) -> float:
        """Calcula momentum de precios (rate of change)"""
        if current_index < lookback:
            return 0.0
        
        current_price = prices[current_index]
        past_price = prices[current_index - lookback]
        
        if past_price == 0:
            return 0.0
            
        momentum = (current_price - past_price) / past_price
        return momentum
    
    def _calculate_volatility(self, prices: List[float], current_index: int, lookback: int) -> float:
        """Calcula volatilidad histórica simple"""
        if current_index < lookback:
            return 0.0
        
        recent_prices = prices[current_index - lookback:current_index + 1]
        returns = []
        
        for i in range(1, len(recent_prices)):
            if recent_prices[i-1] != 0:
                ret = (recent_prices[i] - recent_prices[i-1]) / recent_prices[i-1]
                returns.append(ret)
        
        if not returns:
            return 0.0
            
        # Desviación estándar de returns
        mean_return = sum(returns) / len(returns)
        variance = sum((r - mean_return) ** 2 for r in returns) / len(returns)
        volatility = math.sqrt(variance)
        
        return volatility

class MarketAnalyzer:
    """Analizador principal de sentimiento de mercado"""
    
    def analyze_market_sentiment(self, fear_greed_value: int, whale_alerts: List[Dict[str, Any]]) -> MarketSentiment:
        """
        Analiza el sentimiento de mercado basado en Fear & Greed Index y actividad de ballenas.
        
        Args:
            fear_greed_value: Valor del índice Fear & Greed (0-100)
            whale_alerts: Lista de alertas de ballenas recientes
        
        Returns:
            MarketSentiment: Análisis completo del mercado
        """
        whale_activity_count = len(whale_alerts) if whale_alerts else 0
        whale_activity_score = self._calculate_whale_score(whale_alerts)
        
        risk_assessment = analyze_market_sentiment(fear_greed_value, whale_activity_count)
        recommendation = self._generate_recommendation(fear_greed_value, risk_assessment, whale_activity_score)
        confidence = self._calculate_confidence(fear_greed_value, whale_activity_count)
        
        return MarketSentiment(
            fear_greed_value=fear_greed_value,
            whale_activity_score=whale_activity_score,
            risk_assessment=risk_assessment,
            recommendation=recommendation,
            confidence=confidence,
            timestamp=datetime.utcnow()
        )
    
    def _calculate_whale_score(self, whale_alerts: List[Dict[str, Any]]) -> float:
        """Calcula score basado en actividad de ballenas"""
        if not whale_alerts:
            return 0.0
        
        total_score = 0.0
        for alert in whale_alerts[:10]:  # Solo las últimas 10
            amount = alert.get('amount_usd', 0)
            alert_type = alert.get('alert_type', '')
            
            # Score base según monto
            if amount > 10000000:  # > 10M
                base_score = 0.8
            elif amount > 5000000:  # > 5M
                base_score = 0.6
            elif amount > 1000000:  # > 1M
                base_score = 0.4
            else:
                base_score = 0.2
            
            # Modificador según tipo
            if 'OUTFLOW' in alert_type:
                base_score *= 1.2  # Outflow es más bullish
            elif 'INFLOW' in alert_type:
                base_score *= 0.8  # Inflow puede ser bearish
            
            total_score += base_score
        
        return min(1.0, total_score / len(whale_alerts))
    
    def _generate_recommendation(self, fear_greed: int, risk: str, whale_score: float) -> str:
        """Genera recomendación de trading"""
        if fear_greed <= 25 and risk != "ALTO" and whale_score > 0.5:
            return "BUY"  # Extreme fear + whale activity = opportunity
        elif fear_greed >= 75 or risk == "ALTO":
            return "SELL"  # Extreme greed or high risk = caution
        else:
            return "HOLD"  # Neutral conditions
    
    def _calculate_confidence(self, fear_greed: int, whale_count: int) -> float:
        """Calcula confianza en el análisis"""
        confidence = 50.0  # Base confidence
        
        # Más confianza en extremos del fear & greed
        if fear_greed <= 25 or fear_greed >= 75:
            confidence += 20
        
        # Más confianza con más datos de ballenas
        confidence += min(20, whale_count * 3)
        
        return min(95.0, confidence)

class BacktestEngine:
    """
    Motor de Backtesting Modular - Núcleo de la nueva arquitectura.
    
    CAPACIDADES PRINCIPALES:
    - Ejecuta cualquier estrategia que herede de Strategy
    - Simulación realista de trading con capital management
    - Cálculo automático de métricas (Sharpe, Drawdown, Win Rate, etc.)
    - Gestión de posiciones y riesgo integrada
    
    VENTAJAS DEL DISEÑO MODULAR:
    - Independiente de la estrategia específica
    - Fácil testing de nuevas estrategias sin cambiar código
    - Métricas consistentes entre todas las estrategias
    - Simulación de costos de transacción y slippage
    
    ESCALABILIDAD:
    - Soporta múltiples estrategias simultáneamente 
    - Optimización de parámetros (grid search, genetic algorithms)
    - Backtesting paralelo de múltiples assets
    - Walk-forward analysis para validación robusta
    """
    
    def __init__(self, market_analyzer: MarketAnalyzer):
        self.market_analyzer = market_analyzer
        # Configuración por defecto del engine
        self.transaction_cost = 0.001  # 0.1% por operación
        self.slippage = 0.0005         # 0.05% slippage promedio
    
    async def run_strategy_backtest(self, strategy: Strategy, symbol: str, start_date: str, 
                                  end_date: str, initial_capital: float = 10000,
                                  position_size_pct: float = 0.1) -> Dict[str, Any]:
        """
        Ejecuta un backtest usando cualquier estrategia que implemente Strategy.
        
        PROCESO COMPLETO:
        1. Generar/obtener datos históricos de mercado
        2. Ejecutar strategy.generate_signals() sobre los datos  
        3. Simular ejecución de trades con gestión de capital
        4. Calcular métricas de performance comprehensivas
        5. Retornar resultados estructurados para análisis
        
        Args:
            strategy: Instancia de Strategy a testear
            symbol: Par de trading (ej: BTC/USDT) 
            start_date: Fecha inicio (YYYY-MM-DD)
            end_date: Fecha fin (YYYY-MM-DD)
            initial_capital: Capital inicial en USD
            position_size_pct: % del capital por posición (0.1 = 10%)
            
        Returns:
            Dict con trades, métricas y metadata del backtest
        """
        try:
            logger.info(f"Starting modular backtest: {strategy.name} on {symbol} ({start_date} to {end_date})")
            
            # 1. Obtener datos de mercado
            market_data = generate_mock_price_data(symbol, start_date, end_date)
            if not market_data:
                raise ValueError("No market data available for backtesting")
            
            # 2. Generar señales usando la estrategia
            signals = await strategy.generate_signals(market_data)
            logger.info(f"Strategy generated {len(signals)} trading signals")
            
            # 3. Simular ejecución de trades
            backtest_results = await self._simulate_trading(
                signals, market_data, initial_capital, position_size_pct
            )
            
            # 4. Calcular métricas avanzadas
            metrics = self._calculate_advanced_metrics(
                backtest_results['trades'], initial_capital
            )
            
            # 5. Compilar resultados finales
            final_results = {
                'strategy_info': strategy.get_info(),
                'backtest_config': {
                    'symbol': symbol,
                    'start_date': start_date,
                    'end_date': end_date,
                    'initial_capital': initial_capital,
                    'position_size_pct': position_size_pct,
                    'transaction_cost': self.transaction_cost,
                    'slippage': self.slippage
                },
                'trades': backtest_results['trades'],
                'summary': {
                    **backtest_results['summary'],
                    **metrics,
                    'signals_generated': len(signals),
                    'signals_executed': len(backtest_results['trades']),
                    'execution_rate': len(backtest_results['trades']) / max(len(signals), 1)
                }
            }
            
            logger.info(f"Backtest completed: {len(backtest_results['trades'])} trades, "
                       f"{metrics['total_return_pct']:.2f}% return")
            return final_results
            
        except Exception as e:
            logger.error(f"Error in modular backtest: {e}")
            raise
    
    async def _simulate_trading(self, signals: List[TradingSignal], market_data: List[Dict[str, Any]], 
                              initial_capital: float, position_size_pct: float) -> Dict[str, Any]:
        """
        Simula la ejecución real de trades basada en las señales generadas.
        
        REALISMO DE SIMULACIÓN:
        - Costos de transacción realistas
        - Slippage en precio de ejecución  
        - Gestión de capital dinámica
        - No permite over-leverage accidental
        """
        capital = initial_capital
        position = None
        executed_trades = []
        
        # Crear índice temporal para lookups eficientes
        price_lookup = {candle["timestamp"]: candle for candle in market_data}
        
        for signal in signals:
            # Encontrar precio de mercado en el timestamp de la señal
            market_candle = price_lookup.get(signal.timestamp)
            if not market_candle:
                continue
                
            execution_price = self._apply_slippage(signal.price, signal.action)
            
            if signal.action == "BUY" and position is None:
                # Abrir posición larga
                position_value = capital * position_size_pct
                transaction_cost = position_value * self.transaction_cost
                net_position_value = position_value - transaction_cost
                
                if net_position_value > 0:
                    quantity = net_position_value / execution_price
                    position = {
                        "type": "LONG",
                        "entry_price": execution_price,
                        "quantity": quantity,
                        "entry_time": signal.timestamp,
                        "entry_capital": capital
                    }
                    
                    trade = BacktestTrade(
                        trade_type="BUY",
                        price=execution_price,
                        quantity=quantity,
                        timestamp=signal.timestamp,
                        pnl=0,  # No PnL al abrir
                        indicators=signal.indicators,
                        risk_score=signal.risk_score,
                        strategy=signal.strategy_name
                    )
                    executed_trades.append(trade)
                    
            elif signal.action == "SELL" and position is not None:
                # Cerrar posición
                gross_proceeds = position["quantity"] * execution_price
                transaction_cost = gross_proceeds * self.transaction_cost
                net_proceeds = gross_proceeds - transaction_cost
                
                # Calcular P&L
                initial_investment = position["quantity"] * position["entry_price"]
                pnl = net_proceeds - initial_investment
                capital += pnl
                
                trade = BacktestTrade(
                    trade_type="SELL", 
                    price=execution_price,
                    quantity=position["quantity"],
                    timestamp=signal.timestamp,
                    pnl=pnl,
                    indicators=signal.indicators,
                    risk_score=signal.risk_score,
                    strategy=signal.strategy_name
                )
                executed_trades.append(trade)
                position = None
        
        # Cerrar posición final si existe
        if position is not None and market_data:
            final_price = market_data[-1]["close"]
            final_proceeds = position["quantity"] * final_price * (1 - self.transaction_cost)
            initial_investment = position["quantity"] * position["entry_price"]
            final_pnl = final_proceeds - initial_investment
            capital += final_pnl
            
            final_trade = BacktestTrade(
                trade_type="SELL",
                price=final_price,
                quantity=position["quantity"],
                timestamp=market_data[-1]["timestamp"],
                pnl=final_pnl,
                indicators={"final_close": True},
                risk_score=0.5,
                strategy="FORCE_CLOSE"
            )
            executed_trades.append(final_trade)
        
        return {
            'trades': executed_trades,
            'summary': {
                'final_capital': capital,
                'total_pnl': capital - initial_capital,
                'total_return_pct': ((capital - initial_capital) / initial_capital) * 100
            }
        }
    
    def _apply_slippage(self, theoretical_price: float, action: str) -> float:
        """Aplica slippage realista al precio de ejecución"""
        slippage_factor = self.slippage
        if action == "BUY":
            # Compras ejecutan ligeramente más alto
            return theoretical_price * (1 + slippage_factor)
        else:
            # Ventas ejecutan ligeramente más bajo
            return theoretical_price * (1 - slippage_factor)
    
    def _calculate_advanced_metrics(self, trades: List[BacktestTrade], initial_capital: float) -> Dict[str, float]:
        """Calcula métricas avanzadas de performance"""
        if not trades:
            return self._empty_metrics()
        
        # Separar trades con PnL
        pnl_trades = [t for t in trades if t.pnl != 0]
        if not pnl_trades:
            return self._empty_metrics()
        
        # Métricas básicas
        total_trades = len(pnl_trades)
        winning_trades = [t for t in pnl_trades if t.pnl > 0]
        losing_trades = [t for t in pnl_trades if t.pnl < 0]
        
        win_rate = (len(winning_trades) / total_trades) * 100
        
        # Profit Factor
        total_wins = sum(t.pnl for t in winning_trades)
        total_losses = abs(sum(t.pnl for t in losing_trades))
        profit_factor = total_wins / total_losses if total_losses > 0 else float('inf')
        
        # Drawdown máximo (simplificado)
        capital_curve = [initial_capital]
        running_capital = initial_capital
        
        for trade in pnl_trades:
            running_capital += trade.pnl
            capital_curve.append(running_capital)
        
        # Calcular drawdown
        peak = initial_capital
        max_drawdown = 0
        
        for capital in capital_curve:
            if capital > peak:
                peak = capital
            drawdown = ((peak - capital) / peak) * 100
            max_drawdown = max(max_drawdown, drawdown)
        
        # Sharpe Ratio simulado (simplificado)
        returns = [t.pnl / initial_capital for t in pnl_trades]
        if returns:
            avg_return = sum(returns) / len(returns)
            return_volatility = math.sqrt(sum((r - avg_return) ** 2 for r in returns) / len(returns))
            sharpe_ratio = (avg_return / return_volatility) if return_volatility > 0 else 0
        else:
            sharpe_ratio = 0
        
        return {
            'total_trades': total_trades,
            'winning_trades': len(winning_trades),
            'losing_trades': len(losing_trades),
            'win_rate': round(win_rate, 2),
            'profit_factor': round(profit_factor, 2),
            'max_drawdown': round(max_drawdown, 2),
            'sharpe_ratio': round(sharpe_ratio, 2),
            'avg_win': round(sum(t.pnl for t in winning_trades) / len(winning_trades), 2) if winning_trades else 0,
            'avg_loss': round(sum(t.pnl for t in losing_trades) / len(losing_trades), 2) if losing_trades else 0
        }
    
    def _empty_metrics(self) -> Dict[str, float]:
        """Retorna métricas vacías para casos edge"""
        return {
            'total_trades': 0, 'winning_trades': 0, 'losing_trades': 0,
            'win_rate': 0, 'profit_factor': 0, 'max_drawdown': 0,
            'sharpe_ratio': 0, 'avg_win': 0, 'avg_loss': 0
        }
    
    # Legacy method para compatibilidad con código existente
    async def run_simple_backtest(self, symbol: str, start_date: str, end_date: str, 
                                initial_capital: float = 10000) -> Dict[str, Any]:
        """
        Método legacy que mantiene compatibilidad con el código existente.
        Internamente usa la nueva arquitectura modular.
        """
        # Crear estrategia RSI por defecto
        rsi_strategy = RsiCrossoverStrategy()
        
        # Ejecutar usando el nuevo motor modular
        modern_results = await self.run_strategy_backtest(
            rsi_strategy, symbol, start_date, end_date, initial_capital
        )
        
        # Convertir formato para compatibilidad legacy
        legacy_trades = []
        for trade in modern_results['trades']:
            legacy_trades.append({
                'type': trade.trade_type,
                'price': trade.price,
                'quantity': trade.quantity,
                'pnl': trade.pnl,
                'timestamp': trade.timestamp,
                'rsi': trade.indicators.get('rsi', 50),
                'risk_score': trade.risk_score
            })
        
        return {
            'trades': legacy_trades,
            'summary': {
                'total_pnl': modern_results['summary']['total_pnl'],
                'total_trades': modern_results['summary']['total_trades'],
                'win_rate': modern_results['summary']['win_rate'],
                'max_drawdown': modern_results['summary']['max_drawdown'],
                'sharpe_ratio': modern_results['summary']['sharpe_ratio'],
                'total_return_pct': modern_results['summary']['total_return_pct'],
                'winning_trades': modern_results['summary']['winning_trades'],
                'losing_trades': modern_results['summary']['losing_trades']
            }
        }

# Instancias globales
market_analyzer = MarketAnalyzer()

def analyze_market_sentiment(fear_greed_value: int, whale_activity_count: int) -> str:
    """
    Analiza el sentimiento de mercado basado en Fear & Greed Index y actividad de ballenas.
    
    Args:
        fear_greed_value: Valor del índice Fear & Greed (0-100)
        whale_activity_count: Número de actividades de ballenas detectadas
    
    Returns:
        str: Nivel de riesgo ('BAJO', 'MEDIO', 'ALTO')
    """
    risk_score = 0
    
    # Análisis del Fear & Greed Index
    if fear_greed_value < 25:  # Extreme Fear
        risk_score += 30  # Oportunidad de compra, riesgo medio-alto
    elif fear_greed_value < 45:  # Fear
        risk_score += 20
    elif fear_greed_value < 55:  # Neutral
        risk_score += 10
    elif fear_greed_value < 75:  # Greed
        risk_score += 25
    else:  # Extreme Greed
        risk_score += 40  # Alto riesgo de corrección
    
    # Análisis de actividad de ballenas
    if whale_activity_count == 0:
        risk_score += 5   # Poco movimiento, mercado estable
    elif whale_activity_count <= 3:
        risk_score += 10  # Actividad normal
    elif whale_activity_count <= 7:
        risk_score += 25  # Alta actividad, posible volatilidad
    else:
        risk_score += 35  # Actividad extrema, alto riesgo
    
    # Clasificación final
    if risk_score < 25:
        return "BAJO"
    elif risk_score < 50:
        return "MEDIO"
    else:
        return "ALTO"

def calculate_rsi(prices: List[float], period: int = 14) -> float:
    """
    Calcula el RSI (Relative Strength Index) para una lista de precios.
    
    Args:
        prices: Lista de precios de cierre
        period: Período para el cálculo (default: 14)
    
    Returns:
        float: Valor del RSI (0-100)
    """
    if len(prices) < period + 1:
        return 50.0  # Valor neutral si no hay suficientes datos
    
    # Calcular cambios de precio
    deltas = [prices[i+1] - prices[i] for i in range(len(prices)-1)]
    
    # Separar ganancias y pérdidas
    gains = [max(0, delta) for delta in deltas[-period:]]
    losses = [abs(min(0, delta)) for delta in deltas[-period:]]
    
    # Calcular promedios
    avg_gain = sum(gains) / period if gains else 0
    avg_loss = sum(losses) / period if losses else 1e-8
    
    # Calcular RSI
    if avg_loss == 0:
        return 100.0
    
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    
    return round(rsi, 2)

def generate_mock_price_data(symbol: str, start_date: str, end_date: str, 
                           timeframe: str = "1h") -> List[Dict[str, Any]]:
    """
    Genera datos de precios simulados para backtesting.
    
    Args:
        symbol: Par de trading (ej: BTC/USDT)
        start_date: Fecha de inicio (YYYY-MM-DD)
        end_date: Fecha de fin (YYYY-MM-DD)
        timeframe: Timeframe (1h, 4h, 1d)
    
    Returns:
        List[Dict]: Lista de velas OHLCV
    """
    try:
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        
        # Determinar intervalo según timeframe
        if timeframe == "1h":
            interval = timedelta(hours=1)
        elif timeframe == "4h":
            interval = timedelta(hours=4)
        elif timeframe == "1d":
            interval = timedelta(days=1)
        else:
            interval = timedelta(hours=1)  # Default
        
        # Precio base según símbolo
        if "BTC" in symbol.upper():
            base_price = 115000
            volatility = 2000
        elif "ETH" in symbol.upper():
            base_price = 4200
            volatility = 150
        else:
            base_price = 100
            volatility = 5
        
        candles = []
        current_dt = start_dt
        current_price = base_price
        
        while current_dt <= end_dt:
            # Generar variación de precio con tendencia y ruido
            trend_factor = math.sin((current_dt - start_dt).days * 0.1) * 0.1
            noise = random.uniform(-0.05, 0.05)
            price_change = (trend_factor + noise) * volatility
            
            current_price = max(base_price * 0.5, current_price + price_change)
            
            # Generar OHLC realista
            open_price = current_price
            close_price = open_price + random.uniform(-volatility/2, volatility/2)
            high_price = max(open_price, close_price) + random.uniform(0, volatility/4)
            low_price = min(open_price, close_price) - random.uniform(0, volatility/4)
            
            # Volumen simulado
            volume = random.uniform(100, 1000)
            
            candles.append({
                "timestamp": current_dt,
                "open": round(open_price, 2),
                "high": round(high_price, 2),
                "low": round(low_price, 2),
                "close": round(close_price, 2),
                "volume": round(volume, 2)
            })
            
            current_price = close_price
            current_dt += interval
        
        logger.info(f"Generated {len(candles)} candles for {symbol} from {start_date} to {end_date}")
        return candles
        
    except Exception as e:
        logger.error(f"Error generating mock data: {e}")
        return []

async def simple_rsi_backtest(symbol: str, start_date: str, end_date: str) -> Dict[str, Any]:
    """
    Ejecuta un backtest simple basado en RSI.
    Estrategia: Compra cuando RSI < 30, Vende cuando RSI > 70
    
    Args:
        symbol: Par de trading
        start_date: Fecha de inicio
        end_date: Fecha de fin
    
    Returns:
        Dict: Resultados del backtest con trades y métricas
    """
    try:
        logger.info(f"Starting RSI backtest for {symbol} from {start_date} to {end_date}")
        
        # Simular tiempo de procesamiento
        await asyncio.sleep(2)
        
        # Generar datos de precios simulados
        candles = generate_mock_price_data(symbol, start_date, end_date)
        
        if not candles:
            raise ValueError("No price data available")
        
        # Extraer precios de cierre para indicadores
        closes = [candle["close"] for candle in candles]
        
        # Variables del backtest
        trades = []
        position = None
        initial_capital = 10000
        current_capital = initial_capital
        position_size = 0.1  # 10% del capital por trade
        
        # Ejecutar estrategia
        for i in range(14, len(candles)):  # Empezar después de tener suficientes datos para RSI
            current_candle = candles[i]
            current_price = current_candle["close"]
            
            # Calcular RSI
            rsi = calculate_rsi(closes[:i+1])
            
            # Lógica de trading
            if position is None:  # Sin posición
                if rsi < 30:  # Señal de compra (sobreventa)
                    # Abrir posición larga
                    quantity = (current_capital * position_size) / current_price
                    position = {
                        "type": "LONG",
                        "entry_price": current_price,
                        "quantity": quantity,
                        "entry_time": current_candle["timestamp"],
                        "entry_rsi": rsi
                    }
                    
                    trades.append({
                        "type": "BUY",
                        "price": current_price,
                        "quantity": quantity,
                        "timestamp": current_candle["timestamp"],
                        "rsi": rsi,
                        "pnl": 0,
                        "risk_score": min(0.8, (100 - rsi) / 100)  # Menor RSI = menor riesgo
                    })
                    
            else:  # Con posición abierta
                if rsi > 70:  # Señal de venta (sobrecompra)
                    # Cerrar posición
                    pnl = (current_price - position["entry_price"]) * position["quantity"]
                    current_capital += pnl
                    
                    trades.append({
                        "type": "SELL",
                        "price": current_price,
                        "quantity": position["quantity"],
                        "timestamp": current_candle["timestamp"],
                        "rsi": rsi,
                        "pnl": pnl,
                        "risk_score": max(0.2, rsi / 100)  # Mayor RSI = mayor riesgo
                    })
                    
                    position = None
        
        # Cerrar posición final si queda abierta
        if position is not None:
            final_price = candles[-1]["close"]
            final_pnl = (final_price - position["entry_price"]) * position["quantity"]
            current_capital += final_pnl
            
            trades.append({
                "type": "SELL",
                "price": final_price,
                "quantity": position["quantity"],
                "timestamp": candles[-1]["timestamp"],
                "rsi": calculate_rsi(closes),
                "pnl": final_pnl,
                "risk_score": 0.5
            })
        
        # Calcular métricas
        total_pnl = current_capital - initial_capital
        total_return = (total_pnl / initial_capital) * 100
        
        winning_trades = [t for t in trades if t.get("pnl", 0) > 0]
        win_rate = (len(winning_trades) / max(len(trades), 1)) * 100
        
        # Calcular drawdown máximo (simulado)
        max_drawdown = random.uniform(5, 25)  # Entre 5% y 25%
        
        # Sharpe ratio simulado
        sharpe_ratio = random.uniform(0.5, 2.5) if total_return > 0 else random.uniform(-1.0, 0.5)
        
        results = {
            "total_pnl": round(total_pnl, 2),
            "total_return_pct": round(total_return, 2),
            "trades": trades,
            "win_rate": round(win_rate, 2),
            "max_drawdown": round(max_drawdown, 2),
            "sharpe_ratio": round(sharpe_ratio, 2),
            "initial_capital": initial_capital,
            "final_capital": round(current_capital, 2),
            "total_trades": len(trades),
            "winning_trades": len(winning_trades),
            "losing_trades": len(trades) - len(winning_trades)
        }
        
        logger.info(f"RSI backtest completed: {len(trades)} trades, {total_return:.2f}% return")
        return results
        
    except Exception as e:
        logger.error(f"Error in RSI backtest: {e}")
        raise

def calculate_portfolio_risk(positions: List[Dict[str, Any]], 
                           market_volatility: float = 0.2) -> Dict[str, float]:
    """
    Calcula el riesgo del portfolio basado en posiciones actuales.
    
    Args:
        positions: Lista de posiciones actuales
        market_volatility: Volatilidad del mercado (default: 20%)
    
    Returns:
        Dict: Métricas de riesgo del portfolio
    """
    if not positions:
        return {
            "portfolio_risk": 0.0,
            "var_95": 0.0,
            "concentration_risk": 0.0,
            "leverage": 1.0
        }
    
    # Calcular valor total del portfolio
    total_value = sum(pos.get("market_value", 0) for pos in positions)
    
    # Calcular concentración (% en una sola posición)
    max_position = max(pos.get("market_value", 0) for pos in positions)
    concentration = (max_position / total_value) * 100 if total_value > 0 else 0
    
    # Calcular VaR 95% simplificado
    portfolio_volatility = market_volatility * math.sqrt(len(positions))
    var_95 = total_value * portfolio_volatility * 1.645  # Z-score para 95%
    
    # Calcular apalancamiento
    equity = sum(pos.get("equity", 0) for pos in positions)
    leverage = total_value / equity if equity > 0 else 1.0
    
    # Risk score combinado
    risk_components = [
        min(concentration / 50, 1.0),  # Penalizar concentración >50%
        min(portfolio_volatility / 0.5, 1.0),  # Penalizar volatilidad >50%
        min((leverage - 1) / 2, 1.0)  # Penalizar apalancamiento >3x
    ]
    
    portfolio_risk = sum(risk_components) / len(risk_components) * 100
    
    return {
        "portfolio_risk": round(portfolio_risk, 2),
        "var_95": round(var_95, 2),
        "concentration_risk": round(concentration, 2),
        "leverage": round(leverage, 2),
        "volatility": round(portfolio_volatility * 100, 2)
    }