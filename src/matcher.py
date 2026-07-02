import math
from itertools import product

from src.features import (
    client_attendee_match,
    location_match,
    organizer_match,
    time_proximity,
    title_overlap,
)
from src.models import CalendarRecord, CRMRecord, DuplicatePair, MatchResult, Signals

MATCH_THRESHOLD = 0.70

_W_DATE     = 0.35
_W_ORG      = 0.22
_W_TIME     = 0.18
_W_CLIENT   = 0.15
_W_TITLE    = 0.07
_W_LOCATION = 0.03


def score_pair(crm: CRMRecord, cal: CalendarRecord) -> MatchResult:
    date_score = (
        1.0
        if (crm.meeting_date and cal.start_date and crm.meeting_date == cal.start_date)
        else 0.0
    )
    time_score   = time_proximity(crm, cal) if date_score else 0.0
    org_score    = organizer_match(crm, cal)
    client_score = client_attendee_match(crm, cal)
    title_score  = title_overlap(crm, cal)
    loc_score    = location_match(crm, cal)

    confidence = (
        _W_DATE     * date_score
        + _W_ORG      * org_score
        + _W_TIME     * time_score
        + _W_CLIENT   * client_score
        + _W_TITLE    * title_score
        + _W_LOCATION * loc_score
    )

    return MatchResult(
        crm_id=crm.crm_id,
        calendar_id=cal.event_id,
        confidence=round(confidence, 4),
        match=confidence >= MATCH_THRESHOLD,
        signals=Signals(
            date=round(date_score, 3),
            organizer=round(org_score, 3),
            time=round(time_score, 3),
            client=round(client_score, 3),
            title=round(title_score, 3),
            location=round(loc_score, 3),
        ),
    )


def run_matching(
    crm_records: list[CRMRecord], cal_records: list[CalendarRecord]
) -> list[MatchResult]:
    return [score_pair(c, e) for c, e in product(crm_records, cal_records)]


def get_matches(results: list[MatchResult]) -> list[MatchResult]:
    return [r for r in results if r.match]


def detect_intra_duplicates(
    cal_records: list[CalendarRecord], threshold: float = 0.68
) -> list[DuplicatePair]:
    duplicates: list[DuplicatePair] = []
    for i, a in enumerate(cal_records):
        for b in cal_records[i + 1 :]:
            if not a.start_date or a.start_date != b.start_date:
                continue

            if a.start_time and b.start_time:
                diff = abs(
                    a.start_time[0] * 60 + a.start_time[1]
                    - (b.start_time[0] * 60 + b.start_time[1])
                )
                t_sim = math.exp(-diff / 60.0)
            else:
                t_sim = 0.5

            atts_a = set(a.attendees)
            atts_b = set(b.attendees)
            union = len(atts_a | atts_b)
            att_overlap = len(atts_a & atts_b) / union if union else 0.0
            org_sim = 1.0 if a.organizer == b.organizer else 0.0

            score = 0.4 * t_sim + 0.4 * att_overlap + 0.2 * org_sim
            if score >= threshold:
                duplicates.append(
                    DuplicatePair(
                        record_a=a.event_id,
                        record_b=b.event_id,
                        score=round(score, 4),
                    )
                )
    return duplicates
