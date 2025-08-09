#!/usr/bin/env python3
"""
Servidor de prueba mínimo para verificar que la aplicación básica funciona
"""

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import logging

# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Crear aplicación FastAPI
app = FastAPI(title="Trading Bot Test Server")

# Montar archivos estáticos
app.mount("/static", StaticFiles(directory="web/static"), name="static")

# Templates
templates = Jinja2Templates(directory="web/templates")

@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    """Página principal del dashboard"""
    return templates.TemplateResponse("dashboard.html", {"request": request, "backtests": []})

@app.get("/api/test")
def test_endpoint():
    """Endpoint de prueba"""
    return {"status": "ok", "message": "Server is working!"}

@app.get("/api/whales")
async def get_whale_data_test():
    """Endpoint de prueba para whale data"""
    return {
        "overview": {
            "columns": ["Metric", "Value"],
            "rows": [
                ["Test Metric 1", "$1,000,000"],
                ["Test Metric 2", "50%"],
                ["Status", "Server funcionando!"]
            ]
        },
        "whale_activity": {
            "columns": ["Time", "Address", "Action", "Amount"],
            "rows": [
                ["10:30", "0x1234...5678", "BUY", "1,500 ETH"],
                ["10:25", "0xabcd...efgh", "SELL", "2,000 BTC"],
                ["10:20", "0x9876...5432", "BUY", "500 ETH"]
            ]
        },
        "top_positions": {
            "columns": ["Rank", "Trader", "Position", "Value"],
            "rows": [
                ["1", "Trader A", "Long BTC", "$10M"],
                ["2", "Trader B", "Short ETH", "$8M"],
                ["3", "Trader C", "Long SOL", "$5M"]
            ]
        }
    }

if __name__ == "__main__":
    import uvicorn
    print("🚀 Iniciando servidor de prueba en http://127.0.0.1:8001")
    uvicorn.run(app, host="127.0.0.1", port=8001, reload=True)