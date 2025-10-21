from .settings import settings, Settings
from .constants import (
    PlanNodeState,
    AgentType,
    ModelEndpoint,
    AssessmentType,
    DifficultyLevel,
    EmbeddingStatus,
    MAX_LESSON_CONTENT_LENGTH,
    MAX_SUMMARY_LENGTH,
    SYNC_GENERATION_TOKEN_LIMIT,
)

__all__ = [
    "settings",
    "Settings",
    "PlanNodeState",
    "AgentType",
    "ModelEndpoint",
    "AssessmentType",
    "DifficultyLevel",
    "EmbeddingStatus",
    "MAX_LESSON_CONTENT_LENGTH",
    "MAX_SUMMARY_LENGTH",
    "SYNC_GENERATION_TOKEN_LIMIT",
]


print("✅ Configuration module complete")
print("   - Type-safe settings with Pydantic")
print("   - Environment variable validation")
print("   - All constants defined")
print("\nNext: Core exceptions and error handling")