"""
Test Suite para External Indices - Órgano Sensorial Trasplantado  
Valida la funcionalidad del sistema Fear & Greed Index real integrado.
"""
import pytest
import aiohttp
from unittest.mock import Mock, patch, AsyncMock
from datetime import datetime, timedelta
from core.analysis.market_data.external_indices import (
    FearGreedIndexClient,
    get_fear_greed_index
)

class TestFearGreedIndexClient:
    """Test suite para el Fear & Greed Index Client trasplantado."""
    
    @pytest.fixture
    def client(self):
        """Fixture que provee una instancia del cliente."""
        return FearGreedIndexClient(cache_duration_minutes=5)
    
    @pytest.fixture
    def mock_api_response(self):
        """Mock response exitoso de alternative.me API."""
        return {
            'data': [
                {
                    'value': '67',
                    'value_classification': 'Greed',
                    'timestamp': '1725920400',
                    'time_until_update': '43200'
                }
            ],
            'metadata': {
                'api': 'alternative.me',
                'last_updated': '2025-08-09'
            }
        }
    
    @pytest.fixture
    def mock_api_error_response(self):
        """Mock response de error de la API."""
        return {
            'error': 'API temporarily unavailable',
            'status': 503
        }
    
    def test_client_initialization(self, client):
        """Test inicialización correcta del cliente."""
        assert client.cache_duration_minutes == 5
        assert client.cache == {}
        assert client.session is None
        assert client.BASE_URL == "https://api.alternative.me/fng/"
    
    def test_classify_fear_greed_values(self, client):
        """Test clasificación de valores Fear & Greed."""
        test_cases = [
            (10, "Extreme Fear"),
            (25, "Extreme Fear"),
            (35, "Fear"),
            (50, "Neutral"),
            (65, "Greed"),
            (80, "Extreme Greed"),
            (95, "Extreme Greed")
        ]
        
        for value, expected_classification in test_cases:
            result = client._classify_fear_greed(value)
            assert result == expected_classification
    
    def test_classify_fear_greed_edge_cases(self, client):
        """Test casos edge para clasificación."""
        edge_cases = [
            (0, "Extreme Fear"),
            (100, "Extreme Greed"),
            (25, "Extreme Fear"),  # Boundary
            (26, "Fear"),          # Just above boundary
            (74, "Greed"),         # Just below boundary
            (75, "Extreme Greed")  # Boundary
        ]
        
        for value, expected in edge_cases:
            result = client._classify_fear_greed(value)
            assert result == expected
    
    def test_parse_timestamp_valid_formats(self, client):
        """Test parsing de timestamps válidos."""
        # Unix timestamp
        unix_timestamp = "1725920400"
        result = client._parse_timestamp(unix_timestamp)
        assert isinstance(result, datetime)
        
        # ISO format
        iso_timestamp = "2025-08-09T22:00:00Z"
        result = client._parse_timestamp(iso_timestamp)
        assert isinstance(result, datetime)
        
        # None/empty
        result = client._parse_timestamp(None)
        assert isinstance(result, datetime)  # Should return current time
        
        result = client._parse_timestamp("")
        assert isinstance(result, datetime)  # Should return current time
    
    def test_parse_timestamp_invalid_formats(self, client):
        """Test manejo de timestamps inválidos."""
        invalid_timestamps = [
            "invalid_string",
            "2025-13-32",  # Invalid date
            "not_a_number"
        ]
        
        for invalid_ts in invalid_timestamps:
            result = client._parse_timestamp(invalid_ts)
            assert isinstance(result, datetime)  # Should fallback to current time
    
    def test_cache_functionality(self, client):
        """Test funcionalidad del cache."""
        # Test cache miss
        assert not client._is_cache_valid()
        
        # Set cache
        test_data = {
            'value': 67,
            'classification': 'Greed',
            'timestamp': datetime.utcnow()
        }
        client.cache = {
            'data': test_data,
            'cached_at': datetime.utcnow()
        }
        
        # Test cache hit
        assert client._is_cache_valid()
        
        # Test cache expiration
        client.cache['cached_at'] = datetime.utcnow() - timedelta(minutes=10)
        assert not client._is_cache_valid()
    
    @pytest.mark.asyncio
    async def test_fetch_fear_greed_success(self, client, mock_api_response):
        """Test fetch exitoso desde API."""
        mock_session = AsyncMock()
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value=mock_api_response)
        mock_response.raise_for_status = Mock()
        
        mock_session.get.return_value.__aenter__ = AsyncMock(return_value=mock_response)
        mock_session.get.return_value.__aexit__ = AsyncMock(return_value=None)
        
        client.session = mock_session
        
        result = await client.fetch_fear_greed_index()
        
        assert result is not None
        assert result['value'] == 67
        assert result['classification'] == 'Greed'
        assert result['data_source'] == 'alternative.me'
        assert isinstance(result['timestamp'], datetime)
    
    @pytest.mark.asyncio
    async def test_fetch_fear_greed_api_error(self, client):
        """Test manejo de errores de la API."""
        mock_session = AsyncMock()
        mock_response = AsyncMock()
        mock_response.status = 500
        mock_response.raise_for_status = Mock(side_effect=aiohttp.ClientResponseError(
            request_info=Mock(), history=(), status=500
        ))
        
        mock_session.get.return_value.__aenter__ = AsyncMock(return_value=mock_response)
        mock_session.get.return_value.__aexit__ = AsyncMock(return_value=None)
        
        client.session = mock_session
        
        result = await client.fetch_fear_greed_index()
        
        # Should return fallback data
        assert result is not None
        assert result['data_source'] == 'fallback'
        assert 'error' in result
        assert isinstance(result['value'], int)
        assert result['value'] >= 0 and result['value'] <= 100
    
    @pytest.mark.asyncio
    async def test_fetch_fear_greed_network_error(self, client):
        """Test manejo de errores de red."""
        mock_session = AsyncMock()
        mock_session.get.side_effect = aiohttp.ClientConnectorError(
            connection_key=Mock(), os_error=Exception("Network error")
        )
        
        client.session = mock_session
        
        result = await client.fetch_fear_greed_index()
        
        # Should return fallback data
        assert result is not None
        assert result['data_source'] == 'fallback'
        assert 'error' in result
    
    @pytest.mark.asyncio
    async def test_fetch_fear_greed_malformed_response(self, client):
        """Test manejo de respuestas malformadas."""
        malformed_responses = [
            {},  # Empty response
            {'data': []},  # Empty data array
            {'data': [{}]},  # Missing required fields
            {'data': [{'value': 'not_a_number'}]},  # Invalid value type
        ]
        
        mock_session = AsyncMock()
        client.session = mock_session
        
        for malformed_response in malformed_responses:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.json = AsyncMock(return_value=malformed_response)
            mock_response.raise_for_status = Mock()
            
            mock_session.get.return_value.__aenter__ = AsyncMock(return_value=mock_response)
            mock_session.get.return_value.__aexit__ = AsyncMock(return_value=None)
            
            result = await client.fetch_fear_greed_index()
            
            # Should handle gracefully and return fallback
            assert result is not None
            assert result['data_source'] == 'fallback'
    
    @pytest.mark.asyncio
    async def test_fetch_with_cache_hit(self, client):
        """Test comportamiento con cache válido."""
        # Setup valid cache
        cached_data = {
            'data': {
                'value': 75,
                'classification': 'Greed',
                'timestamp': datetime.utcnow(),
                'data_source': 'alternative.me'
            },
            'cached_at': datetime.utcnow()
        }
        client.cache = cached_data
        
        result = await client.fetch_fear_greed_index()
        
        # Should return cached data
        assert result == cached_data['data']
        assert result['value'] == 75
    
    @pytest.mark.asyncio
    async def test_fetch_with_cache_miss(self, client, mock_api_response):
        """Test comportamiento con cache expirado."""
        # Setup expired cache
        client.cache = {
            'data': {'value': 50},
            'cached_at': datetime.utcnow() - timedelta(minutes=10)
        }
        
        # Mock API response
        mock_session = AsyncMock()
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value=mock_api_response)
        mock_response.raise_for_status = Mock()
        
        mock_session.get.return_value.__aenter__ = AsyncMock(return_value=mock_response)
        mock_session.get.return_value.__aexit__ = AsyncMock(return_value=None)
        
        client.session = mock_session
        
        result = await client.fetch_fear_greed_index()
        
        # Should fetch new data and update cache
        assert result['value'] == 67
        assert client.cache['data']['value'] == 67
    
    @pytest.mark.asyncio
    async def test_session_lifecycle_management(self, client):
        """Test manejo del lifecycle de la sesión."""
        # Session should be created on first use
        assert client.session is None
        
        with patch('aiohttp.ClientSession') as mock_session_class:
            mock_session = AsyncMock()
            mock_session_class.return_value = mock_session
            
            # Mock API call to trigger session creation
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.json = AsyncMock(return_value={'data': [{'value': '50'}]})
            mock_response.raise_for_status = Mock()
            
            mock_session.get.return_value.__aenter__ = AsyncMock(return_value=mock_response)
            mock_session.get.return_value.__aexit__ = AsyncMock(return_value=None)
            
            await client.fetch_fear_greed_index()
            
            # Session should be created and assigned
            mock_session_class.assert_called_once()
            assert client.session == mock_session
        
        # Test cleanup
        mock_session.close = AsyncMock()
        await client.close()
        mock_session.close.assert_called_once()
    
    def test_fallback_data_generation(self, client):
        """Test generación de datos de fallback."""
        fallback_data = client._generate_fallback_data("Test error")
        
        assert isinstance(fallback_data, dict)
        assert 'value' in fallback_data
        assert 'classification' in fallback_data
        assert 'timestamp' in fallback_data
        assert 'data_source' in fallback_data
        assert 'error' in fallback_data
        
        assert fallback_data['data_source'] == 'fallback'
        assert fallback_data['error'] == "Test error"
        assert isinstance(fallback_data['value'], int)
        assert 0 <= fallback_data['value'] <= 100
        assert isinstance(fallback_data['timestamp'], datetime)
    
    def test_fallback_data_consistency(self, client):
        """Test consistencia de datos de fallback."""
        # Generate multiple fallback datasets
        fallback_datasets = [client._generate_fallback_data(f"Error {i}") for i in range(10)]
        
        for data in fallback_datasets:
            # All should have proper structure
            assert isinstance(data['value'], int)
            assert 0 <= data['value'] <= 100
            assert data['classification'] in ['Extreme Fear', 'Fear', 'Neutral', 'Greed', 'Extreme Greed']
            assert data['data_source'] == 'fallback'
            
            # Classification should match value
            expected_classification = client._classify_fear_greed(data['value'])
            assert data['classification'] == expected_classification
    
    @pytest.mark.asyncio
    async def test_concurrent_access_safety(self, client):
        """Test thread safety bajo acceso concurrente."""
        async def fetch_index():
            return await client.fetch_fear_greed_index()
        
        # Mock successful response
        with patch.object(client, 'session', new=AsyncMock()) as mock_session:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.json = AsyncMock(return_value={'data': [{'value': '60'}]})
            mock_response.raise_for_status = Mock()
            
            mock_session.get.return_value.__aenter__ = AsyncMock(return_value=mock_response)
            mock_session.get.return_value.__aexit__ = AsyncMock(return_value=None)
            
            # Create multiple concurrent tasks
            tasks = [fetch_index() for _ in range(5)]
            
            try:
                results = await asyncio.gather(*tasks, return_exceptions=True)
                
                # All should succeed or fail gracefully
                for result in results:
                    assert isinstance(result, (dict, Exception))
                    if isinstance(result, dict):
                        assert 'value' in result
                        assert isinstance(result['value'], int)
            except Exception as e:
                pytest.fail(f"Concurrent access should be handled gracefully, but got {e}")
    
    @pytest.mark.asyncio
    async def test_performance_characteristics(self, client):
        """Test características de performance."""
        start_time = datetime.utcnow()
        
        # Mock fast response
        with patch.object(client, 'session', new=AsyncMock()) as mock_session:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.json = AsyncMock(return_value={'data': [{'value': '55'}]})
            mock_response.raise_for_status = Mock()
            
            mock_session.get.return_value.__aenter__ = AsyncMock(return_value=mock_response)
            mock_session.get.return_value.__aexit__ = AsyncMock(return_value=None)
            
            result = await client.fetch_fear_greed_index()
        
        end_time = datetime.utcnow()
        execution_time = (end_time - start_time).total_seconds()
        
        # Should complete quickly for mocked calls
        assert execution_time < 2.0
        assert isinstance(result, dict)
        assert result['value'] == 55

class TestGlobalFunction:
    """Test para la función global get_fear_greed_index."""
    
    @pytest.mark.asyncio
    async def test_global_function_creates_instance(self):
        """Test que la función global crea instancia correctamente."""
        with patch('core.analysis.market_data.external_indices._fear_greed_client') as mock_client:
            mock_client_instance = Mock()
            mock_client_instance.fetch_fear_greed_index = AsyncMock(return_value={
                'value': 42,
                'classification': 'Fear',
                'data_source': 'test'
            })
            mock_client = mock_client_instance
            
            with patch('core.analysis.market_data.external_indices.FearGreedIndexClient', return_value=mock_client_instance):
                result = await get_fear_greed_index()
        
        assert isinstance(result, dict)
    
    @pytest.mark.asyncio
    async def test_global_function_error_handling(self):
        """Test manejo de errores en función global."""
        with patch('core.analysis.market_data.external_indices.FearGreedIndexClient') as mock_class:
            mock_class.side_effect = Exception("Initialization failed")
            
            result = await get_fear_greed_index()
        
        # Should return fallback data
        assert isinstance(result, dict)
        assert result['data_source'] == 'fallback'
        assert 'error' in result

# Import asyncio for concurrent tests
import asyncio