from datetime import datetime, timedelta
from typing import Optional
import bcrypt
from jose import jwt, JWTError
import structlog

from learnx.config import settings
from learnx.repositories.user_repository import UserRepository
from learnx.domain.models import UserProfile, UserCreate
from learnx.core.exceptions import (
    AuthenticationError,
    TokenExpiredError,
    ResourceAlreadyExistsError
)

logger = structlog.get_logger(__name__)


class AuthService:
    """Service for authentication and user management."""
    
    def __init__(self, user_repo: UserRepository, cache):
        self.user_repo = user_repo
        self.cache = cache
    
    async def register(self, user_data: UserCreate) -> tuple[UserProfile, str]:
        """Register new user."""
        logger.info("register_attempt", username=user_data.username)
        
        if self.user_repo.username_exists(user_data.username):
            raise ResourceAlreadyExistsError("User", user_data.username)
        
        if user_data.email and self.user_repo.email_exists(user_data.email):
            raise ResourceAlreadyExistsError("User", user_data.email)
        
        password_hash = self._hash_password(user_data.password)
        
        user = self.user_repo.create(
            username=user_data.username,
            email=user_data.email,
            password_hash=password_hash,
            topic=user_data.topic,
            days=user_data.days,
            minutes_per_day=user_data.minutes_per_day,
            skill_level=user_data.skill_level
        )
        
        token = self._create_access_token(user.id, user.username)
        
        try:
            await self._cache_user_profile(user)
        except Exception as e:
            logger.debug("cache_write_failed", error=str(e))
        
        logger.info("user_registered", user_id=user.id, username=user.username)
        
        profile = UserProfile.model_validate(user)
        return profile, token
    
    async def login(self, username: str, password: str) -> tuple[UserProfile, str]:
        """Authenticate user and generate token."""
        logger.info("login_attempt", username=username)
        
        user = self.user_repo.get_by_username(username)
        if not user:
            raise AuthenticationError("Invalid username or password")
        
        if not self._verify_password(password, user.password_hash):
            raise AuthenticationError("Invalid username or password")
        
        user.last_active = datetime.utcnow()
        self.user_repo.update(user.id, last_active=user.last_active)
        
        token = self._create_access_token(user.id, user.username)
        
        try:
            await self._cache_user_profile(user)
        except Exception as e:
            logger.debug("cache_write_failed", error=str(e))
        
        logger.info("user_logged_in", user_id=user.id, username=user.username)
        
        profile = UserProfile.model_validate(user)
        return profile, token
    
    async def verify_token(self, token: str) -> UserProfile:
        """Verify JWT token and return user profile."""
        try:
            payload = jwt.decode(
                token,
                settings.secret_key,
                algorithms=[settings.jwt_algorithm]
            )
            
            user_id = payload.get("sub")
            if user_id is None:
                raise AuthenticationError("Invalid token payload")
            
            # Try cache - handle mock properly
            try:
                cached = await self.cache.get(f"user:{user_id}")
                # Only use if it's actual string data
                if cached and isinstance(cached, str) and cached != "None":
                    return UserProfile.model_validate_json(cached)
            except Exception as e:
                logger.debug("cache_read_failed", error=str(e))
            
            # Get from database
            user = self.user_repo.get_by_id(int(user_id))
            if not user:
                raise AuthenticationError("User not found")
            
            # Try to cache
            try:
                await self._cache_user_profile(user)
            except Exception as e:
                logger.debug("cache_write_failed", error=str(e))
            
            return UserProfile.model_validate(user)
            
        except JWTError as e:
            logger.warning("token_verification_failed", error=str(e))
            raise TokenExpiredError()
    
    def _hash_password(self, password: str) -> str:
        """Hash password using bcrypt."""
        salt = bcrypt.gensalt(rounds=settings.bcrypt_rounds)
        return bcrypt.hashpw(password.encode(), salt).decode()
    
    def _verify_password(self, password: str, password_hash: str) -> bool:
        """Verify password against hash."""
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    
    def _create_access_token(self, user_id: int, username: str) -> str:
        """Create JWT access token."""
        expire = datetime.utcnow() + timedelta(minutes=settings.jwt_expiration_minutes)
        
        payload = {
            "sub": str(user_id),
            "username": username,
            "exp": expire,
            "iat": datetime.utcnow()
        }
        
        return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)
    
    async def _cache_user_profile(self, user):
        """Cache user profile in Redis."""
        from learnx.config.constants import USER_CACHE_TTL
        profile = UserProfile.model_validate(user)
        await self.cache.set(
            f"user:{user.id}",
            profile.model_dump_json(),
            ttl=USER_CACHE_TTL
        )