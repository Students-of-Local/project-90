import argparse
import hashlib
import json
import sys
from datetime import date, timedelta


def deterministic_int(seed: str, n: int, key: str, max_val: int) -> int:
    """Return a deterministic integer in [0, max_val) from seed, n, and key."""
    h = hashlib.sha256(f"{seed}-{n}-{key}".encode()).digest()
    # Use first 8 bytes as a big integer
    val = int.from_bytes(h[:8], 'big')
    return val % max_val


def pick_from_list(seed: str, n: int, key: str, lst: list) -> any:
    idx = deterministic_int(seed, n, key, len(lst))
    return lst[idx]


def generate_date(seed: str, n: int, key: str) -> str:
    """Generate a date between 2023-01-01 and 2024-12-31."""
    start = date(2023, 1, 1)
    end = date(2024, 12, 31)
    total_days = (end - start).days
    offset = deterministic_int(seed, n, key, total_days)
    d = start + timedelta(days=offset)
    return d.isoformat()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    seed = args.seed
    per_task = args.per_task

    # Only one task in family: sample_no 297
    sample_no = 297

    # Lists for variety
    sites = [
        "ShopSphere", "DataVault", "CloudNine", "NetNexus", "WebWise",
        "AppApex", "LinkLabs", "PixelPoint", "CodeCove", "ByteBridge",
        "FlowFactory", "NodeNest", "ScriptSierra", "LogicLagoon", "ModuleMesa"
    ]
    affected_areas = [
        "checkout page", "user dashboard", "API v2", "mobile app login",
        "search functionality", "payment gateway", "account settings",
        "notification system", "file upload", "reporting module",
        "admin console", "analytics endpoint", "webhook delivery", "SSO integration", "cache layer"
    ]
    # Document types for variety
    doc_types = [
        "incident_report", "status_page_update", "release_note", "maintenance_announcement",
        "support_ticket", "changelog_entry", "api_deprecation_notice", "security_advisory",
        "feature_flag_log", "health_dashboard_snapshot"
    ]
    # Cue phrases for notice_kind and status (from schema x-cues)
    problem_cues = ["outage", "problem", "error", "not loading", "issue"]
    resolution_cues = ["resolved", "fixed", "restored"]
    change_cues = ["change", "changed", "new", "removed"]
    update_cues = ["update", "updated", "release", "version"]
    ongoing_cues = ["ongoing", "investigating", "still"]
    resolved_cues = ["resolved", "fixed", "restored"]
    scheduled_cues = ["scheduled", "planned", "will be"]

    # We'll assign notice_kind and status to ensure at least two of each enum value across 10 cases.
    # We have 4 notice_kind values, 3 status values. We'll create a fixed pattern for the first 10.
    # But we need deterministic from seed, so we'll shuffle using deterministic_int.
    notice_kinds = ["problem", "resolution", "change", "update"]
    statuses = ["ongoing", "resolved", "scheduled"]

    # For each case n, pick a notice_kind and status using deterministic selection but ensure coverage.
    # We'll create a list of 10 pairs by cycling through a shuffled list of all combinations? Simpler: assign by index.
    # We'll generate a permutation of indices for notice_kinds and statuses using deterministic_int.
    # But we must guarantee at least two of each notice_kind and at least two of each status? The spec says:
    # "when an enum fact can take 2 or more values for a task, the task's rows use at least 2 of them"
    # So we need at least 2 distinct notice_kind values and at least 2 distinct status values across the 10 rows.
    # We'll just pick randomly; with 10 rows it's extremely likely. But to be safe, we can enforce.
    # We'll generate a sequence of notice_kind by taking a shuffled list of notice_kinds repeated.
    # We'll use a deterministic shuffle based on seed.
    def shuffled_list(lst, seed, n, key):
        # Fisher-Yates using deterministic_int for each position
        arr = lst[:]
        for i in range(len(arr)-1, 0, -1):
            j = deterministic_int(seed, n, f"{key}-{i}", i+1)
            arr[i], arr[j] = arr[j], arr[i]
        return arr

    # We'll generate a base permutation for notice_kinds and statuses per seed (not per n).
    # Use n=0 for the permutation generation.
    notice_perm = shuffled_list(notice_kinds, seed, 0, "notice_perm")
    status_perm = shuffled_list(statuses, seed, 0, "status_perm")
    # Repeat to fill 10
    notice_sequence = (notice_perm * 3)[:10]
    status_sequence = (status_perm * 4)[:10]
    # Now shuffle the 10 positions again per seed to avoid pattern.
    # We'll create a permutation of indices 0..9
    indices = list(range(10))
    for i in range(9, 0, -1):
        j = deterministic_int(seed, 0, f"index_perm-{i}", i+1)
        indices[i], indices[j] = indices[j], indices[i]
    notice_sequence = [notice_sequence[i] for i in indices]
    status_sequence = [status_sequence[i] for i in indices]

    for n in range(per_task):
        notice_kind = notice_sequence[n]
        status = status_sequence[n]

        # Pick cue phrases
        if notice_kind == "problem":
            notice_cue = pick_from_list(seed, n, "notice_cue", problem_cues)
        elif notice_kind == "resolution":
            notice_cue = pick_from_list(seed, n, "notice_cue", resolution_cues)
        elif notice_kind == "change":
            notice_cue = pick_from_list(seed, n, "notice_cue", change_cues)
        else:  # update
            notice_cue = pick_from_list(seed, n, "notice_cue", update_cues)

        if status == "ongoing":
            status_cue = pick_from_list(seed, n, "status_cue", ongoing_cues)
        elif status == "resolved":
            status_cue = pick_from_list(seed, n, "status_cue", resolved_cues)
        else:  # scheduled
            status_cue = pick_from_list(seed, n, "status_cue", scheduled_cues)

        site = pick_from_list(seed, n, "site", sites)
        affected_area = pick_from_list(seed, n, "affected_area", affected_areas)
        event_date = generate_date(seed, n, "event_date")
        doc_type = pick_from_list(seed, n, "doc_type", doc_types)

        # Build input document
        input_text = build_document(doc_type, site, notice_kind, notice_cue, affected_area, event_date, status, status_cue, n)

        facts = {
            "site": site,
            "notice_kind": notice_kind,
            "affected_area": affected_area,
            "event_date": event_date,
            "status": status
        }

        # Unique id
        id_hash = hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()[:10]
        row_id = f"v-{id_hash}"

        output = {
            "id": row_id,
            "sample_no": sample_no,
            "input": input_text,
            "facts": facts
        }
        print(json.dumps(output, ensure_ascii=False))


