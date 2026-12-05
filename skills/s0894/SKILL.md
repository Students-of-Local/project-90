---
name: s0894
description: Validate a known intelligence report's claims against data from other sources and report each claim's status.
---

# Validate Known Intelligence (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

```
{"report_id": "<report id>", "overall_status": "validated|contradicted|unconfirmed|mixed", "corroborating_sources": <integer>, "claims": [{"claim_id": "<id>", "status": "validated|contradicted|unconfirmed", "source_id": "<source id>"}]}
```

## Steps

1. Copy the report id exactly as written, with its original capitalization.
2. For each claim, read the verdict cue in the input (`confirmed by`, `corroborated by`, `matches` mean validated; `contradicted by`, `refuted by`, `conflicts with` mean contradicted; `no mention`, `not addressed`, `unconfirmed` mean unconfirmed).
3. Copy the claim id and the source id exactly as written.
4. Set `corroborating_sources` to the count stated in the input. Write it as a plain integer.
5. Set `overall_status`: all claims validated gives `validated`; all contradicted gives `contradicted`; all unconfirmed gives `unconfirmed`; any other mix gives `mixed`.
6. Output the claims in the same order as the input.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not treat `unconfirmed` as `contradicted`; a claim that no source addresses is unconfirmed.
- Do not drop a claim or reorder claims.
- Do not write the count as a string; `3` is correct, `"3"` is wrong.

## Examples

### Example 1
Input: Report IR-7731. Claim C1 is confirmed by source S-204. Claim C2 is contradicted by source S-118. Three other sources were consulted.
Output:
{"report_id": "IR-7731", "overall_status": "mixed", "corroborating_sources": 3, "claims": [{"claim_id": "C1", "status": "validated", "source_id": "S-204"}, {"claim_id": "C2", "status": "contradicted", "source_id": "S-118"}]}

### Example 2
Input: Report OP-55 Northgate. Claim C1 is not addressed by source Harbor Supply Co. Two sources were consulted.
Output:
{"report_id": "OP-55", "overall_status": "unconfirmed", "corroborating_sources": 2, "claims": [{"claim_id": "C1", "status": "unconfirmed", "source_id": "Harbor Supply Co"}]}
