from fastapi import APIRouter, Depends, status
import structlog

from learnx.api.deps import get_current_user
from learnx.domain.schemas import (
    RegisterRequest,
    RegisterResponse,
    LoginRequest,
    LoginResponse
)
from learnx.domain.models import UserProfile, UserCreate
from learnx.core.container import get_container

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register(request: RegisterRequest):
    """
    Register new user.
    
    Creates a new user account and returns JWT token.
    """
    logger.info("register_request", username=request.username)
    
    container = get_container()
    auth_service = container.get_service("auth")
    
    user_data = UserCreate(**request.model_dump())
    profile, token = await auth_service.register(user_data)
    
    return RegisterResponse(
        ok=True,
        user_id=profile.id,
        token=token,
        message="Registration successful"
    )


@router.post("/login", response_model=LoginResponse)
async def login(request: LoginRequest):
    """
    Login user.
    
    Authenticate user and return JWT token.
    """
    logger.info("login_request", username=request.username)
    
    container = get_container()
    auth_service = container.get_service("auth")
    
    profile, token = await auth_service.login(request.username, request.password)
    
    return LoginResponse(
        ok=True,
        user_id=profile.id,
        token=token,
        message="Login successful"
    )


@router.get("/me", response_model=UserProfile)
async def get_current_user_profile(
    current_user: UserProfile = Depends(get_current_user)
):
    """Get current user profile."""
    return current_user