"""
FastAPI main application para la plataforma de análisis quant.
Integrado con el sistema existente de trading bot.
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import asyncio
import logging
import sys
import os

# Ajustar path para importar módulos existentes
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from backend.app.api.routes import router
from backend.app.database.connection import db

# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Crear aplicación FastAPI
app = FastAPI(
    title="Trading Platform - Análisis Quant",
    description="Plataforma de análisis cuantitativo y simulación de trading integrada",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc"
)

# Configurar CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # En producción usar dominios específicos
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Incluir rutas
app.include_router(router, prefix="/api")

# Eventos de inicio y cierre
@app.on_event("startup")
async def startup_event():
    """Inicializa la base de datos y servicios al arrancar"""
    try:
        # Intentar inicializar DB, pero continuar sin ella si falla
        try:
            await db.initialize()
            logger.info("Database connected successfully")
        except Exception as db_error:
            logger.warning(f"Database connection failed (demo mode): {db_error}")
            # Continuar sin base de datos para demo
        
        logger.info("Trading Platform API started successfully")
    except Exception as e:
        logger.error(f"Failed to start application: {e}")
        raise

@app.on_event("shutdown")
async def shutdown_event():
    """Limpia recursos al cerrar"""
    try:
        await db.close()
        logger.info("Trading Platform API shutdown complete")
    except Exception as e:
        logger.error(f"Error during shutdown: {e}")

# Endpoint de salud
@app.get("/health")
async def health_check():
    """Endpoint para verificar el estado de la aplicación"""
    try:
        # Verificar conexión a base de datos
        await db.execute_query("SELECT 1")
        db_status = "connected"
    except Exception as e:
        logger.warning(f"Database health check failed: {e}")
        db_status = "disconnected (demo mode)"
    
    return {
        "status": "healthy",
        "database": db_status,
        "version": "1.0.0",
        "mode": "demo" if db_status.startswith("disconnected") else "production"
    }

# Endpoint raíz
@app.get("/")
async def root():
    """Información básica de la API"""
    return {
        "message": "Trading Platform - Análisis Cuantitativo",
        "version": "1.0.0",
        "docs": "/api/docs",
        "health": "/health"
    }

if __name__ == "__main__":
    import uvicorn
    
    # Configurar para Windows si es necesario
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8002,  # Puerto diferente para evitar conflictos
        reload=True,
        log_level="info"
    )