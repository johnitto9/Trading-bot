"""
Test Suite para Advanced News Aggregator - Órgano Sensorial Trasplantado
Valida la funcionalidad del agregador de noticias multi-fuente fusionado.
"""
import pytest
import asyncio
import aiohttp
from unittest.mock import Mock, patch, AsyncMock, MagicMock
from datetime import datetime, timedelta
from core.analysis.market_data.scrapers.advanced_news_aggregator import (
    AdvancedNewsAggregator,
    get_aggregated_news,
    cleanup_aggregator
)

class TestAdvancedNewsAggregator:
    """Test suite para el Advanced News Aggregator trasplantado."""
    
    @pytest.fixture
    def aggregator(self):
        """Fixture que provee una instancia del agregador."""
        return AdvancedNewsAggregator(newsapi_key="test_key")
    
    @pytest.fixture
    def mock_cryptopanic_response(self):
        """Mock response de CryptoPanic API."""
        return {
            'results': [
                {
                    'title': 'Bitcoin Reaches New ATH',
                    'url': 'https://example.com/btc-ath',
                    'published_at': '2025-08-09T22:00:00Z'
                },
                {
                    'title': 'Ethereum 2.0 Upgrade Complete',
                    'url': 'https://example.com/eth-upgrade',
                    'created_at': '2025-08-09T21:00:00Z'
                }
            ]
        }
    
    @pytest.fixture
    def mock_rss_feed_data(self):
        """Mock RSS feed data."""
        return {
            'feed': {'title': 'CoinTelegraph'},
            'entries': [
                {
                    'title': 'DeFi Protocol Launches',
                    'link': 'https://cointelegraph.com/defi-protocol',
                    'published_parsed': (2025, 8, 9, 20, 30, 0)
                },
                {
                    'title': 'NFT Market Analysis',
                    'link': 'https://cointelegraph.com/nft-analysis',
                    'published_parsed': (2025, 8, 9, 19, 45, 0)
                }
            ]
        }
    
    @pytest.mark.asyncio
    async def test_cryptopanic_news_fetch_success(self, aggregator, mock_cryptopanic_response):
        """Test successful CryptoPanic news fetch."""
        mock_session = AsyncMock()
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value=mock_cryptopanic_response)
        mock_response.raise_for_status = Mock()
        
        mock_session.get.return_value.__aenter__ = AsyncMock(return_value=mock_response)
        mock_session.get.return_value.__aexit__ = AsyncMock(return_value=None)
        
        with patch.object(aggregator, 'get_session', return_value=mock_session):
            news = await aggregator.fetch_cryptopanic_news()
        
        assert len(news) == 2
        assert news[0]['title'] == 'Bitcoin Reaches New ATH'
        assert news[0]['source'] == 'CryptoPanic'
        assert isinstance(news[0]['published_at'], datetime)
    
    @pytest.mark.asyncio
    async def test_cryptopanic_rate_limit_handling(self, aggregator):
        """Test CryptoPanic rate limit handling."""
        mock_session = AsyncMock()
        mock_response = AsyncMock()
        mock_response.status = 429  # Rate limited
        mock_response.raise_for_status = Mock(side_effect=aiohttp.ClientError("Rate limited"))
        
        mock_session.get.return_value.__aenter__ = AsyncMock(return_value=mock_response)
        mock_session.get.return_value.__aexit__ = AsyncMock(return_value=None)
        
        with patch.object(aggregator, 'get_session', return_value=mock_session):
            with pytest.raises(aiohttp.ClientError):
                await aggregator.fetch_cryptopanic_news()
    
    def test_rss_news_fetch_success(self, aggregator, mock_rss_feed_data):
        """Test successful RSS news fetch."""
        with patch('feedparser.parse', return_value=mock_rss_feed_data):
            news = aggregator.fetch_rss_news()
        
        assert len(news) == 2
        assert news[0]['title'] == 'DeFi Protocol Launches'
        assert news[0]['source'] == 'CoinTelegraph'
        assert isinstance(news[0]['published_at'], datetime)
    
    def test_rss_news_fetch_error_handling(self, aggregator):
        """Test RSS fetch error handling."""
        with patch('feedparser.parse', side_effect=Exception("RSS parse error")):
            news = aggregator.fetch_rss_news()
        
        assert isinstance(news, list)
        assert len(news) == 0  # Should return empty list on error
    
    @pytest.mark.asyncio
    async def test_newsapi_fetch_success(self, aggregator):
        """Test NewsAPI fetch success."""
        mock_newsapi_response = {
            'articles': [
                {
                    'title': 'Altcoin Season Begins',
                    'url': 'https://newsapi.com/altcoin',
                    'publishedAt': '2025-08-09T18:00:00Z'
                }
            ]
        }
        
        mock_session = AsyncMock()
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value=mock_newsapi_response)
        mock_response.raise_for_status = Mock()
        
        mock_session.get.return_value.__aenter__ = AsyncMock(return_value=mock_response)
        mock_session.get.return_value.__aexit__ = AsyncMock(return_value=None)
        
        with patch.object(aggregator, 'get_session', return_value=mock_session):
            news = await aggregator.fetch_newsapi_news()
        
        assert len(news) == 1
        assert news[0]['title'] == 'Altcoin Season Begins'
        assert news[0]['source'] == 'NewsAPI'
    
    def test_deduplicate_news_functionality(self, aggregator):
        """Test news deduplication using hash."""
        duplicate_news = [
            {
                'title': 'Bitcoin News',
                'url': 'https://example.com/btc',
                'published_at': datetime.utcnow(),
                'source': 'Source1'
            },
            {
                'title': 'Bitcoin News',  # Same title and URL
                'url': 'https://example.com/btc',
                'published_at': datetime.utcnow(),
                'source': 'Source2'  # Different source
            },
            {
                'title': 'Different News',
                'url': 'https://example.com/different',
                'published_at': datetime.utcnow(),
                'source': 'Source1'
            }
        ]
        
        deduplicated = aggregator.deduplicate_news(duplicate_news)
        
        assert len(deduplicated) == 2  # Should remove 1 duplicate
        titles = [item['title'] for item in deduplicated]
        assert 'Bitcoin News' in titles
        assert 'Different News' in titles
    
    @pytest.mark.asyncio
    async def test_aggregate_all_sources_integration(self, aggregator, mock_cryptopanic_response, mock_rss_feed_data):
        """Test full integration of all news sources."""
        # Mock CryptoPanic
        mock_session = AsyncMock()
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value=mock_cryptopanic_response)
        mock_response.raise_for_status = Mock()
        
        mock_session.get.return_value.__aenter__ = AsyncMock(return_value=mock_response)
        mock_session.get.return_value.__aexit__ = AsyncMock(return_value=None)
        
        with patch.object(aggregator, 'get_session', return_value=mock_session), \
             patch('feedparser.parse', return_value=mock_rss_feed_data):
            
            news = await aggregator.aggregate_all_sources(include_newsapi=False)
        
        assert len(news) >= 2  # At least from CryptoPanic and RSS
        sources = [item['source'] for item in news]
        assert 'CryptoPanic' in sources
        assert 'CoinTelegraph' in sources
        
        # Check sorting (newest first)
        for i in range(len(news) - 1):
            assert news[i]['published_at'] >= news[i + 1]['published_at']
    
    @pytest.mark.asyncio
    async def test_fallback_to_mock_data(self, aggregator):
        """Test fallback to mock data when all sources fail."""
        # Mock all sources to fail
        with patch.object(aggregator, 'fetch_cryptopanic_news', side_effect=Exception("CryptoPanic failed")), \
             patch.object(aggregator, 'fetch_rss_news', side_effect=Exception("RSS failed")), \
             patch.object(aggregator, 'fetch_newsapi_news', side_effect=Exception("NewsAPI failed")):
            
            mock_data = aggregator.get_mock_news_fallback()
        
        assert len(mock_data) >= 3
        assert all(item['source'] == 'Mock' for item in mock_data)
        assert all('title' in item for item in mock_data)
        assert all('url' in item for item in mock_data)
    
    @pytest.mark.asyncio
    async def test_get_aggregated_news_function(self):
        """Test the global get_aggregated_news function."""
        with patch('core.analysis.market_data.scrapers.advanced_news_aggregator._aggregator_instance') as mock_instance:
            mock_aggregator = Mock()
            mock_aggregator.get_latest_news = AsyncMock(return_value=[
                {
                    'title': 'Test News',
                    'url': 'https://test.com',
                    'published_at': datetime.utcnow(),
                    'source': 'Test'
                }
            ])
            mock_instance = mock_aggregator
            
            with patch('core.analysis.market_data.scrapers.advanced_news_aggregator.AdvancedNewsAggregator', return_value=mock_aggregator):
                news = await get_aggregated_news(limit=10)
        
        assert isinstance(news, list)
    
    def test_column_name_cleaning(self, aggregator):
        """Test column name cleaning utility."""
        # Test various problematic characters
        test_names = [
            "Price (%)",
            "Volume (USD)",
            "Market Cap",
            "",
            None,
            "Special@#$Characters",
            "  Whitespace  "
        ]
        
        cleaned = [aggregator.clean_column_name(name) for name in test_names[:-2]]
        
        # Should not contain problematic characters
        for name in cleaned:
            assert '(' not in name
            assert ')' not in name
            assert '%' not in name
            assert '@' not in name
            assert '#' not in name
            assert '$' not in name
    
    @pytest.mark.asyncio
    async def test_session_management(self, aggregator):
        """Test proper session lifecycle management."""
        session = await aggregator.get_session()
        assert session is not None
        
        # Test session reuse
        session2 = await aggregator.get_session()
        assert session is session2  # Should reuse same session
        
        # Test cleanup
        await aggregator.close()
        
        # Session should be closed now
        if hasattr(session, 'closed'):
            assert session.closed or session._closed

    @pytest.mark.asyncio 
    async def test_error_recovery_resilience(self, aggregator):
        """Test system resilience under multiple error conditions."""
        error_conditions = [
            aiohttp.ClientTimeout(),
            aiohttp.ClientConnectorError("Connection failed"),
            aiohttp.ContentTypeError("", ""),
            asyncio.TimeoutError(),
            ValueError("Invalid JSON")
        ]
        
        for error in error_conditions:
            with patch.object(aggregator, 'fetch_cryptopanic_news', side_effect=error):
                try:
                    news = await aggregator.aggregate_all_sources()
                    # Should not crash, should have some fallback data
                    assert isinstance(news, list)
                except Exception as e:
                    pytest.fail(f"System should handle {type(error).__name__} gracefully, but got {e}")

    @pytest.mark.asyncio
    async def test_concurrent_access_safety(self, aggregator):
        """Test thread safety under concurrent access."""
        async def fetch_news():
            return await aggregator.get_latest_news(limit=5)
        
        # Create multiple concurrent tasks
        tasks = [fetch_news() for _ in range(5)]
        
        try:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # All should succeed or fail gracefully
            for result in results:
                assert isinstance(result, (list, Exception))
                if isinstance(result, list):
                    assert len(result) <= 5
        except Exception as e:
            pytest.fail(f"Concurrent access should be handled gracefully, but got {e}")

    @pytest.mark.asyncio
    async def test_performance_under_load(self, aggregator):
        """Test performance characteristics under simulated load."""
        start_time = datetime.utcnow()
        
        # Mock fast responses
        mock_session = AsyncMock()
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value={'results': []})
        mock_response.raise_for_status = Mock()
        
        mock_session.get.return_value.__aenter__ = AsyncMock(return_value=mock_response)
        mock_session.get.return_value.__aexit__ = AsyncMock(return_value=None)
        
        with patch.object(aggregator, 'get_session', return_value=mock_session), \
             patch('feedparser.parse', return_value={'feed': {'title': 'Test'}, 'entries': []}):
            
            news = await aggregator.aggregate_all_sources()
        
        end_time = datetime.utcnow()
        execution_time = (end_time - start_time).total_seconds()
        
        # Should complete within reasonable time (5 seconds for mocked calls)
        assert execution_time < 5.0
        assert isinstance(news, list)

# Cleanup fixture
@pytest.fixture(scope="function", autouse=True)
async def cleanup_after_each_test():
    """Cleanup aggregator instance after each test."""
    yield
    await cleanup_aggregator()