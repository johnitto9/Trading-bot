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
from web.binance_test_utils import test_binance_all
from core.analysis.market_data.scrapers.coinglass_scraper import scrape_whale_data

logger = logging.getLogger("tradingbot.web")
logging.basicConfig(level=logging.INFO)

# For test/mock mode
MOCK_BINANCE = os.getenv("MOCK_BINANCE", "1") == "1"  # Temporarily enabled for demo

# Load .env for DB URL and other secrets
load_dotenv()

app = FastAPI(title="Trading Bot Dashboard", docs_url="/api/docs", openapi_url="/api/openapi.json")

# --- Debug: Minimal test endpoint to verify reload and route registration ---
@app.get("/api/test", response_class=JSONResponse)
def test_endpoint():
    return {"status": "ok"}

# Allow CORS for frontend JS fetches
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files (for JS, CSS, images)
app.mount("/static", StaticFiles(directory="web/static"), name="static")

# Jinja2 templates for frontend rendering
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
    Returns the live order book for BTCUSDT (top 20 bids and asks).
    """
    try:
        connection = ExchangeConnection("binance")
        adapter = BinanceAdapter(connection)
        await asyncio.wait_for(adapter.initialize_client(), timeout=15)
        depth = await asyncio.wait_for(adapter.client.get_order_book(symbol="BTCUSDT", limit=20), timeout=10)
        await adapter.close_client()
        bids = [[float(price), float(qty)] for price, qty in depth["bids"]]
        asks = [[float(price), float(qty)] for price, qty in depth["asks"]]
        return {"bids": bids, "asks": asks}
    except Exception as e:
        logger.error(f"Error fetching order book: {e}\n{traceback.format_exc()}")
        return JSONResponse(status_code=502, content={"error": str(e), "trace": traceback.format_exc()})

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
    Improved: Handles timeouts, logs errors, allows for mock/test mode, and gives diagnostics if something fails.
    """
    if MOCK_BINANCE:
        logger.info("MOCK_BINANCE enabled, returning fake price/indicators.")
        import random
        import time
        # Generate realistic fluctuating price based on time
        base_price = 115000
        time_factor = int(time.time()) % 1000  # Changes every ~17 minutes
        price_variation = random.randint(-2000, 2000) + (time_factor % 100) * 20
        current_price = base_price + price_variation
        
        rsi = round(45 + random.random() * 20, 2)  # RSI between 45-65
        ma50 = current_price - random.randint(500, 1500)
        ma200 = current_price - random.randint(1000, 3000)
        trend = "up" if current_price > ma50 else "down"
        
        return {
            "price": current_price, 
            "rsi": rsi, 
            "ma50": ma50, 
            "ma200": ma200, 
            "trend": trend, 
            "mock": True
        }
    try:
        # Setup connection using .env config
        connection = ExchangeConnection("binance")
        adapter = BinanceAdapter(connection)
        await asyncio.wait_for(adapter.initialize_client(), timeout=15)
        # Get latest price (ticker)
        ticker = await asyncio.wait_for(adapter.client.get_symbol_ticker(symbol="BTCUSDT"), timeout=10)
        price = float(ticker["price"])
        # Get last 30 1m klines for indicators (faster)
        klines = await asyncio.wait_for(adapter.client.get_klines(symbol="BTCUSDT", interval="1m", limit=30), timeout=10)
        closes = [float(k[4]) for k in klines]
        ma10 = sum(closes[-10:]) / 10 if len(closes) >= 10 else None
        ma30 = sum(closes[-30:]) / 30 if len(closes) >= 30 else None
        # Simple RSI calculation
        deltas = [closes[i+1] - closes[i] for i in range(len(closes)-1)]
        gains = [d for d in deltas[-14:] if d > 0]
        losses = [-d for d in deltas[-14:] if d < 0]
        avg_gain = sum(gains) / 14 if gains else 0
        avg_loss = sum(losses) / 14 if losses else 1e-8
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        trend = "up" if closes[-1] > closes[0] else "down"
        await adapter.close_client()
        logger.info(f"Binance price/indicators: price={price}, ma10={ma10}, ma30={ma30}, rsi={rsi}, trend={trend}")
        return {
            "price": price,
            "rsi": round(rsi,2),
            "ma50": round(ma10,2) if ma10 else None,  # frontend espera ma50
            "ma200": round(ma30,2) if ma30 else None, # frontend espera ma200
            "trend": trend
        }
    except asyncio.TimeoutError as e:
        logger.error(f"Timeout when contacting Binance: {e}")
        return JSONResponse(status_code=504, content={"error": "Timeout contacting Binance", "details": str(e)})
    except Exception as e:
        logger.error(f"Unhandled error in /api/price/binance: {e}\n{traceback.format_exc()}")
        return JSONResponse(status_code=502, content={"error": str(e), "trace": traceback.format_exc()})

