import pytest
import requests
from test_helpers import TestHelpers

BASE_URL = "http://127.0.0.1:8080"

@pytest.mark.integration
@pytest.mark.negative
class TestProductCreationNegative:
    """Negative test cases for product creation."""
    
    def test_create_product_without_authentication(self, valid_product_data):
        """Test product creation fails without authentication."""
        response = requests.post(f"{BASE_URL}/v1/product", json=valid_product_data)
        
        assert response.status_code == 401
        error_data = response.json()
        assert "detail" in error_data
    
    def test_create_product_with_invalid_credentials(self, valid_product_data, auth_headers):
        """Test product creation fails with invalid credentials."""
        headers = auth_headers("fake@example.com", "WrongPassword")
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=valid_product_data)
        
        assert response.status_code == 401
        error_data = response.json()
        assert "detail" in error_data
    
    def test_create_product_missing_name(self, created_user, auth_headers):
        """Test product creation fails with missing name."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        product_data = TestHelpers.create_product_payload()
        del product_data["name"]
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=product_data)
        
        assert response.status_code == 400
        error_data = response.json()
        assert "detail" in error_data
    
    def test_create_product_missing_description(self, created_user, auth_headers):
        """Test product creation fails with missing description."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        product_data = TestHelpers.create_product_payload()
        del product_data["description"]
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=product_data)
        
        assert response.status_code == 400
        error_data = response.json()
        assert "detail" in error_data
    
    def test_create_product_missing_sku(self, created_user, auth_headers):
        """Test product creation fails with missing SKU."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        product_data = TestHelpers.create_product_payload()
        del product_data["sku"]
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=product_data)
        
        assert response.status_code == 400
        error_data = response.json()
        assert "detail" in error_data
    
    def test_create_product_missing_manufacturer(self, created_user, auth_headers):
        """Test product creation fails with missing manufacturer."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        product_data = TestHelpers.create_product_payload()
        del product_data["manufacturer"]
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=product_data)
        
        assert response.status_code == 400
        error_data = response.json()
        assert "detail" in error_data
    
    def test_create_product_missing_quantity(self, created_user, auth_headers):
        """Test product creation fails with missing quantity."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        product_data = TestHelpers.create_product_payload()
        del product_data["quantity"]
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=product_data)
        
        assert response.status_code == 400
        error_data = response.json()
        assert "detail" in error_data
    
    def test_create_product_duplicate_sku(self, created_product, created_user, auth_headers):
        """Test product creation fails with duplicate SKU."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Try to create product with same SKU as existing product
        duplicate_product_data = {
            "name": "Different Product Name",
            "description": "Different description",
            "sku": created_product["sku"],  # Same SKU
            "manufacturer": "Different Manufacturer",
            "quantity": 20
        }
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=duplicate_product_data)
        
        assert response.status_code == 400
        error_data = response.json()
        assert "detail" in error_data
        assert "already exists" in error_data["detail"].lower()
    
    def test_create_product_negative_quantity(self, created_user, auth_headers):
        """Test product creation fails with negative quantity."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        product_data = TestHelpers.create_product_payload(quantity=-5)
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=product_data)
        
        assert response.status_code == 400
        error_data = response.json()
        assert "detail" in error_data
    
    @pytest.mark.parametrize("invalid_type,field_name", [
        (123, "name"),                # Number instead of string
        (None, "description"),        # None value
        ([], "sku"),                  # Array instead of string
        ("invalid", "quantity"),      # String instead of int
    ])
    def test_create_product_invalid_data_types(self, created_user, auth_headers, invalid_type, field_name):
        """Test product creation fails with invalid data types."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        product_data = TestHelpers.create_product_payload()
        product_data[field_name] = invalid_type
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=product_data)
        
        assert response.status_code == 400
    
    def test_create_product_quantity_over_limit(self, created_user, auth_headers):
        """Test product creation fails with quantity over 100."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        product_data = TestHelpers.create_product_payload(
            name="Over Limit Product",
            quantity=101
        )
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=product_data)
        
        assert response.status_code == 400
        error_data = response.json()
        assert "detail" in error_data
        assert "less than or equal to 100" in error_data["detail"]

@pytest.mark.integration
@pytest.mark.negative
class TestProductRetrievalNegative:
    """Negative test cases for product retrieval."""
    
    def test_get_nonexistent_product(self):
        """Test getting non-existent product returns 404."""
        nonexistent_id = 99999
        
        response = requests.get(f"{BASE_URL}/v1/product/{nonexistent_id}")
        
        assert response.status_code == 404
        error_data = response.json()
        assert "detail" in error_data
        assert "not found" in error_data["detail"].lower()
    
    @pytest.mark.parametrize("invalid_id", [
        "abc",      # Non-numeric
        "-1",       # Negative
    ])
    def test_get_product_invalid_id_formats(self, invalid_id):
        """Test product retrieval with invalid ID formats."""
        response = requests.get(f"{BASE_URL}/v1/product/{invalid_id}")
        
        # Should return 400 for invalid format, or 404 for not found
        assert response.status_code in [400, 404]

@pytest.mark.integration
@pytest.mark.negative
class TestProductUpdateNegative:
    """Negative test cases for product updates."""
    
    def test_update_product_without_authentication(self, created_product):
        """Test product update fails without authentication."""
        update_data = TestHelpers.create_product_payload(name="Updated Product")
        
        response = requests.put(f"{BASE_URL}/v1/product/{created_product['id']}", json=update_data)
        
        assert response.status_code == 401
    
    def test_update_product_with_invalid_credentials(self, created_product, auth_headers):
        """Test product update fails with invalid credentials."""
        headers = auth_headers("fake@example.com", "WrongPassword")
        update_data = TestHelpers.create_product_payload(name="Updated Product")
        
        response = requests.put(f"{BASE_URL}/v1/product/{created_product['id']}", headers=headers, json=update_data)
        
        assert response.status_code == 401
    
    def test_update_product_not_owner(self, created_product, created_user_2, auth_headers):
        """Test that non-owner cannot update product."""
        # User 2 tries to update User 1's product
        headers = auth_headers(created_user_2["username"], created_user_2["plain_password"])
        update_data = TestHelpers.create_product_payload(
            name="Hacked Product",
            quantity=99
        )
        
        response = requests.put(f"{BASE_URL}/v1/product/{created_product['id']}", headers=headers, json=update_data)
        
        assert response.status_code == 403
        error_data = response.json()
        assert "detail" in error_data
        assert "own" in error_data["detail"].lower()
    
    def test_update_nonexistent_product(self, created_user, auth_headers):
        """Test updating non-existent product returns 404."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        update_data = TestHelpers.create_product_payload(name="Updated Product")
        nonexistent_id = 99999
        
        response = requests.put(f"{BASE_URL}/v1/product/{nonexistent_id}", headers=headers, json=update_data)
        
        assert response.status_code == 404
    
    def test_update_product_put_missing_required_fields(self, created_product, created_user, auth_headers):
        """Test PUT update fails with missing required fields."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Missing manufacturer field
        incomplete_data = {
            "name": "Updated Product",
            "description": "Updated description",
            "sku": "UPDATED-SKU-004",
            "quantity": 50
        }
        
        response = requests.put(f"{BASE_URL}/v1/product/{created_product['id']}", headers=headers, json=incomplete_data)
        
        assert response.status_code == 400
    
    def test_update_product_duplicate_sku(self, created_product, created_user, auth_headers):
        """Test product update fails when trying to use existing SKU from another product."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Create a second product first
        second_product_data = TestHelpers.create_product_payload(name="Second Product")
        
        create_response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=second_product_data)
        assert create_response.status_code == 201
        second_product = create_response.json()
        
        # Try to update first product with second product's SKU
        update_data = {
            "name": "Updated Product",
            "description": "Updated description",
            "sku": second_product["sku"],  # Duplicate SKU
            "manufacturer": "Updated Manufacturer",
            "quantity": 75
        }
        
        response = requests.put(f"{BASE_URL}/v1/product/{created_product['id']}", headers=headers, json=update_data)
        
        assert response.status_code == 400
        error_data = response.json()
        assert "detail" in error_data
        assert "already exists" in error_data["detail"].lower()
    
    def test_patch_product_empty_payload(self, created_product, created_user, auth_headers):
        """Test PATCH update fails with empty payload."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        empty_data = {}
        
        response = requests.patch(f"{BASE_URL}/v1/product/{created_product['id']}", headers=headers, json=empty_data)
        
        assert response.status_code == 400
        error_data = response.json()
        assert "detail" in error_data
    
    def test_patch_product_negative_quantity(self, created_product, created_user, auth_headers):
        """Test PATCH update fails with negative quantity."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        patch_data = {
            "quantity": -10  # Negative quantity
        }
        
        response = requests.patch(f"{BASE_URL}/v1/product/{created_product['id']}", headers=headers, json=patch_data)
        
        assert response.status_code == 400
        error_data = response.json()
        assert "detail" in error_data

