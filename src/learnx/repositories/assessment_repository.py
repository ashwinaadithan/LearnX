from typing import List, Optional
from sqlalchemy import select
import structlog

from learnx.domain.entities import Item, UserProgress
from learnx.repositories.base import BaseRepository
from learnx.core.exceptions import ResourceNotFoundError

logger = structlog.get_logger(__name__)


class AssessmentRepository(BaseRepository[Item]):
    """Repository for Item (assessment) entities."""
    
    def __init__(self, session_factory: callable):
        super().__init__(Item, session_factory)
    
    def get_user_items(self, user_id: int, plan_node_id: int) -> List[Item]:
        """Get all assessment items for user and node."""
        session = self._get_session()
        try:
            stmt = (
                select(Item)
                .where(Item.user_id == user_id, Item.plan_node_id == plan_node_id)
                .order_by(Item.created_at)
            )
            result = session.execute(stmt)
            return list(result.scalars().all())
        finally:
            session.close()
    
    def get_incomplete_items(self, user_id: int, plan_node_id: int) -> List[Item]:
        """Get incomplete assessment items."""
        session = self._get_session()
        try:
            stmt = (
                select(Item)
                .where(
                    Item.user_id == user_id,
                    Item.plan_node_id == plan_node_id,
                    Item.submitted_at.is_(None)
                )
            )
            result = session.execute(stmt)
            return list(result.scalars().all())
        finally:
            session.close()
    
    def submit_answer(
        self,
        item_id: int,
        user_answer: str,
        is_correct: bool,
        score: float,
        feedback: str,
        time_spent: Optional[int] = None
    ) -> Item:
        """Submit answer and update item."""
        session = self._get_session()
        try:
            item = session.get(Item, item_id)
            if item is None:
                raise ResourceNotFoundError("Item", item_id)
            
            item.user_answer = user_answer
            item.is_correct = is_correct
            item.score = score
            item.feedback = feedback
            item.attempts += 1
            if time_spent:
                item.time_spent_seconds = time_spent
            
            from datetime import datetime
            item.submitted_at = datetime.utcnow()
            
            session.commit()
            session.refresh(item)
            logger.info("item_answer_submitted", item_id=item_id, correct=is_correct)
            return item
        finally:
            session.close()
    
    def create_items(self, items_data: List[dict]) -> List[Item]:
        """Create multiple assessment items."""
        session = self._get_session()
        try:
            items = [Item(**data) for data in items_data]
            session.add_all(items)
            session.commit()
            for item in items:
                session.refresh(item)
            logger.info("assessment_items_created", count=len(items))
            return items
        except Exception as e:
            session.rollback()
            logger.error("assessment_items_creation_failed", error=str(e))
            raise
        finally:
            session.close()
    
    def get_user_progress(self, user_id: int, plan_node_id: int) -> Optional[UserProgress]:
        """Get user progress for a node."""
        session = self._get_session()
        try:
            stmt = select(UserProgress).where(
                UserProgress.user_id == user_id,
                UserProgress.plan_node_id == plan_node_id
            )
            result = session.execute(stmt)
            return result.scalar_one_or_none()
        finally:
            session.close()
    
    def update_user_progress(self, user_id: int, plan_node_id: int, **kwargs) -> UserProgress:
        """Update or create user progress."""
        session = self._get_session()
        try:
            progress = self.get_user_progress(user_id, plan_node_id)
            
            if progress is None:
                progress = UserProgress(user_id=user_id, plan_node_id=plan_node_id, **kwargs)
                session.add(progress)
            else:
                for key, value in kwargs.items():
                    setattr(progress, key, value)
            
            session.commit()
            session.refresh(progress)
            logger.info("user_progress_updated", user_id=user_id, plan_node_id=plan_node_id)
            return progress
        finally:
            session.close()
