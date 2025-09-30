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
    
    def test_user_creation_boundary_values(self):
        """Test user creation with boundary values."""
        boundary_data = TestHelpers.generate_boundary_test_data()
        
        # Test with maximum length strings
        import random
        import string
        suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
        
        max_user_data = {
            "username": f"testmax{suffix}@example.com",  # Use reasonable email
            "password": "SecurePass123",
            "first_name": boundary_data["max_length_strings"]["first_name"][:100],  # Limit to reasonable size
            "last_name": boundary_data["max_length_strings"]["last_name"][:100]     # Limit to reasonable size
        }
        
        response = requests.post(f"{BASE_URL}/v1/user", json=max_user_data)
        # Should succeed or fail gracefully based on your DB constraints
        assert response.status_code in [201, 400]
        
        # Test with minimum length strings
        suffix2 = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
        
        min_user_data = {
            "username": f"min{suffix2}@b.co",
            "password": "SecurePass123",
            "first_name": boundary_data["min_length_strings"]["first_name"],
            "last_name": boundary_data["min_length_strings"]["last_name"]
        }
        
        response = requests.post(f"{BASE_URL}/v1/user", json=min_user_data)
        assert response.status_code in [201, 400]
    
    def test_product_creation_boundary_values(self, created_user, auth_headers):
        """Test product creation with boundary values."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        boundary_data = TestHelpers.generate_boundary_test_data()
        
        import random
        import string
        
        # Test with maximum allowed quantity (100)
        suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        
        max_quantity_data = {
            "name": "Max Quantity Product",
            "description": "Product with maximum quantity",
            "sku": f"MAX-QTY-{suffix}",
            "manufacturer": "Max Manufacturer",
            "quantity": 100  # Use max allowed (≤100)
        }
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=max_quantity_data)
        # Should succeed with quantity = 100
        assert response.status_code == 201
        
        # Test with zero quantity (minimum valid value)
        suffix2 = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        
        zero_quantity_data = {
            "name": "Zero Quantity Product",
            "description": "Product with zero quantity",
            "sku": f"ZERO-QTY-{suffix2}",
            "manufacturer": "Zero Manufacturer",
            "quantity": boundary_data["numeric_boundaries"]["zero_quantity"]
        }
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=zero_quantity_data)
        assert response.status_code == 201  # Zero should be valid
    
    def test_special_characters_in_inputs(self, created_user, auth_headers):
        """Test special characters in various input fields."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        boundary_data = TestHelpers.generate_boundary_test_data()
        
        import random
        import string
        suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        
        # Test with special characters
        special_char_data = {
            "name": "Product Test Special Chars",  # Use simple name
            "description": boundary_data["special_characters"]["special_chars"],
            "sku": f"SPECIAL-{suffix}",
            "manufacturer": "Test Mfg",  # Use simple manufacturer
            "quantity": 10
        }
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=special_char_data)
        # Should handle special characters gracefully
        assert response.status_code in [201, 400]
    
    def test_whitespace_handling(self, created_user, auth_headers):
        """Test how application handles whitespace in inputs."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        import random
        import string
        suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        
        # Test with leading/trailing spaces
        whitespace_data = {
            "name": "   Product   With   Spaces   ",
            "description": "   Description with spaces   ",
            "sku": f"   SPACE-{suffix}   ",
            "manufacturer": "   Spaced Manufacturer   ",
            "quantity": 10
        }
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=whitespace_data)
        
        if response.status_code == 201:
            # Verify that spaces were trimmed
            product_data = response.json()
            assert product_data["name"].strip() == product_data["name"]
            assert product_data["sku"].strip() == product_data["sku"]

@pytest.mark.integration
@pytest.mark.edge_case
class TestConcurrencyTests:
    """Basic concurrency and performance tests."""
    
    def test_concurrent_user_creation(self):
        """Test concurrent user creation attempts."""
        results = []
        
        def create_user(user_id):
            import random
            import string
            suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
            
            user_data = {
                "username": f"concurrent{user_id}{suffix}@example.com",
                "password": "SecurePass123",
                "first_name": f"User{user_id}",
                "last_name": "Concurrent"
            }
            
            response = requests.post(f"{BASE_URL}/v1/user", json=user_data)
            results.append((user_id, response.status_code))
        
        # Create 5 concurrent user creation requests
        threads = []
        for i in range(5):
            thread = threading.Thread(target=create_user, args=(i,))
            threads.append(thread)
        
        # Start all threads
        for thread in threads:
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Check results - all should succeed since they have unique emails
        assert len(results) == 5
        success_count = sum(1 for _, status in results if status == 201)
        assert success_count == 5  # All should succeed
    
    def test_concurrent_product_creation_same_sku(self, created_user, auth_headers):
        """Test concurrent product creation with same SKU (should prevent duplicates)."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        results = []
        
        import random
        import string
        base_sku = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
        
        def create_product_with_same_sku(product_id):
            product_data = {
                "name": f"Product {product_id}",
                "description": f"Product description {product_id}",
                "sku": f"CONCURRENT-{base_sku}",  # Same base SKU for all
                "manufacturer": f"Manufacturer {product_id}",
                "quantity": 10
            }
            
            response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=product_data)
            results.append((product_id, response.status_code))
        
        # Create 3 concurrent requests with same SKU
        threads = []
        for i in range(3):
            thread = threading.Thread(target=create_product_with_same_sku, args=(i,))
            threads.append(thread)
        
        # Start all threads
        for thread in threads:
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Check results - only one should succeed (201), others should fail (400)
        assert len(results) == 3
        success_count = sum(1 for _, status in results if status == 201)
        failure_count = sum(1 for _, status in results if status == 400)
        
        assert success_count == 1  # Only one should succeed
        assert failure_count == 2  # Two should fail due to duplicate SKU
    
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
        
        # Start all threads
        for thread in threads:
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
    
    def test_multiple_health_checks_performance(self):
        """Test multiple health check requests for basic performance."""
        start_time = time.time()
        
        # Make 10 health check requests
        for _ in range(10):
            response = requests.get(f"{BASE_URL}/healthz")
            assert response.status_code == 200
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # Each request should complete in reasonable time (less than 5 seconds total)
        assert total_time < 5.0, f"10 health checks took {total_time:.2f} seconds, which is too slow"
    
    def test_response_time_user_operations(self, created_user, auth_headers):
        """Test response times for user operations."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Test GET user response time
        start_time = time.time()
        response = requests.get(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers)
        get_time = time.time() - start_time
        
        assert response.status_code == 200
        assert get_time < 2.0, f"GET user took {get_time:.2f} seconds, which is too slow"
        
        # Test PUT user response time
        update_data = {
            "username": created_user["username"],
            "password": "NewPassword123",
            "first_name": "Updated",
            "last_name": "User"
        }
        
        start_time = time.time()
        response = requests.put(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers, json=update_data)
        put_time = time.time() - start_time
        
        assert response.status_code == 204
        assert put_time < 3.0, f"PUT user took {put_time:.2f} seconds, which is too slow"
    
    def test_product_operations_response_time(self, created_user, auth_headers):
        """Test response times for product operations."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        import random
        import string
        suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        
        # Test POST product response time
        product_data = {
            "name": "Performance Test Product",
            "description": "Product for performance testing",
            "sku": f"PERF-TEST-{suffix}",
            "manufacturer": "Performance Manufacturer",
            "quantity": 100
        }
        
        start_time = time.time()
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=product_data)
        create_time = time.time() - start_time
        
        assert response.status_code == 201
        assert create_time < 3.0, f"POST product took {create_time:.2f} seconds, which is too slow"
        
        product = response.json()
        product_id = product["id"]
        
        # Test GET product response time (public endpoint)
        start_time = time.time()
        response = requests.get(f"{BASE_URL}/v1/product/{product_id}")
        get_time = time.time() - start_time
        
        assert response.status_code == 200
        assert get_time < 2.0, f"GET product took {get_time:.2f} seconds, which is too slow"

