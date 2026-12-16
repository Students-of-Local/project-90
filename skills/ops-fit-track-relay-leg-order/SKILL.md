# Track Relay Order, Bowling Handicap Series & Roster Eligibility Suite (3 Standards)

Read the single-key JSON input object, identify its route key, and output ONLY one compact JSON object with `"handler"` and `"input"` copied verbatim. Do NOT compute results yourself; `scripts/render.py` computes the deterministic report and `scripts/check.py` verifies it independently.

## Routing Table

| Input top-level key | `handler` |
| --- | --- |
| `relay` | `ops-fit-track-relay-leg-order` |
| `bowl` | `ops-fit-bowling-handicap-series` |
| `roster` | `team-roster-eligibility` |

## Rules

1. Output ONLY `{"handler":"<exact-handler>","input":<verbatim-input-object>}` with no prose or markdown fences.
2. Copy `"input"` byte-for-byte with every key, string, CSV newline, integer, boolean, null, and array intact.
3. Never edit, summarize, or drop fields inside `"input"`, even when inputs are malformed or missing fields.

## Examples

Input:
`{"bowl":{"basis":210,"pct_bp":9000,"players":[{"id":"B1","team":"North","average":190,"games":[180,195,205]},{"id":"B2","team":"South","average":200,"games":[190,185,200]}]}}`

Output:
`{"handler":"ops-fit-bowling-handicap-series","input":{"bowl":{"basis":210,"pct_bp":9000,"players":[{"id":"B1","team":"North","average":190,"games":[180,195,205]},{"id":"B2","team":"South","average":200,"games":[190,185,200]}]}}}`

Input:
`{"roster":{"divisions":[{"id":"U14","born_from":"2012-01-01","born_through":"2013-12-31"}],"players":[{"id":"R9","team":"Blue","division":"U14","birth":"2012-08-20","waiver":true,"jersey":14}]}}`

Output:
`{"handler":"team-roster-eligibility","input":{"roster":{"divisions":[{"id":"U14","born_from":"2012-01-01","born_through":"2013-12-31"}],"players":[{"id":"R9","team":"Blue","division":"U14","birth":"2012-08-20","waiver":true,"jersey":14}]}}}`
