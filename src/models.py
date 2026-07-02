from dataclasses import dataclass
from datetime import date

from pydantic import BaseModel


@dataclass(frozen=True)
class CRMRecord:
    crm_id: str
    subject: str
    client_name: str | None
    client_company: str | None
    relationship_owner: str
    meeting_date: date | None
    meeting_time: tuple[int, int] | None
    meeting_type: str
    location: str | None
    status: str


@dataclass(frozen=True)
class CalendarRecord:
    event_id: str
    title: str
    organizer: str
    attendees: tuple[str, ...]
    start_date: date | None
    start_time: tuple[int, int] | None
    location: str | None
    is_recurring: bool
    status: str


class Signals(BaseModel):
    date: float
    organizer: float
    time: float
    client: float
    title: float
    location: float


class MatchResult(BaseModel):
    crm_id: str
    calendar_id: str
    confidence: float
    match: bool
    signals: Signals


class DuplicatePair(BaseModel):
    record_a: str
    record_b: str
    score: float
    is_duplicate: bool = True


@dataclass
class PairResult:
    crm_id: str
    calendar_id: str
    expected: bool
    predicted: bool
    confidence: float
    status: str


@dataclass
class EvalMetrics:
    precision: float
    recall: float
    f1: float
    tp: int
    fp: int
    fn: int
    tn: int
    labeled_pairs: int
    per_pair: list[PairResult]
