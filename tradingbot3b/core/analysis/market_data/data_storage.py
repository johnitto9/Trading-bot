"""
Módulo para almacenamiento y gestión eficiente de datos de mercado.
"""

import os
import json
import pickle
import logging
import time
from pathlib import Path
from typing import Dict, List, Optional, Any, Union, Tuple
import sqlite3
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import pytz
import hashlib

logger = logging.getLogger(__name__)

class MarketDataStorage:
    """
    Gestiona el almacenamiento eficiente de datos históricos de mercado.
    
    Soporta múltiples formatos (SQLite, Parquet, Pickle) y compresión.
    """
    
    def __init__(self, base_path: str = None, format: str = "sqlite"):
        """
        Inicializa el almacenamiento de datos de mercado.
        
        Args:
            base_path: Ruta base para almacenamiento. Si es None, se usa './data'.
            format: Formato de almacenamiento ('sqlite', 'parquet', 'pickle').
        """
        self.base_path = base_path or "./data"
        self.format = format.lower()
        
        # Validar formato
        if self.format not in ["sqlite", "parquet", "pickle"]:
            raise ValueError(f"Formato no soportado: {format}")
        
        # Crear estructura de directorios
        Path(self.base_path).mkdir(parents=True, exist_ok=True)
        
        # Inicializar conexiones/recursos según formato
        if self.format == "sqlite":
            self.db_path = os.path.join(self.base_path, "market_data.db")
            self._initialize_sqlite_db()
        
        # Caché en memoria para datos frecuentemente accedidos
        self.cache: Dict[str, Dict[str, Any]] = {}
        self.cache_ttl = 3600  # 1 hora
        self.cache_times: Dict[str, float] = {}
        
        # Estadísticas de acceso
        self.access_stats: Dict[str, Dict[str, int]] = {}
        
        logger.info(f"Almacenamiento de datos inicializado en {self.base_path} usando formato {self.format}")
    
    def _initialize_sqlite_db(self):
        """Inicializa la base de datos SQLite."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Crear tabla para datos OHLCV
            cursor.execute('''
            CREATE TABLE IF NOT EXISTS ohlcv (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                timestamp INTEGER NOT NULL,
                open REAL NOT NULL,
                high REAL NOT NULL,
                low REAL NOT NULL,
                close REAL NOT NULL,
                volume REAL NOT NULL,
                UNIQUE(symbol, timeframe, timestamp)
            )
            ''')
            
            # Crear índices para búsqueda rápida
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_symbol_timeframe ON ohlcv (symbol, timeframe)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_timestamp ON ohlcv (timestamp)')
            
            # Tabla para indicadores técnicos
            cursor.execute('''
            CREATE TABLE IF NOT EXISTS indicators (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                timestamp INTEGER NOT NULL,
                indicator TEXT NOT NULL,
                value REAL NOT NULL,
                UNIQUE(symbol, timeframe, timestamp, indicator)
            )
            ''')
            
            # Crear índices para búsqueda rápida
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_indicator ON indicators (symbol, timeframe, indicator)')
            
            # Tabla para metadatos
            cursor.execute('''
            CREATE TABLE IF NOT EXISTS metadata (
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                last_update INTEGER NOT NULL,
                first_timestamp INTEGER NOT NULL,
                last_timestamp INTEGER NOT NULL,
                count INTEGER NOT NULL,
                PRIMARY KEY (symbol, timeframe)
            )
            ''')
            
            conn.commit()
            conn.close()
            
            logger.info(f"Base de datos SQLite inicializada en {self.db_path}")
        
        except Exception as e:
            logger.error(f"Error inicializando base de datos SQLite: {e}")
            raise
    
    def _get_timeframe_milliseconds(self, timeframe: str) -> int:
        """
        Convierte un timeframe en milisegundos.
        
        Args:
            timeframe: Timeframe en formato string (ej. "1m", "1h", "1d").
            
        Returns:
            int: Timeframe en milisegundos.
        """
        unit = timeframe[-1]
        value = int(timeframe[:-1])
        
        if unit == "m":
            return value * 60 * 1000
        elif unit == "h":
            return value * 60 * 60 * 1000
        elif unit == "d":
            return value * 24 * 60 * 60 * 1000
        else:
            raise ValueError(f"Unidad de timeframe no soportada: {unit}")
    
    def _generate_cache_key(self, symbol: str, timeframe: str, start_time: Optional[int] = None, end_time: Optional[int] = None) -> str:
        """
        Genera una clave única para la caché.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            start_time: Tiempo de inicio en milisegundos.
            end_time: Tiempo de fin en milisegundos.
            
        Returns:
            str: Clave de caché.
        """
        key = f"{symbol}_{timeframe}"
        if start_time:
            key += f"_{start_time}"
        if end_time:
            key += f"_{end_time}"
        return key
    
    def _clean_cache(self):
        """Limpia entradas antiguas de la caché."""
        now = time.time()
        keys_to_remove = []
        
        for key, timestamp in self.cache_times.items():
            if now - timestamp > self.cache_ttl:
                keys_to_remove.append(key)
        
        for key in keys_to_remove:
            if key in self.cache:
                del self.cache[key]
            if key in self.cache_times:
                del self.cache_times[key]
        
        if keys_to_remove:
            logger.debug(f"Limpiados {len(keys_to_remove)} elementos de la caché")
    
    def store_ohlcv_data(self, symbol: str, timeframe: str, data: Union[List[List], pd.DataFrame]) -> bool:
        """
        Almacena datos OHLCV en el formato configurado.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            data: Datos OHLCV en formato lista de listas o DataFrame.
            
        Returns:
            bool: True si los datos se almacenaron correctamente.
        """
        try:
            # Convertir a DataFrame si es necesario
            if not isinstance(data, pd.DataFrame):
                if not data:  # Lista vacía
                    logger.warning(f"No hay datos para almacenar para {symbol}_{timeframe}")
                    return False
                
                # Asumir formato [timestamp, open, high, low, close, volume]
                df = pd.DataFrame(data, columns=["timestamp", "open", "high", "low", "close", "volume"])
                # Asegurar que timestamp sea entero
                df["timestamp"] = df["timestamp"].astype(np.int64)
            else:
                df = data.copy()
                # Si el DataFrame tiene índice de fecha, convertirlo a columna timestamp
                if isinstance(df.index, pd.DatetimeIndex):
                    df = df.reset_index()
                    df["timestamp"] = df["index"].astype(np.int64) // 10**6  # nanosegundos a milisegundos
                    df = df.drop("index", axis=1)
            
            # Eliminar duplicados por timestamp
            df = df.drop_duplicates(subset=["timestamp"])
            
            # Ordenar por timestamp
            df = df.sort_values(by="timestamp")
            
            if self.format == "sqlite":
                return self._store_ohlcv_sqlite(symbol, timeframe, df)
            elif self.format == "parquet":
                return self._store_ohlcv_parquet(symbol, timeframe, df)
            elif self.format == "pickle":
                return self._store_ohlcv_pickle(symbol, timeframe, df)
            
            return False
        
        except Exception as e:
            logger.error(f"Error almacenando datos OHLCV para {symbol}_{timeframe}: {e}")
            return False
    
    def _store_ohlcv_sqlite(self, symbol: str, timeframe: str, df: pd.DataFrame) -> bool:
        """
        Almacena datos OHLCV en SQLite.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            df: DataFrame con datos OHLCV.
            
        Returns:
            bool: True si los datos se almacenaron correctamente.
        """
        try:
            conn = sqlite3.connect(self.db_path)
            
            # Insertar datos OHLCV
            for _, row in df.iterrows():
                conn.execute(
                    '''
                    INSERT OR REPLACE INTO ohlcv
                    (symbol, timeframe, timestamp, open, high, low, close, volume)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ''',
                    (
                        symbol, timeframe, int(row["timestamp"]),
                        float(row["open"]), float(row["high"]), float(row["low"]),
                        float(row["close"]), float(row["volume"])
                    )
                )
            
            # Actualizar metadatos
            first_timestamp = int(df["timestamp"].min())
            last_timestamp = int(df["timestamp"].max())
            
            # Obtener metadatos actuales
            cursor = conn.cursor()
            cursor.execute(
                "SELECT first_timestamp, last_timestamp, count FROM metadata WHERE symbol=? AND timeframe=?",
                (symbol, timeframe)
            )
            result = cursor.fetchone()
            
            if result:
                # Actualizar metadatos existentes
                current_first, current_last, current_count = result
                first_timestamp = min(current_first, first_timestamp)
                last_timestamp = max(current_last, last_timestamp)
                
                # Contar registros totales
                cursor.execute(
                    "SELECT COUNT(*) FROM ohlcv WHERE symbol=? AND timeframe=?",
                    (symbol, timeframe)
                )
                count = cursor.fetchone()[0]
                
                conn.execute(
                    '''
                    UPDATE metadata
                    SET last_update=?, first_timestamp=?, last_timestamp=?, count=?
                    WHERE symbol=? AND timeframe=?
                    ''',
                    (int(time.time() * 1000), first_timestamp, last_timestamp, count, symbol, timeframe)
                )
            else:
                # Insertar nuevos metadatos
                conn.execute(
                    '''
                    INSERT INTO metadata
                    (symbol, timeframe, last_update, first_timestamp, last_timestamp, count)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ''',
                    (symbol, timeframe, int(time.time() * 1000), first_timestamp, last_timestamp, len(df))
                )
            
            conn.commit()
            conn.close()
            
            # Invalidar caché
            self._invalidate_cache(symbol, timeframe)
            
            logger.info(f"Almacenados {len(df)} registros OHLCV para {symbol}_{timeframe} en SQLite")
            return True
        
        except Exception as e:
            logger.error(f"Error almacenando datos OHLCV en SQLite para {symbol}_{timeframe}: {e}")
            return False
    
    def _store_ohlcv_parquet(self, symbol: str, timeframe: str, df: pd.DataFrame) -> bool:
        """
        Almacena datos OHLCV en formato Parquet.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            df: DataFrame con datos OHLCV.
            
        Returns:
            bool: True si los datos se almacenaron correctamente.
        """
        try:
            # Crear ruta para el archivo
            symbol_dir = os.path.join(self.base_path, "parquet", symbol)
            Path(symbol_dir).mkdir(parents=True, exist_ok=True)
            
            # Ruta del archivo
            file_path = os.path.join(symbol_dir, f"{timeframe}.parquet")
            
            # Si el archivo ya existe, combinar con datos existentes
            if os.path.exists(file_path):
                existing_df = pd.read_parquet(file_path)
                combined_df = pd.concat([existing_df, df])
                combined_df = combined_df.drop_duplicates(subset=["timestamp"])
                combined_df = combined_df.sort_values(by="timestamp")
                df = combined_df
            
            # Guardar como parquet con compresión
            df.to_parquet(file_path, compression="snappy")
            
            # Guardar metadatos
            metadata = {
                "symbol": symbol,
                "timeframe": timeframe,
                "last_update": int(time.time() * 1000),
                "first_timestamp": int(df["timestamp"].min()),
                "last_timestamp": int(df["timestamp"].max()),
                "count": len(df)
            }
            
            metadata_path = os.path.join(symbol_dir, f"{timeframe}_metadata.json")
            with open(metadata_path, "w") as f:
                json.dump(metadata, f)
            
            # Invalidar caché
            self._invalidate_cache(symbol, timeframe)
            
            logger.info(f"Almacenados {len(df)} registros OHLCV para {symbol}_{timeframe} en Parquet")
            return True
        
        except Exception as e:
            logger.error(f"Error almacenando datos OHLCV en Parquet para {symbol}_{timeframe}: {e}")
            return False
    
    def _store_ohlcv_pickle(self, symbol: str, timeframe: str, df: pd.DataFrame) -> bool:
        """
        Almacena datos OHLCV en formato Pickle.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            df: DataFrame con datos OHLCV.
            
        Returns:
            bool: True si los datos se almacenaron correctamente.
        """
        try:
            # Crear ruta para el archivo
            symbol_dir = os.path.join(self.base_path, "pickle", symbol)
            Path(symbol_dir).mkdir(parents=True, exist_ok=True)
            
            # Ruta del archivo
            file_path = os.path.join(symbol_dir, f"{timeframe}.pkl")
            
            # Si el archivo ya existe, combinar con datos existentes
            if os.path.exists(file_path):
                with open(file_path, "rb") as f:
                    existing_df = pickle.load(f)
                
                combined_df = pd.concat([existing_df, df])
                combined_df = combined_df.drop_duplicates(subset=["timestamp"])
                combined_df = combined_df.sort_values(by="timestamp")
                df = combined_df
            
            # Guardar como pickle
            with open(file_path, "wb") as f:
                pickle.dump(df, f, protocol=pickle.HIGHEST_PROTOCOL)
            
            # Guardar metadatos
            metadata = {
                "symbol": symbol,
                "timeframe": timeframe,
                "last_update": int(time.time() * 1000),
                "first_timestamp": int(df["timestamp"].min()),
                "last_timestamp": int(df["timestamp"].max()),
                "count": len(df)
            }
            
            metadata_path = os.path.join(symbol_dir, f"{timeframe}_metadata.json")
            with open(metadata_path, "w") as f:
                json.dump(metadata, f)
            
            # Invalidar caché
            self._invalidate_cache(symbol, timeframe)
            
            logger.info(f"Almacenados {len(df)} registros OHLCV para {symbol}_{timeframe} en Pickle")
            return True
        
        except Exception as e:
            logger.error(f"Error almacenando datos OHLCV en Pickle para {symbol}_{timeframe}: {e}")
            return False
    
    def _invalidate_cache(self, symbol: str, timeframe: str):
        """
        Invalida entradas de caché relacionadas con un símbolo y timeframe.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
        """
        keys_to_remove = []
        prefix = f"{symbol}_{timeframe}"
        
        for key in list(self.cache.keys()):
            if key.startswith(prefix):
                keys_to_remove.append(key)
        
        for key in keys_to_remove:
            if key in self.cache:
                del self.cache[key]
            if key in self.cache_times:
                del self.cache_times[key]
        
        if keys_to_remove:
            logger.debug(f"Invalidadas {len(keys_to_remove)} entradas de caché para {symbol}_{timeframe}")
    
    def get_ohlcv_data(
        self, 
        symbol: str, 
        timeframe: str, 
        start_time: Optional[int] = None, 
        end_time: Optional[int] = None,
        limit: Optional[int] = None
    ) -> pd.DataFrame:
        """
        Obtiene datos OHLCV históricos.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            start_time: Tiempo de inicio en milisegundos (opcional).
            end_time: Tiempo de fin en milisegundos (opcional).
            limit: Número máximo de velas a obtener (opcional).
            
        Returns:
            pd.DataFrame: DataFrame con datos OHLCV.
        """
        # Verificar caché
        cache_key = self._generate_cache_key(symbol, timeframe, start_time, end_time)
        if cache_key in self.cache:
            self.cache_times[cache_key] = time.time()  # Actualizar tiempo de acceso
            
            # Registrar estadística de acceso
            if symbol not in self.access_stats:
                self.access_stats[symbol] = {}
            if timeframe not in self.access_stats[symbol]:
                self.access_stats[symbol][timeframe] = 0
            self.access_stats[symbol][timeframe] += 1
            
            logger.debug(f"Datos OHLCV para {symbol}_{timeframe} obtenidos de caché")
            
            # Si hay límite, aplicarlo
            if limit:
                return self.cache[cache_key].tail(limit)
            return self.cache[cache_key]
        
        # Limpiar caché si es necesario
        self._clean_cache()
        
        try:
            if self.format == "sqlite":
                df = self._get_ohlcv_sqlite(symbol, timeframe, start_time, end_time, limit)
            elif self.format == "parquet":
                df = self._get_ohlcv_parquet(symbol, timeframe, start_time, end_time, limit)
            elif self.format == "pickle":
                df = self._get_ohlcv_pickle(symbol, timeframe, start_time, end_time, limit)
            else:
                df = pd.DataFrame()
            
            # Guardar en caché
            self.cache[cache_key] = df
            self.cache_times[cache_key] = time.time()
            
            # Registrar estadística de acceso
            if symbol not in self.access_stats:
                self.access_stats[symbol] = {}
            if timeframe not in self.access_stats[symbol]:
                self.access_stats[symbol][timeframe] = 0
            self.access_stats[symbol][timeframe] += 1
            
            return df
        
        except Exception as e:
            logger.error(f"Error obteniendo datos OHLCV para {symbol}_{timeframe}: {e}")
            return pd.DataFrame()
    
    def _get_ohlcv_sqlite(
        self, 
        symbol: str, 
        timeframe: str, 
        start_time: Optional[int] = None, 
        end_time: Optional[int] = None,
        limit: Optional[int] = None
    ) -> pd.DataFrame:
        """
        Obtiene datos OHLCV de SQLite.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            start_time: Tiempo de inicio en milisegundos (opcional).
            end_time: Tiempo de fin en milisegundos (opcional).
            limit: Número máximo de velas a obtener (opcional).
            
        Returns:
            pd.DataFrame: DataFrame con datos OHLCV.
        """
        try:
            conn = sqlite3.connect(self.db_path)
            
            # Construir consulta
            query = "SELECT timestamp, open, high, low, close, volume FROM ohlcv WHERE symbol=? AND timeframe=?"
            params = [symbol, timeframe]
            
            if start_time:
                query += " AND timestamp >= ?"
                params.append(start_time)
            
            if end_time:
                query += " AND timestamp <= ?"
                params.append(end_time)
            
            query += " ORDER BY timestamp"
            
            if limit:
                query += " LIMIT ?"
                params.append(limit)
            
            # Ejecutar consulta
            df = pd.read_sql_query(query, conn, params=params)
            conn.close()
            
            # Si no hay datos, devolver DataFrame vacío
            if df.empty:
                return pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"])
            
            return df
        
        except Exception as e:
            logger.error(f"Error obteniendo datos OHLCV de SQLite para {symbol}_{timeframe}: {e}")
            return pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"])
    
    def _get_ohlcv_parquet(
        self, 
        symbol: str, 
        timeframe: str, 
        start_time: Optional[int] = None, 
        end_time: Optional[int] = None,
        limit: Optional[int] = None
    ) -> pd.DataFrame:
        """
        Obtiene datos OHLCV de Parquet.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            start_time: Tiempo de inicio en milisegundos (opcional).
            end_time: Tiempo de fin en milisegundos (opcional).
            limit: Número máximo de velas a obtener (opcional).
            
        Returns:
            pd.DataFrame: DataFrame con datos OHLCV.
        """
        try:
            file_path = os.path.join(self.base_path, "parquet", symbol, f"{timeframe}.parquet")
            
            if not os.path.exists(file_path):
                logger.warning(f"No hay datos OHLCV en Parquet para {symbol}_{timeframe}")
                return pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"])
            
            df = pd.read_parquet(file_path)
            
            # Filtrar por tiempo
            if start_time:
                df = df[df["timestamp"] >= start_time]
            
            if end_time:
                df = df[df["timestamp"] <= end_time]
            
            # Ordenar por timestamp
            df = df.sort_values(by="timestamp")
            
            # Aplicar límite si es necesario
            if limit:
                df = df.tail(limit)
            
            return df
        
        except Exception as e:
            logger.error(f"Error obteniendo datos OHLCV de Parquet para {symbol}_{timeframe}: {e}")
            return pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"])
    
    def _get_ohlcv_pickle(
        self, 
        symbol: str, 
        timeframe: str, 
        start_time: Optional[int] = None, 
        end_time: Optional[int] = None,
        limit: Optional[int] = None
    ) -> pd.DataFrame:
        """
        Obtiene datos OHLCV de Pickle.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            start_time: Tiempo de inicio en milisegundos (opcional).
            end_time: Tiempo de fin en milisegundos (opcional).
            limit: Número máximo de velas a obtener (opcional).
            
        Returns:
            pd.DataFrame: DataFrame con datos OHLCV.
        """
        try:
            file_path = os.path.join(self.base_path, "pickle", symbol, f"{timeframe}.pkl")
            
            if not os.path.exists(file_path):
                logger.warning(f"No hay datos OHLCV en Pickle para {symbol}_{timeframe}")
                return pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"])
            
            with open(file_path, "rb") as f:
                df = pickle.load(f)
            
            # Filtrar por tiempo
            if start_time:
                df = df[df["timestamp"] >= start_time]
            
            if end_time:
                df = df[df["timestamp"] <= end_time]
            
            # Ordenar por timestamp
            df = df.sort_values(by="timestamp")
            
            # Aplicar límite si es necesario
            if limit:
                df = df.tail(limit)
            
            return df
        
        except Exception as e:
            logger.error(f"Error obteniendo datos OHLCV de Pickle para {symbol}_{timeframe}: {e}")
            return pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"])
    
    def get_data_availability(self, symbol: str = None) -> Dict[str, Dict[str, Any]]:
        """
        Obtiene información sobre los datos disponibles.
        
        Args:
            symbol: Símbolo específico (opcional).
            
        Returns:
            Dict[str, Dict[str, Any]]: Información sobre datos disponibles.
        """
        try:
            if self.format == "sqlite":
                return self._get_availability_sqlite(symbol)
            elif self.format == "parquet":
                return self._get_availability_parquet(symbol)
            elif self.format == "pickle":
                return self._get_availability_pickle(symbol)
            
            return {}
        
        except Exception as e:
            logger.error(f"Error obteniendo información de disponibilidad: {e}")
            return {}
    
    def _get_availability_sqlite(self, symbol: str = None) -> Dict[str, Dict[str, Any]]:
        """
        Obtiene información sobre datos disponibles en SQLite.
        
        Args:
            symbol: Símbolo específico (opcional).
            
        Returns:
            Dict[str, Dict[str, Any]]: Información sobre datos disponibles.
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            if symbol:
                cursor.execute(
                    "SELECT symbol, timeframe, last_update, first_timestamp, last_timestamp, count FROM metadata WHERE symbol=?",
                    (symbol,)
                )
            else:
                cursor.execute(
                    "SELECT symbol, timeframe, last_update, first_timestamp, last_timestamp, count FROM metadata"
                )
            
            results = cursor.fetchall()
            conn.close()
            
            availability = {}
            for row in results:
                sym, tf, last_update, first_ts, last_ts, count = row
                
                if sym not in availability:
                    availability[sym] = {}
                
                availability[sym][tf] = {
                    "last_update": last_update,
                    "first_timestamp": first_ts,
                    "last_timestamp": last_ts,
                    "count": count,
                    "first_date": datetime.fromtimestamp(first_ts / 1000).strftime("%Y-%m-%d %H:%M:%S"),
                    "last_date": datetime.fromtimestamp(last_ts / 1000).strftime("%Y-%m-%d %H:%M:%S")
                }
            
            return availability
        
        except Exception as e:
            logger.error(f"Error obteniendo disponibilidad de SQLite: {e}")
            return {}
    
    def _get_availability_parquet(self, symbol: str = None) -> Dict[str, Dict[str, Any]]:
        """
        Obtiene información sobre datos disponibles en Parquet.
        
        Args:
            symbol: Símbolo específico (opcional).
            
        Returns:
            Dict[str, Dict[str, Any]]: Información sobre datos disponibles.
        """
        try:
            base_dir = os.path.join(self.base_path, "parquet")
            
            if not os.path.exists(base_dir):
                return {}
            
            availability = {}
            
            # Si se especifica símbolo
            if symbol:
                symbol_dir = os.path.join(base_dir, symbol)
                if not os.path.exists(symbol_dir):
                    return {}
                
                symbols = [symbol]
            else:
                symbols = [d for d in os.listdir(base_dir) if os.path.isdir(os.path.join(base_dir, d))]
            
            for sym in symbols:
                symbol_dir = os.path.join(base_dir, sym)
                availability[sym] = {}
                
                for file in os.listdir(symbol_dir):
                    if file.endswith("_metadata.json"):
                        tf = file.split("_metadata.json")[0]
                        
                        with open(os.path.join(symbol_dir, file), "r") as f:
                            metadata = json.load(f)
                        
                        availability[sym][tf] = {
                            "last_update": metadata["last_update"],
                            "first_timestamp": metadata["first_timestamp"],
                            "last_timestamp": metadata["last_timestamp"],
                            "count": metadata["count"],
                            "first_date": datetime.fromtimestamp(metadata["first_timestamp"] / 1000).strftime("%Y-%m-%d %H:%M:%S"),
                            "last_date": datetime.fromtimestamp(metadata["last_timestamp"] / 1000).strftime("%Y-%m-%d %H:%M:%S")
                        }
            
            return availability
        
        except Exception as e:
            logger.error(f"Error obteniendo disponibilidad de Parquet: {e}")
            return {}
    
    def _get_availability_pickle(self, symbol: str = None) -> Dict[str, Dict[str, Any]]:
        """
        Obtiene información sobre datos disponibles en Pickle.
        
        Args:
            symbol: Símbolo específico (opcional).
            
        Returns:
            Dict[str, Dict[str, Any]]: Información sobre datos disponibles.
        """
        try:
            base_dir = os.path.join(self.base_path, "pickle")
            
            if not os.path.exists(base_dir):
                return {}
            
            availability = {}
            
            # Si se especifica símbolo
            if symbol:
                symbol_dir = os.path.join(base_dir, symbol)
                if not os.path.exists(symbol_dir):
                    return {}
                
                symbols = [symbol]
            else:
                symbols = [d for d in os.listdir(base_dir) if os.path.isdir(os.path.join(base_dir, d))]
            
            for sym in symbols:
                symbol_dir = os.path.join(base_dir, sym)
                availability[sym] = {}
                
                for file in os.listdir(symbol_dir):
                    if file.endswith("_metadata.json"):
                        tf = file.split("_metadata.json")[0]
                        
                        with open(os.path.join(symbol_dir, file), "r") as f:
                            metadata = json.load(f)
                        
                        availability[sym][tf] = {
                            "last_update": metadata["last_update"],
                            "first_timestamp": metadata["first_timestamp"],
                            "last_timestamp": metadata["last_timestamp"],
                            "count": metadata["count"],
                            "first_date": datetime.fromtimestamp(metadata["first_timestamp"] / 1000).strftime("%Y-%m-%d %H:%M:%S"),
                            "last_date": datetime.fromtimestamp(metadata["last_timestamp"] / 1000).strftime("%Y-%m-%d %H:%M:%S")
                        }
            
            return availability
        
        except Exception as e:
            logger.error(f"Error obteniendo disponibilidad de Pickle: {e}")
            return {}
    
    def delete_data(self, symbol: str, timeframe: str = None) -> bool:
        """
        Elimina datos para un símbolo y timeframe específicos.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe específico (opcional, si es None se eliminan todos).
            
        Returns:
            bool: True si los datos se eliminaron correctamente.
        """
        try:
            if self.format == "sqlite":
                return self._delete_data_sqlite(symbol, timeframe)
            elif self.format == "parquet":
                return self._delete_data_parquet(symbol, timeframe)
            elif self.format == "pickle":
                return self._delete_data_pickle(symbol, timeframe)
            
            return False
        
        except Exception as e:
            logger.error(f"Error eliminando datos para {symbol}_{timeframe}: {e}")
            return False
    
    def _delete_data_sqlite(self, symbol: str, timeframe: str = None) -> bool:
        """
        Elimina datos de SQLite.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe específico (opcional).
            
        Returns:
            bool: True si los datos se eliminaron correctamente.
        """
        try:
            conn = sqlite3.connect(self.db_path)
            
            if timeframe:
                # Eliminar datos OHLCV
                conn.execute(
                    "DELETE FROM ohlcv WHERE symbol=? AND timeframe=?",
                    (symbol, timeframe)
                )
                
                # Eliminar metadatos
                conn.execute(
                    "DELETE FROM metadata WHERE symbol=? AND timeframe=?",
                    (symbol, timeframe)
                )
                
                # Invalidar caché
                self._invalidate_cache(symbol, timeframe)
                
                logger.info(f"Datos eliminados para {symbol}_{timeframe} en SQLite")
            else:
                # Eliminar todos los datos del símbolo
                conn.execute(
                    "DELETE FROM ohlcv WHERE symbol=?",
                    (symbol,)
                )
                
                # Eliminar metadatos
                conn.execute(
                    "DELETE FROM metadata WHERE symbol=?",
                    (symbol,)
                )
                
                # Obtener timeframes afectados para invalidar caché
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT DISTINCT timeframe FROM ohlcv WHERE symbol=?",
                    (symbol,)
                )
                timeframes = [row[0] for row in cursor.fetchall()]
                
                for tf in timeframes:
                    self._invalidate_cache(symbol, tf)
                
                logger.info(f"Todos los datos eliminados para {symbol} en SQLite")
            
            conn.commit()
            conn.close()
            
            return True
        
        except Exception as e:
            logger.error(f"Error eliminando datos de SQLite para {symbol}_{timeframe}: {e}")
            return False
    
    def _delete_data_parquet(self, symbol: str, timeframe: str = None) -> bool:
        """
        Elimina datos de Parquet.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe específico (opcional).
            
        Returns:
            bool: True si los datos se eliminaron correctamente.
        """
        try:
            base_dir = os.path.join(self.base_path, "parquet", symbol)
            
            if not os.path.exists(base_dir):
                return True  # No hay datos, considerar éxito
            
            if timeframe:
                # Eliminar archivo de datos
                file_path = os.path.join(base_dir, f"{timeframe}.parquet")
                metadata_path = os.path.join(base_dir, f"{timeframe}_metadata.json")
                
                if os.path.exists(file_path):
                    os.remove(file_path)
                
                if os.path.exists(metadata_path):
                    os.remove(metadata_path)
                
                # Invalidar caché
                self._invalidate_cache(symbol, timeframe)
                
                logger.info(f"Datos eliminados para {symbol}_{timeframe} en Parquet")
            else:
                # Eliminar directorio completo
                import shutil
                shutil.rmtree(base_dir, ignore_errors=True)
                
                # Obtener timeframes afectados para invalidar caché
                timeframes = []
                if os.path.exists(base_dir):
                    for file in os.listdir(base_dir):
                        if file.endswith(".parquet"):
                            tf = file.split(".parquet")[0]
                            timeframes.append(tf)
                
                for tf in timeframes:
                    self._invalidate_cache(symbol, tf)
                
                logger.info(f"Todos los datos eliminados para {symbol} en Parquet")
            
            return True
        
        except Exception as e:
            logger.error(f"Error eliminando datos de Parquet para {symbol}_{timeframe}: {e}")
            return False
    
    def _delete_data_pickle(self, symbol: str, timeframe: str = None) -> bool:
        """
        Elimina datos de Pickle.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe específico (opcional).
            
        Returns:
            bool: True si los datos se eliminaron correctamente.
        """
        try:
            base_dir = os.path.join(self.base_path, "pickle", symbol)
            
            if not os.path.exists(base_dir):
                return True  # No hay datos, considerar éxito
            
            if timeframe:
                # Eliminar archivo de datos
                file_path = os.path.join(base_dir, f"{timeframe}.pkl")
                metadata_path = os.path.join(base_dir, f"{timeframe}_metadata.json")
                
                if os.path.exists(file_path):
                    os.remove(file_path)
                
                if os.path.exists(metadata_path):
                    os.remove(metadata_path)
                
                # Invalidar caché
                self._invalidate_cache(symbol, timeframe)
                
                logger.info(f"Datos eliminados para {symbol}_{timeframe} en Pickle")
            else:
                # Eliminar directorio completo
                import shutil
                shutil.rmtree(base_dir, ignore_errors=True)
                
                # Obtener timeframes afectados para invalidar caché
                timeframes = []
                if os.path.exists(base_dir):
                    for file in os.listdir(base_dir):
                        if file.endswith(".pkl"):
                            tf = file.split(".pkl")[0]
                            timeframes.append(tf)
                
                for tf in timeframes:
                    self._invalidate_cache(symbol, tf)
                
                logger.info(f"Todos los datos eliminados para {symbol} en Pickle")
            
            return True
        
        except Exception as e:
            logger.error(f"Error eliminando datos de Pickle para {symbol}_{timeframe}: {e}")
            return False
    
    def store_indicators(self, symbol: str, timeframe: str, indicators: Dict[str, pd.Series]) -> bool:
        """
        Almacena indicadores técnicos calculados.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            indicators: Diccionario de indicadores (nombre -> Serie de valores).
            
        Returns:
            bool: True si los indicadores se almacenaron correctamente.
        """
        try:
            if self.format != "sqlite":
                logger.warning(f"Almacenamiento de indicadores no soportado para formato {self.format}")
                return False
            
            conn = sqlite3.connect(self.db_path)
            
            for indicator_name, values in indicators.items():
                # Asegurar que el índice sea un timestamp
                if isinstance(values.index, pd.DatetimeIndex):
                    timestamps = values.index.astype(int) // 10**6  # nanosegundos a milisegundos
                else:
                    timestamps = values.index
                
                for ts, value in zip(timestamps, values):
                    conn.execute(
                        '''
                        INSERT OR REPLACE INTO indicators
                        (symbol, timeframe, timestamp, indicator, value)
                        VALUES (?, ?, ?, ?, ?)
                        ''',
                        (symbol, timeframe, int(ts), indicator_name, float(value))
                    )
            
            conn.commit()
            conn.close()
            
            logger.info(f"Indicadores almacenados para {symbol}_{timeframe}: {list(indicators.keys())}")
            return True
        
        except Exception as e:
            logger.error(f"Error almacenando indicadores para {symbol}_{timeframe}: {e}")
            return False
    
    def get_indicators(
        self, 
        symbol: str, 
        timeframe: str, 
        indicators: List[str] = None,
        start_time: Optional[int] = None, 
        end_time: Optional[int] = None
    ) -> Dict[str, pd.Series]:
        """
        Obtiene indicadores técnicos almacenados.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            indicators: Lista de nombres de indicadores (opcional).
            start_time: Tiempo de inicio en milisegundos (opcional).
            end_time: Tiempo de fin en milisegundos (opcional).
            
        Returns:
            Dict[str, pd.Series]: Diccionario de indicadores (nombre -> Serie de valores).
        """
        try:
            if self.format != "sqlite":
                logger.warning(f"Obtención de indicadores no soportada para formato {self.format}")
                return {}
            
            conn = sqlite3.connect(self.db_path)
            
            # Construir consulta
            query = "SELECT timestamp, indicator, value FROM indicators WHERE symbol=? AND timeframe=?"
            params = [symbol, timeframe]
            
            if indicators:
                placeholders = ",".join(["?"] * len(indicators))
                query += f" AND indicator IN ({placeholders})"
                params.extend(indicators)
            
            if start_time:
                query += " AND timestamp >= ?"
                params.append(start_time)
            
            if end_time:
                query += " AND timestamp <= ?"
                params.append(end_time)
            
            query += " ORDER BY timestamp"
            
            # Ejecutar consulta
            cursor = conn.cursor()
            cursor.execute(query, params)
            results = cursor.fetchall()
            conn.close()
            
            # Organizar resultados por indicador
            indicator_data = {}
            for ts, indicator, value in results:
                if indicator not in indicator_data:
                    indicator_data[indicator] = {"timestamps": [], "values": []}
                
                indicator_data[indicator]["timestamps"].append(ts)
                indicator_data[indicator]["values"].append(value)
            
            # Convertir a Series de Pandas
            result = {}
            for indicator, data in indicator_data.items():
                result[indicator] = pd.Series(
                    data["values"],
                    index=data["timestamps"],
                    name=indicator
                )
            
            return result
        
        except Exception as e:
            logger.error(f"Error obteniendo indicadores para {symbol}_{timeframe}: {e}")
            return {}
    
    def get_last_timestamp(self, symbol: str, timeframe: str) -> Optional[int]:
        """
        Obtiene el último timestamp almacenado para un símbolo y timeframe.
        
        Args:
            symbol: Símbolo de trading.
            timeframe: Timeframe.
            
        Returns:
            Optional[int]: Último timestamp en milisegundos, o None si no hay datos.
        """
        try:
            if self.format == "sqlite":
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                cursor.execute(
                    "SELECT last_timestamp FROM metadata WHERE symbol=? AND timeframe=?",
                    (symbol, timeframe)
                )
                
                result = cursor.fetchone()
                conn.close()
                
                if result:
                    return result[0]
                
                return None
            
            elif self.format in ["parquet", "pickle"]:
                metadata_path = os.path.join(
                    self.base_path,
                    self.format,
                    symbol,
                    f"{timeframe}_metadata.json"
                )
                
                if os.path.exists(metadata_path):
                    with open(metadata_path, "r") as f:
                        metadata = json.load(f)
                    
                    return metadata.get("last_timestamp")
                
                return None
        
        except Exception as e:
            logger.error(f"Error obteniendo último timestamp para {symbol}_{timeframe}: {e}")
            return None
    
    def get_access_stats(self) -> Dict[str, Dict[str, int]]:
        """
        Obtiene estadísticas de acceso a los datos.
        
        Returns:
            Dict[str, Dict[str, int]]: Estadísticas de acceso por símbolo y timeframe.
        """
        return self.access_stats.copy()
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """
        Obtiene estadísticas de la caché.
        
        Returns:
            Dict[str, Any]: Estadísticas de la caché.
        """
        return {
            "cache_entries": len(self.cache),
            "cache_size_mb": sum(df.memory_usage(deep=True).sum() for df in self.cache.values()) / (1024 * 1024) if self.cache else 0,
            "ttl": self.cache_ttl
        }
    
    def optimize_storage(self, symbol: str = None, vacuum: bool = True) -> bool:
        """
        Optimiza el almacenamiento de datos.
        
        Args:
            symbol: Símbolo específico a optimizar (opcional).
            vacuum: Si se debe hacer VACUUM en SQLite.
            
        Returns:
            bool: True si la optimización fue exitosa.
        """
        try:
            if self.format == "sqlite":
                return self._optimize_sqlite(vacuum)
            elif self.format == "parquet":
                return self._optimize_parquet(symbol)
            elif self.format == "pickle":
                return self._optimize_pickle(symbol)
            
            return False
        
        except Exception as e:
            logger.error(f"Error optimizando almacenamiento: {e}")
            return False
    
    def _optimize_sqlite(self, vacuum: bool = True) -> bool:
        """
        Optimiza la base de datos SQLite.
        
        Args:
            vacuum: Si se debe hacer VACUUM.
            
        Returns:
            bool: True si la optimización fue exitosa.
        """
        try:
            conn = sqlite3.connect(self.db_path)
            
            # Reindexar
            conn.execute("REINDEX")
            
            # Análisis de estadísticas
            conn.execute("ANALYZE")
            
            # Vaciar espacio no utilizado
            if vacuum:
                conn.execute("VACUUM")
            
            conn.close()
            
            logger.info("Base de datos SQLite optimizada")
            return True
        
        except Exception as e:
            logger.error(f"Error optimizando SQLite: {e}")
            return False
    
    def _optimize_parquet(self, symbol: str = None) -> bool:
        """
        Optimiza archivos Parquet.
        
        Args:
            symbol: Símbolo específico a optimizar (opcional).
            
        Returns:
            bool: True si la optimización fue exitosa.
        """
        # Parquet ya es un formato optimizado, no se requiere acción adicional
        return True
    
    def _optimize_pickle(self, symbol: str = None) -> bool:
        """
        Optimiza archivos Pickle.
        
        Args:
            symbol: Símbolo específico a optimizar (opcional).
            
        Returns:
            bool: True si la optimización fue exitosa.
        """
        # No hay optimización especial para pickle
        return True