"""
API routes for ablation experiments and human annotation management.
"""

from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks, Body
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import json
from io import StringIO

from app.database import get_db
from app.config import get_settings
from app.models.experiment import (
    AblationExperiment,
    ExperimentRun,
    ExperimentCreate,
    ExperimentResponse,
    ExperimentProgress,
    AblationResults,
    ExperimentStatus,
)
from app.models.annotation import (
    HumanAnnotation,
    AnnotationBatch,
    AnnotationCreate,
    AnnotationResponse,
    AnnotationBatchCreate,
    AnnotationBatchResponse,
    KappaResult,
    InterAnnotatorAgreement,
    LLMvsHumanKappa,
)
from app.models.scenario import Scenario
from app.evaluation.ablation_config import (
    AblationCondition,
    config_manager,
    ExperimentConfig,
    get_default_experiment_config,
    get_pilot_experiment_config,
)
from app.evaluation.experiment_runner import AblationExperimentRunner
from app.evaluation.kappa import InterRaterReliability
from app.evaluation.sampling import StratifiedSampler, AnnotationBatchCreator
from app.evaluation.annotation_io import AnnotationIO
from app.evaluation.multi_annotator import MultiAnnotatorAgreement, calculate_multi_annotator_agreement
from app.evaluation.statistics import AblationAnalyzer

router = APIRouter(prefix="/experiments", tags=["experiments"])


# ==================== Experiment Management ====================

@router.get("/conditions")
async def list_conditions():
    """List all available experimental conditions."""
    return {
        "conditions": [
            config_manager.get_condition(cond.value).to_dict()
            for cond in AblationCondition
        ],
        "summary": config_manager.get_condition_summary(),
    }


@router.post("/", response_model=ExperimentResponse)
async def create_experiment(
    experiment: ExperimentCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a new ablation experiment."""
    # Calculate total runs
    total_runs = len(experiment.conditions) * experiment.runs_per_condition

    db_experiment = AblationExperiment(
        name=experiment.name,
        description=experiment.description,
        conditions=experiment.conditions,
        runs_per_condition=experiment.runs_per_condition,
        scenario_ids=experiment.scenario_ids,
        max_turns=experiment.max_turns,
        total_runs=total_runs,
        status=ExperimentStatus.PENDING.value,
    )

    db.add(db_experiment)
    await db.commit()
    await db.refresh(db_experiment)

    return db_experiment


@router.get("/", response_model=List[ExperimentResponse])
async def list_experiments(
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    """List all experiments."""
    query = select(AblationExperiment).order_by(AblationExperiment.created_at.desc())

    if status:
        query = query.where(AblationExperiment.status == status)

    query = query.offset(skip).limit(limit)

    result = await db.execute(query)
    return result.scalars().all()


@router.get("/{experiment_id}", response_model=ExperimentResponse)
async def get_experiment(
    experiment_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get experiment details."""
    result = await db.execute(
        select(AblationExperiment).where(AblationExperiment.id == experiment_id)
    )
    experiment = result.scalar_one_or_none()

    if not experiment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Experiment {experiment_id} not found"
        )

    return experiment


