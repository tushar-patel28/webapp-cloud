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
    
    def test_product_creation_boundary_values(self, created_user, auth_headers):
        """Test product creation with boundary values."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Test with maximum allowed quantity (100)
        max_quantity_data = TestHelpers.create_product_payload(
            name="Max Quantity Product",
            description="Product with maximum quantity",
            quantity=100
        )
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=max_quantity_data)
        assert response.status_code == 201
        
        # Test with zero quantity (minimum valid value)
        zero_quantity_data = TestHelpers.create_product_payload(
            name="Zero Quantity Product",
            description="Product with zero quantity",
            quantity=0
        )
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=zero_quantity_data)
        assert response.status_code == 201
    
    def test_special_characters_in_inputs(self, created_user, auth_headers):
        """Test special characters in various input fields."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        boundary_data = TestHelpers.generate_boundary_test_data()
        
        special_char_data = TestHelpers.create_product_payload(
            name="Product Test Special Chars",
            description=boundary_data["special_characters"]["special_chars"],
            manufacturer="Test Mfg"
        )
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=special_char_data)
        # Should handle special characters gracefully
        assert response.status_code in [201, 400]
    
    def test_whitespace_handling(self, created_user, auth_headers):
        """Test how application handles whitespace in inputs."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        whitespace_data = TestHelpers.create_product_payload(
            name="   Product   With   Spaces   ",
            description="   Description with spaces   ",
            manufacturer="   Spaced Manufacturer   "
        )
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=whitespace_data)
        
        if response.status_code == 201:
            # Verify that spaces were trimmed
            product_data = response.json()
            assert product_data["name"].strip() == product_data["name"]
            assert product_data["sku"].strip() == product_data["sku"]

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
            product_data = {
                "name": f"Product {product_id}",
                "description": f"Product description {product_id}",
                "sku": f"CONCURRENT-{base_sku}",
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
        
        for thread in threads:
            thread.start()
        
        for thread in threads:
            thread.join()
        
        # Only one should succeed (201), others should fail (400)
        assert len(results) == 3
        success_count = sum(1 for _, status in results if status == 201)
        failure_count = sum(1 for _, status in results if status == 400)
        
        assert success_count == 1
        assert failure_count == 2

@pytest.mark.integration
@pytest.mark.edge_case
class TestPerformanceTests:
    """Basic performance tests."""
    
    def test_response_time_user_operations(self, created_user, auth_headers):
        """Test response times for user operations."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Test GET user response time
        start_time = time.time()
        response = requests.get(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers)
        get_time = time.time() - start_time
        
        assert response.status_code == 200
        assert get_time < 2.0, f"GET user took {get_time:.2f} seconds"
        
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
        assert put_time < 3.0, f"PUT user took {put_time:.2f} seconds"
    
    def test_product_operations_response_time(self, created_user, auth_headers):
        """Test response times for product operations."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Test POST product response time
        product_data = TestHelpers.create_product_payload(
            name="Performance Test Product",
            quantity=100
        )
        
        start_time = time.time()
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=product_data)
        create_time = time.time() - start_time
        
        assert response.status_code == 201
        assert create_time < 3.0, f"POST product took {create_time:.2f} seconds"
        
        product_id = response.json()["id"]
        
        # Test GET product response time
        start_time = time.time()
        response = requests.get(f"{BASE_URL}/v1/product/{product_id}")
        get_time = time.time() - start_time
        
        assert response.status_code == 200
        assert get_time < 2.0, f"GET product took {get_time:.2f} seconds"

@pytest.mark.integration
@pytest.mark.edge_case
class TestDataIntegrityTests:
    """Tests to verify data integrity and persistence."""
    
    def test_user_data_persistence_after_creation(self):
        """Test that user data persists correctly after creation."""
        user_data = TestHelpers.create_user_payload(
            first_name="Persist",
            last_name="User"
        )
        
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
        
        # Verify date_added unchanged but date_last_updated changed
        assert updated_product["date_added"] == original_date_added
        assert updated_product["date_last_updated"] != original_date_added
    
    def test_user_product_relationship_integrity(self, created_user, auth_headers):
        """Test that user-product relationship is maintained correctly."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Create a product for the user
        product_data = TestHelpers.create_product_payload(
            name="Relationship Test Product",
            description="Product to test user-product relationship"
        )
        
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