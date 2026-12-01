from __future__ import annotations


def answer(facts):
    retained_features = facts["features_total"] - facts["features_low_signal"]
    mean = facts["signal_values_sum"] / retained_features
    return {
        "dataset_type": facts["dataset_type"],
        "samples_retained": facts["samples_total"] - facts["samples_failed_qc"],
        "features_retained": retained_features,
        "mean_signal": round(mean, 6),
    }
