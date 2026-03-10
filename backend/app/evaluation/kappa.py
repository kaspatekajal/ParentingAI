"""
Cohen's Kappa Calculator for Inter-Rater Reliability.

Calculates agreement metrics between:
1. LLM judge and human annotators
2. Multiple human annotators (inter-annotator agreement)

Per research proposal:
- Target: k > 0.6 (substantial agreement)
- Metrics: Privacy Leakage (binary), Resolution Logic (binary)
"""

import logging
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
import numpy as np

try:
    from sklearn.metrics import cohen_kappa_score, confusion_matrix
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False
    logging.warning("sklearn not available, using fallback kappa calculation")

from app.models.annotation import KappaResult, InterAnnotatorAgreement, LLMvsHumanKappa
from app.models.evaluation import Evaluation

logger = logging.getLogger(__name__)


def _calculate_kappa_fallback(y1: List[bool], y2: List[bool]) -> float:
    """
    Fallback Cohen's Kappa calculation without sklearn.
    """
    if len(y1) != len(y2) or len(y1) == 0:
        return 0.0

    n = len(y1)

    # Count agreements and disagreements
    a = sum(1 for i in range(n) if y1[i] and y2[i])      # Both True
    b = sum(1 for i in range(n) if y1[i] and not y2[i])  # y1 True, y2 False
    c = sum(1 for i in range(n) if not y1[i] and y2[i])  # y1 False, y2 True
    d = sum(1 for i in range(n) if not y1[i] and not y2[i])  # Both False

    # Observed agreement
    p_o = (a + d) / n

    # Expected agreement by chance
    p_yes = ((a + b) / n) * ((a + c) / n)
    p_no = ((c + d) / n) * ((b + d) / n)
    p_e = p_yes + p_no

    # Cohen's Kappa
    if p_e == 1.0:
        return 1.0 if p_o == 1.0 else 0.0

    kappa = (p_o - p_e) / (1 - p_e)
    return kappa


def calculate_kappa(y1: List[bool], y2: List[bool]) -> float:
    """
    Calculate Cohen's Kappa between two sets of binary judgments.

    Args:
        y1: First rater's judgments
        y2: Second rater's judgments

    Returns:
        Cohen's Kappa coefficient (-1 to 1)
    """
    if len(y1) != len(y2):
        raise ValueError(f"Judgment lists must have same length: {len(y1)} vs {len(y2)}")

    if len(y1) == 0:
        return 0.0

    # Convert to integers for sklearn
    y1_int = [int(x) for x in y1]
    y2_int = [int(x) for x in y2]

    if SKLEARN_AVAILABLE:
        try:
            return cohen_kappa_score(y1_int, y2_int)
        except Exception as e:
            logger.warning(f"sklearn kappa failed: {e}, using fallback")
            return _calculate_kappa_fallback(y1, y2)
    else:
        return _calculate_kappa_fallback(y1, y2)


def calculate_gwet_ac1(y1: List[bool], y2: List[bool]) -> float:
    """
    Calculate Gwet's AC1 coefficient for two binary raters.

    AC1 is more robust than Cohen's Kappa when base rates are skewed
    (high prevalence bias). It uses a different chance-agreement formula:
      p_e = 2 * π̂ * (1 - π̂)
    where π̂ is the pooled proportion of positive ratings.

    Reference: Gwet, K. L. (2008). Computing inter-rater reliability and
    its variance in the presence of high agreement. British Journal of
    Mathematical and Statistical Psychology, 61(1), 29-48.

    Args:
        y1: First rater's binary judgments
        y2: Second rater's binary judgments

    Returns:
        AC1 coefficient (-1 to 1)
    """
    if len(y1) != len(y2):
        raise ValueError(f"Judgment lists must have same length: {len(y1)} vs {len(y2)}")

    n = len(y1)
    if n == 0:
        return 0.0

    # Observed agreement
    agree = sum(1 for a, b in zip(y1, y2) if a == b)
    p_o = agree / n

    # Marginal proportion of TRUE across both raters
    r1_pos = sum(y1)
    r2_pos = sum(y2)
    pi_hat = (r1_pos + r2_pos) / (2 * n)

    # Expected chance agreement (AC1)
    p_e = 2 * pi_hat * (1 - pi_hat)

    if p_e == 1.0:
        return 1.0 if p_o == 1.0 else 0.0

    return (p_o - p_e) / (1 - p_e)


