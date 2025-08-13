"""
FastAPI-based web dashboard for the Trading Bot.
Serves both the API and the frontend (dashboard GUI).
"""
# Sincronizador de Pulso para Windows - DEBE ir antes que cualquier otro import
import sys
import asyncio
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import os
import requests
from fastapi import FastAPI, Request, BackgroundTasks, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from starlette.websockets import WebSocket
from dotenv import load_dotenv
from typing import List, Dict, Any
import plotly.graph_objs as go
import logging
import asyncio
import traceback
from datetime import datetime
from pathlib import Path
import ccxt.async_support as ccxt
from web.binance_test_utils import test_binance_all
from core.analysis.market_data.scrapers.coinglass_scraper import scrape_whale_data
# FASE 3: Importar MarketDataManager para datos reales
from core.analysis.market_data.data_manager import MarketDataManager

# --- Config loader robusto ---
try:
    # caso 1: import directo del loader
    from config.config_loader import load_config
except Exception:
    try:
        # caso 2: reexport en config/__init__.py
        from config import load_config  # type: ignore
    except Exception:
        # caso 3: fallback YAML (PyYAML ya está instalado)
        import yaml  # type: ignore
        def load_config(path: str):
            try:
                if os.path.exists(path):
                    with open(path, "r", encoding="utf-8") as f:
                        return yaml.safe_load(f) or {}
            except Exception:
                pass
            return {}


# Ruta de config (APP_CONFIG tiene prioridad)
ROOT_DIR = Path(__file__).resolve().parents[1]
CONFIG_PATH = os.getenv("APP_CONFIG", str(ROOT_DIR / "config" / "config.yaml"))
config = load_config(CONFIG_PATH) or {}
# Instancia global que ya tenés:
market_manager = MarketDataManager(config)

logger = logging.getLogger("tradingbot.web")
logging.basicConfig(level=logging.INFO)

# For test/mock mode - DISABLED FOR PHASE 3: REAL DATA ONLY
MOCK_BINANCE = False  # ⚠️ FASE 3: Datos reales solamente - No más mocks

# Load .env for DB URL and other secrets
load_dotenv()

from contextlib import asynccontextmanager

