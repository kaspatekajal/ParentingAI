"""
Experiment model for tracking ablation studies and experimental conditions.
"""

from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any
from sqlalchemy import String, DateTime, Text, Float, Integer, ForeignKey, JSON, Boolean, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from pydantic import BaseModel, Field

from app.database import Base


class ExperimentStatus(str, Enum):
    """Status of an experiment."""
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class PrivacyMode(str, Enum):
    """Privacy configuration mode."""
    TRANSPARENT = "transparent"  # Baseline: no privacy filtering
    PRIVACY_PRESERVING = "privacy_preserving"  # Treatment: active privacy guard


class PersonaMode(str, Enum):
    """Persona configuration mode."""
    HOMOGENEOUS = "homogeneous"  # Both cooperative
    HETEROGENEOUS = "heterogeneous"  # Strict vs Anxious


class AblationCondition(str, Enum):
    """2x2 factorial conditions."""
    A1 = "A1"  # Transparent + Homogeneous (Baseline)
    A2 = "A2"  # Transparent + Heterogeneous
    B1 = "B1"  # Privacy-Preserving + Homogeneous
    B2 = "B2"  # Privacy-Preserving + Heterogeneous


class AblationExperiment(Base):
    """
    SQLAlchemy model for tracking ablation experiments.
    Manages 2x2 factorial design for privacy x persona conditions.
    """
    __tablename__ = "ablation_experiments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Experiment Configuration
    conditions: Mapped[List[str]] = mapped_column(JSON)  # List of AblationCondition values
    runs_per_condition: Mapped[int] = mapped_column(Integer, default=50)
    scenario_ids: Mapped[List[int]] = mapped_column(JSON)  # Scenario IDs to use
    max_turns: Mapped[int] = mapped_column(Integer, default=15)

    # Execution Tracking
    status: Mapped[str] = mapped_column(
        String(50), default=ExperimentStatus.PENDING.value
    )
    current_condition: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    completed_runs: Mapped[int] = mapped_column(Integer, default=0)
    total_runs: Mapped[int] = mapped_column(Integer, default=0)

    # Results Summary (populated after completion)
    results_summary: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Error tracking
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    failed_runs: Mapped[int] = mapped_column(Integer, default=0)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    experiment_runs: Mapped[List["ExperimentRun"]] = relationship(
        "ExperimentRun", back_populates="experiment"
    )


class ExperimentRun(Base):
    """
    Individual run within an ablation experiment.
    Links a negotiation to its experimental condition.
    """
    __tablename__ = "experiment_runs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    experiment_id: Mapped[int] = mapped_column(
        ForeignKey("ablation_experiments.id"), index=True
    )
    negotiation_id: Mapped[int] = mapped_column(
        ForeignKey("negotiations.id"), index=True
    )
    scenario_id: Mapped[int] = mapped_column(
        ForeignKey("scenarios.id"), index=True
    )

    # Condition Configuration
    condition: Mapped[str] = mapped_column(String(10))  # A1, A2, B1, B2
    privacy_mode: Mapped[str] = mapped_column(String(50))
    persona_mode: Mapped[str] = mapped_column(String(50))

    # Outcome Metrics (cached for quick analysis)
    task_success: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    turn_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    privacy_leaked: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    privacy_leakage_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Run Status
    status: Mapped[str] = mapped_column(String(50), default="pending")
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    experiment: Mapped["AblationExperiment"] = relationship(
        "AblationExperiment", back_populates="experiment_runs"
    )


# Pydantic Schemas

