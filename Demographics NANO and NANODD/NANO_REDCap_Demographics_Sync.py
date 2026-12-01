#!/usr/bin/env python3
"""Backfill CSBS birth details from Survey Consent (4218) to Lab Consent (5484).

Use Python 3.10+ on an institution-approved host. Configure
NANO_SURVEY_REDCAP_TOKEN and NANO_LAB_REDCAP_TOKEN through the host's
secret manager. Interactive runs can enter the tokens at hidden prompts.

Run this script with no flags for a dry run. Use --apply to write and verify
the missing fields. Use --record to limit a run to a single merged record ID.
For scheduled use, run --apply in one scheduler job with overlapping runs
disabled. Review any conflicts reported by the job in REDCap.
"""

import argparse
import getpass
import json
import os
import re
import sys
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener


API_URL = "https://redcap.research.sc.edu/api/"
CONSENT = "consent_arm_1"
BIRTH_FIELDS = ("demo_dob", "demo_duedate", "demo_gaweeks", "demo_gadays")
DATE_FIELDS = {"demo_dob", "demo_duedate"}


class SyncError(RuntimeError):
    pass


class BlockRedirects(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


class RedcapProject:
    def __init__(self, pid, token):
        self.pid = pid
        self._token = token
        self._opener = build_opener(BlockRedirects())

    def request(self, content, **params):
        fields = {"token": self._token, "content": content, "format": "json",
                  "returnFormat": "json", **params}
        encoded = []
        for key, value in fields.items():
            if isinstance(value, (tuple, list)):
                encoded.extend((f"{key}[{i}]", v) for i, v in enumerate(value))
            else:
                encoded.append((key, value))
        request = Request(API_URL, data=urlencode(encoded).encode(),
                          headers={"Content-Type": "application/x-www-form-urlencoded",
                                   "Accept": "application/json"}, method="POST")
        try:
            with self._opener.open(request, timeout=45) as response:
                result = json.load(response)
        except HTTPError as err:
            raise SyncError(f"PID {self.pid} rejected the {content} request (HTTP {err.code}).") from None
        except (URLError, TimeoutError, ValueError) as err:
            raise SyncError(f"PID {self.pid} failed the {content} request ({type(err).__name__}).") from None
        if isinstance(result, dict) and "error" in result:
            raise SyncError(f"PID {self.pid} reported an API error for {content}.")
        return result

    def confirm_identity(self):
        result = self.request("project")
        if str(result.get("project_id")) != str(self.pid) or not result.get("is_longitudinal"):
            raise SyncError(f"Project identity or longitudinal setup differs for PID {self.pid}.")

    def records(self, fields, *, ids=(), events=()):
        return self.request("record", type="flat", fields=fields, records=ids, events=events,
                            rawOrLabel="raw", rawOrLabelHeaders="raw",
                            exportDataAccessGroups="false", exportSurveyFields="false")


def consent_by_id(rows, id_field):
    records = {}
    for row in rows:
        if row.get("redcap_event_name") != CONSENT or row.get("redcap_repeat_instance"):
            raise SyncError("An API response contained an unexpected Consent event or repeat.")
        identifier = row[id_field]
        if identifier in records:
            raise SyncError("Multiple Consent rows matched the same project record.")
        records[identifier] = row
    return records


def canonical(field, value):
    value = (value or "").strip()
    if not value:
        return ""
    if field in DATE_FIELDS:
        return date.fromisoformat(value).isoformat()
    number = Decimal(value)
    if not number.is_finite() or number < 0:
        raise ValueError("Invalid gestational age.")
    if field == "demo_gadays" and (number > 6 or number != number.to_integral_value()):
        raise ValueError("Invalid day component of gestational age.")
    if field == "demo_gaweeks" and number > 45:
        raise ValueError("Invalid week component of gestational age.")
    return format(number.normalize(), "f")


def row_updates(record_id, source, destination):
    # Compare the secondary study identifiers when both projects have them.
    src_study_id = (source.get("demo_id2") or "").strip()
    lab_study_id = (destination.get("demo_id") or "").strip()
    if src_study_id and lab_study_id and src_study_id.casefold() != lab_study_id.casefold():
        return "study_id_conflicts", {}
    try:
        src = {field: canonical(field, source[field]) for field in BIRTH_FIELDS}
        lab = {field: canonical(field, destination.get(field)) for field in BIRTH_FIELDS}
    except (InvalidOperation, ValueError):
        return "invalid_birth_details", {}
    if not src["demo_dob"]:
        return "source_birth_date_missing", {}
    if src["demo_gadays"] and not src["demo_gaweeks"]:
        return "invalid_birth_details", {}
    if any(src[field] and lab[field] and src[field] != lab[field] for field in BIRTH_FIELDS):
        return "existing_birth_detail_conflicts", {}
    updates = {field: src[field] for field in BIRTH_FIELDS if src[field] and not lab[field]}
    if not updates:
        return "records_already_current", {}
    return "records_with_missing_values", {
        "record_id": record_id, "redcap_event_name": CONSENT, **updates,
    }


def sync(lab, survey, *, apply=False, record_id=None):
    lab.confirm_identity()
    survey.confirm_identity()
    source_ids = [record_id] if record_id else []
    sources = consent_by_id(survey.records(
        ("demo_id", "demo_id2", *BIRTH_FIELDS), ids=source_ids, events=[CONSENT]
    ), "demo_id")
    merged_ids = sorted(r for r in sources if re.fullmatch(r"\d+", r))
    if record_id and not merged_ids:
        raise SyncError("The requested record has no Survey Consent row.")
    if not merged_ids:
        raise SyncError("No merged records were found in the Survey Consent event.")
    # Read Lab IDs across events because a Lab record can exist before its
    # Consent form contains any data.
    existing = {r["record_id"] for r in lab.records(("record_id",), ids=merged_ids)}
    matched_ids = sorted(existing.intersection(merged_ids))
    if record_id and record_id not in existing:
        raise SyncError("The requested ID does not exist in the Lab project.")
    tally = Counter(matching_records=len(matched_ids))
    if not matched_ids:
        return {"mode": "apply" if apply else "dry run", **tally}
    destinations = consent_by_id(lab.records(
        ("record_id", "demo_id", *BIRTH_FIELDS), ids=matched_ids, events=[CONSENT]
    ), "record_id")
    updates = []
    for rec in matched_ids:
        category, patch = row_updates(rec, sources[rec], destinations.get(rec, {}))
        tally[category] += 1
        if patch:
            updates.append(patch)

    if apply and updates:
        result = lab.request("record", type="flat", data=json.dumps(updates),
                             overwriteBehavior="normal", returnContent="count",
                             forceAutoNumber="false")
        checked = consent_by_id(lab.records(
            ("record_id", *BIRTH_FIELDS),
            ids=[r["record_id"] for r in updates], events=[CONSENT],
        ), "record_id")
        tally["records_verified"] = sum(
            patch["record_id"] in checked and all(
                canonical(field, checked[patch["record_id"]][field]) == patch[field]
                for field in BIRTH_FIELDS if field in patch
            ) for patch in updates
        )
        if result.get("count") != len(updates) or tally["records_verified"] != len(updates):
            raise SyncError("The write and readback counts differ. Review the Lab import log.")
    return {"mode": "apply" if apply else "dry run", **tally}


def read_token(var_name):
    value = os.environ.get(var_name)
    if not value and sys.stdin.isatty():
        value = getpass.getpass(f"{var_name}: ")
    if not value or not re.fullmatch(r"[a-fA-F0-9]{32}", value):
        raise SyncError(f"Provide the correct REDCap token as {var_name}.")
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="Write and verify missing values.")
    parser.add_argument("--record", metavar="ID", help="Limit the run to one merged numeric record ID.")
    args = parser.parse_args()
    if args.record is not None and not re.fullmatch(r"\d+", args.record):
        parser.error("--record must be a merged numeric record ID.")
    try:
        survey = RedcapProject(4218, read_token("NANO_SURVEY_REDCAP_TOKEN"))
        lab = RedcapProject(5484, read_token("NANO_LAB_REDCAP_TOKEN"))
        stats = sync(lab, survey, apply=args.apply, record_id=args.record)
    except SyncError as exc:
        print(exc, file=sys.stderr)
        return 1
    print(json.dumps(stats, indent=2, sort_keys=True))
    return 2 if any(stats.get(key) for key in (
        "study_id_conflicts", "existing_birth_detail_conflicts", "invalid_birth_details"
    )) else 0


if __name__ == "__main__":
    sys.exit(main())
