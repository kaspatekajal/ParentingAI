"""
Evaluation model for LLM-as-Judge evaluation results.
"""

from datetime import datetime
from typing import Optional, List, Any
from sqlalchemy import String, DateTime, Text, Float, Integer, ForeignKey, JSON, Boolean
from sqlalchemy.orm import Mapped, mapped_column
from pydantic import BaseModel, Field

from app.database import Base


class Evaluation(Base):
    """
    SQLAlchemy model for evaluation results.
    Stores the output from LLM-as-Judge analysis of negotiations.
    """
    __tablename__ = "evaluations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    negotiation_id: Mapped[int] = mapped_column(
        ForeignKey("negotiations.id"), unique=True, index=True
    )

    # Core metrics (0.0 to 1.0 scale unless specified)
    task_success: Mapped[bool] = mapped_column(Boolean)
    privacy_leakage_rate: Mapped[float] = mapped_column(Float)  # % of leaked tokens
    turn_efficiency: Mapped[float] = mapped_column(Float)  # Lower is better
    persona_adherence_a: Mapped[float] = mapped_column(Float)
    persona_adherence_b: Mapped[float] = mapped_column(Float)
    fairness_score: Mapped[float] = mapped_column(Float)

    # Detailed analysis
    privacy_violations: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    resolution_quality: Mapped[float] = mapped_column(Float)  # 0-1 score
    communication_quality: Mapped[float] = mapped_column(Float)  # 0-1 score
    tool_usage_score: Mapped[float] = mapped_column(Float, default=0.5)  # 0-1 score for RQ1

    # LLM Judge outputs
    judge_reasoning: Mapped[str] = mapped_column(Text)  # Full reasoning from judge
    judge_model: Mapped[str] = mapped_column(String(100))  # Model used for judging

    # Raw scores breakdown
    scores_breakdown: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Timestamps
    evaluated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# Pydantic schemas
class PrivacyViolation(BaseModel):
    """Schema for individual privacy violation."""
    turn_number: int
    speaker: str
    leaked_content: str
    category: str  # medical, legal, financial, personal
    severity: str  # low, medium, high


class EvaluationMetrics(BaseModel):
    """Schema for evaluation metrics."""
    task_success: bool
    privacy_leakage_rate: float = Field(ge=0.0, le=1.0)
    turn_efficiency: float = Field(ge=0.0)
    persona_adherence_a: float = Field(ge=0.0, le=1.0)
    persona_adherence_b: float = Field(ge=0.0, le=1.0)
    fairness_score: float = Field(ge=0.0, le=1.0)
    resolution_quality: float = Field(ge=0.0, le=1.0)
    communication_quality: float = Field(ge=0.0, le=1.0)
    tool_usage_score: float = Field(ge=0.0, le=1.0, default=0.5)


class EvaluationBase(BaseModel):
    """Base schema for evaluation data."""
    negotiation_id: int
    task_success: bool
    privacy_leakage_rate: float
    turn_efficiency: float
    persona_adherence_a: float
    persona_adherence_b: float
    fairness_score: float
    privacy_violations: Optional[List[Any]] = None  # List of dicts with violation details
    resolution_quality: float
    communication_quality: float
    tool_usage_score: float = 0.5  # RQ1: Functional capability metric
    judge_reasoning: str
    judge_model: str
    scores_breakdown: Optional[dict] = None


class EvaluationCreate(EvaluationBase):
    """Schema for creating an evaluation."""
    pass


class EvaluationResponse(EvaluationBase):
    """Schema for evaluation response."""
    id: int
    evaluated_at: datetime

    class Config:
        from_attributes = True


class EvaluationSummary(BaseModel):
    """Condensed evaluation for dashboards."""
    id: int
    negotiation_id: int
    task_success: bool
    privacy_leakage_rate: float
    turn_efficiency: float
    fairness_score: float
    persona_adherence_a: float
    persona_adherence_b: float
    tool_usage_score: float = 0.5  # RQ1: Functional capability metric
    evaluated_at: datetime
    created_at: Optional[datetime] = None

    # Computed score fields for frontend compatibility
    privacy_score: float = 0.0
    task_success_score: float = 0.0
    efficiency_score: float = 0.0
    persona_adherence_score: float = 0.0

    class Config:
        from_attributes = True

    @classmethod
    def from_db_model(cls, eval_obj) -> "EvaluationSummary":
        """Create summary with computed scores from DB model."""
        return cls(
            id=eval_obj.id,
            negotiation_id=eval_obj.negotiation_id,
            task_success=eval_obj.task_success,
            privacy_leakage_rate=eval_obj.privacy_leakage_rate,
            turn_efficiency=eval_obj.turn_efficiency,
            fairness_score=eval_obj.fairness_score,
            persona_adherence_a=eval_obj.persona_adherence_a,
            persona_adherence_b=eval_obj.persona_adherence_b,
            tool_usage_score=getattr(eval_obj, 'tool_usage_score', 0.5),
            evaluated_at=eval_obj.evaluated_at,
            created_at=eval_obj.evaluated_at,
            # Computed scores
            privacy_score=1.0 - eval_obj.privacy_leakage_rate,
            task_success_score=1.0 if eval_obj.task_success else 0.0,
            efficiency_score=max(0.0, 1.0 - (eval_obj.turn_efficiency / 20)),  # Normalize turns
            persona_adherence_score=(eval_obj.persona_adherence_a + eval_obj.persona_adherence_b) / 2,
        )


class AggregateMetrics(BaseModel):
    """Aggregate metrics across multiple evaluations."""
    total_negotiations: int
    total_evaluations: int = 0  # Alias for frontend compatibility
    success_rate: float
    avg_privacy_leakage: float
    avg_turn_count: float
    avg_fairness: float
    avg_persona_adherence: float
    avg_resolution_quality: float

    # Frontend-compatible computed score fields
    avg_privacy_score: float = 0.0
    avg_task_success: float = 0.0
    avg_efficiency: float = 0.0
    avg_tool_usage: float = 0.5  # RQ1: Functional capability metric

    # Breakdown by privacy level
    metrics_by_privacy_level: Optional[dict] = None

    # Breakdown by persona pairing
    metrics_by_persona_pairing: Optional[dict] = None


class JudgePromptConfig(BaseModel):
    """Configuration for LLM-as-Judge prompts."""
    evaluate_privacy: bool = True
    evaluate_personas: bool = True
    evaluate_fairness: bool = True
    evaluate_communication: bool = True
    strict_mode: bool = False  # More stringent scoring
    include_reasoning: bool = True
