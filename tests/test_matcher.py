import json
from datetime import date
from pathlib import Path

import pytest

from src.evaluator import evaluate
from src.loader import _parse_date, load_calendar, load_crm
from src.matcher import detect_intra_duplicates, run_matching, score_pair
from src.models import CalendarRecord, CRMRecord

DATA_DIR = Path("data")


@pytest.fixture(scope="module")
def crm() -> list[CRMRecord]:
    return load_crm(DATA_DIR / "crm_events.json")


@pytest.fixture(scope="module")
def cal() -> list[CalendarRecord]:
    return load_calendar(DATA_DIR / "calendar_events.json")


@pytest.fixture(scope="module")
def crm_index(crm: list[CRMRecord]) -> dict[str, CRMRecord]:
    return {r.crm_id: r for r in crm}


@pytest.fixture(scope="module")
def cal_index(cal: list[CalendarRecord]) -> dict[str, CalendarRecord]:
    return {r.event_id: r for r in cal}


def test_malformed_date_normalized() -> None:
    assert _parse_date("03-15/2025") == date(2025, 3, 15)


def test_utc_timestamp_converted_to_est(cal_index: dict[str, CalendarRecord]) -> None:
    a4 = cal_index["CAL-A4"]
    assert a4.start_date == date(2025, 3, 13)
    assert a4.start_time == (14, 0)


def test_truncated_end_time_does_not_crash(cal_index: dict[str, CalendarRecord]) -> None:
    assert cal_index["CAL-A11"].start_date is not None


@pytest.mark.parametrize("crm_id,cal_id", [
    ("CRM-1001", "CAL-A1"),
    ("CRM-1002", "CAL-A2"),
    ("CRM-1006", "CAL-A7"),
    ("CRM-1008", "CAL-A9"),
    ("CRM-1011", "CAL-A12"),
    ("CRM-1014", "CAL-A15"),
    ("CRM-1016", "CAL-A17"),
    ("CRM-1017", "CAL-A20"),
])
def test_labeled_true_match(
    crm_id: str,
    cal_id: str,
    crm_index: dict[str, CRMRecord],
    cal_index: dict[str, CalendarRecord],
) -> None:
    result = score_pair(crm_index[crm_id], cal_index[cal_id])
    assert result.match, f"{crm_id} x {cal_id}: confidence={result.confidence}"


@pytest.mark.parametrize("crm_id,cal_id", [
    ("CRM-1001", "CAL-A8"),
    ("CRM-1004", "CAL-A21"),
    ("CRM-1008", "CAL-A16"),
    ("CRM-1006", "CAL-A3"),
    ("CRM-1009", "CAL-A19"),
])
def test_labeled_false_pair(
    crm_id: str,
    cal_id: str,
    crm_index: dict[str, CRMRecord],
    cal_index: dict[str, CalendarRecord],
) -> None:
    result = score_pair(crm_index[crm_id], cal_index[cal_id])
    assert not result.match, f"{crm_id} x {cal_id}: confidence={result.confidence}"


def test_calendar_duplicate_detected(cal: list[CalendarRecord]) -> None:
    dups = detect_intra_duplicates(cal)
    pairs = {(d.record_a, d.record_b) for d in dups}
    assert ("CAL-A5", "CAL-A6") in pairs


def test_full_evaluation(crm: list[CRMRecord], cal: list[CalendarRecord]) -> None:
    results = run_matching(crm, cal)
    with open(DATA_DIR / "evaluation_labels.json") as f:
        labels = json.load(f)
    metrics = evaluate(results, labels)
    assert metrics.f1 >= 0.85
    assert metrics.precision >= 0.85
    assert metrics.recall >= 0.85
    assert metrics.fp == 0
