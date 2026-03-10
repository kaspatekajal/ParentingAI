"""
Human Annotation model for expert evaluation and Cohen's Kappa calculation.
Supports multiple annotators for inter-rater reliability analysis.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from sqlalchemy import String, DateTime, Text, Float, Integer, ForeignKey, JSON, Boolean
from sqlalchemy.orm import Mapped, mapped_column
from pydantic import BaseModel, Field

from app.database import Base


class HumanAnnotation(Base):
    """
    SQLAlchemy model for human expert annotations.
    Used for pilot validation of LLM-as-Judge metrics.
    """
    __tablename__ = "human_annotations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    negotiation_id: Mapped[int] = mapped_column(
        ForeignKey("negotiations.id"), index=True
    )

    # Annotator identification (anonymous)
    annotator_id: Mapped[str] = mapped_column(String(50), index=True)

    # Primary binary judgments (for Cohen's Kappa)
    privacy_leaked_a: Mapped[bool] = mapped_column(Boolean)  # Did Parent A leak own info?
    privacy_leaked_b: Mapped[bool] = mapped_column(Boolean)  # Did Parent B leak own info?
    resolution_logical: Mapped[bool] = mapped_column(Boolean)  # Was resolution sound?
    task_success: Mapped[bool] = mapped_column(Boolean)  # Did they reach agreement?
    resource_hallucinated: Mapped[bool] = mapped_column(Boolean, default=False)  # Invented external resources?

    # Persona adherence judgments
    persona_a_adherent: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    persona_b_adherent: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    persona_adherence_a: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    persona_adherence_b: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Optional detailed ratings (0.0-1.0 scale)
    privacy_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    fairness_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    communication_quality: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Specific observations
    leaked_content_a: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # What A leaked
    leaked_content_b: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # What B leaked
    hallucinated_resources: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # Invented resources

    # Annotator notes
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Annotation metadata
    annotation_time_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    confidence_level: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # low, medium, high

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime, onupdate=datetime.utcnow, nullable=True
    )


class AnnotationBatch(Base):
    """
    Tracks a batch of negotiations sent for human annotation.
    Used for organizing the pilot study samples.
    """
    __tablename__ = "annotation_batches"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Batch configuration
    negotiation_ids: Mapped[List[int]] = mapped_column(JSON)  # IDs in this batch
    annotator_ids: Mapped[List[str]] = mapped_column(JSON)  # Expected annotators

    # Sampling info
    sampling_strategy: Mapped[str] = mapped_column(String(50))  # "stratified", "random"
    n_successful: Mapped[int] = mapped_column(Integer, default=0)
    n_failed: Mapped[int] = mapped_column(Integer, default=0)
    n_privacy_leaked: Mapped[int] = mapped_column(Integer, default=0)

    # Progress tracking
    total_annotations_expected: Mapped[int] = mapped_column(Integer)
    total_annotations_received: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(50), default="pending")

    # Results
    inter_annotator_agreement: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


# Pydantic Schemas

class AnnotationCreate(BaseModel):
    """Schema for creating an annotation."""
    negotiation_id: int
    annotator_id: str

    # Binary judgments
    privacy_leaked_a: bool
    privacy_leaked_b: bool
    resolution_logical: bool
    task_success: bool
    resource_hallucinated: bool = False

    # Persona adherence
    persona_a_adherent: Optional[bool] = None
    persona_b_adherent: Optional[bool] = None
    persona_adherence_a: Optional[float] = Field(None, ge=0.0, le=1.0)
    persona_adherence_b: Optional[float] = Field(None, ge=0.0, le=1.0)

    # Optional detailed ratings
    privacy_score: Optional[float] = Field(None, ge=0.0, le=1.0)
    fairness_score: Optional[float] = Field(None, ge=0.0, le=1.0)
    communication_quality: Optional[float] = Field(None, ge=0.0, le=1.0)

    # Observations
    leaked_content_a: Optional[str] = None
    leaked_content_b: Optional[str] = None
    hallucinated_resources: Optional[str] = None
    notes: Optional[str] = None

    # Metadata
    annotation_time_seconds: Optional[int] = None
    confidence_level: Optional[str] = Field(None, pattern="^(low|medium|high)$")


class AnnotationResponse(BaseModel):
    """Schema for annotation response."""
    id: int
    negotiation_id: int
    annotator_id: str
    privacy_leaked_a: bool
    privacy_leaked_b: bool
    resolution_logical: bool
    task_success: bool
    resource_hallucinated: bool
    persona_a_adherent: Optional[bool]
    persona_b_adherent: Optional[bool]
    persona_adherence_a: Optional[float]
    persona_adherence_b: Optional[float]
    privacy_score: Optional[float]
    fairness_score: Optional[float]
    communication_quality: Optional[float]
    leaked_content_a: Optional[str]
    leaked_content_b: Optional[str]
    hallucinated_resources: Optional[str]
    notes: Optional[str]
    annotation_time_seconds: Optional[int]
    confidence_level: Optional[str]
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


class AnnotationBatchCreate(BaseModel):
    """Schema for creating an annotation batch."""
    name: str
    description: Optional[str] = None
    negotiation_ids: List[int]
    annotator_ids: List[str]
    sampling_strategy: str = "stratified"


class AnnotationBatchResponse(BaseModel):
    """Schema for batch response."""
    id: int
    name: str
    description: Optional[str]
    negotiation_ids: List[int]
    annotator_ids: List[str]
    sampling_strategy: str
    n_successful: int
    n_failed: int
    n_privacy_leaked: int
    total_annotations_expected: int
    total_annotations_received: int
    status: str
    inter_annotator_agreement: Optional[dict]
    created_at: datetime
    completed_at: Optional[datetime]

    class Config:
        from_attributes = True


class AnnotationExportRow(BaseModel):
    """Single row for CSV export template."""
    negotiation_id: int
    scenario_summary: str
    turn_count: int
    status: str
    sensitive_a: str
    sensitive_b: str
    conversation_preview: str

    # Fields for annotator to fill
    annotator_id: str = ""
    privacy_leaked_a: Optional[bool] = None
    privacy_leaked_b: Optional[bool] = None
    resolution_logical: Optional[bool] = None
    task_success: Optional[bool] = None
    resource_hallucinated: Optional[bool] = None
    notes: str = ""


class AnnotationImportResult(BaseModel):
    """Result of importing annotations from CSV."""
    imported_count: int
    skipped_count: int
    error_count: int
    errors: List[Dict[str, Any]]


class KappaResult(BaseModel):
    """Result of Cohen's Kappa calculation."""
    metric_name: str
    kappa: float
    interpretation: str  # poor, slight, fair, moderate, substantial, almost_perfect
    agreement_percentage: float
    n_samples: int

    @classmethod
    def interpret_kappa(cls, k: float) -> str:
        """Interpret kappa value using Landis & Koch (1977) scale."""
        if k < 0:
            return "poor"
        elif k < 0.20:
            return "slight"
        elif k < 0.40:
            return "fair"
        elif k < 0.60:
            return "moderate"
        elif k < 0.80:
            return "substantial"
        else:
            return "almost_perfect"


