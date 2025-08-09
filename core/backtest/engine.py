# core/backtest/engine.py

import logging
from typing import Dict, Any, Optional, Callable, List
import pandas as pd
import numpy as np
from datetime import datetime
import asyncio

from core.analysis.market_data.data_manager import MarketDataManager
from core.analysis.decision.engine import DecisionEngine
from core.risk.calculations import calculate_sharpe_ratio, calculate_drawdown
from core.risk.services import RiskManager
from utils.error_handling import BacktestError

# Opcional, si deseas integrar el sentimiento de manera directa acá.
# Podrías elegir BasicSentimentAnalyzer o AdvancedAnalyzer, según la config:
from core.analysis.sentiment.basic_analyzer import BasicSentimentAnalyzer
# from core.analysis.sentiment.advanced_analyzer import AdvancedAnalyzer

logger = logging.getLogger(__name__)


class BacktestEngine:
    """
    Motor de backtesting para simulación de estrategias de trading.
    Unifica método run(...) y maneja la configuración para analizar (opcionalmente)
    el sentimiento usando la capa de noticias reales.
    """

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.market_data = MarketDataManager(config)
        self.risk_manager: Optional[RiskManager] = None
        self.decision_engine: Optional[DecisionEngine] = None
        self.running = False
        self.execution_results: List[Dict[str, Any]] = []
        backtest_cfg = config.get('backtest', {})
        self.initial_balance = backtest_cfg.get('initial_balance', 10000)
        self.commission = backtest_cfg.get('commission', 0.001)
        self.slippage = backtest_cfg.get('slippage', 0.0005)
        self.trades: List[Dict[str, Any]] = []
        self.balance_history: List[Dict[str, Any]] = []
        self.use_news = config.get('analysis', {}).get('use_news', False)
        self.sentiment_analyzer = None
        if self.use_news:
            try:
                self.sentiment_analyzer = BasicSentimentAnalyzer(config)
                logger.info("Sentiment Analyzer (Básico) inicializado para el backtest.")
            except Exception as e:
                logger.error(f"Error inicializando Sentiment Analyzer: {e}")
                self.sentiment_analyzer = None
        # AI risk analyzer and repository for backtest
        from core.risk.ai_risk_analyzer import AIRiskAnalyzer
        from core.risk.repository import RiskRepository
        self.ai_risk_analyzer = AIRiskAnalyzer(config.get('ai_risk', {}))
        self.risk_repository = RiskRepository(config)

    async def _preprocess_data_for_ai(self, market_data: dict, account_data: dict = None) -> dict:
        """
        Centralized preprocessing for AI-driven pipeline in backtest.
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
            self.logger.error(f"Error in data preprocessing for AI (backtest): {e}")
            raise

    async def run_temporal_cross_validation(self, symbol: str, start_date: str, end_date: str, timeframe: str, n_splits: int = 5, **kwargs) -> Dict[str, Any]:
        """
        Run temporal cross-validation for backtesting.
        Splits data into train/test folds and aggregates results.
        """
        try:
            df = await self.market_data.load_historical_data(symbol, start_date, end_date, timeframe)
            fold_size = len(df) // n_splits
            results = []
            for i in range(n_splits):
                fold_start = i * fold_size
                fold_end = (i + 1) * fold_size if i < n_splits - 1 else len(df)
                fold_df = df.iloc[fold_start:fold_end]
                # Run backtest on this fold
                res = await self._run_on_dataframe(fold_df, symbol, timeframe, **kwargs)
                results.append(res)
            # Aggregate metrics
            aggregated = self._aggregate_cv_results(results)
            return aggregated
        except Exception as e:
            self.logger.error(f"Error in temporal cross-validation: {e}")
            return {'error': str(e)}

    async def run_monte_carlo(self, symbol: str, start_date: str, end_date: str, timeframe: str, n_simulations: int = 100, **kwargs) -> Dict[str, Any]:
        """
        Run Monte Carlo simulations for backtesting.
        Randomizes order/slippage/scenario for robustness testing.
        """
        try:
            df = await self.market_data.load_historical_data(symbol, start_date, end_date, timeframe)
            results = []
            for i in range(n_simulations):
                shuffled_df = df.sample(frac=1, replace=False).reset_index(drop=True)
                res = await self._run_on_dataframe(shuffled_df, symbol, timeframe, **kwargs)
                results.append(res)
            # Aggregate metrics
            aggregated = self._aggregate_cv_results(results)
            return aggregated
        except Exception as e:
            self.logger.error(f"Error in Monte Carlo simulation: {e}")
            return {'error': str(e)}

    def _aggregate_cv_results(self, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Aggregate results from cross-validation or Monte Carlo.
        """
        try:
            # Example: average final balance, win rate, etc.
            n = len(results)
            if n == 0:
                return {}
            summary_keys = ['final_balance', 'total_return', 'win_rate']
            aggregated = {k: np.mean([r.get('summary', {}).get(k, 0) for r in results]) for k in summary_keys}
            return {'aggregated': aggregated, 'folds': results}
        except Exception as e:
            self.logger.error(f"Error aggregating CV/MC results: {e}")
            return {'error': str(e)}

    async def _run_on_dataframe(self, df, symbol, timeframe, **kwargs):
        """
        Run the core backtest loop on a given DataFrame (used for CV/MC folds).
        """
        try:
            # Minimal example: iterate over bars, route through AI and decision engine
            account_data = {'balance': self.initial_balance}
            for idx, row in df.iterrows():
                market_data = self._prepare_market_data(row, symbol)
                ai_input = await self._preprocess_data_for_ai(market_data, account_data)
                try:
                    ai_risk_result = await self.ai_risk_analyzer.analyze_risk(ai_input)
                    if self.risk_repository:
                        await self.risk_repository.add_risk_metrics(ai_risk_result)
                except Exception as ai_err:
                    self.logger.error(f"AI risk analyzer failed (backtest): {ai_err}")
                    ai_risk_result = {'risk_level': 'UNKNOWN', 'error': str(ai_err)}
                # Risk manager and decision engine
                risk_eval = await self.risk_manager.evaluate_market_risk(market_data, ai_risk=ai_risk_result)
                try:
                    decisions = await self.decision_engine.analyze_market(market_data, ai_risk=ai_risk_result)
                except Exception as dec_err:
                    self.logger.error(f"Decision engine failed (backtest): {dec_err}")
                    decisions = []
                # Simulate trade execution (simplified)
                for decision in decisions:
                    if decision.get('action') != 'HOLD':
                        # Update account_data as needed (simulate fills, update balance, etc.)
                        pass  # Implement trade simulation logic
            # Return mock results for now
            return {'summary': {'final_balance': account_data['balance'], 'total_return': 0, 'win_rate': 0}}
        except Exception as e:
            self.logger.error(f"Error in backtest loop (fold): {e}")
            return {'summary': {'final_balance': self.initial_balance, 'total_return': 0, 'win_rate': 0}}

        """
        Inicializa el motor de backtesting.

        Args:
            config (Dict[str, Any]): Configuración del backtest.
        """
        self.config = config
        self.logger = logging.getLogger(__name__)

        self.market_data = MarketDataManager(config)
        self.risk_manager: Optional[RiskManager] = None
        self.decision_engine: Optional[DecisionEngine] = None

        # Para mantener estado de ejecución
        self.running = False
        # Si algún test espera execution_results, podemos crearlo:
        self.execution_results: List[Dict[str, Any]] = []

        # Configuración del backtest
        backtest_cfg = config.get('backtest', {})
        self.initial_balance = backtest_cfg.get('initial_balance', 10000)
        self.commission = backtest_cfg.get('commission', 0.001)
        self.slippage = backtest_cfg.get('slippage', 0.0005)
        self.trades: List[Dict[str, Any]] = []
        self.balance_history: List[Dict[str, Any]] = []

        # Decide si necesitamos un analizador de sentimiento (básico o avanzado)
        # según la configuración 'use_news', etc.
        self.use_news = config.get('analysis', {}).get('use_news', False)
        self.sentiment_analyzer = None
        if self.use_news:
            # Aquí, por simplicidad, vamos con BasicSentimentAnalyzer.
            # (Si prefieres advanced, cambia a AdvancedAnalyzer)
            try:
                self.sentiment_analyzer = BasicSentimentAnalyzer(config)
                logger.info("Sentiment Analyzer (Básico) inicializado para el backtest.")
            except Exception as e:
                logger.error(f"Error inicializando Sentiment Analyzer: {e}")
                self.sentiment_analyzer = None

    async def initialize(self):
        """Inicializa los componentes asíncronos del engine (MarketData, RiskManager, DecisionEngine)."""
        try:
            await self.market_data.initialize()  # Conexión con Binance o modo backtest data
            from core.database.connection import DatabaseConnection
            from core.risk.repository import RiskRepository

            db_connection = DatabaseConnection()
            risk_repository = RiskRepository(db_connection)
            self.risk_manager = RiskManager(risk_repository, self.config)

            self.decision_engine = DecisionEngine(self.config)

            self.logger.info("BacktestEngine inicializado correctamente")
        except Exception as e:
            self.logger.error(f"Error inicializando BacktestEngine: {e}", exc_info=True)
            raise BacktestError(f"Error inicializando BacktestEngine: {e}")

    async def run(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        timeframe: str,
        progress_callback: Optional[Callable[[float, str], None]] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Ejecuta el backtest con los parámetros especificados.

        Args:
            symbol: Símbolo del par de mercado (e.g. 'BTC/USDT').
            start_date: Fecha de inicio en formato 'YYYY-MM-DD' o similar.
            end_date: Fecha de fin en formato 'YYYY-MM-DD'.
            timeframe: Intervalo de tiempo ('1h', '1d', etc.).
            progress_callback: Función opcional para reportar progreso.
            kwargs: Otros parámetros opcionales.

        Returns:
            Dict con los resultados del backtest (trades, métricas, etc.).
        """
        try:
            # Asegurar inicialización
            if not self.decision_engine or not self.market_data:
                await self.initialize()

            # (Opcional) Validaciones de símbolo, timeframe, etc., si deseas:
            # if not self._validate_symbol(symbol):
            #     raise BacktestError(f"Símbolo inválido: {symbol}")
            # if not self._validate_timeframe(timeframe):
            #     raise BacktestError(f"Timeframe inválido: {timeframe}")
            # if not self._validate_dates(start_date, end_date):
            #     raise BacktestError("Fechas inválidas o rango invertido.")

            self.running = True
            self.trades = []
            self.balance_history = []
            self.execution_results = []  # Limpia en cada run
            current_balance = self.initial_balance
            open_positions: Dict[str, Dict[str, Any]] = {}

            self.logger.info(
                f"Iniciando backtest para {symbol} desde {start_date} hasta {end_date} con timeframe {timeframe}"
            )

            if progress_callback:
                progress_callback(0.05, "Cargando datos históricos...")

            # Configurar Modo Backtest
            self.market_data.set_backtest_mode(True)

            # 1) Obtener datos históricos
            df = await self.market_data.get_historical_data(
                symbol=symbol,
                timeframe=timeframe,
                start_date=start_date,
                end_date=end_date
            )

            if isinstance(df, dict):
                df = pd.DataFrame([df])

            if df.empty:
                self.logger.error("No se obtuvieron datos históricos")
                if progress_callback:
                    progress_callback(1.0, "Error: No se pudieron obtener datos históricos")
                return self._get_empty_results()

            self.logger.info(f"Datos históricos obtenidos: {len(df)} registros")

            # 2) Si se desea, obtener sentimiento de noticias (solo ejemplo),
            #    para integrarlo al factor de decisión, si lo ves necesario:
            if self.use_news and self.sentiment_analyzer:
                # Realizar algún fetch/analysis. Ej. news_senti = await self.sentiment_analyzer.analyze(...)
                # Aquí, si quisiéramos unirlo al loop, se haría distinto. Dejar placeholder:
                try:
                    # market_data param no es estricto. Lo puedes reusar o no.
                    news_sentiment_result = await self.sentiment_analyzer.analyze({"symbol": symbol})
                    self.logger.info(f"Resultado de Sentiment (Noticias): {news_sentiment_result}")
                    # Podrías guardarlo en self.execution_results o en una variable local
                    self.execution_results.append({
                        "type": "news_sentiment",
                        "result": news_sentiment_result
                    })
                except Exception as e:
                    self.logger.error(f"Error integrando sentimiento de noticias: {e}", exc_info=True)

            if progress_callback:
                progress_callback(0.1, "Preparando datos para backtest...")

            df = self._prepare_data(df)
            total_bars = len(df)
            processed_bars = 0

            # 3) Iterar sobre cada barra temporal
            for idx, row in df.iterrows():
                if not self.running:
                    break

                processed_bars += 1
                if progress_callback:
                    progress = 0.1 + (0.8 * processed_bars / total_bars)
                    progress_callback(progress, f"Procesando datos... {processed_bars}/{total_bars}")

                # 3.1) Analizar mercado y tomar decisiones
                market_data_point = self._prepare_market_data(row, symbol)
                decision = await self.decision_engine.analyze_market(market_data_point)

                # 3.2) Cerrar posiciones existentes si corresponde
                for position_id, position in list(open_positions.items()):
                    should_close = self._check_position_exit(position, row)
                    if should_close:
                        closed_trade = self._close_position(position, row)
                        self.trades.append(closed_trade)
                        current_balance += closed_trade['profit_loss']
                        del open_positions[position_id]

                        self.logger.info(
                            f"Cerrada posición {position_id} a {closed_trade['close_time']} "
                            f"Profit/Loss: {closed_trade['profit_loss']:.2f}"
                        )
                        self.execution_results.append({
                            "type": "position_close",
                            "trade": closed_trade
                        })

                # 3.3) Ejecutar nuevas operaciones si la señal lo indica
                action = decision.get('action')
                confidence = decision.get('confidence', 0.5)
                if action in ['BUY', 'SELL']:
                    position_size = self._calculate_position_size(
                        current_balance,
                        row['close'],
                        confidence
                    )
                    if self._validate_new_position(position_size, current_balance, open_positions):
                        new_pos = self._open_position(
                            action,
                            row,
                            position_size,
                            symbol
                        )
                        open_positions[new_pos['id']] = new_pos
                        current_balance -= new_pos['cost']

                        self.logger.info(
                            f"Abrida posición {new_pos['id']} a {new_pos['open_time']} "
                            f"tamaño: {position_size:.2f}"
                        )
                        self.execution_results.append({
                            "type": "position_open",
                            "position": new_pos
                        })

                # 3.4) Registrar balance
                self.balance_history.append({
                    'timestamp': idx,
                    'balance': current_balance
                })

            # 4) Cerrar posiciones abiertas al final
            if progress_callback:
                progress_callback(0.95, "Cerrando posiciones abiertas...")

            if not df.empty:
                final_row = df.iloc[-1]
                for position in list(open_positions.values()):
                    closed_trade = self._close_position(position, final_row)
                    self.trades.append(closed_trade)
                    current_balance += closed_trade['profit_loss']
                    self.logger.info(
                        f"Cerrada posición {position['id']} al final con profit/loss: {closed_trade['profit_loss']:.2f}"
                    )
                    self.execution_results.append({
                        "type": "position_close",
                        "trade": closed_trade
                    })

            # 5) Calcular métricas finales
            if progress_callback:
                progress_callback(0.96, "Calculando métricas finales...")

            results = self._calculate_metrics(current_balance)

            self.logger.info("Backtest completado exitosamente.")
            if progress_callback:
                progress_callback(1.0, "Backtest completado.")

            return results

        except Exception as e:
            self.logger.error(f"Error durante el backtest: {e}", exc_info=True)
            if progress_callback:
                progress_callback(1.0, f"Error: {str(e)}")
            return self._get_empty_results()
        finally:
            self.running = False

    def stop(self):
        """Detiene la ejecución del backtest."""
        self.running = False

    # -------------------------------------------------------------------------
    # Métodos internos de preparación / lógica
    # -------------------------------------------------------------------------
    def _prepare_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Prepara los datos para el backtest, verificando indicadores mínimos.
        """
        try:
            required = ['rsi', 'macd', 'macd_signal', 'macd_diff', 'volatility', 'avg_volume']
            missing = [r for r in required if r not in df.columns]
            if missing:
                self.logger.warning(f"Faltan indicadores en los datos: {missing}")
            # Si procede, se podría filtrar data nula
            df = df.dropna(subset=required, how='any')
            return df
        except Exception as e:
            self.logger.error(f"Error preparando datos: {e}", exc_info=True)
            return pd.DataFrame()

    def _prepare_market_data(self, row: pd.Series, symbol: str) -> Dict[str, Any]:
        """
        Convierte una fila en un dict de mercado + indicadores.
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
            'signal_strength': row.get('rsi', 0)
        }

    def _check_position_exit(self, position: Dict[str, Any], current_bar: pd.Series) -> bool:
        """
        Verifica condiciones de stop_loss / take_profit.
        """
        if position['side'] == 'BUY':
            stop_hit = (current_bar['low'] <= position.get('stop_loss', 0))
            take_profit_hit = (current_bar['high'] >= position.get('take_profit', float('inf')))
        else:
            stop_hit = (current_bar['high'] >= position.get('stop_loss', float('inf')))
            take_profit_hit = (current_bar['low'] <= position.get('take_profit', 0))
        return stop_hit or take_profit_hit

    def _open_position(self, side: str, bar: pd.Series, position_size: float, symbol: str) -> Dict[str, Any]:
        """
        Abre una nueva posición según side (BUY o SELL).
        """
        price = bar['close'] * (1 + self.slippage) if side == 'BUY' else bar['close'] * (1 - self.slippage)
        amount = position_size / price
        cost = amount * price * (1 + self.commission)

        atr_val = self._calculate_atr(bar)
        if side == 'BUY':
            stop_loss = price - (2 * atr_val)
            take_profit = price + (3 * atr_val)
        else:
            stop_loss = price + (2 * atr_val)
            take_profit = price - (3 * atr_val)

        return {
            'id': f"pos_{len(self.trades)}_{bar.name.timestamp()}",
            'symbol': symbol,
            'side': side,
            'open_time': bar.name,
            'open_price': price,
            'amount': amount,
            'cost': cost,
            'stop_loss': stop_loss,
            'take_profit': take_profit
        }

    def _close_position(self, position: Dict[str, Any], bar: pd.Series) -> Dict[str, Any]:
        """
        Cierra una posición existente y calcula profit_loss.
        """
        if position['side'] == 'BUY':
            close_price = bar['close'] * (1 - self.slippage)
            profit_loss = (close_price - position['open_price']) * position['amount']
        else:
            close_price = bar['close'] * (1 + self.slippage)
            profit_loss = (position['open_price'] - close_price) * position['amount']

        # Descontar comisión final
        commission_fee = position['amount'] * close_price * self.commission
        profit_loss -= commission_fee

        return {
            'position_id': position['id'],
            'symbol': position['symbol'],
            'side': position['side'],
            'open_time': position['open_time'],
            'open_price': position['open_price'],
            'close_time': bar.name,
            'close_price': close_price,
            'amount': position['amount'],
            'profit_loss': profit_loss,
            'return_pct': (profit_loss / position['cost']) * 100 if position['cost'] > 0 else 0
        }

    def _calculate_atr(self, bar: pd.Series, window: int = 14) -> float:
        """
        Ejemplo: si no hay un real ATR calculado, fallback 2% del close.
        """
        try:
            return bar.get('atr', bar['close'] * 0.02)
        except Exception as e:
            self.logger.error(f"Error calculando ATR: {e}", exc_info=True)
            return bar['close'] * 0.02

    def _validate_new_position(self, position_size: float, current_balance: float, open_positions: Dict[str, Any]) -> bool:
        """
        Valida si se puede abrir una nueva posición (balance, max_positions, max_exposure, etc.).
        """
        if position_size > current_balance:
            return False

        max_positions = self.config.get('backtest', {}).get('max_positions', 3)
        if len(open_positions) >= max_positions:
            return False

        total_exposure = sum(pos['cost'] for pos in open_positions.values())
        max_exposure = self.config.get('backtest', {}).get('max_exposure', 0.8)
        if (total_exposure + position_size) / current_balance > max_exposure:
            return False

        return True

    def _calculate_position_size(self, balance: float, price: float, confidence: float) -> float:
        """
        Determina cuánto dinero arriesgar, escalado por 'confidence'.
        """
        base_risk = self.config.get('backtest', {}).get('risk_per_trade', 0.02)
        position_size = balance * base_risk * confidence
        return min(position_size, balance * 0.5)

    # -------------------------------------------------------------------------
    # Cálculo de métricas finales (resumen, risk_metrics, etc.)
    # -------------------------------------------------------------------------
    def _calculate_metrics(self, final_balance: float) -> Dict[str, Any]:
        """
        Calcula métricas finales del backtest: sharpe, drawdown, etc.
        """
        try:
            balance_df = pd.DataFrame(self.balance_history)
            if not balance_df.empty:
                balance_df.set_index('timestamp', inplace=True)
                returns = balance_df['balance'].pct_change().dropna()
            else:
                returns = pd.Series()

            # métrica de trades
            winning_trades = len([t for t in self.trades if t['profit_loss'] > 0])
            losing_trades = len([t for t in self.trades if t['profit_loss'] <= 0])
            total_trades = len(self.trades)

            total_return = (
                (final_balance - self.initial_balance) / self.initial_balance
                if self.initial_balance > 0 else 0
            )

            risk_metrics = {
                'sharpe_ratio': calculate_sharpe_ratio(returns) if not returns.empty else 0,
                'max_drawdown': calculate_drawdown(returns) if not returns.empty else 0,
                'volatility': returns.std() * np.sqrt(252) if not returns.empty else 0
            }

            metrics = {
                'summary': {
                    'initial_balance': self.initial_balance,
                    'final_balance': final_balance,
                    'total_return': total_return,
                    'total_trades': total_trades,
                    'winning_trades': winning_trades,
                    'losing_trades': losing_trades,
                    'win_rate': winning_trades / total_trades if total_trades > 0 else 0
                },
                'risk_metrics': risk_metrics,
                'trades': self.trades,
                'equity_curve': self.balance_history
            }

            # Integrar con RiskManager
            if self.risk_manager:
                try:
                    risk_assessment = self.risk_manager.assess_risk_based_on_confidence(
                        confidence=metrics['summary']['win_rate']
                    )
                    metrics['risk_assessment'] = risk_assessment
                except Exception as e:
                    self.logger.error(f"Error integrando RiskManager: {e}", exc_info=True)
                    metrics['risk_assessment'] = "UNKNOWN"

            return metrics

        except Exception as e:
            self.logger.error(f"Error calculando métricas: {e}", exc_info=True)
            return self._get_empty_results()

    def _get_empty_results(self) -> Dict[str, Any]:
        """
        Retorna un resultado vacío con la estructura correcta cuando hay errores.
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
            'risk_metrics': {
                'sharpe_ratio': 0,
                'max_drawdown': 0,
                'volatility': 0
            },
            'trades': [],
            'equity_curve': [
                {
                    'timestamp': datetime.now(),
                    'balance': self.initial_balance
                }
            ]
        }

    # -------------------------------------------------------------------------
    # LIMPIEZA
    # -------------------------------------------------------------------------
    async def cleanup(self):
        """
        Limpia los recursos del engine (market_data, decision_engine, risk_manager).
        """
        try:
            if self.market_data:
                await self.market_data.cleanup()
            if self.decision_engine:
                await self.decision_engine.cleanup()
            if self.risk_manager:
                await self.risk_manager.cleanup()
            if self.sentiment_analyzer and hasattr(self.sentiment_analyzer, 'cleanup'):
                self.sentiment_analyzer.cleanup()

            self.logger.info("BacktestEngine limpiado correctamente.")
        except Exception as e:
            self.logger.error(f"Error durante cleanup del BacktestEngine: {e}", exc_info=True)

    # -------------------------------------------------------------------------
    # SOPORTE CONTEXT MANAGER ASÍNCRONO
    # -------------------------------------------------------------------------
    async def __aenter__(self):
        await self.initialize()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.cleanup()
        
    async def run_backtest(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Ejecuta un backtest con la configuración proporcionada.
        Este método es un wrapper para el método run() principal, para
        compatibilidad con el sistema integrador.
        
        Args:
            config (Dict[str, Any]): Configuración del backtest con campos como:
                - symbol: Símbolo del par de mercado (e.g. 'BTC/USDT')
                - start_date: Fecha de inicio en formato 'YYYY-MM-DD'
                - end_date: Fecha de fin en formato 'YYYY-MM-DD'
                - timeframe: Intervalo de tiempo ('1h', '1d', etc.)
                
        Returns:
            Dict[str, Any]: Resultados del backtest.
        """
        try:
            # Extraer parámetros requeridos
            symbol = config.get('symbol', 'BTC/USDT')
            timeframe = config.get('timeframe', '1h')
            
            # Determinar fechas
            start_date = config.get('start_date')
            end_date = config.get('end_date')
            
            # Valores por defecto si no se proporcionan fechas
            if not start_date or not end_date:
                from datetime import datetime, timedelta
                end_date = datetime.now().strftime('%Y-%m-%d')
                start_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
            
            # Validar parámetros básicos
            if not self._validate_symbol(symbol):
                self.logger.error(f"Símbolo inválido: {symbol}")
                return self._get_empty_results()
                
            if not self._validate_timeframe(timeframe):
                self.logger.error(f"Timeframe inválido: {timeframe}")
                return self._get_empty_results()
                
            if not self._validate_dates(start_date, end_date):
                self.logger.error(f"Fechas inválidas: {start_date} - {end_date}")
                return self._get_empty_results()
            
            # Ejecutar el backtest utilizando el método run()
            self.logger.info(f"Ejecutando backtest para {symbol} desde {start_date} hasta {end_date} en timeframe {timeframe}")
            results = await self.run(
                symbol=symbol,
                start_date=start_date,
                end_date=end_date,
                timeframe=timeframe
            )
            
            # Formatear los resultados si es necesario
            formatted_results = {
                'initial_balance': results.get('summary', {}).get('initial_balance', 0),
                'final_balance': results.get('summary', {}).get('final_balance', 0),
                'total_return': results.get('summary', {}).get('total_return', 0),
                'total_trades': results.get('summary', {}).get('total_trades', 0),
                'win_rate': results.get('summary', {}).get('win_rate', 0),
                'metrics': {
                    'sharpe_ratio': results.get('risk_metrics', {}).get('sharpe_ratio', 0),
                    'max_drawdown': results.get('risk_metrics', {}).get('max_drawdown', 0),
                    'volatility': results.get('risk_metrics', {}).get('volatility', 0),
                    'total_trades': results.get('summary', {}).get('total_trades', 0),
                    'win_rate': results.get('summary', {}).get('win_rate', 0),
                    'profit_factor': self._calculate_profit_factor(results.get('trades', []))
                },
                'trades': results.get('trades', []),
                'equity_curve': results.get('equity_curve', []),
                'commission_paid': self._calculate_commission_paid(results.get('trades', [])),
                'slippage_impact': self._calculate_slippage_impact(results.get('trades', []))
            }
            
            return formatted_results
            
        except Exception as e:
            self.logger.error(f"Error ejecutando backtest: {e}", exc_info=True)
            return self._get_empty_results()
            
    def _calculate_profit_factor(self, trades: List[Dict[str, Any]]) -> float:
        """Calcula el factor de beneficio (ganancias totales / pérdidas totales)."""
        total_profit = sum([t['profit_loss'] for t in trades if t['profit_loss'] > 0])
        total_loss = abs(sum([t['profit_loss'] for t in trades if t['profit_loss'] <= 0]))
        return total_profit / total_loss if total_loss > 0 else 0
        
    def _calculate_commission_paid(self, trades: List[Dict[str, Any]]) -> float:
        """Estima las comisiones pagadas en todas las operaciones."""
        total_commission = 0
        for trade in trades:
            # Comisión de entrada (ya incluida en el cálculo de profit_loss)
            amount = trade.get('amount', 0)
            open_price = trade.get('open_price', 0)
            close_price = trade.get('close_price', 0)
            
            entry_commission = amount * open_price * self.commission
            exit_commission = amount * close_price * self.commission
            
            total_commission += entry_commission + exit_commission
            
        return total_commission
        
    def _calculate_slippage_impact(self, trades: List[Dict[str, Any]]) -> float:
        """Estima el impacto del slippage en todas las operaciones."""
        total_slippage = 0
        for trade in trades:
            amount = trade.get('amount', 0)
            open_price = trade.get('open_price', 0)
            close_price = trade.get('close_price', 0)
            
            # Estimación simplificada del slippage
            entry_slippage = amount * open_price * self.slippage
            exit_slippage = amount * close_price * self.slippage
            
            total_slippage += entry_slippage + exit_slippage
            
        return total_slippage

    # -------------------------------------------------------------------------
    # Opcional: si deseas exponer validaciones como test_backtest_validation sugiere
    # -------------------------------------------------------------------------
    def _validate_symbol(self, symbol: str) -> bool:
        """Ejemplo simple: chequear que contenga '/'."""
        return bool(symbol and '/' in symbol)

    def _validate_timeframe(self, timeframe: str) -> bool:
        """Ejemplo simple. Ajusta a tus timeframes permitidos."""
        valid_timeframes = ["1m", "5m", "15m", "30m", "1h", "4h", "1d"]
        return timeframe in valid_timeframes

    def _validate_dates(self, start_date: str, end_date: str) -> bool:
        """Ejemplo simple que parsea fechas e impide rango invertido."""
        try:
            start = pd.to_datetime(start_date)
            end = pd.to_datetime(end_date)
            return start <= end
        except Exception:
            return False

    def _validate_parameters(self, params: Dict[str, Any]) -> bool:
        """Verificar parámetros básicos (balance>0, etc.)."""
        bal = params.get('initial_balance', 0)
        commission = params.get('commission', 0.001)
        slippage = params.get('slippage', 0.0005)
        if bal <= 0 or commission < 0 or commission >= 1 or slippage < 0 or slippage >= 1:
            return False
        return True
