"""Answer key for s0116: rate a commercial property risk, reduce the limit, surcharge, endorse."""
from decimal import Decimal, ROUND_HALF_UP

CONSTRUCTION_POINTS = {"masonry": 0, "metal": 5, "frame": 15}
OCCUPANCY_POINTS = {"office": 0, "retail": 5, "warehouse": 10, "restaurant": 20}


def _protection_points(pc):
    if pc <= 4:
        return 0
    if pc <= 7:
        return 10
    return 20


def _loss_points(n):
    if n <= 0:
        return 0
    if n == 1:
        return 10
    if n == 2:
        return 25
    return 40


def answer(facts):
    points = (
        CONSTRUCTION_POINTS[facts["construction"]]
        + _protection_points(facts["protection_class"])
        + _loss_points(facts["loss_count"])
        + OCCUPANCY_POINTS[facts["occupancy"]]
    )
    if points < 30:
        risk_class = "standard"
        limit_factor = Decimal("1.00")
        premium_factor = Decimal("1.00")
    elif points < 60:
        risk_class = "substandard_moderate"
        limit_factor = Decimal("0.85")
        premium_factor = Decimal("1.20")
    else:
        risk_class = "substandard_severe"
        limit_factor = Decimal("0.70")
        premium_factor = Decimal("1.40")

    limit = (Decimal(str(facts["coverage_limit"])) * limit_factor).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    premium = (Decimal(str(facts["base_premium"])) * premium_factor).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    endorsements = []
    if risk_class != "standard":
        endorsements.append("coinsurance_90")
    if facts["construction"] == "frame":
        endorsements.append("wind_hail_deductible")
    if facts["flood_zone"] == "in_flood_zone":
        endorsements.append("flood_exclusion")
    if facts["occupancy"] == "restaurant":
        endorsements.append("cooking_suppression_warranty")
    if facts["loss_count"] >= 2:
        endorsements.append("loss_control_plan")

    return {
        "policy_no": facts["policy_no"],
        "insured": facts["insured"],
        "risk_points": points,
        "risk_class": risk_class,
        "revised_limit": int(limit),
        "revised_premium": float(premium),
        "endorsements": endorsements,
    }
