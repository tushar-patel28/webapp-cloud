import pytest
import requests
from test_helpers import TestHelpers

BASE_URL = "http://127.0.0.1:8080"

@pytest.mark.integration
@pytest.mark.positive
class TestUserCreationPositive:
    """Positive test cases for user creation."""
    
    def test_create_user_success(self, valid_user_data, assert_status_code, assert_json_response):
        """Test successful user creation with valid data."""
        response = requests.post(f"{BASE_URL}/v1/user", json=valid_user_data)
        
        # Assert status code
        assert_status_code(response, 201)
        
        # Assert response structure and content
        user_data = assert_json_response(response, ["id", "username", "first_name", "last_name", "account_created", "account_updated"])
        
        # Validate response data
        TestHelpers.assert_user_response_structure(user_data)
        
        # Check that returned data matches input
        assert user_data["username"] == valid_user_data["username"].lower()
        assert user_data["first_name"] == valid_user_data["first_name"]
        assert user_data["last_name"] == valid_user_data["last_name"]
        
        # Ensure password is not returned
        assert "password" not in user_data
        
        # Check that timestamps exist and are valid
        assert user_data["account_created"] is not None
        assert user_data["account_updated"] is not None
    
    def test_create_user_with_different_valid_inputs(self):
        """Test user creation with different valid input combinations."""
        import random
        import string
        
        # Generate unique suffixes for each test case
        def generate_unique_email(base_name):
            suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
            return f"{base_name}{suffix}@example.com"
        
        test_cases = [
            {
                "username": generate_unique_email("alice.wonder"),
                "password": "AlicePass123!",
                "first_name": "Alice",
                "last_name": "Wonder"
            },
            {
                "username": generate_unique_email("bob.builder").upper(),  # Uppercase email
                "password": "BobSecure456@",
                "first_name": "Bob",
                "last_name": "Builder"
            },
            {
                "username": generate_unique_email("charlie.brown"),
                "password": "CharliePass789#",
                "first_name": "Charlie",
                "last_name": "Brown"
            },
            {
                "username": generate_unique_email("diana.prince").replace("@example.com", "@example-test.org"),
                "password": "WonderWoman2023!",
                "first_name": "Diana",
                "last_name": "Prince"
            }
        ]
        
        for user_data in test_cases:
            response = requests.post(f"{BASE_URL}/v1/user", json=user_data)
            
            assert response.status_code == 201, f"Failed to create user: {response.text}"
            response_data = response.json()
            
            # Username should be lowercased
            assert response_data["username"] == user_data["username"].lower()
            assert response_data["first_name"] == user_data["first_name"]
            assert response_data["last_name"] == user_data["last_name"]
    
    def test_create_user_case_insensitive_email(self):
        """Test that email addresses are handled case-insensitively."""
        import random
        import string
        
        # Generate unique email
        suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
        user_data = {
            "username": f"Test.User{suffix}@EXAMPLE.COM",
            "password": "TestPass123",
            "first_name": "Test",
            "last_name": "User"
        }
        
        response = requests.post(f"{BASE_URL}/v1/user", json=user_data)
        
        assert response.status_code == 201, f"Failed to create user: {response.text}"
        response_data = response.json()
        
        # Should be stored in lowercase
        assert response_data["username"] == user_data["username"].lower()

@pytest.mark.integration
@pytest.mark.positive
class TestUserRetrievalPositive:
    """Positive test cases for user retrieval."""
    
    def test_get_user_by_id_success(self, created_user, auth_headers):
        """Test successful retrieval of user by ID."""
        # Create auth headers for the created user - use dictionary syntax
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        response = requests.get(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers)
        
        assert response.status_code == 200
        
        user_data = response.json()
        TestHelpers.assert_user_response_structure(user_data)
        
        # Check returned data matches created user
        assert user_data["id"] == created_user["id"]
        assert user_data["username"] == created_user["username"]
        assert user_data["first_name"] == created_user["first_name"]
        assert user_data["last_name"] == created_user["last_name"]
        
        # Ensure password is not returned
        assert "password" not in user_data

@pytest.mark.integration
@pytest.mark.positive
class TestUserUpdatePositive:
    """Positive test cases for user updates."""
    
    def test_update_user_success(self, created_user, auth_headers):
        """Test successful user update."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Generate unique email for update
        import random
        import string
        suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
        
        update_data = {
            "username": f"updated{suffix}@example.com",
            "password": "NewSecurePass456",
            "first_name": "Updated",
            "last_name": "Name"
        }
        
        response = requests.put(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers, json=update_data)
        
        # Should return 204 No Content
        assert response.status_code == 204
        assert response.content == b""
        
        # Verify the update by retrieving the user with new credentials
        new_headers = auth_headers(update_data["username"], update_data["password"])
        get_response = requests.get(f"{BASE_URL}/v1/user/{created_user['id']}", headers=new_headers)
        
        assert get_response.status_code == 200
        updated_user = get_response.json()
        
        assert updated_user["username"] == update_data["username"].lower()
        assert updated_user["first_name"] == update_data["first_name"]
        assert updated_user["last_name"] == update_data["last_name"]
        
        # Account updated timestamp should have changed
        assert updated_user["account_updated"] != created_user["account_updated"]
    
    def test_update_user_partial_fields(self, created_user, auth_headers):
        """Test updating user with all fields (PUT requires all fields)."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Update only some fields but provide all required fields
        update_data = {
            "username": created_user["username"],  # Keep same
            "password": "NewPassword123",          # Change password
            "first_name": "NewFirstName",          # Change first name
            "last_name": created_user["last_name"] # Keep same
        }
        
        response = requests.put(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers, json=update_data)
        
        assert response.status_code == 204
        
        # Verify changes with new password
        new_headers = auth_headers(created_user["username"], update_data["password"])
        get_response = requests.get(f"{BASE_URL}/v1/user/{created_user['id']}", headers=new_headers)
        
        assert get_response.status_code == 200
        updated_user = get_response.json()
        
        assert updated_user["first_name"] == "NewFirstName"
        assert updated_user["last_name"] == created_user["last_name"]  # Unchanged
    
@pytest.mark.integration
@pytest.mark.positive
class TestUserAuthenticationPositive:
    """Positive test cases for user authentication."""
    
    def test_valid_authentication(self, created_user, auth_headers):
        """Test successful authentication with valid credentials."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        response = requests.get(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers)
        
        assert response.status_code == 200
        assert response.json()["id"] == created_user["id"]
    
    def test_authentication_case_insensitive_email(self, created_user, auth_headers):
        """Test authentication works with different email casing."""
        # Try authentication with uppercase email
        uppercase_email = created_user["username"].upper()
        headers = auth_headers(uppercase_email, created_user["plain_password"])
        
        response = requests.get(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers)
        
        assert response.status_code == 200
        assert response.json()["id"] == created_user["id"]