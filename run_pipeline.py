#!/usr/bin/env python3
"""Load, match, evaluate, and report - single command."""
import json
from pathlib import Path

from src.evaluator import evaluate
from src.loader import load_calendar, load_crm
from src.matcher import detect_intra_duplicates, get_matches, run_matching

DATA_DIR = Path("data")


def main():
    print("Loading data...")
    crm = load_crm(DATA_DIR / "crm_events.json")
    cal = load_calendar(DATA_DIR / "calendar_events.json")
    print(f"  CRM records:      {len(crm)}")
    print(f"  Calendar records: {len(cal)}")

    print("\nRunning matching pipeline...")
    all_results = run_matching(crm, cal)
    matches = get_matches(all_results)
    print(f"  Candidate pairs evaluated: {len(all_results)}")
    print(f"  Predicted matches:         {len(matches)}")

    print("\nDetecting intra-source duplicates (calendar)...")
    dups = detect_intra_duplicates(cal)
    if dups:
        for d in dups:
            print(f"  {d['record_a']} <-> {d['record_b']}  score={d['score']}")
    else:
        print("  None found")

    print("\nEvaluating against labels...")
    with open(DATA_DIR / "evaluation_labels.json") as f:
        labels = json.load(f)
    metrics = evaluate(all_results, labels)

    print(f"\n  Labeled pairs : {metrics['labeled_pairs']}")
    print(f"  TP={metrics['tp']}  FP={metrics['fp']}  FN={metrics['fn']}  TN={metrics['tn']}")
    print(f"\n  Precision : {metrics['precision']:.4f}")
    print(f"  Recall    : {metrics['recall']:.4f}")
    print(f"  F1        : {metrics['f1']:.4f}")

    print("\nPer-labeled-pair breakdown:")
    for p in metrics["per_pair"]:
        flag = "" if p["status"] in ("TP", "TN") else "  <-- MISMATCH"
        print(
            f"  {p['crm_id']} x {p['calendar_id']:<8}  "
            f"expected={str(p['expected']):<5}  predicted={str(p['predicted']):<5}  "
            f"conf={p['confidence']:.3f}  [{p['status']}]{flag}"
        )

    print("\nAll predicted matches (sorted by confidence):")
    for m in sorted(matches, key=lambda x: x["confidence"], reverse=True):
        print(f"  {m['crm_id']} <-> {m['calendar_id']:<8}  conf={m['confidence']:.3f}")


if __name__ == "__main__":
    main()
