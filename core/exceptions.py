import logging
from fastapi import HTTPException, status
from sqlalchemy.exc import (
    DisconnectionError, 
    OperationalError, 
    DatabaseError,
    InterfaceError
)
import asyncpg

logger = logging.getLogger(__name__)

class ServiceUnavailableError(HTTPException):
    """Custom exception for service unavailable (503) errors."""
    def __init__(self, detail: str = "Service Unavailable"):
        super().__init__(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=detail,
        )

def is_database_connection_error(exception: Exception) -> bool:
    """
    Check if the exception is related to database connectivity issues.
    
    Args:
        exception: The exception to check
        
    Returns:
        bool: True if it's a database connection error, False otherwise
    """
    # SQLAlchemy database connection errors
    if isinstance(exception, (DisconnectionError, OperationalError, InterfaceError)):
        return True
    
    # AsyncPG specific connection errors
    if isinstance(exception, (
        asyncpg.ConnectionDoesNotExistError,
        asyncpg.ConnectionFailureError,
        asyncpg.InterfaceError,
        ConnectionRefusedError,
        OSError
    )):
        return True
    
    # Check error message for common database connection issues
    error_msg = str(exception).lower()
    connection_errors = [
        "connection refused",
        "connection failed",
        "connection terminated",
        "server closed the connection",
        "database is not available",
        "could not connect to server",
        "connection timed out",
        "no route to host",
        "network is unreachable"
    ]
    
    return any(error in error_msg for error in connection_errors)

def handle_database_error(exception: Exception) -> None:
    """
    Handle database errors by raising appropriate HTTP exceptions.
    
    Args:
        exception: The original exception
        
    Raises:
        ServiceUnavailableError: If it's a database connection issue
        HTTPException: Re-raises the original exception if not a connection issue
    """
    if is_database_connection_error(exception):
        logger.error(f"Database connection error: {exception}")
        raise ServiceUnavailableError("Service temporarily unavailable")
    
    # If it's not a connection error, let the original exception propagate
    raise exception