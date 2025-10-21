from typing import Optional, Dict, Any
from datetime import datetime
import uuid
import json
import structlog

from learnx.repositories.lesson_repository import LessonRepository
from learnx.repositories.plan_repository import PlanRepository
from learnx.agents.teacher_agent import TeacherAgent
from learnx.agents.retriever_agent import RetrieverAgent
from learnx.config.constants import PlanNodeState, SYNC_GENERATION_TOKEN_LIMIT
from learnx.core.exceptions import (
    ResourceNotFoundError,
    ResourceConflictError,
    InvalidStateTransitionError
)
from learnx.core.events import Event, EventType, event_bus

logger = structlog.get_logger(__name__)


class LessonService:
    """Service for lesson operations and lifecycle management."""
    
    def __init__(
        self,
        lesson_repo: LessonRepository,
        plan_repo: PlanRepository,
        teacher_agent: TeacherAgent,
        retriever_agent: RetrieverAgent,
        vector_store,
        cache
    ):
        self.lesson_repo = lesson_repo
        self.plan_repo = plan_repo
        self.teacher_agent = teacher_agent
        self.retriever_agent = retriever_agent
        self.vector_store = vector_store
        self.cache = cache
        
        # Set vector store on retriever
        self.retriever_agent.set_vector_store(vector_store)
    
    async def start_lesson(
        self,
        user_id: int,
        node_id: str,
        request_id: Optional[str] = None,
        mode: str = "auto"
    ) -> Dict[str, Any]:
        """
        Start a lesson - either return existing or generate new.
        
        Args:
            user_id: User ID
            node_id: Plan node ID
            request_id: Optional request ID for idempotency
            mode: Generation mode (auto, sync, async)
        
        Returns:
            Lesson data with status
        """
        logger.info("start_lesson", user_id=user_id, node_id=node_id, mode=mode)
        
        # Get plan node
        node = self.plan_repo.get_node_by_id(node_id)
        if not node:
            raise ResourceNotFoundError("PlanNode", node_id)
        
        # Check if already published
        if node.state == PlanNodeState.PUBLISHED:
            lesson_data = json.loads(node.lesson) if node.lesson else {}
            return {
                "status": "published",
                "lesson": lesson_data,
                "state": node.state
            }
        
        # Check if generation in progress
        if node.state == PlanNodeState.GENERATING:
            return {
                "status": "in_progress",
                "request_id": node.generation_request_id,
                "state": node.state
            }
        
        # Generate request ID if not provided
        if not request_id:
            request_id = str(uuid.uuid4())
        
        # Check if can generate synchronously
        can_sync = await self._can_generate_sync(node, mode)
        
        if can_sync and mode != "async":
            # Synchronous generation
            lesson_data = await self._generate_lesson_sync(user_id, node, request_id)
            return {
                "status": "generated",
                "lesson": lesson_data,
                "state": PlanNodeState.GENERATED_UNINDEXED
            }
        else:
            # Queue for async generation
            await self._queue_lesson_generation(user_id, node, request_id)
            return {
                "status": "queued",
                "request_id": request_id,
                "state": PlanNodeState.GENERATING
            }
    
    async def _can_generate_sync(self, node, mode: str) -> bool:
        """Determine if lesson can be generated synchronously."""
        if mode == "async":
            return False
        
        # Check if context exists in cache
        context_key = f"context:{node.node_id}"
        cached_context = await self.cache.get(context_key)
        
        if not cached_context:
            return False
        
        # Estimate tokens (rough)
        estimated_tokens = len(cached_context) // 4
        
        return estimated_tokens <= SYNC_GENERATION_TOKEN_LIMIT
    
    async def _generate_lesson_sync(
        self,
        user_id: int,
        node,
        request_id: str
    ) -> Dict[str, Any]:
        """Generate lesson synchronously."""
        logger.info("generate_lesson_sync", node_id=node.node_id, request_id=request_id)
        
        # Update state to generating
        self.plan_repo.update_node_state(
            node.node_id,
            PlanNodeState.GENERATING,
            generation_request_id=request_id,
            generation_started_at=datetime.utcnow()
        )
        
        # Publish event
        event_bus.publish(Event(
            event_type=EventType.LESSON_GENERATION_STARTED,
            payload={"node_id": node.node_id, "request_id": request_id},
            source="lesson_service"
        ))
        
        try:
            # Get or retrieve context
            context = await self._get_or_retrieve_context(user_id, node)
            
            # Generate lesson using teacher agent
            user_profile = {"skill_level": "intermediate", "topic": "general"}  # TODO: Get from user
            lesson_data, metadata = await self.teacher_agent.execute(
                node_id=node.node_id,
                user_profile=user_profile,
                context=context,
                request_id=request_id
            )
            
            # Save lesson and create chunks
            await self._save_lesson_and_chunks(node, lesson_data, metadata)
            
            # Update state
            self.plan_repo.update_node_state(
                node.node_id,
                PlanNodeState.GENERATED_UNINDEXED,
                generation_completed_at=datetime.utcnow(),
                validated=metadata["validation"]["ok"]
            )
            
            # Publish success event
            event_bus.publish(Event(
                event_type=EventType.LESSON_GENERATION_COMPLETED,
                payload={"node_id": node.node_id, "request_id": request_id},
                source="lesson_service"
            ))
            
            # Queue embedding task (async)
            from learnx.infrastructure.queue.celery_app import celery_app
            celery_app.send_task(
                "learnx.workers.tasks.embed_and_index_chunks_task",
                args=[node.id]
            )
            
            logger.info("lesson_generated_sync", node_id=node.node_id)
            return lesson_data
            
        except Exception as e:
            logger.error("lesson_generation_failed", node_id=node.node_id, error=str(e))
            
            # Update state to failed
            self.plan_repo.update_node_state(
                node.node_id,
                PlanNodeState.FAILED,
                validation_errors=[str(e)]
            )
            
            # Publish failure event
            event_bus.publish(Event(
                event_type=EventType.LESSON_GENERATION_FAILED,
                payload={"node_id": node.node_id, "error": str(e)},
                source="lesson_service"
            ))
            
            raise
    
    async def _queue_lesson_generation(self, user_id: int, node, request_id: str):
        """Queue lesson generation as background task."""
        logger.info("queue_lesson_generation", node_id=node.node_id, request_id=request_id)
        
        # Update state
        self.plan_repo.update_node_state(
            node.node_id,
            PlanNodeState.GENERATING,
            generation_request_id=request_id,
            generation_started_at=datetime.utcnow()
        )
        
        # Queue Celery task
        from learnx.infrastructure.queue.celery_app import celery_app
        celery_app.send_task(
            "learnx.workers.tasks.generate_lesson_task",
            args=[node.id, request_id, user_id]
        )
    
    async def _get_or_retrieve_context(self, user_id: int, node) -> str:
        """Get cached context or retrieve from vector store."""
        context_key = f"context:{node.node_id}"
        cached = await self.cache.get(context_key)
        
        if cached:
            return cached
        
        # Retrieve context using retriever agent
        _, context = await self.retriever_agent.execute(
            query=node.title,
            user_id=user_id,
            top_k=3
        )
        
        # Cache for next time
        from learnx.config.constants import CONTEXT_CACHE_TTL
        await self.cache.set(context_key, context, ttl=CONTEXT_CACHE_TTL)
        
        return context
    
    async def _save_lesson_and_chunks(
        self,
        node,
        lesson_data: Dict[str, Any],
        metadata: Dict[str, Any]
    ):
        """Save lesson data and create chunks for embedding."""
        # Update node with lesson data
        self.plan_repo.update(
            node.id,
            lesson=json.dumps(lesson_data),
            generated_by_model=metadata.get("model_endpoint"),
            lesson_version=node.lesson_version + 1
        )
        
        # Create chunks from lesson sections
        chunks_data = []
        chunk_index = 0
        
        for section in lesson_data.get("sections", []):
            # Main content chunk
            chunks_data.append({
                "plan_node_id": node.id,
                "chunk_index": chunk_index,
                "content": section["content"],
                "chunk_type": "section",
                "metadata": {"section_title": section["title"]}
            })
            chunk_index += 1
            
            # Example chunks
            for example in section.get("examples", []):
                chunks_data.append({
                    "plan_node_id": node.id,
                    "chunk_index": chunk_index,
                    "content": f"Example: {example.get('in')} -> {example.get('out')}",
                    "chunk_type": "example",
                    "metadata": {"section_title": section["title"]}
                })
                chunk_index += 1
        
        # Create chunks in database
        if chunks_data:
            self.lesson_repo.create_chunks(chunks_data)
            logger.info("lesson_chunks_created", node_id=node.node_id, count=len(chunks_data))
    
    async def get_generation_status(self, request_id: str) -> Dict[str, Any]:
        """Get status of lesson generation request."""
        # Find node by request_id
        # This is simplified - in production, use a proper status tracking mechanism
        return {
            "request_id": request_id,
            "state": "processing",
            "percent_complete": 50
        }