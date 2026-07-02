import json
import re
from datetime import date, timezone, timedelta
from pathlib import Path
from typing import Optional

import dateutil.parser


def parse_date(raw: Optional[str]) -> Optional[date]:
    if not raw:
        return None
    # Handle malformed format "03-15/2025"
    m = re.match(r"^(\d{2})-(\d{2})/(\d{4})$", raw.strip())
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


def parse_time_hm(raw: Optional[str]) -> Optional[tuple]:
    if not raw:
        return None
    try:
        t = dateutil.parser.parse(raw)
        return (t.hour, t.minute)
    except Exception:
        return None


def load_crm(path: Path) -> list:
    with open(path) as f:
        records = json.load(f)
    for r in records:
        r["_date"] = parse_date(r.get("meeting_date"))
        r["_time"] = parse_time_hm(r.get("meeting_time"))
    return records


_EST = timezone(timedelta(hours=-5))


def load_calendar(path: Path) -> list:
    with open(path) as f:
        records = json.load(f)
    for r in records:
        raw = r.get("start_time", "")
        if raw:
            try:
                dt = dateutil.parser.parse(raw)
                # UTC-aware timestamps are stored in UTC; CRM times are EST local.
                # Convert to EST so both sources share the same reference timezone.
                if dt.tzinfo is not None:
                    dt = dt.astimezone(_EST).replace(tzinfo=None)
                r["_date"] = dt.date()
                r["_time"] = (dt.hour, dt.minute)
            except Exception:
                r["_date"] = None
                r["_time"] = None
        else:
            r["_date"] = None
            r["_time"] = None
    return records
