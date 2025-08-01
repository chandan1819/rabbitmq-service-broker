"""Exception classes for OSB API error handling."""

from typing import Optional, Dict, Any


class OSBError(Exception):
    """Base exception class for OSB API errors with standardized error handling."""
    
    def __init__(
        self,
        message: str,
        error_code: str,
        http_status: int = 500,
        details: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize OSB error.
        
        Args:
            message: Human-readable error message
            error_code: Machine-readable error code
            http_status: HTTP status code to return
            details: Additional error details
        """
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.http_status = http_status
        self.details = details or {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert error to OSB-compliant error response format."""
        error_response = {
            'error': self.error_code,
            'description': self.message
        }
        
        if self.details:
            error_response.update(self.details)
        
        return error_response
    
    def __str__(self) -> str:
        """String representation of the error."""
        return f"OSBError({self.error_code}): {self.message}"


class InstanceNotFoundError(OSBError):
    """Exception raised when a service instance is not found."""
    
    def __init__(self, instance_id: str):
        super().__init__(
            message=f"Service instance '{instance_id}' not found",
            error_code="InstanceNotFound",
            http_status=404
        )
        self.instance_id = instance_id


class InstanceAlreadyExistsError(OSBError):
    """Exception raised when trying to create an instance that already exists."""
    
    def __init__(self, instance_id: str):
        super().__init__(
            message=f"Service instance '{instance_id}' already exists",
            error_code="InstanceAlreadyExists",
            http_status=409
        )
        self.instance_id = instance_id


class ContainerOperationError(OSBError):
    """Exception raised when Docker container operations fail."""
    
    def __init__(self, operation: str, container_name: str, cause: str):
        super().__init__(
            message=f"Container {operation} failed for '{container_name}': {cause}",
            error_code="ContainerOperationFailed",
            http_status=500,
            details={'operation': operation, 'container_name': container_name, 'cause': cause}
        )
        self.operation = operation
        self.container_name = container_name
        self.cause = cause


class ValidationError(OSBError):
    """Exception raised when request validation fails."""
    
    def __init__(self, field: str, message: str):
        super().__init__(
            message=f"Validation error for field '{field}': {message}",
            error_code="ValidationFailed",
            http_status=400,
            details={'field': field}
        )
        self.field = field


class ServiceUnavailableError(OSBError):
    """Exception raised when the service is temporarily unavailable."""
    
    def __init__(self, message: str = "Service temporarily unavailable"):
        super().__init__(
            message=message,
            error_code="ServiceUnavailable",
            http_status=503
        )