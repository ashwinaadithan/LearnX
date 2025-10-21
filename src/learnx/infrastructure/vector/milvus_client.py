from typing import List, Dict, Any, Optional
from pymilvus import (
    connections,
    Collection,
    CollectionSchema,
    FieldSchema,
    DataType,
    utility
)
import structlog

from learnx.config import settings
from learnx.core.exceptions import VectorStoreError

logger = structlog.get_logger(__name__)


class MilvusClient:
    """Milvus vector store client wrapper."""
    
    def __init__(self):
        self._collection: Optional[Collection] = None
        self._connected = False
    
    async def connect(self) -> None:
        """Connect to Milvus and initialize collection."""
        if self._connected:
            return
        
        try:
            connections.connect(
                alias="default",
                host=settings.milvus_host,
                port=settings.milvus_port
            )
            
            # Create or get collection
            if utility.has_collection(settings.milvus_collection):
                self._collection = Collection(settings.milvus_collection)
                logger.info("milvus_collection_loaded", name=settings.milvus_collection)
            else:
                self._create_collection()
                logger.info("milvus_collection_created", name=settings.milvus_collection)
            
            # Load collection into memory
            self._collection.load()
            
            self._connected = True
            logger.info("milvus_connected")
            
        except Exception as e:
            logger.error("milvus_connection_failed", error=str(e))
            raise VectorStoreError("connect", settings.milvus_collection, str(e))
    
    def _create_collection(self) -> None:
        """Create new Milvus collection with schema."""
        fields = [
            FieldSchema(name="id", dtype=DataType.INT64, is_primary=True, auto_id=False),
            FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=settings.milvus_vector_dim),
            FieldSchema(name="user_id", dtype=DataType.INT64),
            FieldSchema(name="node_id", dtype=DataType.VARCHAR, max_length=100),
            FieldSchema(name="chunk_index", dtype=DataType.INT64),
            FieldSchema(name="text_preview", dtype=DataType.VARCHAR, max_length=500),
            FieldSchema(name="created_at", dtype=DataType.INT64)
        ]
        
        schema = CollectionSchema(
            fields=fields,
            description="LearnX lesson chunks for semantic search"
        )
        
        self._collection = Collection(
            name=settings.milvus_collection,
            schema=schema
        )
        
        # Create index
        index_params = {
            "index_type": settings.milvus_index_type,
            "metric_type": settings.milvus_metric_type,
            "params": {
                "M": settings.milvus_m,
                "efConstruction": settings.milvus_ef_construction
            }
        }
        
        self._collection.create_index(
            field_name="embedding",
            index_params=index_params
        )
    
    async def close(self) -> None:
        """Close Milvus connection."""
        if self._collection:
            self._collection.release()
        connections.disconnect("default")
        self._connected = False
        logger.info("milvus_disconnected")
    
    async def insert(self, entities: List[Dict[str, Any]]) -> List[int]:
        """
        Insert vectors into collection.
        
        Args:
            entities: List of entity dicts with keys: id, embedding, user_id, node_id, etc.
        
        Returns:
            List of inserted IDs
        """
        try:
            if not entities:
                return []
            
            # Prepare data in column format
            data = [
                [e["id"] for e in entities],
                [e["embedding"] for e in entities],
                [e["user_id"] for e in entities],
                [e["node_id"] for e in entities],
                [e["chunk_index"] for e in entities],
                [e["text_preview"] for e in entities],
                [e["created_at"] for e in entities]
            ]
            
            result = self._collection.insert(data)
            await self._collection.flush()
            
            logger.info("milvus_insert_success", count=len(entities))
            return result.primary_keys
            
        except Exception as e:
            logger.error("milvus_insert_failed", error=str(e), count=len(entities))
            raise VectorStoreError("insert", settings.milvus_collection, str(e))
    
    async def search(
        self,
        query_vector: List[float],
        top_k: int = 5,
        filter_expr: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for similar vectors.
        
        Args:
            query_vector: Query embedding
            top_k: Number of results to return
            filter_expr: Optional filter expression (e.g., "user_id == 123")
        
        Returns:
            List of search results with scores
        """
        try:
            search_params = {
                "metric_type": settings.milvus_metric_type,
                "params": {"ef": settings.milvus_ef_search}
            }
            
            results = self._collection.search(
                data=[query_vector],
                anns_field="embedding",
                param=search_params,
                limit=top_k,
                expr=filter_expr,
                output_fields=["user_id", "node_id", "chunk_index", "text_preview"]
            )
            
            # Parse results
            hits = []
            for hit in results[0]:
                hits.append({
                    "id": hit.id,
                    "score": hit.score,
                    "user_id": hit.entity.get("user_id"),
                    "node_id": hit.entity.get("node_id"),
                    "chunk_index": hit.entity.get("chunk_index"),
                    "text_preview": hit.entity.get("text_preview")
                })
            
            logger.info("milvus_search_success", results=len(hits), top_k=top_k)
            return hits
            
        except Exception as e:
            logger.error("milvus_search_failed", error=str(e))
            raise VectorStoreError("search", settings.milvus_collection, str(e))
    
    async def delete(self, ids: List[int]) -> None:
        """Delete vectors by IDs."""
        try:
            expr = f"id in {ids}"
            self._collection.delete(expr)
            await self._collection.flush()
            logger.info("milvus_delete_success", count=len(ids))
        except Exception as e:
            logger.error("milvus_delete_failed", error=str(e), count=len(ids))
            raise VectorStoreError("delete", settings.milvus_collection, str(e))
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get collection statistics."""
        try:
            stats = self._collection.num_entities
            return {
                "collection": settings.milvus_collection,
                "total_entities": stats,
                "index_type": settings.milvus_index_type
            }
        except Exception as e:
            logger.error("milvus_stats_failed", error=str(e))
            return {}


# Global Milvus client instance
_milvus_client: Optional[MilvusClient] = None


async def get_milvus_client() -> MilvusClient:
    """Get or create global Milvus client."""
    global _milvus_client
    
    if _milvus_client is None:
        _milvus_client = MilvusClient()
        await _milvus_client.connect()
    
    return _milvus_client


print("✅ Infrastructure layer complete (Part 1)")
print("   - Database session management with pooling")
print("   - Redis client with all operations")
print("   - Milvus vector store client")
print("   - Rate limiting and distributed locks")
print("\nNext: Storage (S3) and Queue (Celery) infrastructure")