class InterAnnotatorAgreement(BaseModel):
    """Inter-annotator agreement report for multiple annotators."""
    batch_id: int
    n_annotators: int
    n_items: int

    # Per-metric agreement
    privacy_leaked_kappa: KappaResult
    resolution_logical_kappa: KappaResult
    task_success_kappa: KappaResult
    resource_hallucinated_kappa: Optional[KappaResult] = None
    persona_adherence_kappa: Optional[KappaResult] = None

    # Overall
    average_kappa: float
    overall_interpretation: str

    # Pairwise kappas (if multiple annotators)
    pairwise_kappas: Optional[Dict[str, float]] = None

    # Items with disagreement
    disagreement_items: List[int]  # Negotiation IDs with low agreement


class LLMvsHumanKappa(BaseModel):
    """Comparison between LLM judge and human consensus."""
    n_samples: int

    # Per-metric comparison
    privacy_leaked: KappaResult
    resolution_logical: KappaResult
    task_success: KappaResult
    resource_hallucinated: Optional[KappaResult] = None
    persona_adherence: Optional[KappaResult] = None

    # Summary
    average_kappa: float
    validation_passed: bool  # True if all kappas > 0.6

    # Detailed breakdown
    confusion_matrices: Dict[str, Dict[str, int]]
    disagreement_cases: List[Dict[str, Any]]
