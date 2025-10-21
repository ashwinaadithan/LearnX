from typing import Dict, Any
from datetime import datetime, date
import json
import structlog

from learnx.infrastructure.queue.celery_app import celery_app
from learnx.core.container import get_container
from learnx.config.constants import PlanNodeState
from learnx.core.events import Event, EventType, event_bus

logger = structlog.get_logger(__name__)


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def generate_lesson_task(self, plan_node_id: int, request_id: str, user_id: int):
    """
    Background task for lesson generation.
    Implements the full generation pipeline from architecture doc.
    
    Args:
        plan_node_id: Plan node ID
        request_id: Generation request ID for idempotency
        user_id: User ID
    """
    import asyncio
    
    logger.info(
        "generate_lesson_task_start",
        plan_node_id=plan_node_id,
        request_id=request_id,
        task_id=self.request.id
    )
    
    # Get container
    container = get_container()
    
    try:
        # Acquire distributed lock
        lock_key = f"job_lock:plan_node_{plan_node_id}"
        lock_acquired = asyncio.run(
            container.redis.acquire_lock(lock_key, ttl=600)
        )
        
        if not lock_acquired:
            logger.warning("lock_acquisition_failed", plan_node_id=plan_node_id)
            raise self.retry(countdown=30)
        
        try:
            # Get plan node
            plan_repo = container.get_repository("plan")
            node = plan_repo.get_by_id(plan_node_id)
            
            if not node:
                logger.error("plan_node_not_found", plan_node_id=plan_node_id)
                return {"error": "Plan node not found"}
            
            # Check if already processed
            if node.state not in [PlanNodeState.PENDING_GENERATION, PlanNodeState.FAILED]:
                logger.info("node_already_processed", node_id=node.node_id, state=node.state)
                return {"status": "already_processed", "state": node.state}
            
            # Get lesson service
            lesson_service = container.get_service("lesson")
            
            # Generate lesson synchronously in worker
            lesson_data = asyncio.run(
                lesson_service._generate_lesson_sync(user_id, node, request_id)
            )
            
            logger.info("generate_lesson_task_success", plan_node_id=plan_node_id)
            
            return {"status": "success", "lesson_id": lesson_data.get("lesson_id")}
            
        finally:
            # Release lock
            asyncio.run(container.redis.release_lock(lock_key))
    
    except Exception as exc:
        logger.error(
            "generate_lesson_task_failed",
            plan_node_id=plan_node_id,
            error=str(exc),
            exc_info=True
        )
        
        # Update node state to failed after max retries
        if self.request.retries >= self.max_retries:
            plan_repo = container.get_repository("plan")
            plan_repo.update_node_state(
                node.node_id,
                PlanNodeState.FAILED,
                validation_errors=[f"Generation failed: {str(exc)}"]
            )
            
            # Publish failure event
            event_bus.publish(Event(
                event_type=EventType.LESSON_GENERATION_FAILED,
                payload={"plan_node_id": plan_node_id, "error": str(exc)},
                source="generate_lesson_task"
            ))
        
        # Retry with exponential backoff
        raise self.retry(exc=exc, countdown=2 ** self.request.retries)


@celery_app.task(bind=True, max_retries=3)
def embed_and_index_chunks_task(self, plan_node_id: int):
    """
    Background task for embedding and indexing lesson chunks.
    
    Args:
        plan_node_id: Plan node ID
    """
    import asyncio
    
    logger.info("embed_and_index_task_start", plan_node_id=plan_node_id)
    
    container = get_container()
    
    try:
        # Get repositories
        lesson_repo = container.get_repository("lesson")
        plan_repo = container.get_repository("plan")
        
        # Get node
        node = plan_repo.get_by_id(plan_node_id)
        if not node:
            logger.error("plan_node_not_found", plan_node_id=plan_node_id)
            return {"error": "Plan node not found"}
        
        # Update state to indexing
        plan_repo.update_node_state(node.node_id, PlanNodeState.INDEXING)
        
        # Get pending chunks
        chunks = lesson_repo.get_chunks_by_node(plan_node_id)
        
        if not chunks:
            logger.warning("no_chunks_found", plan_node_id=plan_node_id)
            return {"status": "no_chunks"}
        
        # Batch chunks for embedding
        from learnx.config import settings
        batch_size = settings.embedding_batch_size
        
        total_embedded = 0
        batch_id = f"batch_{plan_node_id}_{datetime.utcnow().timestamp()}"
        
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i:i + batch_size]
            
            # Extract text content
            texts = [chunk.content for chunk in batch]
            
            # Generate embeddings
            embeddings = asyncio.run(
                container.model_router.route_embedding(texts)
            )
            
            # Prepare entities for Milvus
            entities = []
            for chunk, embedding in zip(batch, embeddings):
                entities.append({
                    "id": chunk.id,
                    "embedding": embedding,
                    "user_id": node.plan.user_id,
                    "node_id": node.node_id,
                    "chunk_index": chunk.chunk_index,
                    "text_preview": chunk.content[:500],
                    "created_at": int(chunk.created_at.timestamp())
                })
            
            # Insert into Milvus
            asyncio.run(container.milvus.insert(entities))
            
            # Update chunk status
            for chunk in batch:
                lesson_repo.update_embedding_status(
                    chunk.id,
                    status="done",
                    batch_id=batch_id
                )
            
            total_embedded += len(batch)
            logger.info("batch_embedded", batch_size=len(batch), total=total_embedded)
        
        # Update node state to indexed
        plan_repo.update_node_state(node.node_id, PlanNodeState.INDEXED)
        
        # Publish event
        event_bus.publish(Event(
            event_type=EventType.LESSON_INDEXED,
            payload={"plan_node_id": plan_node_id, "chunks": total_embedded},
            source="embed_and_index_task"
        ))
        
        logger.info("embed_and_index_task_success", plan_node_id=plan_node_id, total=total_embedded)
        
        return {"status": "success", "chunks_embedded": total_embedded}
        
    except Exception as exc:
        logger.error(
            "embed_and_index_task_failed",
            plan_node_id=plan_node_id,
            error=str(exc),
            exc_info=True
        )
        
        # Mark chunks as failed
        for chunk in chunks:
            lesson_repo.update_embedding_status(
                chunk.id,
                status="failed",
                error=str(exc)
            )
        
        raise self.retry(exc=exc)


