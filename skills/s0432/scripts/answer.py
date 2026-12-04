"""Answer key for s0432: solar closeout review / inspection checklist."""
from __future__ import annotations

CATALOG = [
    "DOC_AS_BUILT", "DOC_COMMISSION", "DOC_WARRANTY", "DOC_PTO_LETTER",
    "DOC_PTO_PENDING", "DOC_MONITORING", "DOC_HANDOFF", "INSP_PERMIT_ONSITE",
    "MOD_MATCH_PLANS", "MOD_TORQUE", "ROOF_ATTACH", "ROOF_FLASHING",
    "ROOF_TILE", "ROOF_SEAM_CLAMP", "ROOF_MEMBRANE", "FIRE_SETBACK",
    "GND_FOUNDATION", "GND_DRAINAGE", "CARPORT_STRUCT", "CARPORT_CLEARANCE",
    "WIRE_MGMT", "GROUNDING", "STRING_TEST", "BRANCH_CIRCUIT",
    "INVERTER_INSTALL", "RAPID_SHUTDOWN", "LABELS_PV", "AC_DISCONNECT",
    "METER_NET", "ZERO_EXPORT", "BATT_INSTALL", "BATT_DC_SETTINGS",
    "BATT_AC_BACKUP", "COMM_SLD_ARCFLASH", "LARGE_PROTECTION", "SITE_CLEANUP",
]


def _applies(code, f):
    rev = f["review_type"] == "internal_review"
    insp = f["review_type"] == "jurisdiction_inspection"
    mount = f["mount_type"]
    roof = mount == "roof_mount"
    mat = f["roof_material"]
    inv = f["inverter_type"]
    batt = f["battery_storage"]
    rules = {
        "DOC_AS_BUILT": rev,
        "DOC_COMMISSION": rev,
        "DOC_WARRANTY": rev,
        "DOC_PTO_LETTER": rev and f["utility_status"] == "pto_received",
        "DOC_PTO_PENDING": rev and f["utility_status"] == "pto_pending",
        "DOC_MONITORING": rev and f["monitoring"] == "monitoring_installed",
        "DOC_HANDOFF": rev,
        "INSP_PERMIT_ONSITE": insp,
        "MOD_MATCH_PLANS": True,
        "MOD_TORQUE": True,
        "ROOF_ATTACH": roof,
        "ROOF_FLASHING": roof and mat == "composition_shingle",
        "ROOF_TILE": roof and mat == "tile",
        "ROOF_SEAM_CLAMP": roof and mat == "standing_seam_metal",
        "ROOF_MEMBRANE": roof and mat == "flat_membrane",
        "FIRE_SETBACK": roof,
        "GND_FOUNDATION": mount == "ground_mount",
        "GND_DRAINAGE": mount == "ground_mount",
        "CARPORT_STRUCT": mount == "carport",
        "CARPORT_CLEARANCE": mount == "carport",
        "WIRE_MGMT": True,
        "GROUNDING": True,
        "STRING_TEST": inv in ("string_inverter", "central_inverter"),
        "BRANCH_CIRCUIT": inv == "microinverter",
        "INVERTER_INSTALL": True,
        "RAPID_SHUTDOWN": mount != "ground_mount",
        "LABELS_PV": True,
        "AC_DISCONNECT": True,
        "METER_NET": f["interconnection"] == "net_metered",
        "ZERO_EXPORT": f["interconnection"] == "zero_export",
        "BATT_INSTALL": batt in ("ac_coupled", "dc_coupled"),
        "BATT_DC_SETTINGS": batt == "dc_coupled",
        "BATT_AC_BACKUP": batt == "ac_coupled",
        "COMM_SLD_ARCFLASH": f["occupancy"] == "commercial",
        "LARGE_PROTECTION": float(f["system_size_kw"]) >= 25.0,
        "SITE_CLEANUP": True,
    }
    return bool(rules[code])


def answer(facts):
    modules = int(facts["module_count"])
    sample = (modules + 9) // 10
    sample = max(5, sample)
    sample = min(modules, sample)
    items = [c for c in CATALOG if _applies(c, facts)]
    return {
        "project_name": facts["project_name"],
        "permit_number": facts["permit_number"],
        "checklist_type": facts["review_type"],
        "sample_module_count": sample,
        "circuit_test_count": int(facts["circuit_count"]),
        "items": items,
        "item_count": len(items),
    }
