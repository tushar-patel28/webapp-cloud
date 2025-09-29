import pytest
import requests

@pytest.mark.integration
@pytest.mark.positive
class TestHealthEndpointPositive:
    """Positive test cases for health endpoint."""
    
    def test_health_check_success(self, api_client):
        """Test successful health check using HTTPX client."""
        response = api_client.get("/healthz")
        
        # Assert status code
        assert response.status_code == 200
        
        # Assert headers
        assert "cache-control" in response.headers
        assert response.headers["cache-control"] == "no-cache, no-store, must-revalidate"
        assert "pragma" in response.headers
        assert response.headers["pragma"] == "no-cache"
        assert "x-content-type-options" in response.headers
        assert response.headers["x-content-type-options"] == "nosniff"
        
        # Assert empty response body
        assert response.content == b""    

@pytest.mark.integration
@pytest.mark.negative
class TestHealthEndpointNegative:
    """Negative test cases for health endpoint."""
    
    def test_health_check_with_query_parameters(self, api_client):
        """Test health check fails with query parameters."""
        response = api_client.get("/healthz?param=value")
        
        # Should return 400 Bad Request
        assert response.status_code == 400
        
        # Should still have cache headers
        assert "cache-control" in response.headers
        assert response.content == b""
    
    def test_health_check_with_request_body(self):
        """Test health check fails with request body."""
        response = requests.get("http://127.0.0.1:8080/healthz", json={"test": "data"})
        
        # Should return 400 Bad Request
        assert response.status_code == 400
        
        # Should still have cache headers
        assert "cache-control" in response.headers
        assert response.content == b""
    
    @pytest.mark.parametrize("method", ["post", "put", "patch", "delete", "options"])
    def test_health_check_wrong_methods(self, method):
        """Test health check returns 405 for wrong HTTP methods."""
        response = getattr(requests, method)("http://127.0.0.1:8080/healthz")
        
        # Should return 405 Method Not Allowed
        assert response.status_code == 405
        
        # Should have Allow header
        assert "allow" in response.headers
        assert response.headers["allow"] == "GET"
        
        # Should have cache headers
        assert "cache-control" in response.headers
        assert response.content == b""

@pytest.mark.integration
@pytest.mark.edge_case
class TestHealthEndpointEdgeCases:
    """Edge case tests for health endpoint."""
    
    def test_health_check_multiple_requests(self, api_client):
        """Test multiple consecutive health check requests."""
        for _ in range(5):
            response = api_client.get("/healthz")
            assert response.status_code == 200
            assert response.content == b""
    
    
    def test_health_check_case_sensitivity(self):
        """Test health check endpoint case sensitivity."""
        # Should work with exact case
        response = requests.get("http://127.0.0.1:8080/healthz")
        assert response.status_code == 200
        
        # Should fail with different case
        response = requests.get("http://127.0.0.1:8080/HEALTHZ")
        assert response.status_code == 404
        
        response = requests.get("http://127.0.0.1:8080/Healthz")
        assert response.status_code == 404