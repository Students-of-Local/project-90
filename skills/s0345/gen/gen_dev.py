import argparse
import hashlib
import json
import sys

FAMILY_ID = "s0345"
SAMPLE_NO = 345
TASK_ID = "19004"
N_DEFAULT = 10

SOURCES = ["FS-NORTH-01", "FS-SOUTH-02", "DB-SALES-07", "NAS-HR-03", "FS-EAST-04", "SQL-FIN-11", "FS-WEST-06", "NAS-ENG-09"]
DESTS = ["VAULT-B2", "TAPE-LIB-1", "CLOUD-S3-EU", "NAS-BKP-5", "VAULT-C9", "OBJ-STORE-2"]
STATUS_CUES = {
    "success": ["completed", "success", "ok"],
    "partial": ["partial", "warnings"],
    "failed": ["failed", "error", "aborted"],
}
STATUSES = ["success", "partial", "failed"]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def make_row(seed, n):
    source = pick(SOURCES, seed, n, "src")
    dest = pick(DESTS, seed, n, "dst")
    status = STATUSES[n % 3]
    cue = pick(STATUS_CUES[status], seed, n, "cue")
    day = 1 + h(seed, n, "day") % 28
    month = 1 + h(seed, n, "mon") % 12
    hour = h(seed, n, "hr") % 24
    minute = h(seed, n, "min") % 60
    last_run = f"2026-{month:02d}-{day:02d} {hour:02d}:{minute:02d}"
    style = n % 4
    if style == 0:
        text = (f"Backup log export.\n"
                f"job | source | target | result | started\n"
                f"nightly-{n} | {source} | {dest} | {cue} | {last_run}\n"
                f"nightly-{n-1 if n else 0} | OLD-SRV-00 | TAPE-LIB-1 | ok | 2025-12-01 01:00")
    elif style == 1:
        text = (f"Scheduler report: the most recent run of the job copying {source} "
                f"into {dest} finished with status {cue} at {last_run}. Earlier runs are archived.")
    elif style == 2:
        text = (f"Packet: [1] job header, schedule daily 02:00. [2] run record: target {dest}, "
                f"share {source}, outcome {cue}, time {last_run}. [3] retention note: 30 days.")
    else:
        text = (f"Log line -- {last_run} -- backup of {source} to {dest} -- {cue} -- next run queued.")
    facts = {
        "source": source,
        "destination": dest,
        "status": status,
        "last_run": last_run,
    }
    return {
        "id": f"d-s{seed}-t{SAMPLE_NO}-{n:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, default=N_DEFAULT)
    args = ap.parse_args()
    for n in range(args.per_task):
        sys.stdout.write(json.dumps(make_row(args.seed, n)) + "\n")


if __name__ == "__main__":
    main()
