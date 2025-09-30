"""
Pytest configuration and shared fixtures.
"""
import sys
import os
import asyncio

# Add the tests directory to Python path so test_helpers can be imported
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pytest
import requests
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text
from test_helpers import TestHelpers

BASE_URL = "http://127.0.0.1:8080"
TEST_DATABASE_URL = "postgresql+asyncpg://postgres:Tushar28@localhost:5432/healthcheck_test_db"

# ============================================
# DATABASE CLEANUP
# ============================================

@pytest.fixture(scope="session", autouse=True)
def cleanup_database():
    """Cleanup test database after all tests complete."""
    yield  # Run all tests first
    
    # After all tests complete, clean up the database
    async def cleanup():
        print("\n" + "=" * 60)
        print("Cleaning up test database...")
        engine = create_async_engine(TEST_DATABASE_URL, pool_pre_ping=True)
        
        try:
            async with engine.begin() as conn:
                # Truncate all tables in correct order (respecting foreign keys)
                await conn.execute(text("TRUNCATE TABLE products RESTART IDENTITY CASCADE;"))
                await conn.execute(text("TRUNCATE TABLE users RESTART IDENTITY CASCADE;"))
                await conn.execute(text("TRUNCATE TABLE health_checks RESTART IDENTITY CASCADE;"))
                
                print("✓ Test database cleaned successfully")
                print("  - All products deleted")
                print("  - All users deleted")
                print("  - All health checks deleted")
                print("  - ID sequences reset")
        except Exception as e:
            print(f"✗ Error cleaning database: {e}")
        finally:
            await engine.dispose()
            print("=" * 60)
    
    asyncio.run(cleanup())

# ============================================
# TEST DATA FIXTURES
# ============================================

@pytest.fixture
def valid_user_data():
    """Valid user data for testing with unique email."""
    return TestHelpers.create_user_payload(
        first_name="John",
        last_name="Doe"
    )

@pytest.fixture
def valid_user_data_2():
    """Second valid user data for testing with unique email."""
    return TestHelpers.create_user_payload(
        first_name="Jane",
        last_name="Smith"
    )

@pytest.fixture
def valid_product_data():
    """Valid product data for testing with unique SKU."""
    return TestHelpers.create_product_payload(
        name="iPhone 15",
        description="Latest Apple smartphone with advanced features",
        manufacturer="Apple Inc",
        quantity=50
    )

@pytest.fixture
def valid_product_data_2():
    """Second valid product data for testing with unique SKU."""
    return TestHelpers.create_product_payload(
        name="Samsung Galaxy S24",
        description="Samsung flagship smartphone",
        manufacturer="Samsung Electronics",
        quantity=25
    )

# ============================================
# HTTP CLIENT FIXTURE
# ============================================

class APIClient:
    """Wrapper around requests.Session that supports base_url like httpx."""
    def __init__(self, base_url):
        self.base_url = base_url
        self.session = requests.Session()
    
    def get(self, url, **kwargs):
        return self.session.get(f"{self.base_url}{url}", **kwargs)
    
    def post(self, url, **kwargs):
        return self.session.post(f"{self.base_url}{url}", **kwargs)
    
    def put(self, url, **kwargs):
        return self.session.put(f"{self.base_url}{url}", **kwargs)
    
    def patch(self, url, **kwargs):
        return self.session.patch(f"{self.base_url}{url}", **kwargs)
    
    def delete(self, url, **kwargs):
        return self.session.delete(f"{self.base_url}{url}", **kwargs)
    
    def options(self, url, **kwargs):
        return self.session.options(f"{self.base_url}{url}", **kwargs)
    
    def close(self):
        self.session.close()

@pytest.fixture
def api_client():
    """Create API client with base URL support."""
    client = APIClient(BASE_URL)
    yield client
    client.close()

# ============================================
# HELPER FUNCTION FIXTURES
# ============================================

@pytest.fixture
def auth_headers():
    """Helper function to create auth headers."""
    return TestHelpers.create_auth_headers

@pytest.fixture 
def assert_status_code():
    """Helper function to assert status codes with detailed error info."""
    def _assert_status_code(response, expected_status):
        if response.status_code != expected_status:
            print(f"Expected: {expected_status}, Got: {response.status_code}")
            print(f"Response body: {response.text}")
        assert response.status_code == expected_status
    return _assert_status_code

@pytest.fixture
def assert_json_response():
    """Helper function to assert JSON response structure."""
    def _assert_json_response(response, expected_fields=None):
        try:
            json_data = response.json()
        except ValueError:
            if response.status_code == 204:
                return None
            raise AssertionError(f"Response is not valid JSON: {response.text}")
        
        if expected_fields:
            for field in expected_fields:
                assert field in json_data, f"Missing field: {field}"
        
        return json_data
    return _assert_json_response

# ============================================
# ENTITY CREATION FIXTURES
# ============================================

@pytest.fixture
def created_user(valid_user_data):
    """Create a user via API for testing."""
    response = requests.post(f"{BASE_URL}/v1/user", json=valid_user_data)
    assert response.status_code == 201, f"Failed to create user: {response.text}"
    
    user_data = response.json()
    user_data["plain_password"] = valid_user_data["password"]
    
    return user_data

@pytest.fixture
def created_user_2(valid_user_data_2):
    """Create a second user via API for testing."""
    response = requests.post(f"{BASE_URL}/v1/user", json=valid_user_data_2)
    assert response.status_code == 201, f"Failed to create user: {response.text}"
    
    user_data = response.json()
    user_data["plain_password"] = valid_user_data_2["password"]
    
    return user_data

@pytest.fixture
def created_product(created_user, valid_product_data, auth_headers):
    """Create a product via API for testing."""
    headers = auth_headers(created_user["username"], created_user["plain_password"])
    
    response = requests.post(
        f"{BASE_URL}/v1/product", 
        headers=headers, 
        json=valid_product_data
    )
    assert response.status_code == 201, f"Failed to create product: {response.text}"
    
    return response.json()

# ============================================
# PYTEST CONFIGURATION
# ============================================

def pytest_configure(config):
    """Configure pytest."""
    config.addinivalue_line(
        "markers", "integration: mark test as integration test"
    )
    config.addinivalue_line(
        "markers", "positive: mark test as positive test case"
    )
    config.addinivalue_line(
        "markers", "negative: mark test as negative test case"
    )
    config.addinivalue_line(
        "markers", "edge_case: mark test as edge case"
    )