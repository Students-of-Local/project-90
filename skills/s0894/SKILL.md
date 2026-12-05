---
name: s0894
description: Validate each claim in a known intelligence report against independent source records and label it corroborated, contradicted, or unverifiable.
---

# Validate Known Intelligence Against Independent Sources (s0894)

## Output Format

Reply with one JSON object only. No markdown fences, no prose.

```
{"report_id": "<report id copied exactly>", "claims": [{"claim_id": "<label>", "status": "corroborated|contradicted|unverifiable", "supporting_source_count": <integer>, "contradicting_source_count": <integer>}], "overall_status": "validated|partially_validated|not_validated"}
```

## Steps

1. Copy the report id exactly as written.
2. For each claim in the report, in order, find every source observation with the same subject and the same assertion kind.
3. Compare the observed value with the stated value. Same value (ignoring only case and surrounding spaces): count it as supporting. Different value: count it as contradicting.
4. Set the claim status:
   - supporting count > 0 and contradicting count = 0: `corroborated`.
   - contradicting count > 0: `contradicted`.
   - both counts are 0: `unverifiable`.
5. Set overall status:
   - all claims corroborated: `validated`.
   - no claim corroborated: `not_validated`.
   - otherwise: `partially_validated`.
6. Keep the claims in the report order. Do not add claims. Do not drop claims.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not treat a source with a different subject as support.
- Do not count a source observation of a different assertion kind.
- Do not use the reliability rating to change a status; it is for your reasoning only.
- Numbers: keep every digit. `11 containers` is the value `11`.

## Examples

### Example 1
Report `IR-2291`, claim `C1` says Harbor Supply Co located at Pier 9. Harbor Camera 4 observes Harbor Supply Co located at Pier 9. One support, zero contradictions: corroborated.

Output:
{"report_id": "IR-2291", "claims": [{"claim_id": "C1", "status": "corroborated", "supporting_source_count": 1, "contradicting_source_count": 0}], "overall_status": "validated"}

### Example 2
Claim `C2` says 14 containers. Port Manifest Extract observes 11 containers. Zero support, one contradiction: contradicted.

Output:
{"report_id": "IR-2291", "claims": [{"claim_id": "C2", "status": "contradicted", "supporting_source_count": 0, "contradicting_source_count": 1}], "overall_status": "not_validated"}
