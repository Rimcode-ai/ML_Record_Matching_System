import math
import re
from difflib import SequenceMatcher
from typing import Optional

_STOPWORDS = {"the", "a", "an", "and", "or", "of", "in", "for", "with", "to", "at"}


def _fuzzy(a: Optional[str], b: Optional[str]) -> float:
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def _token_overlap(a: Optional[str], b: Optional[str]) -> float:
    if not a or not b:
        return 0.0
    ta = set(re.findall(r"\w+", a.lower())) - _STOPWORDS
    tb = set(re.findall(r"\w+", b.lower())) - _STOPWORDS
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def name_from_email(email: str) -> str:
    local = re.split(r"[@\[]", email)[0]
    parts = re.split(r"[._]", local)
    return " ".join(p.capitalize() for p in parts if p)


def time_similarity(crm_hm, cal_hm) -> float:
    if crm_hm is None or cal_hm is None:
        return 0.5  # neutral - missing time should not penalize
    diff_min = abs(crm_hm[0] * 60 + crm_hm[1] - (cal_hm[0] * 60 + cal_hm[1]))
    return math.exp(-diff_min / 60.0)


def organizer_similarity(crm: dict, cal: dict) -> float:
    owner = crm.get("relationship_owner") or ""
    org_email = cal.get("organizer") or ""
    if not owner or not org_email:
        return 0.0
    return _fuzzy(owner, name_from_email(org_email))


def client_attendee_similarity(crm: dict, cal: dict) -> float:
    client_name = crm.get("client_name") or ""
    client_company = crm.get("client_company") or ""
    attendees = cal.get("attendees") or []

    if not client_name and not client_company:
        # Internal CRM meeting: reward if calendar attendees are present and all internal.
        # Empty attendee list is unknown, not confirmable as internal.
        internal_only = bool(attendees) and all("@firma.com" in a for a in attendees if "@" in a)
        return 0.8 if internal_only else 0.3

    if client_name in ("Multiple", "multiple"):
        external = [a for a in attendees if "@firma.com" not in a and "@" in a]
        return min(1.0, len(external) / 3.0)

    best = 0.0
    for att in attendees:
        if "@firma.com" in att:
            continue
        att_name = name_from_email(att)
        domain_root = att.split("@")[-1].split(".")[0] if "@" in att else ""
        name_score = _fuzzy(client_name, att_name)
        domain_score = _fuzzy(client_company, domain_root) * 0.65
        best = max(best, name_score, domain_score)
    return best


def title_similarity(crm: dict, cal: dict) -> float:
    subject = crm.get("subject") or ""
    title = cal.get("title") or ""
    return max(_token_overlap(subject, title), _fuzzy(subject, title) * 0.65)


def location_similarity(crm: dict, cal: dict) -> float:
    crm_loc = crm.get("location") or ""
    cal_loc = cal.get("location") or ""
    if not crm_loc or not cal_loc:
        return 0.5  # neutral

    _virtual = {"zoom", "teams", "virtual", "webex", "meet", "google"}
    crm_v = any(v in crm_loc.lower() for v in _virtual)
    cal_v = any(v in cal_loc.lower() for v in _virtual)
    crm_type = (crm.get("meeting_type") or "").lower()
    if crm_type == "virtual":
        crm_v = True

    if crm_v != cal_v:
        return 0.2  # modality conflict - soft penalty, not a hard block

    return _token_overlap(crm_loc, cal_loc)
