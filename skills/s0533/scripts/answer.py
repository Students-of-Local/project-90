from __future__ import annotations


def answer(facts):
    detected = facts["detected_features"]
    rate = facts["qc_pass_rate"]
    if rate >= 90:
        status = "pass"
    elif rate >= 70:
        status = "warn"
    else:
        status = "fail"
    return {
        "dataset_id": facts["dataset_id"],
        "data_type": facts["data_type"],
        "sample_count": facts["sample_count"],
        "quality_status": status,
        "mean_signal": facts["signal_sum"] / detected,
        "detected_fraction": detected / facts["total_features"],
    }
