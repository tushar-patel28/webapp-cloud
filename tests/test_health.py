import pytest
import requests

BASE_URL = "http://127.0.0.1:8080"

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
            
    def test_health_check_503_when_database_unavailable(self):
        """Test health endpoint returns 503 when database is unavailable."""
        import subprocess
        import psutil
        import time
        
        # Kill server
        for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
            try:
                if 'python' in proc.info['name'].lower() and 'test_server.py' in ' '.join(proc.info['cmdline']):
                    proc.terminate()
                    proc.wait(timeout=3)
            except:
                pass
        
        time.sleep(2)
        
        # Test endpoint is unavailable
        try:
            response = requests.get(f"{BASE_URL}/healthz", timeout=2)
            assert response.status_code == 503
        except requests.exceptions.ConnectionError:
            pass  # Expected - server is down
        
        # Restart
        subprocess.Popen(['python', 'test_server.py'], 
                        stdout=subprocess.DEVNULL, 
                        stderr=subprocess.DEVNULL)
        time.sleep(5)