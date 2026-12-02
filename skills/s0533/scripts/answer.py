from __future__ import annotations


def answer(facts: dict) -> dict:
    groups = [{"group": g["group"], "n": int(g["n"])} for g in facts["groups"]]
    scores = facts["quality_scores"]
    mean = round(sum(scores) / len(scores), 4) if scores else 0.0
    status = "pass" if mean >= facts["quality_threshold"] else "fail"
    return {
        "dataset_type": facts["dataset_type"],
        "sample_count": int(facts["sample_count"]),
        "feature_count": int(facts["feature_count"]),
        "group_sizes": groups,
        "mean_quality_score": mean,
        "quality_status": status,
    }
