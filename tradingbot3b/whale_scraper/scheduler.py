from apscheduler.schedulers.background import BackgroundScheduler
from .scraper import save_to_db
from .crypto_news import fetch_and_store_crypto_news
import logging

scheduler = BackgroundScheduler()

# Ejecuta el scraping cada 20 minutos
def job_wrapper():
    logging.info("[Scheduler] Ejecutando scraping programado de Whale Data...")
    save_to_db()
    logging.info("[Scheduler] Scraping programado completado.")

scheduler.add_job(job_wrapper, 'interval', minutes=20, id='whale_scrape_job', replace_existing=True)

# Ejecuta la actualización de noticias cada 20 minutos

def news_job_wrapper():
    logging.info("[Scheduler] Ejecutando actualización programada de Crypto News...")
    new_count = fetch_and_store_crypto_news()
    logging.info(f"[Scheduler] Actualización de noticias completada. Nuevas noticias: {new_count}")

scheduler.add_job(news_job_wrapper, 'interval', minutes=20, id='crypto_news_job', replace_existing=True)

def start_scheduler():
    try:
        scheduler.start()
        logging.info("Scheduler de Whale Scraper iniciado (cada 20 minutos)")
    except Exception as e:
        logging.error(f"Error iniciando el scheduler: {e}")
