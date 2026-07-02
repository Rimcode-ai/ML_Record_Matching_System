from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from src.loader import load_crm, load_calendar
from src.matcher import MATCH_THRESHOLD, detect_intra_duplicates, get_matches, run_matching, score_pair

app = FastAPI(title="Record Matching API", version="1.0.0")

_DATA_DIR = Path(__file__).parent.parent / "data"

_crm: list | None = None
_cal: list | None = None
_results: list | None = None


def _cache():
    global _crm, _cal, _results
    if _crm is None:
        _crm = load_crm(_DATA_DIR / "crm_events.json")
        _cal = load_calendar(_DATA_DIR / "calendar_events.json")
        _results = run_matching(_crm, _cal)
    return _crm, _cal, _results


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/matches")
def list_matches():
    _, _, results = _cache()
    matches = get_matches(results)
    return {"count": len(matches), "threshold": MATCH_THRESHOLD, "matches": matches}


class PairRequest(BaseModel):
    crm_id: str
    calendar_id: str


@app.post("/match")
def check_pair(req: PairRequest):
    crm_records, cal_records, _ = _cache()
    crm = next((r for r in crm_records if r["crm_id"] == req.crm_id), None)
    cal = next((r for r in cal_records if r["event_id"] == req.calendar_id), None)
    if not crm:
        raise HTTPException(status_code=404, detail=f"{req.crm_id} not found")
    if not cal:
        raise HTTPException(status_code=404, detail=f"{req.calendar_id} not found")
    return score_pair(crm, cal)


@app.get("/duplicates")
def list_duplicates():
    _, cal_records, _ = _cache()
    dups = detect_intra_duplicates(cal_records)
    return {"count": len(dups), "duplicates": dups}
