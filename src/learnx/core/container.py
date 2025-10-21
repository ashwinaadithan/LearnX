from typing import Optional, Dict, Any
from functools import lru_cache
import structlog

from learnx.config import settings

logger = structlog.get_logger(__name__)


class Container:
    """
    Dependency Injection container.
    Provides centralized access to all services and infrastructure.
    """
    
    def __init__(self):
        self._database_session_factory: Optional[callable] = None
        self._redis_client: Optional[Any] = None
        self._milvus_client: Optional[Any] = None
        self._s3_client: Optional[Any] = None
        self._model_router: Optional[Any] = None
        self._repositories: Dict[str, Any] = {}
        self._services: Dict[str, Any] = {}
        self._agents: Dict[str, Any] = {}  # Add agents dict
        self._initialized = False
        
        logger.info("container_created")
    
    async def initialize(self) -> None:
        """Initialize all dependencies."""
        if self._initialized:
            return
        
        logger.info("container_initializing")
        
        # Initialize infrastructure
        await self._init_database()
        await self._init_redis()
        await self._init_milvus()
        await self._init_s3()
        await self._init_model_router()
        
        # Initialize repositories
        self._init_repositories()
        
        # Initialize agents (BEFORE services!)
        self._init_agents()
        
        # Initialize services (uses agents)
        self._init_services()
        
        self._initialized = True
        logger.info("container_initialized")
    
    async def shutdown(self) -> None:
        """Cleanup all dependencies."""
        logger.info("container_shutting_down")
        
        if self._redis_client:
            try:
                await self._redis_client.close()
            except:
                pass
        
        if self._milvus_client:
            try:
                await self._milvus_client.close()
            except:
                pass
        
        if self._model_router:
            try:
                await self._model_router.close()
            except:
                pass
        
        self._initialized = False
        logger.info("container_shutdown_complete")
    
    async def _init_database(self) -> None:
        """Initialize database connection."""
        from learnx.infrastructure.database.session import get_session_factory
        self._database_session_factory = get_session_factory()
        logger.info("database_initialized")
    
    async def _init_redis(self) -> None:
        """Initialize Redis client with better mock fallback."""
        try:
            from learnx.infrastructure.cache.redis_client import get_redis_client
            self._redis_client = await get_redis_client()
            logger.info("redis_initialized")
        except Exception as e:
            logger.warning("redis_initialization_failed", error=str(e))
            logger.warning("redis_skipped_continuing_without_cache")
        
            # Create proper mock that behaves like Redis
            from unittest.mock import AsyncMock
        
            class MockRedis:
                async def get(self, key: str):
                    return None  # Always return None for cache misses
            
                async def set(self, key: str, value, ttl=None, nx=False):
                    return True
            
                async def delete(self, *keys):
                    return len(keys)
            
                async def exists(self, *keys):
                    return 0
            
                async def acquire_lock(self, lock_name: str, ttl: int = 600):
                    return True
            
                async def release_lock(self, lock_name: str):
                    return True
            
                async def check_rate_limit(self, key: str, limit: int, window: int):
                    return (True, limit)  # Always allow
        
            self._redis_client = MockRedis()

    
    async def _init_milvus(self) -> None:
        """Initialize Milvus client."""
        try:
            from learnx.infrastructure.vector.milvus_client import get_milvus_client
            self._milvus_client = await get_milvus_client()
            logger.info("milvus_initialized")
        except Exception as e:
            logger.warning("milvus_initialization_failed", error=str(e))
            logger.warning("milvus_skipped_continuing_without_vector_search")
            from unittest.mock import AsyncMock
            self._milvus_client = AsyncMock()
    
    async def _init_s3(self) -> None:
        """Initialize S3/MinIO client."""
        try:
            from learnx.infrastructure.storage.s3_client import get_s3_client
            self._s3_client = get_s3_client()
            logger.info("s3_initialized")
        except Exception as e:
            logger.warning("s3_initialization_failed", error=str(e))
            from unittest.mock import Mock
            self._s3_client = Mock()
    
    async def _init_model_router(self) -> None:
        """Initialize model router."""
        try:
            from learnx.llm.model_router import ModelRouter
            self._model_router = ModelRouter()
            await self._model_router.initialize()
            logger.info("model_router_initialized")
        except Exception as e:
            logger.warning("model_router_initialization_failed", error=str(e))
            from unittest.mock import AsyncMock
            self._model_router = AsyncMock()
    
    def _init_repositories(self) -> None:
        """Initialize all repositories."""
        from learnx.repositories import (
            UserRepository,
            PlanRepository,
            LessonRepository,
            AssessmentRepository
        )
        
        self._repositories = {
            "user": UserRepository(self._database_session_factory),
            "plan": PlanRepository(self._database_session_factory),
            "lesson": LessonRepository(self._database_session_factory),
            "assessment": AssessmentRepository(self._database_session_factory)
        }
        logger.info("repositories_initialized", count=len(self._repositories))
    
    def _init_agents(self) -> None:
        """Initialize all agents."""
        from learnx.agents import (
            PlannerAgent,
            TeacherAgent,
            AssessmentAgent,
            ValidatorAgent,
            RetrieverAgent
        )
        
        self._agents = {
            "planner": PlannerAgent(self._model_router),
            "teacher": TeacherAgent(self._model_router),
            "assessment": AssessmentAgent(self._model_router),
            "validator": ValidatorAgent(self._model_router),
            "retriever": RetrieverAgent(self._model_router)
        }
        
        # Set vector store on retriever
        self._agents["retriever"].set_vector_store(self._milvus_client)
        
        logger.info("agents_initialized", count=len(self._agents))
    
    def _init_services(self) -> None:
        """Initialize all services."""
        from learnx.services import (
            AuthService,
            PlannerService,
            LessonService,
            AssessmentService
        )
        
        self._services = {
            "auth": AuthService(
                user_repo=self._repositories["user"],
                cache=self._redis_client
            ),
            "planner": PlannerService(
                plan_repo=self._repositories["plan"],
                user_repo=self._repositories["user"],
                planner_agent=self._agents["planner"]  # Use from _agents dict
            ),
            "lesson": LessonService(
                lesson_repo=self._repositories["lesson"],
                plan_repo=self._repositories["plan"],
                teacher_agent=self._agents["teacher"],
                retriever_agent=self._agents["retriever"],
                vector_store=self._milvus_client,
                cache=self._redis_client
            ),
            "assessment": AssessmentService(
                assessment_repo=self._repositories["assessment"],
                lesson_repo=self._repositories["lesson"],
                assessment_agent=self._agents["assessment"]
            )
        }
        logger.info("services_initialized", count=len(self._services))
    
    # Property accessors
    @property
    def db(self):
        """Get database session factory."""
        return self._database_session_factory
    
    @property
    def redis(self):
        """Get Redis client."""
        return self._redis_client
    
    @property
    def milvus(self):
        """Get Milvus client."""
        return self._milvus_client
    
    @property
    def s3(self):
        """Get S3 client."""
        return self._s3_client
    
    @property
    def model_router(self):
        """Get model router."""
        return self._model_router
    
    def get_repository(self, name: str):
        """Get repository by name."""
        return self._repositories.get(name)
    
    def get_service(self, name: str):
        """Get service by name."""
        return self._services.get(name)
    
    def get_agent(self, name: str):
        """Get agent by name."""
        return self._agents.get(name)


# Global container instance
@lru_cache()
def get_container() -> Container:
    """Get or create global container instance."""
    return Container()