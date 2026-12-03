import argparse
import hashlib
import json
import sys

JOB_NAMES = ["Nightly-Core", "Weekly-Archive", "Hourly-Delta", "Month-End-Full", "Edge-Sync"]
TARGETS = ["NAS-Vault-2", "TAPE-LIB-7", "S3-COLD-EAST", "BKP-ARRAY-3", "VAULT-DR-01"]
SYSTEMS = ["FILE-SRV-04", "DB-SRV-02", "MAIL-01", "APP-SRV-09", "HR-FS-11", "WEB-03", "ERP-DB-05", "DC-02"]
STATUS_CUES = {
    "success": ["completed", "succeeded", "ok"],
    "partial": ["partially completed", "partial"],
    "failed": ["failed", "error"],
}
STATUSES = ["success", "partial", "failed"]


def h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def fmt_size(v, n):
    # alternate thousands commas for large values
    if v >= 1000 and n % 2 == 0:
        whole = int(v)
        frac = round(v - whole, 2)
        s = f"{whole:,}"
        if frac:
            s += ("%.2f" % frac)[1:]
        return s + " GB"
    s = ("%.2f" % v).rstrip("0").rstrip(".")
    return s + " GB"


def make_row(seed, n, sample_no):
    k = h(f"{seed}-{n}")
    job = JOB_NAMES[k % len(JOB_NAMES)]
    target = TARGETS[(k // 7) % len(TARGETS)]
    count = 2 + (k // 13) % 4
    systems = []
    base = (k // 17)
    for i in range(count):
        sysname = SYSTEMS[(base + i * 3) % len(SYSTEMS)]
        if sysname in [s["system"] for s in systems]:
            sysname = sysname + "-B"
        st = STATUSES[(base + i) % 3]
        # sizes in tenths of GB, deterministic
        sz_tenths = (h(f"{seed}-{n}-{i}") % 9000) + 5
        if st == "failed":
            size = 0.0
        else:
            size = round(sz_tenths / 10.0, 2)
        systems.append({"system": sysname, "status": st, "size_gb": size})
    if all(s["status"] == "failed" for s in systems):
        systems[0]["status"] = "success"
        systems[0]["size_gb"] = 88.5
    # build input text
    lines = []
    style = n % 3
    if style == 0:
        lines.append(f"Backup job log for {job} writing to {target}.")
    elif style == 1:
        lines.append(f"Job: {job} | Destination: {target}")
    else:
        lines.append(f"Network backup run report. Target {target}. Job name {job}.")
    for i, s in enumerate(systems):
        cue = STATUS_CUES[s["status"]][(i + n) % len(STATUS_CUES[s["status"]])]
        size_txt = fmt_size(s["size_gb"], n + i)
        if style == 0:
            lines.append(f"- Source {s['system']}: {cue}, backed up {size_txt}.")
        elif style == 1:
            lines.append(f"  {s['system']} | status {cue} | volume {size_txt}")
        else:
            lines.append(f"Host {s['system']} result was {cue} with {size_txt} of data transferred.")
    text = "\n".join(lines)
    facts = {
        "job_name": job,
        "target": target,
        "sources": systems,
    }
    return {
        "id": f"d-s{seed}-t{sample_no}-{n:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    sample_no = 345
    seen = set()
    out = []
    n = 0
    while len(out) < args.per_task:
        row = make_row(args.seed, n, sample_no)
        key = row["input"]
        if key not in seen:
            seen.add(key)
            out.append(row)
        n += 1
    for row in out:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
