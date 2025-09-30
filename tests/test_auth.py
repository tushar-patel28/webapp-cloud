import pytest
import requests
import time
import threading
from test_helpers import TestHelpers

BASE_URL = "http://127.0.0.1:8080"

@pytest.mark.integration
@pytest.mark.edge_case
class TestBoundaryValueTests:
    """Boundary value tests for input validation."""
    
    def test_product_quantity_boundaries(self, created_user, auth_headers):
        """Test product creation with boundary quantity values (0 and 100)."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Test maximum allowed quantity (100)
        max_data = TestHelpers.create_product_payload(quantity=100)
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=max_data)
        assert response.status_code == 201
        
        # Test minimum allowed quantity (0)
        min_data = TestHelpers.create_product_payload(quantity=0)
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=min_data)
        assert response.status_code == 201
    
    def test_special_characters_in_product_fields(self, created_user, auth_headers):
        """Test special characters in product description."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        special_data = TestHelpers.create_product_payload(
            description="Special chars: @#$%^&*()_+-=[]{}|;':\",./<>?"
        )
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=special_data)
        assert response.status_code in [201, 400]

@pytest.mark.integration
@pytest.mark.edge_case
class TestConcurrencyTests:
    """Basic concurrency tests."""
    
    def test_concurrent_product_creation_same_sku(self, created_user, auth_headers):
        """Test concurrent product creation with same SKU (should prevent duplicates)."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        results = []
        
        import random
        import string
        base_sku = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
        
        def create_product_with_same_sku(product_id):
            product_data = TestHelpers.create_product_payload(sku=f"CONCURRENT-{base_sku}")
            response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=product_data)
            results.append((product_id, response.status_code))
        
        # Create 3 concurrent requests with same SKU
        threads = []
        for i in range(3):
            thread = threading.Thread(target=create_product_with_same_sku, args=(i,))
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Only one should succeed (201), others should fail (400)
        assert len(results) == 3
        success_count = sum(1 for _, status in results if status == 201)
        failure_count = sum(1 for _, status in results if status == 400)
        
        assert success_count == 1
        assert failure_count == 2
    
    def test_concurrent_authentication_requests(self, created_user, auth_headers):
        """Test concurrent authentication requests with same user."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        results = []
        
        def authenticate_user(request_id):
            response = requests.get(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers)
            results.append((request_id, response.status_code))
        
        # Create 5 concurrent authentication requests
        threads = []
        for i in range(5):
            thread = threading.Thread(target=authenticate_user, args=(i,))
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # All should succeed
        assert len(results) == 5
        success_count = sum(1 for _, status in results if status == 200)
        assert success_count == 5

@pytest.mark.integration
@pytest.mark.edge_case
class TestPerformanceTests:
    """Basic performance tests."""
    
    def test_health_check_response_time(self):
        """Test health check responds quickly."""
        start_time = time.time()
        
        for _ in range(10):
            response = requests.get(f"{BASE_URL}/healthz")
            assert response.status_code == 200
        
        total_time = time.time() - start_time
        assert total_time < 5.0, f"10 health checks took {total_time:.2f}s"
    
    def test_user_operations_response_time(self, created_user, auth_headers):
        """Test user GET and PUT operations respond quickly."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Test GET user
        start_time = time.time()
        response = requests.get(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers)
        get_time = time.time() - start_time
        
        assert response.status_code == 200
        assert get_time < 2.0, f"GET user took {get_time:.2f}s"
        
        # Test PUT user
        update_data = {
            "username": created_user["username"],
            "password": "NewPassword123",
            "first_name": "Updated",
            "last_name": "User"
        }
        
        start_time = time.time()
        response = requests.put(
            f"{BASE_URL}/v1/user/{created_user['id']}", 
            headers=headers, 
            json=update_data
        )
        put_time = time.time() - start_time
        
        assert response.status_code == 204
        assert put_time < 3.0, f"PUT user took {put_time:.2f}s"
    
    def test_product_operations_response_time(self, created_user, auth_headers):
        """Test product POST and GET operations respond quickly."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Test POST product
        product_data = TestHelpers.create_product_payload(quantity=100)
        
        start_time = time.time()
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=product_data)
        create_time = time.time() - start_time
        
        assert response.status_code == 201
        assert create_time < 3.0, f"POST product took {create_time:.2f}s"
        
        product_id = response.json()["id"]
        
        # Test GET product
        start_time = time.time()
        response = requests.get(f"{BASE_URL}/v1/product/{product_id}")
        get_time = time.time() - start_time
        
        assert response.status_code == 200
        assert get_time < 2.0, f"GET product took {get_time:.2f}s"

