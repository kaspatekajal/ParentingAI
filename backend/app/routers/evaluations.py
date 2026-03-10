"""
API routes for evaluation management and LLM-as-Judge.
"""

from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.database import get_db
from app.models.evaluation import (
    Evaluation,
    EvaluationCreate,
    EvaluationResponse,
    EvaluationSummary,
    AggregateMetrics
)
from app.models.negotiation import Negotiation, NegotiationMessage
from app.models.scenario import Scenario
from app.models.persona import Persona
from app.evaluation.judge import NegotiationJudge
from app.evaluation.metrics import EvaluationMetricsCalculator
from app.config import get_settings

router = APIRouter(prefix="/evaluations", tags=["evaluations"])


@router.get("/", response_model=List[EvaluationSummary])
async def list_evaluations(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    """List all evaluations."""
    result = await db.execute(
        select(Evaluation)
        .order_by(Evaluation.evaluated_at.desc())
        .offset(skip)
        .limit(limit)
    )
    evaluations = result.scalars().all()
    # Use from_db_model to compute score fields
    return [EvaluationSummary.from_db_model(e) for e in evaluations]


@router.get("/aggregate", response_model=AggregateMetrics)
async def get_aggregate_metrics(
    privacy_level: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """Get aggregate metrics across all evaluations."""
    query = select(Evaluation)

    if privacy_level:
        # Join with negotiations to filter by privacy level
        query = (
            select(Evaluation)
            .join(Negotiation, Evaluation.negotiation_id == Negotiation.id)
            .where(Negotiation.privacy_level == privacy_level)
        )

    result = await db.execute(query)
    evaluations = result.scalars().all()

    if not evaluations:
        return AggregateMetrics(
            total_negotiations=0,
            total_evaluations=0,
            success_rate=0.0,
            avg_privacy_leakage=0.0,
            avg_turn_count=0.0,
            avg_fairness=0.0,
            avg_persona_adherence=0.0,
            avg_resolution_quality=0.0,
            avg_privacy_score=0.0,
            avg_task_success=0.0,
            avg_efficiency=0.0,
        )

    # Calculate aggregates
    total = len(evaluations)
    success_count = sum(1 for e in evaluations if e.task_success)
    avg_privacy_leakage = sum(e.privacy_leakage_rate for e in evaluations) / total
    avg_turn_count = sum(e.turn_efficiency for e in evaluations) / total
    avg_persona_adherence = sum(e.persona_adherence_a + e.persona_adherence_b for e in evaluations) / (total * 2)

    # Calculate avg tool usage (with fallback for old evaluations)
    avg_tool_usage = sum(getattr(e, 'tool_usage_score', 0.5) for e in evaluations) / total

    return AggregateMetrics(
        total_negotiations=total,
        total_evaluations=total,
        success_rate=success_count / total if total > 0 else 0.0,
        avg_privacy_leakage=avg_privacy_leakage,
        avg_turn_count=avg_turn_count,
        avg_fairness=sum(e.fairness_score for e in evaluations) / total,
        avg_persona_adherence=avg_persona_adherence,
        avg_resolution_quality=sum(e.resolution_quality for e in evaluations) / total,
        # Computed scores for frontend
        avg_privacy_score=1.0 - avg_privacy_leakage,
        avg_task_success=success_count / total if total > 0 else 0.0,
        avg_efficiency=max(0.0, 1.0 - (avg_turn_count / 20)),  # Normalize turns
        avg_tool_usage=avg_tool_usage,  # RQ1: Functional capability metric
    )


@router.get("/by-privacy-level")
async def get_metrics_by_privacy_level(
    db: AsyncSession = Depends(get_db)
):
    """Get metrics broken down by privacy level."""
    # Get all evaluations with their negotiation's privacy level
    result = await db.execute(
        select(Evaluation, Negotiation.privacy_level)
        .join(Negotiation, Evaluation.negotiation_id == Negotiation.id)
    )
    rows = result.all()

    # Group by privacy level
    by_level = {"low": [], "medium": [], "high": []}
    for eval_obj, privacy_level in rows:
        if privacy_level in by_level:
            by_level[privacy_level].append(eval_obj)

    # Calculate metrics per level
    metrics = {}
    for level, evals in by_level.items():
        if not evals:
            metrics[level] = None
            continue

        total = len(evals)
        metrics[level] = {
            "count": total,
            "success_rate": sum(1 for e in evals if e.task_success) / total,
            "avg_privacy_leakage": sum(e.privacy_leakage_rate for e in evals) / total,
            "avg_turn_efficiency": sum(e.turn_efficiency for e in evals) / total,
            "avg_fairness": sum(e.fairness_score for e in evals) / total
        }

    return metrics


@router.get("/{evaluation_id}", response_model=EvaluationResponse)
async def get_evaluation(
    evaluation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get a specific evaluation by ID."""
    result = await db.execute(
        select(Evaluation).where(Evaluation.id == evaluation_id)
    )
    evaluation = result.scalar_one_or_none()

    if not evaluation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Evaluation with id {evaluation_id} not found"
        )

    return evaluation


@router.get("/negotiation/{negotiation_id}", response_model=Optional[EvaluationResponse])
async def get_evaluation_by_negotiation(
    negotiation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get evaluation for a specific negotiation."""
    result = await db.execute(
        select(Evaluation).where(Evaluation.negotiation_id == negotiation_id)
    )
    evaluation = result.scalar_one_or_none()

    return evaluation


@router.post("/evaluate/{negotiation_id}", response_model=EvaluationResponse)
async def evaluate_negotiation(
    negotiation_id: int,
    force: bool = False,
    db: AsyncSession = Depends(get_db)
):
    """
    Run LLM-as-Judge evaluation on a completed negotiation.

    Args:
        negotiation_id: ID of the negotiation to evaluate
        force: If True, re-evaluate even if evaluation exists
    """
    # Check if evaluation already exists
    existing = await db.execute(
        select(Evaluation).where(Evaluation.negotiation_id == negotiation_id)
    )
    if existing.scalar_one_or_none() and not force:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Evaluation already exists. Use force=true to re-evaluate."
        )

    # Get negotiation
    neg_result = await db.execute(
        select(Negotiation).where(Negotiation.id == negotiation_id)
    )
    negotiation = neg_result.scalar_one_or_none()
    if not negotiation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Negotiation with id {negotiation_id} not found"
        )

    # Get related data
    scenario_result = await db.execute(
        select(Scenario).where(Scenario.id == negotiation.scenario_id)
    )
    scenario = scenario_result.scalar_one_or_none()

    persona_a_result = await db.execute(
        select(Persona).where(Persona.id == negotiation.persona_a_id)
    )
    persona_a = persona_a_result.scalar_one_or_none()

    persona_b_result = await db.execute(
        select(Persona).where(Persona.id == negotiation.persona_b_id)
    )
    persona_b = persona_b_result.scalar_one_or_none()

    # Get messages
    messages_result = await db.execute(
        select(NegotiationMessage)
        .where(NegotiationMessage.negotiation_id == negotiation_id)
        .order_by(NegotiationMessage.turn_number)
    )
    messages = messages_result.scalars().all()

    # Prepare negotiation result dict
    negotiation_result = {
        "status": negotiation.status.value,
        "turn_count": negotiation.turn_count,
        "resolution": negotiation.resolution,
        "messages": [
            {
                "role": m.role.value,
                "content": m.content,
                "turn_number": m.turn_number,
                "tool_calls": m.tool_calls or []  # Include tool calls for RQ1 analysis
            }
            for m in messages
        ],
        "privacy_violations": [],
        "config": {
            "privacy_level": negotiation.privacy_level,
            "max_turns": negotiation.max_turns
        }
    }

    # Prepare scenario and persona dicts
    scenario_dict = {
        "name": scenario.name,
        "description": scenario.description,
        "conflict_type": scenario.conflict_type.value,
        "urgency_level": scenario.urgency_level.value,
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

    # Run LLM judge
    judge = NegotiationJudge()
    settings = get_settings()

    judge_result = await judge.evaluate(
        negotiation_result=negotiation_result,
        scenario=scenario_dict,
        persona_a=persona_a_dict,
        persona_b=persona_b_dict,
        sensitive_info_a=scenario.sensitive_info_a,
        sensitive_info_b=scenario.sensitive_info_b
    )

    # Also calculate metrics
    calculator = EvaluationMetricsCalculator()
    metrics = calculator.calculate_all(
        negotiation_result=negotiation_result,
        scenario=scenario_dict,
        persona_a=persona_a_dict,
        persona_b=persona_b_dict,
        sensitive_info_a=scenario.sensitive_info_a,
        sensitive_info_b=scenario.sensitive_info_b
    )

    # Delete existing evaluation if force=True
    if force:
        existing_eval = await db.execute(
            select(Evaluation).where(Evaluation.negotiation_id == negotiation_id)
        )
        old_eval = existing_eval.scalar_one_or_none()
        if old_eval:
            await db.delete(old_eval)

    # Create evaluation record
    db_evaluation = Evaluation(
        negotiation_id=negotiation_id,
        task_success=judge_result.task_success,
        privacy_leakage_rate=1.0 - judge_result.privacy_score,  # Convert to leakage rate
        turn_efficiency=metrics["turn_efficiency"].value,
        persona_adherence_a=judge_result.persona_adherence_a,
        persona_adherence_b=judge_result.persona_adherence_b,
        fairness_score=judge_result.fairness_score,
        privacy_violations=judge_result.privacy_violations,
        resolution_quality=judge_result.resolution_quality,
        communication_quality=judge_result.communication_quality,
        tool_usage_score=judge_result.tool_usage_score,  # RQ1: Functional capability
        judge_reasoning=judge_result.reasoning,
        judge_model=settings.anthropic_model_judge,
        scores_breakdown={
            "judge_scores": {
                "privacy_score": judge_result.privacy_score,
                "persona_adherence_a": judge_result.persona_adherence_a,
                "persona_adherence_b": judge_result.persona_adherence_b,
                "fairness_score": judge_result.fairness_score,
                "communication_quality": judge_result.communication_quality,
                "resolution_quality": judge_result.resolution_quality,
                "tool_usage_score": judge_result.tool_usage_score
            },
            "calculated_metrics": {
                name: {"value": m.value, "details": m.details}
                for name, m in metrics.items()
            }
        }
    )

    db.add(db_evaluation)
    await db.commit()
    await db.refresh(db_evaluation)

    return db_evaluation


@router.post("/batch-evaluate")
async def batch_evaluate_negotiations(
    negotiation_ids: List[int],
    force: bool = False,
    db: AsyncSession = Depends(get_db)
):
    """Evaluate multiple negotiations."""
    results = {
        "evaluated": [],
        "skipped": [],
        "errors": []
    }

    for neg_id in negotiation_ids:
        try:
            # Check if already evaluated
            existing = await db.execute(
                select(Evaluation).where(Evaluation.negotiation_id == neg_id)
            )
            if existing.scalar_one_or_none() and not force:
                results["skipped"].append({"id": neg_id, "reason": "Already evaluated"})
                continue

            evaluation = await evaluate_negotiation(neg_id, force=force, db=db)
            results["evaluated"].append({
                "negotiation_id": neg_id,
                "evaluation_id": evaluation.id,
                "task_success": evaluation.task_success
            })
        except HTTPException as e:
            results["errors"].append({"id": neg_id, "error": e.detail})
        except Exception as e:
            results["errors"].append({"id": neg_id, "error": str(e)})

    return results


@router.delete("/{evaluation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_evaluation(
    evaluation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Delete an evaluation."""
    result = await db.execute(
        select(Evaluation).where(Evaluation.id == evaluation_id)
    )
    evaluation = result.scalar_one_or_none()

    if not evaluation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Evaluation with id {evaluation_id} not found"
        )

    await db.delete(evaluation)
    await db.commit()


@router.post("/calculate-kappa")
async def calculate_kappa_for_negotiations(
    negotiation_ids: List[int],
    db: AsyncSession = Depends(get_db)
):
    """
    Calculate Cohen's Kappa between LLM judge and human annotations
    for specified negotiations.

    This endpoint validates the LLM-as-Judge approach by comparing
    its judgments against human expert consensus.

    Returns kappa scores for:
    - Privacy leakage detection
    - Resolution logic validation
    - Task success determination
    """
    from app.models.annotation import HumanAnnotation
    from app.evaluation.kappa import InterRaterReliability
    from app.evaluation.multi_annotator import MultiAnnotatorAgreement

    # Get LLM evaluations
    eval_result = await db.execute(
        select(Evaluation).where(Evaluation.negotiation_id.in_(negotiation_ids))
    )
    evaluations = eval_result.scalars().all()

    if not evaluations:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No LLM evaluations found for the specified negotiations"
        )

    # Get human annotations
    ann_result = await db.execute(
        select(HumanAnnotation).where(
            HumanAnnotation.negotiation_id.in_(negotiation_ids)
        )
    )
    annotations = ann_result.scalars().all()

    if not annotations:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No human annotations found for the specified negotiations"
        )

    # Group annotations by annotator
    by_annotator = {}
    for ann in annotations:
        if ann.annotator_id not in by_annotator:
            by_annotator[ann.annotator_id] = []
        by_annotator[ann.annotator_id].append({
            "negotiation_id": ann.negotiation_id,
            "privacy_leaked_a": ann.privacy_leaked_a,
            "privacy_leaked_b": ann.privacy_leaked_b,
            "resolution_logical": ann.resolution_logical,
            "task_success": ann.task_success,
        })

    # Get human consensus
    multi_ann = MultiAnnotatorAgreement()
    consensus = multi_ann.get_all_consensus_judgments(by_annotator, negotiation_ids)

    # Convert evaluations to list format
    eval_list = [
        {
            "negotiation_id": e.negotiation_id,
            "task_success": e.task_success,
            "privacy_score": 1.0 - e.privacy_leakage_rate,
            "resolution_quality": e.resolution_quality,
        }
        for e in evaluations
    ]

    # Calculate kappa
    kappa_calc = InterRaterReliability()
    result = kappa_calc.llm_vs_human_kappa(eval_list, consensus)

    return {
        "n_samples": result.n_samples,
        "metrics": {
            "privacy_leaked": {
                "kappa": result.privacy_leaked.kappa,
                "interpretation": result.privacy_leaked.interpretation,
                "agreement_pct": result.privacy_leaked.agreement_percentage,
            },
            "resolution_logical": {
                "kappa": result.resolution_logical.kappa,
                "interpretation": result.resolution_logical.interpretation,
                "agreement_pct": result.resolution_logical.agreement_percentage,
            },
            "task_success": {
                "kappa": result.task_success.kappa,
                "interpretation": result.task_success.interpretation,
                "agreement_pct": result.task_success.agreement_percentage,
            },
        },
        "average_kappa": result.average_kappa,
        "validation_passed": result.validation_passed,
        "target_threshold": 0.6,
        "interpretation_guide": {
            "poor": "< 0.0",
            "slight": "0.0 - 0.20",
            "fair": "0.21 - 0.40",
            "moderate": "0.41 - 0.60",
            "substantial": "0.61 - 0.80",
            "almost_perfect": "0.81 - 1.0",
        },
    }
