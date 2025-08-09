import uvicorn
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from .database import Base, engine, SessionLocal
from .models import WhaleOverview, WhaleActivity, WhaleTopPosition, NewsArticle
from .scheduler import start_scheduler
import logging

app = FastAPI()

# --- CORS Middleware ---
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # You can restrict to ["http://127.0.0.1:8000"] if you prefer
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Crear tablas si no existen
Base.metadata.create_all(bind=engine)

@app.on_event("startup")
def startup_event():
    start_scheduler()
    logging.info("Whale Scraper API iniciada.")

@app.get("/api/whales")
def get_whale_data():
    session = SessionLocal()
    try:
        logging.info("[API] GET /api/whales llamado")
        # Último overview
        overview = session.query(WhaleOverview).order_by(WhaleOverview.timestamp.desc()).first()
        if overview:
            logging.info(f"Overview encontrado, timestamp={overview.timestamp}")
        else:
            logging.warning("No hay overview en la base de datos.")
        overview_data = {"columns": list(overview.data.keys()), "rows": [list(overview.data.values())]} if overview else {"columns": [], "rows": []}
        logging.info(f"[API] Overview columns: {len(overview_data['columns'])}, rows: {len(overview_data['rows'])}")
        if not overview_data['columns'] or not overview_data['rows']:
            logging.warning(f"[API] Overview data vacío: {overview_data}")
        # Whale activity (más reciente primero)
        activity_q = session.query(WhaleActivity).order_by(WhaleActivity.timestamp.desc()).limit(100)
        activity_rows = [
            [w.address, w.symbol, w.activity, w.position, w.price, w.time_str] for w in activity_q
        ]
        activity_data = {"columns": ["Address", "Symbol", "Activity", "Position", "Price", "Time"], "rows": activity_rows}
        logging.info(f"[API] Whale activity columns: {len(activity_data['columns'])}, rows: {len(activity_data['rows'])}")
        if not activity_data['rows']:
            logging.warning(f"[API] Whale activity vacío: {activity_data}")
        # Top positions (más reciente primero)
        top_q = session.query(WhaleTopPosition).order_by(WhaleTopPosition.timestamp.desc()).limit(200)
        # Usar columnas más frecuentes
        top_columns = ["User", "Symbol", "Side", "Position", "Entry Price"]
        top_rows = [
            [t.user, t.symbol, t.side, t.position, t.entry_price] for t in top_q
        ]
        top_data = {"columns": top_columns, "rows": top_rows}
        logging.info(f"[API] Top positions columns: {len(top_data['columns'])}, rows: {len(top_data['rows'])}")
        if not top_data['rows']:
            logging.warning(f"[API] Top positions vacío: {top_data}")
        response = {
            "overview": overview_data,
            "whale_activity": activity_data,
            "top_positions": top_data
        }
        logging.info(f"[API] Response summary: overview rows={len(overview_data['rows'])}, activity rows={len(activity_data['rows'])}, top rows={len(top_data['rows'])}")
        return JSONResponse(response)
    except Exception as e:
        logging.error(f"Error en endpoint /api/whales: {e}")
        import traceback
        logging.error(traceback.format_exc())
        return JSONResponse({"error": str(e)}, status_code=500)
    finally:
        session.close()

@app.get("/api/news")
def get_crypto_news():
    session = SessionLocal()
    try:
        logging.info("[API] GET /api/news llamado")
        news_q = session.query(NewsArticle).order_by(NewsArticle.published_at.desc()).limit(100)
        news_list = [
            {
                "title": n.title,
                "url": n.url,
                "published_at": n.published_at.isoformat()
            }
            for n in news_q
        ]
        logging.info(f"[API] Noticias encontradas: {len(news_list)}")
        if not news_list:
            logging.warning("[API] No hay noticias en la base de datos.")
        return JSONResponse(news_list)
    except Exception as e:
        logging.error(f"Error en endpoint /api/news: {e}")
        import traceback
        logging.error(traceback.format_exc())
        return JSONResponse({"error": str(e)}, status_code=500)
    finally:
        session.close()

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Whale Scraper FastAPI server")
    parser.add_argument('--host', type=str, default='0.0.0.0', help='Host to bind')
    parser.add_argument('--port', type=int, default=8000, help='Port to bind')
    parser.add_argument('--reload', action='store_true', help='Enable auto-reload')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    logging.info(f"[INIT] Iniciando Whale Scraper API en {args.host}:{args.port} (reload={args.reload})")
    uvicorn.run("whale_scraper.main:app", host=args.host, port=args.port, reload=args.reload)
