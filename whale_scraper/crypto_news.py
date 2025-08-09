import requests
import hashlib
from datetime import datetime
from .models import NewsArticle
from .database import SessionLocal

API_KEY = 'e81fa831307db30a7ba7619ef01802b97c9d76ba'
API_URL = 'https://cryptopanic.com/api/v1/posts/'


import logging

def fetch_and_store_crypto_news():
    session = SessionLocal()
    logger = logging.getLogger("crypto_news")
    try:
        logger.info("[CryptoNews] Iniciando fetch de noticias desde CryptoPanic...")
        params = {
            'auth_token': API_KEY,
            'public': 'true'
        }
        response = requests.get(API_URL, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()
        posts = data.get('results', [])
        logger.info(f"[CryptoNews] Recibidas {len(posts)} noticias de la API.")
        # Log de los primeros 3 títulos y URLs recibidos
        for i, post in enumerate(posts[:3]):
            logger.info(f"[CryptoNews][API] Ejemplo {i+1}: {post.get('title','')} | {post.get('url','')}")
        new_count = 0
        inserted = []
        for post in posts:
            title = post.get('title', '').strip()
            url = post.get('url', '').strip()
            published_at = post.get('published_at') or post.get('created_at')
            if not published_at:
                published_at = datetime.utcnow().isoformat()
            # Parse published_at to datetime
            try:
                published_at_dt = datetime.fromisoformat(published_at.replace('Z', '+00:00'))
            except Exception:
                published_at_dt = datetime.utcnow()
            # Hash for deduplication
            h = hashlib.md5(f"{title}|{url}".encode()).hexdigest()
            exists = session.query(NewsArticle).filter_by(hash=h).first()
            if not exists and title and url:
                logger.info(f"[CryptoNews] Nueva noticia: {title} | {url}")
                news = NewsArticle(
                    title=title,
                    url=url,
                    published_at=published_at_dt,
                    hash=h
                )
                session.add(news)
                new_count += 1
                if len(inserted) < 3:
                    inserted.append((title, url))
            else:
                logger.debug(f"[CryptoNews] Noticia duplicada o inválida: {title} | {url}")
        session.commit()
        # Log de los primeros 3 realmente insertados
        for i, (title, url) in enumerate(inserted):
            logger.info(f"[CryptoNews][DB] Insertada {i+1}: {title} | {url}")
        if not posts:
            logger.warning("[CryptoNews] No se encontraron noticias en la respuesta de la API.")
        if new_count == 0:
            logger.warning("[CryptoNews] No se agregaron noticias nuevas (todas duplicadas o vacías).")
        logger.info(f"[CryptoNews] Proceso completado. Nuevas noticias guardadas: {new_count}")
        return new_count
    except Exception as e:
        session.rollback()
        logger.error(f"[CryptoNews] Error fetching/storing crypto news: {e}", exc_info=True)
        return 0
    finally:
        session.close()
        logger.info("[CryptoNews] Sesión de base de datos cerrada.")
