---
name: s0345
description: Summarize a network backup job log into per-source status, sizes and total backed-up volume.
---

# Back up network data (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys in this order: job_name, target, sources, total_gb.
- job_name and target: copy exactly as written in the log, original capitalization.
- sources: one object per source system, in log order: system, status, size_gb.
- status: one of success, partial, failed.
- size_gb: number in gigabytes.
- total_gb: sum of all size_gb values.
No markdown fences, no prose.

## Steps

1. Find the job name and the backup target. Copy them exactly.
2. For each source line, copy the system name exactly.
3. Map the result word: completed/succeeded/ok -> success; partially completed/partial -> partial; failed/error -> failed.
4. Copy the size as a number in GB. If the log gives a size in another unit, convert it.
5. total_gb is the sum of all size_gb values, rounded to two decimals.
6. Check the JSON before answering.

## Traps (Do Not Do These)

- Do not change capitalization of job or system names.
- Do not drop a source because it failed; include it with size_gb 0 if no data was written.
- Do not add sources that are not in the log.

## Examples

### Example 1
Input:
Job: Nightly-Core-01 target NAS-Vault-2
- FILE-SRV-04 completed 120.5 GB
- DB-SRV-02 partially completed 48.25 GB
- MAIL-01 failed 0 GB
Output:
{"job_name": "Nightly-Core-01", "target": "NAS-Vault-2", "sources": [{"system": "FILE-SRV-04", "status": "success", "size_gb": 120.5}, {"system": "DB-SRV-02", "status": "partial", "size_gb": 48.25}, {"system": "MAIL-01", "status": "failed", "size_gb": 0}], "total_gb": 168.75}
