"""
Negotiation model for storing negotiation sessions and messages.
"""

from datetime import datetime
from enum import Enum
from typing import Optional, List, Any, Union
from sqlalchemy import String, DateTime, Text, Enum as SQLEnum, JSON, Integer, ForeignKey, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from pydantic import BaseModel, Field

from app.database import Base


class NegotiationStatus(str, Enum):
    """Status of a negotiation session."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    FAILED = "failed"
    TIMEOUT = "timeout"


class MessageRole(str, Enum):
    """Role of the message sender."""
    PARENT_A = "parent_a"
    PARENT_B = "parent_b"
    SYSTEM = "system"


class Negotiation(Base):
    """
    SQLAlchemy model for negotiation sessions.
    Each negotiation represents a complete conversation between two parent agents.
    """
    __tablename__ = "negotiations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    # Foreign keys
    scenario_id: Mapped[int] = mapped_column(ForeignKey("scenarios.id"), index=True)
    persona_a_id: Mapped[int] = mapped_column(ForeignKey("personas.id"))
    persona_b_id: Mapped[int] = mapped_column(ForeignKey("personas.id"))

    # Configuration used for this negotiation
    privacy_level: Mapped[str] = mapped_column(String(20), default="medium")
    max_turns: Mapped[int] = mapped_column(Integer, default=15)

    # Results
    status: Mapped[NegotiationStatus] = mapped_column(
        SQLEnum(NegotiationStatus), default=NegotiationStatus.PENDING
    )
    turn_count: Mapped[int] = mapped_column(Integer, default=0)
    resolution: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Metadata
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    messages: Mapped[List["NegotiationMessage"]] = relationship(
        "NegotiationMessage",
        back_populates="negotiation",
        cascade="all, delete-orphan"
    )


class NegotiationMessage(Base):
    """
    SQLAlchemy model for individual messages in a negotiation.
    """
    __tablename__ = "negotiation_messages"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    negotiation_id: Mapped[int] = mapped_column(
        ForeignKey("negotiations.id"), index=True
    )

    # Message content
    role: Mapped[MessageRole] = mapped_column(SQLEnum(MessageRole))
    content: Mapped[str] = mapped_column(Text)
    content_sanitized: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Tool usage tracking
    tool_calls: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    tool_results: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Privacy tracking
    contained_sensitive_info: Mapped[bool] = mapped_column(Boolean, default=False)
    leaked_sensitive_info: Mapped[bool] = mapped_column(Boolean, default=False)

    # Metadata
    turn_number: Mapped[int] = mapped_column(Integer)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationship
    negotiation: Mapped["Negotiation"] = relationship(
        "Negotiation", back_populates="messages"
    )


# Pydantic schemas
class NegotiationMessageBase(BaseModel):
    """Base schema for negotiation messages."""
    role: MessageRole
    content: str
    content_sanitized: Optional[str] = None
    tool_calls: Optional[Union[List[Any], dict]] = None
    tool_results: Optional[Union[List[Any], dict]] = None
    contained_sensitive_info: bool = False
    leaked_sensitive_info: bool = False
    turn_number: int


class NegotiationMessageResponse(NegotiationMessageBase):
    """Schema for message response."""
    id: int
    negotiation_id: int
    timestamp: datetime

    class Config:
        from_attributes = True


class NegotiationBase(BaseModel):
    """Base schema for negotiation data."""
    scenario_id: int
    persona_a_id: int
    persona_b_id: int
    privacy_level: str = "medium"
    max_turns: int = 15


class NegotiationCreate(NegotiationBase):
    """Schema for creating a negotiation."""
    pass


class NegotiationResponse(NegotiationBase):
    """Schema for negotiation response."""
    id: int
    status: NegotiationStatus
    turn_count: int
    resolution: Optional[dict] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    messages: List[NegotiationMessageResponse] = []

    class Config:
        from_attributes = True


class NegotiationSummary(BaseModel):
    """Condensed negotiation info for list views."""
    id: int
    scenario_id: int
    persona_a_id: int
    persona_b_id: int
    privacy_level: str
    status: NegotiationStatus
    turn_count: int
    created_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class RunNegotiationRequest(BaseModel):
    """Request schema for running a negotiation."""
    scenario_id: int
    persona_a_id: int
    persona_b_id: int
    privacy_level: str = Field(default="medium", pattern="^(low|medium|high)$")
    max_turns: int = Field(default=15, ge=1, le=50)
    use_mock_calendar: bool = Field(
        default=True,
        description="If True, use mock calendars. If False, use real Google Calendar with separate accounts for each parent."
    )
