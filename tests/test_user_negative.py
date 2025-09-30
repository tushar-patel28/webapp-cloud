import pytest
import requests
from test_helpers import TestHelpers

BASE_URL = "http://127.0.0.1:8080"

@pytest.mark.integration
@pytest.mark.negative
class TestUserCreationNegative:
    """Negative test cases for user creation."""
    
    def test_create_user_missing_username(self):
        """Test user creation fails with missing username."""
        user_data = {
            "password": "SecurePass123",
            "first_name": "John",
            "last_name": "Doe"
        }
        
        response = requests.post(f"{BASE_URL}/v1/user", json=user_data)
        
        assert response.status_code == 400
        error_data = response.json()
        assert "detail" in error_data
    
    def test_create_user_missing_password(self):
        """Test user creation fails with missing password."""
        user_data = {
            "username": "john.doe@example.com",
            "first_name": "John",
            "last_name": "Doe"
        }
        
        response = requests.post(f"{BASE_URL}/v1/user", json=user_data)
        
        assert response.status_code == 400
        error_data = response.json()
        assert "detail" in error_data
    
    def test_create_user_missing_first_name(self):
        """Test user creation fails with missing first_name."""
        user_data = {
            "username": "john.doe@example.com",
            "password": "SecurePass123",
            "last_name": "Doe"
        }
        
        response = requests.post(f"{BASE_URL}/v1/user", json=user_data)
        
        assert response.status_code == 400
        error_data = response.json()
        assert "detail" in error_data
    
    def test_create_user_missing_last_name(self):
        """Test user creation fails with missing last_name."""
        user_data = {
            "username": "john.doe@example.com",
            "password": "SecurePass123",
            "first_name": "John"
        }
        
        response = requests.post(f"{BASE_URL}/v1/user", json=user_data)
        
        assert response.status_code == 400
        error_data = response.json()
        assert "detail" in error_data
    
    @pytest.mark.parametrize("invalid_email", [
        "invalid-email",              # No @ symbol
        "@example.com",               # No local part
        "",                           # Empty string
        "test space@example.com"      # Space in email
    ])
    def test_create_user_invalid_email_formats(self, invalid_email):
        """Test user creation fails with invalid email formats."""
        user_data = {
            "username": invalid_email,
            "password": "SecurePass123",
            "first_name": "John",
            "last_name": "Doe"
        }
        
        response = requests.post(f"{BASE_URL}/v1/user", json=user_data)
        
        assert response.status_code == 400
        error_data = response.json()
        assert "detail" in error_data
    
    def test_create_duplicate_user(self, created_user):
        """Test user creation fails with duplicate email."""
        # Try to create user with same email as existing user
        duplicate_user_data = {
            "username": created_user["username"],
            "password": "DifferentPass456",
            "first_name": "Different",
            "last_name": "User"
        }
        
        response = requests.post(f"{BASE_URL}/v1/user", json=duplicate_user_data)
        
        assert response.status_code == 400
        error_data = response.json()
        assert "detail" in error_data
        assert "already exists" in error_data["detail"].lower()
    
    @pytest.mark.parametrize("invalid_type,field_name", [
        (123, "username"),            # Number instead of string
        (None, "password"),           # None value
        ([], "first_name"),           # Array instead of string
        ({}, "last_name"),            # Object instead of string
    ])
    def test_create_user_invalid_data_types(self, invalid_type, field_name):
        """Test user creation fails with invalid data types."""
        user_data = {
            "username": "test@example.com",
            "password": "SecurePass123",
            "first_name": "John",
            "last_name": "Doe"
        }
        user_data[field_name] = invalid_type
        
        response = requests.post(f"{BASE_URL}/v1/user", json=user_data)
        
        assert response.status_code == 400

@pytest.mark.integration
@pytest.mark.negative
class TestUserRetrievalNegative:
    """Negative test cases for user retrieval."""
    
    def test_get_user_without_authentication(self, created_user):
        """Test user retrieval fails without authentication."""
        response = requests.get(f"{BASE_URL}/v1/user/{created_user['id']}")
        
        assert response.status_code == 401
        error_data = response.json()
        assert "detail" in error_data
    
    def test_get_user_with_invalid_credentials(self, created_user, auth_headers):
        """Test user retrieval fails with invalid credentials."""
        headers = auth_headers(created_user["username"], "WrongPassword")
        
        response = requests.get(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers)
        
        assert response.status_code == 401
        error_data = response.json()
        assert "detail" in error_data
    
    def test_get_user_access_other_user_data(self, created_user, created_user_2, auth_headers):
        """Test user cannot access another user's data."""
        # User 1 tries to access User 2's data
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        response = requests.get(f"{BASE_URL}/v1/user/{created_user_2['id']}", headers=headers)
        
        assert response.status_code == 403
        error_data = response.json()
        assert "detail" in error_data
        assert "access your own" in error_data["detail"].lower()
    
    def test_get_nonexistent_user(self, created_user, auth_headers):
        """Test getting non-existent user returns 404."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        nonexistent_id = 99999
        
        response = requests.get(f"{BASE_URL}/v1/user/{nonexistent_id}", headers=headers)
        
        assert response.status_code == 404
        error_data = response.json()
        assert "detail" in error_data
        assert "not found" in error_data["detail"].lower()
    
    @pytest.mark.parametrize("invalid_id", [
        "abc",      # Non-numeric string
        "-1",       # Negative number
    ])
    def test_get_user_invalid_id_formats(self, created_user, auth_headers, invalid_id):
        """Test user retrieval with invalid ID formats."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        response = requests.get(f"{BASE_URL}/v1/user/{invalid_id}", headers=headers)
        
        # Should return 400 for invalid format, or 404 for not found
        assert response.status_code in [400, 404]

