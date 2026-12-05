"""Answer key for s0555: coordinates from a world file and a GPS log."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

Q = Decimal("0.000001")


def _d(x) -> Decimal:
    return Decimal(str(x))


def _r6(d: Decimal) -> Decimal:
    return d.quantize(Q, rounding=ROUND_HALF_UP)


def _dm(deg, minutes, negative: bool) -> Decimal:
    v = _r6(_d(deg) + _d(minutes) / Decimal(60))
    return -v if negative else v


def answer(facts: dict) -> dict:
    a = _d(facts["world_a"])
    e = _d(facts["world_e"])
    c = _d(facts["world_c"])
    f = _d(facts["world_f"])
    tol = _d(facts["tolerance_deg"])
    zones = []
    for z in facts["zones"]:
        col_c = (Decimal(z["col_min"]) + Decimal(z["col_max"])) / Decimal(2)
        row_c = (Decimal(z["row_min"]) + Decimal(z["row_max"])) / Decimal(2)
        ilon = _r6(c + a * col_c)
        ilat = _r6(f + e * row_c)
        glat = _dm(z["lat_deg"], z["lat_min"], z["lat_hem"] == "south")
        glon = _dm(z["lon_deg"], z["lon_min"], z["lon_hem"] == "west")
        off = max(abs(ilat - glat), abs(ilon - glon))
        if z["fix_quality"] == "no_fix":
            status = "unusable_fix"
        elif off <= tol:
            status = "confirmed"
        else:
            status = "offset"
        zones.append({
            "zone_id": z["zone_id"],
            "image_lat": float(ilat),
            "image_lon": float(ilon),
            "gps_lat": float(glat),
            "gps_lon": float(glon),
            "max_offset_deg": float(off),
            "status": status,
        })
    return {"site_name": facts["site_name"], "image_id": facts["image_id"], "zones": zones}
