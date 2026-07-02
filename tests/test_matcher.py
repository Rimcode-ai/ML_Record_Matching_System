import json
from datetime import date
from pathlib import Path

import pytest

from src.loader import load_calendar, load_crm, parse_date
from src.matcher import detect_intra_duplicates, get_matches, run_matching, score_pair
from src.evaluator import evaluate

DATA_DIR = Path("data")


@pytest.fixture(scope="module")
def crm():
    return load_crm(DATA_DIR / "crm_events.json")


@pytest.fixture(scope="module")
def cal():
    return load_calendar(DATA_DIR / "calendar_events.json")


@pytest.fixture(scope="module")
def crm_map(crm):
    return {r["crm_id"]: r for r in crm}


@pytest.fixture(scope="module")
def cal_map(cal):
    return {r["event_id"]: r for r in cal}


# ---- loader ----

def test_malformed_date_normalized():
    assert parse_date("03-15/2025") == date(2025, 3, 15)


def test_utc_timestamp_converted_to_est(cal_map):
    # CAL-A4 has a Z-suffix; 19:00 UTC = 14:00 EST
    a4 = cal_map["CAL-A4"]
    assert a4["_date"] == date(2025, 3, 13)
    assert a4["_time"] == (14, 0)


def test_truncated_end_time_does_not_crash(cal_map):
    # CAL-A11 has end_time "2025-03-14T20:00" - start_time parses fine
    a11 = cal_map["CAL-A11"]
    assert a11["_date"] is not None


# ---- labeled true matches ----

@pytest.mark.parametrize("crm_id, cal_id", [
    ("CRM-1001", "CAL-A1"),
    ("CRM-1002", "CAL-A2"),
    ("CRM-1006", "CAL-A7"),
    ("CRM-1008", "CAL-A9"),
    ("CRM-1011", "CAL-A12"),
    ("CRM-1014", "CAL-A15"),
    ("CRM-1016", "CAL-A17"),
    ("CRM-1017", "CAL-A20"),
])
def test_labeled_true_match(crm_id, cal_id, crm_map, cal_map):
    result = score_pair(crm_map[crm_id], cal_map[cal_id])
    assert result["match"], (
        f"Expected match for {crm_id} x {cal_id}, got confidence={result['confidence']}"
    )


# ---- labeled false pairs ----

@pytest.mark.parametrize("crm_id, cal_id", [
    ("CRM-1001", "CAL-A8"),
    ("CRM-1004", "CAL-A21"),
    ("CRM-1008", "CAL-A16"),
    ("CRM-1006", "CAL-A3"),
    ("CRM-1009", "CAL-A19"),
])
def test_labeled_false_pair(crm_id, cal_id, crm_map, cal_map):
    result = score_pair(crm_map[crm_id], cal_map[cal_id])
    assert not result["match"], (
        f"Expected no match for {crm_id} x {cal_id}, got confidence={result['confidence']}"
    )


# ---- intra-source duplicate detection ----

def test_calendar_duplicate_detected(cal):
    dups = detect_intra_duplicates(cal)
    pairs = {(d["record_a"], d["record_b"]) for d in dups}
    assert ("CAL-A5", "CAL-A6") in pairs


# ---- end-to-end evaluation ----

def test_full_evaluation_against_labels(crm, cal):
    results = run_matching(crm, cal)
    with open(DATA_DIR / "evaluation_labels.json") as f:
        labels = json.load(f)
    metrics = evaluate(results, labels)
    assert metrics["f1"] >= 0.85
    assert metrics["precision"] >= 0.85
    assert metrics["recall"] >= 0.85
    assert metrics["fp"] == 0, f"Unexpected false positives: {metrics['fp']}"
