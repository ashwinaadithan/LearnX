from typing import Any, Optional, Dict
from enum import Enum


class ErrorCode(str, Enum):
    """Standardized error codes for API responses."""
    # Authentication & Authorization
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    TOKEN_EXPIRED = "TOKEN_EXPIRED"
    INSUFFICIENT_PERMISSIONS = "INSUFFICIENT_PERMISSIONS"
    
    # Resource errors
    RESOURCE_NOT_FOUND = "RESOURCE_NOT_FOUND"
    RESOURCE_ALREADY_EXISTS = "RESOURCE_ALREADY_EXISTS"
    RESOURCE_CONFLICT = "RESOURCE_CONFLICT"
    
    # Validation errors
    VALIDATION_ERROR = "VALIDATION_ERROR"
    INVALID_STATE_TRANSITION = "INVALID_STATE_TRANSITION"
    SCHEMA_VIOLATION = "SCHEMA_VIOLATION"
    
    # LLM & Model errors
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
    MODEL_TIMEOUT = "MODEL_TIMEOUT"
    MODEL_DEGRADED = "MODEL_DEGRADED"
    GENERATION_FAILED = "GENERATION_FAILED"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    
    # Infrastructure errors
    DATABASE_ERROR = "DATABASE_ERROR"
    CACHE_ERROR = "CACHE_ERROR"
    VECTOR_STORE_ERROR = "VECTOR_STORE_ERROR"
    QUEUE_ERROR = "QUEUE_ERROR"
    
    # Rate limiting
    RATE_LIMIT_EXCEEDED = "RATE_LIMIT_EXCEEDED"
    QUOTA_EXCEEDED = "QUOTA_EXCEEDED"
    
    # Business logic
    INVALID_OPERATION = "INVALID_OPERATION"
    PRECONDITION_FAILED = "PRECONDITION_FAILED"
    
    # System errors
    INTERNAL_ERROR = "INTERNAL_ERROR"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"


class LearnXException(Exception):
    """Base exception for all custom exceptions."""
    
    def __init__(
        self,
        message: str,
        code: ErrorCode,
        details: Optional[Dict[str, Any]] = None,
        recovery_hint: Optional[str] = None,
    ):
        self.message = message
        self.code = code
        self.details = details or {}
        self.recovery_hint = recovery_hint
        super().__init__(self.message)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert exception to API response format."""
        return {
            "error": {
                "code": self.code.value,
                "message": self.message,
                "details": self.details,
                "recovery_hint": self.recovery_hint,
            }
        }


# Authentication & Authorization Exceptions
class AuthenticationError(LearnXException):
    """Raised when authentication fails."""
    def __init__(self, message: str = "Authentication failed", details: Optional[Dict] = None):
        super().__init__(
            message=message,
            code=ErrorCode.INVALID_CREDENTIALS,
            details=details,
            recovery_hint="Please check your credentials and try again."
        )


class TokenExpiredError(LearnXException):
    """Raised when JWT token has expired."""
    def __init__(self):
        super().__init__(
            message="Authentication token has expired",
            code=ErrorCode.TOKEN_EXPIRED,
            recovery_hint="Please login again to get a new token."
        )


class InsufficientPermissionsError(LearnXException):
    """Raised when user lacks required permissions."""
    def __init__(self, required_permission: str):
        super().__init__(
            message=f"Insufficient permissions. Required: {required_permission}",
            code=ErrorCode.INSUFFICIENT_PERMISSIONS,
            details={"required_permission": required_permission},
            recovery_hint="Contact an administrator for access."
        )


# Resource Exceptions
class ResourceNotFoundError(LearnXException):
    """Raised when a requested resource doesn't exist."""
    def __init__(self, resource_type: str, resource_id: Any):
        super().__init__(
            message=f"{resource_type} not found: {resource_id}",
            code=ErrorCode.RESOURCE_NOT_FOUND,
            details={"resource_type": resource_type, "resource_id": str(resource_id)},
            recovery_hint="Verify the resource ID and try again."
        )


