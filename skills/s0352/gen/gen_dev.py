import argparse
import hashlib
import json

TASK_SAMPLE = 352
TASK_ID = "21651"
CHANGE_TYPES = ["schema_migration", "index_rebuild", "query_optimization", "engine_upgrade"]
CUES = {
    "schema_migration": ["schema migration", "ddl update", "table alteration"],
    "index_rebuild": ["index rebuild", "reindexing", "index recreation"],
    "query_optimization": ["query optimization", "stored procedure tuning", "plan rewrite"],
    "engine_upgrade": ["engine upgrade", "version upgrade", "patch application"],
}
SYSTEMS = ["orders-postgres-primary", "payments-mysql-cluster", "inventory-oracle-rac",
           "billing-mssql-replica", "crm-mariadb-02", "ledger-postgres-east"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def make_row(seed, n):
    k = h(seed, n)
    ct = CHANGE_TYPES[(k + n) % 4]
    cue = CUES[ct][(k // 7 + n) % 3]
    change_id = f"CHG-{1000 + (k % 9000)}"
    system = SYSTEMS[(k // 11) % len(SYSTEMS)]
    base = round(20 + (h(seed, n, "b") % 18000) / 100.0, 1)
    delta = round(((h(seed, n, "d") % 2000) - 600) / 10.0, 1)
    post = round(max(1.0, base + delta), 1)
    maxlat = round(base * (1.0 + (h(seed, n, "m") % 60) / 100.0 + 0.05), 1)
    errors = 0 if (h(seed, n, "e") % 3) else (h(seed, n, "e2") % 5)
    disc = 0 if (h(seed, n, "r") % 3) else (h(seed, n, "r2") % 7)
    style = (k // 3 + n) % 3
    if style == 0:
        text = (f"Change {change_id} on {system} is a {cue} for the test window. "
                f"Baseline p99 latency was {base} ms and post-change p99 latency was {post} ms. "
                f"The max allowed latency is {maxlat} ms. Errors observed: {errors}. "
                f"Row discrepancies: {disc}.")
    elif style == 1:
        text = (f"Test report: change_id {change_id}, target system {system}, type: {cue}. "
                f"baseline p99 {base} ms; post-change p99 {post} ms; threshold {maxlat} ms; "
                f"error count {errors}; row discrepancy count {disc}.")
    else:
        text = (f"DBA note for {system}: {cue} under ticket {change_id}. Latency before change "
                f"{base} ms, after change {post} ms, limit {maxlat} ms. We recorded {errors} errors "
                f"and {disc} row discrepancies.")
    facts = {
        "change_id": change_id,
        "target_system": system,
        "change_type": ct,
        "baseline_p99_latency_ms": base,
        "post_change_p99_latency_ms": post,
        "max_allowed_latency_ms": maxlat,
        "error_count": errors,
        "row_discrepancy_count": disc,
    }
    return {"id": f"d-s{seed}-t{TASK_SAMPLE}-{n:02d}", "sample_no": TASK_SAMPLE,
            "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        print(json.dumps(make_row(args.seed, n)))


if __name__ == "__main__":
    main()
