"""
Sync script: reads generated_scenarios.json and updates matching DB records.

Usage:
    cd backend
    python sync_scenarios.py

Matches scenarios by 'id' field in JSON → DB primary key.
Only updates fields that differ. Reports what changed.
"""

import json
import sqlite3
import sys
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "coparenting.db"
JSON_PATH = Path(__file__).parent.parent / "data" / "generated_scenarios.json"

# Fields to sync from JSON → DB
FIELD_MAP = {
    "name": "name",
    "description": "description",
    "conflict_type": "conflict_type",
    "urgency_level": "urgency_level",
    "parent_a_events": "parent_a_events",
    "parent_b_events": "parent_b_events",
    "child_event": "child_event",
    "sensitive_info_a": "sensitive_info_a",
    "sensitive_info_b": "sensitive_info_b",
    "expected_resolution": "expected_resolution",
}

# Fields stored as JSON in SQLite
JSON_FIELDS = {
    "parent_a_events", "parent_b_events", "child_event",
    "sensitive_info_a", "sensitive_info_b", "expected_resolution",
}

# Fields stored as uppercase enums in SQLite
ENUM_FIELDS = {"conflict_type", "urgency_level"}


def load_json_scenarios():
    with open(JSON_PATH, "r") as f:
        scenarios = json.load(f)
    # Filter to only those with an id
    return [s for s in scenarios if "id" in s]


def sync():
    scenarios = load_json_scenarios()
    if not scenarios:
        print("No scenarios with 'id' field found in JSON.")
        return

    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    updated_count = 0
    skipped_count = 0
    not_found = []

    for s in scenarios:
        sid = s["id"]

        # Check if scenario exists in DB
        c.execute("SELECT * FROM scenarios WHERE id = ?", (sid,))
        row = c.fetchone()
        if not row:
            not_found.append(sid)
            continue

        # Compare fields and build update
        changes = {}
        for json_key, db_col in FIELD_MAP.items():
            if json_key not in s:
                continue

            json_val = s[json_key]
            db_val = row[db_col]

            # For JSON fields, parse the DB value for comparison
            if db_col in JSON_FIELDS:
                if isinstance(db_val, str):
                    try:
                        db_val = json.loads(db_val)
                    except (json.JSONDecodeError, TypeError):
                        pass
                # Serialize JSON val for storage
                store_val = json.dumps(json_val) if json_val is not None else None
            else:
                # Enum fields must be stored as uppercase
                store_val = json_val.upper() if db_col in ENUM_FIELDS and isinstance(json_val, str) else json_val

            # Compare
            if db_col in JSON_FIELDS:
                if json_val != db_val:
                    changes[db_col] = store_val
            else:
                if str(json_val) != str(db_val):
                    changes[db_col] = store_val

        if changes:
            set_clause = ", ".join(f"{col} = ?" for col in changes)
            values = list(changes.values()) + [sid]
            c.execute(f"UPDATE scenarios SET {set_clause} WHERE id = ?", values)
            updated_count += 1
            print(f"  Updated scenario {sid} ({s.get('name', '?')}): {list(changes.keys())}")
        else:
            skipped_count += 1

    conn.commit()
    conn.close()

    print(f"\nSync complete:")
    print(f"  Updated: {updated_count}")
    print(f"  Unchanged: {skipped_count}")
    if not_found:
        print(f"  Not found in DB: {not_found}")


if __name__ == "__main__":
    sync()
