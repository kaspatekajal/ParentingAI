"""
API routes for persona management.
"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.persona import (
    Persona,
    PersonaCreate,
    PersonaUpdate,
    PersonaResponse,
    PERSONA_TEMPLATES
)

router = APIRouter(prefix="/personas", tags=["personas"])


@router.get("/", response_model=List[PersonaResponse])
async def list_personas(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    """List all personas."""
    result = await db.execute(
        select(Persona).offset(skip).limit(limit)
    )
    personas = result.scalars().all()
    return personas


@router.get("/templates")
async def get_persona_templates():
    """Get predefined persona templates."""
    return {
        name: template.model_dump()
        for name, template in PERSONA_TEMPLATES.items()
    }


@router.get("/{persona_id}", response_model=PersonaResponse)
async def get_persona(
    persona_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get a specific persona by ID."""
    result = await db.execute(
        select(Persona).where(Persona.id == persona_id)
    )
    persona = result.scalar_one_or_none()

    if not persona:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Persona with id {persona_id} not found"
        )

    return persona


@router.post("/", response_model=PersonaResponse, status_code=status.HTTP_201_CREATED)
async def create_persona(
    persona: PersonaCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a new persona."""
    # Check for duplicate name
    result = await db.execute(
        select(Persona).where(Persona.name == persona.name)
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Persona with name '{persona.name}' already exists"
        )

    db_persona = Persona(**persona.model_dump())
    db.add(db_persona)
    await db.commit()
    await db.refresh(db_persona)

    return db_persona


@router.post("/from-template/{template_name}", response_model=PersonaResponse)
async def create_from_template(
    template_name: str,
    custom_name: str = None,
    db: AsyncSession = Depends(get_db)
):
    """Create a persona from a predefined template."""
    if template_name not in PERSONA_TEMPLATES:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Template '{template_name}' not found. Available: {list(PERSONA_TEMPLATES.keys())}"
        )

    template = PERSONA_TEMPLATES[template_name]
    persona_data = template.model_dump()

    if custom_name:
        persona_data["name"] = custom_name

    # Check for duplicate name
    result = await db.execute(
        select(Persona).where(Persona.name == persona_data["name"])
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Persona with name '{persona_data['name']}' already exists"
        )

    db_persona = Persona(**persona_data)
    db.add(db_persona)
    await db.commit()
    await db.refresh(db_persona)

    return db_persona


@router.put("/{persona_id}", response_model=PersonaResponse)
async def update_persona(
    persona_id: int,
    updates: PersonaUpdate,
    db: AsyncSession = Depends(get_db)
):
    """Update an existing persona."""
    result = await db.execute(
        select(Persona).where(Persona.id == persona_id)
    )
    persona = result.scalar_one_or_none()

    if not persona:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Persona with id {persona_id} not found"
        )

    # Update fields
    update_data = updates.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(persona, field, value)

    await db.commit()
    await db.refresh(persona)

    return persona


@router.delete("/{persona_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_persona(
    persona_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Delete a persona."""
    result = await db.execute(
        select(Persona).where(Persona.id == persona_id)
    )
    persona = result.scalar_one_or_none()

    if not persona:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Persona with id {persona_id} not found"
        )

    await db.delete(persona)
    await db.commit()
