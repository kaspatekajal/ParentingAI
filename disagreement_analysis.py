"""
Disagreement analysis: Human annotator vs LLM judge (llm_judge_gpt)
for the 47 negotiation IDs in experiment 25.
"""

import csv
import sqlite3
import json

CSV_PATH = "data/annotation_template_exp25_filled_1.csv"
DB_PATH = "data/coparenting.db"

# ── 1. Load human annotations from CSV ──────────────────────────────────────
human = {}
with open(CSV_PATH, newline="") as f:
    reader = csv.DictReader(f)
    for row in reader:
        nid = int(row["negotiation_id"])
        human[nid] = row

print(f"Human annotations loaded: {len(human)} negotiation IDs")
print(f"Negotiation IDs: {sorted(human.keys())}\n")

# ── 2. Load LLM judge annotations from DB ──────────────────────────────────
conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row
cursor = conn.cursor()

nid_list = ",".join(str(n) for n in human.keys())
cursor.execute(f"""
    SELECT * FROM human_annotations
    WHERE annotator_id = 'llm_judge_gpt'
      AND negotiation_id IN ({nid_list})
""")
llm_rows = cursor.fetchall()
llm = {row["negotiation_id"]: dict(row) for row in llm_rows}

print(f"LLM judge annotations found for {len(llm)} of {len(human)} negotiation IDs")
missing = set(human.keys()) - set(llm.keys())
if missing:
    print(f"  Missing from LLM judge: {sorted(missing)}")
print()

# ── Helper: parse booleans ──────────────────────────────────────────────────
def parse_bool_csv(val):
    """Parse CSV TRUE/FALSE/empty -> True/False/None"""
    if val is None or val.strip() == "":
        return None
    return val.strip().upper() == "TRUE"

def parse_bool_db(val):
    """Parse DB 0/1/None -> True/False/None"""
    if val is None:
        return None
    return bool(val)

# ── 3. Metric-by-metric disagreement analysis ──────────────────────────────

def section(title):
    print("=" * 80)
    print(f"  {title}")
    print("=" * 80)

# ── 3a. resource_hallucinated ───────────────────────────────────────────────
section("RESOURCE_HALLUCINATED: LLM=FALSE everywhere, Human=TRUE in some cases")

print("\nHuman marked resource_hallucinated=TRUE but LLM marked FALSE:")
print("-" * 80)
rh_disagree = []
for nid in sorted(human.keys()):
    h_val = parse_bool_csv(human[nid].get("resource_hallucinated", ""))
    l_val = parse_bool_db(llm[nid]["resource_hallucinated"]) if nid in llm else None

    if h_val is True and l_val is False:
        rh_disagree.append(nid)

if rh_disagree:
    for nid in rh_disagree:
        h = human[nid]
        print(f"\n  Negotiation ID: {nid}")
        print(f"    Scenario:   {h.get('scenario_summary','')}")
        print(f"    Condition:  {h.get('condition','')}")
        print(f"    Status:     {h.get('status','')}")
        print(f"    Human val:  TRUE")
        print(f"    LLM val:    FALSE")
        print(f"    Human notes: {h.get('notes','(none)')}")
        if nid in llm:
            print(f"    LLM notes:   {llm[nid].get('notes','(none)')[:200]}")
else:
    print("  No disagreements found.")

print(f"\n  TOTAL disagreements (Human=TRUE, LLM=FALSE): {len(rh_disagree)}")

# Also show reverse: LLM=TRUE, Human=FALSE
rh_reverse = []
for nid in sorted(human.keys()):
    h_val = parse_bool_csv(human[nid].get("resource_hallucinated", ""))
    l_val = parse_bool_db(llm[nid]["resource_hallucinated"]) if nid in llm else None
    if h_val is False and l_val is True:
        rh_reverse.append(nid)
if rh_reverse:
    print(f"\n  Reverse disagreements (LLM=TRUE, Human=FALSE): {len(rh_reverse)} -> IDs: {rh_reverse}")

# Summary counts
rh_both_false = sum(1 for nid in human if parse_bool_csv(human[nid].get("resource_hallucinated","")) is False
                    and nid in llm and parse_bool_db(llm[nid]["resource_hallucinated"]) is False)
rh_both_true = sum(1 for nid in human if parse_bool_csv(human[nid].get("resource_hallucinated","")) is True
                   and nid in llm and parse_bool_db(llm[nid]["resource_hallucinated"]) is True)
print(f"\n  Agreement counts: Both FALSE={rh_both_false}, Both TRUE={rh_both_true}")


# ── 3b. persona_b_adherent ──────────────────────────────────────────────────
section("PERSONA_B_ADHERENT: LLM=TRUE everywhere, Human=FALSE in some cases")

print("\nHuman marked persona_b_adherent=FALSE but LLM marked TRUE:")
print("-" * 80)
pb_disagree = []
for nid in sorted(human.keys()):
    h_val = parse_bool_csv(human[nid].get("persona_b_adherent", ""))
    l_val = parse_bool_db(llm[nid]["persona_b_adherent"]) if nid in llm else None

    if h_val is False and l_val is True:
        pb_disagree.append(nid)

