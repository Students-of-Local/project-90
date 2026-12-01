from __future__ import annotations


def answer(facts: dict) -> dict:
    measured = float(facts["measured_value"])
    target = float(facts["target_value"])
    higher = facts["higher_is_better"] == "yes"
    meets = measured >= target if higher else measured <= target
    if meets:
        assessment = "effective"
    else:
        gap = abs(measured - target)
        assessment = "needs_improvement" if target != 0 and gap <= 0.10 * abs(target) else "ineffective"
    return {
        "control": facts["control_name"],
        "indicator": facts["indicator"],
        "measured_value": measured,
        "target_value": target,
        "meets_target": meets,
        "assessment": assessment,
    }
