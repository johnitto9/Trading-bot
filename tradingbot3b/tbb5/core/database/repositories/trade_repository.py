"""
Módulo core.database.repositories.trade_repository: Repositorio para operaciones de trading.
"""

import logging
import asyncpg
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
import asyncio
from functools import lru_cache
from core.database.connection import DatabaseConnection
from core.database.models import Trade
from utils.error_handling import DatabaseError
from utils.error_handling.decorators import retry_on_error, log_exceptions
from utils.timing.decorators import timing_decorator

class TradeCache:
    """Caché para consultas frecuentes de trades."""
    
    def __init__(self, ttl: int = 300):  # TTL por defecto: 5 minutos
        self.cache: Dict[str, Any] = {}
        self.ttl = ttl
        self.last_update: Dict[str, datetime] = {}
        self.lock = asyncio.Lock()

    async def get(self, key: str) -> Optional[Any]:
        """Obtiene un valor del caché si está vigente."""
        async with self.lock:
            if key not in self.cache:
                return None
            if datetime.now() - self.last_update[key] > timedelta(seconds=self.ttl):
                del self.cache[key]
                del self.last_update[key]
                return None
            return self.cache[key]

    async def set(self, key: str, value: Any):
        """Almacena un valor en el caché."""
        async with self.lock:
            self.cache[key] = value
            self.last_update[key] = datetime.now()

    async def invalidate(self, key: str = None):
        """Invalida una entrada específica o todo el caché."""
        async with self.lock:
            if key:
                self.cache.pop(key, None)
                self.last_update.pop(key, None)
            else:
                self.cache.clear()
                self.last_update.clear()

class TradeRepository:
    """Repositorio para manejar operaciones relacionadas con el modelo Trade."""

    def __init__(self, db_connection: DatabaseConnection):
        self.db_connection = db_connection
        self.logger = logging.getLogger(__name__)
        self.cache = TradeCache()
        # Consultas precompiladas para mejor rendimiento
        self.prepared_statements: Dict[str, str] = {}

    async def initialize(self):
        """Inicializa las consultas precompiladas."""
        self.prepared_statements = {
            'get_trade': """
                SELECT * FROM trades 
                WHERE id = $1 
                AND deleted_at IS NULL;
            """,
            'recent_trades': """
                SELECT * FROM trades 
                WHERE entry_time > $1 
                AND deleted_at IS NULL 
                ORDER BY entry_time DESC 
                LIMIT $2;
            """,
            'profitable_trades': """
                SELECT * FROM trades 
                WHERE profit_loss > 0 
                AND entry_time > $1 
                AND deleted_at IS NULL 
                ORDER BY profit_loss DESC 
                LIMIT $2;
            """
        }

    @retry_on_error(max_attempts=5, delay=2, backoff_factor=2, exceptions=(asyncpg.exceptions.PostgresError,))
    @log_exceptions(logging.getLogger(__name__))
    @timing_decorator(logger=logging.getLogger(__name__))
    async def add_trade(self, trade: Trade) -> int:
        """Agrega una nueva operación de trading a la base de datos."""
        try:
            trade_id = await super().add_trade(trade)
            await self.cache.invalidate('recent_trades')
            await self.cache.invalidate('profitable_trades')
            return trade_id
        except Exception as e:
            self.logger.error(f"Error al agregar trade: {e}")
            raise DatabaseError(f"Error al agregar trade: {e}") from e

    @timing_decorator(logger=logging.getLogger(__name__))
    async def get_trade_by_id(self, trade_id: int) -> Optional[Trade]:
        """Obtiene una operación de trading por su ID."""
        cache_key = f'trade_{trade_id}'
        cached_trade = await self.cache.get(cache_key)
        if cached_trade:
            return cached_trade

        try:
            trade = await super().get_trade_by_id(trade_id)
            if trade:
                await self.cache.set(cache_key, trade)
            return trade
        except Exception as e:
            self.logger.error(f"Error obteniendo trade por ID: {e}")
            raise DatabaseError(f"Error obteniendo trade por ID: {e}") from e

    @timing_decorator(logger=logging.getLogger(__name__))
    async def get_recent_trades(self, 
                              days: int = 7, 
                              limit: int = 100,
                              use_cache: bool = True) -> List[Trade]:
        """Obtiene trades recientes con caché."""
        cache_key = f'recent_trades_{days}_{limit}'
        if use_cache:
            cached_trades = await self.cache.get(cache_key)
            if cached_trades:
                return cached_trades

        try:
            start_date = datetime.now() - timedelta(days=days)
            trades = await self.db_connection.fetch(
                self.prepared_statements['recent_trades'],
                start_date,
                limit
            )
            result = [Trade.from_record(record) for record in trades]
            
            if use_cache:
                await self.cache.set(cache_key, result)
            return result
        except Exception as e:
            self.logger.error(f"Error obteniendo trades recientes: {e}")
            raise DatabaseError(f"Error obteniendo trades recientes: {e}") from e

    @timing_decorator(logger=logging.getLogger(__name__))
    async def get_profitable_trades(self, 
                                  days: int = 30, 
                                  limit: int = 50) -> List[Trade]:
        """Obtiene los trades más rentables del período."""
        cache_key = f'profitable_trades_{days}_{limit}'
        cached_trades = await self.cache.get(cache_key)
        if cached_trades:
            return cached_trades

        try:
            start_date = datetime.now() - timedelta(days=days)
            trades = await self.db_connection.fetch(
                self.prepared_statements['profitable_trades'],
                start_date,
                limit
            )
            result = [Trade.from_record(record) for record in trades]
            await self.cache.set(cache_key, result)
            return result
        except Exception as e:
            self.logger.error(f"Error obteniendo trades rentables: {e}")
            raise DatabaseError(f"Error obteniendo trades rentables: {e}") from e

    async def update_trade(self, trade: Trade) -> bool:
        """Actualiza una operación de trading existente."""
        try:
            success = await super().update_trade(trade)
            if success:
                await self.cache.invalidate(f'trade_{trade.id}')
                await self.cache.invalidate('recent_trades')
                await self.cache.invalidate('profitable_trades')
            return success
        except Exception as e:
            self.logger.error(f"Error actualizando trade: {e}")
            raise DatabaseError(f"Error actualizando trade: {e}") from e

    async def cleanup(self):
        """Limpia los recursos del repositorio."""
        try:
            await self.cache.invalidate()
            self.prepared_statements.clear()
        except Exception as e:
            self.logger.error(f"Error durante cleanup: {e}")