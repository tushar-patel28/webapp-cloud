#!/usr/bin/env python3
"""
Temporary test file to verify Basic Authentication utilities.
Run this file to test the auth functions.
Delete this file after testing.
"""

import asyncio
import sys
import os

# Add the project root to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from auth.basic_auth import validate_email, parse_basic_auth_header
import base64

def test_email_validation():
    """Test email validation function."""
    print("Testing Email Validation...")
    print("-" * 30)
    
    valid_emails = [
        "user@example.com",
        "test.user@domain.org",
        "user123@test-domain.com",
        "first.last+tag@example.co.uk"
    ]
    
    invalid_emails = [
        "invalid-email",
        "@domain.com",
        "user@",
        "user.domain.com",
        "user@.com",
        ""
    ]
    
    print("Valid emails:")
    for email in valid_emails:
        result = validate_email(email)
        print(f"  {email:<30} -> {result}")
    
    print("\nInvalid emails:")
    for email in invalid_emails:
        result = validate_email(email)
        print(f"  {email:<30} -> {result}")

def test_basic_auth_header_parsing():
    """Test Basic Auth header parsing."""
    print("\n\nTesting Basic Auth Header Parsing...")
    print("-" * 40)
    
    # Test valid header
    email = "user@example.com"
    password = "mypassword123"
    
    # Create Basic Auth header manually
    credentials = f"{email}:{password}"
    encoded = base64.b64encode(credentials.encode('utf-8')).decode('utf-8')
    auth_header = f"Basic {encoded}"
    
    print(f"Original credentials: {email}:{password}")
    print(f"Encoded header: {auth_header}")
    
    # Parse it back
    parsed = parse_basic_auth_header(auth_header)
    if parsed:
        parsed_email, parsed_password = parsed
        print(f"Parsed email: {parsed_email}")
        print(f"Parsed password: {parsed_password}")
        print(f"Parsing successful: {parsed_email == email and parsed_password == password}")
    else:
        print("Parsing failed!")
    
    # Test invalid headers
    print("\nTesting invalid headers:")
    invalid_headers = [
        "Bearer token123",  # Wrong type
        "Basic invalid",    # Invalid base64
        "Basic " + base64.b64encode("no-colon".encode()).decode(),  # No colon
        "",  # Empty
    ]
    
    for header in invalid_headers:
        result = parse_basic_auth_header(header)
        print(f"  '{header[:30]:<30}' -> {result}")

if __name__ == "__main__":
    test_email_validation()
    test_basic_auth_header_parsing()