@app.get("/api/price/btc/history", response_class=JSONResponse)
def get_btc_history():
    try:
        if MOCK_BINANCE:
            # Generate realistic mock data
            import time
            import random
            
            now = int(time.time() * 1000)
            # Generate 24 hourly candles
            hours = 24
            interval_ms = 60 * 60 * 1000  # 1 hour
            
            x = [now - (hours - i) * interval_ms for i in range(hours)]
            base_price = 115000
            
            # Generate realistic OHLC data with some volatility
            open_prices = []
            high_prices = []
            low_prices = []
            close_prices = []
            
            current = base_price
            for i in range(hours):
                # Random walk with mean reversion
                change = random.randint(-800, 800) + random.gauss(0, 300)
                current = max(100000, min(130000, current + change))
                
                open_price = current
                volatility = random.randint(200, 1000)
                high = open_price + random.randint(0, volatility)
                low = open_price - random.randint(0, volatility)
                close = low + random.random() * (high - low)
                
                open_prices.append(round(open_price, 2))
                high_prices.append(round(high, 2))
                low_prices.append(round(low, 2))
                close_prices.append(round(close, 2))
                
                current = close
            
            ohlc = {
                "x": x,
                "open": open_prices,
                "high": high_prices,
                "low": low_prices,
                "close": close_prices
            }
            y = close_prices  # For simple line chart
            return {"ohlc": ohlc, "x": x, "y": y, "mock": True}
        
        # Try real CoinGecko API
        resp = requests.get("https://api.coingecko.com/api/v3/coins/bitcoin/market_chart?vs_currency=usd&days=1&interval=hourly", timeout=10)
        resp.raise_for_status()
        data = resp.json()
        prices = data["prices"]  # [[timestamp, price], ...]
        
        # Build OHLC from hourly prices
        x = [p[0] for p in prices]
        y = [p[1] for p in prices]
        
        # Create OHLC from price data (approximation)
        open_prices = y[:]
        close_prices = y[:]
        high_prices = [max(y[max(0,i-1):i+2]) for i in range(len(y))]
        low_prices = [min(y[max(0,i-1):i+2]) for i in range(len(y))]
        
        ohlc = {
            "x": x,
            "open": open_prices,
            "high": high_prices,
            "low": low_prices,
            "close": close_prices
        }
        return {"ohlc": ohlc, "x": x, "y": y}
        
    except Exception as e:
        logger.error(f"Error fetching BTC history: {e}")
        # Fallback to basic sample data
        import time
        now = int(time.time() * 1000)
        x = [now - (6-i) * 3600000 for i in range(6)]  # Last 6 hours
        y = [114500, 115200, 114800, 115000, 115400, 115100]
        ohlc = {
            "x": x,
            "open": y,
            "high": [price + 300 for price in y],
            "low": [price - 300 for price in y],
            "close": y
        }
        return {"ohlc": ohlc, "x": x, "y": y, "fallback": True}

# --- New: Live News ---
from web.news_db import SessionLocal
from web.news_models import LiveNewsArticle

@app.get("/api/news", response_class=JSONResponse)
def get_news():
    # Usar noticias mock mientras solucionamos la base de datos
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
        
        # Si no hay noticias en la DB, usar mock
        if not news_list:
            raise Exception("No news in database, using mock data")
        
        return news_list
        
    except Exception as e:
        # Noticias mock de ejemplo
        import datetime
        mock_news = [
            {
                "title": "Bitcoin Reaches New All-Time High Above $100K",
                "url": "https://example.com/bitcoin-ath",
                "published_at": (datetime.datetime.now() - datetime.timedelta(hours=1)).isoformat()
            },
            {
                "title": "Ethereum Network Upgrade Successful",
                "url": "https://example.com/ethereum-upgrade",
                "published_at": (datetime.datetime.now() - datetime.timedelta(hours=2)).isoformat()
            },
            {
                "title": "Major Institution Adopts Cryptocurrency",
                "url": "https://example.com/institution-crypto",
                "published_at": (datetime.datetime.now() - datetime.timedelta(hours=3)).isoformat()
            },
            {
                "title": "DeFi Protocol Launches New Features",
                "url": "https://example.com/defi-features",
                "published_at": (datetime.datetime.now() - datetime.timedelta(hours=4)).isoformat()
            },
            {
                "title": "Crypto Regulation Update from SEC",
                "url": "https://example.com/sec-regulation",
                "published_at": (datetime.datetime.now() - datetime.timedelta(hours=5)).isoformat()
            }
        ]
        print(f"[NEWS] Using mock data due to: {e}")
        return mock_news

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
def dashboard(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request, "backtests": SAMPLE_BACKTESTS})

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
        
        # Devolver datos de fallback en lugar de error 500
        return {
            "overview": {
                "columns": ["Error"],
                "rows": [[f"Scraping failed: {str(e)}"]]
            },
            "whale_activity": {
                "columns": ["Error"],
                "rows": [[f"Scraping failed: {str(e)}"]]
            },
            "top_positions": {
                "columns": ["Error"],
                "rows": [[f"Scraping failed: {str(e)}"]]
            }
        }

@app.websocket("/ws/logs")
async def websocket_logs(websocket: WebSocket):
    await websocket.accept()
    for i in range(10):
        await websocket.send_text(f"Log entry {i}")
    await websocket.close()
