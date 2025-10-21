from .database.session import (
    get_engine,
    get_session_factory,
    get_db,
    get_db_context,
    init_db
)
from .cache.redis_client import RedisClient, get_redis_client
from .vector.milvus_client import MilvusClient, get_milvus_client
from .storage.s3_client import S3Client, get_s3_client
from .queue.celery_app import celery_app

__all__ = [
    "get_engine",
    "get_session_factory",
    "get_db",
    "get_db_context",
    "init_db",
    "RedisClient",
    "get_redis_client",
    "MilvusClient",
    "get_milvus_client",
    "S3Client",
    "get_s3_client",
    "celery_app"
]


print("✅ Infrastructure layer complete (Part 2)")
print("   - S3/MinIO storage client")
print("   - Celery application with task routing")
print("   - Task logging and monitoring")
print("   - Beat schedule for periodic tasks")
print("\nNext: Repository pattern for data access")