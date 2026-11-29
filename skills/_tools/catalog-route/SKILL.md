---
name: catalog-route
description: Deterministic Exact-Key + BM25 catalog router tool instruction (no small-model neural routing claim).
---

# Project 90 Catalog Route Tool (Tool Skill — Not a Certified Task Skill)

Project 90 uses a **deterministic Exact-Key + Okapi BM25 router** as the default catalog router (small-model neural routing with LFM3-1.7B degraded sealed top-1 accuracy from 62.5% to 47.5% and is recorded as a negative result).

## Steps

1. Query the deterministic router with the task name, entry id, synonym, or short task description:
   `p90 route "<task description>" -k 5 --json`
2. Resolution order (fully deterministic, zero LLM calls):
   - **Exact normalized key match** on entry `id`, `job_kind.name`, or an unambiguous declared synonym/alias returns that entry immediately (`match_type: "exact_id" | "exact_name" | "exact_synonym"`).
   - Otherwise **Okapi BM25** returns the top-$k$ candidates with a dev-calibrated `no_match` threshold (`match_type: "bm25"` or `"no_match"`).
3. If `decision` is `"no_match"`, stop and treat the request as out-of-catalog.
4. Otherwise inspect the selected entry's full contract via `p90 catalog show <decision>` before running it.