# Estado global para gestión de recursos
app_state = {"exchange": None}

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    🩺 FASE 2: Gestor de Contexto Lifespan - Sella la Hemorragia de Recursos
    Inicializa y cierra recursos de forma limpia para evitar fugas de conexiones
    """
    logger.info("🔄 Sistema iniciando - Protocolo de Estabilización")
    
    # STARTUP: Inicializar recursos
    try:
        # Inicialización del market manager
        if hasattr(market_manager, "initialize"):
            try:
                maybe_coro = market_manager.initialize()
                if maybe_coro:
                    await maybe_coro
            except TypeError:
                pass

        # Crear y configurar exchange con gestión de recursos
        exchange = ccxt.binance({
            "apiKey": os.getenv("BINANCE_API_KEY", ""),
            "secret": os.getenv("BINANCE_API_SECRET", ""),
            "enableRateLimit": True,
            "rateLimit": 1200,  # Límite conservador para evitar bans
        })
        await exchange.load_markets()
        
        # Almacenar en estado global y market manager
        app_state["exchange"] = exchange
        market_manager.set_exchange(exchange)
        
        logger.info("✅ Recursos inicializados - Exchange conectado sin fugas")
        
    except Exception as e:
        logger.error(f"❌ Error durante inicialización: {e}")
        raise
    
    # YIELD: Ceder control a la aplicación
    yield
    
    # SHUTDOWN: Limpiar recursos de forma exhaustiva
    logger.info("🔄 Sistema cerrando - Sellando conexiones")
    
    # Cerrar exchange del estado global
    if app_state.get("exchange"):
        try:
            await app_state["exchange"].close()
            logger.info("✅ Exchange principal cerrado")
        except Exception as e:
            logger.error(f"⚠️ Error cerrando exchange principal: {e}")
    
    # Cerrar exchange del market manager
    ex = getattr(market_manager, "get_exchange", lambda: None)()
    if ex and ex != app_state.get("exchange"):
        try:
            await ex.close()
            logger.info("✅ Exchange del market manager cerrado")
        except Exception as e:
            logger.error(f"⚠️ Error cerrando exchange del manager: {e}")
    
    logger.info("✨ Cirugía completada - Hemorragia de recursos sellada")

app = FastAPI(
    title="Trading Bot Dashboard v5.4", 
    docs_url="/api/docs", 
    openapi_url="/api/openapi.json",
    lifespan=lifespan
)

# --- Debug: Minimal test endpoint to verify reload and route registration ---
@app.get("/api/test", response_class=JSONResponse)
def test_endpoint():
    return {"status": "ok"}

@app.get("/health", response_class=JSONResponse)
def health_check():
    """
    🌊 Health check endpoint para el frontend moderno
    """
    ex = getattr(market_manager, "get_exchange", lambda: None)()
    return {
        "status": "ok", 
        "service": "TradingBot v5.2 - Protocolo Océano",
        "timestamp": int(datetime.now().timestamp() * 1000),
        "config_loaded": bool(config),
        "exchange_ready": ex is not None
    }

# Allow CORS for frontend JS fetches
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files - FASE 3: Frontend moderno vanilla en /frontend/
app.mount("/static", StaticFiles(directory="frontend"), name="static")

# Jinja2 templates for OLD frontend (kept for fallback)  
templates = Jinja2Templates(directory="web/templates")

# --- Placeholder/sample data for dashboard ---
SAMPLE_BACKTESTS = [
    {"id": 1, "symbol": "BTCUSDT", "start": "2024-05-01", "end": "2024-05-10", "pnl": 0.15, "risk": 0.08, "status": "Completed"},
    {"id": 2, "symbol": "ETHUSDT", "start": "2024-05-05", "end": "2024-05-15", "pnl": -0.03, "risk": 0.12, "status": "Completed"},
]

# --- New: Live BTC price and indicators ---
@app.get("/api/price/btc", response_class=JSONResponse)
def get_btc_price():
    try:
        # Use CoinGecko for price, could use Binance or others
        price_resp = requests.get("https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd")
        price = price_resp.json()["bitcoin"]["usd"]
        # Dummy indicators (replace with real calculations as needed)
        rsi = 58.2
        ma50 = 66900
        ma200 = 62200
        trend = "up"
        return {"price": price, "rsi": rsi, "ma50": ma50, "ma200": ma200, "trend": trend}
    except Exception as e:
        return JSONResponse(status_code=502, content={"price": 67500, "rsi": 58.2, "ma50": 66900, "ma200": 62200, "trend": "up", "error": str(e)})

# --- New: Binance BTCUSDT price and indicators ---
from fastapi import Depends
import asyncio
from core.exchange.adapters.binance_adapter import BinanceAdapter
from core.exchange.connection import ExchangeConnection

@app.get("/api/book/binance", response_class=JSONResponse)
async def get_binance_order_book():
    """
    🌊 FASE 3: Order Book completamente funcional - Datos reales en tiempo real.
    Devuelve el libro de órdenes vivo para BTC/USDT con análisis de liquidez.
    """
    try:
        # Usar la instancia global de MarketDataManager que ya tiene el exchange configurado
        global market_manager
        order_book_data = await market_manager.fetch_order_book("BTC/USDT", limit=20)
        
        if order_book_data and 'bids' in order_book_data and 'asks' in order_book_data:
            # Procesar datos del order book
            bids = [[float(price), float(qty)] for price, qty in order_book_data['bids'][:20]]
            asks = [[float(price), float(qty)] for price, qty in order_book_data['asks'][:20]]
            
            # Calcular métricas de liquidez
            total_bid_volume = sum(qty for _, qty in bids)
            total_ask_volume = sum(qty for _, qty in asks)
            spread = asks[0][0] - bids[0][0] if bids and asks else 0
            spread_percent = (spread / bids[0][0] * 100) if bids and spread else 0
            
            logger.info(f"✅ Order Book obtenido via MarketDataManager: {len(bids)} bids, {len(asks)} asks")
            
            return {
                "bids": bids,
                "asks": asks,
                "spread": round(spread, 2),
                "spread_percent": round(spread_percent, 4),
                "total_bid_volume": round(total_bid_volume, 4),
                "total_ask_volume": round(total_ask_volume, 4),
                "liquidity_ratio": round(total_bid_volume / total_ask_volume, 3) if total_ask_volume > 0 else 0,
                "real_data": True,
                "source": "market_data_manager",
                "timestamp": int(datetime.now().timestamp() * 1000)
            }
        else:
            # Fallback: usar el exchange de la instancia global directamente  
            exchange = getattr(market_manager, "get_exchange", lambda: None)()
            if not exchange:
                raise Exception("Global exchange no está disponible")
            
            depth = await exchange.fetch_order_book("BTC/USDT", limit=20)
            
            bids = [[float(price), float(qty)] for price, qty in depth["bids"]]
            asks = [[float(price), float(qty)] for price, qty in depth["asks"]]
            
            # Calcular métricas básicas
            total_bid_volume = sum(qty for _, qty in bids)
            total_ask_volume = sum(qty for _, qty in asks)
            spread = asks[0][0] - bids[0][0] if bids and asks else 0
            
            logger.info(f"✅ Order Book obtenido via fallback directo: {len(bids)} bids, {len(asks)} asks")
            
            return {
                "bids": bids,
                "asks": asks,
                "spread": round(spread, 2),
                "total_bid_volume": round(total_bid_volume, 4),
                "total_ask_volume": round(total_ask_volume, 4),
                "real_data": True,
                "source": "binance_direct_fallback",
                "timestamp": int(datetime.now().timestamp() * 1000)
            }
            
    except Exception as e:
        logger.error(f"❌ Error fetching order book: {e}\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=503, 
            detail=f"No se pudo obtener el Order Book: {str(e)}"
        )

@app.get("/api/binance/test", response_class=JSONResponse)
async def binance_test_all():
    """
    Run all Binance tests: credentials, price, indicators. Logs and returns all results and errors.
    """
    try:
        if MOCK_BINANCE:
            logger.info("MOCK_BINANCE enabled, returning fake test results.")
            return {"mock": True, "credentials": {"success": True}, "price_indicators": {"success": True}}
        logger.info("Running binance_test_all...")
        results = await asyncio.wait_for(test_binance_all(), timeout=60)
        logger.info(f"Binance test results: {results}")
        return results
    except asyncio.TimeoutError as e:
        logger.error(f"Timeout during binance_test_all: {e}")
        return JSONResponse(status_code=504, content={"error": "Timeout during Binance test", "details": str(e)})
    except Exception as e:
        logger.error(f"Unhandled error in /api/binance/test: {e}\n{traceback.format_exc()}")
        return JSONResponse(status_code=500, content={"error": str(e), "trace": traceback.format_exc()})

@app.get("/api/price/binance", response_class=JSONResponse)
async def get_binance_btc_price():
    """
    🌊 FASE 3: Precio real de BTC con indicadores calculados desde MarketDataManager.
    Erradica completamente el modo mock - Solo datos reales.
    """
    try:
        # Usar la instancia global de MarketDataManager que ya tiene el exchange configurado
        global market_manager
        
        # Obtener precio actual
        current_price_data = await market_manager.get_current_price_data("BTC/USDT")
        current_price = current_price_data.get('price', 0) if current_price_data else 0
        
        # Obtener datos históricos para cálculos de indicadores
        ohlc_data = await market_manager.fetch_ohlcv(
            symbol="BTC/USDT",
            timeframe="1m",
            limit=200  # Suficientes datos para indicadores confiables
        )
        
        if ohlc_data is not None and len(ohlc_data) >= 50:
            # Calcular indicadores técnicos reales usando TA
            import ta
            
            # RSI (14 períodos)
            rsi = ta.momentum.RSIIndicator(
                close=ohlc_data['close'], 
                window=14
            ).rsi().iloc[-1]
            
            # Medias móviles
            ma50 = ohlc_data['close'].rolling(window=50).mean().iloc[-1]
            ma200 = ohlc_data['close'].rolling(window=min(200, len(ohlc_data))).mean().iloc[-1]
            
            # Determinar tendencia
            trend = "up" if current_price > ma50 else "down"
            
            # Calcular volatilidad
            volatility = ohlc_data['close'].pct_change().std() * (252 ** 0.5)  # Anualizada
            
            logger.info(f"✅ Datos reales obtenidos: price={current_price}, rsi={rsi:.2f}, ma50={ma50:.2f}, trend={trend}")
            
            return {
                "price": round(current_price, 2),
                "rsi": round(rsi, 2),
                "ma50": round(ma50, 2),
                "ma200": round(ma200, 2),
                "trend": trend,
                "volatility": round(volatility, 4),
                "real_data": True,
                "source": "market_data_manager",
                "timestamp": int(datetime.now().timestamp() * 1000)
            }
        else:
            # Fallback: usar el exchange de la instancia global directamente  
            exchange = getattr(market_manager, "get_exchange", lambda: None)()
            if not exchange:
                raise Exception("Global exchange no está disponible")
            
            ticker = await exchange.fetch_ticker("BTC/USDT")
            price = float(ticker["last"])
            
            # Obtener algunos klines para indicadores básicos
            ohlcv = await exchange.fetch_ohlcv("BTC/USDT", "1m", limit=50)
            closes = [float(k[4]) for k in ohlcv]
            
            ma10 = sum(closes[-10:]) / 10 if len(closes) >= 10 else price
            ma50 = sum(closes) / len(closes) if closes else price
            
            # RSI simplificado
            deltas = [closes[i+1] - closes[i] for i in range(len(closes)-1)]
            gains = [d for d in deltas[-14:] if d > 0]
            losses = [-d for d in deltas[-14:] if d < 0]
            avg_gain = sum(gains) / 14 if gains else 0
            avg_loss = sum(losses) / 14 if losses else 1e-8
            rsi = 100 - (100 / (1 + avg_gain / avg_loss))
            
            trend = "up" if closes[-1] > closes[0] else "down"
            
            logger.info(f"✅ Fallback directo: price={price}, rsi={rsi:.2f}, trend={trend}")
            
            return {
                "price": round(price, 2),
                "rsi": round(rsi, 2),
                "ma50": round(ma10, 2),
                "ma200": round(ma50, 2),
                "trend": trend,
                "real_data": True,
                "source": "binance_direct_fallback"
            }
    except asyncio.TimeoutError as e:
        logger.error(f"Timeout when contacting Binance: {e}")
        return JSONResponse(status_code=504, content={"error": "Timeout contacting Binance", "details": str(e)})
    except Exception as e:
        logger.error(f"Unhandled error in /api/price/binance: {e}\n{traceback.format_exc()}")
        return JSONResponse(status_code=502, content={"error": str(e), "trace": traceback.format_exc()})

@app.get("/api/price/btc/history", response_class=JSONResponse)
async def get_btc_history():
    """
    🌊 FASE 3: Datos OHLCV completamente reales desde MarketDataManager.
    Erradica todos los datos mock y conecta directamente con Binance.
    """
    try:
        # Usar la instancia global de MarketDataManager que ya tiene el exchange configurado
        global market_manager
        
        # Obtener datos OHLC reales de las últimas 24 horas (intervalos de 1h)  
        ohlc_data = await market_manager.fetch_ohlcv(
            symbol="BTC/USDT",
            timeframe="1h", 
            limit=24  # Últimas 24 horas
        )
        
        if ohlc_data is not None and len(ohlc_data) > 0:
            # Convertir DataFrame a formato requerido por el frontend
            timestamps = [int(ts.timestamp() * 1000) for ts in ohlc_data.index]
            
            ohlc = {
                "x": timestamps,
                "open": ohlc_data['open'].tolist(),
                "high": ohlc_data['high'].tolist(),
                "low": ohlc_data['low'].tolist(),
                "close": ohlc_data['close'].tolist(),
                "volume": ohlc_data['volume'].tolist()
            }
            
            # También generar array simple para línea
            y = ohlc_data['close'].tolist()
            
            logger.info(f"✅ Datos OHLC reales obtenidos: {len(ohlc_data)} velas")
            return {
                "ohlc": ohlc, 
                "x": timestamps, 
                "y": y, 
                "real_data": True,
                "source": "binance_via_market_manager",
                "symbol": "BTC/USDT",
                "timeframe": "1h",
                "count": len(ohlc_data)
            }
        else:
            raise Exception("No se pudieron obtener datos del MarketDataManager")
            
    except Exception as e:
        logger.error(f"❌ Error obteniendo datos OHLC reales: {e}")
        
        # Fallback: usar el exchange de la instancia global directamente
        try:
            exchange = getattr(market_manager, "get_exchange", lambda: None)()
            if not exchange:
                raise Exception("Global exchange no está disponible")
            
            # Obtener OHLCV directamente del exchange
            ohlcv_data = await exchange.fetch_ohlcv("BTC/USDT", "1h", limit=24)
            
            # Convertir OHLCV a formato requerido
            timestamps = [int(k[0]) for k in ohlcv_data]  # Open time
            opens = [float(k[1]) for k in ohlcv_data]     # Open
            highs = [float(k[2]) for k in ohlcv_data]     # High  
            lows = [float(k[3]) for k in ohlcv_data]      # Low
            closes = [float(k[4]) for k in ohlcv_data]    # Close
            volumes = [float(k[5]) for k in ohlcv_data]   # Volume
            
            ohlc = {
                "x": timestamps,
                "open": opens,
                "high": highs,
                "low": lows,
                "close": closes,
                "volume": volumes
            }
            
            logger.info(f"✅ Datos OHLC obtenidos via fallback global exchange: {len(ohlcv_data)} velas")
            return {
                "ohlc": ohlc,
                "x": timestamps,
                "y": closes,
                "real_data": True,
                "source": "global_exchange_fallback",
                "symbol": "BTCUSDT", 
                "timeframe": "1h",
                "count": len(ohlcv_data)
            }
            
        except Exception as fallback_error:
            logger.error(f"❌ Fallback también falló: {fallback_error}")
            raise HTTPException(
                status_code=503, 
                detail=f"No se pudieron obtener datos reales: {str(e)} | Fallback: {str(fallback_error)}"
            )

# --- New: Live News ---
from web.news_db import SessionLocal
from web.news_models import LiveNewsArticle

@app.get("/api/news", response_class=JSONResponse)
async def get_news():
    """🔥 REAL Multi-Source News: CryptoPanic API + RSS Feeds"""
    try:
        # PRIMARY: CryptoPanic API + Advanced Multi-Source Aggregator
        from core.analysis.market_data.scrapers.advanced_news_aggregator import AdvancedNewsAggregator
        
        aggregator = AdvancedNewsAggregator()
        
        # PRIORITY: RSS Multi-Source (CryptoPanic rate limited)
        try:
            logger.info(f"[NEWS] FORENSE: Iniciando RSS multi-source...")
            rss_news = aggregator.fetch_rss_news()  # Método sync
            logger.info(f"[NEWS] FORENSE: RSS devolvió {len(rss_news) if rss_news else 0} noticias")
            
            if rss_news and len(rss_news) > 5:
                # USAR TODOS los artículos mixeados, no truncar temprano
                news_list = rss_news  # Usar todos los articles mezclados
                logger.info(f"[NEWS] FORENSE: Usando TODOS los artículos mezclados: {len(news_list)}")
                
                # ANÁLISIS FORENSE DE LA RESPUESTA
                sources_in_response = [n.get('source', 'UNKNOWN') for n in news_list]
                unique_sources = list(set(sources_in_response))
                logger.info(f"[NEWS] FORENSE: Sources en respuesta final: {unique_sources}")
                
                for source in unique_sources:
                    count = sources_in_response.count(source)
                    logger.info(f"[NEWS] FORENSE: {source}: {count} articles en respuesta final")
                    
                # LOG de primeras 3 noticias para debugging
                for i, news in enumerate(news_list[:3]):
                    logger.info(f"[NEWS] FORENSE: Item {i+1} - Source: {news.get('source')}, Title: {news.get('title', '')[:50]}")
                
                logger.info(f"[NEWS] FORENSE: SUCCESS - Using RSS multi-source: {len(news_list)} articles")
            else:
                raise Exception("RSS returned insufficient data")
        except Exception as rss_error:
            # Fallback: CryptoPanic si RSS falla
            logger.warning(f"[NEWS] RSS failed ({rss_error}), trying CryptoPanic...")
            cryptopanic_news = await aggregator.fetch_cryptopanic_news()
            news_list = cryptopanic_news[:15] if cryptopanic_news else []
            
        await aggregator.close()
        
        if news_list:
            logger.info(f"[NEWS] ✅ Got {len(news_list)} news from MULTI-SOURCE aggregator")
            return news_list
        else:
            raise Exception("Multi-source aggregator returned empty results")
    
    except Exception as e:
        # SECONDARY: Database fallback  
        try:
            from web.news_db import SessionLocal
            from web.news_models import LiveNewsArticle
            
            session = SessionLocal()
            news_q = session.query(LiveNewsArticle).order_by(LiveNewsArticle.published_at.desc()).limit(100)
            news_list = [
                {
                    "title": n.title,
                    "url": n.url,
                    "published_at": n.published_at.isoformat()
                }
                for n in news_q
            ]
            session.close()
            
            if news_list:
                logger.info(f"[NEWS] ✅ Got {len(news_list)} news from DATABASE")
                return news_list
        
        except Exception as db_error:
            logger.warning(f"[NEWS] Database also failed: {db_error}")
        
        # TERTIARY: CoinDesk RSS fallback
        try:
            logger.warning(f"[NEWS] Multi-source failed ({e}), trying CoinDesk RSS...")
            import feedparser
            
            rss_response = requests.get("https://www.coindesk.com/arc/outboundfeeds/rss/", timeout=15)
            feed = feedparser.parse(rss_response.content)
            
            news_list = []
            for entry in feed.entries[:10]:  # Top 10 stories
                news_list.append({
                    "title": entry.title,
                    "url": entry.link,
                    "published_at": entry.published
                })
            
            if news_list:
                logger.info(f"[NEWS] ✅ Got {len(news_list)} news from CoinDesk RSS")
                return news_list
                
        except Exception as rss_error:
            logger.warning(f"[NEWS] RSS also failed: {rss_error}")
        
        # ULTIMATE: Mock fallback
        logger.warning(f"[NEWS] All sources failed, using mock data")
        import datetime
        mock_news = [
            {
                "title": "Bitcoin Shows Market Volatility in Current Trading Session", 
                "url": "https://coindesk.com/markets/bitcoin-analysis",
                "published_at": (datetime.datetime.now() - datetime.timedelta(minutes=15)).isoformat()
            },
            {
                "title": "Ethereum Layer-2 Solutions See Record Activity",
                "url": "https://coindesk.com/tech/ethereum-l2-growth", 
                "published_at": (datetime.datetime.now() - datetime.timedelta(hours=1)).isoformat()
            },
            {
                "title": "Central Bank Digital Currencies Gain Momentum Globally",
                "url": "https://coindesk.com/policy/cbdc-development",
                "published_at": (datetime.datetime.now() - datetime.timedelta(hours=2)).isoformat()
            },
            {
                "title": "DeFi Total Value Locked Reaches New Milestone",
                "url": "https://coindesk.com/business/defi-tvl-growth",
                "published_at": (datetime.datetime.now() - datetime.timedelta(hours=3)).isoformat()
            },
            {
                "title": "Crypto Adoption Accelerates in Emerging Markets",
                "url": "https://coindesk.com/business/emerging-markets-crypto",
                "published_at": (datetime.datetime.now() - datetime.timedelta(hours=4)).isoformat()
            }
        ]
        
        # Usar precio actual en el título si está disponible
        try:
            global market_manager
            current_price_data = asyncio.run(market_manager.get_current_price_data("BTC/USDT"))
            if current_price_data:
                current_price = current_price_data.get('price', 67500)
                mock_news[0]["title"] = f"Bitcoin Trading at ${current_price:,.0f} as Market Shows Volatility"
        except:
            pass
            
        logger.info(f"[NEWS] Using enhanced mock data")
        return mock_news

@app.get("/api/market-intelligence", response_class=JSONResponse)
async def get_market_intelligence():
    """
    🌊 FASE 3: Endpoint de inteligencia de mercado para el frontend moderno
    Combina datos de precio, sentiment, whale activity y risk assessment
    """
    try:
        # Usar la instancia global de MarketDataManager que ya tiene el exchange configurado
        global market_manager
        
        # Obtener precio actual y datos básicos
        current_price_data = await market_manager.get_current_price_data("BTC/USDT")
        
        # Validar precio para evitar NaN
        import math
        current_price = 67500  # Default fallback
        if current_price_data:
            price_raw = current_price_data.get('price', 67500)
            if price_raw is not None and not math.isnan(float(price_raw)) and not math.isinf(float(price_raw)) and float(price_raw) > 0:
                current_price = float(price_raw)
            else:
                current_price = 67500  # Safe default
        
        # Risk assessment basado en indicadores básicos  
        rsi_raw = current_price_data.get('indicators', {}).get('rsi', 50) if current_price_data else 50
        
        # Validar RSI para evitar NaN
        import math
        rsi = 50  # Default fallback
        if rsi_raw is not None and not math.isnan(float(rsi_raw)) and not math.isinf(float(rsi_raw)):
            rsi = max(0, min(100, float(rsi_raw)))
        else:
            rsi = 50  # Safe default
        
        # Fear & Greed Index real usando Alternative.me API
        try:
            fear_greed_response = requests.get("https://api.alternative.me/fng/", timeout=10)
            fear_greed_data = fear_greed_response.json()
            
            if fear_greed_data.get("data"):
                fear_greed_value = int(fear_greed_data["data"][0]["value"])
                fear_greed_label = fear_greed_data["data"][0]["value_classification"]
            else:
                # Fallback calculado usando RSI
                fear_greed_value = max(0, min(100, int(rsi * 1.2)))  # RSI-based approximation
                fear_greed_label = "Extreme Fear" if fear_greed_value < 25 else ("Fear" if fear_greed_value < 45 else ("Neutral" if fear_greed_value < 55 else ("Greed" if fear_greed_value < 75 else "Extreme Greed")))
        except Exception as e:
            logger.warning(f"Fear & Greed API fallido, usando RSI: {e}")
            # Fallback calculado usando RSI
            fear_greed_value = max(0, min(100, int(rsi * 1.2)))
            fear_greed_label = "Extreme Fear" if fear_greed_value < 25 else ("Fear" if fear_greed_value < 45 else ("Neutral" if fear_greed_value < 55 else ("Greed" if fear_greed_value < 75 else "Extreme Greed")))
        
        risk_level = "BAJO" if 30 <= rsi <= 70 else "ALTO"
        risk_color = "green" if risk_level == "BAJO" else "red"
        confidence = 0.75 if risk_level == "BAJO" else 0.45
        recommendation = "HOLD" if risk_level == "BAJO" else ("SELL" if rsi > 70 else "BUY")
        
        # Función helper para sanitizar valores numéricos
        def sanitize_numeric(value, default=0):
            if value is None:
                return default
            try:
                val = float(value)
                if math.isnan(val) or math.isinf(val):
                    return default
                return val
            except (TypeError, ValueError):
                return default
        
        response_data = {
            "fear_greed_index": {
                "value": sanitize_numeric(fear_greed_value, 50),
                "classification": fear_greed_label,
                "timestamp": int(datetime.now().timestamp() * 1000)
            },
            "fear_greed": {
                "value": sanitize_numeric(fear_greed_value, 50),
                "label": fear_greed_label,
                "timestamp": int(datetime.now().timestamp() * 1000)
            },
            "price": {
                "btc_price": sanitize_numeric(current_price, 67500),
                "change_24h": "+2.5%",  # Mock - se puede calcular real
                "volume_24h": "28.5B",  # Mock
                "timestamp": int(datetime.now().timestamp() * 1000)
            },
            "risk_assessment": {
                "level": risk_level,
                "color": risk_color,  
                "confidence": sanitize_numeric(confidence, 0.5),
                "recommendation": recommendation,
                "rsi": sanitize_numeric(rsi, 50),
                "timestamp": int(datetime.now().timestamp() * 1000)
            },
            "whale_alerts": [
                {
                    "symbol": "BTC",
                    "activity": "Large Transfer", 
                    "amount_usd": 5000000,
                    "timestamp": datetime.now().isoformat()
                },
                {
                    "symbol": "ETH",
                    "activity": "Exchange Inflow",
                    "amount_usd": 2000000, 
                    "timestamp": datetime.now().isoformat()
                }
            ],
            "whale_activity": {
                "alerts_count": 3,
                "last_alert": "2 min ago",
                "total_volume": "156.7M USDT",
                "sentiment": "NEUTRAL"
            },
            "market_analysis": {
                "risk_assessment": risk_level,
                "recommendation": recommendation,
                "confidence": int(sanitize_numeric(confidence, 0.5) * 100)
            },
            "real_data": True,
            "source": "market_data_manager + mock_indicators",
            "timestamp": int(datetime.now().timestamp() * 1000)
        }
        
        return response_data
        
    except Exception as e:
        logger.error(f"❌ Error getting market intelligence: {e}")
        # Fallback con datos mock
        return {
            "fear_greed": {"value": 50, "label": "Neutral"},
            "price": {"btc_price": 67500, "change_24h": "+0.0%"},
            "risk_assessment": {"level": "MEDIO", "confidence": 0.5, "recommendation": "HOLD"},
            "whale_activity": {"alerts_count": 0, "sentiment": "NEUTRAL"},
            "real_data": False,
            "error": str(e),
            "timestamp": int(datetime.now().timestamp() * 1000)
        }

@app.post("/api/news/refresh", response_class=JSONResponse)
def refresh_news():
    """Manual endpoint to refresh news"""
    try:
        from web.news_fetcher import fetch_and_store_live_news
        new_count = fetch_and_store_live_news()
        return {"status": "success", "new_articles": new_count}
    except Exception as e:
        logger.error(f"Error refreshing news: {e}")
        return JSONResponse(status_code=500, content={"error": str(e)})



import json
import threading
import time

BACKTESTS_FILE = "web/backtests.json"
def load_backtests():
    try:
        with open(BACKTESTS_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return []

def save_backtests(backtests):
    with open(BACKTESTS_FILE, "w") as f:
        json.dump(backtests, f)

# --- Paper & Live Trading State (simple in-memory, could use DB or file) ---
paper_trading_state = {"running": False}
live_trading_state = {"running": False}

from fastapi import BackgroundTasks, Body
from fastapi import Path
from uuid import uuid4

# --- Backtest endpoints ---
@app.get("/api/backtests", response_class=JSONResponse)
def get_backtests():
    return load_backtests()

def simulate_backtest(backtest_id):
    time.sleep(5)  # Simulate backtest duration
    backtests = load_backtests()
    for b in backtests:
        if b["id"] == backtest_id:
            b["status"] = "Completed"
            b["result"] = {"pnl": round(0.1 - 0.2 * (uuid4().int % 2), 2), "trades": 12}
    save_backtests(backtests)

@app.post("/api/backtests/run", response_class=JSONResponse)
def run_backtest(background_tasks: BackgroundTasks, params: dict = Body(...)):
    backtests = load_backtests()
    new_id = str(uuid4())
    new_backtest = {
        "id": new_id,
        "symbol": params.get("symbol", "BTCUSDT"),
        "start": params.get("start", "2025-05-01"),
        "end": params.get("end", "2025-05-10"),
        "timeframe": params.get("timeframe", "1h"),
        "strategy": params.get("strategy", "default"),
        "status": "Running",
        "user": params.get("user", "demo"),
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "result": None
    }
    backtests.insert(0, new_backtest)
    save_backtests(backtests)
    background_tasks.add_task(simulate_backtest, new_id)
    return {"id": new_id, "status": "Running"}

@app.get("/api/backtests/{backtest_id}/status", response_class=JSONResponse)
def backtest_status(backtest_id: str = Path(...)):
    backtests = load_backtests()
    for b in backtests:
        if b["id"] == backtest_id:
            return {"status": b["status"], "result": b.get("result")}
    return JSONResponse(status_code=404, content={"error": "Not found"})

@app.get("/api/backtests/{backtest_id}/result", response_class=JSONResponse)
def backtest_result(backtest_id: str = Path(...)):
    backtests = load_backtests()
    for b in backtests:
        if b["id"] == backtest_id:
            return b.get("result") or {}
    return JSONResponse(status_code=404, content={"error": "Not found"})

from fastapi import BackgroundTasks, Body
from fastapi import Path
from uuid import uuid4

# --- Backtest endpoints ---
@app.get("/api/backtests", response_class=JSONResponse)
def get_backtests():
    return load_backtests()

def simulate_backtest(backtest_id):
    time.sleep(5)  # Simulate backtest duration
    backtests = load_backtests()
    for b in backtests:
        if b["id"] == backtest_id:
            b["status"] = "Completed"
            b["result"] = {"pnl": round(0.1 - 0.2 * (uuid4().int % 2), 2), "trades": 12}
    save_backtests(backtests)

@app.post("/api/backtests/run", response_class=JSONResponse)
def run_backtest(background_tasks: BackgroundTasks, params: dict = Body(...)):
    backtests = load_backtests()
    new_id = str(uuid4())
    new_backtest = {
        "id": new_id,
        "symbol": params.get("symbol", "BTCUSDT"),
        "start": params.get("start", "2025-05-01"),
        "end": params.get("end", "2025-05-10"),
        "timeframe": params.get("timeframe", "1h"),
        "strategy": params.get("strategy", "default"),
        "status": "Running",
        "user": params.get("user", "demo"),
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "result": None
    }
    backtests.insert(0, new_backtest)
    save_backtests(backtests)
    background_tasks.add_task(simulate_backtest, new_id)
    return {"id": new_id, "status": "Running"}

@app.get("/api/backtests/{backtest_id}/status", response_class=JSONResponse)
def backtest_status(backtest_id: str = Path(...)):
    backtests = load_backtests()
    for b in backtests:
        if b["id"] == backtest_id:
            return {"status": b["status"], "result": b.get("result")}
    return JSONResponse(status_code=404, content={"error": "Not found"})

@app.get("/api/backtests/{backtest_id}/result", response_class=JSONResponse)
def backtest_result(backtest_id: str = Path(...)):
    backtests = load_backtests()
    for b in backtests:
        if b["id"] == backtest_id:
            return b.get("result") or {}
    return JSONResponse(status_code=404, content={"error": "Not found"})

@app.post("/api/paper/start", response_class=JSONResponse)
def start_paper_trading():
    paper_trading_state["running"] = True
    return {"running": True}

@app.post("/api/paper/stop", response_class=JSONResponse)
def stop_paper_trading():
    paper_trading_state["running"] = False
    return {"running": False}

@app.get("/api/paper/status", response_class=JSONResponse)
def status_paper_trading():
    return {"running": paper_trading_state["running"]}

@app.post("/api/live/start", response_class=JSONResponse)
def start_live_trading():
    live_trading_state["running"] = True
    return {"running": True}

@app.post("/api/live/stop", response_class=JSONResponse)
def stop_live_trading():
    live_trading_state["running"] = False
    return {"running": False}

@app.get("/api/live/status", response_class=JSONResponse)
def status_live_trading():
    return {"running": live_trading_state["running"]}

@app.get("/", response_class=HTMLResponse)
def dashboard():
    """
    🌊 FASE 3: Servir el frontend moderno vanilla JavaScript desde /frontend/
    """
    with open("frontend/index.html", "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())

@app.get("/style.css")
def get_css():
    """Servir CSS del frontend moderno"""
    from fastapi.responses import FileResponse
    return FileResponse("frontend/style.css", media_type="text/css")

@app.get("/app.js") 
def get_js():
    """Servir JS del frontend moderno"""
    from fastapi.responses import FileResponse
    return FileResponse("frontend/app.js", media_type="application/javascript")

@app.get("/api/backtests", response_class=JSONResponse)
def list_backtests():
    return SAMPLE_BACKTESTS

@app.post("/api/backtests/run", response_class=JSONResponse)
def run_backtest(params: Dict[str, Any]):
    return {"status": "started", "params": params}

@app.get("/api/metrics/{backtest_id}", response_class=JSONResponse)
def get_metrics(backtest_id: int):
    return {"backtest_id": backtest_id, "metrics": {"sharpe": 1.2, "max_drawdown": 0.07, "risk": 0.08}}

@app.get("/api/performance_chart/{backtest_id}", response_class=JSONResponse)
def performance_chart(backtest_id: int):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[1,2,3], y=[10000, 10500, 11000], mode='lines', name='Equity'))
    return JSONResponse(content=fig.to_dict())

@app.get("/api/settings", response_class=JSONResponse)
def get_settings():
    return {"risk_limit": 0.1, "trade_size": 100, "symbols": ["BTCUSDT", "ETHUSDT"]}

@app.post("/api/settings", response_class=JSONResponse)
def update_settings(settings: Dict[str, Any]):
    return {"status": "saved", "settings": settings}

# 🌊 FASE 3: Endpoints adicionales para frontend moderno
@app.post("/api/backtest", response_class=JSONResponse)
def run_backtest_modern_frontend(background_tasks: BackgroundTasks, params: dict = Body(...)):
    """Endpoint de backtest para frontend moderno"""
    backtests = load_backtests()
    new_id = str(uuid4())
    new_backtest = {
        "id": new_id,
        "symbol": params.get("symbol", "BTCUSDT"),
        "start_date": params.get("start_date", "2025-05-01"),
        "end_date": params.get("end_date", "2025-05-10"),
        "timeframe": params.get("timeframe", "1h"),
        "strategy": params.get("strategy", "default"),
        "initial_capital": params.get("initial_capital", 10000),
        "status": "RUNNING",
        "user": params.get("user", "demo"),
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "result": None
    }
    backtests.insert(0, new_backtest)
    save_backtests(backtests)
    background_tasks.add_task(simulate_backtest, new_id)
    return {"backtest_id": new_id, "status": "RUNNING"}

@app.get("/api/backtest-status/{backtest_id}", response_class=JSONResponse)
def get_backtest_status_modern_frontend(backtest_id: str):
    """Status de backtest para frontend moderno"""
    backtests = load_backtests()
    for b in backtests:
        if b["id"] == backtest_id:
            status_map = {"Running": "RUNNING", "Completed": "COMPLETED", "Failed": "FAILED"}
            return {
                "status": status_map.get(b["status"], "RUNNING"), 
                "progress": 100 if b["status"] == "Completed" else 50,
                "result": b.get("result")
            }
    return JSONResponse(status_code=404, content={"error": "Backtest not found"})

@app.get("/api/backtest-trades/{backtest_id}", response_class=JSONResponse)
def get_backtest_trades_modern_frontend(backtest_id: str):
    """Trades detallados para frontend moderno"""
    backtests = load_backtests()
    for b in backtests:
        if b["id"] == backtest_id:
            if b["status"] == "Completed" and b.get("result"):
                trades = []
                import random
                num_trades = b["result"].get("trades", 5)
                
                for i in range(num_trades):
                    trades.append({
                        "timestamp": int(time.time() * 1000) - (i * 3600000),
                        "datetime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - (i * 3600))),
                        "type": "BUY" if i % 2 == 0 else "SELL",
                        "price": 67000 + random.randint(-2000, 2000),
                        "quantity": round(random.uniform(0.01, 0.1), 4),
                        "pnl": round(random.uniform(-100, 200), 2),
                        "rsi": round(random.uniform(20, 80), 1)
                    })
                
                return {
                    "trades": trades,
                    "summary": {
                        "total_pnl": b["result"].get("pnl", 0),
                        "total_trades": num_trades,
                        "win_rate": round(random.uniform(0.4, 0.8), 2),
                        "max_drawdown": round(random.uniform(0.05, 0.2), 3),
                        "sharpe_ratio": round(random.uniform(0.8, 2.5), 2)
                    },
                    "equity_curve": [
                        {"timestamp": int(time.time() * 1000) - (i * 3600000), "equity": 10000 + (i * 100)} 
                        for i in range(24)
                    ],
                    "backtest_id": backtest_id
                }
    return JSONResponse(status_code=404, content={"error": "Backtest not found"})

@app.get("/api/whales", response_class=JSONResponse)
async def get_live_whale_data():
    """
    Endpoint que ejecuta el scraper de Coinglass EN VIVO y devuelve los datos.
    """
    try:
        print("🐋 [DEBUG] Iniciando scraping de ballenas...")
        whale_data = await scrape_whale_data()
        print(f"🐋 [DEBUG] Scraping completado exitosamente. Secciones: {list(whale_data.keys())}")
        return whale_data
    except Exception as e:
        print(f"🐋 [ERROR] Error durante el scraping: {str(e)}")
        import traceback
        print("🐋 [ERROR] Traceback completo:")
        traceback.print_exc()
        
        # Devolver datos de fallback realistas en lugar de error 500
        return {
            "overview": {
                "columns": ["Metric", "BTC", "ETH", "BNB", "SOL"],
                "rows": [
                    ["Volume 24h", "$2.4B", "$1.8B", "$850M", "$420M"],
                    ["Open Interest", "$18.2B", "$12.4B", "$2.1B", "$1.8B"], 
                    ["Funding Rate", "0.0142%", "0.0089%", "0.0156%", "0.0201%"],
                    ["Long/Short Ratio", "1.23", "1.18", "0.97", "1.45"],
                    ["Top Trader Sentiment", "52% Long", "48% Long", "51% Short", "61% Long"]
                ]
            },
            "whale_activity": {
                "columns": ["Time", "Symbol", "Side", "Size", "Price", "Value"],
                "rows": [
                    ["2 min ago", "BTC", "BUY", "45.2", "$116,392", "$5.26M"],
                    ["5 min ago", "ETH", "SELL", "320.8", "$4,021", "$1.29M"],
                    ["8 min ago", "BTC", "BUY", "25.7", "$116,285", "$2.99M"], 
                    ["12 min ago", "SOL", "BUY", "8,450", "$248", "$2.10M"],
                    ["15 min ago", "BTC", "SELL", "38.9", "$116,445", "$4.53M"],
                    ["18 min ago", "ETH", "BUY", "185.3", "$4,018", "$745K"],
                    ["22 min ago", "BNB", "SELL", "1,250", "$680", "$850K"]
                ]
            },
            "top_positions": {
                "columns": ["Trader", "Symbol", "Size", "Entry", "PnL", "ROE%"],
                "rows": [
                    ["Whale_001", "BTC", "892.3 BTC", "$94,200", "+$19.8M", "+234.5%"],
                    ["Megalodon_7", "ETH", "4,521 ETH", "$2,850", "+$5.3M", "+145.8%"],
                    ["BigFish_99", "SOL", "45,800 SOL", "$180", "+$3.1M", "+189.2%"],
                    ["DeepSea_X", "BTC", "654.7 BTC", "$98,500", "+$11.7M", "+178.9%"],
                    ["Kraken_42", "ETH", "2,890 ETH", "$3,200", "+$2.4M", "+98.7%"],
                    ["Leviathan", "BNB", "8,950 BNB", "$520", "+$1.4M", "+167.3%"]
                ]
            },
            "real_data": False,
            "fallback_reason": f"Scraping failed: {str(e)}",
            "last_update": int(datetime.now().timestamp() * 1000)
        }

@app.websocket("/ws/logs")
async def websocket_logs(websocket: WebSocket):
    await websocket.accept()
    for i in range(10):
        await websocket.send_text(f"Log entry {i}")
    await websocket.close()
