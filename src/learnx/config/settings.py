from typing import Optional
from pydantic import Field, PostgresDsn, RedisDsn, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Main application settings."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    # Application
    app_name: str = "LearnX"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = False
    log_level: str = "INFO"
    
    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_reload: bool = True
    api_workers: int = 4
    
    # Security
    secret_key: str = Field(..., min_length=32)
    jwt_algorithm: str = "HS256"
    jwt_expiration_minutes: int = 1440
    bcrypt_rounds: int = 12
    
    # Database
    database_url: PostgresDsn
    db_pool_size: int = 20
    db_max_overflow: int = 10
    db_echo: bool = False
    db_pool_recycle: int = 3600
    
    # Redis
    redis_url: RedisDsn
    redis_max_connections: int = 50
    redis_socket_timeout: int = 5
    redis_socket_connect_timeout: int = 5
    
    # Celery
    celery_broker_url: str
    celery_result_backend: str
    celery_task_always_eager: bool = False
    celery_task_acks_late: bool = True
    celery_worker_prefetch_multiplier: int = 1
    celery_task_time_limit: int = 600
    celery_task_soft_time_limit: int = 540
    
    # Milvus
    milvus_host: str = "localhost"
    milvus_port: int = 19530
    milvus_collection: str = "learnx_chunks"
    milvus_vector_dim: int = 384
    milvus_index_type: str = "HNSW"
    milvus_metric_type: str = "IP"
    milvus_m: int = 16
    milvus_ef_construction: int = 200
    milvus_ef_search: int = 128
    
    # S3/MinIO
    s3_endpoint: str
    s3_access_key: str
    s3_secret_key: str
    s3_bucket: str
    s3_region: str = "us-east-1"
    s3_use_ssl: bool = False
    
    # LLM Configuration
    deepseek_api_url: str
    deepseek_api_key: str
    deepseek_model: str = "deepseek-8b-dist"
    deepseek_max_tokens: int = 4096
    deepseek_temperature: float = 0.7
    deepseek_top_p: float = 0.9
    deepseek_timeout: int = 30
    
    validator_api_url: str
    validator_model: str = "validator-7b"
    validator_temperature: float = 0.3
    validator_timeout: int = 20
    
    embedding_api_url: str
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_batch_size: int = 32
    embedding_timeout: int = 30
    
    # Model Router
    local_sync_threshold: int = 1500
    max_concurrent_requests: int = 8
    circuit_breaker_threshold: int = 5
    circuit_breaker_timeout: int = 60
    circuit_breaker_recovery_timeout: int = 30
    
    # Rate Limiting
    rate_limit_per_user: int = 100
    rate_limit_window: int = 60
    token_quota_per_user_daily: int = 10000
    
    # Monitoring
    prometheus_port: int = 9090
    enable_metrics: bool = True
    
    # ClickHouse
    clickhouse_host: str = "localhost"
    clickhouse_port: int = 8123
    clickhouse_database: str = "learnx_analytics"
    clickhouse_user: str = "default"
    clickhouse_password: str = ""
    
    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, v: PostgresDsn) -> str:
        return str(v)
    
    @field_validator("redis_url")
    @classmethod
    def validate_redis_url(cls, v: RedisDsn) -> str:
        return str(v)
    
    @property
    def is_production(self) -> bool:
        return self.environment == "production"
    
    @property
    def is_development(self) -> bool:
        return self.environment == "development"


# Global settings instance
settings = Settings()