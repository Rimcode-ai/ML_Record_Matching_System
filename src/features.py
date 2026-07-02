import math
import re
from difflib import SequenceMatcher

from src.models import CalendarRecord, CRMRecord

_STOPWORDS = {"the", "a", "an", "and", "or", "of", "in", "for", "with", "to", "at"}
_VIRTUAL_SIGNALS = {"zoom", "teams", "virtual", "webex", "meet", "google"}


def _fuzzy(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def _token_overlap(a: str, b: str) -> float:
    ta = set(re.findall(r"\w+", a.lower())) - _STOPWORDS
    tb = set(re.findall(r"\w+", b.lower())) - _STOPWORDS
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def _name_from_email(email: str) -> str:
    local = re.split(r"[@\[]", email)[0]
    return " ".join(p.capitalize() for p in re.split(r"[._]", local) if p)


def time_proximity(crm: CRMRecord, cal: CalendarRecord) -> float:
    if crm.meeting_time is None or cal.start_time is None:
        return 0.5
    diff = abs(
        crm.meeting_time[0] * 60 + crm.meeting_time[1]
        - (cal.start_time[0] * 60 + cal.start_time[1])
    )
    return math.exp(-diff / 60.0)


def organizer_match(crm: CRMRecord, cal: CalendarRecord) -> float:
    if not crm.relationship_owner or not cal.organizer:
        return 0.0
    return _fuzzy(crm.relationship_owner, _name_from_email(cal.organizer))


def client_attendee_match(crm: CRMRecord, cal: CalendarRecord) -> float:
    attendees = cal.attendees

    if not crm.client_name and not crm.client_company:
        if not attendees:
            return 0.3
        return 0.8 if all("@firma.com" in a for a in attendees if "@" in a) else 0.3

    if crm.client_name in ("Multiple", "multiple"):
        external = [a for a in attendees if "@firma.com" not in a and "@" in a]
        return min(1.0, len(external) / 3.0)

    best = 0.0
    for att in attendees:
        if "@firma.com" in att:
            continue
        att_name = _name_from_email(att)
        domain = att.split("@")[-1].split(".")[0] if "@" in att else ""
        best = max(
            best,
            _fuzzy(crm.client_name or "", att_name),
            _fuzzy(crm.client_company or "", domain) * 0.65,
        )
    return best


def title_overlap(crm: CRMRecord, cal: CalendarRecord) -> float:
    return max(
        _token_overlap(crm.subject, cal.title),
        _fuzzy(crm.subject, cal.title) * 0.65,
    )


def location_match(crm: CRMRecord, cal: CalendarRecord) -> float:
    crm_loc = crm.location or ""
    cal_loc = cal.location or ""
    if not crm_loc or not cal_loc:
        return 0.5
    crm_virtual = (
        any(v in crm_loc.lower() for v in _VIRTUAL_SIGNALS)
        or crm.meeting_type.lower() == "virtual"
    )
    cal_virtual = any(v in cal_loc.lower() for v in _VIRTUAL_SIGNALS)
    if crm_virtual != cal_virtual:
        return 0.2
    return _token_overlap(crm_loc, cal_loc)
