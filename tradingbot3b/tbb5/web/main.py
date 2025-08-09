"""
FastAPI-based web dashboard for the Trading Bot.
Serves both the API and the frontend (dashboard GUI).
"""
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

logger = logging.getLogger("tradingbot.web")
logging.basicConfig(level=logging.INFO)

# For test/mock mode
MOCK_BINANCE = os.getenv("MOCK_BINANCE", "0") == "1"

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
        return {"price": 69000, "rsi": 50, "ma50": 68000, "ma200": 67000, "trend": "up", "mock": True}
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
        resp = requests.get("https://api.coingecko.com/api/v3/coins/bitcoin/market_chart?vs_currency=usd&days=7")
        data = resp.json()
        prices = data["prices"]  # [[timestamp, price], ...]
        # Try to get ohlc if available
        ohlc = data.get("ohlc")
        if not ohlc:
            # Build fake OHLC from prices (use price as open/close, and rolling min/max for high/low)
            x = [p[0] for p in prices]
            y = [p[1] for p in prices]
            open_ = [y[i] for i in range(len(y))]
            close = [y[i] for i in range(len(y))]
            high = [max(y[max(0,i-2):i+1]) for i in range(len(y))]
            low = [min(y[max(0,i-2):i+1]) for i in range(len(y))]
            ohlc = {
                "x": x,
                "open": open_,
                "high": high,
                "low": low,
                "close": close
            }
        else:
            # If true OHLC present (not in CoinGecko market_chart), parse accordingly
            pass
        x = [p[0] for p in prices]
        y = [p[1] for p in prices]
        return {"ohlc": ohlc, "x": x, "y": y}
    except Exception as e:
        # Fallback to sample data
        x = [1715385600000, 1715472000000, 1715558400000, 1715644800000, 1715731200000, 1715817600000]
        y = [65500, 66200, 66800, 67000, 67400, 67500]
        ohlc = {
            "x": x,
            "open": y,
            "high": [max(y[max(0,i-2):i+1]) for i in range(len(y))],
            "low": [min(y[max(0,i-2):i+1]) for i in range(len(y))],
            "close": y
        }
        return {"ohlc": ohlc, "x": x, "y": y, "error": str(e)}

# --- New: Live News ---
@app.get("/api/news", response_class=JSONResponse)
def get_news():
    try:
        # Example: CryptoPanic API (public, but requires API key for full features)
        resp = requests.get("https://cryptopanic.com/api/v1/posts/?auth_token=demo&currencies=BTC")
        items = resp.json().get("results", [])
        headlines = [{"title": i["title"], "url": i["url"]} for i in items][:6]
        if not headlines:
            raise Exception("No news")
        return headlines
    except Exception as e:
        # Fallback to sample headlines
        return [
            {"title": "Bitcoin rallies as ETF inflows surge", "url": "#"},
            {"title": "Fed hints at rate pause, markets react", "url": "#"},
            {"title": "ETH 2.0 staking hits new record", "url": "#"},
            {"title": "Binance launches new derivatives product", "url": "#"}
        ]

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

@app.websocket("/ws/logs")
async def websocket_logs(websocket: WebSocket):
    await websocket.accept()
    for i in range(10):
        await websocket.send_text(f"Log entry {i}")
    await websocket.close()
