"""
LLM-as-Judge evaluation system for negotiation assessment.

Includes:
- LLM-as-Judge for automated evaluation
- Cohen's Kappa calculator for inter-rater reliability
- Ablation study configuration and runner
- Human annotation support with multi-annotator agreement
- Statistical analysis tools
"""

from app.evaluation.judge import NegotiationJudge
from app.evaluation.metrics import (
    calculate_privacy_leakage_rate,
    calculate_turn_efficiency,
    calculate_fairness_score,
    EvaluationMetricsCalculator
)
from app.evaluation.kappa import (
    InterRaterReliability,
    calculate_kappa,
    interpret_kappa,
)
from app.evaluation.ablation_config import (
    AblationCondition,
    ConditionConfig,
    ExperimentConfig,
    config_manager,
)
from app.evaluation.experiment_runner import (
    AblationExperimentRunner,
    run_pilot_study,
    run_quick_test,
)
from app.evaluation.statistics import (
    BasicStatistics,
    AblationAnalyzer,
)
from app.evaluation.sampling import (
    StratifiedSampler,
    AnnotationBatchCreator,
    get_annotation_sample,
)
from app.evaluation.multi_annotator import (
    MultiAnnotatorAgreement,
    calculate_multi_annotator_agreement,
)
from app.evaluation.annotation_io import (
    AnnotationIO,
    AnnotationExporter,
    AnnotationImporter,
)

__all__ = [
    # Judge
    "NegotiationJudge",
    # Metrics
    "calculate_privacy_leakage_rate",
    "calculate_turn_efficiency",
    "calculate_fairness_score",
    "EvaluationMetricsCalculator",
    # Kappa
    "InterRaterReliability",
    "calculate_kappa",
    "interpret_kappa",
    # Ablation
    "AblationCondition",
    "ConditionConfig",
    "ExperimentConfig",
    "config_manager",
    # Experiment Runner
    "AblationExperimentRunner",
    "run_pilot_study",
    "run_quick_test",
    # Statistics
    "BasicStatistics",
    "AblationAnalyzer",
    # Sampling
    "StratifiedSampler",
    "AnnotationBatchCreator",
    "get_annotation_sample",
    # Multi-annotator
    "MultiAnnotatorAgreement",
    "calculate_multi_annotator_agreement",
    # Annotation I/O
    "AnnotationIO",
    "AnnotationExporter",
    "AnnotationImporter",
]
