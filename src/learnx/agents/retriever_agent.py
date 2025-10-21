from typing import List, Dict, Any, Optional
import structlog

from learnx.agents.base_agent import BaseAgent
from learnx.config.constants import AgentType
from learnx.llm.model_router import ModelRouter

logger = structlog.get_logger(__name__)


class RetrieverAgent(BaseAgent):
    """Agent responsible for retrieving and condensing context."""
    
    def __init__(self, model_router: ModelRouter):
        super().__init__(AgentType.RETRIEVER, model_router)
        self.vector_store = None  # Will be injected
    
    def set_vector_store(self, vector_store):
        """Set vector store client."""
        self.vector_store = vector_store
    
    async def execute(
        self,
        query: str,
        user_id: int,
        top_k: int = 5,
        filter_node_ids: Optional[List[str]] = None
    ) -> tuple[List[Dict[str, Any]], str]:
        """
        Retrieve relevant context and condense it.
        
        Args:
            query: Search query
            user_id: User ID for filtering
            top_k: Number of results
            filter_node_ids: Optional node IDs to filter
        
        Returns:
            (search_results, condensed_context)
        """
        logger.info("retriever_executing", query_length=len(query), top_k=top_k)
        
        # Generate query embedding
        query_embedding = await self.model_router.route_embedding([query])
        
        # Search vector store
        filter_expr = f"user_id == {user_id}"
        if filter_node_ids:
            node_filter = " || ".join([f"node_id == '{nid}'" for nid in filter_node_ids])
            filter_expr += f" && ({node_filter})"
        
        results = await self.vector_store.search(
            query_vector=query_embedding[0],
            top_k=top_k,
            filter_expr=filter_expr
        )
        
        # Condense context
        condensed = await self._condense_context(results, query)
        
        logger.info("retriever_success", results=len(results), condensed_length=len(condensed))
        
        return results, condensed
    
    async def _condense_context(self, results: List[Dict[str, Any]], query: str) -> str:
        """Condense search results into compact context."""
        if not results:
            return "No prior context available."
        
        # Combine text previews
        combined = "\n".join([r.get("text_preview", "") for r in results[:3]])
        
        # Simple condensation (in production, use LLM summarization)
        if len(combined) > 1000:
            combined = combined[:1000] + "..."
        
        return combined