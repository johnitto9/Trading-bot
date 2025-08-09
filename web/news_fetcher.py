import requests
from datetime import datetime
from news_models import LiveNewsArticle, Base
from news_db import SessionLocal
import feedparser
import time

API_KEY = 'e81fa831307db30a7ba7619ef01802b97c9d76ba'
API_URL = 'https://cryptopanic.com/api/v1/posts/'

# RSS feeds para crypto news
RSS_FEEDS = [
    'https://cointelegraph.com/rss',
    'https://decrypt.co/feed',
    'https://bitcoinmagazine.com/.rss/full/',
    'https://www.coindesk.com/arc/outboundfeeds/rss/',
]

def fetch_from_rss():
    """Fetch news from RSS feeds"""
    session = SessionLocal()
    total_new = 0
    
    try:
        print("[NEWS FETCH] Iniciando fetch de noticias desde RSS feeds...")
        
        for feed_url in RSS_FEEDS:
            try:
                print(f"[NEWS FETCH] Procesando feed: {feed_url}")
                feed = feedparser.parse(feed_url)
                source_name = feed.feed.get('title', feed_url.split('/')[2])
                
                for entry in feed.entries[:10]:  # Limit to 10 entries per feed
                    title = entry.get('title', '').strip()
                    url = entry.get('link', '').strip()
                    
                    if not title or not url:
                        continue
                        
                    # Parse published date
                    published_at = None
                    if hasattr(entry, 'published_parsed') and entry.published_parsed:
                        published_at = datetime(*entry.published_parsed[:6])
                    else:
                        published_at = datetime.utcnow()
                    
                    # Check if exists
                    exists = session.query(LiveNewsArticle).filter_by(title=title).first()
                    if not exists:
                        news = LiveNewsArticle(
                            title=title,
                            url=url,
                            published_at=published_at,
                            source=source_name
                        )
                        session.add(news)
                        total_new += 1
                        
                print(f"[NEWS FETCH] Feed {source_name}: procesado")
                time.sleep(1)  # Be respectful with requests
                
            except Exception as e:
                print(f"[NEWS FETCH] Error processing feed {feed_url}: {e}")
                continue
        
        session.commit()
        print(f"[NEWS FETCH] RSS: Total noticias nuevas insertadas: {total_new}")
        return total_new
        
    except Exception as e:
        session.rollback()
        print(f"[NEWS FETCH] Error general RSS: {e}")
        return 0
    finally:
        session.close()

def fetch_and_store_live_news():
    """Try CryptoPanic API first, fallback to RSS if it fails"""
    session = SessionLocal()
    try:
        print("[NEWS FETCH] Intentando CryptoPanic API...")
        params = {
            'auth_token': API_KEY,
            'public': 'true'
        }
        response = requests.get(API_URL, params=params, timeout=10)
        
        if response.status_code == 429:
            print("[NEWS FETCH] CryptoPanic rate limited, usando RSS feeds...")
            session.close()
            return fetch_from_rss()
            
        response.raise_for_status()
        data = response.json()
        posts = data.get('results', [])
        print(f"[NEWS FETCH] CryptoPanic: {len(posts)} noticias recibidas")
        
        new_count = 0
        for post in posts:
            title = post.get('title', '').strip()
            url = post.get('url', '').strip()
            published_at = post.get('published_at') or post.get('created_at')
            
            if not title or not url:
                continue
                
            if not published_at:
                published_at = datetime.utcnow().isoformat()
            try:
                published_at_dt = datetime.fromisoformat(published_at.replace('Z', '+00:00'))
            except Exception:
                published_at_dt = datetime.utcnow()
            
            exists = session.query(LiveNewsArticle).filter_by(title=title).first()
            if not exists:
                news = LiveNewsArticle(
                    title=title,
                    url=url,
                    published_at=published_at_dt,
                    source='CryptoPanic'
                )
                session.add(news)
                new_count += 1
        
        session.commit()
        print(f"[NEWS FETCH] CryptoPanic: {new_count} noticias nuevas insertadas")
        return new_count
        
    except Exception as e:
        session.rollback()
        print(f"[NEWS FETCH] CryptoPanic falló: {e}")
        print("[NEWS FETCH] Fallback a RSS feeds...")
        session.close()
        return fetch_from_rss()
    finally:
        if not session.is_active:
            session.close()

if __name__ == "__main__":
    fetch_and_store_live_news()
