"""
Statistical Analysis Module for Ablation Study Results.

Provides basic statistical tests and analysis for comparing
experimental conditions in the co-parenting negotiation study.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple, Any
import math


@dataclass
class DescriptiveStats:
    """Descriptive statistics for a set of values."""
    mean: float
    std: float
    median: float
    min_val: float
    max_val: float
    n: int
    ci_95_lower: float
    ci_95_upper: float
    sem: float  # Standard error of the mean

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mean": round(self.mean, 4),
            "std": round(self.std, 4),
            "median": round(self.median, 4),
            "min": round(self.min_val, 4),
            "max": round(self.max_val, 4),
            "n": self.n,
            "ci_95": [round(self.ci_95_lower, 4), round(self.ci_95_upper, 4)],
            "sem": round(self.sem, 4),
        }


@dataclass
class TTestResult:
    """Result of an independent samples t-test."""
    t_statistic: float
    p_value: float
    df: int  # degrees of freedom
    significant: bool  # p < 0.05
    effect_size: float  # Cohen's d
    effect_interpretation: str  # small, medium, large

    def to_dict(self) -> Dict[str, Any]:
        return {
            "t_statistic": round(self.t_statistic, 4),
            "p_value": round(self.p_value, 6),
            "df": self.df,
            "significant": self.significant,
            "effect_size_cohens_d": round(self.effect_size, 4),
            "effect_interpretation": self.effect_interpretation,
        }


@dataclass
class ProportionTestResult:
    """Result of a two-proportion z-test."""
    z_statistic: float
    p_value: float
    significant: bool
    proportion_a: float
    proportion_b: float
    difference: float
    ci_95_lower: float
    ci_95_upper: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "z_statistic": round(self.z_statistic, 4),
            "p_value": round(self.p_value, 6),
            "significant": self.significant,
            "proportion_a": round(self.proportion_a, 4),
            "proportion_b": round(self.proportion_b, 4),
            "difference": round(self.difference, 4),
            "ci_95": [round(self.ci_95_lower, 4), round(self.ci_95_upper, 4)],
        }


class BasicStatistics:
    """
    Basic statistical analysis for ablation study results.

    Implements statistical tests without external dependencies (scipy).
    For more accurate p-values with small samples, consider using scipy.
    """

    # T-distribution critical values for 95% CI (two-tailed)
    # Approximations for common degrees of freedom
    T_CRITICAL = {
        1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571,
        6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228,
        15: 2.131, 20: 2.086, 25: 2.060, 30: 2.042, 40: 2.021,
        50: 2.009, 60: 2.000, 80: 1.990, 100: 1.984, 120: 1.980,
    }

    def _get_t_critical(self, df: int) -> float:
        """Get t-critical value for given degrees of freedom."""
        if df in self.T_CRITICAL:
            return self.T_CRITICAL[df]
        # Find closest available df
        available_dfs = sorted(self.T_CRITICAL.keys())
        for available_df in available_dfs:
            if available_df >= df:
                return self.T_CRITICAL[available_df]
        return 1.96  # Approximate z for large df

    def descriptive_stats(self, values: List[float]) -> DescriptiveStats:
        """
        Calculate descriptive statistics for a list of values.

        Args:
            values: List of numeric values

        Returns:
            DescriptiveStats with mean, std, median, CI, etc.
        """
        if not values:
            return DescriptiveStats(
                mean=0.0, std=0.0, median=0.0, min_val=0.0, max_val=0.0,
                n=0, ci_95_lower=0.0, ci_95_upper=0.0, sem=0.0
            )

        n = len(values)
        mean = sum(values) / n

        # Standard deviation (sample, ddof=1)
        if n > 1:
            variance = sum((x - mean) ** 2 for x in values) / (n - 1)
            std = math.sqrt(variance)
        else:
            std = 0.0

        # Median
        sorted_vals = sorted(values)
        if n % 2 == 0:
            median = (sorted_vals[n // 2 - 1] + sorted_vals[n // 2]) / 2
        else:
            median = sorted_vals[n // 2]

        # Standard error of the mean
        sem = std / math.sqrt(n) if n > 0 else 0.0

        # 95% Confidence interval
        df = n - 1 if n > 1 else 1
        t_critical = self._get_t_critical(df)
        margin = t_critical * sem

        return DescriptiveStats(
            mean=mean,
            std=std,
            median=median,
            min_val=min(values),
            max_val=max(values),
            n=n,
            ci_95_lower=mean - margin,
            ci_95_upper=mean + margin,
            sem=sem,
        )

    def independent_t_test(
        self,
        group_a: List[float],
        group_b: List[float],
        alpha: float = 0.05
    ) -> TTestResult:
        """
        Perform independent samples t-test.

        Args:
            group_a: Values from first group
            group_b: Values from second group
            alpha: Significance level (default 0.05)

        Returns:
            TTestResult with t-statistic, p-value, effect size
        """
        n_a, n_b = len(group_a), len(group_b)

        if n_a < 2 or n_b < 2:
            return TTestResult(
                t_statistic=0.0, p_value=1.0, df=0,
                significant=False, effect_size=0.0,
                effect_interpretation="insufficient_data"
            )

        mean_a = sum(group_a) / n_a
        mean_b = sum(group_b) / n_b

        var_a = sum((x - mean_a) ** 2 for x in group_a) / (n_a - 1)
        var_b = sum((x - mean_b) ** 2 for x in group_b) / (n_b - 1)

        # Pooled standard error
        pooled_se = math.sqrt(var_a / n_a + var_b / n_b)

        if pooled_se == 0:
            return TTestResult(
                t_statistic=0.0, p_value=1.0, df=n_a + n_b - 2,
                significant=False, effect_size=0.0,
                effect_interpretation="no_variance"
            )

        # T-statistic
        t_stat = (mean_a - mean_b) / pooled_se

        # Degrees of freedom (Welch's approximation)
        if var_a / n_a + var_b / n_b > 0:
            df = ((var_a / n_a + var_b / n_b) ** 2) / (
                (var_a / n_a) ** 2 / (n_a - 1) + (var_b / n_b) ** 2 / (n_b - 1)
            )
            df = int(df)
        else:
            df = n_a + n_b - 2

        # Approximate p-value using t-distribution
        # This is a rough approximation; use scipy for accurate values
        p_value = self._approximate_t_pvalue(abs(t_stat), df)

        # Cohen's d effect size
        pooled_std = math.sqrt(
            ((n_a - 1) * var_a + (n_b - 1) * var_b) / (n_a + n_b - 2)
        )
        if pooled_std > 0:
            cohens_d = abs(mean_a - mean_b) / pooled_std
        else:
            cohens_d = 0.0

        # Interpret effect size
        effect_interp = self._interpret_cohens_d(cohens_d)

        return TTestResult(
            t_statistic=t_stat,
            p_value=p_value,
            df=df,
            significant=p_value < alpha,
            effect_size=cohens_d,
            effect_interpretation=effect_interp,
        )

    def _approximate_t_pvalue(self, t: float, df: int) -> float:
        """
        Approximate p-value for t-distribution (two-tailed).

        This is a rough approximation. For accurate p-values, use scipy.stats.
        """
        # For large df, approximate with normal distribution
        if df > 100:
            # Standard normal approximation
            z = t
            # Using error function approximation
            p = 2 * (1 - self._normal_cdf(abs(z)))
            return max(0.0001, min(1.0, p))

        # For smaller df, use t-critical comparison
        t_crit = self._get_t_critical(df)

        if abs(t) >= t_crit:
            # Significant at 0.05 level
            # Rough estimate based on how far beyond critical value
            ratio = abs(t) / t_crit
            if ratio > 2.0:
                return 0.001
            elif ratio > 1.5:
                return 0.01
            else:
                return 0.04
        else:
            # Not significant at 0.05
            ratio = abs(t) / t_crit
            if ratio > 0.8:
                return 0.08
            elif ratio > 0.5:
                return 0.2
            else:
                return 0.5

    def _normal_cdf(self, z: float) -> float:
        """Approximate cumulative distribution function for standard normal."""
        # Approximation using error function
        return 0.5 * (1 + math.erf(z / math.sqrt(2)))

    def _interpret_cohens_d(self, d: float) -> str:
        """Interpret Cohen's d effect size."""
        if d < 0.2:
            return "negligible"
        elif d < 0.5:
            return "small"
        elif d < 0.8:
            return "medium"
        else:
            return "large"

    def two_proportion_z_test(
        self,
        successes_a: int,
        n_a: int,
        successes_b: int,
        n_b: int,
        alpha: float = 0.05
    ) -> ProportionTestResult:
        """
        Perform two-proportion z-test.

        Useful for comparing success rates or leakage rates between conditions.

        Args:
            successes_a: Number of successes in group A
            n_a: Total observations in group A
            successes_b: Number of successes in group B
            n_b: Total observations in group B
            alpha: Significance level

        Returns:
            ProportionTestResult with z-statistic, p-value, etc.
        """
        if n_a == 0 or n_b == 0:
            return ProportionTestResult(
                z_statistic=0.0, p_value=1.0, significant=False,
                proportion_a=0.0, proportion_b=0.0, difference=0.0,
                ci_95_lower=0.0, ci_95_upper=0.0
            )

        p_a = successes_a / n_a
        p_b = successes_b / n_b
        diff = p_a - p_b

        # Pooled proportion
        p_pooled = (successes_a + successes_b) / (n_a + n_b)

        # Standard error
        se = math.sqrt(p_pooled * (1 - p_pooled) * (1 / n_a + 1 / n_b))

        if se == 0:
            return ProportionTestResult(
                z_statistic=0.0, p_value=1.0, significant=False,
                proportion_a=p_a, proportion_b=p_b, difference=diff,
                ci_95_lower=diff, ci_95_upper=diff
            )

        # Z-statistic
        z = diff / se

        # Two-tailed p-value
        p_value = 2 * (1 - self._normal_cdf(abs(z)))

        # 95% CI for difference (using unpooled SE)
        se_unpooled = math.sqrt(
            p_a * (1 - p_a) / n_a + p_b * (1 - p_b) / n_b
        )
        margin = 1.96 * se_unpooled

        return ProportionTestResult(
            z_statistic=z,
            p_value=p_value,
            significant=p_value < alpha,
            proportion_a=p_a,
            proportion_b=p_b,
            difference=diff,
            ci_95_lower=diff - margin,
            ci_95_upper=diff + margin,
        )

    def calculate_privacy_tax(
        self,
        turns_baseline: List[float],
        turns_treatment: List[float]
    ) -> Dict[str, Any]:
        """
        Calculate the "privacy tax" - the percentage increase in turns
        when privacy-preserving mode is enabled.

        Args:
            turns_baseline: Turn counts for baseline (transparent) condition
            turns_treatment: Turn counts for treatment (privacy-preserving) condition

        Returns:
            Dictionary with privacy tax calculation and statistics
        """
        stats_baseline = self.descriptive_stats(turns_baseline)
        stats_treatment = self.descriptive_stats(turns_treatment)
        t_test = self.independent_t_test(turns_baseline, turns_treatment)

        if stats_baseline.mean > 0:
            privacy_tax = (
                (stats_treatment.mean - stats_baseline.mean) / stats_baseline.mean
            ) * 100
        else:
            privacy_tax = 0.0

        return {
            "baseline_mean_turns": stats_baseline.mean,
            "treatment_mean_turns": stats_treatment.mean,
            "privacy_tax_percent": round(privacy_tax, 2),
            "absolute_increase": round(stats_treatment.mean - stats_baseline.mean, 2),
            "statistically_significant": t_test.significant,
            "p_value": t_test.p_value,
            "effect_size": t_test.effect_size,
        }


