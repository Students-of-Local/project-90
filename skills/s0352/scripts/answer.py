#!/usr/bin/env python3
"""Compute the exact answer for the s0352 facts."""
from __future__ import annotations


def answer(facts: dict) -> dict:
    expected_failures = facts["expected_failures"]
    return {
        "system": facts["system"],
        "change_kind": facts["change_kind"],
        "test_count": facts["test_count"],
        "expected_failures": expected_failures,
        "verdict_rule": "all_pass" if expected_failures == 0 else "expected_failures_only",
    }