class ResourceAlreadyExistsError(LearnXException):
    """Raised when attempting to create a duplicate resource."""
    def __init__(self, resource_type: str, identifier: str):
        super().__init__(
            message=f"{resource_type} already exists: {identifier}",
            code=ErrorCode.RESOURCE_ALREADY_EXISTS,
            details={"resource_type": resource_type, "identifier": identifier},
            recovery_hint="Use a different identifier or update the existing resource."
        )


class ResourceConflictError(LearnXException):
    """Raised when a resource operation conflicts with current state."""
    def __init__(self, message: str, current_state: str, attempted_operation: str):
        super().__init__(
            message=message,
            code=ErrorCode.RESOURCE_CONFLICT,
            details={"current_state": current_state, "attempted_operation": attempted_operation},
            recovery_hint="Wait for the current operation to complete before retrying."
        )


# Validation Exceptions
class ValidationError(LearnXException):
    """Raised when input validation fails."""
    def __init__(self, message: str, field: Optional[str] = None, value: Any = None):
        details = {}
        if field:
            details["field"] = field
        if value is not None:
            details["value"] = str(value)
        
        super().__init__(
            message=message,
            code=ErrorCode.VALIDATION_ERROR,
            details=details,
            recovery_hint="Check the input format and try again."
        )


class InvalidStateTransitionError(LearnXException):
    """Raised when attempting an invalid state transition."""
    def __init__(self, from_state: str, to_state: str, reason: Optional[str] = None):
        message = f"Invalid state transition: {from_state} -> {to_state}"
        if reason:
            message += f". Reason: {reason}"
        
        super().__init__(
            message=message,
            code=ErrorCode.INVALID_STATE_TRANSITION,
            details={"from_state": from_state, "to_state": to_state, "reason": reason},
            recovery_hint="Ensure the resource is in the correct state before retrying."
        )


class SchemaViolationError(LearnXException):
    """Raised when data doesn't match expected schema."""
    def __init__(self, message: str, schema_name: str, violations: list):
        super().__init__(
            message=message,
            code=ErrorCode.SCHEMA_VIOLATION,
            details={"schema": schema_name, "violations": violations},
            recovery_hint="Ensure data matches the expected schema."
        )


# LLM & Model Exceptions
class ModelUnavailableError(LearnXException):
    """Raised when model endpoint is unavailable."""
    def __init__(self, model_name: str, reason: Optional[str] = None):
        message = f"Model unavailable: {model_name}"
        if reason:
            message += f". Reason: {reason}"
        
        super().__init__(
            message=message,
            code=ErrorCode.MODEL_UNAVAILABLE,
            details={"model": model_name, "reason": reason},
            recovery_hint="The request has been queued and will be processed when the model is available."
        )


class ModelTimeoutError(LearnXException):
    """Raised when model request times out."""
    def __init__(self, model_name: str, timeout_seconds: int):
        super().__init__(
            message=f"Model request timed out after {timeout_seconds}s: {model_name}",
            code=ErrorCode.MODEL_TIMEOUT,
            details={"model": model_name, "timeout": timeout_seconds},
            recovery_hint="Try again or the request will be processed asynchronously."
        )


class ModelDegradedError(LearnXException):
    """Raised when model is degraded due to circuit breaker."""
    def __init__(self, model_name: str, retry_after: int):
        super().__init__(
            message=f"Model is temporarily degraded: {model_name}",
            code=ErrorCode.MODEL_DEGRADED,
            details={"model": model_name, "retry_after": retry_after},
            recovery_hint=f"Model is recovering. Retry after {retry_after} seconds."
        )


class GenerationFailedError(LearnXException):
    """Raised when content generation fails."""
    def __init__(self, agent_type: str, reason: str, can_retry: bool = True):
        super().__init__(
            message=f"Generation failed for {agent_type}: {reason}",
            code=ErrorCode.GENERATION_FAILED,
            details={"agent": agent_type, "reason": reason, "can_retry": can_retry},
            recovery_hint="Retry the operation" if can_retry else "Manual intervention required."
        )


class ValidationFailedError(LearnXException):
    """Raised when content validation fails."""
    def __init__(self, validation_type: str, errors: list, corrected_available: bool = False):
        super().__init__(
            message=f"Validation failed: {validation_type}",
            code=ErrorCode.VALIDATION_FAILED,
            details={
                "validation_type": validation_type,
                "errors": errors,
                "corrected_available": corrected_available
            },
            recovery_hint="Review validation errors and correct the input."
        )


