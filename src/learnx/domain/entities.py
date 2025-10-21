from datetime import datetime
from typing import Optional
from sqlalchemy import (
    Column, Integer, String, Text, Boolean, DateTime, ForeignKey,
    JSON, Index, UniqueConstraint, BigInteger, Date, Float
)
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.sql import func

Base = declarative_base()


class User(Base):
    """User entity."""
    __tablename__ = "users"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    username = Column(String(100), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=True, index=True)
    password_hash = Column(String(255), nullable=False)
    
    # Profile
    topic = Column(String(200), nullable=False)
    days = Column(Integer, nullable=False)
    minutes_per_day = Column(Integer, nullable=False)
    skill_level = Column(String(50), default="beginner")
    
    # Progress tracking
    total_xp = Column(Integer, default=0)
    current_streak = Column(Integer, default=0)
    longest_streak = Column(Integer, default=0)
    lessons_completed = Column(Integer, default=0)
    
    # Metadata
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    last_active = Column(DateTime)
    is_active = Column(Boolean, default=True)
    
    # Relationships
    plans = relationship("Plan", back_populates="user", cascade="all, delete-orphan")
    items = relationship("Item", back_populates="user", cascade="all, delete-orphan")
    
    def __repr__(self) -> str:
        return f"<User(id={self.id}, username={self.username})>"


class Plan(Base):
    """Learning plan entity."""
    __tablename__ = "plans"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    
    # Plan metadata
    topic = Column(String(200), nullable=False)
    total_days = Column(Integer, nullable=False)
    daily_minutes = Column(Integer, nullable=False)
    
    # Status
    is_active = Column(Boolean, default=True)
    completed = Column(Boolean, default=False)
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    completed_at = Column(DateTime)
    
    # Relationships
    user = relationship("User", back_populates="plans")
    nodes = relationship("PlanNode", back_populates="plan", cascade="all, delete-orphan")
    
    __table_args__ = (
        Index("idx_plan_user_active", "user_id", "is_active"),
    )
    
    def __repr__(self) -> str:
        return f"<Plan(id={self.id}, user_id={self.user_id}, topic={self.topic})>"


class PlanNode(Base):
    """Individual lesson node in a learning plan."""
    __tablename__ = "plan_nodes"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    plan_id = Column(BigInteger, ForeignKey("plans.id", ondelete="CASCADE"), nullable=False)
    
    # Node identification
    node_id = Column(String(100), nullable=False, unique=True, index=True)
    title = Column(String(500), nullable=False)
    description = Column(Text)
    
    # Scheduling
    scheduled_day = Column(Integer, nullable=False)
    eta_minutes = Column(Integer, nullable=False)
    order_index = Column(Integer, nullable=False)
    
    # State management (as per architecture doc)
    state = Column(
        String(50),
        default="pending_generation",
        nullable=False,
        index=True
    )
    
    # Lesson content (JSON)
    lesson = Column(JSON)
    
    # New fields from architecture
    lesson_version = Column(Integer, default=1)
    generated_by_model = Column(Text)
    
    # Generation tracking
    generation_request_id = Column(String(100), unique=True)
    generation_started_at = Column(DateTime)
    generation_completed_at = Column(DateTime)
    
    # Validation
    validated = Column(Boolean, default=False)
    validation_errors = Column(JSON)
    
    # Metadata
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    plan = relationship("Plan", back_populates="nodes")
    chunks = relationship("LessonChunk", back_populates="plan_node", cascade="all, delete-orphan")
    items = relationship("Item", back_populates="plan_node", cascade="all, delete-orphan")
    
    __table_args__ = (
        Index("idx_plannode_plan_order", "plan_id", "order_index"),
        Index("idx_plannode_state", "state"),
        UniqueConstraint("plan_id", "node_id", name="uq_plan_node"),
    )
    
    def __repr__(self) -> str:
        return f"<PlanNode(id={self.id}, node_id={self.node_id}, state={self.state})>"


class LessonChunk(Base):
    """Vector-indexed lesson content chunks."""
    __tablename__ = "lesson_chunks"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    plan_node_id = Column(BigInteger, ForeignKey("plan_nodes.id", ondelete="CASCADE"), nullable=False)
    
    # Chunk data
    chunk_index = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    chunk_type = Column(String(50))  # section, example, practice, etc.
    
    # Embedding
    embedding_status = Column(String(20), default="pending")
    embedding_batch_id = Column(Text)
    embedding_error = Column(Text)
    
    # Metadata
    meta_data = Column(JSON)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    
    # Relationships
    plan_node = relationship("PlanNode", back_populates="chunks")
    
    __table_args__ = (
        Index("idx_lessonchunk_planidx", "plan_node_id", "chunk_index"),
        Index("idx_lessonchunk_status", "embedding_status"),
    )
    
    def __repr__(self) -> str:
        return f"<LessonChunk(id={self.id}, plan_node_id={self.plan_node_id}, chunk_index={self.chunk_index})>"