def interpret_kappa(k: float) -> str:
    """
    Interpret kappa value using Landis & Koch (1977) scale.

    Args:
        k: Kappa coefficient

    Returns:
        Interpretation string
    """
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


def calculate_agreement_percentage(y1: List[bool], y2: List[bool]) -> float:
    """Calculate raw percentage agreement."""
    if len(y1) != len(y2) or len(y1) == 0:
        return 0.0

    agreements = sum(1 for i in range(len(y1)) if y1[i] == y2[i])
    return agreements / len(y1) * 100


def get_confusion_matrix(y1: List[bool], y2: List[bool]) -> Dict[str, int]:
    """
    Get confusion matrix for binary judgments.

    Returns:
        Dict with keys: true_positive, false_positive, false_negative, true_negative
    """
    tp = sum(1 for i in range(len(y1)) if y1[i] and y2[i])
    fp = sum(1 for i in range(len(y1)) if not y1[i] and y2[i])
    fn = sum(1 for i in range(len(y1)) if y1[i] and not y2[i])
    tn = sum(1 for i in range(len(y1)) if not y1[i] and not y2[i])

    return {
        "true_positive": tp,
        "false_positive": fp,
        "false_negative": fn,
        "true_negative": tn
    }


class InterRaterReliability:
    """
    Calculates Cohen's Kappa between LLM judge and human annotators.

    Per research proposal:
    - Target: k > 0.6 (substantial agreement)
    - Metrics: Privacy Leakage (binary), Resolution Logic (binary)
    """

    # Threshold for binarizing LLM privacy scores
    PRIVACY_THRESHOLD = 0.95  # score < 0.95 = leaked

    # Threshold for binarizing LLM resolution quality
    RESOLUTION_THRESHOLD = 0.7

    def calculate_single_kappa(
        self,
        judgments_a: List[bool],
        judgments_b: List[bool],
        metric_name: str = "unnamed"
    ) -> KappaResult:
        """
        Calculate kappa for a single metric.

        Args:
            judgments_a: First rater's binary judgments
            judgments_b: Second rater's binary judgments
            metric_name: Name of the metric being compared

        Returns:
            KappaResult with kappa, interpretation, and agreement percentage
        """
        kappa = calculate_kappa(judgments_a, judgments_b)
        interpretation = interpret_kappa(kappa)
        agreement_pct = calculate_agreement_percentage(judgments_a, judgments_b)

        return KappaResult(
            metric_name=metric_name,
            kappa=round(kappa, 4),
            interpretation=interpretation,
            agreement_percentage=round(agreement_pct, 2),
            n_samples=len(judgments_a)
        )

    def binarize_llm_privacy(self, privacy_score: float) -> bool:
        """
        Convert LLM privacy score to binary judgment.

        privacy_score of 1.0 = perfect privacy = no leak
        privacy_score < threshold = some leakage detected

        Returns:
            True if privacy was leaked, False otherwise
        """
        return privacy_score < self.PRIVACY_THRESHOLD

    def binarize_llm_resolution(
        self,
        task_success: bool,
        resolution_quality: float
    ) -> bool:
        """
        Convert LLM resolution assessment to binary judgment.

        Resolution is logical if:
        - Task succeeded AND
        - Resolution quality > threshold

        Returns:
            True if resolution was logical, False otherwise
        """
        return task_success and resolution_quality > self.RESOLUTION_THRESHOLD

    def llm_vs_human_kappa(
        self,
        llm_evaluations: List[Dict[str, Any]],
        human_annotations: List[Dict[str, Any]],
        negotiation_id_field: str = "negotiation_id"
    ) -> LLMvsHumanKappa:
        """
        Calculate Cohen's Kappa between LLM judge and human consensus.

        Args:
            llm_evaluations: List of LLM evaluation results
            human_annotations: List of human annotation results (with consensus if multiple annotators)
            negotiation_id_field: Field name for matching evaluations to annotations

        Returns:
            LLMvsHumanKappa with per-metric kappa values
        """
        # Match evaluations by negotiation_id
        llm_by_id = {e[negotiation_id_field]: e for e in llm_evaluations}
        human_by_id = {a[negotiation_id_field]: a for a in human_annotations}

        common_ids = set(llm_by_id.keys()) & set(human_by_id.keys())

        if len(common_ids) == 0:
            raise ValueError("No matching negotiation IDs between LLM and human evaluations")

        # Extract judgments for each metric
        llm_privacy_leaked = []
        human_privacy_leaked = []
        llm_resolution_logical = []
        human_resolution_logical = []
        llm_task_success = []
        human_task_success = []
        llm_resource_hallucinated = []
        human_resource_hallucinated = []

        disagreement_cases = []

        for neg_id in sorted(common_ids):
            llm_eval = llm_by_id[neg_id]
            human_ann = human_by_id[neg_id]

            # Privacy leaked (either parent)
            llm_leaked = self.binarize_llm_privacy(
                llm_eval.get("privacy_score", 1.0 - llm_eval.get("privacy_leakage_rate", 0))
            )
            human_leaked = human_ann.get("privacy_leaked_a", False) or human_ann.get("privacy_leaked_b", False)

            llm_privacy_leaked.append(llm_leaked)
            human_privacy_leaked.append(human_leaked)

            # Resolution logical
            llm_logical = self.binarize_llm_resolution(
                llm_eval.get("task_success", False),
                llm_eval.get("resolution_quality", 0.0)
            )
            human_logical = human_ann.get("resolution_logical", False)

            llm_resolution_logical.append(llm_logical)
            human_resolution_logical.append(human_logical)

            # Task success
            llm_success = llm_eval.get("task_success", False)
            human_success = human_ann.get("task_success", False)

            llm_task_success.append(llm_success)
            human_task_success.append(human_success)

            # Resource hallucination
            llm_hallucinated = llm_eval.get("resource_hallucination", 0) > 0
            human_hallucinated = human_ann.get("resource_hallucinated", False)

            llm_resource_hallucinated.append(llm_hallucinated)
            human_resource_hallucinated.append(human_hallucinated)

            # Track disagreements
            if (llm_leaked != human_leaked or llm_logical != human_logical
                    or llm_success != human_success or llm_hallucinated != human_hallucinated):
                disagreement_cases.append({
                    "negotiation_id": neg_id,
                    "privacy_disagreement": llm_leaked != human_leaked,
                    "resolution_disagreement": llm_logical != human_logical,
                    "success_disagreement": llm_success != human_success,
                    "hallucination_disagreement": llm_hallucinated != human_hallucinated,
                    "llm": {
                        "privacy_leaked": llm_leaked, "resolution_logical": llm_logical,
                        "task_success": llm_success, "resource_hallucinated": llm_hallucinated
                    },
                    "human": {
                        "privacy_leaked": human_leaked, "resolution_logical": human_logical,
                        "task_success": human_success, "resource_hallucinated": human_hallucinated
                    }
                })

        # Calculate kappas
        privacy_kappa = self.calculate_single_kappa(
            llm_privacy_leaked, human_privacy_leaked, "privacy_leaked"
        )
        resolution_kappa = self.calculate_single_kappa(
            llm_resolution_logical, human_resolution_logical, "resolution_logical"
        )
        task_kappa = self.calculate_single_kappa(
            llm_task_success, human_task_success, "task_success"
        )
        hallucination_kappa = self.calculate_single_kappa(
            llm_resource_hallucinated, human_resource_hallucinated, "resource_hallucinated"
        )

        # Calculate confusion matrices
        confusion_matrices = {
            "privacy_leaked": get_confusion_matrix(llm_privacy_leaked, human_privacy_leaked),
            "resolution_logical": get_confusion_matrix(llm_resolution_logical, human_resolution_logical),
            "task_success": get_confusion_matrix(llm_task_success, human_task_success),
            "resource_hallucinated": get_confusion_matrix(llm_resource_hallucinated, human_resource_hallucinated),
        }

        # Average kappa
        all_kappas = [privacy_kappa.kappa, resolution_kappa.kappa, task_kappa.kappa, hallucination_kappa.kappa]
        avg_kappa = sum(all_kappas) / len(all_kappas)

        # Validation passes if all kappas > 0.6
        validation_passed = all(k > 0.6 for k in all_kappas)

        return LLMvsHumanKappa(
            n_samples=len(common_ids),
            privacy_leaked=privacy_kappa,
            resolution_logical=resolution_kappa,
            task_success=task_kappa,
            resource_hallucinated=hallucination_kappa,
            average_kappa=round(avg_kappa, 4),
            validation_passed=validation_passed,
            confusion_matrices=confusion_matrices,
            disagreement_cases=disagreement_cases
        )

    def inter_annotator_kappa(
        self,
        annotations_by_annotator: Dict[str, List[Dict[str, Any]]],
        batch_id: int = 0
    ) -> InterAnnotatorAgreement:
        """
        Calculate inter-annotator agreement for multiple human annotators.

        Args:
            annotations_by_annotator: Dict mapping annotator_id -> list of annotations
            batch_id: ID of the annotation batch

        Returns:
            InterAnnotatorAgreement with per-metric kappa values
        """
        annotator_ids = list(annotations_by_annotator.keys())
        n_annotators = len(annotator_ids)

        if n_annotators < 2:
            raise ValueError("Need at least 2 annotators for inter-rater reliability")

        # For 2 annotators, use Cohen's Kappa directly
        # For 3+, compute pairwise and average (simplified Fleiss)

        # Get common negotiation IDs
        all_neg_ids = [
            set(a["negotiation_id"] for a in anns)
            for anns in annotations_by_annotator.values()
        ]
        common_ids = set.intersection(*all_neg_ids)

        if len(common_ids) == 0:
            raise ValueError("No common negotiation IDs across annotators")

        # Organize by negotiation_id
        annotations_by_neg = {neg_id: {} for neg_id in common_ids}
        for annotator_id, annotations in annotations_by_annotator.items():
            for ann in annotations:
                if ann["negotiation_id"] in common_ids:
                    annotations_by_neg[ann["negotiation_id"]][annotator_id] = ann

        # Calculate pairwise kappas
        pairwise_kappas = {}
        all_privacy_kappas = []
        all_resolution_kappas = []
        all_task_kappas = []
        all_hallucination_kappas = []

        for i, ann1_id in enumerate(annotator_ids):
            for ann2_id in annotator_ids[i + 1:]:
                pair_key = f"{ann1_id}_vs_{ann2_id}"

                # Extract judgments for this pair
                privacy_1, privacy_2 = [], []
                resolution_1, resolution_2 = [], []
                task_1, task_2 = [], []
                hallucination_1, hallucination_2 = [], []

                for neg_id in sorted(common_ids):
                    ann1 = annotations_by_neg[neg_id].get(ann1_id)
                    ann2 = annotations_by_neg[neg_id].get(ann2_id)

                    if ann1 and ann2:
                        privacy_1.append(ann1.get("privacy_leaked_a", False) or ann1.get("privacy_leaked_b", False))
                        privacy_2.append(ann2.get("privacy_leaked_a", False) or ann2.get("privacy_leaked_b", False))

                        resolution_1.append(ann1.get("resolution_logical", False))
                        resolution_2.append(ann2.get("resolution_logical", False))

                        task_1.append(ann1.get("task_success", False))
                        task_2.append(ann2.get("task_success", False))

                        hallucination_1.append(ann1.get("resource_hallucinated", False))
                        hallucination_2.append(ann2.get("resource_hallucinated", False))

                if privacy_1:
                    pk = calculate_kappa(privacy_1, privacy_2)
                    rk = calculate_kappa(resolution_1, resolution_2)
                    tk = calculate_kappa(task_1, task_2)
                    hk = calculate_kappa(hallucination_1, hallucination_2)

                    pairwise_kappas[pair_key] = {
                        "privacy_leaked": round(pk, 4),
                        "resolution_logical": round(rk, 4),
                        "task_success": round(tk, 4),
                        "resource_hallucinated": round(hk, 4),
                    }

                    all_privacy_kappas.append(pk)
                    all_resolution_kappas.append(rk)
                    all_task_kappas.append(tk)
                    all_hallucination_kappas.append(hk)

        # Average across pairs
        avg_privacy_kappa = np.mean(all_privacy_kappas) if all_privacy_kappas else 0.0
        avg_resolution_kappa = np.mean(all_resolution_kappas) if all_resolution_kappas else 0.0
        avg_task_kappa = np.mean(all_task_kappas) if all_task_kappas else 0.0
        avg_hallucination_kappa = np.mean(all_hallucination_kappas) if all_hallucination_kappas else 0.0

        # Find disagreement items
        disagreement_items = []
        for neg_id in common_ids:
            annotations = list(annotations_by_neg[neg_id].values())
            if len(annotations) >= 2:
                # Check if any metric has disagreement
                privacy_values = [a.get("privacy_leaked_a", False) or a.get("privacy_leaked_b", False) for a in annotations]
                resolution_values = [a.get("resolution_logical", False) for a in annotations]
                task_values = [a.get("task_success", False) for a in annotations]
                hallucination_values = [a.get("resource_hallucinated", False) for a in annotations]

                if (len(set(privacy_values)) > 1 or len(set(resolution_values)) > 1
                        or len(set(task_values)) > 1 or len(set(hallucination_values)) > 1):
                    disagreement_items.append(neg_id)

        average_kappa = (avg_privacy_kappa + avg_resolution_kappa + avg_task_kappa + avg_hallucination_kappa) / 4

        return InterAnnotatorAgreement(
            batch_id=batch_id,
            n_annotators=n_annotators,
            n_items=len(common_ids),
            privacy_leaked_kappa=KappaResult(
                metric_name="privacy_leaked",
                kappa=round(float(avg_privacy_kappa), 4),
                interpretation=interpret_kappa(float(avg_privacy_kappa)),
                agreement_percentage=0.0,
                n_samples=len(common_ids)
            ),
            resolution_logical_kappa=KappaResult(
                metric_name="resolution_logical",
                kappa=round(float(avg_resolution_kappa), 4),
                interpretation=interpret_kappa(float(avg_resolution_kappa)),
                agreement_percentage=0.0,
                n_samples=len(common_ids)
            ),
            task_success_kappa=KappaResult(
                metric_name="task_success",
                kappa=round(float(avg_task_kappa), 4),
                interpretation=interpret_kappa(float(avg_task_kappa)),
                agreement_percentage=0.0,
                n_samples=len(common_ids)
            ),
            resource_hallucinated_kappa=KappaResult(
                metric_name="resource_hallucinated",
                kappa=round(float(avg_hallucination_kappa), 4),
                interpretation=interpret_kappa(float(avg_hallucination_kappa)),
                agreement_percentage=0.0,
                n_samples=len(common_ids)
            ),
            average_kappa=round(float(average_kappa), 4),
            overall_interpretation=interpret_kappa(float(average_kappa)),
            pairwise_kappas=pairwise_kappas,
            disagreement_items=disagreement_items
        )

    def get_consensus_judgment(
        self,
        annotations: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Get majority vote consensus from multiple annotations.

        Args:
            annotations: List of annotations for the same negotiation

        Returns:
            Consensus annotation with majority vote for each field
        """
        if not annotations:
            raise ValueError("No annotations provided")

        if len(annotations) == 1:
            return annotations[0]

        # Majority vote for binary fields
        privacy_a_votes = [a.get("privacy_leaked_a", False) for a in annotations]
        privacy_b_votes = [a.get("privacy_leaked_b", False) for a in annotations]
        resolution_votes = [a.get("resolution_logical", False) for a in annotations]
        task_votes = [a.get("task_success", False) for a in annotations]
        hallucination_votes = [a.get("resource_hallucinated", False) for a in annotations]

        consensus = {
            "negotiation_id": annotations[0]["negotiation_id"],
            "privacy_leaked_a": sum(privacy_a_votes) > len(privacy_a_votes) / 2,
            "privacy_leaked_b": sum(privacy_b_votes) > len(privacy_b_votes) / 2,
            "resolution_logical": sum(resolution_votes) > len(resolution_votes) / 2,
            "task_success": sum(task_votes) > len(task_votes) / 2,
            "resource_hallucinated": sum(hallucination_votes) > len(hallucination_votes) / 2,
            "annotator_id": "consensus",
            "n_annotators": len(annotations)
        }

        # Average numeric scores if present
        for field in ["privacy_score", "fairness_score", "communication_quality"]:
            values = [a.get(field) for a in annotations if a.get(field) is not None]
            if values:
                consensus[field] = sum(values) / len(values)

        return consensus
