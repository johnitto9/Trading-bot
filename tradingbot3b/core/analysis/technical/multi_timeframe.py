"""
Módulo para análisis técnico de múltiples timeframes.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Tuple, Union, Optional, Any, Set
from utils.error_handling import AnalysisError
from utils.error_handling.decorators import log_exceptions, async_timing_decorator
from utils.timing.decorators import timing_decorator
from core.analysis.technical.indicators import Indicators

logger = logging.getLogger(__name__)

class MultiTimeframeIndicators:
    """
    Clase para cálculo y análisis de indicadores técnicos en múltiples timeframes.
    
    Proporciona herramientas para análisis de confirmación cruzada, divergencias y
    síntesis de señales entre diferentes escalas temporales.
    """
    
    def __init__(self):
        """Inicializa el analizador de múltiples timeframes."""
        self.indicators = Indicators()
        self.logger = logging.getLogger(__name__)
        
        # Mapeo de timeframes para correlación adecuada
        self.timeframe_hierarchy = {
            "1m": 0, "3m": 1, "5m": 2, "15m": 3, "30m": 4,
            "1h": 5, "2h": 6, "4h": 7, "6h": 8, "8h": 9,
            "12h": 10, "1d": 11, "3d": 12, "1w": 13, "1M": 14
        }
        
        # Pesos para los diferentes timeframes en la toma de decisiones
        self.timeframe_weights = {
            "1m": 0.4, "3m": 0.5, "5m": 0.6, "15m": 0.7, "30m": 0.8,
            "1h": 0.9, "2h": 1.0, "4h": 1.1, "6h": 1.2, "8h": 1.3,
            "12h": 1.4, "1d": 1.5, "3d": 1.6, "1w": 1.7, "1M": 1.8
        }
    
    @log_exceptions(logger)
    @timing_decorator(logger=logger)
    def calculate_indicators(
        self, 
        data_dict: Dict[str, pd.DataFrame],
        indicators: List[str] = None
    ) -> Dict[str, Dict[str, Dict[str, pd.Series]]]:
        """
        Calcula indicadores técnicos para múltiples timeframes.
        
        Args:
            data_dict: Diccionario de DataFrames por timeframe.
            indicators: Lista de indicadores a calcular (si es None, calcula todos).
            
        Returns:
            Dict[str, Dict[str, Dict[str, pd.Series]]]: Diccionario de indicadores por timeframe.
        """
        try:
            if not data_dict:
                return {}
            
            # Lista de indicadores a calcular
            if indicators is None:
                indicators = [
                    "rsi", "macd", "sma", "ema", "bollinger_bands", 
                    "ichimoku_cloud", "adx", "cci", "stochastic_oscillator",
                    "atr", "obv"
                ]
            
            # Inicializar resultado
            result = {}
            
            # Calcular indicadores para cada timeframe
            for timeframe, df in data_dict.items():
                result[timeframe] = {}
                
                for indicator in indicators:
                    if indicator == "rsi":
                        result[timeframe]["rsi"] = {"rsi": self.indicators.calculate_rsi(df)}
                    
                    elif indicator == "macd":
                        result[timeframe]["macd"] = self.indicators.calculate_macd(df)
                    
                    elif indicator == "sma":
                        # Calcular múltiples SMA
                        sma_periods = [20, 50, 100, 200]
                        sma_dict = {}
                        for period in sma_periods:
                            sma_dict[f"sma_{period}"] = self.indicators.calculate_sma(df, window=period)
                        result[timeframe]["sma"] = sma_dict
                    
                    elif indicator == "ema":
                        # Calcular múltiples EMA
                        ema_periods = [9, 20, 50, 200]
                        ema_dict = {}
                        for period in ema_periods:
                            ema_dict[f"ema_{period}"] = self.indicators.calculate_ema(df, window=period)
                        result[timeframe]["ema"] = ema_dict
                    
                    elif indicator == "bollinger_bands":
                        result[timeframe]["bollinger_bands"] = self.indicators.calculate_bollinger_bands(df)
                    
                    elif indicator == "ichimoku_cloud":
                        result[timeframe]["ichimoku_cloud"] = self.indicators.calculate_ichimoku_cloud(df)
                    
                    elif indicator == "adx":
                        result[timeframe]["adx"] = {"adx": self.indicators.calculate_adx(df)}
                    
                    elif indicator == "cci":
                        result[timeframe]["cci"] = {"cci": self.indicators.calculate_cci(df)}
                    
                    elif indicator == "stochastic_oscillator":
                        result[timeframe]["stochastic_oscillator"] = self.indicators.calculate_stochastic_oscillator(df)
                    
                    elif indicator == "atr":
                        result[timeframe]["atr"] = {"atr": self.indicators.calculate_atr(df)}
                    
                    elif indicator == "obv":
                        if "volume" in df.columns:
                            result[timeframe]["obv"] = {"obv": self.indicators.calculate_obv(df)}
            
            return result
        
        except Exception as e:
            self.logger.error(f"Error calculando indicadores para múltiples timeframes: {e}")
            raise AnalysisError(f"Error en análisis multi-timeframe: {e}") from e
    
    @log_exceptions(logger)
    @timing_decorator(logger=logger)
    def detect_trend(
        self,
        indicators_dict: Dict[str, Dict[str, Dict[str, pd.Series]]],
        timeframe_weights: Dict[str, float] = None
    ) -> Dict[str, Dict[str, Any]]:
        """
        Detecta la tendencia general utilizando múltiples timeframes e indicadores.
        
        Args:
            indicators_dict: Diccionario de indicadores por timeframe.
            timeframe_weights: Pesos para cada timeframe (opcional).
            
        Returns:
            Dict[str, Dict[str, Any]]: Tendencia general y detalles.
        """
        try:
            if not indicators_dict:
                return {}
            
            # Usar pesos por defecto si no se proporcionan
            if timeframe_weights is None:
                timeframe_weights = self.timeframe_weights
            
            # Inicializar resultado
            result = {}
            
            # Analizar tendencia para cada símbolo (asumimos un solo símbolo por ahora)
            symbol = "default"
            result[symbol] = {
                "trend": None,
                "strength": 0,
                "details": {},
                "timeframes": {}
            }
            
            # Analizar tendencia para cada timeframe
            trend_scores = {"bullish": 0, "bearish": 0, "neutral": 0}
            total_weight = 0
            
            for timeframe, indicators in indicators_dict.items():
                # Obtener peso para este timeframe
                weight = timeframe_weights.get(timeframe, 1.0)
                total_weight += weight
                
                # Inicializar detalles para este timeframe
                result[symbol]["timeframes"][timeframe] = {
                    "trend": None,
                    "strength": 0,
                    "indicators": {}
                }
                
                # Analizar indicadores para este timeframe
                timeframe_score = self._analyze_timeframe_trend(indicators)
                
                # Determinar tendencia para este timeframe
                if timeframe_score > 0.2:
                    timeframe_trend = "bullish"
                    timeframe_strength = min(abs(timeframe_score), 1.0)
                elif timeframe_score < -0.2:
                    timeframe_trend = "bearish"
                    timeframe_strength = min(abs(timeframe_score), 1.0)
                else:
                    timeframe_trend = "neutral"
                    timeframe_strength = 1.0 - min(abs(timeframe_score) * 5, 1.0)
                
                # Actualizar resultado para este timeframe
                result[symbol]["timeframes"][timeframe]["trend"] = timeframe_trend
                result[symbol]["timeframes"][timeframe]["strength"] = timeframe_strength
                result[symbol]["timeframes"][timeframe]["score"] = timeframe_score
                
                # Actualizar puntuación general
                trend_scores[timeframe_trend] += weight * timeframe_strength
                
                # Guardar detalles de indicadores
                if "macd" in indicators:
                    macd_data = indicators["macd"]
                    if "macd" in macd_data and "signal" in macd_data:
                        last_macd = macd_data["macd"].iloc[-1]
                        last_signal = macd_data["signal"].iloc[-1]
                        macd_cross = "bullish" if last_macd > last_signal else "bearish"
                        result[symbol]["timeframes"][timeframe]["indicators"]["macd"] = {
                            "value": last_macd,
                            "signal": last_signal,
                            "trend": macd_cross
                        }
                
                if "rsi" in indicators and "rsi" in indicators["rsi"]:
                    last_rsi = indicators["rsi"]["rsi"].iloc[-1]
                    rsi_trend = "bullish" if last_rsi > 50 else "bearish"
                    rsi_extreme = "overbought" if last_rsi > 70 else "oversold" if last_rsi < 30 else "normal"
                    result[symbol]["timeframes"][timeframe]["indicators"]["rsi"] = {
                        "value": last_rsi,
                        "trend": rsi_trend,
                        "condition": rsi_extreme
                    }
                
                # Añadir más indicadores según sea necesario
            
            # Determinar tendencia general
            if total_weight > 0:
                bullish_score = trend_scores["bullish"] / total_weight
                bearish_score = trend_scores["bearish"] / total_weight
                neutral_score = trend_scores["neutral"] / total_weight
                
                max_score = max(bullish_score, bearish_score, neutral_score)
                if max_score == bullish_score and bullish_score > 0.5:
                    result[symbol]["trend"] = "bullish"
                    result[symbol]["strength"] = bullish_score
                elif max_score == bearish_score and bearish_score > 0.5:
                    result[symbol]["trend"] = "bearish"
                    result[symbol]["strength"] = bearish_score
                else:
                    result[symbol]["trend"] = "neutral"
                    result[symbol]["strength"] = neutral_score
                
                # Añadir detalles generales
                result[symbol]["details"]["bullish_score"] = bullish_score
                result[symbol]["details"]["bearish_score"] = bearish_score
                result[symbol]["details"]["neutral_score"] = neutral_score
                result[symbol]["details"]["timeframe_count"] = len(indicators_dict)
            
            return result
        
        except Exception as e:
            self.logger.error(f"Error detectando tendencia para múltiples timeframes: {e}")
            return {"default": {"trend": "neutral", "strength": 0, "details": {"error": str(e)}}}
    
    def _analyze_timeframe_trend(self, indicators: Dict[str, Dict[str, pd.Series]]) -> float:
        """
        Analiza la tendencia de un timeframe específico.
        
        Args:
            indicators: Diccionario de indicadores para un timeframe.
            
        Returns:
            float: Puntuación de tendencia (-1.0 a 1.0).
        """
        # Inicializar puntuación
        score = 0.0
        indicator_count = 0
        
        # Analizar RSI
        if "rsi" in indicators and "rsi" in indicators["rsi"]:
            rsi_series = indicators["rsi"]["rsi"]
            last_rsi = rsi_series.iloc[-1]
            
            # RSI por encima de 50 es alcista, por debajo es bajista
            if last_rsi > 50:
                rsi_score = (last_rsi - 50) / 50  # 0 a 1
            else:
                rsi_score = (last_rsi - 50) / 50  # -1 a 0
            
            # Limitar extremos para evitar sobreponderar
            if last_rsi > 70:  # Sobrecomprado
                rsi_score *= 0.5  # Reducir señal alcista
            elif last_rsi < 30:  # Sobrevendido
                rsi_score *= 0.5  # Reducir señal bajista
            
            score += rsi_score
            indicator_count += 1
        
        # Analizar MACD
        if "macd" in indicators:
            macd_dict = indicators["macd"]
            if "macd" in macd_dict and "signal" in macd_dict:
                macd_series = macd_dict["macd"]
                signal_series = macd_dict["signal"]
                hist_series = macd_dict["histogram"]
                
                last_macd = macd_series.iloc[-1]
                last_signal = signal_series.iloc[-1]
                last_hist = hist_series.iloc[-1]
                
                # MACD por encima de la señal es alcista
                macd_cross_score = 0.5 if last_macd > last_signal else -0.5
                
                # Valor del MACD
                macd_value_score = 0.3 if last_macd > 0 else -0.3
                
                # Histograma (diferencia entre MACD y señal)
                hist_score = min(max(last_hist / 2, -0.5), 0.5)  # -0.5 a 0.5
                
                macd_score = macd_cross_score + macd_value_score + hist_score
                score += macd_score
                indicator_count += 1
        
        # Analizar EMA (cruces de medias móviles)
        if "ema" in indicators:
            ema_dict = indicators["ema"]
            if "ema_9" in ema_dict and "ema_20" in ema_dict:
                ema_9 = ema_dict["ema_9"].iloc[-1]
                ema_20 = ema_dict["ema_20"].iloc[-1]
                
                # EMA corta por encima de la larga es alcista
                ema_score = 0.7 if ema_9 > ema_20 else -0.7
                score += ema_score
                indicator_count += 1
            
            if "ema_50" in ema_dict and "ema_200" in ema_dict:
                ema_50 = ema_dict["ema_50"].iloc[-1]
                ema_200 = ema_dict["ema_200"].iloc[-1]
                
                # EMA 50 por encima de EMA 200 (Golden Cross) es fuertemente alcista
                ema_cross_score = 1.0 if ema_50 > ema_200 else -1.0
                score += ema_cross_score
                indicator_count += 1
        
        # Analizar Bandas de Bollinger
        if "bollinger_bands" in indicators:
            bb_dict = indicators["bollinger_bands"]
            if "upper" in bb_dict and "middle" in bb_dict and "lower" in bb_dict:
                last_close = None
                # Buscar la última columna 'close' o equivalente
                if "close" in indicators:
                    last_close = indicators["close"].iloc[-1]
                else:
                    # Intento obtener el precio de cierre de otra forma
                    for key, value in indicators.items():
                        if isinstance(value, pd.Series) and key.lower() in ["close", "price"]:
                            last_close = value.iloc[-1]
                            break
                
                if last_close is not None:
                    upper = bb_dict["upper"].iloc[-1]
                    middle = bb_dict["middle"].iloc[-1]
                    lower = bb_dict["lower"].iloc[-1]
                    
                    # Posición relativa dentro de las bandas
                    if upper != lower:  # Evitar división por cero
                        bb_pos = (last_close - lower) / (upper - lower)  # 0 a 1
                        bb_score = (bb_pos - 0.5) * 2  # -1 a 1
                    else:
                        bb_score = 0
                    
                    score += bb_score
                    indicator_count += 1
        
        # Añadir más indicadores según sea necesario
        
        # Calcular puntuación media
        if indicator_count > 0:
            return score / indicator_count
        else:
            return 0.0
    
    @log_exceptions(logger)
    @timing_decorator(logger=logger)
    def detect_divergences(
        self,
        data_dict: Dict[str, pd.DataFrame],
        indicators_dict: Dict[str, Dict[str, Dict[str, pd.Series]]],
        window: int = 5
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Detecta divergencias entre precio e indicadores.
        
        Args:
            data_dict: Diccionario de DataFrames por timeframe.
            indicators_dict: Diccionario de indicadores por timeframe.
            window: Ventana para buscar divergencias.
            
        Returns:
            Dict[str, List[Dict[str, Any]]]: Divergencias detectadas por timeframe.
        """
        try:
            if not data_dict or not indicators_dict:
                return {}
            
            # Inicializar resultado
            result = {}
            
            # Analizar cada timeframe
            for timeframe, indicators in indicators_dict.items():
                if timeframe not in data_dict:
                    continue
                
                price_data = data_dict[timeframe]
                result[timeframe] = []
                
                # Verificar que hay suficientes datos
                if len(price_data) < window + 1:
                    continue
                
                # Analizar RSI
                if "rsi" in indicators and "rsi" in indicators["rsi"]:
                    rsi_series = indicators["rsi"]["rsi"]
                    if len(rsi_series) >= window + 1:
                        # Detectar divergencia alcista (precio hace mínimos más bajos, RSI hace mínimos más altos)
                        price_min_idx = price_data["low"].iloc[-window:].idxmin()
                        price_min = price_data["low"].loc[price_min_idx]
                        prev_price_min_idx = price_data["low"].iloc[-2*window:-window].idxmin()
                        prev_price_min = price_data["low"].loc[prev_price_min_idx]
                        
                        rsi_at_price_min = rsi_series.loc[price_min_idx]
                        rsi_at_prev_price_min = rsi_series.loc[prev_price_min_idx]
                        
                        # Divergencia alcista: precio hace mínimos más bajos, RSI hace mínimos más altos
                        if price_min < prev_price_min and rsi_at_price_min > rsi_at_prev_price_min:
                            result[timeframe].append({
                                "type": "bullish",
                                "indicator": "rsi",
                                "description": "Divergencia alcista: el precio hace mínimos más bajos, pero el RSI hace mínimos más altos",
                                "current_price": price_data["close"].iloc[-1],
                                "current_rsi": rsi_series.iloc[-1],
                                "strength": min(1.0, abs(rsi_at_price_min - rsi_at_prev_price_min) / 20)
                            })
                        
                        # Detectar divergencia bajista (precio hace máximos más altos, RSI hace máximos más bajos)
                        price_max_idx = price_data["high"].iloc[-window:].idxmax()
                        price_max = price_data["high"].loc[price_max_idx]
                        prev_price_max_idx = price_data["high"].iloc[-2*window:-window].idxmax()
                        prev_price_max = price_data["high"].loc[prev_price_max_idx]
                        
                        rsi_at_price_max = rsi_series.loc[price_max_idx]
                        rsi_at_prev_price_max = rsi_series.loc[prev_price_max_idx]
                        
                        # Divergencia bajista: precio hace máximos más altos, RSI hace máximos más bajos
                        if price_max > prev_price_max and rsi_at_price_max < rsi_at_prev_price_max:
                            result[timeframe].append({
                                "type": "bearish",
                                "indicator": "rsi",
                                "description": "Divergencia bajista: el precio hace máximos más altos, pero el RSI hace máximos más bajos",
                                "current_price": price_data["close"].iloc[-1],
                                "current_rsi": rsi_series.iloc[-1],
                                "strength": min(1.0, abs(rsi_at_price_max - rsi_at_prev_price_max) / 20)
                            })
                
                # Analizar MACD (divergencias similares)
                if "macd" in indicators and "histogram" in indicators["macd"]:
                    macd_hist = indicators["macd"]["histogram"]
                    if len(macd_hist) >= window + 1:
                        # Implementar lógica similar a RSI para MACD
                        pass
                
                # Añadir más indicadores según sea necesario
            
            return result
        
        except Exception as e:
            self.logger.error(f"Error detectando divergencias: {e}")
            return {}
    
    @log_exceptions(logger)
    @timing_decorator(logger=logger)
    def detect_confirmations(
        self,
        indicators_dict: Dict[str, Dict[str, Dict[str, pd.Series]]],
        timeframe_pairs: List[Tuple[str, str]] = None
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Detecta confirmaciones entre diferentes timeframes.
        
        Args:
            indicators_dict: Diccionario de indicadores por timeframe.
            timeframe_pairs: Pares de timeframes a verificar (superior, inferior).
            
        Returns:
            Dict[str, List[Dict[str, Any]]]: Confirmaciones detectadas.
        """
        try:
            if not indicators_dict:
                return {}
            
            # Inicializar resultado
            result = {}
            
            # Si no se proporcionan pares de timeframes, crear pares sensatos
            if timeframe_pairs is None:
                available_timeframes = sorted(
                    indicators_dict.keys(),
                    key=lambda tf: self.timeframe_hierarchy.get(tf, 0)
                )
                
                timeframe_pairs = []
                for i in range(len(available_timeframes) - 1):
                    higher_tf = available_timeframes[i + 1]
                    lower_tf = available_timeframes[i]
                    timeframe_pairs.append((higher_tf, lower_tf))
            
            # Analizar cada par de timeframes
            for higher_tf, lower_tf in timeframe_pairs:
                if higher_tf not in indicators_dict or lower_tf not in indicators_dict:
                    continue
                
                pair_key = f"{higher_tf}_{lower_tf}"
                result[pair_key] = []
                
                higher_indicators = indicators_dict[higher_tf]
                lower_indicators = indicators_dict[lower_tf]
                
                # Verificar confirmación de tendencia en RSI
                if (
                    "rsi" in higher_indicators and "rsi" in higher_indicators["rsi"] and
                    "rsi" in lower_indicators and "rsi" in lower_indicators["rsi"]
                ):
                    higher_rsi = higher_indicators["rsi"]["rsi"].iloc[-1]
                    lower_rsi = lower_indicators["rsi"]["rsi"].iloc[-1]
                    
                    # Ambos RSI indican tendencia alcista
                    if higher_rsi > 50 and lower_rsi > 50:
                        result[pair_key].append({
                            "type": "bullish",
                            "indicator": "rsi",
                            "description": f"Confirmación alcista: RSI > 50 en {higher_tf} ({higher_rsi:.1f}) y {lower_tf} ({lower_rsi:.1f})",
                            "strength": min((higher_rsi - 50) / 20, 1.0) * min((lower_rsi - 50) / 20, 1.0)
                        })
                    
                    # Ambos RSI indican tendencia bajista
                    elif higher_rsi < 50 and lower_rsi < 50:
                        result[pair_key].append({
                            "type": "bearish",
                            "indicator": "rsi",
                            "description": f"Confirmación bajista: RSI < 50 en {higher_tf} ({higher_rsi:.1f}) y {lower_tf} ({lower_rsi:.1f})",
                            "strength": min((50 - higher_rsi) / 20, 1.0) * min((50 - lower_rsi) / 20, 1.0)
                        })
                
                # Verificar confirmación en MACD
                if (
                    "macd" in higher_indicators and "macd" in higher_indicators["macd"] and "signal" in higher_indicators["macd"] and
                    "macd" in lower_indicators and "macd" in lower_indicators["macd"] and "signal" in lower_indicators["macd"]
                ):
                    higher_macd = higher_indicators["macd"]["macd"].iloc[-1]
                    higher_signal = higher_indicators["macd"]["signal"].iloc[-1]
                    lower_macd = lower_indicators["macd"]["macd"].iloc[-1]
                    lower_signal = lower_indicators["macd"]["signal"].iloc[-1]
                    
                    # Ambos MACD por encima de la señal (alcista)
                    if higher_macd > higher_signal and lower_macd > lower_signal:
                        result[pair_key].append({
                            "type": "bullish",
                            "indicator": "macd",
                            "description": f"Confirmación alcista: MACD > Signal en {higher_tf} y {lower_tf}",
                            "strength": min(abs(higher_macd - higher_signal) * 100, 1.0) * min(abs(lower_macd - lower_signal) * 100, 1.0)
                        })
                    
                    # Ambos MACD por debajo de la señal (bajista)
                    elif higher_macd < higher_signal and lower_macd < lower_signal:
                        result[pair_key].append({
                            "type": "bearish",
                            "indicator": "macd",
                            "description": f"Confirmación bajista: MACD < Signal en {higher_tf} y {lower_tf}",
                            "strength": min(abs(higher_signal - higher_macd) * 100, 1.0) * min(abs(lower_signal - lower_macd) * 100, 1.0)
                        })
                
                # Añadir más indicadores según sea necesario
            
            return result
        
        except Exception as e:
            self.logger.error(f"Error detectando confirmaciones: {e}")
            return {}
    
    @log_exceptions(logger)
    @timing_decorator(logger=logger)
    def get_timeframe_strength(
        self,
        indicators_dict: Dict[str, Dict[str, Dict[str, pd.Series]]]
    ) -> Dict[str, float]:
        """
        Calcula la fuerza relativa de cada timeframe basada en volatilidad y volumen.
        
        Args:
            indicators_dict: Diccionario de indicadores por timeframe.
            
        Returns:
            Dict[str, float]: Fuerza relativa por timeframe.
        """
        try:
            if not indicators_dict:
                return {}
            
            # Inicializar resultado
            result = {}
            
            # Calcular fuerza para cada timeframe
            for timeframe, indicators in indicators_dict.items():
                # Inicializar fuerza en valor neutral
                strength = 1.0
                
                # Ajustar según ATR (volatilidad)
                if "atr" in indicators and "atr" in indicators["atr"]:
                    atr_series = indicators["atr"]["atr"]
                    if not atr_series.empty:
                        last_atr = atr_series.iloc[-1]
                        
                        # Calcular volatilidad relativa (normalizar ATR respecto al precio)
                        # Buscar precio de cierre
                        close_price = None
                        for key, value in indicators.items():
                            if isinstance(value, pd.DataFrame) and "close" in value.columns:
                                close_price = value["close"].iloc[-1]
                                break
                        
                        if close_price is not None and close_price > 0:
                            relative_volatility = last_atr / close_price
                            
                            # Ajustar fuerza según volatilidad
                            strength *= (1.0 + relative_volatility * 10)
                
                # Ajustar según volumen
                if "obv" in indicators and "obv" in indicators["obv"]:
                    obv_series = indicators["obv"]["obv"]
                    if len(obv_series) > 20:  # Suficientes datos para comparar
                        recent_obv = obv_series.iloc[-10:].mean()
                        previous_obv = obv_series.iloc[-20:-10].mean()
                        
                        if previous_obv != 0:
                            obv_change = (recent_obv - previous_obv) / abs(previous_obv)
                            
                            # Ajustar fuerza según cambio en volumen
                            strength *= (1.0 + min(abs(obv_change), 1.0))
                
                # Guardar resultado para este timeframe
                result[timeframe] = strength
            
            # Normalizar fuerzas para que sumen 1.0
            total_strength = sum(result.values())
            if total_strength > 0:
                for timeframe in result:
                    result[timeframe] /= total_strength
            
            return result
        
        except Exception as e:
            self.logger.error(f"Error calculando fuerza de timeframes: {e}")
            return {tf: 1.0 / len(indicators_dict) for tf in indicators_dict.keys()}
    
    @log_exceptions(logger)
    @timing_decorator(logger=logger)
    def synthesize_signals(
        self,
        trend_data: Dict[str, Dict[str, Any]],
        divergences: Dict[str, List[Dict[str, Any]]],
        confirmations: Dict[str, List[Dict[str, Any]]],
        timeframe_weights: Dict[str, float] = None
    ) -> Dict[str, Any]:
        """
        Sintetiza señales de múltiples timeframes en una única recomendación.
        
        Args:
            trend_data: Datos de tendencia por timeframe.
            divergences: Divergencias detectadas por timeframe.
            confirmations: Confirmaciones entre timeframes.
            timeframe_weights: Pesos para cada timeframe.
            
        Returns:
            Dict[str, Any]: Señal sintetizada.
        """
        try:
            # Inicializar resultado
            result = {
                "signal": "neutral",
                "confidence": 0.0,
                "description": "",
                "details": {
                    "trends": {},
                    "divergences": {},
                    "confirmations": {},
                }
            }
            
            # Usar pesos por defecto si no se proporcionan
            if timeframe_weights is None:
                timeframe_weights = self.timeframe_weights
            
            # Variables para cálculo
            bullish_score = 0.0
            bearish_score = 0.0
            neutral_score = 0.0
            total_weight = 0.0
            
            # Procesar datos de tendencia
            for symbol, data in trend_data.items():
                if "trend" in data and "strength" in data:
                    trend = data["trend"]
                    strength = data["strength"]
                    
                    if trend == "bullish":
                        bullish_score += strength
                    elif trend == "bearish":
                        bearish_score += strength
                    else:
                        neutral_score += strength
                
                # Guardar detalles
                result["details"]["trends"][symbol] = {
                    "trend": data.get("trend"),
                    "strength": data.get("strength")
                }
            
            # Procesar divergencias
            for timeframe, divs in divergences.items():
                weight = timeframe_weights.get(timeframe, 1.0)
                bullish_divs = [d for d in divs if d.get("type") == "bullish"]
                bearish_divs = [d for d in divs if d.get("type") == "bearish"]
                
                # Ajustar puntuaciones según divergencias
                for div in bullish_divs:
                    bullish_score += div.get("strength", 0.5) * weight * 0.3  # Peso menor que tendencia
                
                for div in bearish_divs:
                    bearish_score += div.get("strength", 0.5) * weight * 0.3
                
                # Guardar detalles
                result["details"]["divergences"][timeframe] = {
                    "bullish_count": len(bullish_divs),
                    "bearish_count": len(bearish_divs)
                }
            
            # Procesar confirmaciones
            for pair, confs in confirmations.items():
                bullish_confs = [c for c in confs if c.get("type") == "bullish"]
                bearish_confs = [c for c in confs if c.get("type") == "bearish"]
                
                # Ajustar puntuaciones según confirmaciones
                for conf in bullish_confs:
                    bullish_score += conf.get("strength", 0.5) * 0.5  # Peso importante
                
                for conf in bearish_confs:
                    bearish_score += conf.get("strength", 0.5) * 0.5
                
                # Guardar detalles
                result["details"]["confirmations"][pair] = {
                    "bullish_count": len(bullish_confs),
                    "bearish_count": len(bearish_confs)
                }
            
            # Normalizar puntuaciones
            total_score = bullish_score + bearish_score + neutral_score
            if total_score > 0:
                bullish_score /= total_score
                bearish_score /= total_score
                neutral_score /= total_score
            
            # Determinar señal final
            if bullish_score > 0.6 and bullish_score > bearish_score + 0.2:
                result["signal"] = "buy"
                result["confidence"] = bullish_score
                result["description"] = "Señal de compra basada en análisis multi-timeframe"
            elif bearish_score > 0.6 and bearish_score > bullish_score + 0.2:
                result["signal"] = "sell"
                result["confidence"] = bearish_score
                result["description"] = "Señal de venta basada en análisis multi-timeframe"
            else:
                result["signal"] = "neutral"
                result["confidence"] = neutral_score
                result["description"] = "Sin señal clara en análisis multi-timeframe"
            
            # Añadir puntuaciones a detalles
            result["details"]["bullish_score"] = bullish_score
            result["details"]["bearish_score"] = bearish_score
            result["details"]["neutral_score"] = neutral_score
            
            return result
        
        except Exception as e:
            self.logger.error(f"Error sintetizando señales: {e}")
            return {
                "signal": "neutral",
                "confidence": 0.0,
                "description": f"Error en síntesis: {str(e)}",
                "details": {}
            }
    
    @log_exceptions(logger)
    @timing_decorator(logger=logger)
    def full_multi_timeframe_analysis(
        self,
        data_dict: Dict[str, pd.DataFrame],
        symbol: str = "default"
    ) -> Dict[str, Any]:
        """
        Realiza un análisis completo de múltiples timeframes.
        
        Args:
            data_dict: Diccionario de DataFrames por timeframe.
            symbol: Símbolo del activo.
            
        Returns:
            Dict[str, Any]: Análisis completo.
        """
        try:
            if not data_dict:
                return {"error": "No hay datos disponibles"}
            
            # Calcular indicadores
            indicators_dict = self.calculate_indicators(data_dict)
            
            # Calcular fuerza de timeframes
            timeframe_weights = self.get_timeframe_strength(indicators_dict)
            
            # Detectar tendencia
            trend_data = self.detect_trend(indicators_dict, timeframe_weights)
            
            # Detectar divergencias
            divergences = self.detect_divergences(data_dict, indicators_dict)
            
            # Detectar confirmaciones
            confirmations = self.detect_confirmations(indicators_dict)
            
            # Sintetizar señales
            signal = self.synthesize_signals(trend_data, divergences, confirmations, timeframe_weights)
            
            # Crear resultado final
            result = {
                "symbol": symbol,
                "signal": signal["signal"],
                "confidence": signal["confidence"],
                "description": signal["description"],
                "trends": trend_data,
                "divergences": divergences,
                "confirmations": confirmations,
                "timeframe_weights": timeframe_weights,
                "timestamp": pd.Timestamp.now().timestamp()
            }
            
            return result
        
        except Exception as e:
            self.logger.error(f"Error en análisis multi-timeframe completo: {e}")
            return {
                "symbol": symbol,
                "signal": "error",
                "confidence": 0.0,
                "description": f"Error en análisis: {str(e)}",
                "timestamp": pd.Timestamp.now().timestamp()
            }