@pytest.mark.integration
@pytest.mark.negative
class TestProductDeletionNegative:
    """Negative test cases for product deletion."""
    
    def test_delete_product_without_authentication(self, created_product):
        """Test product deletion fails without authentication."""
        response = requests.delete(f"{BASE_URL}/v1/product/{created_product['id']}")
        
        assert response.status_code == 401
        error_data = response.json()
        assert "detail" in error_data
    
    def test_delete_product_with_invalid_credentials(self, created_product, auth_headers):
        """Test product deletion fails with invalid credentials."""
        headers = auth_headers("fake@example.com", "WrongPassword")
        
        response = requests.delete(f"{BASE_URL}/v1/product/{created_product['id']}", headers=headers)
        
        assert response.status_code == 401
    
    def test_delete_product_not_owner(self, created_product, created_user_2, auth_headers):
        """Test that non-owner cannot delete product."""
        # User 2 tries to delete User 1's product
        headers = auth_headers(created_user_2["username"], created_user_2["plain_password"])
        
        response = requests.delete(f"{BASE_URL}/v1/product/{created_product['id']}", headers=headers)
        
        assert response.status_code == 403
        error_data = response.json()
        assert "detail" in error_data
        assert "own" in error_data["detail"].lower()
    
    def test_delete_nonexistent_product(self, created_user, auth_headers):
        """Test deleting non-existent product returns 404."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        nonexistent_id = 99999
        
        response = requests.delete(f"{BASE_URL}/v1/product/{nonexistent_id}", headers=headers)
        
        assert response.status_code == 404
        error_data = response.json()
        assert "detail" in error_data
    
    def test_delete_product_twice(self, created_product, created_user, auth_headers):
        """Test that deleting same product twice returns 404 on second attempt."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # First deletion should succeed
        first_response = requests.delete(f"{BASE_URL}/v1/product/{created_product['id']}", headers=headers)
        assert first_response.status_code == 204
        
        # Second deletion should fail with 404
        second_response = requests.delete(f"{BASE_URL}/v1/product/{created_product['id']}", headers=headers)
        assert second_response.status_code == 404

@pytest.mark.integration
@pytest.mark.negative
class TestProductMethodsNegative:
    """Test wrong HTTP methods on product endpoints."""
    
    @pytest.mark.parametrize("method", ["patch", "delete"])
    def test_product_creation_wrong_methods(self, created_user, auth_headers, valid_product_data, method):
        """Test that wrong methods on product creation endpoint fail."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        response = getattr(requests, method)(f"{BASE_URL}/v1/product", headers=headers, json=valid_product_data)
        
        # Should return 405 Method Not Allowed
        assert response.status_code == 405
    
    @pytest.mark.parametrize("method", ["post"])
    def test_product_retrieval_wrong_methods(self, created_product, method):
        """Test that wrong methods on product retrieval endpoint fail."""
        response = getattr(requests, method)(f"{BASE_URL}/v1/product/{created_product['id']}")
        
        # Should return 405 Method Not Allowed  
        assert response.status_code == 405