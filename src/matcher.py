from itertools import product

from src.features import (
    client_attendee_similarity,
    location_similarity,
    organizer_similarity,
    time_similarity,
    title_similarity,
)

WEIGHTS = {
    "date": 0.35,
    "organizer": 0.22,
    "time": 0.18,
    "client": 0.15,
    "title": 0.07,
    "location": 0.03,
}

MATCH_THRESHOLD = 0.70


def score_pair(crm: dict, cal: dict) -> dict:
    crm_date = crm.get("_date")
    cal_date = cal.get("_date")
    date_score = 1.0 if (crm_date and cal_date and crm_date == cal_date) else 0.0

    # Time only contributes when dates agree - prevents same-time different-day inflation
    t_score = time_similarity(crm.get("_time"), cal.get("_time")) if date_score else 0.0
    org_score = organizer_similarity(crm, cal)
    client_score = client_attendee_similarity(crm, cal)
    title_score = title_similarity(crm, cal)
    loc_score = location_similarity(crm, cal)

    confidence = (
        WEIGHTS["date"] * date_score
        + WEIGHTS["time"] * t_score
        + WEIGHTS["organizer"] * org_score
        + WEIGHTS["client"] * client_score
        + WEIGHTS["title"] * title_score
        + WEIGHTS["location"] * loc_score
    )

    return {
        "crm_id": crm["crm_id"],
        "calendar_id": cal["event_id"],
        "confidence": round(confidence, 4),
        "match": confidence >= MATCH_THRESHOLD,
        "signals": {
            "date": round(date_score, 3),
            "time": round(t_score, 3),
            "organizer": round(org_score, 3),
            "client": round(client_score, 3),
            "title": round(title_score, 3),
            "location": round(loc_score, 3),
        },
    }


def run_matching(crm_records: list, cal_records: list) -> list:
    return [score_pair(c, e) for c, e in product(crm_records, cal_records)]


def get_matches(results: list) -> list:
    return [r for r in results if r["match"]]


def detect_intra_duplicates(cal_records: list, threshold: float = 0.68) -> list:
    duplicates = []
    for i, a in enumerate(cal_records):
        for b in cal_records[i + 1 :]:
            if not a.get("_date") or a["_date"] != b.get("_date"):
                continue

            t_sim = time_similarity(a.get("_time"), b.get("_time"))

            atts_a = set(a.get("attendees") or [])
            atts_b = set(b.get("attendees") or [])
            union = len(atts_a | atts_b)
            att_overlap = len(atts_a & atts_b) / union if union else 0.0

            org_match = 1.0 if a.get("organizer") == b.get("organizer") else 0.0

            score = 0.4 * t_sim + 0.4 * att_overlap + 0.2 * org_match
            if score >= threshold:
                duplicates.append(
                    {
                        "record_a": a["event_id"],
                        "record_b": b["event_id"],
                        "score": round(score, 4),
                        "is_duplicate": True,
                    }
                )
    return duplicates
