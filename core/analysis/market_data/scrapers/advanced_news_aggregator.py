"""
Advanced News Aggregator - Trasplante del Sistema Superior
Combina las capacidades superiores del blueprint genético funcional:
- Multi-source aggregation (CryptoPanic API + RSS feeds)
- Async architecture con retry logic
- Database persistence con deduplicación
- Robust error handling y fallback automático
"""
import requests
import aiohttp
import asyncio
import logging
import feedparser
import time
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
import hashlib

logger = logging.getLogger("advanced_news_aggregator")

class AdvancedNewsAggregator:
    """
    Sistema superior de agregación de noticias que fusiona múltiples fuentes
    con manejo robusto de errores y fallback automático.
    """
    
    # CryptoPanic API Configuration
    CRYPTOPANIC_API_URL = 'https://cryptopanic.com/api/v1/posts/'
    CRYPTOPANIC_API_KEY = 'e81fa831307db30a7ba7619ef01802b97c9d76ba'
    
    # NewsAPI Configuration  
    NEWSAPI_BASE_URL = "https://newsapi.org/v2/everything"
    
    # RSS Feeds para crypto news - URLS CORREGIDAS
    RSS_FEEDS = [
        'https://cointelegraph.com/rss',
        'https://decrypt.co/feed', 
        'https://bitcoinmagazine.com/feed',           # FIXED: URL actualizada
        'https://www.coindesk.com/arc/outboundfeeds/rss',  # FIXED: sin trailing slash
    ]
    
    def __init__(self, newsapi_key: Optional[str] = None):
        """
        Inicializa el agregador avanzado de noticias.
        
        Args:
            newsapi_key: Clave opcional para NewsAPI (backup source)
        """
        self.newsapi_key = newsapi_key
        self._session = None
        self._cache = {}
        self._last_fetch = {}
        
    async def get_session(self) -> aiohttp.ClientSession:
        """Lazy initialization of aiohttp session."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session
        
    async def close(self):
        """Cierra la sesión de aiohttp."""
        if self._session and not self._session.closed:
            await self._session.close()
            
    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((aiohttp.ClientError, requests.RequestException))
    )
    async def fetch_cryptopanic_news(self) -> List[Dict[str, Any]]:
        """
        Obtiene noticias de CryptoPanic API con retry logic.
        
        Returns:
            List[Dict]: Lista de noticias estructuradas
        """
        try:
            logger.info("[CRYPTOPANIC] Iniciando fetch desde CryptoPanic API...")
            params = {
                'auth_token': self.CRYPTOPANIC_API_KEY,
                'public': 'true',
                'kind': 'news'
            }
            
            session = await self.get_session()
            async with session.get(self.CRYPTOPANIC_API_URL, params=params, timeout=15) as response:
                if response.status == 429:
                    logger.warning("[CRYPTOPANIC] Rate limit detectado")
                    raise aiohttp.ClientError("Rate limit exceeded")
                    
                response.raise_for_status()
                data = await response.json()
                posts = data.get('results', [])
                
                news_items = []
                for post in posts:
                    title = post.get('title', '').strip()
                    url = post.get('url', '').strip()
                    published_at = post.get('published_at') or post.get('created_at')
                    
                    if not title or not url:
                        continue
                        
                    # Parse fecha
                    if not published_at:
                        published_at = datetime.utcnow().isoformat()
                    try:
                        published_at_dt = datetime.fromisoformat(published_at.replace('Z', '+00:00'))
                    except Exception:
                        published_at_dt = datetime.utcnow()
                    
                    news_items.append({
                        'title': title,
                        'url': url,
                        'published_at': published_at_dt,
                        'source': 'CryptoPanic'
                    })
                
                logger.info(f"[CRYPTOPANIC] {len(news_items)} noticias obtenidas")
                return news_items
                
        except Exception as e:
            logger.error(f"[CRYPTOPANIC] Error: {e}")
            raise
    
    def fetch_rss_news(self) -> List[Dict[str, Any]]:
        """
        Obtiene noticias de múltiples RSS feeds como fallback.
        
        Returns:
            List[Dict]: Lista de noticias estructuradas
        """
        logger.info(f"[RSS] FORENSE: Iniciando fetch desde {len(self.RSS_FEEDS)} RSS feeds...")
        logger.info(f"[RSS] FORENSE: RSS_FEEDS configurados: {self.RSS_FEEDS}")
        news_items = []
        feed_stats = {}
        
        for i, feed_url in enumerate(self.RSS_FEEDS):
            try:
                logger.info(f"[RSS] FORENSE: Feed {i+1}/{len(self.RSS_FEEDS)}: {feed_url}")
                feed = feedparser.parse(feed_url)
                source_name = feed.feed.get('title', feed_url.split('/')[2])
                logger.info(f"[RSS] FORENSE: Feed parsed - source_name='{source_name}', entries_count={len(feed.entries)}")
                
                feed_count = 0
                for entry in feed.entries[:10]:  # Limit to 10 entries per feed
                    title = entry.get('title', '').strip()
                    url = entry.get('link', '').strip()
                    
                    if not title or not url:
                        logger.debug(f"[RSS] FORENSE: Skipping entry - empty title or URL")
                        continue
                        
                    # Parse published date
                    published_at = None
                    if hasattr(entry, 'published_parsed') and entry.published_parsed:
                        published_at = datetime(*entry.published_parsed[:6])
                    else:
                        published_at = datetime.utcnow()
                    
                    news_item = {
                        'title': title,
                        'url': url,
                        'published_at': published_at,
                        'source': source_name
                    }
                    news_items.append(news_item)
                    feed_count += 1
                    
                    logger.debug(f"[RSS] FORENSE: Added item from {source_name}: {title[:50]}...")
                
                feed_stats[source_name] = feed_count
                logger.info(f"[RSS] FORENSE: Feed {source_name}: {feed_count} articles added")
                time.sleep(1)  # Be respectful with requests
                
            except Exception as e:
                logger.error(f"[RSS] FORENSE: Error processing feed {feed_url}: {e}")
                feed_stats[feed_url] = 0
                continue
        
        logger.info(f"[RSS] FORENSE: RESUMEN FINAL - {len(news_items)} noticias obtenidas")
        logger.info(f"[RSS] FORENSE: Stats por fuente: {feed_stats}")
        
        # 🎯 MIX INTELIGENTE: Shuffle para diversidad en primeros artículos
        mixed_news = self._intelligent_mix(news_items)
        
        # ANÁLISIS DE DIVERSIDAD POST-MIX
        sources = [item['source'] for item in mixed_news]
        unique_sources = list(set(sources))
        logger.info(f"[RSS] FORENSE: Fuentes únicas POST-MIX: {unique_sources}")
        
        for source in unique_sources:
            count = sources.count(source)
            logger.info(f"[RSS] FORENSE: {source}: {count} artículos POST-MIX")
            
        # Log primeros 5 después del mix
        logger.info("[RSS] FORENSE: Primeros 5 POST-MIX:")
        for i, news in enumerate(mixed_news[:5]):
            logger.info(f"[RSS] FORENSE: {i+1}. [{news['source']}] {news['title'][:50]}...")
        
        return mixed_news
    
    def _intelligent_mix(self, news_items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Mix inteligente para asegurar diversidad en los primeros artículos
        """
        if len(news_items) <= 3:
            return news_items
            
        # Agrupar por fuente
        by_source = {}
        for item in news_items:
            source = item['source']
            if source not in by_source:
                by_source[source] = []
            by_source[source].append(item)
        
        # Crear mix balanceado: round-robin entre fuentes
        mixed = []
        max_per_source = max(len(items) for items in by_source.values())
        
        for i in range(max_per_source):
            for source, items in by_source.items():
                if i < len(items):
                    mixed.append(items[i])
        
        logger.info(f"[RSS] FORENSE: Mix inteligente aplicado - {len(mixed)} articles mezclados")
        return mixed
    
    @retry(
        reraise=True,
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=1, min=2, max=8),
        retry=retry_if_exception_type(aiohttp.ClientError)
    )
    async def fetch_newsapi_news(self, query: str = "cryptocurrency OR bitcoin OR crypto") -> List[Dict[str, Any]]:
        """
        Obtiene noticias de NewsAPI como fuente adicional.
        
        Args:
            query: Términos de búsqueda
            
        Returns:
            List[Dict]: Lista de noticias estructuradas
        """
        if not self.newsapi_key:
            logger.info("[NEWSAPI] No API key provided, skipping NewsAPI")
            return []
        
        try:
            logger.info(f"[NEWSAPI] Iniciando fetch con query: {query}")
            
            # Fechas dinámicas
            from_date = (datetime.utcnow() - timedelta(days=2)).strftime('%Y-%m-%d')
            to_date = datetime.utcnow().strftime('%Y-%m-%d')
            
            params = {
                "q": query,
                "from": from_date,
                "to": to_date,
                "language": "en",
                "sortBy": "publishedAt",
                "apiKey": self.newsapi_key,
                "pageSize": 50
            }
            
            session = await self.get_session()
            async with session.get(self.NEWSAPI_BASE_URL, params=params, timeout=15) as response:
                response.raise_for_status()
                data = await response.json()
                articles = data.get("articles", [])
                
                news_items = []
                for art in articles:
                    title = art.get('title', '').strip()
                    url = art.get('url', '').strip()
                    published_at_str = art.get('publishedAt', '')
                    
                    if not title or not url:
                        continue
                    
                    # Parse fecha
                    try:
                        published_at = datetime.fromisoformat(published_at_str.replace('Z', '+00:00'))
                    except Exception:
                        published_at = datetime.utcnow()
                    
                    news_items.append({
                        'title': title,
                        'url': url,
                        'published_at': published_at,
                        'source': 'NewsAPI'
                    })
                
                logger.info(f"[NEWSAPI] {len(news_items)} noticias obtenidas")
                return news_items
                
        except Exception as e:
            logger.warning(f"[NEWSAPI] Error: {e}")
            return []
    
    def deduplicate_news(self, news_items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Elimina noticias duplicadas usando hash de title+url.
        
        Args:
            news_items: Lista de noticias
            
        Returns:
            List[Dict]: Lista de noticias sin duplicados
        """
        seen_hashes = set()
        deduplicated = []
        
        for item in news_items:
            # Create hash from title + url
            content_hash = hashlib.md5(f"{item['title']}{item['url']}".encode()).hexdigest()
            
            if content_hash not in seen_hashes:
                seen_hashes.add(content_hash)
                deduplicated.append(item)
        
        logger.info(f"[DEDUP] {len(news_items)} -> {len(deduplicated)} noticias después de deduplicación")
        return deduplicated
    
    async def aggregate_all_sources(self, include_newsapi: bool = False) -> List[Dict[str, Any]]:
        """
        Agrega noticias de todas las fuentes disponibles con estrategia de fallback.
        
        Args:
            include_newsapi: Si incluir NewsAPI como fuente adicional
            
        Returns:
            List[Dict]: Lista de noticias agregadas y deduplicadas
        """
        logger.info("[AGGREGATOR] Iniciando agregación multi-fuente...")
        all_news = []
        
        # Estrategia 1: CryptoPanic API (principal)
        try:
            cryptopanic_news = await self.fetch_cryptopanic_news()
            all_news.extend(cryptopanic_news)
            logger.info(f"[AGGREGATOR] CryptoPanic: {len(cryptopanic_news)} noticias")
        except Exception as e:
            logger.warning(f"[AGGREGATOR] CryptoPanic falló, continuando con fallback: {e}")
        
        # Estrategia 2: RSS Feeds (siempre como complemento o fallback)
        try:
            rss_news = self.fetch_rss_news()
            all_news.extend(rss_news)
            logger.info(f"[AGGREGATOR] RSS: {len(rss_news)} noticias")
        except Exception as e:
            logger.warning(f"[AGGREGATOR] RSS feeds fallaron: {e}")
        
        # Estrategia 3: NewsAPI (opcional)
        if include_newsapi and self.newsapi_key:
            try:
                newsapi_news = await self.fetch_newsapi_news()
                all_news.extend(newsapi_news)
                logger.info(f"[AGGREGATOR] NewsAPI: {len(newsapi_news)} noticias")
            except Exception as e:
                logger.warning(f"[AGGREGATOR] NewsAPI falló: {e}")
        
        # Deduplicación final
        deduplicated_news = self.deduplicate_news(all_news)
        
        # Sort by published date (newest first)
        deduplicated_news.sort(key=lambda x: x['published_at'], reverse=True)
        
        logger.info(f"[AGGREGATOR] Agregación completada: {len(deduplicated_news)} noticias finales")
        return deduplicated_news
    
    async def get_latest_news(self, limit: int = 100, include_newsapi: bool = False) -> List[Dict[str, Any]]:
        """
        Obtiene las últimas noticias con limit específico.
        
        Args:
            limit: Número máximo de noticias a retornar
            include_newsapi: Si incluir NewsAPI como fuente
            
        Returns:
            List[Dict]: Lista de noticias limitada
        """
        news = await self.aggregate_all_sources(include_newsapi=include_newsapi)
        return news[:limit]

    def get_mock_news_fallback(self) -> List[Dict[str, Any]]:
        """
        Datos mock para cuando todas las fuentes fallan.
        
        Returns:
            List[Dict]: Lista de noticias mock
        """
        logger.warning("[AGGREGATOR] Usando mock news como último fallback")
        return [
            {
                "title": "Bitcoin ETF Approval Drives Market Rally",
                "url": "https://example.com/btc-etf-rally",
                "published_at": datetime.utcnow() - timedelta(hours=1),
                "source": "Mock"
            },
            {
                "title": "Ethereum 2.0 Upgrade Nears Completion",
                "url": "https://example.com/eth2-upgrade", 
                "published_at": datetime.utcnow() - timedelta(hours=3),
                "source": "Mock"
            },
            {
                "title": "Major Exchange Announces New DeFi Features",
                "url": "https://example.com/defi-features",
                "published_at": datetime.utcnow() - timedelta(hours=5),
                "source": "Mock"
            }
        ]

# Instancia global para reutilización
_aggregator_instance: Optional[AdvancedNewsAggregator] = None

async def get_aggregated_news(limit: int = 100, include_newsapi: bool = False, newsapi_key: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Función de conveniencia para obtener noticias agregadas.
    
    Args:
        limit: Número máximo de noticias
        include_newsapi: Si incluir NewsAPI
        newsapi_key: Clave de NewsAPI si se desea usar
        
    Returns:
        List[Dict]: Lista de noticias
    """
    global _aggregator_instance
    
    if _aggregator_instance is None:
        _aggregator_instance = AdvancedNewsAggregator(newsapi_key=newsapi_key)
    
    try:
        return await _aggregator_instance.get_latest_news(limit=limit, include_newsapi=include_newsapi)
    except Exception as e:
        logger.error(f"[AGGREGATOR] Error en agregación: {e}")
        return _aggregator_instance.get_mock_news_fallback()[:limit]

async def cleanup_aggregator():
    """Limpia recursos del agregador."""
    global _aggregator_instance
    if _aggregator_instance:
        await _aggregator_instance.close()
        _aggregator_instance = None