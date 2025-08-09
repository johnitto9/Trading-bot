# core/analysis/decision/strategies/base_strategy.py

from abc import ABC, abstractmethod
from typing import Dict, Any
import pandas as pd
import numpy as np
from utils.logger import setup_module_logger

logger = setup_module_logger('base_strategy')


class BaseStrategy(ABC):
    """
    Clase base abstracta para estrategias de trading.
    Todas las estrategias concretas deben heredar de esta clase e implementar sus métodos.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa la estrategia con la configuración proporcionada.

        Args:
            config (Dict[str, Any]): Configuración específica de la estrategia.
        """
        self.config = config
        logger.info(f"{self.__class__.__name__} inicializada con configuración: {self.config}")

    @abstractmethod
    def generate_signals(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Genera señales de trading basadas en los datos del mercado.

        Args:
            market_data (Dict[str, Any]): Datos actuales del mercado, incluyendo 'historical'.

        Returns:
            Dict[str, Any]: Señales de trading generadas, incluyendo:
                - "action": "BUY" | "SELL" | "HOLD"
                - "stop_loss": float
                - "take_profit": float
                - "recommended_leverage": float
                - "reason": str
        """
        pass

    @abstractmethod
    def validate_signals(self, signals: Dict[str, Any]) -> bool:
        """
        Valida las señales generadas antes de tomar una decisión.

        Args:
            signals (Dict[str, Any]): Señales de trading generadas.

        Returns:
            bool: True si las señales son válidas, False de lo contrario.
        """
        pass

    def _calculate_sma(self, series: pd.Series, window: int) -> pd.Series:
        """
        Calcula la Media Móvil Simple (SMA).

        Args:
            series (pd.Series): Serie de precios.
            window (int): Ventana para la SMA.

        Returns:
            pd.Series: Serie con la SMA calculada.
        """
        try:
            sma = series.rolling(window=window, min_periods=1).mean()
            return sma
        except Exception as e:
            logger.error(f"Error calculando SMA con ventana {window}: {e}")
            return pd.Series()

    def _calculate_ema(self, series: pd.Series, span: int) -> pd.Series:
        """
        Calcula la Media Móvil Exponencial (EMA).

        Args:
            series (pd.Series): Serie de precios.
            span (int): Span para la EMA.

        Returns:
            pd.Series: Serie con la EMA calculada.
        """
        try:
            ema = series.ewm(span=span, adjust=False).mean()
            return ema
        except Exception as e:
            logger.error(f"Error calculando EMA con span {span}: {e}")
            return pd.Series()

    def _calculate_rsi(self, series: pd.Series, window: int = 14) -> pd.Series:
        """
        Calcula el Índice de Fuerza Relativa (RSI).

        Args:
            series (pd.Series): Serie de precios de cierre.
            window (int): Ventana para el cálculo del RSI.

        Returns:
            pd.Series: Serie con los valores del RSI.
        """
        try:
            delta = series.diff()
            gain = delta.where(delta > 0, 0)
            loss = -delta.where(delta < 0, 0)
            avg_gain = gain.rolling(window=window, min_periods=1).mean()
            avg_loss = loss.rolling(window=window, min_periods=1).mean()
            rs = avg_gain / avg_loss
            rsi = 100 - (100 / (1 + rs))
            return rsi
        except Exception as e:
            logger.error(f"Error calculando RSI: {e}")
            return pd.Series()

    def _calculate_macd(self, series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> Dict[str, pd.Series]:
        """
        Calcula el MACD, la línea de señal y el histograma.

        Args:
            series (pd.Series): Serie de precios de cierre.
            fast (int): Periodo rápido para la EMA.
            slow (int): Periodo lento para la EMA.
            signal (int): Periodo para la línea de señal.

        Returns:
            Dict[str, pd.Series]: Diccionario con MACD, línea de señal y histograma.
        """
        try:
            ema_fast = series.ewm(span=fast, adjust=False).mean()
            ema_slow = series.ewm(span=slow, adjust=False).mean()
            macd = ema_fast - ema_slow
            macd_signal = macd.ewm(span=signal, adjust=False).mean()
            macd_hist = macd - macd_signal
            return {
                'macd': macd,
                'macd_signal': macd_signal,
                'macd_hist': macd_hist
            }
        except Exception as e:
            logger.error(f"Error calculando MACD: {e}")
            return {
                'macd': pd.Series(),
                'macd_signal': pd.Series(),
                'macd_hist': pd.Series()
            }

    def _add_technical_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Agrega indicadores técnicos al DataFrame.

        Args:
            df (pd.DataFrame): DataFrame con datos del mercado.

        Returns:
            pd.DataFrame: DataFrame con indicadores técnicos añadidos.
        """
        try:
            df['sma_20'] = self._calculate_sma(df['close'], 20)
            df['sma_50'] = self._calculate_sma(df['close'], 50)
            df['ema_20'] = self._calculate_ema(df['close'], 20)
            df['ema_50'] = self._calculate_ema(df['close'], 50)
            df['rsi_14'] = self._calculate_rsi(df['close'], 14)
            macd = self._calculate_macd(df['close'])
            df['macd'] = macd['macd']
            df['macd_signal'] = macd['macd_signal']
            df['macd_hist'] = macd['macd_hist']
            logger.debug("Indicadores técnicos agregados correctamente.")
            return df
        except Exception as e:
            logger.error(f"Error añadiendo indicadores técnicos: {e}")
            return df
