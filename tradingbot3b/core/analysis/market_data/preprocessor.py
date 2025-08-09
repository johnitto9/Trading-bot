"""
Módulo para preprocesamiento de datos de mercado.
"""

import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Union, Optional, Any
from sklearn.preprocessing import StandardScaler, MinMaxScaler, RobustScaler
from statsmodels.tsa.stattools import adfuller
from scipy import stats

logger = logging.getLogger(__name__)

class MarketDataPreprocessor:
    """
    Preprocesamiento de datos de mercado para análisis y machine learning.
    
    Proporciona funcionalidades para normalización, manejo de outliers,
    imputación de valores faltantes, y otras transformaciones.
    """
    
    def __init__(self):
        """Inicializa el preprocesador de datos de mercado."""
        # Almacenamiento de scalers por símbolo y timeframe
        self.scalers: Dict[str, Dict[str, Dict[str, Any]]] = {}
        
        # Estadísticas por símbolo y timeframe
        self.statistics: Dict[str, Dict[str, Dict[str, Any]]] = {}
        
        # Configuración de parámetros
        self.outlier_std_threshold = 3.0  # Umbral para detección de outliers
        self.zscore_threshold = 3.0       # Umbral Z-score para outliers
        
        logger.info("Preprocesador de datos de mercado inicializado")
    
    def normalize(
        self, 
        data: Union[pd.DataFrame, np.ndarray], 
        method: str = "standard",
        feature_range: Tuple[float, float] = (0, 1),
        columns: Optional[List[str]] = None,
        fit: bool = True,
        symbol: Optional[str] = None,
        timeframe: Optional[str] = None
    ) -> Union[pd.DataFrame, np.ndarray]:
        """
        Normaliza datos de mercado.
        
        Args:
            data: DataFrame o array a normalizar.
            method: Método de normalización ('standard', 'minmax', 'robust').
            feature_range: Rango de valores para normalización MinMax.
            columns: Columnas específicas a normalizar (para DataFrames).
            fit: Si se debe ajustar el scaler o usar uno existente.
            symbol: Símbolo para identificar el scaler en caché.
            timeframe: Timeframe para identificar el scaler en caché.
            
        Returns:
            Union[pd.DataFrame, np.ndarray]: Datos normalizados.
        """
        try:
            # Verificar tipo de datos
            is_dataframe = isinstance(data, pd.DataFrame)
            
            # Si es un DataFrame, determinar las columnas a normalizar
            if is_dataframe:
                if columns is None:
                    # Normalizar solo columnas numéricas
                    columns = data.select_dtypes(include=[np.number]).columns.tolist()
                    
                    # Excluir columnas de timestamp si existen
                    exclude_cols = ["timestamp", "time", "date", "datetime"]
                    columns = [col for col in columns if col.lower() not in exclude_cols]
                
                # Extraer datos a normalizar
                data_to_normalize = data[columns].values
            else:
                data_to_normalize = data
            
            # Manejar casos de datos vacíos
            if len(data_to_normalize) == 0:
                logger.warning("No hay datos para normalizar")
                return data
            
            # Determinar clave para el scaler
            scaler_key = "default"
            if symbol and timeframe:
                # Inicializar estructura para el símbolo si no existe
                if symbol not in self.scalers:
                    self.scalers[symbol] = {}
                
                # Inicializar estructura para el timeframe si no existe
                if timeframe not in self.scalers[symbol]:
                    self.scalers[symbol][timeframe] = {}
                
                scaler_key = f"{method}"
            
            # Inicializar/obtener scaler según el método
            scaler = None
            if fit:
                # Crear nuevo scaler
                if method == "standard":
                    scaler = StandardScaler()
                elif method == "minmax":
                    scaler = MinMaxScaler(feature_range=feature_range)
                elif method == "robust":
                    scaler = RobustScaler()
                else:
                    raise ValueError(f"Método de normalización no soportado: {method}")
                
                # Ajustar scaler
                scaler.fit(data_to_normalize)
                
                # Guardar en caché si se especifica símbolo y timeframe
                if symbol and timeframe:
                    self.scalers[symbol][timeframe][scaler_key] = scaler
            else:
                # Usar scaler existente si está disponible
                if symbol and timeframe and scaler_key in self.scalers.get(symbol, {}).get(timeframe, {}):
                    scaler = self.scalers[symbol][timeframe][scaler_key]
                else:
                    logger.warning(f"No se encontró scaler existente para {symbol}_{timeframe}_{scaler_key}, ajustando nuevo scaler")
                    # Crear y ajustar nuevo scaler
                    if method == "standard":
                        scaler = StandardScaler()
                    elif method == "minmax":
                        scaler = MinMaxScaler(feature_range=feature_range)
                    elif method == "robust":
                        scaler = RobustScaler()
                    else:
                        raise ValueError(f"Método de normalización no soportado: {method}")
                    
                    scaler.fit(data_to_normalize)
                    
                    # Guardar en caché si se especifica símbolo y timeframe
                    if symbol and timeframe:
                        self.scalers[symbol][timeframe][scaler_key] = scaler
            
            # Aplicar normalización
            normalized_data = scaler.transform(data_to_normalize)
            
            # Devolver en el mismo formato que se recibió
            if is_dataframe:
                result = data.copy()
                result[columns] = normalized_data
                return result
            else:
                return normalized_data
            
        except Exception as e:
            logger.error(f"Error normalizando datos: {e}")
            # Devolver datos originales en caso de error
            return data
    
    def remove_outliers(
        self, 
        data: pd.DataFrame, 
        columns: Optional[List[str]] = None,
        method: str = "zscore",
        threshold: Optional[float] = None,
        replace_with: str = "nan"
    ) -> pd.DataFrame:
        """
        Detecta y elimina/reemplaza outliers en los datos.
        
        Args:
            data: DataFrame con datos.
            columns: Columnas específicas a procesar.
            method: Método de detección de outliers ('zscore', 'iqr', 'std').
            threshold: Umbral para detección de outliers.
            replace_with: Cómo reemplazar outliers ('nan', 'mean', 'median', 'winsorize').
            
        Returns:
            pd.DataFrame: Datos sin outliers.
        """
        try:
            if len(data) == 0:
                return data
            
            # Crear copia para no modificar original
            result = data.copy()
            
            # Determinar columnas a procesar
            if columns is None:
                # Procesar solo columnas numéricas
                columns = result.select_dtypes(include=[np.number]).columns.tolist()
                
                # Excluir columnas de timestamp si existen
                exclude_cols = ["timestamp", "time", "date", "datetime"]
                columns = [col for col in columns if col.lower() not in exclude_cols]
            
            # Aplicar método de detección de outliers
            for column in columns:
                # Ignorar columnas con todos NaN
                if result[column].isna().all():
                    continue
                
                # Detectar outliers según el método
                if method == "zscore":
                    zscore_threshold = threshold if threshold is not None else self.zscore_threshold
                    z_scores = np.abs(stats.zscore(result[column].fillna(result[column].median())))
                    outliers = z_scores > zscore_threshold
                
                elif method == "iqr":
                    q1 = result[column].quantile(0.25)
                    q3 = result[column].quantile(0.75)
                    iqr = q3 - q1
                    iqr_threshold = threshold if threshold is not None else 1.5
                    lower_bound = q1 - iqr_threshold * iqr
                    upper_bound = q3 + iqr_threshold * iqr
                    outliers = (result[column] < lower_bound) | (result[column] > upper_bound)
                
                elif method == "std":
                    std_threshold = threshold if threshold is not None else self.outlier_std_threshold
                    mean = result[column].mean()
                    std = result[column].std()
                    lower_bound = mean - std_threshold * std
                    upper_bound = mean + std_threshold * std
                    outliers = (result[column] < lower_bound) | (result[column] > upper_bound)
                
                else:
                    raise ValueError(f"Método de detección de outliers no soportado: {method}")
                
                # Reemplazar outliers según la opción
                if replace_with == "nan":
                    result.loc[outliers, column] = np.nan
                
                elif replace_with == "mean":
                    # Calcular media excluyendo outliers
                    mean_value = result.loc[~outliers, column].mean()
                    result.loc[outliers, column] = mean_value
                
                elif replace_with == "median":
                    # Calcular mediana excluyendo outliers
                    median_value = result.loc[~outliers, column].median()
                    result.loc[outliers, column] = median_value
                
                elif replace_with == "winsorize":
                    # Aplicar winsorización
                    if method == "zscore":
                        # Para Z-score, ajustar a los límites de +/- threshold
                        mean = result[column].mean()
                        std = result[column].std()
                        zscore_threshold = threshold if threshold is not None else self.zscore_threshold
                        lower_bound = mean - zscore_threshold * std
                        upper_bound = mean + zscore_threshold * std
                    
                    elif method == "iqr":
                        # Para IQR, ajustar a los límites de Q1-IQR y Q3+IQR
                        q1 = result[column].quantile(0.25)
                        q3 = result[column].quantile(0.75)
                        iqr = q3 - q1
                        iqr_threshold = threshold if threshold is not None else 1.5
                        lower_bound = q1 - iqr_threshold * iqr
                        upper_bound = q3 + iqr_threshold * iqr
                    
                    elif method == "std":
                        # Para STD, ajustar a los límites de mean +/- threshold*std
                        mean = result[column].mean()
                        std = result[column].std()
                        std_threshold = threshold if threshold is not None else self.outlier_std_threshold
                        lower_bound = mean - std_threshold * std
                        upper_bound = mean + std_threshold * std
                    
                    # Aplicar límites
                    result[column] = result[column].clip(lower=lower_bound, upper=upper_bound)
                
                else:
                    raise ValueError(f"Método de reemplazo de outliers no soportado: {replace_with}")
                
                # Registrar número de outliers detectados
                num_outliers = outliers.sum()
                if num_outliers > 0:
                    logger.debug(f"Detectados {num_outliers} outliers en columna {column} usando método {method}")
            
            return result
        
        except Exception as e:
            logger.error(f"Error removiendo outliers: {e}")
            # Devolver datos originales en caso de error
            return data
    
    def impute_missing_values(
        self, 
        data: pd.DataFrame, 
        columns: Optional[List[str]] = None,
        method: str = "ffill"
    ) -> pd.DataFrame:
        """
        Imputa valores faltantes en los datos.
        
        Args:
            data: DataFrame con datos.
            columns: Columnas específicas a procesar.
            method: Método de imputación ('ffill', 'bfill', 'mean', 'median', 'interpolate').
            
        Returns:
            pd.DataFrame: Datos con valores imputados.
        """
        try:
            if len(data) == 0:
                return data
            
            # Crear copia para no modificar original
            result = data.copy()
            
            # Determinar columnas a procesar
            if columns is None:
                # Procesar solo columnas con valores faltantes
                columns = [col for col in result.columns if result[col].isna().any()]
            
            # Métodos de imputación más simples
            if method in ["ffill", "bfill", "interpolate"]:
                if method == "ffill":
                    result[columns] = result[columns].fillna(method="ffill")
                    # Para los primeros valores que pueden seguir siendo NaN
                    result[columns] = result[columns].fillna(method="bfill")
                
                elif method == "bfill":
                    result[columns] = result[columns].fillna(method="bfill")
                    # Para los últimos valores que pueden seguir siendo NaN
                    result[columns] = result[columns].fillna(method="ffill")
                
                elif method == "interpolate":
                    result[columns] = result[columns].interpolate(method="linear")
                    # Para extremos que pueden seguir siendo NaN
                    result[columns] = result[columns].fillna(method="ffill").fillna(method="bfill")
            
            # Métodos basados en estadísticas
            elif method in ["mean", "median"]:
                for column in columns:
                    if method == "mean":
                        fill_value = result[column].mean()
                    else:  # median
                        fill_value = result[column].median()
                    
                    result[column] = result[column].fillna(fill_value)
            
            else:
                raise ValueError(f"Método de imputación no soportado: {method}")
            
            return result
        
        except Exception as e:
            logger.error(f"Error imputando valores faltantes: {e}")
            # Devolver datos originales en caso de error
            return data
    
    def add_features(
        self, 
        data: pd.DataFrame, 
        features: List[str],
        window_sizes: Optional[List[int]] = None
    ) -> pd.DataFrame:
        """
        Añade características derivadas a los datos.
        
        Args:
            data: DataFrame con datos.
            features: Lista de características a añadir ('returns', 'log_returns', 'momentum', 'volatility', etc.).
            window_sizes: Tamaños de ventana para características que requieren ventanas temporales.
            
        Returns:
            pd.DataFrame: Datos con nuevas características.
        """
        try:
            if len(data) == 0:
                return data
            
            # Crear copia para no modificar original
            result = data.copy()
            
            # Verificar si hay columna 'close' o equivalente
            price_col = None
            for col in ["close", "Close", "price", "Price"]:
                if col in result.columns:
                    price_col = col
                    break
            
            if price_col is None and ("returns" in features or "log_returns" in features or "momentum" in features or "volatility" in features):
                raise ValueError("Se requiere columna 'close' o equivalente para calcular retornos, momentum o volatilidad")
            
            # Definir tamaños de ventana por defecto si no se proporcionan
            if window_sizes is None:
                window_sizes = [5, 10, 20]
            
            # Añadir características solicitadas
            for feature in features:
                if feature == "returns":
                    # Retornos simples
                    result["returns"] = result[price_col].pct_change()
                
                elif feature == "log_returns":
                    # Retornos logarítmicos
                    result["log_returns"] = np.log(result[price_col] / result[price_col].shift(1))
                
                elif feature == "momentum":
                    # Momentum en diferentes ventanas temporales
                    for window in window_sizes:
                        result[f"momentum_{window}"] = result[price_col].pct_change(window)
                
                elif feature == "volatility":
                    # Volatilidad en diferentes ventanas temporales
                    for window in window_sizes:
                        result[f"volatility_{window}"] = result[price_col].pct_change().rolling(window=window).std()
                
                elif feature == "rsi":
                    # RSI en diferentes ventanas temporales
                    for window in window_sizes:
                        delta = result[price_col].diff()
                        gain = delta.where(delta > 0, 0)
                        loss = -delta.where(delta < 0, 0)
                        avg_gain = gain.rolling(window=window).mean()
                        avg_loss = loss.rolling(window=window).mean()
                        rs = avg_gain / avg_loss
                        result[f"rsi_{window}"] = 100 - (100 / (1 + rs))
                
                elif feature == "ma_crossover":
                    # Cruces de medias móviles
                    for fast_window, slow_window in zip(window_sizes[:-1], window_sizes[1:]):
                        fast_ma = result[price_col].rolling(window=fast_window).mean()
                        slow_ma = result[price_col].rolling(window=slow_window).mean()
                        result[f"ma_crossover_{fast_window}_{slow_window}"] = (fast_ma > slow_ma).astype(int)
                
                elif feature == "bollinger":
                    # Bandas de Bollinger
                    for window in window_sizes:
                        ma = result[price_col].rolling(window=window).mean()
                        std = result[price_col].rolling(window=window).std()
                        result[f"bollinger_upper_{window}"] = ma + 2 * std
                        result[f"bollinger_lower_{window}"] = ma - 2 * std
                        # Posición relativa dentro de las bandas (0-1)
                        result[f"bollinger_pos_{window}"] = (result[price_col] - result[f"bollinger_lower_{window}"]) / (result[f"bollinger_upper_{window}"] - result[f"bollinger_lower_{window}"])
                
                elif feature == "seasonal":
                    # Características de estacionalidad
                    if "timestamp" in result.columns:
                        # Convertir timestamp a datetime si es necesario
                        if isinstance(result["timestamp"].iloc[0], (int, float)):
                            timestamp_series = pd.to_datetime(result["timestamp"], unit="ms")
                        else:
                            timestamp_series = pd.to_datetime(result["timestamp"])
                        
                        # Características de tiempo
                        result["hour"] = timestamp_series.dt.hour
                        result["day_of_week"] = timestamp_series.dt.dayofweek
                        result["day_of_month"] = timestamp_series.dt.day
                        result["month"] = timestamp_series.dt.month
                        
                        # One-hot encoding de características cíclicas
                        for cycle, max_val in [("hour", 24), ("day_of_week", 7), ("month", 12)]:
                            result[f"{cycle}_sin"] = np.sin(2 * np.pi * result[cycle] / max_val)
                            result[f"{cycle}_cos"] = np.cos(2 * np.pi * result[cycle] / max_val)
                
                elif feature == "stationarity":
                    # Transformaciones para estacionariedad
                    if len(result) > 20:  # Necesitamos suficientes datos
                        # Diferenciación
                        result["diff_1"] = result[price_col].diff()
                        
                        # Probar estacionariedad
                        try:
                            adf_result = adfuller(result[price_col].dropna())
                            is_stationary = adf_result[1] < 0.05  # p-value < 0.05 indica estacionariedad
                            
                            # Si no es estacionario, añadir segunda diferenciación
                            if not is_stationary:
                                result["diff_2"] = result[price_col].diff().diff()
                        except:
                            # En caso de error, añadir segunda diferenciación por si acaso
                            result["diff_2"] = result[price_col].diff().diff()
                
                elif feature == "volume_derived":
                    # Características derivadas del volumen
                    if "volume" in result.columns:
                        # Normalizar volumen
                        for window in window_sizes:
                            result[f"volume_sma_{window}"] = result["volume"].rolling(window=window).mean()
                            result[f"volume_ratio_{window}"] = result["volume"] / result[f"volume_sma_{window}"]
                        
                        # Acumulación/distribución
                        if all(col in result.columns for col in ["high", "low", "close"]):
                            mfm = ((result["close"] - result["low"]) - (result["high"] - result["close"])) / (result["high"] - result["low"])
                            mfm = mfm.replace([np.inf, -np.inf], np.nan).fillna(0)
                            mfv = mfm * result["volume"]
                            result["mfi_volume"] = mfv.cumsum()
                
                else:
                    logger.warning(f"Característica no reconocida: {feature}")
            
            return result
        
        except Exception as e:
            logger.error(f"Error añadiendo características: {e}")
            # Devolver datos originales en caso de error
            return data
    
    def standardize_timeframes(
        self, 
        data_dict: Dict[str, pd.DataFrame],
        method: str = "ffill"
    ) -> Dict[str, pd.DataFrame]:
        """
        Estandariza múltiples timeframes a la misma escala temporal.
        
        Args:
            data_dict: Diccionario de DataFrames por timeframe.
            method: Método de imputación para valores faltantes.
            
        Returns:
            Dict[str, pd.DataFrame]: Diccionario de DataFrames estandarizados.
        """
        try:
            if not data_dict:
                return {}
            
            # Encontrar el timeframe más corto (mayor frecuencia)
            min_timeframe = min(data_dict.keys(), key=lambda x: self._timeframe_to_minutes(x))
            min_df = data_dict[min_timeframe]
            
            # Asegurar que todos los DataFrames tengan columna de timestamp
            for tf, df in data_dict.items():
                if "timestamp" not in df.columns:
                    logger.warning(f"DataFrame para timeframe {tf} no tiene columna 'timestamp'")
                    return data_dict  # Devolver sin cambios
            
            # Crear un rango completo de timestamps
            all_timestamps = pd.Series(dtype=int)
            for df in data_dict.values():
                all_timestamps = pd.concat([all_timestamps, pd.Series(df["timestamp"])])
            
            all_timestamps = all_timestamps.sort_values().drop_duplicates().reset_index(drop=True)
            
            # Reindexar cada DataFrame
            result = {}
            for tf, df in data_dict.items():
                # Crear nuevo DataFrame con todos los timestamps
                new_df = pd.DataFrame({"timestamp": all_timestamps})
                
                # Fusionar con datos originales
                merged_df = pd.merge(new_df, df, on="timestamp", how="left")
                
                # Imputar valores faltantes
                if method == "ffill":
                    merged_df = merged_df.fillna(method="ffill")
                    # Para los primeros valores que pueden seguir siendo NaN
                    merged_df = merged_df.fillna(method="bfill")
                elif method == "bfill":
                    merged_df = merged_df.fillna(method="bfill")
                    # Para los últimos valores que pueden seguir siendo NaN
                    merged_df = merged_df.fillna(method="ffill")
                elif method == "interpolate":
                    for col in merged_df.columns:
                        if col != "timestamp":
                            merged_df[col] = merged_df[col].interpolate(method="linear")
                    # Para extremos que pueden seguir siendo NaN
                    merged_df = merged_df.fillna(method="ffill").fillna(method="bfill")
                
                result[tf] = merged_df
            
            return result
        
        except Exception as e:
            logger.error(f"Error estandarizando timeframes: {e}")
            # Devolver datos originales en caso de error
            return data_dict
    
    def _timeframe_to_minutes(self, timeframe: str) -> int:
        """
        Convierte un timeframe a minutos.
        
        Args:
            timeframe: Timeframe en formato string (ej. "1m", "1h", "1d").
            
        Returns:
            int: Timeframe en minutos.
        """
        unit = timeframe[-1].lower()
        value = int(timeframe[:-1])
        
        if unit == "m":
            return value
        elif unit == "h":
            return value * 60
        elif unit == "d":
            return value * 24 * 60
        else:
            raise ValueError(f"Unidad de timeframe no soportada: {unit}")
    
    def calculate_statistics(
        self, 
        data: pd.DataFrame,
        columns: Optional[List[str]] = None,
        symbol: Optional[str] = None,
        timeframe: Optional[str] = None
    ) -> Dict[str, Dict[str, float]]:
        """
        Calcula estadísticas descriptivas de los datos.
        
        Args:
            data: DataFrame con datos.
            columns: Columnas específicas a procesar.
            symbol: Símbolo para identificar estadísticas en caché.
            timeframe: Timeframe para identificar estadísticas en caché.
            
        Returns:
            Dict[str, Dict[str, float]]: Estadísticas por columna.
        """
        try:
            if len(data) == 0:
                return {}
            
            # Determinar columnas a procesar
            if columns is None:
                # Procesar solo columnas numéricas
                columns = data.select_dtypes(include=[np.number]).columns.tolist()
                
                # Excluir columnas de timestamp si existen
                exclude_cols = ["timestamp", "time", "date", "datetime"]
                columns = [col for col in columns if col.lower() not in exclude_cols]
            
            # Calcular estadísticas por columna
            stats = {}
            for column in columns:
                col_stats = {
                    "mean": data[column].mean(),
                    "median": data[column].median(),
                    "std": data[column].std(),
                    "min": data[column].min(),
                    "max": data[column].max(),
                    "q1": data[column].quantile(0.25),
                    "q3": data[column].quantile(0.75),
                    "kurtosis": data[column].kurtosis(),
                    "skew": data[column].skew()
                }
                
                # Añadir IQR
                col_stats["iqr"] = col_stats["q3"] - col_stats["q1"]
                
                stats[column] = col_stats
            
            # Guardar estadísticas en caché si se proporciona símbolo y timeframe
            if symbol and timeframe:
                if symbol not in self.statistics:
                    self.statistics[symbol] = {}
                
                if timeframe not in self.statistics[symbol]:
                    self.statistics[symbol][timeframe] = {}
                
                self.statistics[symbol][timeframe] = stats
            
            return stats
        
        except Exception as e:
            logger.error(f"Error calculando estadísticas: {e}")
            return {}
    
    def rolling_normalization(
        self, 
        data: pd.DataFrame,
        window: int = 200,
        method: str = "standard",
        columns: Optional[List[str]] = None
    ) -> pd.DataFrame:
        """
        Aplica normalización con ventana móvil.
        
        Args:
            data: DataFrame con datos.
            window: Tamaño de la ventana móvil.
            method: Método de normalización ('standard', 'minmax', 'robust').
            columns: Columnas específicas a normalizar.
            
        Returns:
            pd.DataFrame: Datos normalizados con ventana móvil.
        """
        try:
            if len(data) == 0:
                return data
            
            # Crear copia para no modificar original
            result = data.copy()
            
            # Determinar columnas a normalizar
            if columns is None:
                # Normalizar solo columnas numéricas
                columns = data.select_dtypes(include=[np.number]).columns.tolist()
                
                # Excluir columnas de timestamp si existen
                exclude_cols = ["timestamp", "time", "date", "datetime"]
                columns = [col for col in columns if col.lower() not in exclude_cols]
            
            # Normalizar cada columna
            for column in columns:
                normalized_values = []
                
                for i in range(len(data)):
                    # Determinar índices de la ventana
                    start_idx = max(0, i - window + 1)
                    end_idx = i + 1
                    
                    # Obtener datos de la ventana
                    window_data = data[column].iloc[start_idx:end_idx].values.reshape(-1, 1)
                    
                    # Crear y ajustar scaler
                    if method == "standard":
                        scaler = StandardScaler()
                    elif method == "minmax":
                        scaler = MinMaxScaler()
                    elif method == "robust":
                        scaler = RobustScaler()
                    else:
                        raise ValueError(f"Método de normalización no soportado: {method}")
                    
                    scaler.fit(window_data)
                    
                    # Normalizar valor actual
                    current_value = data[column].iloc[i]
                    normalized_value = scaler.transform([[current_value]])[0][0]
                    normalized_values.append(normalized_value)
                
                # Reemplazar columna con valores normalizados
                result[column] = normalized_values
            
            return result
        
        except Exception as e:
            logger.error(f"Error aplicando normalización con ventana móvil: {e}")
            # Devolver datos originales en caso de error
            return data
    
    def detect_change_points(
        self, 
        data: pd.DataFrame,
        column: str,
        method: str = "pelt",
        penalty: Optional[float] = None
    ) -> List[int]:
        """
        Detecta puntos de cambio en una serie temporal.
        
        Args:
            data: DataFrame con datos.
            column: Columna a analizar.
            method: Método de detección ('pelt', 'binseg', 'window').
            penalty: Penalización para sobreajuste (opcional).
            
        Returns:
            List[int]: Índices de los puntos de cambio.
        """
        try:
            import ruptures as rpt
            
            if len(data) < 10:
                return []
            
            # Obtener datos
            series = data[column].values
            
            # Determinar penalización por defecto si no se proporciona
            if penalty is None:
                penalty = np.log(len(series)) * 0.05  # BIC like
            
            # Aplicar método de detección
            if method == "pelt":
                algo = rpt.Pelt(model="rbf").fit(series)
                change_points = algo.predict(pen=penalty)
            elif method == "binseg":
                algo = rpt.Binseg(model="rbf").fit(series)
                change_points = algo.predict(n_bkps=5)  # Número estimado de cambios
            elif method == "window":
                algo = rpt.Window(model="rbf").fit(series)
                change_points = algo.predict(n_bkps=5)  # Número estimado de cambios
            else:
                raise ValueError(f"Método de detección no soportado: {method}")
            
            # Eliminar el último punto (que es el final de la serie)
            if change_points and change_points[-1] == len(series):
                change_points = change_points[:-1]
            
            return change_points
        
        except ImportError:
            logger.warning("Se requiere el paquete 'ruptures' para detección de puntos de cambio")
            return []
        except Exception as e:
            logger.error(f"Error detectando puntos de cambio: {e}")
            return []