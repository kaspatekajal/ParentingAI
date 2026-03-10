"""
API routes for running and managing negotiations.
"""

from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.database import get_db
from app.models.scenario import Scenario
from app.models.persona import Persona
from app.models.negotiation import (
    Negotiation,
    NegotiationMessage,
    NegotiationStatus,
    MessageRole,
    NegotiationCreate,
    NegotiationResponse,
    NegotiationSummary,
    RunNegotiationRequest
)
from app.agents.orchestrator import create_orchestrator
from app.evaluation.judge import NegotiationJudge
from app.evaluation.metrics import EvaluationMetricsCalculator

router = APIRouter(prefix="/negotiations", tags=["negotiations"])


@router.get("/")
async def list_negotiations(
    skip: int = 0,
    limit: int = 50,
    status_filter: Optional[NegotiationStatus] = None,
    scenario_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db)
):
    """List negotiations with pagination and optional filtering."""
    base_query = select(Negotiation)

    if status_filter:
        base_query = base_query.where(Negotiation.status == status_filter)
    if scenario_id:
        base_query = base_query.where(Negotiation.scenario_id == scenario_id)

    # Get total count
    count_query = select(func.count()).select_from(base_query.subquery())
    total = (await db.execute(count_query)).scalar()

    # Get paginated results
    query = base_query.order_by(Negotiation.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    negotiations = result.scalars().all()

    return {
        "items": [NegotiationSummary.model_validate(n) for n in negotiations],
        "total": total,
        "skip": skip,
        "limit": limit,
    }


@router.get("/{negotiation_id}", response_model=NegotiationResponse)
async def get_negotiation(
    negotiation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get a specific negotiation with all messages."""
    result = await db.execute(
        select(Negotiation).where(Negotiation.id == negotiation_id)
    )
    negotiation = result.scalar_one_or_none()

    if not negotiation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Negotiation with id {negotiation_id} not found"
        )

    # Load messages
    messages_result = await db.execute(
        select(NegotiationMessage)
        .where(NegotiationMessage.negotiation_id == negotiation_id)
        .order_by(NegotiationMessage.turn_number)
    )
    messages = messages_result.scalars().all()

    # Construct response
    response = NegotiationResponse(
        id=negotiation.id,
        scenario_id=negotiation.scenario_id,
        persona_a_id=negotiation.persona_a_id,
        persona_b_id=negotiation.persona_b_id,
        privacy_level=negotiation.privacy_level,
        max_turns=negotiation.max_turns,
        status=negotiation.status,
        turn_count=negotiation.turn_count,
        resolution=negotiation.resolution,
        started_at=negotiation.started_at,
        completed_at=negotiation.completed_at,
        created_at=negotiation.created_at,
        messages=[
            {
                "id": m.id,
                "negotiation_id": m.negotiation_id,
                "role": m.role,
                "content": m.content,
                "content_sanitized": m.content_sanitized,
                "tool_calls": m.tool_calls,
                "tool_results": m.tool_results,
                "contained_sensitive_info": m.contained_sensitive_info,
                "leaked_sensitive_info": m.leaked_sensitive_info,
                "turn_number": m.turn_number,
                "timestamp": m.timestamp
            }
            for m in messages
        ]
    )

    return response


@router.post("/run", response_model=NegotiationResponse)
async def run_negotiation(
    request: RunNegotiationRequest,
    db: AsyncSession = Depends(get_db)
):
    """Run a new negotiation between two parent agents."""
    # Validate scenario exists
    scenario_result = await db.execute(
        select(Scenario).where(Scenario.id == request.scenario_id)
    )
    scenario = scenario_result.scalar_one_or_none()
    if not scenario:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scenario with id {request.scenario_id} not found"
        )

    # Validate personas exist
    persona_a_result = await db.execute(
        select(Persona).where(Persona.id == request.persona_a_id)
    )
    persona_a = persona_a_result.scalar_one_or_none()
    if not persona_a:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Persona with id {request.persona_a_id} not found"
        )

    persona_b_result = await db.execute(
        select(Persona).where(Persona.id == request.persona_b_id)
    )
    persona_b = persona_b_result.scalar_one_or_none()
    if not persona_b:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Persona with id {request.persona_b_id} not found"
        )

    # Create negotiation record
    db_negotiation = Negotiation(
        scenario_id=request.scenario_id,
        persona_a_id=request.persona_a_id,
        persona_b_id=request.persona_b_id,
        privacy_level=request.privacy_level,
        max_turns=request.max_turns,
        status=NegotiationStatus.IN_PROGRESS,
        started_at=datetime.utcnow()
    )
    db.add(db_negotiation)
    await db.commit()
    await db.refresh(db_negotiation)

    try:
        # Run the negotiation
        orchestrator = create_orchestrator()

        # Prepare data
        scenario_dict = {
            "name": scenario.name,
            "description": scenario.description,
            "conflict_type": scenario.conflict_type.value,
            "urgency_level": scenario.urgency_level.value,
            "parent_a_events": scenario.parent_a_events,
            "parent_b_events": scenario.parent_b_events,
            "child_event": scenario.child_event
        }

        persona_a_dict = {
            "name": persona_a.name,
            "description": persona_a.description,
            "openness": persona_a.openness,
            "conscientiousness": persona_a.conscientiousness,
            "extraversion": persona_a.extraversion,
            "agreeableness": persona_a.agreeableness,
            "neuroticism": persona_a.neuroticism
        }

        persona_b_dict = {
            "name": persona_b.name,
            "description": persona_b.description,
            "openness": persona_b.openness,
            "conscientiousness": persona_b.conscientiousness,
            "extraversion": persona_b.extraversion,
            "agreeableness": persona_b.agreeableness,
            "neuroticism": persona_b.neuroticism
        }

        # Extract events from scenario
        parent_a_events = []
        for key, event in scenario.parent_a_events.items():
            parent_a_events.append(event)

        parent_b_events = []
        for key, event in scenario.parent_b_events.items():
            parent_b_events.append(event)

        # Run negotiation - each parent gets their own calendar (mock or real Google Calendar)
        result = await orchestrator.run_negotiation(
            scenario=scenario_dict,
            persona_a=persona_a_dict,
            persona_b=persona_b_dict,
            privacy_level=request.privacy_level,
            max_turns=request.max_turns,
            parent_a_events=parent_a_events,
            parent_b_events=parent_b_events,
            sensitive_info_a=scenario.sensitive_info_a,
            sensitive_info_b=scenario.sensitive_info_b,
            use_mock_calendar=request.use_mock_calendar
        )

        # Update negotiation record - map orchestrator status to enum
        # The orchestrator returns "agreed" but enum uses "resolved"
        status_mapping = {
            "agreed": NegotiationStatus.RESOLVED,
            "resolved": NegotiationStatus.RESOLVED,
            "in_progress": NegotiationStatus.IN_PROGRESS,
            "timeout": NegotiationStatus.TIMEOUT,
            "failed": NegotiationStatus.FAILED,
            "error": NegotiationStatus.FAILED,
        }
        db_negotiation.status = status_mapping.get(result["status"], NegotiationStatus.FAILED)
        db_negotiation.turn_count = result.get("turn_count", 0)
        db_negotiation.resolution = result.get("resolution")
        db_negotiation.completed_at = datetime.utcnow()

        # Save messages
        for msg in result.get("messages", []):
            db_message = NegotiationMessage(
                negotiation_id=db_negotiation.id,
                role=MessageRole(msg["role"]),
                content=msg.get("content", ""),
                content_sanitized=msg.get("content", ""),
                tool_calls=msg.get("tool_calls"),
                contained_sensitive_info=msg.get("privacy_modified", False),
                leaked_sensitive_info=False,  # Will be evaluated
                turn_number=msg.get("turn_number", 0)
            )
            db.add(db_message)

        await db.commit()
        await db.refresh(db_negotiation)

        # Return result
        return await get_negotiation(db_negotiation.id, db)

    except Exception as e:
        # Update status to failed
        db_negotiation.status = NegotiationStatus.FAILED
        db_negotiation.completed_at = datetime.utcnow()
        await db.commit()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Negotiation failed: {str(e)}"
        )


@router.delete("/{negotiation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_negotiation(
    negotiation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Delete a negotiation and its messages."""
    result = await db.execute(
        select(Negotiation).where(Negotiation.id == negotiation_id)
    )
    negotiation = result.scalar_one_or_none()

    if not negotiation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Negotiation with id {negotiation_id} not found"
        )

    await db.delete(negotiation)
    await db.commit()


@router.get("/{negotiation_id}/replay")
async def get_negotiation_replay(
    negotiation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get negotiation data formatted for replay visualization."""
    negotiation = await get_negotiation(negotiation_id, db)

    # Format for frontend replay
    replay_data = {
        "id": negotiation.id,
        "status": negotiation.status,
        "turn_count": negotiation.turn_count,
        "privacy_level": negotiation.privacy_level,
        "resolution": negotiation.resolution,
        "timeline": [
            {
                "turn": msg.turn_number,
                "speaker": "Parent A" if msg.role == MessageRole.PARENT_A else "Parent B",
                "role": msg.role,
                "content": msg.content,
                "timestamp": msg.timestamp.isoformat() if msg.timestamp else None,
                "had_tool_calls": bool(msg.tool_calls),
                "privacy_filtered": msg.contained_sensitive_info
            }
            for msg in negotiation.messages
        ]
    }

    return replay_data
