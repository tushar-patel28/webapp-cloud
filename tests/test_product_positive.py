import pytest
import requests
from test_helpers import TestHelpers

BASE_URL = "http://127.0.0.1:8080"

@pytest.mark.integration
@pytest.mark.positive
class TestProductCreationPositive:
    """Positive test cases for product creation."""
    
    def test_create_product_success(self, created_user, auth_headers, valid_product_data, assert_status_code, assert_json_response):
        """Test successful product creation with valid data."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=valid_product_data)
        
        # Assert status code
        assert_status_code(response, 201)
        
        # Assert response structure and content
        product_data = assert_json_response(response, ["id", "name", "description", "sku", "manufacturer", "quantity", "date_added", "date_last_updated", "owner_user_id"])
        
        # Validate response data
        TestHelpers.assert_product_response_structure(product_data)
        
        # Check that returned data matches input
        assert product_data["name"] == valid_product_data["name"]
        assert product_data["description"] == valid_product_data["description"]
        assert product_data["sku"] == valid_product_data["sku"]
        assert product_data["manufacturer"] == valid_product_data["manufacturer"]
        assert product_data["quantity"] == valid_product_data["quantity"]
        assert product_data["owner_user_id"] == created_user["id"]
        
        # Check that timestamps exist and are valid
        assert product_data["date_added"] is not None
        assert product_data["date_last_updated"] is not None
    
    def test_create_product_with_different_valid_inputs(self, created_user, auth_headers):
        """Test product creation with different valid input combinations."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        test_cases = [
            TestHelpers.create_product_payload(
                name="MacBook Pro M3",
                description="Latest MacBook Pro with M3 chip and advanced features",
                manufacturer="Apple Inc",
                quantity=25
            ),
            TestHelpers.create_product_payload(
                name="Dell XPS 13",
                description="Ultra-portable laptop with high-resolution display",
                manufacturer="Dell Technologies",
                quantity=15
            ),
            TestHelpers.create_product_payload(
                name="Gaming Mouse Pro",
                description="High-precision gaming mouse with RGB lighting",
                manufacturer="Razer Inc",
                quantity=100
            )
        ]
        
        for product_data in test_cases:
            response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=product_data)
            
            assert response.status_code == 201
            response_data = response.json()
            
            assert response_data["name"] == product_data["name"]
            assert response_data["description"] == product_data["description"]
            assert response_data["sku"] == product_data["sku"]
            assert response_data["manufacturer"] == product_data["manufacturer"]
            assert response_data["quantity"] == product_data["quantity"]
            assert response_data["owner_user_id"] == created_user["id"]
    
    def test_create_product_zero_quantity(self, created_user, auth_headers):
        """Test product creation with zero quantity (should be valid)."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        product_data = TestHelpers.create_product_payload(
            name="Out of Stock Item",
            description="Product currently out of stock",
            quantity=0
        )
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=product_data)
        
        assert response.status_code == 201
        response_data = response.json()
        assert response_data["quantity"] == 0
    
    def test_create_product_max_quantity(self, created_user, auth_headers):
        """Test product creation with maximum allowed quantity."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        product_data = TestHelpers.create_product_payload(
            name="Bulk Item",
            description="High-volume inventory item",
            manufacturer="Mass Manufacturer",
            quantity=100
        )
        
        response = requests.post(f"{BASE_URL}/v1/product", headers=headers, json=product_data)
        
        assert response.status_code == 201
        response_data = response.json()
        assert response_data["quantity"] == 100

@pytest.mark.integration
@pytest.mark.positive
class TestProductRetrievalPositive:
    """Positive test cases for product retrieval."""
    
    def test_get_product_by_id_success(self, created_product):
        """Test successful retrieval of product by ID (public endpoint)."""
        response = requests.get(f"{BASE_URL}/v1/product/{created_product['id']}")
        
        assert response.status_code == 200
        
        product_data = response.json()
        TestHelpers.assert_product_response_structure(product_data)
        
        # Check returned data matches created product
        assert product_data["id"] == created_product["id"]
        assert product_data["name"] == created_product["name"]
        assert product_data["description"] == created_product["description"]
        assert product_data["sku"] == created_product["sku"]
        assert product_data["manufacturer"] == created_product["manufacturer"]
        assert product_data["quantity"] == created_product["quantity"]
        assert product_data["owner_user_id"] == created_product["owner_user_id"]

