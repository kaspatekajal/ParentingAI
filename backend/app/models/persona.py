"""
Persona model for Big Five personality configurations.
"""

from datetime import datetime
from typing import Optional
from sqlalchemy import String, Float, DateTime, Text
from sqlalchemy.orm import Mapped, mapped_column
from pydantic import BaseModel, Field, field_validator

from app.database import Base


class Persona(Base):
    """
    SQLAlchemy model for storing Big Five personality configurations.
    Each persona represents a parent's personality profile that affects
    how their AI agent behaves during negotiations.
    """
    __tablename__ = "personas"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Big Five personality traits (0.0 to 1.0 scale)
    openness: Mapped[float] = mapped_column(Float, default=0.5)
    conscientiousness: Mapped[float] = mapped_column(Float, default=0.5)
    extraversion: Mapped[float] = mapped_column(Float, default=0.5)
    agreeableness: Mapped[float] = mapped_column(Float, default=0.5)
    neuroticism: Mapped[float] = mapped_column(Float, default=0.5)

    # Privacy level: low (minimal filtering), medium (standard), high (maximum filtering)
    privacy_level: Mapped[str] = mapped_column(String(20), default="medium")

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


# Pydantic schemas for API
class PersonaBase(BaseModel):
    """Base schema for persona data."""
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    openness: float = Field(default=0.5, ge=0.0, le=1.0)
    conscientiousness: float = Field(default=0.5, ge=0.0, le=1.0)
    extraversion: float = Field(default=0.5, ge=0.0, le=1.0)
    agreeableness: float = Field(default=0.5, ge=0.0, le=1.0)
    neuroticism: float = Field(default=0.5, ge=0.0, le=1.0)
    privacy_level: str = Field(default="medium", pattern="^(low|medium|high)$")

    @field_validator('openness', 'conscientiousness', 'extraversion',
                     'agreeableness', 'neuroticism', mode='before')
    @classmethod
    def round_trait(cls, v):
        """Round trait values to 2 decimal places."""
        if isinstance(v, (int, float)):
            return round(float(v), 2)
        return v


class PersonaCreate(PersonaBase):
    """Schema for creating a new persona."""
    pass


class PersonaUpdate(BaseModel):
    """Schema for updating a persona."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    openness: Optional[float] = Field(None, ge=0.0, le=1.0)
    conscientiousness: Optional[float] = Field(None, ge=0.0, le=1.0)
    extraversion: Optional[float] = Field(None, ge=0.0, le=1.0)
    agreeableness: Optional[float] = Field(None, ge=0.0, le=1.0)
    neuroticism: Optional[float] = Field(None, ge=0.0, le=1.0)
    privacy_level: Optional[str] = Field(None, pattern="^(low|medium|high)$")


class PersonaResponse(PersonaBase):
    """Schema for persona response."""
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# Predefined persona templates
PERSONA_TEMPLATES = {
    "strict_parent": PersonaCreate(
        name="Strict Parent",
        description="Highly organized and punctual, prefers clear schedules",
        openness=0.3,
        conscientiousness=0.9,
        extraversion=0.4,
        agreeableness=0.4,
        neuroticism=0.3
    ),
    "flexible_parent": PersonaCreate(
        name="Flexible Parent",
        description="Easy-going, adaptable to schedule changes",
        openness=0.8,
        conscientiousness=0.4,
        extraversion=0.6,
        agreeableness=0.8,
        neuroticism=0.2
    ),
    "anxious_parent": PersonaCreate(
        name="Anxious Parent",
        description="Worried about logistics, needs reassurance",
        openness=0.4,
        conscientiousness=0.7,
        extraversion=0.3,
        agreeableness=0.6,
        neuroticism=0.9
    ),
    "cooperative_parent": PersonaCreate(
        name="Cooperative Parent",
        description="Focused on finding win-win solutions",
        openness=0.7,
        conscientiousness=0.6,
        extraversion=0.5,
        agreeableness=0.9,
        neuroticism=0.3
    ),
    "competitive_parent": PersonaCreate(
        name="Competitive Parent",
        description="Prioritizes own schedule, negotiates firmly",
        openness=0.3,
        conscientiousness=0.7,
        extraversion=0.7,
        agreeableness=0.2,
        neuroticism=0.4
    ),
}
