"""
Rutas de la API para la plataforma de análisis quant.
Integrado con el sistema existente de whale alerts y trading.
"""
import sys
import os

# Ajustar path para importar módulos existentes
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))))

from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Dict, List, Any, Optional
import asyncio
import logging
import random
from datetime import datetime
import uuid

# Importar lógica local
from backend.app.core.logic import (
    analyze_market_sentiment, simple_rsi_backtest, 
    calculate_portfolio_risk
)
from backend.app.database.connection import db

# Importar scraper existente
try:
    from core.analysis.market_data.scrapers.coinglass_scraper import scrape_whale_data
except ImportError:
    logging.warning("Could not import coinglass_scraper, using mock data")
    scrape_whale_data = None

logger = logging.getLogger(__name__)
router = APIRouter()

# Modelos Pydantic
class BacktestRequest(BaseModel):
    symbol: str
    start_date: str
    end_date: str
    strategy: Optional[str] = "RSI_Crossover"
    initial_capital: Optional[float] = 10000

class BacktestResponse(BaseModel):
    backtest_id: str
    status: str
    message: str

# Estado global para backtests en ejecución
running_backtests: Dict[str, Dict[str, Any]] = {}

@router.get("/market-intelligence")
async def get_market_intelligence():
    """
    Endpoint principal que combina Fear & Greed con análisis de ballenas
    para generar inteligencia de mercado.
    """
    try:
        # Obtener Fear & Greed Index (mock para demo)
        fear_greed_value = random.randint(20, 80)
        
        # Obtener datos de ballenas del sistema existente
        latest_whales = []
        try:
            if scrape_whale_data:
                whale_data = await scrape_whale_data()
                # Procesar datos de ballenas para análisis
                if whale_data.get('whale_activity', {}).get('rows'):
                    for row in whale_data['whale_activity']['rows'][:5]:
                        if len(row) >= 4:  # Asegurar que hay suficientes columnas
                            latest_whales.append({
                                'alert_type': 'LARGE_TRANSFER',
                                'amount_usd': 1000000,  # Mock amount
                                'symbol': row[1] if len(row) > 1 else 'BTC',
                                'timestamp': datetime.utcnow().isoformat()
                            })
            else:
                # Datos mock si no hay scraper
                latest_whales = [
                    {
                        'alert_type': 'EXCHANGE_INFLOW',
                        'amount_usd': 5000000,
                        'symbol': 'BTC',
                        'timestamp': datetime.utcnow().isoformat()
                    },
                    {
                        'alert_type': 'LARGE_TRANSFER',
                        'amount_usd': 2000000,
                        'symbol': 'ETH',
                        'timestamp': datetime.utcnow().isoformat()
                    }
                ]
        except Exception as e:
            logger.warning(f"Could not fetch whale data: {e}")
            latest_whales = []
        
        # Analizar sentimiento del mercado
        risk_assessment = analyze_market_sentiment(
            fear_greed_value, len(latest_whales)
        )
        
        # Calcular recomendación basada en risk assessment
        if risk_assessment == "BAJO":
            recommendation = "BUY"
            confidence = 75
        elif risk_assessment == "ALTO":
            recommendation = "SELL"
            confidence = 80
        else:
            recommendation = "HOLD"
            confidence = 60
        
        return {
            "fear_greed_index": {
                "value": fear_greed_value,
                "classification": _classify_fear_greed(fear_greed_value)
            },
            "whale_alerts": latest_whales,
            "market_analysis": {
                "risk_assessment": risk_assessment,
                "recommendation": recommendation,
                "confidence": confidence,
                "whale_activity_count": len(latest_whales)
            },
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error in market intelligence endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/backtest")
async def run_backtest(request: BacktestRequest, background_tasks: BackgroundTasks):
    """
    Ejecuta un backtest de la estrategia especificada y devuelve el ID para seguimiento.
    """
    try:
        # Generar ID único para el backtest
        backtest_id = str(uuid.uuid4())
        
        # Registrar backtest como en ejecución
        running_backtests[backtest_id] = {
            "status": "RUNNING",
            "symbol": request.symbol,
            "start_date": request.start_date,
            "end_date": request.end_date,
            "strategy": request.strategy,
            "initial_capital": request.initial_capital,
            "created_at": datetime.utcnow().isoformat()
        }
        
        # Ejecutar backtest en background
        background_tasks.add_task(
            _execute_backtest_task,
            backtest_id,
            request
        )
        
        return BacktestResponse(
            backtest_id=backtest_id,
            status="RUNNING",
            message="Backtest iniciado exitosamente"
        )
        
    except Exception as e:
        logger.error(f"Error starting backtest: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/backtest-trades/{backtest_id}")
async def get_backtest_trades_endpoint(backtest_id: str):
    """
    Devuelve los trades de un backtest específico.
    """
    try:
        # Verificar si el backtest existe
        if backtest_id not in running_backtests:
            raise HTTPException(status_code=404, detail="Backtest not found")
        
        backtest_info = running_backtests[backtest_id]
        
        # Si el backtest está completado, devolver resultados
        if backtest_info["status"] == "COMPLETED" and "results" in backtest_info:
            return backtest_info["results"]
        
        # Si está en ejecución, devolver estado actual
        elif backtest_info["status"] == "RUNNING":
            return {
                "backtest_id": backtest_id,
                "status": "RUNNING",
                "symbol": backtest_info["symbol"],
                "trades": [],
                "summary": {
                    "total_trades": 0,
                    "strategy": backtest_info["strategy"],
                    "period": f"{backtest_info['start_date']} to {backtest_info['end_date']}"
                },
                "message": "Backtest still running..."
            }
        
        # Si falló
        else:
            return {
                "backtest_id": backtest_id,
                "status": backtest_info["status"],
                "symbol": backtest_info["symbol"],
                "trades": [],
                "error": backtest_info.get("error", "Unknown error"),
                "summary": {
                    "total_trades": 0,
                    "strategy": backtest_info["strategy"],
                    "period": f"{backtest_info['start_date']} to {backtest_info['end_date']}"
                }
            }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching backtest trades: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/backtest-status/{backtest_id}")
async def get_backtest_status(backtest_id: str):
    """
    Devuelve el estado actual de un backtest.
    """
    try:
        if backtest_id not in running_backtests:
            raise HTTPException(status_code=404, detail="Backtest not found")
        
        return {
            "backtest_id": backtest_id,
            "status": running_backtests[backtest_id]["status"],
            "details": running_backtests[backtest_id]
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching backtest status: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/whale-alerts")
async def get_whale_alerts_endpoint(limit: int = 10):
    """
    Devuelve las alertas de ballenas más recientes.
    Integrado con el sistema existente.
    """
    try:
        # Intentar obtener datos del scraper existente
        if scrape_whale_data:
            whale_data = await scrape_whale_data()
            
            # Procesar datos para formato de alertas
            alerts = []
            if whale_data.get('whale_activity', {}).get('rows'):
                for row in whale_data['whale_activity']['rows'][:limit]:
                    if len(row) >= 3:
                        alerts.append({
                            'id': len(alerts) + 1,
                            'symbol': row[1] if len(row) > 1 else 'N/A',
                            'activity': row[2] if len(row) > 2 else 'Unknown',
                            'amount_usd': random.randint(100000, 10000000),  # Mock amount
                            'alert_type': 'COINGLASS_ACTIVITY',
                            'timestamp': datetime.utcnow().isoformat(),
                            'source': 'coinglass'
                        })
            
            return {
                "alerts": alerts,
                "total": len(alerts),
                "source": "live_scraper"
            }
        else:
            # Fallback a datos mock
            mock_alerts = [
                {
                    'id': i + 1,
                    'symbol': random.choice(['BTC', 'ETH', 'BNB']),
                    'activity': random.choice(['Large Transfer', 'Exchange Inflow', 'Exchange Outflow']),
                    'amount_usd': random.randint(1000000, 50000000),
                    'alert_type': random.choice(['LARGE_TRANSFER', 'EXCHANGE_INFLOW', 'EXCHANGE_OUTFLOW']),
                    'timestamp': datetime.utcnow().isoformat(),
                    'source': 'mock'
                }
                for i in range(limit)
            ]
            
            return {
                "alerts": mock_alerts,
                "total": len(mock_alerts),
                "source": "mock_data"
            }
        
    except Exception as e:
        logger.error(f"Error fetching whale alerts: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/news")
async def get_news():
    """
    Devuelve noticias recientes de criptomonedas para el dashboard.
    Mock de noticias realistas para demostrar funcionalidad.
    """
    try:
        # Noticias mock realistas para demostración
        mock_news = [
            {
                "title": "Bitcoin alcanza nuevo máximo mensual tras adopción institucional",
                "description": "El precio de Bitcoin supera los $115,000 después de que varios fondos de inversión anunciaran nuevas adquisiciones significativas.",
                "url": "https://example.com/bitcoin-institutional-adoption",
                "source": "CryptoDaily",
                "published_at": datetime.utcnow().isoformat(),
                "category": "market"
            },
            {
                "title": "Ethereum 2.0: Actualización de consenso mejora eficiencia energética",
                "description": "La nueva actualización reduce el consumo de energía de la red en un 40% adicional, fortaleciendo su posición como blockchain sostenible.",
                "url": "https://example.com/ethereum-energy-update",
                "source": "EthereumNews",
                "published_at": (datetime.utcnow().replace(hour=datetime.utcnow().hour-2)).isoformat(),
                "category": "technology"
            },
            {
                "title": "Ballenas de BTC mueven $2B en transacciones durante las últimas 24h",
                "description": "Análisis on-chain revela movimientos significativos de grandes tenedores, sugiriendo posible redistribución de cartera.",
                "url": "https://example.com/btc-whale-movements",
                "source": "OnChainInsights",
                "published_at": (datetime.utcnow().replace(hour=datetime.utcnow().hour-1)).isoformat(),
                "category": "whales"
            },
            {
                "title": "Regulación DeFi: Nueva propuesta busca marco legal claro",
                "description": "Autoridades financieras presentan borrador de regulación que podría definir el futuro de las finanzas descentralizadas.",
                "url": "https://example.com/defi-regulation-proposal",
                "source": "CryptoRegulator",
                "published_at": (datetime.utcnow().replace(hour=datetime.utcnow().hour-3)).isoformat(),
                "category": "regulation"
            },
            {
                "title": "Altcoins experimentan rally: SOL y ADA lideran ganancias semanales",
                "description": "El mercado altcoin muestra signos de fortaleza con Solana subiendo 18% y Cardano 12% en la última semana.",
                "url": "https://example.com/altcoin-rally-sol-ada",
                "source": "AltcoinDaily",
                "published_at": (datetime.utcnow().replace(hour=datetime.utcnow().hour-4)).isoformat(),
                "category": "altcoins"
            },
            {
                "title": "NFT marketplace registra volumen récord en noviembre",
                "description": "Las plataformas de NFTs procesan $1.2B en transacciones, marcando el mejor mes del año para el sector.",
                "url": "https://example.com/nft-marketplace-record",
                "source": "NFTTimes",
                "published_at": (datetime.utcnow().replace(hour=datetime.utcnow().hour-5)).isoformat(),
                "category": "nft"
            },
            {
                "title": "Mining pools ajustan estrategias tras cambios en dificultad",
                "description": "Los principales pools de minería Bitcoin implementan nuevos algoritmos de optimización energética.",
                "url": "https://example.com/mining-pools-strategy",
                "source": "MiningToday",
                "published_at": (datetime.utcnow().replace(hour=datetime.utcnow().hour-6)).isoformat(),
                "category": "mining"
            },
            {
                "title": "Stablecoins mantienen estabilidad pese a volatilidad del mercado",
                "description": "USDT, USDC y DAI conservan paridad durante el período de alta volatilidad, demostrando resistencia del ecosistema.",
                "url": "https://example.com/stablecoins-stability",
                "source": "StablecoinWatch",
                "published_at": (datetime.utcnow().replace(hour=datetime.utcnow().hour-7)).isoformat(),
                "category": "stablecoins"
            }
        ]
        
        return {
            "news": mock_news,
            "total": len(mock_news),
            "source": "mock_demo",
            "timestamp": datetime.utcnow().isoformat(),
            "message": "Demo news data - replace with real news API integration"
        }
        
    except Exception as e:
        logger.error(f"Error fetching news: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Funciones auxiliares

def _classify_fear_greed(value: int) -> str:
    """Clasifica el valor del Fear & Greed Index"""
    if value <= 25:
        return "Extreme Fear"
    elif value <= 45:
        return "Fear"
    elif value <= 55:
        return "Neutral"
    elif value <= 75:
        return "Greed"
    else:
        return "Extreme Greed"

async def _execute_backtest_task(backtest_id: str, request: BacktestRequest):
    """
    Tarea en background para ejecutar el backtest.
    """
    try:
        logger.info(f"Starting backtest execution: {backtest_id}")
        
        # Simular tiempo de ejecución (2-5 segundos)
        await asyncio.sleep(random.uniform(2, 5))
        
        # Ejecutar backtest RSI simple
        results = await simple_rsi_backtest(
            request.symbol,
            request.start_date,
            request.end_date
        )
        
        # Guardar trades en base de datos (simplificado)
        trades_for_db = []
        for trade in results['trades']:
            try:
                trade_data = {
                    'symbol': request.symbol,
                    'trade_type': trade['type'],
                    'price': float(trade['price']),
                    'quantity': float(trade['quantity']),
                    'pnl': float(trade.get('pnl', 0)),
                    'timestamp': trade['timestamp'],
                    'backtest_id': backtest_id,
                    'rsi': trade.get('rsi', 50),
                    'risk_score': trade.get('risk_score', 0.5)
                }
                trades_for_db.append(trade_data)
                
                # Intentar guardar en base de datos
                await db.execute_query(
                    "INSERT INTO trades (symbol, trade_type, price, quantity, pnl, backtest_id) VALUES ($1, $2, $3, $4, $5, $6)",
                    trade_data['symbol'], trade_data['trade_type'], trade_data['price'], 
                    trade_data['quantity'], trade_data['pnl'], trade_data['backtest_id']
                )
            except Exception as e:
                logger.warning(f"Could not save trade to database: {e}")
        
        # Formatear resultados para el frontend
        formatted_results = {
            'backtest_id': backtest_id,
            'status': 'COMPLETED',
            'symbol': request.symbol,
            'trades': trades_for_db,
            'summary': {
                'total_pnl': results['total_pnl'],
                'total_return_pct': results['total_return_pct'],
                'total_trades': results['total_trades'],
                'win_rate': results['win_rate'],
                'max_drawdown': results['max_drawdown'],
                'sharpe_ratio': results['sharpe_ratio'],
                'winning_trades': results['winning_trades'],
                'losing_trades': results['losing_trades']
            }
        }
        
        # Actualizar estado del backtest
        running_backtests[backtest_id].update({
            "status": "COMPLETED",
            "results": formatted_results,
            "completed_at": datetime.utcnow().isoformat()
        })
        
        logger.info(f"Backtest {backtest_id} completed successfully with {len(trades_for_db)} trades")
        
    except Exception as e:
        logger.error(f"Error executing backtest {backtest_id}: {e}")
        running_backtests[backtest_id].update({
            "status": "FAILED",
            "error": str(e),
            "failed_at": datetime.utcnow().isoformat()
        })

# Endpoint adicional para debug
@router.get("/debug/whale-scraper")
async def debug_whale_scraper():
    """Endpoint para debugear el scraper de ballenas"""
    try:
        if scrape_whale_data:
            data = await scrape_whale_data()
            return {
                "status": "success",
                "scraper_available": True,
                "data_keys": list(data.keys()) if data else [],
                "sample_data": data
            }
        else:
            return {
                "status": "error",
                "scraper_available": False,
                "message": "Whale scraper not available"
            }
    except Exception as e:
        return {
            "status": "error",
            "scraper_available": False,
            "error": str(e)
        }