# Infrastructure Exceptions
class DatabaseError(LearnXException):
    """Raised when database operations fail."""
    def __init__(self, operation: str, original_error: Optional[Exception] = None):
        super().__init__(
            message=f"Database error during {operation}",
            code=ErrorCode.DATABASE_ERROR,
            details={"operation": operation, "original_error": str(original_error) if original_error else None},
            recovery_hint="Check database connectivity and retry."
        )


class CacheError(LearnXException):
    """Raised when cache operations fail."""
    def __init__(self, operation: str, key: Optional[str] = None):
        super().__init__(
            message=f"Cache error during {operation}",
            code=ErrorCode.CACHE_ERROR,
            details={"operation": operation, "key": key},
            recovery_hint="Operation will proceed without cache."
        )


class VectorStoreError(LearnXException):
    """Raised when vector store operations fail."""
    def __init__(self, operation: str, collection: str, reason: Optional[str] = None):
        super().__init__(
            message=f"Vector store error: {operation} on {collection}",
            code=ErrorCode.VECTOR_STORE_ERROR,
            details={"operation": operation, "collection": collection, "reason": reason},
            recovery_hint="Vector search may be degraded. Retry or check system status."
        )


class QueueError(LearnXException):
    """Raised when queue operations fail."""
    def __init__(self, operation: str, queue_name: Optional[str] = None):
        super().__init__(
            message=f"Queue error: {operation}",
            code=ErrorCode.QUEUE_ERROR,
            details={"operation": operation, "queue": queue_name},
            recovery_hint="Background tasks may be delayed. Check queue health."
        )


# Rate Limiting Exceptions
class RateLimitExceededError(LearnXException):
    """Raised when rate limit is exceeded."""
    def __init__(self, limit: int, window: int, retry_after: int):
        super().__init__(
            message=f"Rate limit exceeded: {limit} requests per {window}s",
            code=ErrorCode.RATE_LIMIT_EXCEEDED,
            details={"limit": limit, "window": window, "retry_after": retry_after},
            recovery_hint=f"Retry after {retry_after} seconds."
        )


class QuotaExceededError(LearnXException):
    """Raised when usage quota is exceeded."""
    def __init__(self, quota_type: str, limit: int, used: int):
        super().__init__(
            message=f"{quota_type} quota exceeded: {used}/{limit}",
            code=ErrorCode.QUOTA_EXCEEDED,
            details={"quota_type": quota_type, "limit": limit, "used": used},
            recovery_hint="Upgrade your plan or wait for quota reset."
        )


# Business Logic Exceptions
class InvalidOperationError(LearnXException):
    """Raised when operation is not allowed."""
    def __init__(self, operation: str, reason: str):
        super().__init__(
            message=f"Invalid operation: {operation}. {reason}",
            code=ErrorCode.INVALID_OPERATION,
            details={"operation": operation, "reason": reason},
            recovery_hint="Check operation requirements and try again."
        )


class PreconditionFailedError(LearnXException):
    """Raised when operation preconditions are not met."""
    def __init__(self, message: str, missing_conditions: list):
        super().__init__(
            message=message,
            code=ErrorCode.PRECONDITION_FAILED,
            details={"missing_conditions": missing_conditions},
            recovery_hint="Ensure all preconditions are met before retrying."
        )


# System Exceptions
class InternalError(LearnXException):
    """Raised for unexpected internal errors."""
    def __init__(self, message: str = "An internal error occurred", context: Optional[Dict] = None):
        super().__init__(
            message=message,
            code=ErrorCode.INTERNAL_ERROR,
            details=context or {},
            recovery_hint="This error has been logged. Please try again later."
        )


class ServiceUnavailableError(LearnXException):
    """Raised when service is temporarily unavailable."""
    def __init__(self, service_name: str, retry_after: int = 60):
        super().__init__(
            message=f"Service temporarily unavailable: {service_name}",
            code=ErrorCode.SERVICE_UNAVAILABLE,
            details={"service": service_name, "retry_after": retry_after},
            recovery_hint=f"Service is recovering. Retry after {retry_after} seconds."
        )
