"""
NANO Recruitment Milestone Pull
================================
Pulls Total, Racial Minority, and Hispanic Ethnicity recruitment
actuals from REDCap for the NANO Study Surveys (PID 4218).

Usage:
    python3 nano_recruitment_pull.py
"""

import os
import csv
import io
import requests
from datetime import datetime
from collections import Counter
from dotenv import load_dotenv

load_dotenv()

# ── Config ──────────────────────────────────────────────────────────
API_URL = os.environ.get("REDCAP_API_URL", "https://redcap.research.sc.edu/api/")
TOKEN = os.environ.get("NANO_API_TOKEN")
EVENT = "consent_arm_1"

# Fields used for each metric
# ┌──────────────────────────────┬──────────────────────────────┬──────────────────────┐
# │ Metric                       │ Field Name                   │ Field Label          │
# ├──────────────────────────────┼──────────────────────────────┼──────────────────────┤
# │ Total Recruitment            │ demo_id                      │ Record ID            │
# │                              │   (form: demographics_       │                      │
# │                              │    complete_this_first)       │                      │
# ├──────────────────────────────┼──────────────────────────────┼──────────────────────┤
# │ Racial Minority Recruitment  │ fif_childrace___1  (checkbox)│ Child Race           │
# │                              │ fif_childrace___2            │  1=AmIndian/AKNative │
# │                              │ fif_childrace___3            │  2=Asian             │
# │                              │ fif_childrace___4            │  3=NatHawaii/Pacific  │
# │                              │ fif_childrace___5            │  4=Black/AfrAmerican │
# │                              │ fif_childrace___6            │  5=White             │
# │                              │   (form: family_information_ │  6=Unknown/Other     │
# │                              │    form)                     │                      │
# ├──────────────────────────────┼──────────────────────────────┼──────────────────────┤
# │ Hispanic Ethnicity           │ fif_childethnicity (radio)   │ Child Ethnicity      │
# │                              │   (form: family_information_ │  1=Hispanic/Latino   │
# │                              │    form)                     │  2=Not Hispanic      │
# │                              │                              │  3=Unknown/Other     │
# └──────────────────────────────┴──────────────────────────────┴──────────────────────┘

RACE_FIELDS = [
    ("fif_childrace___1", "American Indian/Alaska Native"),
    ("fif_childrace___2", "Asian"),
    ("fif_childrace___3", "Native Hawaiian or Other Pacific Islander"),
    ("fif_childrace___4", "Black or African American"),
    ("fif_childrace___5", "White"),
    ("fif_childrace___6", "Unknown/Other"),
]

ETHNICITY_FIELD = "fif_childethnicity"
ETHNICITY_MAP = {"1": "Hispanic/Latino", "2": "Not Hispanic/Latino", "3": "Unknown/Other"}


# ── Helper: export records ──────────────────────────────────────────
def export_records():
    """Pull demographics + family info form data from REDCap."""
    payload = {
        "token": TOKEN,
        "content": "record",
        "format": "csv",
        "returnFormat": "json",
        "forms[0]": "demographics_complete_this_first",
        "forms[1]": "family_information_form",
        "events[0]": EVENT,
        "rawOrLabel": "raw",
        "exportCheckboxLabel": "false",
    }
    resp = requests.post(API_URL, data=payload, timeout=120)
    resp.raise_for_status()
    reader = csv.DictReader(io.StringIO(resp.text))
    # Exclude non-numeric test records (e.g. "TEST RECORD")
    return [row for row in reader if row.get("demo_id", "").strip().isdigit()]


# ── Metric 1: Total Recruitment ─────────────────────────────────────
def total_recruitment(records):
    """Count of all valid records on the Demographics instrument."""
    return len(records)


# ── Metric 2: Racial Minority Recruitment ───────────────────────────
def racial_minority_recruitment(records):
    """
    Logic:
      1. For each record, check the 6 fif_childrace___ checkboxes.
      2. 'Has race data' = at least one checkbox == '1'.
      3. 'White-only'    = ONLY fif_childrace___5 is checked.
      4. Racial Minority = (has race data) − (White-only).
    """
    has_race = 0
    white_only = 0
    race_counts = Counter()       # per-category totals (multi-select)
    combo_counts = Counter()      # combination labels
    missing_ids = []

    for rec in records:
        checks = {label: rec.get(field, "0") == "1" for field, label in RACE_FIELDS}
        any_checked = any(checks.values())

        if not any_checked:
            missing_ids.append(rec["demo_id"])
            continue

        has_race += 1
        for label, checked in checks.items():
            if checked:
                race_counts[label] += 1

        combo = "+".join(lbl for lbl, chk in checks.items() if chk)
        combo_counts[combo] += 1

        if checks["White"] and sum(checks.values()) == 1:
            white_only += 1

    minority = has_race - white_only
    return {
        "has_race": has_race,
        "white_only": white_only,
        "minority": minority,
        "race_missing": len(missing_ids),
        "missing_ids": missing_ids,
        "race_counts": race_counts,
        "combo_counts": combo_counts,
    }


# ── Metric 3: Hispanic Ethnicity Recruitment ────────────────────────
def hispanic_ethnicity_recruitment(records):
    """
    Logic: Count records where fif_childethnicity == '1' (Hispanic/Latino).
    """
    eth_counts = Counter()
    missing = 0
    for rec in records:
        val = rec.get(ETHNICITY_FIELD, "").strip()
        if val in ETHNICITY_MAP:
            eth_counts[ETHNICITY_MAP[val]] += 1
        else:
            missing += 1

    return {
        "hispanic": eth_counts.get("Hispanic/Latino", 0),
        "breakdown": eth_counts,
        "missing": missing,
    }


# ── Main ────────────────────────────────────────────────────────────
def main():
    print(f"NANO Recruitment Pull — {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 62)

    records = export_records()

    # 1) Total
    total = total_recruitment(records)

    # 2) Racial minority
    race = racial_minority_recruitment(records)

    # 3) Hispanic
    eth = hispanic_ethnicity_recruitment(records)

    # ── Summary table ───────────────────────────────────────────────
    print(f"\n{'Recruitment Category':<35} {'Actual (Cumulative)':>20}")
    print("-" * 55)
    print(f"{'Total':<35} {total:>20}")
    print(f"{'Racial Minority':<35} {race['minority']:>20}")
    print(f"{'Hispanic Ethnicity':<35} {eth['hispanic']:>20}")

    # ── Detail: Race ────────────────────────────────────────────────
    print(f"\n--- Racial Minority Method ---")
    print(f"  Records with race data : {race['has_race']}")
    print(f"  White-only             : {race['white_only']}")
    print(f"  Racial Minority        : {race['has_race']} − {race['white_only']} = {race['minority']}")
    print(f"  Race not recorded      : {race['race_missing']}  {race['missing_ids']}")

    print(f"\n  Per-category (multi-select):")
    for label, cnt in race["race_counts"].most_common():
        print(f"    {label:<45} {cnt:>4}")

    print(f"\n  Race combinations:")
    for combo, cnt in race["combo_counts"].most_common():
        print(f"    {combo:<45} {cnt:>4}")

    # ── Detail: Ethnicity ───────────────────────────────────────────
    print(f"\n--- Hispanic Ethnicity Method ---")
    for label, cnt in eth["breakdown"].most_common():
        print(f"  {label:<35} {cnt:>4}")
    print(f"  {'Blank/Missing':<35} {eth['missing']:>4}")


if __name__ == "__main__":
    main()
