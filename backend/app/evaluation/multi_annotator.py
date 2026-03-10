"""
Multi-Annotator Agreement Module.

Provides functions for calculating inter-annotator agreement metrics
when multiple human experts annotate the same negotiations.

Supports:
- Cohen's Kappa (2 annotators)
- Fleiss' Kappa (3+ annotators)
- Pairwise agreement analysis
- Consensus judgment derivation
"""

from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
import math


@dataclass
class PairwiseAgreement:
    """Agreement between two annotators."""
    annotator_a: str
    annotator_b: str
    metric: str
    kappa: float
    interpretation: str
    agreement_percentage: float
    n_items: int
    disagreements: List[int]  # Negotiation IDs where they disagree


@dataclass
class FleissKappaResult:
    """Result of Fleiss' Kappa calculation for multiple annotators."""
    kappa: float
    interpretation: str
    n_annotators: int
    n_items: int
    n_categories: int
    category_proportions: Dict[str, float]


@dataclass
class MultiAnnotatorReport:
    """Complete inter-annotator agreement report."""
    n_annotators: int
    n_items: int
    metrics_analyzed: List[str]

    # Per-metric results
    pairwise_agreements: Dict[str, List[PairwiseAgreement]]
    fleiss_kappa: Dict[str, FleissKappaResult]  # Only if 3+ annotators

    # Summary
    average_pairwise_kappa: Dict[str, float]
    overall_agreement: str  # poor, fair, moderate, substantial, almost_perfect

    # Disagreement analysis
    disagreement_items: List[int]
    disagreement_by_metric: Dict[str, List[int]]


