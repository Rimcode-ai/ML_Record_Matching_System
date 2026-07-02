# ML Record Matching System

A heuristic record-linking pipeline that matches CRM meeting records against calendar events, evaluates against partial ground truth, and serves predictions via a REST API.

## Problem

Two upstream systems hold meeting data for the same real-world events but share no common identifier. CRM records carry client info and relationship owners; calendar entries carry attendees, precise timestamps, and locations. The task is to decide which records refer to the same meeting.

## Quick Start

**Requirements:** Python 3.11 or 3.13 (Python 3.14 is not yet supported by pydantic-core)

```bash
# Install dependencies
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Run the full pipeline (matching + evaluation + report)
python run_pipeline.py

# Run tests
pytest tests/ -v

# Start the API
uvicorn api.main:app --reload
# Swagger docs: http://localhost:8000/docs
```

## Approach

The pipeline generates every candidate pair (20 CRM x 22 Calendar = 440 pairs), scores each on six weighted signals, and classifies match / no-match against a threshold of 0.70.

### Scoring signals

| Signal | Weight | Notes |
|--------|--------|-------|
| Date exact match | 0.35 | Strongest discriminator; mismatched dates almost never recover |
| Organizer / owner | 0.22 | Name extracted from organizer email, fuzzy-compared to `relationship_owner` |
| Time proximity | 0.18 | Exponential decay with 60-min half-life; null times return 0.5 (neutral) |
| Client / attendee | 0.15 | CRM client name fuzzy-matched against external attendee names and domain roots |
| Title token overlap | 0.07 | Jaccard on normalized tokens, stopwords removed |
| Location similarity | 0.03 | Token overlap; virtual/physical modality conflict adds a soft penalty |

Time signal is zeroed when dates do not match - this prevents same-time-different-day pairs from accumulating false confidence from organizer and client overlap.

### Intra-source duplicate detection

A separate pass scans calendar records for same-day pairs with overlapping attendees and close start times. Detected via a composite score of time proximity (0.4), attendee overlap (0.4), and organizer match (0.2), threshold 0.68.

## Results

### Evaluation against labeled pairs

| Metric | Value |
|--------|-------|
| Precision | 1.0000 |
| Recall | 1.0000 |
| F1 | 1.0000 |
| TP | 8 |
| FP | 0 |
| FN | 0 |
| TN | 5 |

All 13 labeled pairs (8 true matches, 5 confirmed non-matches) classified correctly.

### Per-pair confidence scores (labeled set)

| Pair | Expected | Confidence |
|------|----------|------------|
| CRM-1001 x CAL-A1 | match | 0.965 |
| CRM-1008 x CAL-A9 | match | 0.948 |
| CRM-1006 x CAL-A7 | match | 0.947 |
| CRM-1017 x CAL-A20 | match | 0.945 |
| CRM-1011 x CAL-A12 | match | 0.936 |
| CRM-1014 x CAL-A15 | match | 0.930 |
| CRM-1002 x CAL-A2 | match | 0.923 |
| CRM-1016 x CAL-A17 | match | 0.809 |
| CRM-1001 x CAL-A8 | no match | 0.392 |
| CRM-1004 x CAL-A21 | no match | 0.391 |
| CRM-1008 x CAL-A16 | no match | 0.384 |
| CRM-1009 x CAL-A19 | no match | 0.366 |
| CRM-1006 x CAL-A3 | no match | 0.355 |

### Predicted matches beyond the labeled set

18 total matches predicted. Unlabeled predictions include:

- CRM-1004 / CAL-A4: Crestview DD meeting - UTC offset accounts for the apparent 5-hour time gap
- CRM-1005 / CAL-A5: Pinnacle quarterly update
- CRM-1005 / CAL-A6: same meeting - both calendar entries are flagged as duplicates
- CRM-1007 / CAL-A8: Meridian follow-up; CRM time field is null
- CRM-1009 / CAL-A10: Board Prep; CRM status is "Cancelled" (see Key Decisions)
- CRM-1012 / CAL-A13: Granite Point co-invest
- CRM-1013 / CAL-A14: LPAC Prep
- CRM-1015 / CAL-A16: Atlas infrastructure pitch
- CRM-1018 / CAL-A21: Crestview follow-up call
- CRM-1019 / CAL-A22: Q1 QBR

### Duplicate detected

**CAL-A5 / CAL-A6** (composite score 0.709): same organizer, overlapping attendees (kevin.obrien appears in both), 30-minute offset on the same date.

### Records with no cross-source match

- CRM-only: CRM-1003 (Lakeshore intro call), CRM-1010 and CRM-1020 (Northwind meetings with no corresponding calendar entry)
- Calendar-only: CAL-A3, CAL-A18 (recurring weekly syncs not tracked in CRM), CAL-A11 (Client Reception - no attendees, tentative, no matching CRM record)

## Data Issues Handled

