from typing import List
import httpx
import structlog

from learnx.config import settings
from learnx.core.exceptions import ModelUnavailableError

logger = structlog.get_logger(__name__)


class EmbeddingClient:
    """Client for embedding model API."""
    
    def __init__(self):
        self.api_url = settings.embedding_api_url
        self.model = settings.embedding_model
        self.timeout = settings.embedding_timeout
        self.batch_size = settings.embedding_batch_size
        
        self._client = httpx.AsyncClient(timeout=self.timeout)
    
    async def embed(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for texts.
        
        Args:
            texts: List of texts to embed
        
        Returns:
            List of embedding vectors
        """
        try:
            # Batch if necessary
            all_embeddings = []
            
            for i in range(0, len(texts), self.batch_size):
                batch = texts[i:i + self.batch_size]
                
                payload = {
                    "model": self.model,
                    "input": batch
                }
                
                logger.info("embedding_request", batch_size=len(batch))
                
                response = await self._client.post(
                    f"{self.api_url}/embeddings",
                    json=payload
                )
                
                response.raise_for_status()
                data = response.json()
                
                # Extract embeddings
                embeddings = [item["embedding"] for item in data["data"]]
                all_embeddings.extend(embeddings)
                
                logger.info("embedding_success", count=len(embeddings))
            
            return all_embeddings
            
        except Exception as e:
            logger.error("embedding_error", error=str(e))
            raise ModelUnavailableError("embedding", str(e))
    
    async def embed_single(self, text: str) -> List[float]:
        """Embed single text."""
        embeddings = await self.embed([text])
        return embeddings[0]
    
    async def close(self):
        """Close HTTP client."""
        await self._client.aclose()