class Item(Base):
    """Assessment items and user responses."""
    __tablename__ = "items"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    plan_node_id = Column(BigInteger, ForeignKey("plan_nodes.id", ondelete="CASCADE"), nullable=False)
    
    # Item data
    item_type = Column(String(50), nullable=False)  # mcq, short_answer, scenario
    question = Column(Text, nullable=False)
    choices = Column(JSON)  # For MCQ
    correct_answer = Column(Text)
    answer_index = Column(Integer)  # For MCQ
    
    # User response
    user_answer = Column(Text)
    is_correct = Column(Boolean)
    score = Column(Float)
    
    # Feedback
    feedback = Column(Text)
    hints_used = Column(Integer, default=0)
    
    # Timing
    time_spent_seconds = Column(Integer)
    attempts = Column(Integer, default=0)
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    submitted_at = Column(DateTime)
    
    # Relationships
    user = relationship("User", back_populates="items")
    plan_node = relationship("PlanNode", back_populates="items")
    
    __table_args__ = (
        Index("idx_item_user_node", "user_id", "plan_node_id"),
        Index("idx_item_submitted", "submitted_at"),
    )
    
    def __repr__(self) -> str:
        return f"<Item(id={self.id}, type={self.item_type}, user_id={self.user_id})>"


class AgentLog(Base):
    """Audit log for agent operations."""
    __tablename__ = "agent_logs"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Agent info
    agent_type = Column(String(50), nullable=False, index=True)
    operation = Column(String(100), nullable=False)
    
    # Context
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"))
    plan_node_id = Column(BigInteger, ForeignKey("plan_nodes.id", ondelete="SET NULL"))
    
    # Model usage (new fields from architecture)
    model_endpoint = Column(Text)
    model_latency_ms = Column(Integer)
    model_token_estimate = Column(Integer)
    
    # Request/Response
    request_data = Column(JSON)
    response_data = Column(JSON)
    
    # Status
    status = Column(String(20), nullable=False)  # success, failure, timeout
    error_message = Column(Text)
    error_code = Column(String(50))
    
    # Metadata
    correlation_id = Column(String(100), index=True)
    duration_ms = Column(Integer)
    created_at = Column(DateTime, default=func.now(), nullable=False, index=True)
    
    __table_args__ = (
        Index("idx_agentlog_agent_status", "agent_type", "status"),
        Index("idx_agentlog_created", "created_at"),
    )
    
    def __repr__(self) -> str:
        return f"<AgentLog(id={self.id}, agent={self.agent_type}, status={self.status})>"


class ModelUsage(Base):
    """Model usage tracking for cost monitoring."""
    __tablename__ = "model_usage"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    model_name = Column(Text, nullable=False)
    date = Column(Date, nullable=False)
    
    # Usage stats
    tokens_used = Column(BigInteger, default=0)
    calls = Column(Integer, default=0)
    
    # Aggregated metrics
    total_latency_ms = Column(BigInteger, default=0)
    error_count = Column(Integer, default=0)
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    __table_args__ = (
        UniqueConstraint("model_name", "date", name="uq_model_date"),
        Index("idx_modelusage_model_date", "model_name", "date"),
    )
    
    def __repr__(self) -> str:
        return f"<ModelUsage(model={self.model_name}, date={self.date}, tokens={self.tokens_used})>"


class UserProgress(Base):
    """Detailed user progress tracking."""
    __tablename__ = "user_progress"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    plan_node_id = Column(BigInteger, ForeignKey("plan_nodes.id", ondelete="CASCADE"), nullable=False)
    
    # Progress metrics
    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    time_spent_minutes = Column(Integer, default=0)
    
    # Performance
    mastery_score = Column(Float, default=0.0)  # 0.0 to 1.0
    assessment_score = Column(Float)
    attempts = Column(Integer, default=0)
    
    # Engagement
    revisit_count = Column(Integer, default=0)
    hints_used = Column(Integer, default=0)
    
    # Status
    is_struggling = Column(Boolean, default=False)
    needs_remediation = Column(Boolean, default=False)
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    __table_args__ = (
        UniqueConstraint("user_id", "plan_node_id", name="uq_user_progress"),
        Index("idx_userprogress_user", "user_id"),
        Index("idx_userprogress_struggling", "is_struggling"),
    )
    
    def __repr__(self) -> str:
        return f"<UserProgress(user_id={self.user_id}, plan_node_id={self.plan_node_id}, mastery={self.mastery_score})>"
