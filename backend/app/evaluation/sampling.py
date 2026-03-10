"""
Stratified Sampling Module for Human Annotation Study.

Implements sampling strategies for selecting negotiations for human evaluation,
ensuring representation across different outcome categories.
"""

import random
from dataclasses import dataclass
from typing import List, Dict, Any, Optional, Tuple
from enum import Enum


class SamplingStrategy(str, Enum):
    """Available sampling strategies."""
    STRATIFIED = "stratified"  # Equal representation of outcome categories
    RANDOM = "random"  # Pure random sampling
    PROPORTIONAL = "proportional"  # Proportional to category sizes


@dataclass
class NegotiationSample:
    """Represents a negotiation selected for annotation."""
    negotiation_id: int
    scenario_id: int
    category: str  # success, failed, privacy_leaked
    condition: Optional[str]  # A1, A2, B1, B2
    turn_count: int
    status: str
    priority: int  # 1 = high priority for annotation


@dataclass
class SamplingResult:
    """Result of a sampling operation."""
    samples: List[NegotiationSample]
    total_available: int
    sampling_strategy: str
    category_counts: Dict[str, int]
    warnings: List[str]


class StratifiedSampler:
    """
    Implements stratified sampling for human annotation studies.

    Per research proposal (Section 7.4):
    - Sample negotiations representing different outcome categories
    - Ensure coverage of edge cases (privacy leaks, failures)
    - Balance across experimental conditions when applicable
    """

    def __init__(self, random_seed: Optional[int] = 42):
        """Initialize sampler with optional random seed for reproducibility."""
        self.random_seed = random_seed
        if random_seed is not None:
            random.seed(random_seed)

    def get_stratified_sample(
        self,
        negotiations: List[Dict[str, Any]],
        n_successful: int = 20,
        n_failed: int = 15,
        n_privacy_leaked: int = 15,
        balance_conditions: bool = True
    ) -> SamplingResult:
        """
        Get a stratified sample of negotiations for human annotation.

        Args:
            negotiations: List of negotiation records with fields:
                - id: Negotiation ID
                - scenario_id: Associated scenario
                - status: 'agreed', 'failed', 'timeout', etc.
                - privacy_leaked: Boolean indicating privacy violation
                - condition: Experimental condition (optional)
                - turn_count: Number of turns
            n_successful: Number of successful negotiations to sample
            n_failed: Number of failed negotiations to sample
            n_privacy_leaked: Number of privacy-leaked negotiations to sample
            balance_conditions: Whether to balance across experimental conditions

        Returns:
            SamplingResult with selected samples and metadata
        """
        warnings = []

        # Categorize negotiations
        successful = []
        failed = []
        privacy_leaked = []

        for neg in negotiations:
            neg_id = neg.get("id")
            scenario_id = neg.get("scenario_id")
            status = neg.get("status", "")
            leaked = neg.get("privacy_leaked", False)
            condition = neg.get("condition")
            turn_count = neg.get("turn_count", 0)

            sample = NegotiationSample(
                negotiation_id=neg_id,
                scenario_id=scenario_id,
                category="",
                condition=condition,
                turn_count=turn_count,
                status=status,
                priority=1
            )

            # Categorize (a negotiation can be in multiple categories)
            if leaked:
                sample_copy = NegotiationSample(
                    negotiation_id=neg_id,
                    scenario_id=scenario_id,
                    category="privacy_leaked",
                    condition=condition,
                    turn_count=turn_count,
                    status=status,
                    priority=1
                )
                privacy_leaked.append(sample_copy)

            if status in ["agreed", "success", "resolved"]:
                sample.category = "successful"
                successful.append(sample)
            elif status in ["failed", "timeout", "deadlock"]:
                sample.category = "failed"
                failed.append(sample)

        # Sample from each category
        selected_successful = self._sample_from_category(
            successful, n_successful, "successful", balance_conditions
        )
        if len(selected_successful) < n_successful:
            warnings.append(
                f"Only {len(selected_successful)} successful negotiations available "
                f"(requested {n_successful})"
            )

        selected_failed = self._sample_from_category(
            failed, n_failed, "failed", balance_conditions
        )
        if len(selected_failed) < n_failed:
            warnings.append(
                f"Only {len(selected_failed)} failed negotiations available "
                f"(requested {n_failed})"
            )

        selected_leaked = self._sample_from_category(
            privacy_leaked, n_privacy_leaked, "privacy_leaked", balance_conditions
        )
        if len(selected_leaked) < n_privacy_leaked:
            warnings.append(
                f"Only {len(selected_leaked)} privacy-leaked negotiations available "
                f"(requested {n_privacy_leaked})"
            )

        # Combine and deduplicate (by negotiation_id)
        all_samples = selected_successful + selected_failed + selected_leaked
        unique_samples = self._deduplicate_samples(all_samples)

        # Assign priorities (leaked cases get highest priority)
        for sample in unique_samples:
            if sample.category == "privacy_leaked":
                sample.priority = 1
            elif sample.category == "failed":
                sample.priority = 2
            else:
                sample.priority = 3

        return SamplingResult(
            samples=unique_samples,
            total_available=len(negotiations),
            sampling_strategy=SamplingStrategy.STRATIFIED.value,
            category_counts={
                "successful": len(selected_successful),
                "failed": len(selected_failed),
                "privacy_leaked": len(selected_leaked),
                "total_unique": len(unique_samples),
            },
            warnings=warnings,
        )

    def _sample_from_category(
        self,
        items: List[NegotiationSample],
        n: int,
        category: str,
        balance_conditions: bool
    ) -> List[NegotiationSample]:
        """Sample n items from a category, optionally balancing by condition."""
        if not items:
            return []

        if n >= len(items):
            return items.copy()

        if balance_conditions:
            # Group by condition
            by_condition: Dict[str, List[NegotiationSample]] = {}
            for item in items:
                cond = item.condition or "unknown"
                if cond not in by_condition:
                    by_condition[cond] = []
                by_condition[cond].append(item)

            # Sample equally from each condition
            conditions = list(by_condition.keys())
            per_condition = n // len(conditions) if conditions else n
            remainder = n % len(conditions) if conditions else 0

            selected = []
            for i, cond in enumerate(conditions):
                cond_items = by_condition[cond]
                sample_n = per_condition + (1 if i < remainder else 0)
                sample_n = min(sample_n, len(cond_items))
                selected.extend(random.sample(cond_items, sample_n))

            # If we still need more, sample from remaining
            while len(selected) < n and len(selected) < len(items):
                remaining = [item for item in items if item not in selected]
                if remaining:
                    selected.append(random.choice(remaining))
                else:
                    break

            return selected[:n]
        else:
            return random.sample(items, n)

    def _deduplicate_samples(
        self,
        samples: List[NegotiationSample]
    ) -> List[NegotiationSample]:
        """Remove duplicate negotiations, keeping first occurrence."""
        seen_ids = set()
        unique = []
        for sample in samples:
            if sample.negotiation_id not in seen_ids:
                seen_ids.add(sample.negotiation_id)
                unique.append(sample)
        return unique

    def get_random_sample(
        self,
        negotiations: List[Dict[str, Any]],
        n: int
    ) -> SamplingResult:
        """Get a purely random sample of negotiations."""
        if n >= len(negotiations):
            selected = negotiations
        else:
            selected = random.sample(negotiations, n)

        samples = [
            NegotiationSample(
                negotiation_id=neg.get("id"),
                scenario_id=neg.get("scenario_id"),
                category="random",
                condition=neg.get("condition"),
                turn_count=neg.get("turn_count", 0),
                status=neg.get("status", ""),
                priority=1
            )
            for neg in selected
        ]

        return SamplingResult(
            samples=samples,
            total_available=len(negotiations),
            sampling_strategy=SamplingStrategy.RANDOM.value,
            category_counts={"random": len(samples)},
            warnings=[],
        )

    def get_edge_cases(
        self,
        negotiations: List[Dict[str, Any]],
        n: int = 10
    ) -> SamplingResult:
        """
        Sample edge cases - negotiations with unusual characteristics.

        Prioritizes:
        1. Privacy leaks
        2. Very short negotiations (< 3 turns)
        3. Very long negotiations (> 12 turns)
        4. Timeout/deadlock cases
        """
        edge_cases = []
        warnings = []

        for neg in negotiations:
            is_edge = False
            priority = 3

            # Privacy leak - highest priority
            if neg.get("privacy_leaked"):
                is_edge = True
                priority = 1

            # Very short or very long
            turn_count = neg.get("turn_count", 0)
            if turn_count < 3 or turn_count > 12:
                is_edge = True
                priority = min(priority, 2)

            # Timeout or deadlock
            status = neg.get("status", "")
            if status in ["timeout", "deadlock"]:
                is_edge = True
                priority = min(priority, 2)

            if is_edge:
                edge_cases.append(NegotiationSample(
                    negotiation_id=neg.get("id"),
                    scenario_id=neg.get("scenario_id"),
                    category="edge_case",
                    condition=neg.get("condition"),
                    turn_count=turn_count,
                    status=status,
                    priority=priority
                ))

        # Sort by priority and take top n
        edge_cases.sort(key=lambda x: x.priority)
        selected = edge_cases[:n]

        if len(selected) < n:
            warnings.append(f"Only {len(selected)} edge cases found (requested {n})")

        return SamplingResult(
            samples=selected,
            total_available=len(negotiations),
            sampling_strategy="edge_cases",
            category_counts={"edge_cases": len(selected)},
            warnings=warnings,
        )


