import json
import re
from datetime import date, timezone, timedelta
from pathlib import Path

import dateutil.parser

from src.models import CalendarRecord, CRMRecord

_EST = timezone(timedelta(hours=-5))
_MALFORMED_DATE = re.compile(r"^(\d{2})-(\d{2})/(\d{4})$")


def _parse_date(raw: str | None) -> date | None:
    if not raw:
        return None
    m = _MALFORMED_DATE.match(raw.strip())
    if m:
        mo, d, y = m.groups()
        try:
            return date(int(y), int(mo), int(d))
        except ValueError:
            return None
    try:
        return dateutil.parser.parse(raw).date()
    except Exception:
        return None


def _parse_time(raw: str | None) -> tuple[int, int] | None:
    if not raw:
        return None
    try:
        t = dateutil.parser.parse(raw)
        return (t.hour, t.minute)
    except Exception:
        return None


def load_crm(path: Path) -> list[CRMRecord]:
    with open(path) as f:
        raw: list[dict] = json.load(f)
    return [
        CRMRecord(
            crm_id=r["crm_id"],
            subject=r.get("subject") or "",
            client_name=r.get("client_name"),
            client_company=r.get("client_company"),
            relationship_owner=r.get("relationship_owner") or "",
            meeting_date=_parse_date(r.get("meeting_date")),
            meeting_time=_parse_time(r.get("meeting_time")),
            meeting_type=r.get("meeting_type") or "",
            location=r.get("location"),
            status=r.get("status") or "",
        )
        for r in raw
    ]


def load_calendar(path: Path) -> list[CalendarRecord]:
    with open(path) as f:
        raw: list[dict] = json.load(f)
    records: list[CalendarRecord] = []
    for r in raw:
        start = r.get("start_time") or ""
        start_date: date | None = None
        start_time: tuple[int, int] | None = None
        if start:
            try:
                dt = dateutil.parser.parse(start)
                if dt.tzinfo is not None:
                    dt = dt.astimezone(_EST).replace(tzinfo=None)
                start_date = dt.date()
                start_time = (dt.hour, dt.minute)
            except Exception:
                pass
        records.append(
            CalendarRecord(
                event_id=r["event_id"],
                title=r.get("title") or "",
                organizer=r.get("organizer") or "",
                attendees=tuple(r.get("attendees") or []),
                start_date=start_date,
                start_time=start_time,
                location=r.get("location"),
                is_recurring=bool(r.get("is_recurring", False)),
                status=r.get("status") or "",
            )
        )
    return records
