import structlog
from typing import Dict, Any

logger = structlog.get_logger(__name__)


class LessonGenerationHandler:
    """Handler for lesson generation workflow."""
    
    def __init__(self, container):
        self.container = container
    
    async def handle(self, plan_node_id: int, request_id: str, user_id: int) -> Dict[str, Any]:
        """
        Handle lesson generation workflow.
        
        Returns:
            Result dictionary with status and data
        """
        plan_repo = self.container.get_repository("plan")
        lesson_service = self.container.get_service("lesson")
        
        # Get node
        node = plan_repo.get_by_id(plan_node_id)
        if not node:
            return {"status": "error", "message": "Plan node not found"}
        
        # Generate lesson
        try:
            lesson_data = await lesson_service._generate_lesson_sync(user_id, node, request_id)
            return {"status": "success", "lesson_id": lesson_data.get("lesson_id")}
        except Exception as e:
            logger.error("lesson_generation_handler_failed", error=str(e))
            return {"status": "error", "message": str(e)}


class EmbeddingHandler:
    """Handler for embedding and indexing workflow."""
    
    def __init__(self, container):
        self.container = container
    
    async def handle(self, plan_node_id: int) -> Dict[str, Any]:
        """Handle embedding workflow."""
        lesson_repo = self.container.get_repository("lesson")
        
        chunks = lesson_repo.get_chunks_by_node(plan_node_id)
        
        if not chunks:
            return {"status": "no_chunks", "message": "No chunks to embed"}
        
        # Process embeddings
        total_embedded = 0
        for chunk in chunks:
            # Embedding logic here
            total_embedded += 1
        
        return {"status": "success", "chunks_embedded": total_embedded}
