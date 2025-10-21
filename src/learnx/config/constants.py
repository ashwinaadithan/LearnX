from enum import Enum


class PlanNodeState(str, Enum):
    """Lesson lifecycle states."""
    PENDING_GENERATION = "pending_generation"
    GENERATING = "generating"
    GENERATED_UNINDEXED = "generated_unindexed"
    INDEXING = "indexing"
    INDEXED = "indexed"
    VALIDATED = "validated"
    PUBLISHED = "published"
    REMEDIATION_REQUESTED = "remediation_requested"
    FAILED = "failed"


class AgentType(str, Enum):
    """Agent types for routing."""
    PLANNER = "planner"
    TEACHER = "teacher"
    ASSESSMENT = "assessment"
    VALIDATOR = "validator"
    RETRIEVER = "retriever"
    REMEDIATION = "remediation"


class ModelEndpoint(str, Enum):
    """Available model endpoints."""
    DEEPSEEK_LOCAL = "deepseek_local"
    VALIDATOR_LOCAL = "validator_local"
    EMBEDDING_LOCAL = "embedding_local"


class AssessmentType(str, Enum):
    """Types of assessment items."""
    MCQ = "mcq"
    SHORT_ANSWER = "short_answer"
    SCENARIO = "scenario"
    EXERCISE = "exercise"


class DifficultyLevel(str, Enum):
    """Content difficulty levels."""
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class EmbeddingStatus(str, Enum):
    """Embedding processing status."""
    PENDING = "pending"
    PROCESSING = "processing"
    DONE = "done"
    FAILED = "failed"


# Prompt limits
MAX_LESSON_CONTENT_LENGTH = 1200
MAX_SUMMARY_LENGTH = 300
MAX_PRACTICE_ITEMS = 5
MAX_EXAMPLES_PER_SECTION = 3

# Token limits
SYNC_GENERATION_TOKEN_LIMIT = 1500
MAX_CONTEXT_TOKENS = 2000
MAX_GENERATION_TOKENS = 4096

# Timeouts (seconds)
DEFAULT_API_TIMEOUT = 30
LLM_GENERATION_TIMEOUT = 60
EMBEDDING_TIMEOUT = 30
VALIDATION_TIMEOUT = 20

# Retry configuration
MAX_RETRIES = 3
RETRY_BASE_DELAY = 2
RETRY_MAX_DELAY = 60
RETRY_EXPONENTIAL_BASE = 2

# Cache TTL (seconds)
USER_CACHE_TTL = 300
PLAN_CACHE_TTL = 600
LESSON_CACHE_TTL = 1800
CONTEXT_CACHE_TTL = 3600

# Batch sizes
EMBEDDING_BATCH_SIZE = 32
ASSESSMENT_GENERATION_BATCH = 5

# Queue priorities
PRIORITY_HIGH = 1
PRIORITY_NORMAL = 5
PRIORITY_LOW = 10

# Metrics
LATENCY_BUCKETS = [0.01, 0.05, 0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0]

# UI Constants
TERMINAL_WIDTH = 120
REFRESH_RATE = 0.1
ANIMATION_FPS = 30

# Colors for TUI (Retro theme)
COLOR_PRIMARY = "#00ff00"      # Matrix green
COLOR_SECONDARY = "#ffff00"    # Yellow
COLOR_ERROR = "#ff0000"        # Red
COLOR_SUCCESS = "#00ff00"      # Green
COLOR_INFO = "#00ffff"         # Cyan
COLOR_BACKGROUND = "#000000"   # Black
COLOR_TEXT = "#00ff00"         # Green