from typing import Optional, Any, List
import json
import asyncio
from redis import asyncio as aioredis
from redis.exceptions import RedisError
import structlog
import ssl

from learnx.config import settings
from learnx.core.exceptions import CacheError

logger = structlog.get_logger(__name__)


class RedisClient:
    """Async Redis client wrapper with error handling and SSL support."""
    
    def __init__(self):
        self._client: Optional[aioredis.Redis] = None
        self._pubsub: Optional[aioredis.client.PubSub] = None
    
    async def connect(self) -> None:
        """Establish Redis connection with SSL support."""
        if self._client is not None:
            return
        
        try:
            # Detect if SSL is needed (rediss:// or cloud URLs)
            redis_url = settings.redis_url
            use_ssl = redis_url.startswith('rediss://') or 'redis-cloud.com' in redis_url or 'redislabs.com' in redis_url
            
            # If URL is redis:// but it's a cloud instance, upgrade to rediss://
            if use_ssl and redis_url.startswith('redis://'):
                redis_url = redis_url.replace('redis://', 'rediss://')
                logger.info("upgraded_redis_url_to_ssl", url=redis_url.split('@')[-1])
            
            # Configure SSL context
            ssl_params = {}
            if use_ssl:
                ssl_context = ssl.create_default_context()
                ssl_context.check_hostname = False
                ssl_context.verify_mode = ssl.CERT_NONE
                ssl_params['ssl'] = ssl_context
                logger.info("redis_connecting_with_ssl")
            
            self._client = await aioredis.from_url(
                redis_url,
                max_connections=settings.redis_max_connections,
                socket_timeout=settings.redis_socket_timeout,
                socket_connect_timeout=settings.redis_socket_connect_timeout,
                decode_responses=True,
                encoding="utf-8",
                **ssl_params
            )
            
            # Test connection
            await self._client.ping()
            logger.info("redis_connected", ssl=use_ssl)
            
        except RedisError as e:
            logger.error("redis_connection_failed", error=str(e))
            raise CacheError("connect", key=None)
        except Exception as e:
            logger.error("redis_connection_unexpected_error", error=str(e))
            raise CacheError("connect", key=None)
    
    async def close(self) -> None:
        """Close Redis connection."""
        if self._client:
            await self._client.close()
            self._client = None
            logger.info("redis_disconnected")
    
    # ... rest of the RedisClient methods remain the same ...
    
    async def get(self, key: str) -> Optional[str]:
        """Get value by key."""
        try:
            return await self._client.get(key)
        except RedisError as e:
            logger.warning("redis_get_failed", key=key, error=str(e))
            return None
    
    async def set(
        self,
        key: str,
        value: Any,
        ttl: Optional[int] = None,
        nx: bool = False
    ) -> bool:
        """Set key-value pair."""
        try:
            if not isinstance(value, str):
                value = json.dumps(value)
            
            result = await self._client.set(key, value, ex=ttl, nx=nx)
            return bool(result)
        
        except RedisError as e:
            logger.warning("redis_set_failed", key=key, error=str(e))
            raise CacheError("set", key=key)
    
    async def delete(self, *keys: str) -> int:
        """Delete one or more keys."""
        try:
            return await self._client.delete(*keys)
        except RedisError as e:
            logger.warning("redis_delete_failed", keys=keys, error=str(e))
            return 0
    
    async def exists(self, *keys: str) -> int:
        """Check if keys exist."""
        try:
            return await self._client.exists(*keys)
        except RedisError as e:
            logger.warning("redis_exists_failed", keys=keys, error=str(e))
            return 0
    
    async def acquire_lock(self, lock_name: str, ttl: int = 600) -> bool:
        """Acquire distributed lock."""
        key = f"lock:{lock_name}"
        return await self.set(key, "1", ttl=ttl, nx=True)
    
    async def release_lock(self, lock_name: str) -> bool:
        """Release distributed lock."""
        key = f"lock:{lock_name}"
        result = await self.delete(key)
        return result > 0
    
    async def check_rate_limit(
        self,
        key: str,
        limit: int,
        window: int
    ) -> tuple[bool, int]:
        """Check rate limit using token bucket."""
        rate_key = f"rate:{key}"
        
        try:
            current = await self._client.get(rate_key)
            current_count = int(current) if current else 0
            
            if current_count >= limit:
                return False, 0
            
            pipe = self._client.pipeline()
            pipe.incr(rate_key)
            if current_count == 0:
                pipe.expire(rate_key, window)
            results = await pipe.execute()
            
            new_count = results[0]
            remaining = max(0, limit - new_count)
            
            return new_count <= limit, remaining
            
        except RedisError as e:
            logger.error("rate_limit_check_failed", key=key, error=str(e))
            return True, limit


# Global Redis client instance
_redis_client: Optional[RedisClient] = None


async def get_redis_client() -> RedisClient:
    """Get or create global Redis client."""
    global _redis_client
    
    if _redis_client is None:
        _redis_client = RedisClient()
        await _redis_client.connect()
    
    return _redis_client