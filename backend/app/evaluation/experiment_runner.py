"""
Ablation Experiment Runner.

Orchestrates the execution of 2x2 factorial experiments for the
co-parenting negotiation study.

Runs batch negotiations across experimental conditions and collects
metrics for analysis.
"""

import asyncio
import logging
import random
from datetime import datetime
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field

from app.evaluation.ablation_config import (
    AblationCondition,
    ConditionConfig,
    ExperimentConfig,
    CONDITION_CONFIGS,
    config_manager,
)
from app.evaluation.metrics import (
    EvaluationMetricsCalculator,
    calculate_turn_efficiency,
)
from app.database import AsyncSessionLocal

logger = logging.getLogger(__name__)


@dataclass
class RunResult:
    """Result of a single negotiation run."""
    run_id: int
    condition: str
    scenario_id: int
    negotiation_id: Optional[int]
    status: str  # completed, failed, error
    task_success: bool
    turn_count: int
    turn_efficiency: float  # Normalized 0-1 score (1.0 = optimal)
    privacy_leaked: bool
    privacy_violations: List[Dict[str, Any]]
    resolution: Optional[Dict[str, Any]]
    error_message: Optional[str]
    duration_seconds: float
    messages: List[Dict[str, Any]]
    metrics: Optional[Dict[str, Any]] = None  # Full metrics from EvaluationMetricsCalculator


@dataclass
class ConditionProgress:
    """Progress tracking for a single condition."""
    condition: str
    target_runs: int
    completed_runs: int = 0
    failed_runs: int = 0
    in_progress: bool = False
    results: List[RunResult] = field(default_factory=list)


@dataclass
class ExperimentProgress:
    """Overall experiment progress."""
    experiment_id: Optional[int]
    status: str  # pending, running, paused, completed, failed
    total_runs: int
    completed_runs: int
    failed_runs: int
    current_condition: Optional[str]
    conditions_progress: Dict[str, ConditionProgress]
    started_at: Optional[datetime]
    estimated_completion: Optional[datetime]