class MultiAnnotatorAgreement:
    """
    Calculates agreement metrics for multiple annotators.

    Supports:
    - 2 annotators: Cohen's Kappa
    - 3+ annotators: Fleiss' Kappa + pairwise Cohen's Kappa
    """

    METRICS = ["privacy_leaked_a", "privacy_leaked_b", "resolution_logical", "task_success", "resource_hallucinated"]

    def __init__(self):
        pass

    def calculate_cohens_kappa(
        self,
        ratings_a: List[bool],
        ratings_b: List[bool]
    ) -> Tuple[float, float]:
        """
        Calculate Cohen's Kappa for two raters with binary ratings.

        Returns:
            (kappa, agreement_percentage)
        """
        if len(ratings_a) != len(ratings_b) or len(ratings_a) == 0:
            return 0.0, 0.0

        n = len(ratings_a)

        # Count agreements
        agree_true = sum(1 for a, b in zip(ratings_a, ratings_b) if a and b)
        agree_false = sum(1 for a, b in zip(ratings_a, ratings_b) if not a and not b)
        agreement = (agree_true + agree_false) / n

        # Expected agreement by chance
        p_a_true = sum(ratings_a) / n
        p_a_false = 1 - p_a_true
        p_b_true = sum(ratings_b) / n
        p_b_false = 1 - p_b_true

        expected = p_a_true * p_b_true + p_a_false * p_b_false

        # Cohen's Kappa
        if expected == 1.0:
            kappa = 1.0 if agreement == 1.0 else 0.0
        else:
            kappa = (agreement - expected) / (1 - expected)

        return kappa, agreement * 100

    def calculate_fleiss_kappa(
        self,
        ratings_matrix: List[List[bool]],
        annotator_ids: List[str]
    ) -> FleissKappaResult:
        """
        Calculate Fleiss' Kappa for multiple raters.

        Args:
            ratings_matrix: List of lists, where ratings_matrix[i][j] is
                annotator i's rating for item j
            annotator_ids: List of annotator identifiers

        Returns:
            FleissKappaResult with kappa and interpretation
        """
        n_annotators = len(ratings_matrix)
        if n_annotators < 2:
            return FleissKappaResult(
                kappa=0.0,
                interpretation="insufficient_annotators",
                n_annotators=n_annotators,
                n_items=0,
                n_categories=2,
                category_proportions={}
            )

        n_items = len(ratings_matrix[0]) if ratings_matrix else 0
        if n_items == 0:
            return FleissKappaResult(
                kappa=0.0,
                interpretation="no_items",
                n_annotators=n_annotators,
                n_items=0,
                n_categories=2,
                category_proportions={}
            )

        # For binary ratings (True/False), we have 2 categories
        n_categories = 2

        # Count ratings per item per category
        # category_counts[item_idx] = {True: count, False: count}
        category_counts = []
        for j in range(n_items):
            counts = {True: 0, False: 0}
            for i in range(n_annotators):
                rating = ratings_matrix[i][j]
                counts[rating] += 1
            category_counts.append(counts)

        # Calculate P_i (proportion of agreement for each item)
        p_i_values = []
        for counts in category_counts:
            n_ij_sum = sum(c * (c - 1) for c in counts.values())
            p_i = n_ij_sum / (n_annotators * (n_annotators - 1)) if n_annotators > 1 else 0
            p_i_values.append(p_i)

        # P_bar (mean of P_i)
        p_bar = sum(p_i_values) / n_items if n_items > 0 else 0

        # Calculate P_e (expected agreement by chance)
        # p_j = proportion of all ratings in category j
        total_ratings = n_annotators * n_items
        p_j_true = sum(counts[True] for counts in category_counts) / total_ratings if total_ratings > 0 else 0
        p_j_false = 1 - p_j_true

        p_e = p_j_true ** 2 + p_j_false ** 2

        # Fleiss' Kappa
        if p_e == 1.0:
            kappa = 1.0 if p_bar == 1.0 else 0.0
        else:
            kappa = (p_bar - p_e) / (1 - p_e)

        return FleissKappaResult(
            kappa=kappa,
            interpretation=self._interpret_kappa(kappa),
            n_annotators=n_annotators,
            n_items=n_items,
            n_categories=n_categories,
            category_proportions={
                "true": p_j_true,
                "false": p_j_false,
            }
        )

    def _interpret_kappa(self, k: float) -> str:
        """Interpret kappa value using Landis & Koch (1977) scale."""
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

    def analyze_annotations(
        self,
        annotations_by_annotator: Dict[str, List[Dict[str, Any]]],
        negotiation_ids: Optional[List[int]] = None
    ) -> MultiAnnotatorReport:
        """
        Analyze agreement across multiple annotators.

        Args:
            annotations_by_annotator: Dict mapping annotator_id to list of annotations
                Each annotation should have:
                - negotiation_id
                - privacy_leaked_a (bool)
                - privacy_leaked_b (bool)
                - resolution_logical (bool)
                - task_success (bool)
            negotiation_ids: Optional list of negotiation IDs to analyze
                (defaults to intersection of all annotated items)

        Returns:
            MultiAnnotatorReport with comprehensive agreement analysis
        """
        annotator_ids = list(annotations_by_annotator.keys())
        n_annotators = len(annotator_ids)

        if n_annotators < 2:
            return self._empty_report(n_annotators, 0)

        # Find common negotiation IDs
        all_neg_ids = []
        for annotator_id, annotations in annotations_by_annotator.items():
            neg_ids = {a.get("negotiation_id") for a in annotations}
            all_neg_ids.append(neg_ids)

        common_ids = set.intersection(*all_neg_ids) if all_neg_ids else set()

        if negotiation_ids:
            common_ids = common_ids.intersection(set(negotiation_ids))

        common_ids_list = sorted(list(common_ids))
        n_items = len(common_ids_list)

        if n_items == 0:
            return self._empty_report(n_annotators, 0)

        # Index annotations by negotiation_id for each annotator
        indexed = {}
        for annotator_id, annotations in annotations_by_annotator.items():
            indexed[annotator_id] = {
                a.get("negotiation_id"): a for a in annotations
            }

        # Calculate agreement for each metric
        pairwise_agreements: Dict[str, List[PairwiseAgreement]] = {}
        fleiss_results: Dict[str, FleissKappaResult] = {}
        disagreement_by_metric: Dict[str, List[int]] = {}

        for metric in self.METRICS:
            # Build ratings matrix for Fleiss' Kappa
            ratings_matrix = []
            for annotator_id in annotator_ids:
                ratings = []
                for neg_id in common_ids_list:
                    ann = indexed[annotator_id].get(neg_id, {})
                    ratings.append(bool(ann.get(metric, False)))
                ratings_matrix.append(ratings)

            # Fleiss' Kappa (if 3+ annotators)
            if n_annotators >= 3:
                fleiss_results[metric] = self.calculate_fleiss_kappa(
                    ratings_matrix, annotator_ids
                )

            # Pairwise Cohen's Kappa
            pairwise_list = []
            for i in range(n_annotators):
                for j in range(i + 1, n_annotators):
                    kappa, agree_pct = self.calculate_cohens_kappa(
                        ratings_matrix[i], ratings_matrix[j]
                    )

                    # Find disagreements
                    disagreements = [
                        common_ids_list[k]
                        for k in range(n_items)
                        if ratings_matrix[i][k] != ratings_matrix[j][k]
                    ]

                    pairwise_list.append(PairwiseAgreement(
                        annotator_a=annotator_ids[i],
                        annotator_b=annotator_ids[j],
                        metric=metric,
                        kappa=kappa,
                        interpretation=self._interpret_kappa(kappa),
                        agreement_percentage=agree_pct,
                        n_items=n_items,
                        disagreements=disagreements,
                    ))

            pairwise_agreements[metric] = pairwise_list

            # Collect all disagreements for this metric
            all_disagreements = set()
            for pa in pairwise_list:
                all_disagreements.update(pa.disagreements)
            disagreement_by_metric[metric] = sorted(list(all_disagreements))

        # Calculate average pairwise kappa per metric
        avg_kappa = {}
        for metric, pairwise_list in pairwise_agreements.items():
            if pairwise_list:
                avg_kappa[metric] = sum(p.kappa for p in pairwise_list) / len(pairwise_list)
            else:
                avg_kappa[metric] = 0.0

        # Overall agreement interpretation
        overall_avg = sum(avg_kappa.values()) / len(avg_kappa) if avg_kappa else 0
        overall_interpretation = self._interpret_kappa(overall_avg)

        # Items with any disagreement
        all_disagreements = set()
        for neg_ids in disagreement_by_metric.values():
            all_disagreements.update(neg_ids)

        return MultiAnnotatorReport(
            n_annotators=n_annotators,
            n_items=n_items,
            metrics_analyzed=self.METRICS.copy(),
            pairwise_agreements=pairwise_agreements,
            fleiss_kappa=fleiss_results,
            average_pairwise_kappa=avg_kappa,
            overall_agreement=overall_interpretation,
            disagreement_items=sorted(list(all_disagreements)),
            disagreement_by_metric=disagreement_by_metric,
        )

    def _empty_report(self, n_annotators: int, n_items: int) -> MultiAnnotatorReport:
        """Create an empty report for edge cases."""
        return MultiAnnotatorReport(
            n_annotators=n_annotators,
            n_items=n_items,
            metrics_analyzed=self.METRICS.copy(),
            pairwise_agreements={},
            fleiss_kappa={},
            average_pairwise_kappa={},
            overall_agreement="insufficient_data",
            disagreement_items=[],
            disagreement_by_metric={},
        )

    def get_consensus_judgment(
        self,
        annotations_by_annotator: Dict[str, List[Dict[str, Any]]],
        negotiation_id: int
    ) -> Dict[str, Any]:
        """
        Get consensus judgment for a single negotiation using majority vote.

        Args:
            annotations_by_annotator: Dict mapping annotator_id to list of annotations
            negotiation_id: ID of the negotiation to get consensus for

        Returns:
            Dictionary with consensus values for each metric
        """
        # Collect all annotations for this negotiation
        annotations = []
        for annotator_id, ann_list in annotations_by_annotator.items():
            for ann in ann_list:
                if ann.get("negotiation_id") == negotiation_id:
                    annotations.append(ann)
                    break

        if not annotations:
            return {"negotiation_id": negotiation_id, "error": "no_annotations"}

        consensus = {"negotiation_id": negotiation_id}

        for metric in self.METRICS:
            true_count = sum(1 for a in annotations if a.get(metric, False))
            false_count = len(annotations) - true_count

            consensus[metric] = true_count > false_count
            consensus[f"{metric}_agreement"] = max(true_count, false_count) / len(annotations)
            consensus[f"{metric}_votes"] = {"true": true_count, "false": false_count}

        return consensus

    def get_all_consensus_judgments(
        self,
        annotations_by_annotator: Dict[str, List[Dict[str, Any]]],
        negotiation_ids: Optional[List[int]] = None
    ) -> List[Dict[str, Any]]:
        """
        Get consensus judgments for multiple negotiations.

        Args:
            annotations_by_annotator: Dict mapping annotator_id to list of annotations
            negotiation_ids: Optional list of negotiation IDs (defaults to all)

        Returns:
            List of consensus dictionaries
        """
        # Find all negotiation IDs
        if negotiation_ids is None:
            all_ids = set()
            for annotations in annotations_by_annotator.values():
                for ann in annotations:
                    all_ids.add(ann.get("negotiation_id"))
            negotiation_ids = sorted(list(all_ids))

        return [
            self.get_consensus_judgment(annotations_by_annotator, neg_id)
            for neg_id in negotiation_ids
        ]


def calculate_multi_annotator_agreement(
    annotations: List[Dict[str, Any]]
) -> MultiAnnotatorReport:
    """
    Convenience function to calculate agreement from a flat list of annotations.

    Args:
        annotations: List of annotation dicts, each with 'annotator_id' field

    Returns:
        MultiAnnotatorReport
    """
    # Group by annotator
    by_annotator: Dict[str, List[Dict[str, Any]]] = {}
    for ann in annotations:
        annotator_id = ann.get("annotator_id", "unknown")
        if annotator_id not in by_annotator:
            by_annotator[annotator_id] = []
        by_annotator[annotator_id].append(ann)

    calculator = MultiAnnotatorAgreement()
    return calculator.analyze_annotations(by_annotator)
