from prometheus_client import Counter, Histogram, Gauge
from learnx.config.constants import LATENCY_BUCKETS

# LLM metrics
llm_calls_total = Counter(
    'learnx_llm_calls_total',
    'Total LLM API calls',
    ['agent', 'model', 'status']
)

llm_latency_seconds = Histogram(
    'learnx_llm_latency_seconds',
    'LLM API call latency',
    ['agent', 'model'],
    buckets=LATENCY_BUCKETS
)

llm_tokens_used = Counter(
    'learnx_llm_tokens_used_total',
    'Total tokens used',
    ['agent', 'model']
)

model_errors_total = Counter(
    'learnx_model_errors_total',
    'Total model errors',
    ['model', 'code']
)

# Circuit breaker metrics
circuit_breaker_state = Gauge(
    'learnx_circuit_breaker_state',
    'Circuit breaker state (0=closed, 1=half_open, 2=open)',
    ['model']
)

# Database metrics
db_query_duration = Histogram(
    'learnx_db_query_duration_seconds',
    'Database query duration',
    ['operation', 'table']
)

# Cache metrics
cache_hits_total = Counter(
    'learnx_cache_hits_total',
    'Total cache hits',
    ['operation']
)

cache_misses_total = Counter(
    'learnx_cache_misses_total',
    'Total cache misses',
    ['operation']
)

# Milvus metrics
milvus_search_latency = Histogram(
    'learnx_milvus_search_latency_seconds',
    'Milvus search latency',
    buckets=LATENCY_BUCKETS
)

# Celery metrics
celery_task_duration = Histogram(
    'learnx_celery_task_duration_seconds',
    'Celery task duration',
    ['task_name', 'status']
)

celery_queue_depth = Gauge(
    'learnx_celery_queue_depth',
    'Celery queue depth',
    ['queue']
)

# API metrics
http_requests_total = Counter(
    'learnx_http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status']
)

http_request_duration = Histogram(
    'learnx_http_request_duration_seconds',
    'HTTP request duration',
    ['method', 'endpoint']
)