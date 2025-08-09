"""
Conexión a base de datos PostgreSQL para la plataforma de trading quant.
Integrado con el sistema existente.
"""
import os
import asyncpg
import asyncio
from typing import Optional, Dict, List, Any
import logging

logger = logging.getLogger(__name__)

class DatabaseConnection:
    """Maneja la conexión a PostgreSQL de manera asíncrona"""
    
    def __init__(self):
        self.pool: Optional[asyncpg.Pool] = None
        self.connection_string = self._get_connection_string()
    
    def _get_connection_string(self) -> str:
        """Construye la cadena de conexión desde variables de entorno"""
        # Intenta usar las variables existentes del proyecto
        db_url = os.getenv('DATABASE_URL')
        if db_url:
            return db_url
        
        # Si no existe, construye desde componentes individuales
        host = os.getenv('DB_HOST', 'localhost')
        port = os.getenv('DB_PORT', '5432')
        database = os.getenv('DB_NAME', 'trading_platform')
        username = os.getenv('DB_USER', 'postgres')
        password = os.getenv('DB_PASSWORD', 'postgres')
        
        return f"postgresql://{username}:{password}@{host}:{port}/{database}"
    
    async def initialize(self):
        """Inicializa el pool de conexiones"""
        try:
            self.pool = await asyncpg.create_pool(
                self.connection_string,
                min_size=2,
                max_size=10,
                command_timeout=60
            )
            logger.info("Database pool initialized successfully")
            
            # Ejecutar schema si es necesario
            await self._setup_schema()
            
        except Exception as e:
            logger.error(f"Failed to initialize database pool: {e}")
            raise
    
    async def _setup_schema(self):
        """Ejecuta el schema SQL si las tablas no existen"""
        try:
            schema_path = os.path.join(os.path.dirname(__file__), 'schema.sql')
            
            with open(schema_path, 'r') as f:
                schema_sql = f.read()
            
            async with self.pool.acquire() as conn:
                await conn.execute(schema_sql)
                logger.info("Database schema setup completed")
                
        except FileNotFoundError:
            logger.warning("Schema file not found, skipping schema setup")
        except Exception as e:
            logger.error(f"Failed to setup schema: {e}")
    
    async def close(self):
        """Cierra el pool de conexiones"""
        if self.pool:
            await self.pool.close()
            logger.info("Database pool closed")
    
    async def execute_query(self, query: str, *args) -> List[Dict[str, Any]]:
        """Ejecuta una query SELECT y devuelve los resultados"""
        if not self.pool:
            raise RuntimeError("Database pool not initialized")
        
        try:
            async with self.pool.acquire() as conn:
                rows = await conn.fetch(query, *args)
                return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"Query execution failed: {e}")
            raise
    
    async def execute_command(self, command: str, *args) -> str:
        """Ejecuta un comando INSERT/UPDATE/DELETE y devuelve el resultado"""
        if not self.pool:
            raise RuntimeError("Database pool not initialized")
        
        try:
            async with self.pool.acquire() as conn:
                result = await conn.execute(command, *args)
                return result
        except Exception as e:
            logger.error(f"Command execution failed: {e}")
            raise
    
    async def execute_transaction(self, commands: List[tuple]) -> List[str]:
        """Ejecuta múltiples comandos en una transacción"""
        if not self.pool:
            raise RuntimeError("Database pool not initialized")
        
        try:
            results = []
            async with self.pool.acquire() as conn:
                async with conn.transaction():
                    for command, *args in commands:
                        result = await conn.execute(command, *args)
                        results.append(result)
            return results
        except Exception as e:
            logger.error(f"Transaction failed: {e}")
            raise

# Instancia global para usar en toda la aplicación
db = DatabaseConnection()

# Funciones de utilidad para consultas comunes
async def save_trade(symbol: str, trade_type: str, price: float, quantity: float, 
                    pnl: float = None, backtest_id: str = None, strategy: str = None, 
                    risk_score: float = None) -> str:
    """Guarda una operación de trading en la base de datos"""
    query = """
    INSERT INTO trades (symbol, trade_type, price, quantity, pnl, backtest_id, strategy, risk_score)
    VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
    """
    return await db.execute_command(query, symbol, trade_type, price, quantity, 
                                   pnl, backtest_id, strategy, risk_score)

async def save_whale_alert(tx_hash: str, symbol: str, amount_usd: float, 
                          alert_type: str, source: str = 'coinglass') -> str:
    """Guarda una alerta de ballena en la base de datos"""
    query = """
    INSERT INTO whale_alerts (tx_hash, symbol, amount_usd, alert_type, source)
    VALUES ($1, $2, $3, $4, $5)
    ON CONFLICT (tx_hash) DO NOTHING
    """
    return await db.execute_command(query, tx_hash, symbol, amount_usd, alert_type, source)

async def get_latest_whale_alerts(limit: int = 5) -> List[Dict[str, Any]]:
    """Obtiene las alertas de ballenas más recientes"""
    query = """
    SELECT * FROM whale_alerts 
    ORDER BY timestamp DESC 
    LIMIT $1
    """
    return await db.execute_query(query, limit)

async def save_market_intelligence(fear_greed_value: int, sentiment_score: float,
                                 risk_assessment: str, whale_activity_summary: str) -> str:
    """Guarda datos de inteligencia de mercado"""
    query = """
    INSERT INTO market_intelligence (fear_greed_value, sentiment_score, risk_assessment, whale_activity_summary)
    VALUES ($1, $2, $3, $4)
    """
    return await db.execute_command(query, fear_greed_value, sentiment_score, 
                                   risk_assessment, whale_activity_summary)

async def get_backtest_trades(backtest_id: str) -> List[Dict[str, Any]]:
    """Obtiene todas las operaciones de un backtest específico"""
    query = """
    SELECT * FROM trades 
    WHERE backtest_id = $1 
    ORDER BY timestamp ASC
    """
    return await db.execute_query(query, backtest_id)