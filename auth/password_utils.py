import bcrypt

class PasswordUtils:
    """Utilities for BCrypt password hashing and verification."""
    
    @staticmethod
    def hash_password(plain_password: str) -> str:
        """
        Hash a plaintext password using BCrypt with salt.
        
        Args:
            plain_password: The plaintext password to hash
            
        Returns:
            str: The hashed password with salt
        """
        # Generate salt and hash password
        salt = bcrypt.gensalt()
        hashed_password = bcrypt.hashpw(plain_password.encode('utf-8'), salt)
        
        # Return as string (bcrypt returns bytes)
        return hashed_password.decode('utf-8')
    
    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """
        Verify a plaintext password against a hashed password.
        
        Args:
            plain_password: The plaintext password to verify
            hashed_password: The stored hashed password
            
        Returns:
            bool: True if password matches, False otherwise
        """
        try:
            # Verify password
            return bcrypt.checkpw(
                plain_password.encode('utf-8'), 
                hashed_password.encode('utf-8')
            )
        except Exception:
            # If any error occurs during verification, return False
            return False
    
    @staticmethod
    def is_password_strong(password: str) -> tuple[bool, list[str]]:
        """
        Check if password meets minimum security requirements.
        
        Args:
            password: The password to validate
            
        Returns:
            tuple: (is_valid, list_of_errors)
        """
        errors = []
        
        if len(password) < 8:
            errors.append("Password must be at least 8 characters long")
        
        if not any(c.isupper() for c in password):
            errors.append("Password must contain at least one uppercase letter")
        
        if not any(c.islower() for c in password):
            errors.append("Password must contain at least one lowercase letter")
        
        if not any(c.isdigit() for c in password):
            errors.append("Password must contain at least one digit")
              
        return len(errors) == 0, errors

# Convenience functions for easy import
def hash_password(plain_password: str) -> str:
    """Hash a plaintext password."""
    return PasswordUtils.hash_password(plain_password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against hashed password."""
    return PasswordUtils.verify_password(plain_password, hashed_password)

def is_password_strong(password: str) -> tuple[bool, list[str]]:
    """Check password strength."""
    return PasswordUtils.is_password_strong(password)