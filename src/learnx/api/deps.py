from typing import Optional
from fastapi import Depends, HTTPException, status, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import structlog

from learnx.core.container import get_container
from learnx.domain.models import UserProfile
from learnx.core.exceptions import AuthenticationError, TokenExpiredError

logger = structlog.get_logger(__name__)

security = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> UserProfile:
    """
    Dependency to get current authenticated user.
    
    Args:
        credentials: HTTP Bearer token
    
    Returns:
        User profile
    
    Raises:
        HTTPException: If authentication fails
    """
    try:
        container = get_container()
        auth_service = container.get_service("auth")
        
        user = await auth_service.verify_token(credentials.credentials)
        return user
        
    except (AuthenticationError, TokenExpiredError) as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"}
        )


async def check_rate_limit(
    user: UserProfile = Depends(get_current_user),
    x_request_id: Optional[str] = Header(None)
):
    """
    Check rate limit for user.
    
    Args:
        user: Current user
        x_request_id: Optional request ID header
    """
    from learnx.config import settings
    
    container = get_container()
    redis = container.redis
    
    allowed, remaining = await redis.check_rate_limit(
        key=f"user:{user.id}",
        limit=settings.rate_limit_per_user,
        window=settings.rate_limit_window
    )
    
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
            headers={"X-RateLimit-Remaining": "0"}
        )
    
    return {"remaining": remaining}
