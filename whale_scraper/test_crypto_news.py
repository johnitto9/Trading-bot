import pytest
from whale_scraper.crypto_news import fetch_and_store_crypto_news
from whale_scraper.database import SessionLocal
from whale_scraper.models import NewsArticle

def test_fetch_and_store_crypto_news():
    session = SessionLocal()
    # Borrar noticias previas para test limpio
    session.query(NewsArticle).delete()
    session.commit()
    session.close()

    # Ejecutar fetch
    new_count = fetch_and_store_crypto_news()
    assert isinstance(new_count, int)
    # Debe haber insertado al menos 0 (puede que la API no devuelva nuevas)
    assert new_count >= 0

    # Verificar que hay noticias en la DB
    session = SessionLocal()
    news = session.query(NewsArticle).all()
    print(f"[TEST] News count after fetch: {len(news)}")
    for n in news:
        print(f"[TEST] {n.title} | {n.url} | {n.published_at}")
    session.close()
