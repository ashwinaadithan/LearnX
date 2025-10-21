from typing import Generic, TypeVar, Type, Optional, List, Any, Dict
from sqlalchemy.orm import Session
from sqlalchemy import select, update, delete
import structlog

from learnx.core.exceptions import DatabaseError, ResourceNotFoundError

logger = structlog.get_logger(__name__)

T = TypeVar('T')


class BaseRepository(Generic[T]):
    """Base repository with generic CRUD operations."""
    
    def __init__(self, model: Type[T], session_factory: callable):
        self.model = model
        self.session_factory = session_factory
    
    def _get_session(self) -> Session:
        """Get database session."""
        return self.session_factory()
    
    def create(self, **kwargs) -> T:
        """Create new entity."""
        session = self._get_session()
        try:
            entity = self.model(**kwargs)
            session.add(entity)
            session.commit()
            session.refresh(entity)
            logger.info(
                "entity_created",
                model=self.model.__name__,
                id=getattr(entity, 'id', None)
            )
            return entity
        except Exception as e:
            session.rollback()
            logger.error("entity_creation_failed", model=self.model.__name__, error=str(e))
            raise DatabaseError("create", e)
        finally:
            session.close()
    
    def get_by_id(self, entity_id: Any) -> Optional[T]:
        """Get entity by ID."""
        session = self._get_session()
        try:
            entity = session.get(self.model, entity_id)
            return entity
        except Exception as e:
            logger.error("get_by_id_failed", model=self.model.__name__, id=entity_id, error=str(e))
            raise DatabaseError("get_by_id", e)
        finally:
            session.close()
    
    def get_or_fail(self, entity_id: Any) -> T:
        """Get entity by ID or raise exception."""
        entity = self.get_by_id(entity_id)
        if entity is None:
            raise ResourceNotFoundError(self.model.__name__, entity_id)
        return entity
    
    def get_all(self, limit: int = 100, offset: int = 0) -> List[T]:
        """Get all entities with pagination."""
        session = self._get_session()
        try:
            stmt = select(self.model).limit(limit).offset(offset)
            result = session.execute(stmt)
            return list(result.scalars().all())
        except Exception as e:
            logger.error("get_all_failed", model=self.model.__name__, error=str(e))
            raise DatabaseError("get_all", e)
        finally:
            session.close()
    
    def get_by_filter(self, **filters) -> List[T]:
        """Get entities by filter criteria."""
        session = self._get_session()
        try:
            stmt = select(self.model).filter_by(**filters)
            result = session.execute(stmt)
            return list(result.scalars().all())
        except Exception as e:
            logger.error("get_by_filter_failed", model=self.model.__name__, error=str(e))
            raise DatabaseError("get_by_filter", e)
        finally:
            session.close()
    
    def update(self, entity_id: Any, **kwargs) -> T:
        """Update entity by ID."""
        session = self._get_session()
        try:
            entity = session.get(self.model, entity_id)
            if entity is None:
                raise ResourceNotFoundError(self.model.__name__, entity_id)
            
            for key, value in kwargs.items():
                setattr(entity, key, value)
            
            session.commit()
            session.refresh(entity)
            logger.info("entity_updated", model=self.model.__name__, id=entity_id)
            return entity
        except ResourceNotFoundError:
            raise
        except Exception as e:
            session.rollback()
            logger.error("entity_update_failed", model=self.model.__name__, id=entity_id, error=str(e))
            raise DatabaseError("update", e)
        finally:
            session.close()
    
    def delete(self, entity_id: Any) -> bool:
        """Delete entity by ID."""
        session = self._get_session()
        try:
            entity = session.get(self.model, entity_id)
            if entity is None:
                return False
            
            session.delete(entity)
            session.commit()
            logger.info("entity_deleted", model=self.model.__name__, id=entity_id)
            return True
        except Exception as e:
            session.rollback()
            logger.error("entity_deletion_failed", model=self.model.__name__, id=entity_id, error=str(e))
            raise DatabaseError("delete", e)
        finally:
            session.close()
    
    def exists(self, entity_id: Any) -> bool:
        """Check if entity exists."""
        return self.get_by_id(entity_id) is not None
    
    def count(self, **filters) -> int:
        """Count entities matching filters."""
        session = self._get_session()
        try:
            stmt = select(self.model).filter_by(**filters)
            result = session.execute(stmt)
            return len(list(result.scalars().all()))
        except Exception as e:
            logger.error("count_failed", model=self.model.__name__, error=str(e))
            raise DatabaseError("count", e)
        finally:
            session.close()