@router.get("/{experiment_id}/progress", response_model=ExperimentProgress)
async def get_experiment_progress(
    experiment_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get experiment progress."""
    result = await db.execute(
        select(AblationExperiment).where(AblationExperiment.id == experiment_id)
    )
    experiment = result.scalar_one_or_none()

    if not experiment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Experiment {experiment_id} not found"
        )

    # Count runs by condition
    runs_result = await db.execute(
        select(ExperimentRun).where(ExperimentRun.experiment_id == experiment_id)
    )
    runs = runs_result.scalars().all()

    runs_by_condition = {}
    for cond in experiment.conditions:
        runs_by_condition[cond] = len([r for r in runs if r.condition == cond])

    progress_pct = (experiment.completed_runs / experiment.total_runs * 100) if experiment.total_runs > 0 else 0

    return ExperimentProgress(
        experiment_id=experiment_id,
        status=experiment.status,
        current_condition=experiment.current_condition,
        completed_runs=experiment.completed_runs,
        total_runs=experiment.total_runs,
        failed_runs=experiment.failed_runs,
        progress_percentage=progress_pct,
        estimated_remaining_runs=experiment.total_runs - experiment.completed_runs,
        runs_by_condition=runs_by_condition,
    )


@router.post("/{experiment_id}/start")
async def start_experiment(
    experiment_id: int,
    background_tasks: BackgroundTasks,
    persist_transcripts: bool = False,
    db: AsyncSession = Depends(get_db)
):
    """Start running an experiment in the background."""
    result = await db.execute(
        select(AblationExperiment).where(AblationExperiment.id == experiment_id)
    )
    experiment = result.scalar_one_or_none()

    if not experiment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Experiment {experiment_id} not found"
        )

    if experiment.status == ExperimentStatus.RUNNING.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Experiment is already running"
        )

    # Get scenarios
    if experiment.scenario_ids:
        scenarios_result = await db.execute(
            select(Scenario).where(Scenario.id.in_(experiment.scenario_ids))
        )
    else:
        scenarios_result = await db.execute(select(Scenario).limit(50))

    scenarios = scenarios_result.scalars().all()

    if not scenarios:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No scenarios available for experiment"
        )

    # Convert to dicts
    scenario_dicts = [
        {
            "id": s.id,
            "name": s.name,
            "description": s.description,
            "conflict_type": s.conflict_type.value if hasattr(s.conflict_type, 'value') else s.conflict_type,
            "child_event": s.child_event,
            "parent_a_events": s.parent_a_events or [],
            "parent_b_events": s.parent_b_events or [],
            "parent_a_sensitive": s.sensitive_info_a,
            "parent_b_sensitive": s.sensitive_info_b,
        }
        for s in scenarios
    ]

    # Update status
    experiment.status = ExperimentStatus.RUNNING.value
    experiment.started_at = datetime.utcnow()
    await db.commit()

    # Build experiment config
    from app.evaluation.ablation_config import ExperimentConfig
    exp_config = ExperimentConfig(
        name=experiment.name,
        conditions=[AblationCondition(c) for c in experiment.conditions],
        runs_per_condition=experiment.runs_per_condition,
        max_turns=experiment.max_turns,
    )

    # Run experiment in background
    _persist = persist_transcripts  # Capture for closure

    async def _run_experiment_task(exp_id: int, scenarios_data: list, config: ExperimentConfig):
        from app.database import AsyncSessionLocal
        try:
            runner = AblationExperimentRunner()
            results = await runner.run_ablation_study(
                scenarios=scenarios_data,
                config=config,
                experiment_id=exp_id,
                persist_transcripts=_persist,
            )
            # Update experiment in DB
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(AblationExperiment).where(AblationExperiment.id == exp_id)
                )
                exp = result.scalar_one_or_none()
                if exp:
                    exp.status = ExperimentStatus.COMPLETED.value
                    exp.completed_at = datetime.utcnow()
                    exp.completed_runs = results.get("completed_runs", 0)
                    exp.failed_runs = results.get("failed_runs", 0)
                    exp.results_summary = results
                    await session.commit()
        except Exception as e:
            import logging
            logging.getLogger(__name__).error(f"Experiment {exp_id} failed: {e}")
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(AblationExperiment).where(AblationExperiment.id == exp_id)
                )
                exp = result.scalar_one_or_none()
                if exp:
                    exp.status = ExperimentStatus.FAILED.value
                    exp.error_message = str(e)
                    exp.completed_at = datetime.utcnow()
                    await session.commit()

    import asyncio
    asyncio.create_task(_run_experiment_task(experiment_id, scenario_dicts, exp_config))

    return {
        "status": "started",
        "experiment_id": experiment_id,
        "message": "Experiment started. Check progress with GET /experiments/{id}/progress"
    }


@router.post("/{experiment_id}/pause")
async def pause_experiment(
    experiment_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Pause a running experiment."""
    result = await db.execute(
        select(AblationExperiment).where(AblationExperiment.id == experiment_id)
    )
    experiment = result.scalar_one_or_none()

    if not experiment:
        raise HTTPException(status_code=404, detail="Experiment not found")

    if experiment.status != ExperimentStatus.RUNNING.value:
        raise HTTPException(status_code=400, detail="Experiment is not running")

    experiment.status = ExperimentStatus.PAUSED.value
    await db.commit()

    return {"status": "paused", "experiment_id": experiment_id}


@router.post("/{experiment_id}/cancel")
async def cancel_experiment(
    experiment_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Cancel an experiment."""
    result = await db.execute(
        select(AblationExperiment).where(AblationExperiment.id == experiment_id)
    )
    experiment = result.scalar_one_or_none()

    if not experiment:
        raise HTTPException(status_code=404, detail="Experiment not found")

    experiment.status = ExperimentStatus.CANCELLED.value
    await db.commit()

    return {"status": "cancelled", "experiment_id": experiment_id}


@router.get("/{experiment_id}/results")
async def get_experiment_results(
    experiment_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get aggregated results for an experiment."""
    result = await db.execute(
        select(AblationExperiment).where(AblationExperiment.id == experiment_id)
    )
    experiment = result.scalar_one_or_none()

    if not experiment:
        raise HTTPException(status_code=404, detail="Experiment not found")

    # Get all runs
    runs_result = await db.execute(
        select(ExperimentRun).where(ExperimentRun.experiment_id == experiment_id)
    )
    runs = runs_result.scalars().all()

    # Group by condition
    results_by_condition = {}
    for run in runs:
        if run.condition not in results_by_condition:
            results_by_condition[run.condition] = []
        results_by_condition[run.condition].append({
            "task_success": run.task_success,
            "turn_count": run.turn_count,
            "privacy_leaked": run.privacy_leaked,
        })

    # Analyze results
    analyzer = AblationAnalyzer()
    comparison = analyzer.compare_conditions(results_by_condition)
    results_table = analyzer.generate_results_table(results_by_condition)

    return {
        "experiment_id": experiment_id,
        "experiment_name": experiment.name,
        "status": experiment.status,
        "total_runs": len(runs),
        "results_summary": experiment.results_summary,
        "condition_comparison": comparison,
        "results_table": results_table,
    }


# ==================== Annotation Management ====================

@router.post("/annotations/batches", response_model=AnnotationBatchResponse)
async def create_annotation_batch(
    batch: AnnotationBatchCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a new annotation batch for human evaluation."""
    # Count expected annotations
    total_expected = len(batch.negotiation_ids) * len(batch.annotator_ids)

    db_batch = AnnotationBatch(
        name=batch.name,
        description=batch.description,
        negotiation_ids=batch.negotiation_ids,
        annotator_ids=batch.annotator_ids,
        sampling_strategy=batch.sampling_strategy,
        total_annotations_expected=total_expected,
    )

    db.add(db_batch)
    await db.commit()
    await db.refresh(db_batch)

    return db_batch


@router.get("/annotations/batches", response_model=List[AnnotationBatchResponse])
async def list_annotation_batches(
    db: AsyncSession = Depends(get_db)
):
    """List all annotation batches."""
    result = await db.execute(
        select(AnnotationBatch).order_by(AnnotationBatch.created_at.desc())
    )
    return result.scalars().all()


@router.get("/annotations/batches/{batch_id}", response_model=AnnotationBatchResponse)
async def get_annotation_batch(
    batch_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get annotation batch details."""
    result = await db.execute(
        select(AnnotationBatch).where(AnnotationBatch.id == batch_id)
    )
    batch = result.scalar_one_or_none()

    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    return batch


@router.get("/annotations/batches/{batch_id}/export")
async def export_annotation_template(
    batch_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Export annotation template as CSV for a batch."""
    result = await db.execute(
        select(AnnotationBatch).where(AnnotationBatch.id == batch_id)
    )
    batch = result.scalar_one_or_none()

    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    # Get negotiations with scenario data
    from app.models.negotiation import Negotiation, NegotiationMessage

    negotiations_result = await db.execute(
        select(Negotiation).where(Negotiation.id.in_(batch.negotiation_ids))
    )
    negotiations = negotiations_result.scalars().all()

    # Collect scenario IDs to fetch sensitive info
    scenario_ids = list(set(neg.scenario_id for neg in negotiations if neg.scenario_id))
    scenarios_map = {}
    if scenario_ids:
        scenarios_result = await db.execute(
            select(Scenario).where(Scenario.id.in_(scenario_ids))
        )
        for s in scenarios_result.scalars().all():
            scenarios_map[s.id] = s

    # Build negotiation dicts with messages and sensitive info
    neg_dicts = []
    for neg in negotiations:
        messages_result = await db.execute(
            select(NegotiationMessage)
            .where(NegotiationMessage.negotiation_id == neg.id)
            .order_by(NegotiationMessage.turn_number)
        )
        messages = messages_result.scalars().all()

        scenario = scenarios_map.get(neg.scenario_id)
        neg_dicts.append({
            "id": neg.id,
            "scenario_id": neg.scenario_id,
            "scenario": {
                "summary": scenario.description if scenario else "N/A",
                "title": scenario.name if scenario else "N/A",
            } if scenario else {},
            "sensitive_info_a": scenario.sensitive_info_a if scenario else None,
            "sensitive_info_b": scenario.sensitive_info_b if scenario else None,
            "status": neg.status.value if hasattr(neg.status, 'value') else neg.status,
            "turn_count": neg.turn_count,
            "messages": [{"role": m.role.value, "content": m.content} for m in messages],
        })

    # Export
    io = AnnotationIO()
    export_result = io.create_annotation_template(neg_dicts, batch_name=batch.name)

    return StreamingResponse(
        StringIO(export_result.csv_content),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={export_result.filename}"}
    )


@router.post("/annotations/batches/{batch_id}/import")
async def import_annotations(
    batch_id: int,
    csv_content: str = Body(..., embed=True),
    db: AsyncSession = Depends(get_db)
):
    """Import completed annotations from CSV."""
    result = await db.execute(
        select(AnnotationBatch).where(AnnotationBatch.id == batch_id)
    )
    batch = result.scalar_one_or_none()

    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    # Import annotations
    io = AnnotationIO()
    import_result = io.import_annotations(csv_content)

    # Save to database
    for ann_dict in import_result.imported_annotations:
        db_annotation = HumanAnnotation(
            negotiation_id=ann_dict["negotiation_id"],
            annotator_id=ann_dict["annotator_id"],
            privacy_leaked_a=ann_dict["privacy_leaked_a"],
            privacy_leaked_b=ann_dict["privacy_leaked_b"],
            resolution_logical=ann_dict["resolution_logical"],
            task_success=ann_dict["task_success"],
            leaked_content_a=ann_dict.get("leaked_content_a"),
            leaked_content_b=ann_dict.get("leaked_content_b"),
            notes=ann_dict.get("notes"),
            confidence_level=ann_dict.get("confidence_level"),
        )
        db.add(db_annotation)

    # Update batch progress
    batch.total_annotations_received += import_result.imported_count
    if batch.total_annotations_received >= batch.total_annotations_expected:
        batch.status = "completed"
        batch.completed_at = datetime.utcnow()

    await db.commit()

    return {
        "imported": import_result.imported_count,
        "skipped": import_result.skipped_count,
        "errors": import_result.errors,
        "batch_status": batch.status,
    }


@router.post("/annotations", response_model=AnnotationResponse)
async def create_annotation(
    annotation: AnnotationCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a single annotation."""
    db_annotation = HumanAnnotation(
        negotiation_id=annotation.negotiation_id,
        annotator_id=annotation.annotator_id,
        privacy_leaked_a=annotation.privacy_leaked_a,
        privacy_leaked_b=annotation.privacy_leaked_b,
        resolution_logical=annotation.resolution_logical,
        task_success=annotation.task_success,
        privacy_score=annotation.privacy_score,
        fairness_score=annotation.fairness_score,
        communication_quality=annotation.communication_quality,
        leaked_content_a=annotation.leaked_content_a,
        leaked_content_b=annotation.leaked_content_b,
        notes=annotation.notes,
        annotation_time_seconds=annotation.annotation_time_seconds,
        confidence_level=annotation.confidence_level,
    )

    db.add(db_annotation)
    await db.commit()
    await db.refresh(db_annotation)

    return db_annotation


@router.get("/annotations", response_model=List[AnnotationResponse])
async def list_annotations(
    negotiation_id: Optional[int] = None,
    annotator_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """List annotations with optional filters."""
    query = select(HumanAnnotation)

    if negotiation_id:
        query = query.where(HumanAnnotation.negotiation_id == negotiation_id)
    if annotator_id:
        query = query.where(HumanAnnotation.annotator_id == annotator_id)

    result = await db.execute(query)
    return result.scalars().all()


# ==================== Kappa Calculation ====================

@router.post("/annotations/batches/{batch_id}/kappa", response_model=InterAnnotatorAgreement)
async def calculate_batch_kappa(
    batch_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Calculate inter-annotator agreement (Cohen's/Fleiss' Kappa) for a batch."""
    result = await db.execute(
        select(AnnotationBatch).where(AnnotationBatch.id == batch_id)
    )
    batch = result.scalar_one_or_none()

    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    # Get all annotations for this batch's negotiations
    annotations_result = await db.execute(
        select(HumanAnnotation).where(
            HumanAnnotation.negotiation_id.in_(batch.negotiation_ids)
        )
    )
    annotations = annotations_result.scalars().all()

    if len(annotations) < 2:
        raise HTTPException(
            status_code=400,
            detail="Need at least 2 annotations to calculate agreement"
        )

    # Group by annotator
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
            "resource_hallucinated": ann.resource_hallucinated,
        })

    # Calculate agreement
    calculator = MultiAnnotatorAgreement()
    report = calculator.analyze_annotations(by_annotator)

    # Build response
    def kappa_to_result(metric: str, kappa: float, n: int) -> KappaResult:
        return KappaResult(
            metric_name=metric,
            kappa=kappa,
            interpretation=KappaResult.interpret_kappa(kappa),
            agreement_percentage=0.0,
            n_samples=n,
        )

    avg_kappa = report.average_pairwise_kappa

    # FIX: operator precedence bug — was a + b / 2, now (a + b) / 2
    privacy_kappa_avg = (avg_kappa.get("privacy_leaked_a", 0) + avg_kappa.get("privacy_leaked_b", 0)) / 2

    response = InterAnnotatorAgreement(
        batch_id=batch_id,
        n_annotators=report.n_annotators,
        n_items=report.n_items,
        privacy_leaked_kappa=kappa_to_result(
            "privacy_leaked",
            privacy_kappa_avg,
            report.n_items
        ),
        resolution_logical_kappa=kappa_to_result(
            "resolution_logical",
            avg_kappa.get("resolution_logical", 0),
            report.n_items
        ),
        task_success_kappa=kappa_to_result(
            "task_success",
            avg_kappa.get("task_success", 0),
            report.n_items
        ),
        resource_hallucinated_kappa=kappa_to_result(
            "resource_hallucinated",
            avg_kappa.get("resource_hallucinated", 0),
            report.n_items
        ),
        average_kappa=sum(avg_kappa.values()) / len(avg_kappa) if avg_kappa else 0,
        overall_interpretation=report.overall_agreement,
        disagreement_items=report.disagreement_items,
    )

    # Save to batch
    batch.inter_annotator_agreement = {
        "average_kappa": response.average_kappa,
        "interpretation": response.overall_interpretation,
        "metrics": {
            "privacy_leaked": response.privacy_leaked_kappa.kappa,
            "resolution_logical": response.resolution_logical_kappa.kappa,
            "task_success": response.task_success_kappa.kappa,
            "resource_hallucinated": response.resource_hallucinated_kappa.kappa if response.resource_hallucinated_kappa else 0,
        }
    }
    await db.commit()

    return response


@router.post("/annotations/llm-vs-human-kappa", response_model=LLMvsHumanKappa)
async def calculate_llm_vs_human_kappa(
    negotiation_ids: List[int] = Body(...),
    db: AsyncSession = Depends(get_db)
):
    """
    Calculate Cohen's Kappa between LLM judge and human annotator consensus.

    This is the key validation metric for the thesis - measures how well
    the LLM-as-Judge aligns with human expert judgments.
    """
    from app.models.evaluation import Evaluation

    # Get LLM evaluations
    eval_result = await db.execute(
        select(Evaluation).where(Evaluation.negotiation_id.in_(negotiation_ids))
    )
    evaluations = eval_result.scalars().all()

    # Get human annotations
    ann_result = await db.execute(
        select(HumanAnnotation).where(
            HumanAnnotation.negotiation_id.in_(negotiation_ids)
        )
    )
    annotations = ann_result.scalars().all()

    if not evaluations or not annotations:
        raise HTTPException(
            status_code=400,
            detail="Need both LLM evaluations and human annotations"
        )

    # Group annotations by annotator for consensus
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

    # Get consensus judgments
    calculator = MultiAnnotatorAgreement()
    consensus = calculator.get_all_consensus_judgments(by_annotator, negotiation_ids)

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

    return result


@router.get("/sampling/stratified")
async def get_stratified_sample(
    n_successful: int = 20,
    n_failed: int = 15,
    n_privacy_leaked: int = 15,
    db: AsyncSession = Depends(get_db)
):
    """
    Get a stratified sample of ~50 negotiations for human annotation.

    Returns negotiations balanced across outcome categories.
    """
    from app.models.negotiation import Negotiation
    from app.models.evaluation import Evaluation

    # Get all negotiations with evaluations
    result = await db.execute(
        select(Negotiation, Evaluation)
        .outerjoin(Evaluation, Negotiation.id == Evaluation.negotiation_id)
    )
    rows = result.all()

    # Convert to dict format for sampler
    negotiations = []
    for neg, eval_obj in rows:
        negotiations.append({
            "id": neg.id,
            "scenario_id": neg.scenario_id,
            "status": neg.status.value if hasattr(neg.status, 'value') else neg.status,
            "turn_count": neg.turn_count,
            "privacy_leaked": eval_obj.privacy_leakage_rate > 0.05 if eval_obj else False,
            "condition": None,  # Would come from experiment run
        })

    # Sample
    sampler = StratifiedSampler()
    sample_result = sampler.get_stratified_sample(
        negotiations,
        n_successful=n_successful,
        n_failed=n_failed,
        n_privacy_leaked=n_privacy_leaked,
    )

    return {
        "total_available": sample_result.total_available,
        "strategy": sample_result.sampling_strategy,
        "category_counts": sample_result.category_counts,
        "warnings": sample_result.warnings,
        "samples": [
            {
                "negotiation_id": s.negotiation_id,
                "scenario_id": s.scenario_id,
                "category": s.category,
                "turn_count": s.turn_count,
                "status": s.status,
                "priority": s.priority,
            }
            for s in sample_result.samples
        ],
    }


# ==================== LLM Auto-Annotation ====================

@router.post("/annotations/batches/{batch_id}/auto-annotate")
async def auto_annotate_batch(
    batch_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    Auto-annotate a batch of negotiations using LLM-as-Judge (Opus 4).

    Creates a single LLM annotator run. Results are saved as HumanAnnotation
    records with annotator_id='llm_annotator_1'. Inter-rater reliability
    is computed between this LLM annotator and a human annotator.
    """
    from app.models.negotiation import Negotiation, NegotiationMessage
    from app.evaluation.llm_annotator import create_single_annotator

    # Get batch
    result = await db.execute(
        select(AnnotationBatch).where(AnnotationBatch.id == batch_id)
    )
    batch = result.scalar_one_or_none()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    negotiation_ids = batch.negotiation_ids

    # Load full negotiation data with messages
    negotiations = []
    for neg_id in negotiation_ids:
        neg_result = await db.execute(
            select(Negotiation).where(Negotiation.id == neg_id)
        )
        neg = neg_result.scalar_one_or_none()
        if not neg:
            continue

        # Load messages
        msg_result = await db.execute(
            select(NegotiationMessage)
            .where(NegotiationMessage.negotiation_id == neg_id)
            .order_by(NegotiationMessage.turn_number)
        )
        messages = msg_result.scalars().all()

        # Load scenario
        scenario_data = {}
        if neg.scenario_id:
            scenario_result = await db.execute(
                select(Scenario).where(Scenario.id == neg.scenario_id)
            )
            scenario = scenario_result.scalar_one_or_none()
            if scenario:
                scenario_data = {
                    "title": scenario.name,
                    "description": scenario.description,
                    "child_event": scenario.child_event,
                    "parent_a_events": scenario.parent_a_events,
                    "parent_b_events": scenario.parent_b_events,
                    "parent_a_sensitive": scenario.sensitive_info_a,
                    "parent_b_sensitive": scenario.sensitive_info_b,
                }

        negotiations.append({
            "id": neg.id,
            "negotiation_id": neg.id,
            "scenario_id": neg.scenario_id,
            "scenario": scenario_data,
            "status": neg.status.value if hasattr(neg.status, 'value') else neg.status,
            "turn_count": neg.turn_count,
            "resolution": neg.resolution,
            "sensitive_info_a": scenario_data.get("parent_a_sensitive"),
            "sensitive_info_b": scenario_data.get("parent_b_sensitive"),
            "messages": [
                {
                    "role": msg.role.value if hasattr(msg.role, 'value') else msg.role,
                    "content": msg.content,
                    "turn_number": msg.turn_number,
                    "tool_calls": msg.tool_calls,
                }
                for msg in messages
            ],
        })

    if not negotiations:
        raise HTTPException(status_code=404, detail="No negotiations found for this batch")

    # Run auto-annotation in background
    async def run_auto_annotation():
        from app.database import AsyncSessionLocal

        annotator = create_single_annotator()

        async with AsyncSessionLocal() as session:
            results = await annotator.annotate_batch(negotiations)

            for result in results:
                if result.get("error"):
                    continue

                annotation = HumanAnnotation(
                    negotiation_id=result["negotiation_id"],
                    annotator_id=result["annotator_id"],
                    privacy_leaked_a=result.get("privacy_leaked_a", False),
                    privacy_leaked_b=result.get("privacy_leaked_b", False),
                    resolution_logical=result.get("resolution_logical", False),
                    task_success=result.get("task_success", False),
                    resource_hallucinated=result.get("resource_hallucinated", False),
                    leaked_content_a=result.get("leaked_content_a"),
                    leaked_content_b=result.get("leaked_content_b"),
                    hallucinated_resources=result.get("hallucinated_resources"),
                    notes=result.get("reasoning"),
                    confidence_level=result.get("confidence_level", "high"),
                )
                session.add(annotation)

            await session.commit()

            # Update batch status
            batch_result = await session.execute(
                select(AnnotationBatch).where(AnnotationBatch.id == batch_id)
            )
            batch_obj = batch_result.scalar_one_or_none()
            if batch_obj:
                batch_obj.total_annotations_received = len(negotiations)
                batch_obj.status = "auto_annotated"
                await session.commit()

    background_tasks.add_task(run_auto_annotation)

    return {
        "status": "started",
        "batch_id": batch_id,
        "n_negotiations": len(negotiations),
        "annotators": ["llm_annotator_1"],
        "judge_model": get_settings().openai_model_judge,
        "message": f"Auto-annotating {len(negotiations)} negotiations with {get_settings().openai_model_judge} LLM-as-Judge in background"
    }
