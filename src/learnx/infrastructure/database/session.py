from typing import Generator
from contextlib import contextmanager
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool
import structlog

from learnx.config import settings
from learnx.domain.entities import Base

logger = structlog.get_logger(__name__)


# Global engine and session factory
_engine = None
_session_factory = None


def get_engine():
    """Get or create database engine."""
    global _engine
    
    if _engine is None:
        _engine = create_engine(
            settings.database_url,
            poolclass=QueuePool,
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            pool_recycle=settings.db_pool_recycle,
            pool_pre_ping=True,  # Verify connections before using
            echo=settings.db_echo,
        )
        
        # Add event listeners for logging
        @event.listens_for(_engine, "connect")
        def receive_connect(dbapi_conn, connection_record):
            logger.debug("database_connection_established")
        
        @event.listens_for(_engine, "checkout")
        def receive_checkout(dbapi_conn, connection_record, connection_proxy):
            logger.debug("database_connection_checkout")
        
        logger.info("database_engine_created", pool_size=settings.db_pool_size)
    
    return _engine


def get_session_factory():
    """Get or create session factory."""
    global _session_factory
    
    if _session_factory is None:
        engine = get_engine()
        _session_factory = sessionmaker(
            bind=engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False
        )
        logger.info("session_factory_created")
    
    return _session_factory


def get_db() -> Generator[Session, None, None]:
    """
    Dependency for FastAPI to get database session.
    Automatically handles commit/rollback and cleanup.
    """
    session_factory = get_session_factory()
    session = session_factory()
    
    try:
        yield session
        session.commit()
    except Exception as e:
        session.rollback()
        logger.error("database_transaction_failed", error=str(e), exc_info=True)
        raise
    finally:
        session.close()


@contextmanager
def get_db_context() -> Generator[Session, None, None]:
    """Context manager for database session."""
    session_factory = get_session_factory()
    session = session_factory()
    
    try:
        yield session
        session.commit()
    except Exception as e:
        session.rollback()
        logger.error("database_context_failed", error=str(e))
        raise
    finally:
        session.close()


def init_db() -> None:
    """Initialize database schema."""
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    logger.info("database_schema_initialized")


def drop_db() -> None:
    """Drop all database tables (use with caution)."""
    engine = get_engine()
    Base.metadata.drop_all(bind=engine)
    logger.warning("database_schema_dropped")