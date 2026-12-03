import math


def answer(facts):
    demand = facts["demand_units"]
    headroom = facts["growth_headroom_percent"] / 100.0
    target = facts["target_utilization_percent"] / 100.0
    cur = facts["current_capacity_units"]
    with_headroom = demand * (1.0 + headroom)
    required = int(math.ceil(with_headroom / target - 1e-9))
    if required > cur:
        action = "grow"
    elif required < cur:
        action = "shrink"
    else:
        action = "keep"
    return {
        "segment": facts["segment"],
        "required_units": required,
        "current_units": cur,
        "action": action,
    }