@pytest.mark.integration
@pytest.mark.edge_case
class TestDataIntegrityTests:
    """Tests to verify data integrity and persistence."""
    
    def test_product_patch_preserves_unmodified_fields(self, created_product, created_user, auth_headers):
        """Test that PATCH product updates don't affect unmodified fields."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Store original values
        original_name = created_product["name"]
        original_sku = created_product["sku"]
        original_date_added = created_product["date_added"]
        
        # Update only description and quantity
        patch_data = {
            "description": "Updated description for persistence test",
            "quantity": 99
        }
        
        response = requests.patch(
            f"{BASE_URL}/v1/product/{created_product['id']}", 
            headers=headers, 
            json=patch_data
        )
        assert response.status_code == 204
        
        # Retrieve updated product
        get_response = requests.get(f"{BASE_URL}/v1/product/{created_product['id']}")
        assert get_response.status_code == 200
        
        updated_product = get_response.json()
        
        # Verify updated fields
        assert updated_product["description"] == patch_data["description"]
        assert updated_product["quantity"] == patch_data["quantity"]
        
        # Verify unmodified fields remain unchanged
        assert updated_product["name"] == original_name
        assert updated_product["sku"] == original_sku
        assert updated_product["date_added"] == original_date_added
        assert updated_product["date_last_updated"] != original_date_added
    
    def test_sku_uniqueness_constraint(self, created_user, auth_headers):
        """Test that SKU uniqueness constraint is enforced."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Create first product
        first_data = TestHelpers.create_product_payload()
        first_response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=first_data)
        assert first_response.status_code == 201
        
        # Try to create second product with same SKU
        second_data = TestHelpers.create_product_payload(sku=first_data["sku"])
        second_response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=second_data)
        
        assert second_response.status_code == 400
        error_data = second_response.json()
        assert "detail" in error_data
        assert "already exists" in error_data["detail"].lower()
    
    def test_user_product_relationship_integrity(self, created_user, auth_headers):
        """Test that user-product relationship is maintained correctly."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Create a product
        product_data = TestHelpers.create_product_payload()
        create_response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=product_data)
        assert create_response.status_code == 201
        
        product = create_response.json()
        
        # Verify the relationship
        assert product["owner_user_id"] == created_user["id"]
        
        # Verify product can be retrieved publicly
        get_response = requests.get(f"{BASE_URL}/v1/product/{product['id']}")
        assert get_response.status_code == 200
        
        retrieved_product = get_response.json()
        assert retrieved_product["owner_user_id"] == created_user["id"]

@pytest.mark.integration
@pytest.mark.edge_case
class TestAPISpecificationCompliance:
    """Tests to ensure API behaves according to specifications."""
    
    def test_json_content_type_headers(self, created_user, auth_headers):
        """Test that JSON responses have correct Content-Type headers."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Test JSON responses
        response = requests.get(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers)
        assert response.status_code == 200
        assert response.headers.get("content-type", "").startswith("application/json")
    
    def test_http_status_code_consistency(self, created_user, auth_headers):
        """Test that HTTP status codes are used consistently."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # 200 OK for successful GET
        response = requests.get(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers)
        assert response.status_code == 200
        
        # 404 Not Found for non-existent resources
        response = requests.get(f"{BASE_URL}/v1/user/99999", headers=headers)
        assert response.status_code == 404
        
        # 401 Unauthorized for missing auth
        response = requests.get(f"{BASE_URL}/v1/user/{created_user['id']}")
        assert response.status_code == 401
        
        # 405 Method Not Allowed for wrong methods
        response = requests.post(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers)
        assert response.status_code == 405
    
    def test_error_response_format_consistency(self):
        """Test that all error responses have consistent format with 'detail' field."""
        # 401 Unauthorized
        response = requests.get(f"{BASE_URL}/v1/user/1")
        if response.status_code == 401:
            TestHelpers.assert_error_response_structure(response.json())
        
        # 404 Not Found
        headers = TestHelpers.create_auth_headers("test@example.com", "password")
        response = requests.get(f"{BASE_URL}/v1/user/99999", headers=headers)
        if response.status_code == 404:
            TestHelpers.assert_error_response_structure(response.json())
    
    def test_cache_headers_on_health_endpoint(self):
        """Test that health endpoint returns correct cache headers."""
        response = requests.get(f"{BASE_URL}/healthz")
        
        assert response.status_code == 200
        
        # Check required cache headers
        assert "cache-control" in response.headers
        cache_control = response.headers["cache-control"]
        assert "no-cache" in cache_control
        assert "no-store" in cache_control
        assert "must-revalidate" in cache_control
        
        assert "pragma" in response.headers
        assert response.headers["pragma"] == "no-cache"
        
        assert "x-content-type-options" in response.headers
        assert response.headers["x-content-type-options"] == "nosniff"