| Issue | Record | Handling |
|-------|--------|----------|
| Malformed date `"03-15/2025"` | CRM-1008 | Regex-normalized to ISO before parsing |
| UTC-aware timestamps | CAL-A4 | Converted to EST (UTC-5); CRM stores local times |
| Truncated `end_time` (`"T20:00"`) | CAL-A11 | Parsed tolerantly via dateutil; does not affect matching |
| Malformed attendee email `raj.patel[at]atlasvc.com` | CAL-A16 | `[at]` used as split boundary during name extraction; not treated as a valid email |
| Location conflict (CRM: In-Person, Cal: Zoom) | CRM-1002/CAL-A2 | Modality conflict adds a 0.2 soft penalty on location signal; strong date/owner/client signals still yield a match at 0.923 |
| Null `client_name` | CRM-1003, 1006, 1009, 1013, 1019 | Classified as internal meeting; rewarded when calendar attendees are all `@firma.com` |
| Null `meeting_time` | CRM-1007 | Time signal returns neutral 0.5 rather than zero |
| Empty attendee list | CAL-A11 | Treated as unknown, not as "all internal" - vacuous truth avoided |

## Key Decisions

**Why heuristics over a trained model?** 440 candidate pairs, 13 labels. Any learned classifier would overfit. The scoring function is transparent, debuggable, and achieves perfect labeled performance. The same signal features could feed a logistic regression with more labeled data.

**Why date weight at 0.35?** Date is the highest-information field. On any given date there are 1-4 meetings, so once date matches, the remaining signals disambiguate. Mismatched dates can only recover to a maximum confidence of ~0.65 regardless of all other signal values - deliberately below threshold.

**Why the threshold at 0.70?** Manual inspection of score distributions showed a natural gap: all true matches scored 0.776 or above, while false-positive candidates (recurring syncs coincidentally sharing an organizer and date with external CRM meetings) topped out at 0.685. The threshold sits in that gap.

**Why not exclude cancelled CRM records?** CRM-1009 is cancelled but the calendar entry (CAL-A10) still exists and the two records demonstrably refer to the same original event. Excluding by status would hide that correspondence. The system surfaces the match; the caller decides how to handle a cancelled record.

**Why is CRM-1016/CAL-A17 the lowest-confidence labeled match (0.809)?** The CRM records 13:00, the calendar records 15:00 - a 2-hour gap. The time signal decays to exp(-2) = 0.135 at that distance. All other signals (date, organizer, client, location) are strong, which is why it still clears the threshold cleanly.

**Trade-off acknowledged:** the threshold was set by manual inspection against a 13-pair labeled set. With a larger labeled set, a precision-recall curve sweep on a held-out split would be the correct approach.

## API Reference

| Method | Path | Body | Description |
|--------|------|------|-------------|
| GET | `/health` | - | Liveness check |
| GET | `/matches` | - | All predicted matches with confidence scores |
| POST | `/match` | `{"crm_id": "...", "calendar_id": "..."}` | Score a specific pair |
| GET | `/duplicates` | - | Intra-source calendar duplicate candidates |

**Example:**

```bash
curl -X POST http://localhost:8000/match \
  -H "Content-Type: application/json" \
  -d '{"crm_id": "CRM-1001", "calendar_id": "CAL-A1"}'
```

```json
{
  "crm_id": "CRM-1001",
  "calendar_id": "CAL-A1",
  "confidence": 0.965,
  "match": true,
  "signals": {
    "date": 1.0,
    "time": 1.0,
    "organizer": 0.952,
    "client": 0.923,
    "title": 0.571,
    "location": 0.5
  }
}
```

## Project Structure

```
ML_Record_Matching_System/
├── data/
│   ├── crm_events.json
│   ├── calendar_events.json
│   └── evaluation_labels.json
├── src/
│   ├── loader.py       # ingestion and normalization
│   ├── features.py     # per-pair similarity signals
│   ├── matcher.py      # scoring, thresholding, duplicate detection
│   └── evaluator.py    # precision/recall/F1 against labels
├── api/
│   └── main.py         # FastAPI application
├── tests/
│   ├── test_matcher.py
│   └── test_api.py
├── run_pipeline.py     # single-command entrypoint
├── requirements.txt
└── README.md
```

## Time Spent

Approximately 3.5 hours:
- 30 min: data exploration, cataloguing edge cases
- 50 min: loader and normalization (date parsing, UTC handling)
- 60 min: signal design, weight calibration, threshold selection
- 30 min: API
- 35 min: tests
- 25 min: README and documentation

## AI Use

Used Claude Code as a pair-programming tool throughout. It was useful for: the initial FastAPI endpoint skeleton, wiring the Pydantic request/response models, and generating the `SequenceMatcher`-based fuzzy utility functions.

It was not useful for: signal weight calibration (required manual iteration against labeled pairs and score inspection), identifying the UTC offset issue in `loader.py` (caught by reading the raw JSON directly), and the empty-attendee vacuous-truth bug in `client_attendee_similarity` (the initial generated version returned 0.8 for any null-client CRM record paired with a calendar event with no attendees, which produced a false positive on CAL-A11). Both of those required hands-on correction.

The threshold was set manually after running the pipeline and examining the score gap between true matches and false-positive candidates - the assistant's initial suggestion of 0.52 was too permissive.
