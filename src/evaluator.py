from src.models import EvalMetrics, MatchResult, PairResult


def evaluate(results: list[MatchResult], labels: dict) -> EvalMetrics:
    results_map: dict[tuple[str, str], MatchResult] = {
        (r.crm_id, r.calendar_id): r for r in results
    }

    tp = fp = fn = tn = 0
    per_pair: list[PairResult] = []

    for lbl in labels["cross_source_pairs"]:
        crm_id: str = lbl["crm_id"]
        cal_id: str = lbl["calendar_id"]
        expected: bool = lbl["match"]

        result = results_map.get((crm_id, cal_id))
        predicted = result.match if result else False
        confidence = result.confidence if result else 0.0

        if expected and predicted:
            tp += 1
            status = "TP"
        elif not expected and not predicted:
            tn += 1
            status = "TN"
        elif expected and not predicted:
            fn += 1
            status = "FN"
        else:
            fp += 1
            status = "FP"

        per_pair.append(PairResult(crm_id, cal_id, expected, predicted, confidence, status))

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0

    return EvalMetrics(
        precision=round(precision, 4),
        recall=round(recall, 4),
        f1=round(f1, 4),
        tp=tp,
        fp=fp,
        fn=fn,
        tn=tn,
        labeled_pairs=len(labels["cross_source_pairs"]),
        per_pair=per_pair,
    )
