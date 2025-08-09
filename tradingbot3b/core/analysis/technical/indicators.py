# core/analysis/technical/indicators.py

"""
Módulo core.analysis.technical.indicators: Implementación de indicadores técnicos.
"""

import pandas as pd
import logging
from typing import Dict, Any
from ta import trend, momentum, volatility, volume
from utils.error_handling import AnalysisError
from utils.error_handling.decorators import log_exceptions
from utils.timing.decorators import timing_decorator

class Indicators:
    """
    Clase para calcular diversos indicadores técnicos sobre datos de precios.
    """

    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)

    @log_exceptions(logging.getLogger(__name__))
    @timing_decorator(logger=logging.getLogger(__name__))
    def calculate_rsi(self, data: pd.DataFrame, window: int = 14) -> pd.Series:
        """
        Calcula el Índice de Fuerza Relativa (RSI).

        Args:
            data (pd.DataFrame): Datos de precios con columna 'close'.
            window (int): Período para el RSI.

        Returns:
            pd.Series: Valores del RSI.
        """
        try:
            rsi = momentum.RSIIndicator(close=data['close'], window=window).rsi()
            self.logger.info("RSI calculado exitosamente.")
            return rsi
        except Exception as e:
            self.logger.error(f"Error calculando RSI: {e}")
            raise AnalysisError(f"Error calculando RSI: {e}") from e

    @log_exceptions(logging.getLogger(__name__))
    @timing_decorator(logger=logging.getLogger(__name__))
    def calculate_macd(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        """
        Calcula el MACD (Moving Average Convergence Divergence).

        Args:
            data (pd.DataFrame): Datos de precios con columna 'close'.

        Returns:
            Dict[str, pd.Series]: MACD, señal y divergencia.
        """
        try:
            macd_indicator = trend.MACD(close=data['close'])
            macd = macd_indicator.macd()
            signal = macd_indicator.macd_signal()
            hist = macd_indicator.macd_diff()
            self.logger.info("MACD calculado exitosamente.")
            return {"macd": macd, "signal": signal, "histogram": hist}
        except Exception as e:
            self.logger.error(f"Error calculando MACD: {e}")
            raise AnalysisError(f"Error calculando MACD: {e}") from e

    @log_exceptions(logging.getLogger(__name__))
    @timing_decorator(logger=logging.getLogger(__name__))
    def calculate_sma(self, data: pd.DataFrame, window: int = 20) -> pd.Series:
        """
        Calcula la Media Móvil Simple (SMA).

        Args:
            data (pd.DataFrame): Datos de precios con columna 'close'.
            window (int): Período para la SMA.

        Returns:
            pd.Series: Valores de la SMA.
        """
        try:
            sma = trend.SMAIndicator(close=data['close'], window=window).sma_indicator()
            self.logger.info("SMA calculada exitosamente.")
            return sma
        except Exception as e:
            self.logger.error(f"Error calculando SMA: {e}")
            raise AnalysisError(f"Error calculando SMA: {e}") from e

    @log_exceptions(logging.getLogger(__name__))
    @timing_decorator(logger=logging.getLogger(__name__))
    def calculate_ema(self, data: pd.DataFrame, window: int = 20) -> pd.Series:
        """
        Calcula la Media Móvil Exponencial (EMA).

        Args:
            data (pd.DataFrame): Datos de precios con columna 'close'.
            window (int): Período para la EMA.

        Returns:
            pd.Series: Valores de la EMA.
        """
        try:
            ema = trend.EMAIndicator(close=data['close'], window=window).ema_indicator()
            self.logger.info("EMA calculada exitosamente.")
            return ema
        except Exception as e:
            self.logger.error(f"Error calculando EMA: {e}")
            raise AnalysisError(f"Error calculando EMA: {e}") from e

    @log_exceptions(logging.getLogger(__name__))
    @timing_decorator(logger=logging.getLogger(__name__))
    def calculate_bollinger_bands(self, data: pd.DataFrame, window: int = 20, window_dev: int = 2) -> Dict[str, pd.Series]:
        """
        Calcula las Bandas de Bollinger.

        Args:
            data (pd.DataFrame): Datos de precios con columna 'close'.
            window (int): Período para la SMA de las Bandas de Bollinger.
            window_dev (int): Desviación estándar para las bandas.

        Returns:
            Dict[str, pd.Series]: Banda superior, banda media y banda inferior.
        """
        try:
            bollinger = volatility.BollingerBands(close=data['close'], window=window, window_dev=window_dev)
            bb_upper = bollinger.bollinger_hband()
            bb_middle = bollinger.bollinger_mavg()
            bb_lower = bollinger.bollinger_lband()
            self.logger.info("Bandas de Bollinger calculadas exitosamente.")
            return {"upper": bb_upper, "middle": bb_middle, "lower": bb_lower}
        except Exception as e:
            self.logger.error(f"Error calculando Bandas de Bollinger: {e}")
            raise AnalysisError(f"Error calculando Bandas de Bollinger: {e}") from e

    @log_exceptions(logging.getLogger(__name__))
    @timing_decorator(logger=logging.getLogger(__name__))
    def calculate_ichimoku_cloud(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        """
        Calcula el Ichimoku Cloud.

        Args:
            data (pd.DataFrame): Datos de precios con columnas 'high', 'low', 'close'.

        Returns:
            Dict[str, pd.Series]: Tenkan-sen, Kijun-sen, Senkou Span A, Senkou Span B.
        """
        try:
            ichimoku = trend.IchimokuIndicator(high=data['high'], low=data['low'], close=data['close'])
            tenkan_sen = ichimoku.ichimoku_conversion_line()
            kijun_sen = ichimoku.ichimoku_base_line()
            senkou_span_a = ichimoku.ichimoku_a()
            senkou_span_b = ichimoku.ichimoku_b()
            self.logger.info("Ichimoku Cloud calculado exitosamente.")
            return {
                "tenkan_sen": tenkan_sen,
                "kijun_sen": kijun_sen,
                "senkou_span_a": senkou_span_a,
                "senkou_span_b": senkou_span_b,
            }
        except Exception as e:
            self.logger.error(f"Error calculando Ichimoku Cloud: {e}")
            raise AnalysisError(f"Error calculando Ichimoku Cloud: {e}") from e

    @log_exceptions(logging.getLogger(__name__))
    @timing_decorator(logger=logging.getLogger(__name__))
    def calculate_adx(self, data: pd.DataFrame, window: int = 14) -> pd.Series:
        """
        Calcula el Índice de Movimiento Direccional (ADX).

        Args:
            data (pd.DataFrame): Datos de precios con columnas 'high', 'low', 'close'.
            window (int): Período para el ADX.

        Returns:
            pd.Series: Valores del ADX.
        """
        try:
            adx = trend.ADXIndicator(high=data['high'], low=data['low'], close=data['close'], window=window).adx()
            self.logger.info("ADX calculado exitosamente.")
            return adx
        except Exception as e:
            self.logger.error(f"Error calculando ADX: {e}")
            raise AnalysisError(f"Error calculando ADX: {e}") from e

    @log_exceptions(logging.getLogger(__name__))
    @timing_decorator(logger=logging.getLogger(__name__))
    def calculate_cci(self, data: pd.DataFrame, window: int = 20) -> pd.Series:
        """
        Calcula el Índice de Canal de Materias Primas (CCI).

        Args:
            data (pd.DataFrame): Datos de precios con columnas 'high', 'low', 'close'.
            window (int): Período para el CCI.

        Returns:
            pd.Series: Valores del CCI.
        """
        try:
            cci = trend.CCIIndicator(high=data['high'], low=data['low'], close=data['close'], window=window).cci()
            self.logger.info("CCI calculado exitosamente.")
            return cci
        except Exception as e:
            self.logger.error(f"Error calculando CCI: {e}")
            raise AnalysisError(f"Error calculando CCI: {e}") from e

    @log_exceptions(logging.getLogger(__name__))
    @timing_decorator(logger=logging.getLogger(__name__))
    def calculate_stochastic_oscillator(self, data: pd.DataFrame, window: int = 14, smooth_window: int = 3) -> Dict[str, pd.Series]:
        """
        Calcula el Oscilador Estocástico.

        Args:
            data (pd.DataFrame): Datos de precios con columnas 'high', 'low', 'close'.
            window (int): Período para el Oscilador Estocástico.
            smooth_window (int): Período para suavizar el %K.

        Returns:
            Dict[str, pd.Series]: %K y %D del Oscilador Estocástico.
        """
        try:
            stochastic = momentum.StochasticOscillator(high=data['high'], low=data['low'], close=data['close'], window=window, smooth_window=smooth_window)
            percent_k = stochastic.stoch()
            percent_d = stochastic.stoch_signal()
            self.logger.info("Oscilador Estocástico calculado exitosamente.")
            return {"%K": percent_k, "%D": percent_d}
        except Exception as e:
            self.logger.error(f"Error calculando Oscilador Estocástico: {e}")
            raise AnalysisError(f"Error calculando Oscilador Estocástico: {e}") from e

    @log_exceptions(logging.getLogger(__name__))
    @timing_decorator(logger=logging.getLogger(__name__))
    def calculate_atr(self, data: pd.DataFrame, window: int = 14) -> pd.Series:
        """
        Calcula el Average True Range (ATR).

        Args:
            data (pd.DataFrame): Datos de precios con columnas 'high', 'low', 'close'.
            window (int): Período para el ATR.

        Returns:
            pd.Series: Valores del ATR.
        """
        try:
            atr = volatility.AverageTrueRange(high=data['high'], low=data['low'], close=data['close'], window=window).average_true_range()
            self.logger.info("ATR calculado exitosamente.")
            return atr
        except Exception as e:
            self.logger.error(f"Error calculando ATR: {e}")
            raise AnalysisError(f"Error calculando ATR: {e}") from e

    @log_exceptions(logging.getLogger(__name__))
    @timing_decorator(logger=logging.getLogger(__name__))
    def calculate_obv(self, data: pd.DataFrame) -> pd.Series:
        """
        Calcula el On-Balance Volume (OBV).

        Args:
            data (pd.DataFrame): Datos de precios con columnas 'close' y 'volume'.

        Returns:
            pd.Series: Valores del OBV.
        """
        try:
            obv = volume.OnBalanceVolumeIndicator(close=data['close'], volume=data['volume']).on_balance_volume()
            self.logger.info("OBV calculado exitosamente.")
            return obv
        except Exception as e:
            self.logger.error(f"Error calculando OBV: {e}")
            raise AnalysisError(f"Error calculando OBV: {e}") from e

    # Puedes añadir más métodos para otros indicadores técnicos según sea necesario.
