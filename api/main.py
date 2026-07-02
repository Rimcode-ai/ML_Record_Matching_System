from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from src.loader import load_calendar, load_crm
from src.matcher import MATCH_THRESHOLD, detect_intra_duplicates, get_matches, run_matching, score_pair
from src.models import CalendarRecord, CRMRecord, MatchResult

_DATA_DIR = Path(__file__).parent.parent / "data"

_crm_index: dict[str, CRMRecord] = {}
_cal_index: dict[str, CalendarRecord] = {}
_all_results: list[MatchResult] = []


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    crm = load_crm(_DATA_DIR / "crm_events.json")
    cal = load_calendar(_DATA_DIR / "calendar_events.json")
    _crm_index.update({r.crm_id: r for r in crm})
    _cal_index.update({r.event_id: r for r in cal})
    _all_results.extend(run_matching(crm, cal))
    yield
    _crm_index.clear()
    _cal_index.clear()
    _all_results.clear()


app = FastAPI(title="Record Matching API", version="1.0.0", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/matches")
def list_matches() -> dict:
    matches = get_matches(_all_results)
    return {"count": len(matches), "threshold": MATCH_THRESHOLD, "matches": matches}


class PairRequest(BaseModel):
    crm_id: str
    calendar_id: str


@app.post("/match", response_model=MatchResult)
def check_pair(req: PairRequest) -> MatchResult:
    crm = _crm_index.get(req.crm_id)
    cal = _cal_index.get(req.calendar_id)
    if crm is None:
        raise HTTPException(status_code=404, detail=f"{req.crm_id} not found")
    if cal is None:
        raise HTTPException(status_code=404, detail=f"{req.calendar_id} not found")
    return score_pair(crm, cal)


@app.get("/duplicates")
def list_duplicates() -> dict:
    dups = detect_intra_duplicates(list(_cal_index.values()))
    return {"count": len(dups), "duplicates": dups}
