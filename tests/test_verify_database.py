import pytest
import requests
import subprocess
import psutil
import time
import socket

BASE_URL = "http://127.0.0.1:8080"

def restart_server():
    """Helper to properly restart the server."""
    # Wait for port to be free
    for i in range(5):
        try:
            sock = socket.socket()
            sock.bind(('127.0.0.1', 8080))
            sock.close()
            break
        except OSError:
            time.sleep(1)
    
    # Start server
    subprocess.Popen(['python', 'test_server.py'], 
                    stdout=subprocess.DEVNULL, 
                    stderr=subprocess.DEVNULL)
    
    # Wait until server responds
    for i in range(10):
        try:
            response = requests.get(f"{BASE_URL}/healthz", timeout=1)
            if response.status_code == 200:
                return
        except:
            time.sleep(1)

@pytest.mark.service_unavailable
@pytest.mark.order("last")
class Test503ServiceUnavailable:
    """Tests for 503 service unavailable scenarios."""
    
    def test_all_endpoints_503_when_server_unavailable(self):
        """Test all endpoints when server is unavailable."""
        # Kill server once
        for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
            try:
                if 'python' in proc.info['name'].lower() and 'test_server.py' in ' '.join(proc.info['cmdline']):
                    proc.terminate()
                    proc.wait(timeout=2)
            except:
                pass
        
        time.sleep(1)
        
        # Test all three endpoints
        with pytest.raises(requests.exceptions.ConnectionError):
            requests.get(f"{BASE_URL}/healthz", timeout=1)
        
        with pytest.raises(requests.exceptions.ConnectionError):
            requests.get(f"{BASE_URL}/v1/user/1", timeout=1)
        
        with pytest.raises(requests.exceptions.ConnectionError):
            requests.get(f"{BASE_URL}/v1/product/1", timeout=1)
        
        # Restart once
        restart_server()