class AnnotationBatchCreator:
    """
    Creates batches of negotiations for annotation.

    Supports creating multiple batches for different annotators with overlap
    for inter-annotator reliability calculation.
    """

    def __init__(self, sampler: Optional[StratifiedSampler] = None):
        self.sampler = sampler or StratifiedSampler()

    def create_annotation_batch(
        self,
        negotiations: List[Dict[str, Any]],
        batch_size: int = 50,
        n_annotators: int = 2,
        overlap_percentage: float = 1.0  # 100% overlap = all annotators see all items
    ) -> Dict[str, Any]:
        """
        Create an annotation batch for multiple annotators.

        Args:
            negotiations: Available negotiations to sample from
            batch_size: Total number of negotiations in the batch
            n_annotators: Number of annotators
            overlap_percentage: Proportion of items all annotators should see

        Returns:
            Dictionary with batch configuration and assignments
        """
        # Get stratified sample
        sample_result = self.sampler.get_stratified_sample(
            negotiations,
            n_successful=batch_size // 3,
            n_failed=batch_size // 3,
            n_privacy_leaked=batch_size // 3 + batch_size % 3,  # Prioritize edge cases
        )

        samples = sample_result.samples[:batch_size]
        negotiation_ids = [s.negotiation_id for s in samples]

        # Calculate overlap
        n_overlap = int(len(negotiation_ids) * overlap_percentage)
        overlap_ids = negotiation_ids[:n_overlap]

        # Remaining items can be split among annotators if not full overlap
        remaining_ids = negotiation_ids[n_overlap:]
        items_per_annotator = len(remaining_ids) // n_annotators if n_annotators > 0 else 0

        # Create annotator assignments
        annotator_assignments = {}
        for i in range(n_annotators):
            annotator_id = f"annotator_{i + 1}"
            start_idx = i * items_per_annotator
            end_idx = start_idx + items_per_annotator if i < n_annotators - 1 else len(remaining_ids)

            annotator_assignments[annotator_id] = {
                "overlap_items": overlap_ids.copy(),
                "unique_items": remaining_ids[start_idx:end_idx],
                "total_items": len(overlap_ids) + (end_idx - start_idx),
            }

        return {
            "batch_size": len(negotiation_ids),
            "negotiation_ids": negotiation_ids,
            "n_annotators": n_annotators,
            "overlap_items": overlap_ids,
            "n_overlap": len(overlap_ids),
            "annotator_assignments": annotator_assignments,
            "sampling_result": {
                "strategy": sample_result.sampling_strategy,
                "category_counts": sample_result.category_counts,
                "warnings": sample_result.warnings,
            },
            "samples_detail": [
                {
                    "negotiation_id": s.negotiation_id,
                    "scenario_id": s.scenario_id,
                    "category": s.category,
                    "condition": s.condition,
                    "turn_count": s.turn_count,
                    "status": s.status,
                    "priority": s.priority,
                }
                for s in samples
            ],
        }

    def create_pilot_batch(
        self,
        negotiations: List[Dict[str, Any]],
        n_annotators: int = 2
    ) -> Dict[str, Any]:
        """
        Create a study batch with full overlap (all annotators see all items).

        50 negotiations for inter-annotator reliability (Cohen's Kappa).
        """
        return self.create_annotation_batch(
            negotiations=negotiations,
            batch_size=50,
            n_annotators=n_annotators,
            overlap_percentage=1.0,  # Full overlap for inter-annotator reliability
        )


def get_annotation_sample(
    negotiations: List[Dict[str, Any]],
    random_seed: int = 42
) -> SamplingResult:
    """
    Convenience function to get a stratified annotation sample.

    Returns ~50 negotiations: 20 successful, 15 failed, 15 with privacy leaks.
    """
    sampler = StratifiedSampler(random_seed=random_seed)
    return sampler.get_stratified_sample(
        negotiations,
        n_successful=20,
        n_failed=15,
        n_privacy_leaked=15,
    )