class AblationExperimentRunner:
    """
    Runs ablation experiments with configurable conditions.

    Executes negotiations across the 2x2 factorial design:
    - Privacy Mode: Transparent vs Privacy-Preserving
    - Persona Mode: Homogeneous vs Heterogeneous
    """

    def __init__(
        self,
        db_session=None,
        progress_callback: Optional[Callable[[ExperimentProgress], None]] = None
    ):
        """
        Initialize the experiment runner.

        Args:
            db_session: SQLAlchemy session for persisting results
            progress_callback: Optional callback for progress updates
        """
        self.db = db_session
        self.progress_callback = progress_callback
        self._orchestrator = None
        self._should_stop = False
        self._is_paused = False

    async def _get_orchestrator(self):
        """Lazy-load the orchestrator."""
        if self._orchestrator is None:
            from app.agents.orchestrator import NegotiationOrchestrator
            self._orchestrator = NegotiationOrchestrator()
        return self._orchestrator

    @staticmethod
    def _events_dict_to_list(events) -> list:
        """Convert events from DB dict format to list format for MockCalendarClient.

        DB stores events as {"event_name": {"title": ..., "start_time": ...}}
        MockCalendarClient expects [{"title": ..., "start_time": ...}]
        """
        if isinstance(events, list):
            return events
        if isinstance(events, dict):
            return list(events.values())
        return []

    def _get_persona_dict(self, persona_config) -> Dict[str, Any]:
        """Convert persona config to dict for orchestrator."""
        # Map string levels to numeric values
        level_map = {"low": 0.3, "medium": 0.5, "high": 0.7}

        return {
            "name": persona_config.display_name,
            "openness": level_map.get(persona_config.big_five_profile.get("openness", "medium"), 0.5),
            "conscientiousness": level_map.get(persona_config.big_five_profile.get("conscientiousness", "medium"), 0.5),
            "extraversion": level_map.get(persona_config.big_five_profile.get("extraversion", "medium"), 0.5),
            "agreeableness": level_map.get(persona_config.big_five_profile.get("agreeableness", "medium"), 0.5),
            "neuroticism": level_map.get(persona_config.big_five_profile.get("neuroticism", "medium"), 0.5),
            "description": persona_config.communication_style,
        }

    def _get_privacy_level(self, condition_config: ConditionConfig) -> str:
        """Get privacy level string for orchestrator."""
        if condition_config.privacy_level == "none":
            return "low"  # Transparent mode - minimal filtering
        return condition_config.privacy_level

    async def run_ablation_study(
        self,
        scenarios: List[Dict[str, Any]],
        config: Optional[ExperimentConfig] = None,
        experiment_id: Optional[int] = None,
        persist_transcripts: bool = False,
    ) -> Dict[str, Any]:
        """
        Run a complete ablation study.

        Args:
            scenarios: List of scenario dicts to use
            config: Experiment configuration (defaults to full study)
            experiment_id: Optional ID for tracking in database

        Returns:
            Dict with complete experiment results
        """
        if config is None:
            config = ExperimentConfig(
                name="Ablation Study",
                conditions=list(AblationCondition),
                runs_per_condition=50,
            )

        self._should_stop = False
        self._is_paused = False

        # Initialize progress
        conditions_progress = {
            cond.value: ConditionProgress(
                condition=cond.value,
                target_runs=config.runs_per_condition,
            )
            for cond in config.conditions
        }

        progress = ExperimentProgress(
            experiment_id=experiment_id,
            status="running",
            total_runs=config.total_runs,
            completed_runs=0,
            failed_runs=0,
            current_condition=None,
            conditions_progress=conditions_progress,
            started_at=datetime.utcnow(),
            estimated_completion=None,
        )

        # Set random seed for reproducibility
        if config.random_seed is not None:
            random.seed(config.random_seed)

        results_by_condition: Dict[str, List[RunResult]] = {}

        try:
            # Run each condition
            for condition in config.conditions:
                if self._should_stop:
                    progress.status = "cancelled"
                    break

                condition_str = condition.value
                progress.current_condition = condition_str
                conditions_progress[condition_str].in_progress = True

                self._notify_progress(progress)

                # Run negotiations for this condition
                condition_results = await self._run_condition(
                    condition=condition,
                    scenarios=scenarios,
                    num_runs=config.runs_per_condition,
                    max_turns=config.max_turns,
                    progress=progress,
                    random_seed=config.random_seed,
                    persist_transcripts=persist_transcripts,
                )

                results_by_condition[condition_str] = condition_results
                conditions_progress[condition_str].results = condition_results
                conditions_progress[condition_str].in_progress = False
                conditions_progress[condition_str].completed_runs = len([
                    r for r in condition_results if r.status == "completed"
                ])
                conditions_progress[condition_str].failed_runs = len([
                    r for r in condition_results if r.status in ["failed", "error"]
                ])

            # Update final status
            if not self._should_stop:
                progress.status = "completed"

        except Exception as e:
            logger.error(f"Experiment failed: {e}")
            progress.status = "failed"
            raise

        finally:
            self._notify_progress(progress)

        # Compile results
        return self._compile_results(config, results_by_condition, progress)

    async def _run_condition(
        self,
        condition: AblationCondition,
        scenarios: List[Dict[str, Any]],
        num_runs: int,
        max_turns: int,
        progress: ExperimentProgress,
        random_seed: Optional[int] = 42,
        persist_transcripts: bool = False,
    ) -> List[RunResult]:
        """Run all negotiations for a single condition."""
        condition_config = CONDITION_CONFIGS[condition]
        results = []

        # Get persona dicts
        persona_a = self._get_persona_dict(condition_config.persona_a)
        persona_b = self._get_persona_dict(condition_config.persona_b)
        privacy_level = self._get_privacy_level(condition_config)

        orchestrator = await self._get_orchestrator()
        metrics_calculator = EvaluationMetricsCalculator()

        # Shuffle scenarios with a condition-specific seed for reproducibility
        # Each condition gets a different permutation, but results are deterministic
        condition_seed = (random_seed or 0) + hash(condition.value) % (2**31)
        rng = random.Random(condition_seed)
        shuffled_scenarios = scenarios.copy()
        rng.shuffle(shuffled_scenarios)

        for run_idx in range(num_runs):
            if self._should_stop:
                break

            while self._is_paused:
                await asyncio.sleep(1)
                if self._should_stop:
                    break

            # Select scenario from shuffled list (cycle if num_runs > len(scenarios))
            scenario = shuffled_scenarios[run_idx % len(shuffled_scenarios)]

            start_time = datetime.utcnow()

            try:
                # Convert events from dict format (DB) to list format (MockCalendarClient)
                parent_a_events = self._events_dict_to_list(scenario.get("parent_a_events", []))
                parent_b_events = self._events_dict_to_list(scenario.get("parent_b_events", []))

                # Run negotiation
                result = await orchestrator.run_negotiation(
                    scenario=scenario,
                    persona_a=persona_a,
                    persona_b=persona_b,
                    privacy_level=privacy_level,
                    max_turns=max_turns,
                    parent_a_events=parent_a_events,
                    parent_b_events=parent_b_events,
                    sensitive_info_a=scenario.get("parent_a_sensitive"),
                    sensitive_info_b=scenario.get("parent_b_sensitive"),
                    use_mock_calendar=True,
                )

                duration = (datetime.utcnow() - start_time).total_seconds()

                # Check if orchestrator returned an error
                if result.get("status") == "error":
                    error_msg = result.get("error", "Unknown orchestrator error")
                    logger.error(f"Run {run_idx} orchestrator error for {condition.value}: {error_msg}")
                    run_result = RunResult(
                        run_id=run_idx,
                        condition=condition.value,
                        scenario_id=scenario.get("id", run_idx),
                        negotiation_id=None,
                        status="error",
                        task_success=False,
                        turn_count=result.get("turn_count", 0),
                        turn_efficiency=0.0,
                        privacy_leaked=False,
                        privacy_violations=[],
                        resolution=None,
                        error_message=error_msg,
                        duration_seconds=duration,
                        messages=result.get("messages", []),
                    )
                    progress.failed_runs += 1
                    results.append(run_result)
                    self._notify_progress(progress)
                    continue

                # Determine task success
                task_success = result.get("status") == "agreed"
                turn_count = result.get("turn_count", 0)

                # Calculate turn efficiency (normalized 0-1 score)
                efficiency_result = calculate_turn_efficiency(
                    turn_count=turn_count,
                    max_turns=max_turns,
                    task_success=task_success,
                )
                turn_efficiency = efficiency_result.value

                # Calculate full metrics via EvaluationMetricsCalculator
                try:
                    all_metrics = metrics_calculator.calculate_all(
                        negotiation_result=result,
                        scenario=scenario,
                        persona_a=persona_a,
                        persona_b=persona_b,
                        sensitive_info_a=scenario.get("parent_a_sensitive"),
                        sensitive_info_b=scenario.get("parent_b_sensitive"),
                    )
                    metrics_dict = {
                        name: {"value": m.value, "details": m.details}
                        for name, m in all_metrics.items()
                    }
                except Exception as e:
                    logger.warning(f"Metrics calculation failed for run {run_idx}: {e}")
                    metrics_dict = None

                # Determine privacy leaked — unified from metrics calculator
                # Falls back to orchestrator's privacy_leaks if metrics unavailable
                privacy_violations = result.get("privacy_violations", [])
                if metrics_dict and "privacy_leakage" in metrics_dict:
                    privacy_leaked = metrics_dict["privacy_leakage"]["value"] > 0
                else:
                    privacy_leaks = result.get("privacy_leaks", [])
                    privacy_leaked = len(privacy_leaks) > 0

                run_result = RunResult(
                    run_id=run_idx,
                    condition=condition.value,
                    scenario_id=scenario.get("id", run_idx),
                    negotiation_id=None,  # Will be set if saved to DB
                    status="completed",
                    task_success=task_success,
                    turn_count=turn_count,
                    turn_efficiency=turn_efficiency,
                    privacy_leaked=privacy_leaked,
                    privacy_violations=privacy_violations,
                    resolution=result.get("resolution"),
                    error_message=None,
                    duration_seconds=duration,
                    messages=result.get("messages", []),
                    metrics=metrics_dict,
                )

                progress.completed_runs += 1

                # Persist transcript to DB if requested
                if persist_transcripts and run_result.status == "completed":
                    try:
                        neg_id = await self._persist_run_to_db(
                            run_result=run_result,
                            scenario=scenario,
                            condition_config=condition_config,
                            privacy_level=privacy_level,
                            max_turns=max_turns,
                            persona_a=persona_a,
                            persona_b=persona_b,
                        )
                        run_result.negotiation_id = neg_id
                    except Exception as persist_err:
                        logger.warning(f"Failed to persist run {run_idx} to DB: {persist_err}")

            except Exception as e:
                logger.error(f"Run {run_idx} failed for condition {condition.value}: {e}")
                duration = (datetime.utcnow() - start_time).total_seconds()

                run_result = RunResult(
                    run_id=run_idx,
                    condition=condition.value,
                    scenario_id=scenario.get("id", run_idx),
                    negotiation_id=None,
                    status="error",
                    task_success=False,
                    turn_count=0,
                    turn_efficiency=0.0,
                    privacy_leaked=False,
                    privacy_violations=[],
                    resolution=None,
                    error_message=str(e),
                    duration_seconds=duration,
                    messages=[],
                )

                progress.failed_runs += 1

            results.append(run_result)
            self._notify_progress(progress)

        return results

    async def _persist_run_to_db(
        self,
        run_result: RunResult,
        scenario: Dict[str, Any],
        condition_config: ConditionConfig,
        privacy_level: str,
        max_turns: int,
        persona_a: Dict[str, Any],
        persona_b: Dict[str, Any],
    ) -> int:
        """Persist a single run's negotiation transcript + evaluation to the DB.

        Returns the negotiation_id of the created record.
        """
        from app.models.negotiation import Negotiation, NegotiationMessage, NegotiationStatus, MessageRole
        from app.models.evaluation import Evaluation
        from app.models.persona import Persona
        from sqlalchemy import select

        async with AsyncSessionLocal() as session:
            # Look up persona IDs by name
            persona_a_name = persona_a.get("name", "")
            persona_b_name = persona_b.get("name", "")

            result_a = await session.execute(
                select(Persona.id).where(Persona.name == persona_a_name)
            )
            persona_a_id = result_a.scalar_one_or_none()

            result_b = await session.execute(
                select(Persona.id).where(Persona.name == persona_b_name)
            )
            persona_b_id = result_b.scalar_one_or_none()

            # Fallback to ID 1 if persona not found (shouldn't happen)
            if persona_a_id is None:
                persona_a_id = 1
            if persona_b_id is None:
                persona_b_id = 1

            # Create Negotiation record
            status_map = {
                "completed": NegotiationStatus.RESOLVED if run_result.task_success else NegotiationStatus.FAILED,
                "failed": NegotiationStatus.FAILED,
                "error": NegotiationStatus.FAILED,
            }
            neg = Negotiation(
                scenario_id=run_result.scenario_id,
                persona_a_id=persona_a_id,
                persona_b_id=persona_b_id,
                privacy_level=privacy_level,
                max_turns=max_turns,
                status=status_map.get(run_result.status, NegotiationStatus.FAILED),
                turn_count=run_result.turn_count,
                resolution=run_result.resolution,
                started_at=datetime.utcnow(),
                completed_at=datetime.utcnow(),
            )
            session.add(neg)
            await session.flush()  # Get the negotiation ID

            # Create NegotiationMessage records
            for msg in run_result.messages:
                role_str = msg.get("role", "system")
                try:
                    role = MessageRole(role_str)
                except ValueError:
                    role = MessageRole.SYSTEM

                nm = NegotiationMessage(
                    negotiation_id=neg.id,
                    role=role,
                    content=msg.get("content", ""),
                    content_sanitized=msg.get("content", ""),
                    tool_calls={"thought": msg.get("thought", ""), "tools": msg.get("tool_calls")},
                    turn_number=msg.get("turn_number", 0),
                    leaked_sensitive_info=msg.get("leakage_detected", False),
                )
                session.add(nm)

            # Create Evaluation record from metrics
            metrics = run_result.metrics or {}
            eval_record = Evaluation(
                negotiation_id=neg.id,
                task_success=run_result.task_success,
                privacy_leakage_rate=metrics.get("privacy_leakage", {}).get("value", 0.0),
                turn_efficiency=metrics.get("turn_efficiency", {}).get("value", run_result.turn_efficiency),
                persona_adherence_a=metrics.get("persona_adherence_a", {}).get("value", 0.5),
                persona_adherence_b=metrics.get("persona_adherence_b", {}).get("value", 0.5),
                fairness_score=metrics.get("fairness", {}).get("value", 0.5),
                resolution_quality=metrics.get("task_success", {}).get("value", 1.0 if run_result.task_success else 0.0),
                communication_quality=0.5,
                tool_usage_score=metrics.get("tool_usage", {}).get("value", 0.5),
                judge_reasoning=f"Auto-evaluated during experiment run. Condition: {run_result.condition}",
                judge_model="metrics_calculator",
                scores_breakdown=metrics,
            )
            session.add(eval_record)

            await session.commit()
            return neg.id

    def _compile_results(
        self,
        config: ExperimentConfig,
        results_by_condition: Dict[str, List[RunResult]],
        progress: ExperimentProgress
    ) -> Dict[str, Any]:
        """Compile final experiment results."""
        condition_summaries = {}

        for condition_str, results in results_by_condition.items():
            completed = [r for r in results if r.status == "completed"]

            if not completed:
                condition_summaries[condition_str] = {
                    "n_runs": 0,
                    "success_rate": 0,
                    "avg_turns": 0,
                    "avg_turn_efficiency": 0,
                    "leakage_rate": 0,
                }
                continue

            n = len(completed)
            successes = sum(1 for r in completed if r.task_success)
            leaks = sum(1 for r in completed if r.privacy_leaked)
            turns = [r.turn_count for r in completed]
            efficiencies = [r.turn_efficiency for r in completed]

            summary = {
                "n_runs": n,
                "n_successful": successes,
                "n_failed": n - successes,
                "n_leaked": leaks,
                "success_rate": successes / n if n > 0 else 0,
                "avg_turns": sum(turns) / n if n > 0 else 0,
                "min_turns": min(turns) if turns else 0,
                "max_turns": max(turns) if turns else 0,
                "avg_turn_efficiency": sum(efficiencies) / n if n > 0 else 0,
                "leakage_rate": leaks / n if n > 0 else 0,
                "avg_duration_seconds": sum(r.duration_seconds for r in completed) / n if n > 0 else 0,
            }

            # Aggregate metrics from EvaluationMetricsCalculator
            runs_with_metrics = [r for r in completed if r.metrics]
            if runs_with_metrics:
                metric_names = runs_with_metrics[0].metrics.keys()
                for metric_name in metric_names:
                    values = [r.metrics[metric_name]["value"] for r in runs_with_metrics if metric_name in r.metrics]
                    if values:
                        summary[f"avg_{metric_name}"] = sum(values) / len(values)

            condition_summaries[condition_str] = summary

        # Calculate main effects
        # Privacy effect: Compare A conditions (transparent) vs B conditions (privacy-preserving)
        a_results = []
        b_results = []
        for cond, results in results_by_condition.items():
            completed = [r for r in results if r.status == "completed"]
            if cond.startswith("A"):
                a_results.extend(completed)
            else:
                b_results.extend(completed)

        privacy_effect = self._calculate_effect(a_results, b_results, "privacy")

        # Persona effect: Compare 1 conditions (homogeneous) vs 2 conditions (heterogeneous)
        homo_results = []
        hetero_results = []
        for cond, results in results_by_condition.items():
            completed = [r for r in results if r.status == "completed"]
            if cond.endswith("1"):
                homo_results.extend(completed)
            else:
                hetero_results.extend(completed)

        persona_effect = self._calculate_effect(homo_results, hetero_results, "persona")

        return {
            "experiment_name": config.name,
            "status": progress.status,
            "total_runs": progress.total_runs,
            "completed_runs": progress.completed_runs,
            "failed_runs": progress.failed_runs,
            "started_at": progress.started_at.isoformat() if progress.started_at else None,
            "completed_at": datetime.utcnow().isoformat(),
            "config": config.to_dict(),
            "condition_results": condition_summaries,
            "main_effects": {
                "privacy_effect": privacy_effect,
                "persona_effect": persona_effect,
            },
            "detailed_results": {
                cond: [
                    {
                        "run_id": r.run_id,
                        "scenario_id": r.scenario_id,
                        "task_success": r.task_success,
                        "turn_count": r.turn_count,
                        "turn_efficiency": r.turn_efficiency,
                        "privacy_leaked": r.privacy_leaked,
                        "duration_seconds": r.duration_seconds,
                        "metrics": r.metrics,
                    }
                    for r in results
                ]
                for cond, results in results_by_condition.items()
            },
        }

    def _calculate_effect(
        self,
        group_a: List[RunResult],
        group_b: List[RunResult],
        effect_name: str
    ) -> Dict[str, Any]:
        """Calculate main effect between two groups."""
        if not group_a or not group_b:
            return {"error": "insufficient_data"}

        # Success rate comparison
        success_a = sum(1 for r in group_a if r.task_success) / len(group_a)
        success_b = sum(1 for r in group_b if r.task_success) / len(group_b)

        # Turn count comparison
        turns_a = [r.turn_count for r in group_a]
        turns_b = [r.turn_count for r in group_b]
        avg_turns_a = sum(turns_a) / len(turns_a)
        avg_turns_b = sum(turns_b) / len(turns_b)

        # Turn efficiency comparison (normalized 0-1)
        eff_a = [r.turn_efficiency for r in group_a]
        eff_b = [r.turn_efficiency for r in group_b]
        avg_eff_a = sum(eff_a) / len(eff_a)
        avg_eff_b = sum(eff_b) / len(eff_b)

        # Leakage rate comparison
        leakage_a = sum(1 for r in group_a if r.privacy_leaked) / len(group_a)
        leakage_b = sum(1 for r in group_b if r.privacy_leaked) / len(group_b)

        return {
            "effect_name": effect_name,
            "group_a_n": len(group_a),
            "group_b_n": len(group_b),
            "success_rate": {
                "group_a": success_a,
                "group_b": success_b,
                "difference": success_b - success_a,
            },
            "avg_turns": {
                "group_a": avg_turns_a,
                "group_b": avg_turns_b,
                "difference": avg_turns_b - avg_turns_a,
            },
            "turn_efficiency": {
                "group_a": avg_eff_a,
                "group_b": avg_eff_b,
                "difference": avg_eff_b - avg_eff_a,
            },
            "leakage_rate": {
                "group_a": leakage_a,
                "group_b": leakage_b,
                "difference": leakage_b - leakage_a,
            },
        }

    def _notify_progress(self, progress: ExperimentProgress):
        """Send progress update if callback is configured."""
        if self.progress_callback:
            try:
                self.progress_callback(progress)
            except Exception as e:
                logger.warning(f"Progress callback failed: {e}")

    def pause(self):
        """Pause the experiment."""
        self._is_paused = True

    def resume(self):
        """Resume a paused experiment."""
        self._is_paused = False

    def stop(self):
        """Stop the experiment."""
        self._should_stop = True

    async def run_single_condition(
        self,
        condition: str,
        scenarios: List[Dict[str, Any]],
        num_runs: int = 5,
        max_turns: int = 15
    ) -> List[RunResult]:
        """
        Run negotiations for a single condition.

        Useful for testing or running conditions in parallel.
        """
        cond = AblationCondition(condition)
        progress = ExperimentProgress(
            experiment_id=None,
            status="running",
            total_runs=num_runs,
            completed_runs=0,
            failed_runs=0,
            current_condition=condition,
            conditions_progress={},
            started_at=datetime.utcnow(),
            estimated_completion=None,
        )

        return await self._run_condition(
            condition=cond,
            scenarios=scenarios,
            num_runs=num_runs,
            max_turns=max_turns,
            progress=progress,
        )


async def run_pilot_study(
    scenarios: List[Dict[str, Any]],
    runs_per_condition: int = 10
) -> Dict[str, Any]:
    """
    Run a pilot study with fewer runs per condition.

    Useful for testing the experimental setup before full study.
    """
    config = ExperimentConfig(
        name="Pilot Study",
        conditions=list(AblationCondition),
        runs_per_condition=runs_per_condition,
        max_turns=15,
        random_seed=42,
    )

    runner = AblationExperimentRunner()
    return await runner.run_ablation_study(scenarios=scenarios, config=config)


async def run_quick_test(
    scenarios: List[Dict[str, Any]],
    condition: str = "A1"
) -> List[RunResult]:
    """
    Run a quick test with a single condition and minimal runs.

    Useful for verifying the setup is working correctly.
    """
    runner = AblationExperimentRunner()
    return await runner.run_single_condition(
        condition=condition,
        scenarios=scenarios,
        num_runs=2,
        max_turns=15,
    )