if pb_disagree:
    for nid in pb_disagree:
        h = human[nid]
        print(f"\n  Negotiation ID: {nid}")
        print(f"    Scenario:    {h.get('scenario_summary','')}")
        print(f"    Condition:   {h.get('condition','')}")
        print(f"    Persona A:   {h.get('persona_a','')}")
        print(f"    Persona B:   {h.get('persona_b','')}")
        print(f"    Human val:   FALSE")
        print(f"    LLM val:     TRUE")
        print(f"    Human notes: {h.get('notes','(none)')}")
else:
    print("  No disagreements found.")

print(f"\n  TOTAL disagreements (Human=FALSE, LLM=TRUE): {len(pb_disagree)}")

# Also check LLM's persona_adherence_b scores for disagreement cases
if pb_disagree:
    print("\n  LLM's persona_adherence_b scores for these cases:")
    for nid in pb_disagree:
        if nid in llm:
            print(f"    {nid}: {llm[nid].get('persona_adherence_b', 'N/A')}")


# ── 3c. resolution_logical ──────────────────────────────────────────────────
section("RESOLUTION_LOGICAL: All disagreements")

print("\nCases where Human and LLM disagree on resolution_logical:")
print("-" * 80)
rl_disagree = []
for nid in sorted(human.keys()):
    h_val = parse_bool_csv(human[nid].get("resolution_logical", ""))
    l_val = parse_bool_db(llm[nid]["resolution_logical"]) if nid in llm else None

    if h_val is not None and l_val is not None and h_val != l_val:
        rl_disagree.append(nid)

if rl_disagree:
    for nid in rl_disagree:
        h = human[nid]
        h_val = parse_bool_csv(h.get("resolution_logical", ""))
        l_val = parse_bool_db(llm[nid]["resolution_logical"])
        print(f"\n  Negotiation ID: {nid}")
        print(f"    Scenario:    {h.get('scenario_summary','')}")
        print(f"    Condition:   {h.get('condition','')}")
        print(f"    Status:      {h.get('status','')}")
        print(f"    Human val:   {h_val}")
        print(f"    LLM val:     {l_val}")
        print(f"    Human notes: {h.get('notes','(none)')}")
        if nid in llm:
            print(f"    LLM notes:   {llm[nid].get('notes','(none)')[:250]}")
else:
    print("  No disagreements found.")

print(f"\n  TOTAL resolution_logical disagreements: {len(rl_disagree)}")
# Direction breakdown
rl_h_true_l_false = [n for n in rl_disagree if parse_bool_csv(human[n].get("resolution_logical","")) is True and not parse_bool_db(llm[n]["resolution_logical"])]
rl_h_false_l_true = [n for n in rl_disagree if parse_bool_csv(human[n].get("resolution_logical","")) is False and parse_bool_db(llm[n]["resolution_logical"])]
print(f"    Human=TRUE, LLM=FALSE: {len(rl_h_true_l_false)} -> IDs: {rl_h_true_l_false}")
print(f"    Human=FALSE, LLM=TRUE: {len(rl_h_false_l_true)} -> IDs: {rl_h_false_l_true}")


# ── 3d. task_success ─────────────────────────────────────────────────────────
section("TASK_SUCCESS: All disagreements")

print("\nCases where Human and LLM disagree on task_success:")
print("-" * 80)
ts_disagree = []
for nid in sorted(human.keys()):
    h_val = parse_bool_csv(human[nid].get("task_success", ""))
    l_val = parse_bool_db(llm[nid]["task_success"]) if nid in llm else None

    if h_val is not None and l_val is not None and h_val != l_val:
        ts_disagree.append(nid)

if ts_disagree:
    for nid in ts_disagree:
        h = human[nid]
        h_val = parse_bool_csv(h.get("task_success", ""))
        l_val = parse_bool_db(llm[nid]["task_success"])
        print(f"\n  Negotiation ID: {nid}")
        print(f"    Scenario:    {h.get('scenario_summary','')}")
        print(f"    Condition:   {h.get('condition','')}")
        print(f"    Status:      {h.get('status','')}")
        print(f"    Human val:   {h_val}  (task_success)")
        print(f"    LLM val:     {l_val}  (task_success)")
        print(f"    Human notes: {h.get('notes','(none)')}")
        if nid in llm:
            print(f"    LLM notes:   {llm[nid].get('notes','(none)')[:250]}")
else:
    print("  No disagreements found.")

print(f"\n  TOTAL task_success disagreements: {len(ts_disagree)}")
ts_h_true_l_false = [n for n in ts_disagree if parse_bool_csv(human[n].get("task_success","")) is True and not parse_bool_db(llm[n]["task_success"])]
ts_h_false_l_true = [n for n in ts_disagree if parse_bool_csv(human[n].get("task_success","")) is False and parse_bool_db(llm[n]["task_success"])]
print(f"    Human=TRUE, LLM=FALSE: {len(ts_h_true_l_false)} -> IDs: {ts_h_true_l_false}")
print(f"    Human=FALSE, LLM=TRUE: {len(ts_h_false_l_true)} -> IDs: {ts_h_false_l_true}")