@pytest.mark.integration
@pytest.mark.edge_case
class TestDataIntegrityTests:
    """Tests to verify data integrity and persistence."""
    
    def test_user_data_persistence_after_creation(self):
        """Test that user data persists correctly after creation."""
        import random
        import string
        suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
        
        user_data = {
            "username": f"persistence{suffix}@example.com",
            "password": "PersistenceTest123",
            "first_name": "Persist",
            "last_name": "User"
        }
        
        # Create user
        create_response = requests.post(f"{BASE_URL}/v1/user", json=user_data)
        assert create_response.status_code == 201
        
        created_user_data = create_response.json()
        user_id = created_user_data["id"]
        
        # Retrieve user and verify data matches
        headers = TestHelpers.create_auth_headers(user_data["username"], user_data["password"])
        get_response = requests.get(f"{BASE_URL}/v1/user/{user_id}", headers=headers)
        
        assert get_response.status_code == 200
        retrieved_user = get_response.json()
        
        # Verify all fields match
        assert retrieved_user["username"] == user_data["username"].lower()
        assert retrieved_user["first_name"] == user_data["first_name"]
        assert retrieved_user["last_name"] == user_data["last_name"]
        assert retrieved_user["id"] == user_id
        
        # Verify timestamps are present and valid
        assert "account_created" in retrieved_user
        assert "account_updated" in retrieved_user
    
    def test_product_data_persistence_after_updates(self, created_product, created_user, auth_headers):
        """Test that product updates don't affect unmodified fields."""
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
        
        response = requests.patch(f"{BASE_URL}/v1/product/{created_product['id']}", headers=headers, json=patch_data)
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
        
        # Verify date_added hasn't changed but date_last_updated has
        assert updated_product["date_added"] == original_date_added
        assert updated_product["date_last_updated"] != original_date_added
    
    def test_database_constraints_sku_uniqueness(self, created_user, auth_headers):
        """Test that SKU uniqueness constraint is enforced at database level."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        import random
        import string
        suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        
        # Create first product
        first_product_data = {
            "name": "First Product",
            "description": "First product description",
            "sku": f"UNIQUE-CONSTRAINT-{suffix}",
            "manufacturer": "First Manufacturer",
            "quantity": 10
        }
        
        first_response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=first_product_data)
        assert first_response.status_code == 201
        
        # Try to create second product with same SKU
        second_product_data = {
            "name": "Second Product",
            "description": "Second product description",
            "sku": f"UNIQUE-CONSTRAINT-{suffix}",  # Same SKU
            "manufacturer": "Second Manufacturer",
            "quantity": 20
        }
        
        second_response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=second_product_data)
        assert second_response.status_code == 400
        
        error_data = second_response.json()
        assert "detail" in error_data
        assert "already exists" in error_data["detail"].lower()
    
    def test_user_product_relationship_integrity(self, created_user, auth_headers):
        """Test that user-product relationship is maintained correctly."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        import random
        import string
        suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        
        # Create a product for the user
        product_data = {
            "name": "Relationship Test Product",
            "description": "Product to test user-product relationship",
            "sku": f"RELATIONSHIP-{suffix}",
            "manufacturer": "Relationship Manufacturer",
            "quantity": 10
        }
        
        create_response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=product_data)
        assert create_response.status_code == 201
        
        product = create_response.json()
        
        # Verify the relationship exists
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
    
    def test_content_type_headers(self, created_user, auth_headers):
        """Test that responses have correct Content-Type headers."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Test JSON responses have application/json content-type
        response = requests.get(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers)
        assert response.status_code == 200
        assert response.headers.get("content-type", "").startswith("application/json")
        
        # Test empty responses (204) don't have content-type or have correct one
        update_data = {
            "username": created_user["username"],
            "password": "NewPassword123",
            "first_name": "Updated",
            "last_name": "User"
        }
        
        update_response = requests.put(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers, json=update_data)
        assert update_response.status_code == 204
        # 204 responses should have empty body
        assert len(update_response.content) == 0
    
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
        """Test that all error responses have consistent format."""
        # Test various error conditions and verify they all have 'detail' field
        error_responses = []
        
        # 400 Bad Request
        response = requests.post(f"{BASE_URL}/v1/user", json={"invalid": "data"})
        if response.status_code == 400:
            error_responses.append(response.json())
        
        # 401 Unauthorized
        response = requests.get(f"{BASE_URL}/v1/user/1")
        if response.status_code == 401:
            error_responses.append(response.json())
        
        # 404 Not Found
        response = requests.get(f"{BASE_URL}/v1/user/99999", 
                              headers={"Authorization": "Basic dGVzdEBleGFtcGxlLmNvbTpwYXNzd29yZA=="})
        if response.status_code == 404:
            error_responses.append(response.json())
        
        # All error responses should have consistent structure
        for error_response in error_responses:
            TestHelpers.assert_error_response_structure(error_response)
    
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