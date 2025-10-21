import pytest
from unittest.mock import Mock, AsyncMock

from learnx.services.auth_service import AuthService
from learnx.domain.models import UserCreate
from learnx.core.exceptions import AuthenticationError, ResourceAlreadyExistsError


@pytest.fixture
def auth_service():
    """Create auth service with mocked dependencies."""
    user_repo = Mock()
    cache = AsyncMock()
    return AuthService(user_repo, cache)


@pytest.mark.asyncio
async def test_register_success(auth_service, mock_user):
    """Test successful user registration."""
    auth_service.user_repo.username_exists.return_value = False
    auth_service.user_repo.email_exists.return_value = False
    auth_service.user_repo.create.return_value = Mock(**mock_user)
    
    user_data = UserCreate(
        username="testuser",
        password="password123",
        topic="Python",
        days=30,
        minutes_per_day=60
    )
    
    profile, token = await auth_service.register(user_data)
    
    assert profile.username == "testuser"
    assert token is not None
    assert len(token) > 0


@pytest.mark.asyncio
async def test_register_duplicate_username(auth_service):
    """Test registration with duplicate username."""
    auth_service.user_repo.username_exists.return_value = True
    
    user_data = UserCreate(
        username="existing",
        password="password123",
        topic="Python",
        days=30,
        minutes_per_day=60
    )
    
    with pytest.raises(ResourceAlreadyExistsError):
        await auth_service.register(user_data)
