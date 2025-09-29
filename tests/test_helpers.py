import base64
import random
import string
from typing import Dict, Any, Optional

class TestHelpers:
    """Helper utilities for integration tests."""
    
    @staticmethod
    def create_auth_headers(username: str, password: str) -> Dict[str, str]:
        """Create Basic Authentication headers."""
        credentials = f"{username}:{password}"
        encoded_credentials = base64.b64encode(credentials.encode()).decode()
        return {"Authorization": f"Basic {encoded_credentials}"}
    
    @staticmethod
    def generate_random_email() -> str:
        """Generate random valid email address."""
        username = ''.join(random.choices(string.ascii_lowercase, k=8))
        domain = ''.join(random.choices(string.ascii_lowercase, k=6))
        return f"{username}@{domain}.com"
    
    @staticmethod
    def generate_random_string(length: int = 10) -> str:
        """Generate random string of specified length."""
        return ''.join(random.choices(string.ascii_letters + string.digits, k=length))
    
    @staticmethod
    def generate_random_sku() -> str:
        """Generate random SKU for products."""
        return f"SKU-{TestHelpers.generate_random_string(8).upper()}"
    
    @staticmethod
    def create_user_payload(
        username: Optional[str] = None,
        password: Optional[str] = None,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """Create user creation payload with optional overrides."""
        return {
            "username": username or TestHelpers.generate_random_email(),
            "password": password or "SecurePass123",
            "first_name": first_name or "Test",
            "last_name": last_name or "User"
        }
    
    @staticmethod
    def create_product_payload(
        name: Optional[str] = None,
        description: Optional[str] = None,
        sku: Optional[str] = None,
        manufacturer: Optional[str] = None,
        quantity: Optional[int] = None
    ) -> Dict[str, Any]:
        """Create product creation payload with optional overrides."""
        return {
            "name": name or "Test Product",
            "description": description or "Test product description",
            "sku": sku or TestHelpers.generate_random_sku(),
            "manufacturer": manufacturer or "Test Manufacturer",
            "quantity": quantity if quantity is not None else random.randint(1, 100)
        }
    
    @staticmethod
    def assert_user_response_structure(user_data: Dict[str, Any]) -> None:
        """Assert user response has correct structure."""
        required_fields = ["id", "username", "first_name", "last_name", "account_created", "account_updated"]
        forbidden_fields = ["password"]
        
        for field in required_fields:
            assert field in user_data, f"Missing required field: {field}"
        
        for field in forbidden_fields:
            assert field not in user_data, f"Response should not contain field: {field}"
        
        # Check data types
        assert isinstance(user_data["id"], int), "ID should be integer"
        assert isinstance(user_data["username"], str), "Username should be string"
        assert isinstance(user_data["first_name"], str), "First name should be string"
        assert isinstance(user_data["last_name"], str), "Last name should be string"
    
    @staticmethod
    def assert_product_response_structure(product_data: Dict[str, Any]) -> None:
        """Assert product response has correct structure."""
        required_fields = ["id", "name", "description", "sku", "manufacturer", "quantity", 
                          "date_added", "date_last_updated", "owner_user_id"]
        
        for field in required_fields:
            assert field in product_data, f"Missing required field: {field}"
        
        # Check data types
        assert isinstance(product_data["id"], int), "ID should be integer"
        assert isinstance(product_data["name"], str), "Name should be string"
        assert isinstance(product_data["description"], str), "Description should be string"
        assert isinstance(product_data["sku"], str), "SKU should be string"
        assert isinstance(product_data["manufacturer"], str), "Manufacturer should be string"
        assert isinstance(product_data["quantity"], int), "Quantity should be integer"
        assert isinstance(product_data["owner_user_id"], int), "Owner ID should be integer"
        
        # Business rules
        assert product_data["quantity"] >= 0, "Quantity should be non-negative"
    
    @staticmethod
    def assert_error_response_structure(response_data: Dict[str, Any]) -> None:
        """Assert error response has correct structure."""
        assert "detail" in response_data, "Error response should contain 'detail' field"
        assert isinstance(response_data["detail"], str), "Detail should be string"
    
    @staticmethod
    def generate_boundary_test_data() -> Dict[str, Any]:
        """Generate boundary test data for edge cases."""
        return {
            "max_length_strings": {
                "name": "a" * 255,  # Max length for name field
                "description": "a" * 1000,  # Max length for description
                "username": "a" * 240 + "@example.com",  # Long but valid email
                "first_name": "a" * 100,
                "last_name": "a" * 100,
                "manufacturer": "a" * 255,
                "sku": "a" * 100
            },
            "min_length_strings": {
                "name": "a",
                "description": "a", 
                "username": "a@b.co",  # Minimal valid email
                "first_name": "a",
                "last_name": "a",
                "manufacturer": "a",
                "sku": "a"
            },
            "special_characters": {
                "unicode_name": "Prödüct Ñamé 测试",
                "special_chars": "Test!@#$%^&*()_+-=[]{}|;':\",./<>?",
                "emoji": "Product 😀 Test 🎉",
                "spaces": "   Product   With   Spaces   "
            },
            "numeric_boundaries": {
                "zero_quantity": 0,
                "max_quantity": 2147483647,  # Max int32
                "large_quantity": 999999
            }
        }