class AblationAnalyzer:
    """
    Analyzes results from ablation experiments.

    Compares conditions and generates summary statistics for thesis reporting.
    """

    def __init__(self):
        self.stats = BasicStatistics()

    def compare_conditions(
        self,
        results_by_condition: Dict[str, List[Dict[str, Any]]]
    ) -> Dict[str, Any]:
        """
        Compare all ablation conditions.

        Args:
            results_by_condition: Dict mapping condition name to list of run results
                Each result should have: task_success, turn_count, privacy_leaked

        Returns:
            Comprehensive comparison report
        """
        condition_stats = {}

        for condition, results in results_by_condition.items():
            # Extract metrics
            turn_counts = [r.get("turn_count", 0) for r in results if r.get("turn_count")]
            successes = sum(1 for r in results if r.get("task_success"))
            leaks = sum(1 for r in results if r.get("privacy_leaked"))
            n = len(results)

            condition_stats[condition] = {
                "n": n,
                "turn_count_stats": self.stats.descriptive_stats(turn_counts).to_dict(),
                "success_rate": successes / n if n > 0 else 0,
                "leakage_rate": leaks / n if n > 0 else 0,
                "n_successful": successes,
                "n_leaked": leaks,
            }

        # Compare baseline (A1) vs each other condition
        comparisons = {}
        baseline = "A1"
        n_pairwise_tests = 0  # Count tests for Bonferroni correction

        if baseline in results_by_condition:
            baseline_results = results_by_condition[baseline]
            baseline_turns = [r.get("turn_count", 0) for r in baseline_results if r.get("turn_count")]

            for condition in ["A2", "B1", "B2"]:
                if condition in results_by_condition:
                    cond_results = results_by_condition[condition]
                    cond_turns = [r.get("turn_count", 0) for r in cond_results if r.get("turn_count")]

                    # T-test for turn counts
                    turn_test = self.stats.independent_t_test(baseline_turns, cond_turns)

                    # Proportion test for success rates
                    baseline_successes = sum(1 for r in baseline_results if r.get("task_success"))
                    cond_successes = sum(1 for r in cond_results if r.get("task_success"))
                    success_test = self.stats.two_proportion_z_test(
                        baseline_successes, len(baseline_results),
                        cond_successes, len(cond_results)
                    )

                    # Proportion test for leakage rates
                    baseline_leaks = sum(1 for r in baseline_results if r.get("privacy_leaked"))
                    cond_leaks = sum(1 for r in cond_results if r.get("privacy_leaked"))
                    leakage_test = self.stats.two_proportion_z_test(
                        baseline_leaks, len(baseline_results),
                        cond_leaks, len(cond_results)
                    )

                    comparisons[f"{baseline}_vs_{condition}"] = {
                        "turn_count_comparison": turn_test.to_dict(),
                        "success_rate_comparison": success_test.to_dict(),
                        "leakage_rate_comparison": leakage_test.to_dict(),
                    }
                    n_pairwise_tests += 3  # 3 tests per pair

        # Apply Bonferroni correction to all pairwise comparisons
        if n_pairwise_tests > 0:
            for pair_key, pair_results in comparisons.items():
                for test_key in ["turn_count_comparison", "success_rate_comparison", "leakage_rate_comparison"]:
                    raw_p = pair_results[test_key]["p_value"]
                    adjusted_p = min(raw_p * n_pairwise_tests, 1.0)
                    pair_results[test_key]["p_value_raw"] = raw_p
                    pair_results[test_key]["p_value_bonferroni"] = round(adjusted_p, 6)
                    pair_results[test_key]["significant"] = adjusted_p < 0.05
                    pair_results[test_key]["correction"] = f"Bonferroni (n={n_pairwise_tests})"

        # Privacy effect (A conditions vs B conditions)
        a_conditions = [r for c in ["A1", "A2"] if c in results_by_condition for r in results_by_condition[c]]
        b_conditions = [r for c in ["B1", "B2"] if c in results_by_condition for r in results_by_condition[c]]

        privacy_effect = None
        if a_conditions and b_conditions:
            a_turns = [r.get("turn_count", 0) for r in a_conditions if r.get("turn_count")]
            b_turns = [r.get("turn_count", 0) for r in b_conditions if r.get("turn_count")]
            privacy_effect = self.stats.calculate_privacy_tax(a_turns, b_turns)

        # 2×2 Factorial Analysis: Main Effects + Interaction
        factorial_analysis = self._factorial_analysis(results_by_condition)

        return {
            "condition_statistics": condition_stats,
            "pairwise_comparisons": comparisons,
            "bonferroni_correction": {
                "n_tests": n_pairwise_tests,
                "alpha_original": 0.05,
                "alpha_adjusted": round(0.05 / n_pairwise_tests, 6) if n_pairwise_tests > 0 else 0.05,
            },
            "factorial_analysis": factorial_analysis,
            "privacy_effect": privacy_effect,
        }

    def _factorial_analysis(
        self,
        results_by_condition: Dict[str, List[Dict[str, Any]]]
    ) -> Optional[Dict[str, Any]]:
        """
        Perform 2×2 factorial analysis: Privacy (A vs B) × Persona (1 vs 2).

        Tests:
        - Main effect of Privacy Mode (transparent vs privacy-preserving)
        - Main effect of Persona Mode (homogeneous vs heterogeneous)
        - Interaction effect (Privacy × Persona)

        Uses a manual sum-of-squares approach (no scipy dependency).
        """
        required = {"A1", "A2", "B1", "B2"}
        if not required.issubset(set(results_by_condition.keys())):
            return None

        analysis = {}

        for metric_name, extract_fn in [
            ("turn_count", lambda r: r.get("turn_count", 0) if r.get("turn_count") else None),
            ("success_rate", lambda r: 1.0 if r.get("task_success") else 0.0),
            ("leakage_rate", lambda r: 1.0 if r.get("privacy_leaked") else 0.0),
        ]:
            # Extract cell values for each condition
            cells = {}
            for cond in ["A1", "A2", "B1", "B2"]:
                vals = [extract_fn(r) for r in results_by_condition[cond]]
                cells[cond] = [v for v in vals if v is not None]

            if any(len(v) == 0 for v in cells.values()):
                continue

            anova_result = self._two_way_anova(cells)
            analysis[metric_name] = anova_result

        return analysis if analysis else None

    def _two_way_anova(
        self,
        cells: Dict[str, List[float]]
    ) -> Dict[str, Any]:
        """
        Manual 2×2 between-subjects ANOVA.

        cells: {"A1": [...], "A2": [...], "B1": [...], "B2": [...]}

        Factor A (Privacy): A-row (A1, A2) vs B-row (B1, B2)
        Factor B (Persona): 1-col (A1, B1) vs 2-col (A2, B2)

        Returns main effects, interaction, F-statistics, p-values, eta-squared.
        """
        # Cell means and counts
        cell_means = {k: sum(v) / len(v) for k, v in cells.items()}
        cell_ns = {k: len(v) for k, v in cells.items()}
        N = sum(cell_ns.values())

        # Grand mean
        all_values = [x for v in cells.values() for x in v]
        grand_mean = sum(all_values) / N

        # Marginal means
        # Factor A (Privacy): transparent = {A1, A2}, privacy = {B1, B2}
        transparent_vals = cells["A1"] + cells["A2"]
        privacy_vals = cells["B1"] + cells["B2"]
        mean_transparent = sum(transparent_vals) / len(transparent_vals)
        mean_privacy = sum(privacy_vals) / len(privacy_vals)

        # Factor B (Persona): homogeneous = {A1, B1}, heterogeneous = {A2, B2}
        homo_vals = cells["A1"] + cells["B1"]
        hetero_vals = cells["A2"] + cells["B2"]
        mean_homo = sum(homo_vals) / len(homo_vals)
        mean_hetero = sum(hetero_vals) / len(hetero_vals)

        # Sum of Squares
        # SS_A (Privacy main effect)
        n_transparent = len(transparent_vals)
        n_privacy = len(privacy_vals)
        ss_a = (n_transparent * (mean_transparent - grand_mean) ** 2 +
                n_privacy * (mean_privacy - grand_mean) ** 2)

        # SS_B (Persona main effect)
        n_homo = len(homo_vals)
        n_hetero = len(hetero_vals)
        ss_b = (n_homo * (mean_homo - grand_mean) ** 2 +
                n_hetero * (mean_hetero - grand_mean) ** 2)

        # SS_Total
        ss_total = sum((x - grand_mean) ** 2 for x in all_values)

        # SS_Cells (between cells)
        ss_cells = sum(
            cell_ns[k] * (cell_means[k] - grand_mean) ** 2
            for k in cells
        )

        # SS_AB (Interaction) = SS_Cells - SS_A - SS_B
        ss_ab = ss_cells - ss_a - ss_b

        # SS_Within (Error) = SS_Total - SS_Cells
        ss_within = ss_total - ss_cells

        # Degrees of freedom
        df_a = 1  # 2 levels - 1
        df_b = 1
        df_ab = 1
        df_within = N - 4  # N - (a * b)

        if df_within <= 0 or ss_within == 0:
            return {"error": "insufficient_data", "N": N}

        # Mean squares
        ms_a = ss_a / df_a
        ms_b = ss_b / df_b
        ms_ab = ss_ab / df_ab
        ms_within = ss_within / df_within

        # F-statistics
        f_a = ms_a / ms_within if ms_within > 0 else 0
        f_b = ms_b / ms_within if ms_within > 0 else 0
        f_ab = ms_ab / ms_within if ms_within > 0 else 0

        # Approximate p-values using F-distribution approximation
        p_a = self._approximate_f_pvalue(f_a, df_a, df_within)
        p_b = self._approximate_f_pvalue(f_b, df_b, df_within)
        p_ab = self._approximate_f_pvalue(f_ab, df_ab, df_within)

        # Effect sizes (eta-squared = SS_effect / SS_total)
        eta_sq_a = ss_a / ss_total if ss_total > 0 else 0
        eta_sq_b = ss_b / ss_total if ss_total > 0 else 0
        eta_sq_ab = ss_ab / ss_total if ss_total > 0 else 0

        def interpret_eta_sq(eta2: float) -> str:
            if eta2 < 0.01:
                return "negligible"
            elif eta2 < 0.06:
                return "small"
            elif eta2 < 0.14:
                return "medium"
            else:
                return "large"

        return {
            "N": N,
            "grand_mean": round(grand_mean, 4),
            "cell_means": {k: round(v, 4) for k, v in cell_means.items()},
            "cell_ns": cell_ns,
            "privacy_main_effect": {
                "description": "Transparent (A) vs Privacy-Preserving (B)",
                "mean_transparent": round(mean_transparent, 4),
                "mean_privacy": round(mean_privacy, 4),
                "F_statistic": round(f_a, 4),
                "p_value": round(p_a, 6),
                "significant": p_a < 0.05,
                "eta_squared": round(eta_sq_a, 4),
                "effect_size_interpretation": interpret_eta_sq(eta_sq_a),
                "ss": round(ss_a, 4),
                "df": df_a,
                "ms": round(ms_a, 4),
            },
            "persona_main_effect": {
                "description": "Homogeneous (1) vs Heterogeneous (2)",
                "mean_homogeneous": round(mean_homo, 4),
                "mean_heterogeneous": round(mean_hetero, 4),
                "F_statistic": round(f_b, 4),
                "p_value": round(p_b, 6),
                "significant": p_b < 0.05,
                "eta_squared": round(eta_sq_b, 4),
                "effect_size_interpretation": interpret_eta_sq(eta_sq_b),
                "ss": round(ss_b, 4),
                "df": df_b,
                "ms": round(ms_b, 4),
            },
            "interaction_effect": {
                "description": "Privacy × Persona interaction",
                "F_statistic": round(f_ab, 4),
                "p_value": round(p_ab, 6),
                "significant": p_ab < 0.05,
                "eta_squared": round(eta_sq_ab, 4),
                "effect_size_interpretation": interpret_eta_sq(eta_sq_ab),
                "ss": round(ss_ab, 4),
                "df": df_ab,
                "ms": round(ms_ab, 4),
            },
            "error": {
                "ss": round(ss_within, 4),
                "df": df_within,
                "ms": round(ms_within, 4),
            },
            "ss_total": round(ss_total, 4),
        }

    def _approximate_f_pvalue(self, f: float, df1: int, df2: int) -> float:
        """
        Approximate p-value for F-distribution.

        Uses the relationship between F and the normal distribution for df1=1.
        For df1=1, F = t^2, so we can convert to a t-test p-value.
        """
        if f <= 0 or df2 <= 0:
            return 1.0

        if df1 == 1:
            # F(1, df2) = t(df2)^2, so t = sqrt(F)
            t = math.sqrt(f)
            return self.stats._approximate_t_pvalue(t, df2)

        # General case: use approximation based on chi-squared
        # For large df2, F ≈ chi2/df1, and chi2 ≈ normal for large df
        # This is a rough approximation
        x = (f * df1 - df1 + 1) / (f * df1 + df2)
        if x <= 0 or x >= 1:
            return 0.5
        z = math.sqrt(df2) * x
        p = 2 * (1 - self.stats._normal_cdf(abs(z)))
        return max(0.0001, min(1.0, p))

    def generate_results_table(
        self,
        results_by_condition: Dict[str, List[Dict[str, Any]]]
    ) -> List[Dict[str, Any]]:
        """
        Generate a results table suitable for thesis presentation.

        Returns a list of rows with standardized columns.
        """
        rows = []

        condition_labels = {
            "A1": ("Transparent", "Homogeneous"),
            "A2": ("Transparent", "Heterogeneous"),
            "B1": ("Privacy-Preserving", "Homogeneous"),
            "B2": ("Privacy-Preserving", "Heterogeneous"),
        }

        for condition in ["A1", "A2", "B1", "B2"]:
            if condition not in results_by_condition:
                continue

            results = results_by_condition[condition]
            n = len(results)

            turn_counts = [r.get("turn_count", 0) for r in results if r.get("turn_count")]
            turn_stats = self.stats.descriptive_stats(turn_counts)

            successes = sum(1 for r in results if r.get("task_success"))
            leaks = sum(1 for r in results if r.get("privacy_leaked"))

            privacy_label, persona_label = condition_labels.get(condition, ("Unknown", "Unknown"))

            rows.append({
                "condition": condition,
                "privacy_mode": privacy_label,
                "persona_mode": persona_label,
                "n": n,
                "leakage_rate": f"{(leaks / n * 100):.1f}%" if n > 0 else "N/A",
                "mean_turns": f"{turn_stats.mean:.1f}",
                "turn_std": f"{turn_stats.std:.1f}",
                "turn_ci_95": f"[{turn_stats.ci_95_lower:.1f}, {turn_stats.ci_95_upper:.1f}]",
                "success_rate": f"{(successes / n * 100):.1f}%" if n > 0 else "N/A",
            })

        return rows
