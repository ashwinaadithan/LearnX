from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, validator, ConfigDict
from enum import Enum

from learnx.config.constants import (
    PlanNodeState,
    AssessmentType,
    DifficultyLevel,
    MAX_LESSON_CONTENT_LENGTH,
    MAX_SUMMARY_LENGTH
)


# User Models
class UserProfile(BaseModel):
    """User profile information."""
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    username: str
    email: Optional[str] = None
    topic: str
    days: int
    minutes_per_day: int
    skill_level: str = "beginner"
    total_xp: int = 0
    current_streak: int = 0
    lessons_completed: int = 0
    created_at: datetime


class UserCreate(BaseModel):
    """User creation request."""
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8)
    email: Optional[str] = None
    topic: str = Field(..., min_length=1, max_length=200)
    days: int = Field(..., gt=0, le=365)
    minutes_per_day: int = Field(..., gt=0, le=480)
    skill_level: str = "beginner"


class UserLogin(BaseModel):
    """User login request."""
    username: str
    password: str


# Lesson Models
class LessonExample(BaseModel):
    """Example within a lesson section."""
    input: str = Field(..., alias="in")
    output: str = Field(..., alias="out")
    explanation: Optional[str] = None


class PracticeItem(BaseModel):
    """Practice exercise within a lesson."""
    type: AssessmentType
    prompt: str
    choices: Optional[List[str]] = None
    answer_index: Optional[int] = None
    answer: Optional[str] = None
    explanation: Optional[str] = None


class LessonSection(BaseModel):
    """Section within a lesson."""
    title: str = Field(..., max_length=200)
    content: str = Field(..., max_length=MAX_LESSON_CONTENT_LENGTH)
    examples: List[LessonExample] = Field(default_factory=list, max_items=3)
    practice: List[PracticeItem] = Field(default_factory=list, max_items=5)


class LessonMetadata(BaseModel):
    """Lesson metadata."""
    topic: str
    level: DifficultyLevel
    prerequisites: List[str] = Field(default_factory=list)
    learning_objectives: List[str] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)


class Lesson(BaseModel):
    """Complete lesson structure."""
    lesson_id: str
    title: str
    summary: str = Field(..., max_length=MAX_SUMMARY_LENGTH)
    sections: List[LessonSection]
    estimated_minutes: int = Field(..., gt=0)
    metadata: LessonMetadata
    
    @validator("sections")
    def validate_sections(cls, v):
        if not v:
            raise ValueError("Lesson must have at least one section")
        return v


# Plan Models
class PlanNodeSummary(BaseModel):
    """Summary of a plan node for API responses."""
    model_config = ConfigDict(from_attributes=True)
    
    node_id: str
    title: str
    scheduled_day: int
    eta_minutes: int
    state: PlanNodeState
    validated: bool
    order_index: int


class PlanSummary(BaseModel):
    """Learning plan summary."""
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    topic: str
    total_days: int
    daily_minutes: int
    is_active: bool
    nodes: List[PlanNodeSummary]


# Assessment Models
class AssessmentItem(BaseModel):
    """Assessment item for user completion."""
    id: int
    item_type: AssessmentType
    question: str
    choices: Optional[List[str]] = None
    hints_available: int = 0


class AssessmentSubmission(BaseModel):
    """User's assessment submission."""
    item_id: int
    answer: str
    time_spent_seconds: Optional[int] = None


class AssessmentResult(BaseModel):
    """Assessment result after scoring."""
    item_id: int
    is_correct: bool
    score: float = Field(..., ge=0.0, le=1.0)
    feedback: str
    correct_answer: Optional[str] = None
    xp_earned: int = 0


# Progress Models
class ProgressUpdate(BaseModel):
    """User progress update."""
    plan_node_id: int
    mastery_score: float = Field(..., ge=0.0, le=1.0)
    time_spent_minutes: int
    xp_earned: int


class MasteryMetrics(BaseModel):
    """Mastery tracking metrics."""
    current_level: float = Field(..., ge=0.0, le=1.0)
    total_xp: int
    lessons_completed: int
    current_streak: int
    performance_trend: str  # improving, stable, declining


# Generation Requests
class LessonGenerationRequest(BaseModel):
    """Request to generate a lesson."""
    user_id: int
    node_id: str
    request_id: Optional[str] = None
    mode: str = "auto"  # auto, sync, async
    force_regenerate: bool = False


class LessonGenerationStatus(BaseModel):
    """Status of lesson generation."""
    request_id: str
    state: PlanNodeState
    percent_complete: int = Field(..., ge=0, le=100)
    errors: List[str] = Field(default_factory=list)
    lesson_preview: Optional[Dict[str, Any]] = None
    estimated_completion_seconds: Optional[int] = None


# API Response Models
class APIResponse(BaseModel):
    """Standard API response wrapper."""
    ok: bool
    message: Optional[str] = None
    data: Optional[Any] = None
    error: Optional[Dict[str, Any]] = None


class PaginatedResponse(BaseModel):
    """Paginated API response."""
    items: List[Any]
    total: int
    page: int
    page_size: int
    has_next: bool
    has_prev: bool
