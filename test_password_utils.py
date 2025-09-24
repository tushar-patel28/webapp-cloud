#!/usr/bin/env python3
"""
Temporary test file to verify password hashing works correctly.
Run this file to test the password utilities.
Delete this file after testing.
"""

import sys
import os

# Add the project root to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from auth.password_utils import hash_password, verify_password, is_password_strong

def test_password_hashing():
    """Test password hashing and verification."""
    print("Testing Password Hashing Utilities...")
    print("-" * 40)
    
    # Test password hashing
    plain_password = "MySecurePassword123"
    print(f"Original password: {plain_password}")
    
    # Hash the password
    hashed = hash_password(plain_password)
    print(f"Hashed password: {hashed}")
    print(f"Hash length: {len(hashed)} characters")
    
    # Verify correct password
    is_valid = verify_password(plain_password, hashed)
    print(f"Correct password verification: {is_valid}")
    
    # Verify incorrect password
    wrong_password = "WrongPassword123"
    is_invalid = verify_password(wrong_password, hashed)
    print(f"Wrong password verification: {is_invalid}")
    
    # Test password strength
    weak_password = "123"
    strong_password = "MyStrongPass123"
    
    is_strong_weak, errors_weak = is_password_strong(weak_password)
    print(f"\nWeak password '{weak_password}' is strong: {is_strong_weak}")
    if errors_weak:
        for error in errors_weak:
            print(f"  - {error}")
    
    is_strong_strong, errors_strong = is_password_strong(strong_password)
    print(f"\nStrong password '{strong_password}' is strong: {is_strong_strong}")
    if errors_strong:
        for error in errors_strong:
            print(f"  - {error}")
    
    # Test hash uniqueness (same password should produce different hashes due to salt)
    hash1 = hash_password(plain_password)
    hash2 = hash_password(plain_password)
    print(f"\nHash uniqueness test:")
    print(f"Hash 1: {hash1[:50]}...")
    print(f"Hash 2: {hash2[:50]}...")
    print(f"Hashes are different (good!): {hash1 != hash2}")
    print(f"Both verify correctly: {verify_password(plain_password, hash1) and verify_password(plain_password, hash2)}")

if __name__ == "__main__":
    test_password_hashing()