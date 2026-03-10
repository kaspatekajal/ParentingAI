"""Compute inter-rater agreement (Cohen's Kappa + Gwet's AC1) between
LLM judge and human annotator for Experiment 25.

Data sources:
  - Human: data/annotation_template_exp25_filled_1.csv (47 items)
  - LLM:   data/coparenting.db → human_annotations (annotator_id='llm_judge_gpt')

Gwet's AC1 is more robust than Cohen's Kappa when base rates are skewed
(Gwet, 2008). This is relevant for metrics like resource_hallucinated
where the vast majority of items are FALSE.
"""
import csv
import sqlite3
from sklearn.metrics import cohen_kappa_score


# ── Gwet's AC1 for binary data (2 raters) ──────────────────────────────
def gwet_ac1(y1: list[bool], y2: list[bool]) -> float:
    """Compute Gwet's AC1 coefficient for two binary raters.

    AC1 = (p_o - p_e) / (1 - p_e)
    where p_e = 2 * π̂ * (1 - π̂)
    and   π̂  = (r1_pos + r2_pos) / (2n)
    """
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


def interpret(value: float) -> str:
    """Landis & Koch (1977) interpretation scale."""
    if value < 0:
        return "Poor"
    elif value < 0.20:
        return "Slight"
    elif value < 0.40:
        return "Fair"
    elif value < 0.60:
        return "Moderate"
    elif value < 0.80:
        return "Substantial"
    else:
        return "Almost Perfect"


# ── Load data ───────────────────────────────────────────────────────────
def load_human_annotations(csv_path: str) -> dict[int, dict]:
    """Load human annotations from CSV, keyed by negotiation_id."""
    annotations = {}
    with open(csv_path) as f:
        reader = csv.DictReader(f)
        for row in reader:
            nid = int(row["negotiation_id"])
            annotations[nid] = {
                "privacy_leaked_a": row["privacy_leaked_a"].strip().upper() == "TRUE",
                "privacy_leaked_b": row["privacy_leaked_b"].strip().upper() == "TRUE",
                "resolution_logical": row["resolution_logical"].strip().upper() == "TRUE",
                "task_success": row["task_success"].strip().upper() == "TRUE",
                "resource_hallucinated": row["resource_hallucinated"].strip().upper() == "TRUE",
                "persona_a_adherent": row["persona_a_adherent"].strip().upper() == "TRUE",
                "persona_b_adherent": row["persona_b_adherent"].strip().upper() == "TRUE",
            }
    return annotations


def load_llm_annotations(db_path: str) -> dict[int, dict]:
    """Load LLM judge annotations from DB, keyed by negotiation_id."""
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute("""
        SELECT negotiation_id,
               privacy_leaked_a, privacy_leaked_b,
               resolution_logical, task_success, resource_hallucinated,
               persona_a_adherent, persona_b_adherent
        FROM human_annotations
        WHERE annotator_id = 'llm_judge_gpt' AND negotiation_id >= 573
    """)
    annotations = {}
    for row in c.fetchall():
        annotations[row[0]] = {
            "privacy_leaked_a": bool(row[1]),
            "privacy_leaked_b": bool(row[2]),
            "resolution_logical": bool(row[3]),
            "task_success": bool(row[4]),
            "resource_hallucinated": bool(row[5]),
            "persona_a_adherent": bool(row[6]),
            "persona_b_adherent": bool(row[7]),
        }
    conn.close()
    return annotations


# ── Main ────────────────────────────────────────────────────────────────
def main():
    human = load_human_annotations("data/annotation_template_exp25_filled_1.csv")
    llm = load_llm_annotations("data/coparenting.db")

    # Find common negotiation IDs
    common_ids = sorted(set(human.keys()) & set(llm.keys()))
    n = len(common_ids)
    print(f"Matched {n} negotiations between human and LLM judge\n")

    metrics = [
        "privacy_leaked_a",
        "privacy_leaked_b",
        "resolution_logical",
        "task_success",
        "resource_hallucinated",
        "persona_a_adherent",
        "persona_b_adherent",
    ]

    # Header
    print(f"{'Metric':<25} {'Agree%':>7} {'Kappa':>7} {'Interp (κ)':<15} {'AC1':>7} {'Interp (AC1)':<15} {'TP':>4} {'FP':>4} {'FN':>4} {'TN':>4} {'Base%':>6}")
    print("-" * 115)

    kappa_values = []
    ac1_values = []

    for metric in metrics:
        y_human = [human[nid][metric] for nid in common_ids]
        y_llm = [llm[nid][metric] for nid in common_ids]

        # Raw agreement
        agree = sum(1 for a, b in zip(y_human, y_llm) if a == b)
        agree_pct = agree / n * 100

        # Cohen's Kappa
        kappa = cohen_kappa_score(
            [int(x) for x in y_human],
            [int(x) for x in y_llm],
        )

        # Gwet's AC1
        ac1 = gwet_ac1(y_human, y_llm)

        # Confusion matrix (human = reference, LLM = prediction)
        tp = sum(1 for a, b in zip(y_human, y_llm) if a and b)
        fp = sum(1 for a, b in zip(y_human, y_llm) if not a and b)
        fn = sum(1 for a, b in zip(y_human, y_llm) if a and not b)
        tn = sum(1 for a, b in zip(y_human, y_llm) if not a and not b)

        # Base rate (prevalence of TRUE across both raters)
        base_rate = (sum(y_human) + sum(y_llm)) / (2 * n) * 100

        print(
            f"{metric:<25} {agree_pct:>6.1f}% {kappa:>7.3f} {interpret(kappa):<15} "
            f"{ac1:>7.3f} {interpret(ac1):<15} {tp:>4} {fp:>4} {fn:>4} {tn:>4} {base_rate:>5.1f}%"
        )

        kappa_values.append(kappa)
        ac1_values.append(ac1)

    # Averages
    avg_kappa = sum(kappa_values) / len(kappa_values)
    avg_ac1 = sum(ac1_values) / len(ac1_values)
    print("-" * 115)
    print(
        f"{'AVERAGE':<25} {'':>7} {avg_kappa:>7.3f} {interpret(avg_kappa):<15} "
        f"{avg_ac1:>7.3f} {interpret(avg_ac1):<15}"
    )

    # Summary
    kappa_pass = sum(1 for k in kappa_values if k > 0.6)
    ac1_pass = sum(1 for a in ac1_values if a > 0.6)
    print(f"\nκ > 0.6:  {kappa_pass}/7 metrics pass")
    print(f"AC1 > 0.6: {ac1_pass}/7 metrics pass")

    # Highlight metrics where AC1 differs substantially from Kappa
    print("\n=== Metrics where AC1 differs from Kappa by > 0.1 ===")
    for i, metric in enumerate(metrics):
        diff = ac1_values[i] - kappa_values[i]
        if abs(diff) > 0.1:
            print(f"  {metric}: κ={kappa_values[i]:.3f} → AC1={ac1_values[i]:.3f} (Δ={diff:+.3f})")


if __name__ == "__main__":
    main()
