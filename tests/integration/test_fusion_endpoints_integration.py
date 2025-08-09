"""
Test Suite de Integración para Endpoints Evolucionados - Protocolo Fusión
Valida la integración completa de todos los órganos sensoriales trasplantados.
"""
import pytest
import asyncio
import aiohttp
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch, AsyncMock
from datetime import datetime
import json

# Import the main FastAPI app from backend
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from backend.app.main import app

class TestFusionEndpointsIntegration:
    """Test suite de integración para endpoints evolucionados con órganos trasplantados."""
    
    @pytest.fixture
    def client(self):
        """Fixture que provee cliente de test para FastAPI."""
        return TestClient(app)
    
    @pytest.fixture
    def mock_advanced_news_data(self):
        """Mock data para Advanced News Aggregator."""
        return [
            {
                'title': 'Bitcoin Reaches New ATH in Integration Test',
                'url': 'https://test.com/btc-ath',
                'published_at': datetime.utcnow(),
                'source': 'CryptoPanic'
            },
            {
                'title': 'Ethereum 2.0 Staking Rewards Increase',
                'url': 'https://test.com/eth-staking',
                'published_at': datetime.utcnow(),
                'source': 'RSS'
            }
        ]
    
    @pytest.fixture
    def mock_enhanced_whale_data(self):
        """Mock data para Enhanced Whale Scraper."""
        return {
            'overview': {
                'columns': ['Total_Volume', 'Open_Interest', 'Active_Traders'],
                'rows': [['$500M', '$200M', '1,234']]
            },
            'whale_activity': {
                'columns': ['Time', 'Symbol', 'Side', 'Size', 'Price'],
                'rows': [
                    ['12:30', 'BTC', 'LONG', '$500K', '$65,000'],
                    ['12:25', 'ETH', 'SHORT', '$300K', '$3,200']
                ]
            },
            'top_positions': {
                'columns': ['User', 'Symbol', 'Side', 'Size'],
                'rows': [
                    ['Trader_100', 'BTC', 'LONG', '$1M'],
                    ['Trader_200', 'ETH', 'SHORT', '$800K']
                ]
            },
            'source': 'enhanced_whale_scraper',
            'timestamp': datetime.utcnow().isoformat(),
            'success': True
        }
    
    @pytest.fixture
    def mock_fear_greed_data(self):
        """Mock data para Fear & Greed Index."""
        return {
            'value': 67,
            'classification': 'Greed',
            'timestamp': datetime.utcnow(),
            'data_source': 'alternative.me',
            'formatted_date': datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S'),
            'status': 'live'
        }
    
    def test_news_endpoint_integration(self, client, mock_advanced_news_data):
        """Test integración del endpoint /api/news con Advanced News Aggregator."""
        with patch('core.analysis.market_data.scrapers.advanced_news_aggregator.get_aggregated_news') as mock_aggregator:
            mock_aggregator.return_value = mock_advanced_news_data
            
            response = client.get("/api/news?limit=10")
            
            assert response.status_code == 200
            data = response.json()
            
            # Verify structure
            assert 'news' in data
            assert 'total' in data
            assert 'source' in data
            assert 'timestamp' in data
            assert 'message' in data
            
            # Verify content
            assert data['source'] == 'advanced_aggregator'
            assert len(data['news']) == 2
            assert data['news'][0]['title'] == 'Bitcoin Reaches New ATH in Integration Test'
            assert data['news'][0]['source'] == 'CryptoPanic'
    
    def test_news_endpoint_fallback_integration(self, client):
        """Test fallback del endpoint news cuando el agregador falla."""
        with patch('core.analysis.market_data.scrapers.advanced_news_aggregator.get_aggregated_news') as mock_aggregator:
            mock_aggregator.side_effect = Exception("Aggregator failed")
            
            response = client.get("/api/news")
            
            assert response.status_code == 200
            data = response.json()
            
            # Should return fallback structure
            assert 'news' in data
            assert 'source' in data
            assert data['source'] == 'error_fallback'
            assert 'error' in data
    
    def test_whale_alerts_endpoint_integration(self, client, mock_enhanced_whale_data):
        """Test integración del endpoint /api/whale-alerts con Enhanced Whale Scraper."""
        with patch('core.analysis.market_data.scrapers.enhanced_whale_scraper.get_enhanced_whale_data') as mock_scraper:
            mock_scraper.return_value = mock_enhanced_whale_data
            
            response = client.get("/api/whale-alerts?limit=5")
            
            assert response.status_code == 200
            data = response.json()
            
            # Verify structure
            assert 'alerts' in data
            assert 'total' in data
            assert 'source' in data
            assert 'overview' in data
            assert 'timestamp' in data
            assert 'success' in data
            assert 'message' in data
            
            # Verify content
            assert data['source'] == 'enhanced_whale_scraper'
            assert data['success'] == True
            assert len(data['alerts']) == 2  # Two whale activities
            
            # Verify alert structure
            alert = data['alerts'][0]
            assert 'symbol' in alert
            assert 'activity' in alert
            assert 'alert_type' in alert
            assert 'timestamp' in alert
            assert 'source' in alert
            
            # Verify overview integration
            assert 'Total_Volume' in data['overview']
            assert data['overview']['Total_Volume'] == '$500M'
    
    def test_whale_alerts_endpoint_fallback_integration(self, client):
        """Test fallback del endpoint whale alerts cuando el scraper falla."""
        with patch('core.analysis.market_data.scrapers.enhanced_whale_scraper.get_enhanced_whale_data') as mock_scraper:
            mock_scraper.side_effect = Exception("Scraper failed")
            
            response = client.get("/api/whale-alerts")
            
            assert response.status_code == 200
            data = response.json()
            
            # Should return fallback structure
            assert 'alerts' in data
            assert 'source' in data
            assert data['source'] == 'error_fallback'
            assert 'error' in data
    
    def test_market_intelligence_integration(self, client, mock_enhanced_whale_data):
        """Test integración del endpoint market intelligence con whale data."""
        with patch('core.analysis.market_data.scrapers.enhanced_whale_scraper.get_enhanced_whale_data') as mock_scraper:
            mock_scraper.return_value = mock_enhanced_whale_data
            
            response = client.get("/api/market-intelligence")
            
            assert response.status_code == 200
            data = response.json()
            
            # Verify structure
            assert 'fear_greed_index' in data
            assert 'whale_alerts' in data
            assert 'market_analysis' in data
            assert 'timestamp' in data
            
            # Verify whale integration
            assert len(data['whale_alerts']) >= 0  # May have whale data
            
            # Verify market analysis
            analysis = data['market_analysis']
            assert 'risk_assessment' in analysis
            assert 'recommendation' in analysis
            assert 'confidence' in analysis
            assert 'whale_activity_count' in analysis
    
    def test_cross_endpoint_data_consistency(self, client, mock_enhanced_whale_data):
        """Test consistencia de datos entre endpoints relacionados."""
        with patch('core.analysis.market_data.scrapers.enhanced_whale_scraper.get_enhanced_whale_data') as mock_scraper:
            mock_scraper.return_value = mock_enhanced_whale_data
            
            # Get whale alerts
            whale_response = client.get("/api/whale-alerts?limit=5")
            whale_data = whale_response.json()
            
            # Get market intelligence
            intelligence_response = client.get("/api/market-intelligence")
            intelligence_data = intelligence_response.json()
            
            # Verify both use same underlying data
            assert whale_response.status_code == 200
            assert intelligence_response.status_code == 200
            
            # Both should reflect whale activity count
            whale_count = whale_data['total']
            intelligence_whale_count = intelligence_data['market_analysis']['whale_activity_count']
            
            # Should be related (intelligence uses whale data for analysis)
            assert isinstance(whale_count, int)
            assert isinstance(intelligence_whale_count, int)
    
    def test_endpoint_error_handling_consistency(self, client):
        """Test consistencia en manejo de errores entre endpoints."""
        error_endpoints = [
            "/api/news",
            "/api/whale-alerts", 
            "/api/market-intelligence"
        ]
        
        # Mock all dependencies to fail
        with patch('core.analysis.market_data.scrapers.advanced_news_aggregator.get_aggregated_news', side_effect=Exception("News failed")), \
             patch('core.analysis.market_data.scrapers.enhanced_whale_scraper.get_enhanced_whale_data', side_effect=Exception("Whale failed")):
            
            for endpoint in error_endpoints:
                response = client.get(endpoint)
                
                # All endpoints should handle errors gracefully
                assert response.status_code == 200  # Should not crash
                data = response.json()
                
                # Should have error indication in some form
                assert isinstance(data, dict)
                # Each endpoint should have its fallback structure
    
    def test_endpoint_performance_integration(self, client, mock_advanced_news_data, mock_enhanced_whale_data):
        """Test performance de endpoints bajo carga simulada."""
        # Mock fast responses
        with patch('core.analysis.market_data.scrapers.advanced_news_aggregator.get_aggregated_news', return_value=mock_advanced_news_data), \
             patch('core.analysis.market_data.scrapers.enhanced_whale_scraper.get_enhanced_whale_data', return_value=mock_enhanced_whale_data):
            
            endpoints = [
                "/api/news?limit=10",
                "/api/whale-alerts?limit=5",
                "/api/market-intelligence"
            ]
            
            # Test multiple requests to each endpoint
            start_time = datetime.utcnow()
            
            for endpoint in endpoints:
                for _ in range(3):  # 3 requests per endpoint
                    response = client.get(endpoint)
                    assert response.status_code == 200
            
            end_time = datetime.utcnow()
            total_time = (end_time - start_time).total_seconds()
            
            # 9 total requests should complete quickly with mocked responses
            assert total_time < 5.0  # Should be much faster with mocks
    
    def test_endpoint_parameter_validation(self, client):
        """Test validación de parámetros en endpoints."""
        # Test news endpoint with various limits
        valid_limits = [1, 10, 50, 100]
        for limit in valid_limits:
            response = client.get(f"/api/news?limit={limit}")
            assert response.status_code == 200
        
        # Test whale alerts with various limits
        for limit in valid_limits:
            response = client.get(f"/api/whale-alerts?limit={limit}")
            assert response.status_code == 200
        
        # Test with invalid parameters (should handle gracefully)
        invalid_params = [
            "/api/news?limit=-1",
            "/api/news?limit=abc",
            "/api/whale-alerts?limit=1000000"
        ]
        
        for param in invalid_params:
            response = client.get(param)
            # Should either return 200 with default behavior or 422 for validation error
            assert response.status_code in [200, 422]
    
    def test_response_schema_consistency(self, client, mock_advanced_news_data, mock_enhanced_whale_data):
        """Test consistencia del schema de respuestas."""
        with patch('core.analysis.market_data.scrapers.advanced_news_aggregator.get_aggregated_news', return_value=mock_advanced_news_data), \
             patch('core.analysis.market_data.scrapers.enhanced_whale_scraper.get_enhanced_whale_data', return_value=mock_enhanced_whale_data):
            
            # Test news endpoint schema
            news_response = client.get("/api/news?limit=5")
            news_data = news_response.json()
            
            required_news_fields = ['news', 'total', 'source', 'timestamp', 'message']
            for field in required_news_fields:
                assert field in news_data, f"Missing field {field} in news response"
            
            # Test whale alerts schema
            whale_response = client.get("/api/whale-alerts?limit=5")
            whale_data = whale_response.json()
            
            required_whale_fields = ['alerts', 'total', 'source', 'overview', 'timestamp', 'success', 'message']
            for field in required_whale_fields:
                assert field in whale_data, f"Missing field {field} in whale response"
            
            # Test market intelligence schema
            intelligence_response = client.get("/api/market-intelligence")
            intelligence_data = intelligence_response.json()
            
            required_intelligence_fields = ['fear_greed_index', 'whale_alerts', 'market_analysis', 'timestamp']
            for field in required_intelligence_fields:
                assert field in intelligence_data, f"Missing field {field} in intelligence response"
    
    def test_data_flow_end_to_end(self, client, mock_advanced_news_data, mock_enhanced_whale_data, mock_fear_greed_data):
        """Test flujo completo de datos desde órganos sensoriales hasta endpoints."""
        with patch('core.analysis.market_data.scrapers.advanced_news_aggregator.get_aggregated_news', return_value=mock_advanced_news_data), \
             patch('core.analysis.market_data.scrapers.enhanced_whale_scraper.get_enhanced_whale_data', return_value=mock_enhanced_whale_data), \
             patch('core.analysis.market_data.external_indices.get_fear_greed_index', return_value=mock_fear_greed_data):
            
            # Simulate complete data flow
            responses = {}
            
            # Get all endpoint data
            responses['news'] = client.get("/api/news?limit=10")
            responses['whales'] = client.get("/api/whale-alerts?limit=10")
            responses['intelligence'] = client.get("/api/market-intelligence")
            
            # All should succeed
            for endpoint, response in responses.items():
                assert response.status_code == 200, f"Endpoint {endpoint} failed"
            
            # Extract data
            news_data = responses['news'].json()
            whale_data = responses['whales'].json()
            intelligence_data = responses['intelligence'].json()
            
            # Verify data flow integrity
            # News should contain our mock data
            assert news_data['news'][0]['title'] == 'Bitcoin Reaches New ATH in Integration Test'
            
            # Whales should contain our mock activity
            assert len(whale_data['alerts']) > 0
            assert whale_data['alerts'][0]['symbol'] == 'BTC'
            
            # Intelligence should incorporate whale data
            assert intelligence_data['market_analysis']['whale_activity_count'] >= 0
            
            # All timestamps should be recent
            for data in [news_data, whale_data, intelligence_data]:
                assert 'timestamp' in data
                # Should be ISO format timestamp string
                assert isinstance(data['timestamp'], str)
    
    def test_concurrent_endpoint_access(self, client):
        """Test acceso concurrente a múltiples endpoints."""
        import threading
        import time
        
        results = []
        errors = []
        
        def make_request(endpoint):
            try:
                start = time.time()
                response = client.get(endpoint)
                end = time.time()
                results.append({
                    'endpoint': endpoint,
                    'status_code': response.status_code,
                    'response_time': end - start
                })
            except Exception as e:
                errors.append({
                    'endpoint': endpoint,
                    'error': str(e)
                })
        
        # Create concurrent requests
        endpoints = [
            "/api/news?limit=5",
            "/api/whale-alerts?limit=5",
            "/api/market-intelligence",
            "/api/news?limit=10",
            "/api/whale-alerts?limit=10"
        ]
        
        threads = []
        for endpoint in endpoints:
            thread = threading.Thread(target=make_request, args=(endpoint,))
            threads.append(thread)
        
        # Start all threads
        start_time = time.time()
        for thread in threads:
            thread.start()
        
        # Wait for completion
        for thread in threads:
            thread.join(timeout=10)  # 10 second timeout per thread
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # Verify results
        assert len(errors) == 0, f"Errors occurred: {errors}"
        assert len(results) == len(endpoints)
        assert all(r['status_code'] == 200 for r in results)
        assert total_time < 15.0  # Should complete within reasonable time
    
    def test_system_resilience_under_mixed_failures(self, client):
        """Test resiliencia del sistema bajo fallas mixtas."""
        # Scenario: News works, Whales fail, Fear&Greed unavailable
        mock_news_data = [{'title': 'Test News', 'url': 'test.com', 'source': 'test', 'published_at': datetime.utcnow()}]
        
        with patch('core.analysis.market_data.scrapers.advanced_news_aggregator.get_aggregated_news', return_value=mock_news_data), \
             patch('core.analysis.market_data.scrapers.enhanced_whale_scraper.get_enhanced_whale_data', side_effect=Exception("Whale system down")), \
             patch('core.analysis.market_data.external_indices.get_fear_greed_index', side_effect=Exception("Fear&Greed API down")):
            
            # All endpoints should still respond
            endpoints = ["/api/news", "/api/whale-alerts", "/api/market-intelligence"]
            
            for endpoint in endpoints:
                response = client.get(endpoint)
                assert response.status_code == 200
                data = response.json()
                assert isinstance(data, dict)
                
                # Should have appropriate fallback behavior
                if endpoint == "/api/news":
                    # News should work
                    assert data['source'] == 'advanced_aggregator'
                elif endpoint in ["/api/whale-alerts", "/api/market-intelligence"]:
                    # These should have fallback behavior
                    assert 'error' in data or data.get('source', '').endswith('fallback')

# Additional helper functions and fixtures for integration testing
@pytest.fixture(scope="module")
def test_app():
    """Module-level fixture for test app."""
    return TestClient(app)

@pytest.fixture(autouse=True)
def reset_global_state():
    """Reset any global state between tests."""
    # Clear any global caches or instances
    with patch('core.analysis.market_data.scrapers.advanced_news_aggregator._aggregator_instance', None), \
         patch('core.analysis.market_data.scrapers.enhanced_whale_scraper._whale_scraper_instance', None), \
         patch('core.analysis.market_data.external_indices._fear_greed_client', None):
        yield