@pytest.mark.integration
@pytest.mark.negative
class TestUserUpdateNegative:
    """Negative test cases for user updates."""
    
    def test_update_user_without_authentication(self, created_user):
        """Test user update fails without authentication."""
        update_data = {
            "username": "updated@example.com",
            "password": "NewPass123",
            "first_name": "Updated",
            "last_name": "User"
        }
        
        response = requests.put(f"{BASE_URL}/v1/user/{created_user['id']}", json=update_data)
        
        assert response.status_code == 401
    
    def test_update_user_with_invalid_credentials(self, created_user, auth_headers):
        """Test user update fails with invalid credentials."""
        headers = auth_headers(created_user["username"], "WrongPassword")
        update_data = {
            "username": "updated@example.com",
            "password": "NewPass123",
            "first_name": "Updated",
            "last_name": "User"
        }
        
        response = requests.put(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers, json=update_data)
        
        assert response.status_code == 401
    
    def test_update_other_user_data(self, created_user, created_user_2, auth_headers):
        """Test user cannot update another user's data."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        update_data = {
            "username": "hacked@example.com",
            "password": "HackerPass123",
            "first_name": "Hacked",
            "last_name": "User"
        }
        
        response = requests.put(f"{BASE_URL}/v1/user/{created_user_2['id']}", headers=headers, json=update_data)
        
        assert response.status_code == 403
        error_data = response.json()
        assert "detail" in error_data
    
    def test_update_nonexistent_user(self, created_user, auth_headers):
        """Test updating non-existent user returns 404."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        update_data = {
            "username": "updated@example.com",
            "password": "NewPass123",
            "first_name": "Updated",
            "last_name": "User"
        }
        nonexistent_id = 99999
        
        response = requests.put(f"{BASE_URL}/v1/user/{nonexistent_id}", headers=headers, json=update_data)
        
        assert response.status_code == 404
    
    def test_update_user_missing_required_fields(self, created_user, auth_headers):
        """Test user update fails with missing required fields (PUT requires all fields)."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Missing password field
        incomplete_data = {
            "username": "updated@example.com",
            "first_name": "Updated",
            "last_name": "User"
        }
        
        response = requests.put(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers, json=incomplete_data)
        
        assert response.status_code == 400
    
    def test_update_user_duplicate_email(self, created_user, created_user_2, auth_headers):
        """Test user update fails when trying to use another user's email."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        # Try to update to user_2's email
        update_data = {
            "username": created_user_2["username"],  # Duplicate email
            "password": "NewPass123",
            "first_name": "Updated",
            "last_name": "User"
        }
        
        response = requests.put(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers, json=update_data)
        
        assert response.status_code == 400
        error_data = response.json()
        assert "detail" in error_data
        assert "already registered" in error_data["detail"].lower()
    
    @pytest.mark.parametrize("invalid_email", [
        "invalid-email",              # No @ symbol
        "@example.com",               # No local part
    ])
    def test_update_user_invalid_email_format(self, created_user, auth_headers, invalid_email):
        """Test user update fails with invalid email format."""
        headers = auth_headers(created_user["username"], created_user["plain_password"])
        
        update_data = {
            "username": invalid_email,
            "password": "NewPass123",
            "first_name": "Updated",
            "last_name": "User"
        }
        
        response = requests.put(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers, json=update_data)
        
        assert response.status_code == 400

@pytest.mark.integration
@pytest.mark.negative
class TestUserAuthenticationNegative:
    """Negative test cases for authentication."""
    
    def test_authentication_invalid_email(self, auth_headers):
        """Test authentication fails with non-existent email."""
        headers = auth_headers("nonexistent@example.com", "AnyPassword")
        
        response = requests.get(f"{BASE_URL}/v1/user/1", headers=headers)
        
        assert response.status_code == 401
    
    def test_authentication_malformed_header(self, created_user):
        """Test authentication fails with malformed Authorization header."""
        headers = {"Authorization": "Basic InvalidBase64"}
        
        response = requests.get(f"{BASE_URL}/v1/user/{created_user['id']}", headers=headers)
        assert response.status_code == 401