# iso8601-duration

## Output Format
```json
{
  "status": "complete",
  "output": "P4DT6H15M"
}
```

## Rules
1. Parse `duration_text` and `unit_policy`.  
2. Convert English words (e.g., "two", "half") and fractional durations into numeric components.  
3. Normalize to canonical ISO 8601 (largest unit, no zero components).  
4. If either required field is missing or empty, output the exact missing‑field JSON.  
5. Never send back a partial instance; only return a full result or the missing‑field JSON.

## Rules
- Accept only `duration_text` and `unit_policy`.  
- Use the `unit_policy` to decide whether to keep the original unit or convert to the largest supported unit.  
- Ensure the resulting duration string contains no zero components (e.g., "02" → omitted).  
- Follow RFC 3339 ABNF for valid duration syntax.

## Send-Back Rule
When any required input field is absent, null, or empty, output `{"status": "needs_more_data", "missing": [<missing field names>]}`; otherwise never send back and never abstain.

## Traps
- Do not wrap output in triple‑backticks or code fences.  
- Do not invent fields not present in the input.  
- Do not return a partial result when all inputs are present.

## Examples
### Example 1
Input: `{"context": "Hold #6520: 102 hours 15 min", "duration_text": "102 hours 15 min", "unit_policy": "canonical_largest"}`
Output: `P4DT6H15M`

### Example 2
Input: `{"context": "Hold #34570: 5 yrs, 6 mo, 18 d", "duration_text": "5 yrs, 6 mo, 18 d", "unit_policy": "canonical_largest"}`
Output: `P5Y6M18D`

### Example 3
Input: `{"context": "Timeout #53787: 64 hours 30 min", "duration_text": "64 hours 30 min", "unit_policy": "canonical_largest"}`
Output: `P2DT16H30M`

### Example 4
Input: `{"context": "Job #60828: 55 hours", "duration_text": "55 hours", "unit_policy": "canonical_largest"}`
Output: `P2DT7H`

### Example 5
Input: `{"context": "Job #3253: unspecified"}`
Output: `{"status": "needs_more_data", "missing": ["duration_text", "unit_policy"]}`
