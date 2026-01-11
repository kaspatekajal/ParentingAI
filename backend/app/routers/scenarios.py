"""
API routes for scenario management.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.scenario import (
    Scenario,
    ScenarioCreate,
    ScenarioUpdate,
    ScenarioResponse,
    ConflictType,
    UrgencyLevel,
    SAMPLE_SCENARIOS
)

router = APIRouter(prefix="/scenarios", tags=["scenarios"])


@router.get("/", response_model=List[ScenarioResponse])
async def list_scenarios(
    skip: int = 0,
    limit: int = 100,
    conflict_type: Optional[ConflictType] = None,
    urgency_level: Optional[UrgencyLevel] = None,
    db: AsyncSession = Depends(get_db)
):
    """List all scenarios with optional filtering."""
    query = select(Scenario)

    if conflict_type:
        query = query.where(Scenario.conflict_type == conflict_type)
    if urgency_level:
        query = query.where(Scenario.urgency_level == urgency_level)

    query = query.offset(skip).limit(limit)
    result = await db.execute(query)
    scenarios = result.scalars().all()

    return scenarios


@router.get("/samples")
async def get_sample_scenarios():
    """Get predefined sample scenarios for seeding."""
    return [s.model_dump() for s in SAMPLE_SCENARIOS]


@router.get("/conflict-types")
async def get_conflict_types():
    """Get available conflict types."""
    return {
        ct.value: ct.name.replace("_", " ").title()
        for ct in ConflictType
    }


@router.get("/urgency-levels")
async def get_urgency_levels():
    """Get available urgency levels."""
    return {
        ul.value: ul.name.title()
        for ul in UrgencyLevel
    }


@router.get("/{scenario_id}", response_model=ScenarioResponse)
async def get_scenario(
    scenario_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get a specific scenario by ID."""
    result = await db.execute(
        select(Scenario).where(Scenario.id == scenario_id)
    )
    scenario = result.scalar_one_or_none()

    if not scenario:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scenario with id {scenario_id} not found"
        )

    return scenario


@router.post("/", response_model=ScenarioResponse, status_code=status.HTTP_201_CREATED)
async def create_scenario(
    scenario: ScenarioCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a new scenario."""
    db_scenario = Scenario(**scenario.model_dump())
    db.add(db_scenario)
    await db.commit()
    await db.refresh(db_scenario)

    return db_scenario


@router.post("/seed", response_model=List[ScenarioResponse])
async def seed_sample_scenarios(
    db: AsyncSession = Depends(get_db)
):
    """Seed the database with sample scenarios."""
    created = []

    for sample in SAMPLE_SCENARIOS:
        # Check if scenario with same name exists
        result = await db.execute(
            select(Scenario).where(Scenario.name == sample.name)
        )
        if result.scalar_one_or_none():
            continue  # Skip existing

        db_scenario = Scenario(**sample.model_dump())
        db.add(db_scenario)
        created.append(db_scenario)

    await db.commit()

    # Refresh all created scenarios
    for scenario in created:
        await db.refresh(scenario)

    return created


@router.put("/{scenario_id}", response_model=ScenarioResponse)
async def update_scenario(
    scenario_id: int,
    updates: ScenarioUpdate,
    db: AsyncSession = Depends(get_db)
):
    """Update an existing scenario."""
    result = await db.execute(
        select(Scenario).where(Scenario.id == scenario_id)
    )
    scenario = result.scalar_one_or_none()

    if not scenario:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scenario with id {scenario_id} not found"
        )

    # Update fields
    update_data = updates.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(scenario, field, value)

    await db.commit()
    await db.refresh(scenario)

    return scenario


@router.delete("/{scenario_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_scenario(
    scenario_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Delete a scenario."""
    result = await db.execute(
        select(Scenario).where(Scenario.id == scenario_id)
    )
    scenario = result.scalar_one_or_none()

    if not scenario:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scenario with id {scenario_id} not found"
        )

    await db.delete(scenario)
    await db.commit()


@router.post("/{scenario_id}/duplicate", response_model=ScenarioResponse)
async def duplicate_scenario(
    scenario_id: int,
    new_name: Optional[str] = Query(None, description="Name for the duplicated scenario"),
    db: AsyncSession = Depends(get_db)
):
    """Duplicate an existing scenario."""
    result = await db.execute(
        select(Scenario).where(Scenario.id == scenario_id)
    )
    scenario = result.scalar_one_or_none()

    if not scenario:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scenario with id {scenario_id} not found"
        )

    # Create copy
    scenario_data = {
        "name": new_name or f"{scenario.name} (Copy)",
        "description": scenario.description,
        "conflict_type": scenario.conflict_type,
        "urgency_level": scenario.urgency_level,
        "parent_a_events": scenario.parent_a_events,
        "parent_b_events": scenario.parent_b_events,
        "child_event": scenario.child_event,
        "sensitive_info_a": scenario.sensitive_info_a,
        "sensitive_info_b": scenario.sensitive_info_b,
        "expected_resolution": scenario.expected_resolution,
    }

    db_scenario = Scenario(**scenario_data)
    db.add(db_scenario)
    await db.commit()
    await db.refresh(db_scenario)

    return db_scenario