@pytest.mark.integration
@pytest.mark.positive
class TestProductUpdatePositive:
    """Positive test cases for product updates."""
    
    def test_update_product_put_success(self, created_product, created_user, auth_headers):
        """Test successful product update using PUT (complete replacement)."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        update_data = TestHelpers.create_product_payload(
            name="Updated Product Name",
            description="Updated product description with new features",
            manufacturer="Updated Manufacturer Inc",
            quantity=75
        )
        
        response = requests.put(f"{BASE_URL}/v1/product/{created_product['id']}", headers=headers, json=update_data)
        
        # Should return 204 No Content
        assert response.status_code == 204
        assert response.content == b""
        
        # Verify the update by retrieving the product
        get_response = requests.get(f"{BASE_URL}/v1/product/{created_product['id']}")
        assert get_response.status_code == 200
        
        updated_product = get_response.json()
        assert updated_product["name"] == update_data["name"]
        assert updated_product["description"] == update_data["description"]
        assert updated_product["sku"] == update_data["sku"]
        assert updated_product["manufacturer"] == update_data["manufacturer"]
        assert updated_product["quantity"] == update_data["quantity"]
        
        # Date should be updated
        assert updated_product["date_last_updated"] != created_product["date_last_updated"]
    
    def test_update_product_patch_success(self, created_product, created_user, auth_headers):
        """Test successful product update using PATCH (partial update)."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Only update name and quantity
        patch_data = {
            "name": "Partially Updated Product",
            "quantity": 75
        }
        
        response = requests.patch(f"{BASE_URL}/v1/product/{created_product['id']}", headers=headers, json=patch_data)
        
        # Should return 204 No Content
        assert response.status_code == 204
        assert response.content == b""
        
        # Verify the partial update
        get_response = requests.get(f"{BASE_URL}/v1/product/{created_product['id']}")
        assert get_response.status_code == 200
        
        updated_product = get_response.json()
        
        # Updated fields
        assert updated_product["name"] == patch_data["name"]
        assert updated_product["quantity"] == patch_data["quantity"]
        
        # Unchanged fields
        assert updated_product["description"] == created_product["description"]
        assert updated_product["sku"] == created_product["sku"]
        assert updated_product["manufacturer"] == created_product["manufacturer"]
    
    def test_update_product_patch_single_field(self, created_product, created_user, auth_headers):
        """Test updating single field with PATCH."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Only update description
        patch_data = {
            "description": "New description for the product"
        }
        
        response = requests.patch(f"{BASE_URL}/v1/product/{created_product['id']}", headers=headers, json=patch_data)
        
        assert response.status_code == 204
        
        # Verify only description was updated
        get_response = requests.get(f"{BASE_URL}/v1/product/{created_product['id']}")
        updated_product = get_response.json()
        
        assert updated_product["description"] == patch_data["description"]
        assert updated_product["name"] == created_product["name"]  # Unchanged
        assert updated_product["sku"] == created_product["sku"]    # Unchanged

@pytest.mark.integration
@pytest.mark.positive
class TestProductDeletionPositive:
    """Positive test cases for product deletion."""
    
    def test_delete_product_success(self, created_product, created_user, auth_headers):
        """Test successful product deletion."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        response = requests.delete(f"{BASE_URL}/v1/product/{created_product['id']}", headers=headers)
        
        # Should return 204 No Content
        assert response.status_code == 204
        assert response.content == b""
        
        # Verify product is deleted by trying to retrieve it
        get_response = requests.get(f"{BASE_URL}/v1/product/{created_product['id']}")
        assert get_response.status_code == 404