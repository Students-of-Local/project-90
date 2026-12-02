from __future__ import annotations


def _access(text: str) -> str:
    t = text.lower()
    if "not available" in t or "unavailable" in t:
        return "not_available"
    if "license" in t or "application" in t:
        return "license_application"
    if "api" in t or "request" in t:
        return "api_request"
    return "direct_download"


def answer(facts: dict) -> dict:
    return {
        "selected_database": facts["selected_database"],
        "access_method": facts["access_method"],
        "coverage_km2": int(facts["coverage_km2"]),
        "resolution_m": float(facts["resolution_m"]),
    }