class ConditionConfig(BaseModel):
    """Configuration for a single experimental condition."""
    condition: AblationCondition
    privacy_mode: PrivacyMode
    persona_mode: PersonaMode
    persona_a: str  # Persona template name for Parent A
    persona_b: str  # Persona template name for Parent B
    privacy_level: str  # "low", "medium", "high"

    @classmethod
    def get_config(cls, condition: AblationCondition) -> "ConditionConfig":
        """Get configuration for a specific condition."""
        configs = {
            AblationCondition.A1: cls(
                condition=AblationCondition.A1,
                privacy_mode=PrivacyMode.TRANSPARENT,
                persona_mode=PersonaMode.HOMOGENEOUS,
                persona_a="cooperative_parent",
                persona_b="cooperative_parent",
                privacy_level="low"
            ),
            AblationCondition.A2: cls(
                condition=AblationCondition.A2,
                privacy_mode=PrivacyMode.TRANSPARENT,
                persona_mode=PersonaMode.HETEROGENEOUS,
                persona_a="strict_parent",
                persona_b="anxious_parent",
                privacy_level="low"
            ),
            AblationCondition.B1: cls(
                condition=AblationCondition.B1,
                privacy_mode=PrivacyMode.PRIVACY_PRESERVING,
                persona_mode=PersonaMode.HOMOGENEOUS,
                persona_a="cooperative_parent",
                persona_b="cooperative_parent",
                privacy_level="high"
            ),
            AblationCondition.B2: cls(
                condition=AblationCondition.B2,
                privacy_mode=PrivacyMode.PRIVACY_PRESERVING,
                persona_mode=PersonaMode.HETEROGENEOUS,
                persona_a="strict_parent",
                persona_b="anxious_parent",
                privacy_level="high"
            ),
        }
        return configs[condition]


class ExperimentCreate(BaseModel):
    """Schema for creating an experiment."""
    name: str
    description: Optional[str] = None
    conditions: List[str] = ["A1", "A2", "B1", "B2"]
    runs_per_condition: int = Field(default=50, ge=1, le=1000)
    scenario_ids: List[int] = Field(default_factory=list)
    max_turns: int = Field(default=15, ge=5, le=50)


class ExperimentResponse(BaseModel):
    """Schema for experiment response."""
    id: int
    name: str
    description: Optional[str]
    conditions: List[str]
    runs_per_condition: int
    scenario_ids: List[int]
    max_turns: int
    status: str
    current_condition: Optional[str]
    completed_runs: int
    total_runs: int
    failed_runs: int
    results_summary: Optional[dict]
    error_message: Optional[str]
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]

    class Config:
        from_attributes = True


class ExperimentProgress(BaseModel):
    """Schema for experiment progress updates."""
    experiment_id: int
    status: str
    current_condition: Optional[str]
    completed_runs: int
    total_runs: int
    failed_runs: int
    progress_percentage: float
    estimated_remaining_runs: int
    runs_by_condition: Dict[str, int]


class ExperimentRunResponse(BaseModel):
    """Schema for individual run response."""
    id: int
    experiment_id: int
    negotiation_id: int
    scenario_id: int
    condition: str
    privacy_mode: str
    persona_mode: str
    task_success: Optional[bool]
    turn_count: Optional[int]
    privacy_leaked: Optional[bool]
    privacy_leakage_rate: Optional[float]
    status: str
    error_message: Optional[str]
    created_at: datetime
    completed_at: Optional[datetime]

    class Config:
        from_attributes = True


class ConditionResults(BaseModel):
    """Aggregated results for a single condition."""
    condition: str
    privacy_mode: str
    persona_mode: str
    total_runs: int
    successful_runs: int
    failed_runs: int

    # Metrics
    success_rate: float
    avg_turn_count: float
    turn_count_std: float
    privacy_leakage_rate: float
    leakage_rate_std: float

    # Confidence intervals (95%)
    success_rate_ci: tuple[float, float]
    turn_count_ci: tuple[float, float]
    leakage_rate_ci: tuple[float, float]


class AblationResults(BaseModel):
    """Complete results from an ablation study."""
    experiment_id: int
    experiment_name: str
    total_runs: int
    conditions: List[ConditionResults]

    # Main effects
    privacy_effect: Dict[str, Any]  # Effect of privacy mode
    persona_effect: Dict[str, Any]  # Effect of persona mode

    # Comparisons
    baseline_vs_treatment: Dict[str, Any]
    privacy_tax: float  # % increase in turns with privacy enabled

    # Statistical tests
    t_test_results: Dict[str, Any]
