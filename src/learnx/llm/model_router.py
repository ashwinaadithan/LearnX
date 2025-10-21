from typing import Dict, Any, Optional, Literal
from datetime import datetime
import asyncio
import structlog

from learnx.config import settings
from learnx.config.constants import AgentType, ModelEndpoint
from learnx.core.circuit_breaker import CircuitBreaker, CircuitBreakerConfig
from learnx.core.exceptions import (
    ModelUnavailableError,
    ModelDegradedError,
    ModelTimeoutError
)
from learnx.llm.deepseek_client import DeepseekClient
from learnx.llm.validator_client import ValidatorClient
from learnx.llm.embedding_client import EmbeddingClient

logger = structlog.get_logger(__name__)


class ModelRouter:
    """
    Routes model requests with health checks and circuit breaking.
    Single-model architecture with local deepseek + validator.
    """
    
    def __init__(self):
        # LLM clients
        self.deepseek_client = DeepseekClient()
        self.validator_client = ValidatorClient()
        self.embedding_client = EmbeddingClient()
        
        # Circuit breakers
        self.circuit_breakers: Dict[str, CircuitBreaker] = {
            ModelEndpoint.DEEPSEEK_LOCAL: CircuitBreaker(
                name="deepseek_local",
                config=CircuitBreakerConfig(
                    failure_threshold=settings.circuit_breaker_threshold,
                    timeout=settings.circuit_breaker_timeout,
                    recovery_timeout=settings.circuit_breaker_recovery_timeout
                )
            ),
            ModelEndpoint.VALIDATOR_LOCAL: CircuitBreaker(
                name="validator_local",
                config=CircuitBreakerConfig(
                    failure_threshold=3,
                    timeout=30,
                    recovery_timeout=15
                )
            ),
            ModelEndpoint.EMBEDDING_LOCAL: CircuitBreaker(
                name="embedding_local",
                config=CircuitBreakerConfig(
                    failure_threshold=5,
                    timeout=45,
                    recovery_timeout=20
                )
            )
        }
        
        # Concurrency tracking
        self._active_requests: Dict[str, int] = {
            ModelEndpoint.DEEPSEEK_LOCAL: 0,
            ModelEndpoint.VALIDATOR_LOCAL: 0,
            ModelEndpoint.EMBEDDING_LOCAL: 0
        }
        self._max_concurrent = settings.max_concurrent_requests
        self._request_locks: Dict[str, asyncio.Semaphore] = {
            ModelEndpoint.DEEPSEEK_LOCAL: asyncio.Semaphore(self._max_concurrent),
            ModelEndpoint.VALIDATOR_LOCAL: asyncio.Semaphore(self._max_concurrent),
            ModelEndpoint.EMBEDDING_LOCAL: asyncio.Semaphore(self._max_concurrent)
        }
        
        # Health status
        self._health_status: Dict[str, Dict[str, Any]] = {}
        
        logger.info("model_router_initialized")
    
    async def initialize(self):
        """Initialize router and check health."""
        await self._check_all_health()
        logger.info("model_router_ready", health=self._health_status)
    
    async def route_generation(
        self,
        agent_type: AgentType,
        prompt: str,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        response_format: Optional[str] = None
    ) -> tuple[str, int, Dict[str, Any]]:
        """
        Route generation request to appropriate model.
        
        Args:
            agent_type: Type of agent requesting generation
            prompt: Input prompt
            max_tokens: Max tokens to generate
            temperature: Sampling temperature
            response_format: Expected format
        
        Returns:
            (generated_text, token_estimate, metadata)
        """
        model_endpoint = ModelEndpoint.DEEPSEEK_LOCAL
        
        # Check if we can handle sync
        estimated_tokens = self._estimate_tokens(prompt)
        can_handle_sync = estimated_tokens <= settings.local_sync_threshold
        
        if not can_handle_sync:
            logger.info(
                "generation_requires_async",
                agent_type=agent_type,
                estimated_tokens=estimated_tokens
            )
        
        # Acquire semaphore for concurrency control
        async with self._request_locks[model_endpoint]:
            self._active_requests[model_endpoint] += 1
            
            try:
                start_time = datetime.utcnow()
                
                # Use circuit breaker
                cb = self.circuit_breakers[model_endpoint]
                
                async def _generate():
                    return await self.deepseek_client.generate(
                        prompt=prompt,
                        max_tokens=max_tokens,
                        temperature=temperature,
                        response_format=response_format
                    )
                
                content, tokens = await asyncio.wait_for(
                    self._call_with_circuit_breaker(cb, _generate),
                    timeout=settings.deepseek_timeout
                )
                
                latency_ms = int((datetime.utcnow() - start_time).total_seconds() * 1000)
                
                metadata = {
                    "model_endpoint": model_endpoint,
                    "model_latency_ms": latency_ms,
                    "model_token_estimate": tokens,
                    "agent_type": agent_type,
                    "estimated_tokens": estimated_tokens
                }
                
                logger.info(
                    "generation_success",
                    agent_type=agent_type,
                    latency_ms=latency_ms,
                    tokens=tokens
                )
                
                return content, tokens, metadata
                
            except asyncio.TimeoutError:
                logger.error("generation_timeout", agent_type=agent_type)
                raise ModelTimeoutError(model_endpoint, settings.deepseek_timeout)
            
            finally:
                self._active_requests[model_endpoint] -= 1
    
    async def route_validation(
        self,
        content: Dict[str, Any],
        context: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Route validation request to validator model.
        
        Args:
            content: Content to validate
            context: Optional context
        
        Returns:
            Validation result
        """
        model_endpoint = ModelEndpoint.VALIDATOR_LOCAL
        
        async with self._request_locks[model_endpoint]:
            self._active_requests[model_endpoint] += 1
            
            try:
                cb = self.circuit_breakers[model_endpoint]
                
                async def _validate():
                    return await self.validator_client.validate(content, context)
                
                result = await self._call_with_circuit_breaker(cb, _validate)
                
                logger.info("validation_success", ok=result.get("ok"))
                return result
                
            finally:
                self._active_requests[model_endpoint] -= 1
    
    async def route_embedding(
        self,
        texts: list[str]
    ) -> list[list[float]]:
        """
        Route embedding request to embedding model.
        
        Args:
            texts: Texts to embed
        
        Returns:
            List of embedding vectors
        """
        model_endpoint = ModelEndpoint.EMBEDDING_LOCAL
        
        async with self._request_locks[model_endpoint]:
            self._active_requests[model_endpoint] += 1
            
            try:
                cb = self.circuit_breakers[model_endpoint]
                
                async def _embed():
                    return await self.embedding_client.embed(texts)
                
                embeddings = await self._call_with_circuit_breaker(cb, _embed)
                
                logger.info("embedding_success", count=len(embeddings))
                return embeddings
                
            finally:
                self._active_requests[model_endpoint] -= 1
    
    async def _call_with_circuit_breaker(self, cb: CircuitBreaker, func):
        """Execute function with circuit breaker protection."""
        return await asyncio.get_event_loop().run_in_executor(
            None,
            cb.call,
            lambda: asyncio.run(func())
        )
    
    def _estimate_tokens(self, text: str) -> int:
        """Estimate token count for text (rough approximation)."""
        # Rough estimate: 1 token ≈ 4 characters
        return len(text) // 4
    
    async def _check_all_health(self):
        """Check health of all models."""
        tasks = [
            self._check_model_health(ModelEndpoint.DEEPSEEK_LOCAL),
            self._check_model_health(ModelEndpoint.VALIDATOR_LOCAL),
            self._check_model_health(ModelEndpoint.EMBEDDING_LOCAL)
        ]
        await asyncio.gather(*tasks, return_exceptions=True)
    
    async def _check_model_health(self, model_endpoint: ModelEndpoint):
        """Check individual model health."""
        try:
            if model_endpoint == ModelEndpoint.DEEPSEEK_LOCAL:
                health = await self.deepseek_client.health_check()
            else:
                # Simplified health check for others
                health = {"status": "healthy"}
            
            self._health_status[model_endpoint] = {
                "status": "healthy",
                "last_check": datetime.utcnow().isoformat(),
                "details": health
            }
            
        except Exception as e:
            self._health_status[model_endpoint] = {
                "status": "unhealthy",
                "last_check": datetime.utcnow().isoformat(),
                "error": str(e)
            }
            logger.warning("model_health_check_failed", model=model_endpoint, error=str(e))
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get health status of all models."""
        return {
            "models": self._health_status,
            "circuit_breakers": {
                name: cb.get_state()
                for name, cb in self.circuit_breakers.items()
            },
            "active_requests": self._active_requests.copy()
        }
    
    def is_model_available(self, model_endpoint: ModelEndpoint) -> bool:
        """Check if model is available."""
        health = self._health_status.get(model_endpoint, {})
        cb_state = self.circuit_breakers[model_endpoint].state
        
        return (
            health.get("status") == "healthy" and
            cb_state.value != "open"
        )
    
    async def close(self):
        """Close all clients."""
        await self.deepseek_client.close()
        await self.validator_client.close()
        await self.embedding_client.close()
        logger.info("model_router_closed")
