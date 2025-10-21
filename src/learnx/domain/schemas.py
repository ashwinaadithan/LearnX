from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

from learnx.config.constants import PlanNodeState
from learnx.domain.models import (
    PlanNodeSummary,
    PlanSummary,
    AssessmentItem,
    AssessmentResult,
    ProgressUpdate,
    Lesson
)


# =============================================================================
# Auth Schemas
# =============================================================================

class RegisterRequest(BaseModel):
    """Registration request schema."""
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8)
    email: Optional[str] = None
    topic: str = Field(..., min_length=1)
    days: int = Field(..., gt=0, le=365)
    minutes_per_day: int = Field(..., gt=0, le=480)
    skill_level: str = "beginner"


class RegisterResponse(BaseModel):
    """Registration response schema."""
    ok: bool
    user_id: int
    token: str
    message: str = "Registration successful"


class LoginRequest(BaseModel):
    """Login request schema."""
    username: str
    password: str


class LoginResponse(BaseModel):
    """Login response schema."""
    ok: bool
    user_id: int
    token: str
    message: str = "Login successful"


# =============================================================================
# Planner Schemas
# =============================================================================

class PlannerInvokeRequest(BaseModel):
    """Request to invoke planner."""
    user_id: int
    force: bool = False


class PlannerInvokeResponse(BaseModel):
    """Planner invocation response."""
    ok: bool
    plan: List[PlanNodeSummary]
    message: str


# =============================================================================
# Lesson Schemas
# =============================================================================

class LessonStartRequest(BaseModel):
    """Request to start a lesson."""
    request_id: Optional[str] = None
    mode: str = "auto"


class LessonStartResponse(BaseModel):
    """Lesson start response."""
    ok: bool
    status: str  # published, generated_unindexed, queued, in_progress
    state: Optional[PlanNodeState] = None
    lesson: Optional[Lesson] = None
    items: Optional[List[AssessmentItem]] = None
    request_id: Optional[str] = None
    status_url: Optional[str] = None


class LessonStatusResponse(BaseModel):
    """Lesson generation status response."""
    request_id: str
    state: PlanNodeState
    percent_complete: int
    errors: List[str] = Field(default_factory=list)
    lesson_preview: Optional[Dict] = None


# =============================================================================
# Assessment Schemas
# =============================================================================

class AssessmentGenerateResponse(BaseModel):
    """Assessment generation response."""
    ok: bool
    status: str
    items: Optional[List[AssessmentItem]] = None
    request_id: Optional[str] = None


class AssessmentSubmitRequest(BaseModel):
    """Assessment submission request."""
    item_id: int
    answer: str
    time_spent_seconds: Optional[int] = None


class AssessmentSubmitResponse(BaseModel):
    """Assessment submission response."""
    ok: bool
    result: AssessmentResult
    progress: ProgressUpdate


# =============================================================================
# Plan Schemas
# =============================================================================

class PlanGetResponse(BaseModel):
    """Get plan response."""
    ok: bool
    plan: PlanSummary


# =============================================================================
# Error Schema
# =============================================================================

class ErrorResponse(BaseModel):
    """Error response schema."""
    ok: bool = False
    error: Dict[str, Any]