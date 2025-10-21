from typing import Optional, List
from sqlalchemy import select
import structlog

from learnx.domain.entities import LessonChunk
from learnx.repositories.base import BaseRepository
from learnx.core.exceptions import ResourceNotFoundError

logger = structlog.get_logger(__name__)


class LessonRepository(BaseRepository[LessonChunk]):
    """Repository for LessonChunk entities."""
    
    def __init__(self, session_factory: callable):
        super().__init__(LessonChunk, session_factory)
    
    def get_chunks_by_node(self, plan_node_id: int) -> List[LessonChunk]:
        """Get all chunks for a plan node."""
        session = self._get_session()
        try:
            stmt = (
                select(LessonChunk)
                .where(LessonChunk.plan_node_id == plan_node_id)
                .order_by(LessonChunk.chunk_index)
            )
            result = session.execute(stmt)
            return list(result.scalars().all())
        finally:
            session.close()
    
    def get_pending_embeddings(self, limit: int = 100) -> List[LessonChunk]:
        """Get chunks pending embedding."""
        session = self._get_session()
        try:
            stmt = (
                select(LessonChunk)
                .where(LessonChunk.embedding_status == "pending")
                .limit(limit)
            )
            result = session.execute(stmt)
            return list(result.scalars().all())
        finally:
            session.close()
    
    def create_chunks(self, chunks_data: List[dict]) -> List[LessonChunk]:
        """Create multiple lesson chunks."""
        session = self._get_session()
        try:
            chunks = [LessonChunk(**data) for data in chunks_data]
            session.add_all(chunks)
            session.commit()
            for chunk in chunks:
                session.refresh(chunk)
            logger.info("lesson_chunks_created", count=len(chunks))
            return chunks
        except Exception as e:
            session.rollback()
            logger.error("lesson_chunks_creation_failed", error=str(e))
            raise
        finally:
            session.close()
    
    def update_embedding_status(
        self,
        chunk_id: int,
        status: str,
        batch_id: Optional[str] = None,
        error: Optional[str] = None
    ) -> LessonChunk:
        """Update chunk embedding status."""
        session = self._get_session()
        try:
            chunk = session.get(LessonChunk, chunk_id)
            if chunk is None:
                raise ResourceNotFoundError("LessonChunk", chunk_id)
            
            chunk.embedding_status = status
            if batch_id:
                chunk.embedding_batch_id = batch_id
            if error:
                chunk.embedding_error = error
            
            session.commit()
            session.refresh(chunk)
            return chunk
        finally:
            session.close()
    
    def delete_chunks_by_node(self, plan_node_id: int) -> int:
        """Delete all chunks for a plan node."""
        session = self._get_session()
        try:
            stmt = select(LessonChunk).where(LessonChunk.plan_node_id == plan_node_id)
            result = session.execute(stmt)
            chunks = list(result.scalars().all())
            
            for chunk in chunks:
                session.delete(chunk)
            
            session.commit()
            logger.info("lesson_chunks_deleted", plan_node_id=plan_node_id, count=len(chunks))
            return len(chunks)
        finally:
            session.close()