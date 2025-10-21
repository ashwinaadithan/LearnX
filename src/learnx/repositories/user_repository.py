from typing import Optional
from sqlalchemy import select
import structlog

from learnx.domain.entities import User
from learnx.repositories.base import BaseRepository
from learnx.core.exceptions import ResourceNotFoundError

logger = structlog.get_logger(__name__)


class UserRepository(BaseRepository[User]):
    """Repository for User entities."""
    
    def __init__(self, session_factory: callable):
        super().__init__(User, session_factory)
    
    def get_by_username(self, username: str) -> Optional[User]:
        """Get user by username."""
        session = self._get_session()
        try:
            stmt = select(User).where(User.username == username)
            result = session.execute(stmt)
            return result.scalar_one_or_none()
        finally:
            session.close()
    
    def get_by_email(self, email: str) -> Optional[User]:
        """Get user by email."""
        session = self._get_session()
        try:
            stmt = select(User).where(User.email == email)
            result = session.execute(stmt)
            return result.scalar_one_or_none()
        finally:
            session.close()
    
    def username_exists(self, username: str) -> bool:
        """Check if username exists."""
        return self.get_by_username(username) is not None
    
    def email_exists(self, email: str) -> bool:
        """Check if email exists."""
        if not email:
            return False
        return self.get_by_email(email) is not None
    
    def update_progress(self, user_id: int, xp_gained: int, lesson_completed: bool = False) -> User:
        """Update user progress metrics."""
        session = self._get_session()
        try:
            user = session.get(User, user_id)
            if user is None:
                raise ResourceNotFoundError("User", user_id)
            
            user.total_xp += xp_gained
            if lesson_completed:
                user.lessons_completed += 1
            
            session.commit()
            session.refresh(user)
            return user
        finally:
            session.close()
    
    def update_streak(self, user_id: int, increment: bool = True) -> User:
        """Update user streak."""
        session = self._get_session()
        try:
            user = session.get(User, user_id)
            if user is None:
                raise ResourceNotFoundError("User", user_id)
            
            if increment:
                user.current_streak += 1
                user.longest_streak = max(user.longest_streak, user.current_streak)
            else:
                user.current_streak = 0
            
            session.commit()
            session.refresh(user)
            return user
        finally:
            session.close()