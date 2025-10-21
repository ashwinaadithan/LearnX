from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
import time
import structlog

from learnx.core.exceptions import LearnXException

logger = structlog.get_logger(__name__)


class LoggingMiddleware(BaseHTTPMiddleware):
    """Middleware for request/response logging."""
    
    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        
        # Log request
        logger.info(
            "request_start",
            method=request.method,
            path=request.url.path,
            client=request.client.host if request.client else None
        )
        
        response = await call_next(request)
        
        # Calculate duration
        duration = time.time() - start_time
        
        # Log response
        logger.info(
            "request_complete",
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=int(duration * 1000)
        )
        
        # Add headers
        response.headers["X-Process-Time"] = str(duration)
        
        return response


class ExceptionHandlerMiddleware(BaseHTTPMiddleware):
    """Middleware for centralized exception handling."""
    
    async def dispatch(self, request: Request, call_next):
        try:
            return await call_next(request)
        except LearnXException as e:
            logger.warning(
                "business_exception",
                error_code=e.code.value,
                message=e.message,
                path=request.url.path
            )
            return JSONResponse(
                status_code=self._get_status_code(e),
                content=e.to_dict()
            )
        except Exception as e:
            logger.error(
                "unhandled_exception",
                error=str(e),
                path=request.url.path,
                exc_info=True
            )
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={
                    "error": {
                        "code": "INTERNAL_ERROR",
                        "message": "An internal error occurred",
                        "details": {}
                    }
                }
            )
    
    def _get_status_code(self, exception: LearnXException) -> int:
        """Map exception to HTTP status code."""
        from learnx.core.exceptions import ErrorCode
        
        mapping = {
            ErrorCode.INVALID_CREDENTIALS: status.HTTP_401_UNAUTHORIZED,
            ErrorCode.TOKEN_EXPIRED: status.HTTP_401_UNAUTHORIZED,
            ErrorCode.INSUFFICIENT_PERMISSIONS: status.HTTP_403_FORBIDDEN,
            ErrorCode.RESOURCE_NOT_FOUND: status.HTTP_404_NOT_FOUND,
            ErrorCode.RESOURCE_ALREADY_EXISTS: status.HTTP_409_CONFLICT,
            ErrorCode.RESOURCE_CONFLICT: status.HTTP_409_CONFLICT,
            ErrorCode.VALIDATION_ERROR: status.HTTP_422_UNPROCESSABLE_ENTITY,
            ErrorCode.RATE_LIMIT_EXCEEDED: status.HTTP_429_TOO_MANY_REQUESTS,
            ErrorCode.MODEL_UNAVAILABLE: status.HTTP_503_SERVICE_UNAVAILABLE,
        }
        
        return mapping.get(exception.code, status.HTTP_500_INTERNAL_SERVER_ERROR)