@celery_app.task(bind=True, max_retries=3)
def generate_assessments_task(self, plan_node_id: int, user_id: int):
    """
    Background task for assessment generation.
    
    Args:
        plan_node_id: Plan node ID
        user_id: User ID
    """
    import asyncio
    
    logger.info("generate_assessments_task_start", plan_node_id=plan_node_id)
    
    container = get_container()
    
    try:
        # Get node and lesson
        plan_repo = container.get_repository("plan")
        node = plan_repo.get_by_id(plan_node_id)
        
        if not node or not node.lesson:
            logger.error("no_lesson_content", plan_node_id=plan_node_id)
            return {"error": "No lesson content"}
        
        lesson_content = json.loads(node.lesson)
        
        # Generate assessments
        assessment_service = container.get_service("assessment")
        items = asyncio.run(
            assessment_service.generate_assessments(
                user_id=user_id,
                plan_node_id=plan_node_id,
                lesson_content=lesson_content,
                count=5
            )
        )
        
        logger.info("generate_assessments_task_success", plan_node_id=plan_node_id, count=len(items))
        
        # Publish event
        event_bus.publish(Event(
            event_type=EventType.ASSESSMENT_GENERATED,
            payload={"plan_node_id": plan_node_id, "count": len(items)},
            source="generate_assessments_task"
        ))
        
        return {"status": "success", "items_generated": len(items)}
        
    except Exception as exc:
        logger.error(
            "generate_assessments_task_failed",
            plan_node_id=plan_node_id,
            error=str(exc)
        )
        raise self.retry(exc=exc)


@celery_app.task(bind=True)
def validate_lesson_task(self, plan_node_id: int):
    """
    Background task for lesson validation.
    
    Args:
        plan_node_id: Plan node ID
    """
    import asyncio
    
    logger.info("validate_lesson_task_start", plan_node_id=plan_node_id)
    
    container = get_container()
    
    try:
        # Get node
        plan_repo = container.get_repository("plan")
        node = plan_repo.get_by_id(plan_node_id)
        
        if not node or not node.lesson:
            return {"error": "No lesson to validate"}
        
        lesson_data = json.loads(node.lesson)
        
        # Validate using validator agent
        from learnx.agents.validator_agent import ValidatorAgent
        validator = ValidatorAgent(container.model_router)
        
        result = asyncio.run(
            validator.execute(
                content=lesson_data,
                content_type="lesson"
            )
        )
        
        # Update node
        if result["ok"]:
            plan_repo.update_node_state(
                node.node_id,
                PlanNodeState.VALIDATED,
                validated=True
            )
            
            # Publish event
            event_bus.publish(Event(
                event_type=EventType.LESSON_VALIDATED,
                payload={"plan_node_id": plan_node_id, "score": result["score"]},
                source="validate_lesson_task"
            ))
        else:
            plan_repo.update(
                node.id,
                validation_errors=result["reasons"]
            )
        
        logger.info("validate_lesson_task_success", plan_node_id=plan_node_id, ok=result["ok"])
        
        return {"status": "success", "validation": result}
        
    except Exception as exc:
        logger.error("validate_lesson_task_failed", plan_node_id=plan_node_id, error=str(exc))
        raise