def build_document(doc_type, site, notice_kind, notice_cue, affected_area, event_date, status, status_cue, n):
    """Generate a realistic document string."""
    # We'll create different templates per doc_type.
    # Ensure the facts appear naturally.
    # We'll vary wording, order, and include extra realistic noise.
    templates = {
        "incident_report": lambda: (
            f"Incident Report #{1000+n}\n"
            f"Site: {site}\n"
            f"Date: {event_date}\n"
            f"Description: We are experiencing a {notice_cue} affecting the {affected_area}.\n"
            f"Status: The issue is {status_cue}.\n"
            f"Impact: Users may encounter errors when accessing {affected_area}.\n"
            f"Next update: Within 2 hours.\n"
        ),
        "status_page_update": lambda: (
            f"[{event_date}] {site} Status Update\n"
            f"Component: {affected_area}\n"
            f"Status: {status_cue.capitalize()}\n"
            f"Details: A {notice_cue} has been identified. Our team is {status_cue} the situation.\n"
            f"We will post another update shortly.\n"
        ),
        "release_note": lambda: (
            f"Release Notes for {site} - {event_date}\n"
            f"Version 2.{n+1}.0\n"
            f"Changes:\n"
            f"- {notice_cue.capitalize()} to {affected_area}: improved performance and stability.\n"
            f"- This {notice_cue} is {status_cue} for all users.\n"
            f"Please refer to the documentation for migration steps.\n"
        ),
        "maintenance_announcement": lambda: (
            f"Scheduled Maintenance Notice\n"
            f"Platform: {site}\n"
            f"Date: {event_date}\n"
            f"Affected Area: {affected_area}\n"
            f"We have {notice_cue} a maintenance window. The {affected_area} will be {status_cue} during this time.\n"
            f"Expected duration: 4 hours.\n"
            f"We apologize for any inconvenience.\n"
        ),
        "support_ticket": lambda: (
            f"Ticket #{5000+n}: {notice_cue.capitalize()} on {site}\n"
            f"Reported: {event_date}\n"
            f"Area: {affected_area}\n"
            f"Customer reports: {notice_cue} when using {affected_area}.\n"
            f"Current status: {status_cue}.\n"
            f"Assigned to: Platform Engineering.\n"
            f"Priority: High.\n"
        ),
        "changelog_entry": lambda: (
            f"{event_date} - {site} Changelog\n"
            f"* {notice_cue.capitalize()}: {affected_area} - {status_cue}.\n"
            f"* Additional fixes and improvements.\n"
            f"See full changelog at https://{site.lower().replace(' ', '')}.com/changelog\n"
        ),
        "api_deprecation_notice": lambda: (
            f"API Deprecation Notice for {site}\n"
            f"Effective Date: {event_date}\n"
            f"Endpoint: {affected_area}\n"
            f"We are announcing a {notice_cue}: the {affected_area} endpoint will be deprecated.\n"
            f"This change is {status_cue} and will take effect in 90 days.\n"
            f"Please migrate to the new v3 endpoint.\n"
        ),
        "security_advisory": lambda: (
            f"Security Advisory #{200+n}\n"
            f"Product: {site}\n"
            f"Date: {event_date}\n"
            f"Vulnerability: {notice_cue} in {affected_area}\n"
            f"Status: {status_cue}. A patch has been released.\n"
            f"Severity: Medium.\n"
            f"Action required: Update to latest version.\n"
        ),
        "feature_flag_log": lambda: (
            f"Feature Flag Change Log - {site}\n"
            f"Date: {event_date}\n"
            f"Flag: {affected_area}\n"
            f"Action: {notice_cue.capitalize()} - flag has been toggled.\n"
            f"Rollout status: {status_cue} for 100% of users.\n"
            f"Notes: Monitor error rates.\n"
        ),
        "health_dashboard_snapshot": lambda: (
            f"System Health Snapshot - {site}\n"
            f"Timestamp: {event_date} 14:30 UTC\n"
            f"Service: {affected_area}\n"
            f"Condition: {notice_cue} detected.\n"
            f"Current state: {status_cue}.\n"
            f"Metrics: Latency p99 450ms, Error rate 2.1%.\n"
            f"On-call: Eng team notified.\n"
        )
    }
    return templates[doc_type]()

if __name__ == "__main__":
    main()