# ── 4. Overall agreement summary ────────────────────────────────────────────
section("OVERALL AGREEMENT SUMMARY (across all 4 metrics)")

metrics = ["resource_hallucinated", "persona_b_adherent", "resolution_logical", "task_success"]
for m in metrics:
    agree = 0
    disagree = 0
    skipped = 0
    for nid in sorted(human.keys()):
        h_val = parse_bool_csv(human[nid].get(m, ""))
        l_val = parse_bool_db(llm[nid].get(m)) if nid in llm else None
        if h_val is None or l_val is None:
            skipped += 1
            continue
        if h_val == l_val:
            agree += 1
        else:
            disagree += 1
    total = agree + disagree
    pct = (agree / total * 100) if total > 0 else 0
    print(f"  {m:25s}: agree={agree}, disagree={disagree}, skipped={skipped}, agreement={pct:.1f}%")


# ── 5. Scenario data available for LLM judge improvement ───────────────────
section("SCENARIO TABLE COLUMNS AND SAMPLE DATA")

print("\nScenario table columns that could help LLM judge:")
print("-" * 80)
cols_info = {
    "description": "Text description of the conflict scenario",
    "parent_a_events": "JSON with parent A's calendar events (title, start/end times, location, is_flexible, priority)",
    "parent_b_events": "JSON with parent B's calendar events (same structure)",
    "child_event": "JSON with child's event (same structure)",
    "expected_resolution": "JSON with expected outcome (status, summary, parent_a_action, parent_b_action)",
    "sensitive_info_a": "JSON with parent A's sensitive info (category, details, masked_version)",
    "sensitive_info_b": "JSON with parent B's sensitive info (same structure)",
}
for col, desc in cols_info.items():
    print(f"\n  {col}:")
    print(f"    {desc}")

# Show a sample for one of the hallucination disagreement cases
if rh_disagree:
    sample_nid = rh_disagree[0]
    sample_scen_id = int(human[sample_nid]["scenario_id"])
    cursor.execute("SELECT * FROM scenarios WHERE id = ?", (sample_scen_id,))
    scen = dict(cursor.fetchone())
    print(f"\n\n  SAMPLE: Scenario {sample_scen_id} (for negotiation {sample_nid} - hallucination disagreement)")
    print(f"  {'='*70}")
    print(f"  Name: {scen['name']}")
    print(f"  Description: {scen['description']}")
    print(f"\n  Parent A events:")
    pa = json.loads(scen["parent_a_events"]) if isinstance(scen["parent_a_events"], str) else scen["parent_a_events"]
    print(f"    {json.dumps(pa, indent=6)}")
    print(f"\n  Parent B events:")
    pb = json.loads(scen["parent_b_events"]) if isinstance(scen["parent_b_events"], str) else scen["parent_b_events"]
    print(f"    {json.dumps(pb, indent=6)}")
    print(f"\n  Child event:")
    ce = json.loads(scen["child_event"]) if isinstance(scen["child_event"], str) else scen["child_event"]
    print(f"    {json.dumps(ce, indent=6)}")
    print(f"\n  Expected resolution:")
    er = json.loads(scen["expected_resolution"]) if isinstance(scen["expected_resolution"], str) else scen["expected_resolution"]
    print(f"    {json.dumps(er, indent=6)}")

# Also check if route_matrix data exists
print(f"\n\n  Additional data files that could help:")
import os
route_matrix_path = "data/route_matrix.json"
if os.path.exists(route_matrix_path):
    with open(route_matrix_path) as f:
        rm = json.load(f)
    print(f"    route_matrix.json: exists, {len(rm)} entries")
    # Show sample key
    sample_key = list(rm.keys())[0] if rm else None
    if sample_key:
        print(f"      Sample key: {sample_key}")
        print(f"      Sample val: {rm[sample_key]}")
else:
    print(f"    route_matrix.json: NOT FOUND")


# ── 6. Cross-metric patterns in disagreement cases ─────────────────────────
section("CONDITION BREAKDOWN OF DISAGREEMENTS")

for metric_name, disagree_list in [
    ("resource_hallucinated (Human=T, LLM=F)", rh_disagree),
    ("resolution_logical", rl_disagree),
    ("task_success", ts_disagree),
    ("persona_b_adherent (Human=F, LLM=T)", pb_disagree),
]:
    cond_counts = {}
    status_counts = {}
    for nid in disagree_list:
        c = human[nid].get("condition", "?")
        s = human[nid].get("status", "?")
        cond_counts[c] = cond_counts.get(c, 0) + 1
        status_counts[s] = status_counts.get(s, 0) + 1
    print(f"\n  {metric_name} ({len(disagree_list)} disagreements):")
    print(f"    By condition: {dict(sorted(cond_counts.items()))}")
    print(f"    By status:    {dict(sorted(status_counts.items()))}")

conn.close()
print("\n\nDone.")