@celery_app.task
def cleanup_expired_locks():
    """Periodic task to cleanup expired locks."""
    import asyncio
    
    logger.info("cleanup_expired_locks_start")
    
    container = get_container()
    
    try:
        # Get all lock keys (simplified - in production use SCAN)
        # This is a maintenance task that runs every 5 minutes
        redis = container.redis
        
        # In production, implement proper lock cleanup logic
        # For now, we rely on Redis TTL
        
        logger.info("cleanup_expired_locks_complete")
        return {"status": "success"}
        
    except Exception as e:
        logger.error("cleanup_expired_locks_failed", error=str(e))
        return {"status": "failed", "error": str(e)}


@celery_app.task
def aggregate_model_usage():
    """Periodic task to aggregate model usage statistics."""
    from sqlalchemy import select, func
    from learnx.domain.entities import AgentLog, ModelUsage
    
    logger.info("aggregate_model_usage_start")
    
    container = get_container()
    
    try:
        session_factory = container.db
        session = session_factory()
        
        try:
            today = date.today()
            
            # Aggregate agent logs by model for today
            stmt = (
                select(
                    AgentLog.model_endpoint,
                    func.sum(AgentLog.model_token_estimate).label("total_tokens"),
                    func.count(AgentLog.id).label("total_calls"),
                    func.sum(AgentLog.model_latency_ms).label("total_latency"),
                    func.sum(
                        func.case((AgentLog.status == "failure", 1), else_=0)
                    ).label("error_count")
                )
                .where(
                    func.date(AgentLog.created_at) == today,
                    AgentLog.model_endpoint.isnot(None)
                )
                .group_by(AgentLog.model_endpoint)
            )
            
            results = session.execute(stmt).all()
            
            for row in results:
                model_name = row.model_endpoint
                tokens = row.total_tokens or 0
                calls = row.total_calls or 0
                latency = row.total_latency or 0
                errors = row.error_count or 0
                
                # Upsert model usage
                usage = session.query(ModelUsage).filter_by(
                    model_name=model_name,
                    date=today
                ).first()
                
                if usage:
                    usage.tokens_used = tokens
                    usage.calls = calls
                    usage.total_latency_ms = latency
                    usage.error_count = errors
                else:
                    usage = ModelUsage(
                        model_name=model_name,
                        date=today,
                        tokens_used=tokens,
                        calls=calls,
                        total_latency_ms=latency,
                        error_count=errors
                    )
                    session.add(usage)
                
                session.commit()
                
                logger.info(
                    "model_usage_aggregated",
                    model=model_name,
                    tokens=tokens,
                    calls=calls
                )
            
            logger.info("aggregate_model_usage_complete", models=len(results))
            return {"status": "success", "models_aggregated": len(results)}
            
        finally:
            session.close()
            
    except Exception as e:
        logger.error("aggregate_model_usage_failed", error=str(e), exc_info=True)
        return {"status": "failed", "error": str(e)}


@celery_app.task(bind=True, max_retries=2)
def remediation_task(self, user_id: int, plan_node_id: int):
    """
    Generate remediation content for struggling users.
    
    Args:
        user_id: User ID
        plan_node_id: Plan node ID where user is struggling
    """
    import asyncio
    
    logger.info("remediation_task_start", user_id=user_id, plan_node_id=plan_node_id)
    
    container = get_container()
    
    try:
        # Get user progress
        assessment_repo = container.get_repository("assessment")
        progress = assessment_repo.get_user_progress(user_id, plan_node_id)
        
        if not progress or progress.mastery_score >= 0.7:
            logger.info("remediation_not_needed", user_id=user_id, mastery=progress.mastery_score if progress else None)
            return {"status": "not_needed"}
        
        # Get failed items to identify struggling topics
        items = assessment_repo.get_user_items(user_id, plan_node_id)
        failed_items = [item for item in items if item.is_correct == False]
        
        if not failed_items:
            return {"status": "no_failed_items"}
        
        # Extract struggling topics
        struggling_topics = list(set([item.question[:50] for item in failed_items[:3]]))
        user_errors = [item.user_answer for item in failed_items[:5]]
        
        # Generate remediation using agent
        from learnx.agents.base_agent import BaseAgent
        from learnx.llm.prompt_templates import PromptTemplates
        
        # Create remediation content (simplified)
        prompt = PromptTemplates.get_remediation_prompt(
            struggling_topics=struggling_topics,
            user_errors=user_errors
        )
        
        # Store remediation content
        # In production, save to database and notify user
        
        logger.info("remediation_task_success", user_id=user_id, topics=len(struggling_topics))
        
        return {"status": "success", "topics": struggling_topics}
        
    except Exception as exc:
        logger.error("remediation_task_failed", user_id=user_id, error=str(exc))
        raise self.retry(exc=exc)


# Worker entry point
def main():
    """Main entry point for Celery worker."""
    argv = [
        'worker',
        '--loglevel=info',
        '--concurrency=4',
        '--max-tasks-per-child=1000'
    ]
    celery_app.worker_main(argv)


if __name__ == '__main__':
    main()
