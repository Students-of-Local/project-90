# country-code-normalize

## Output Format
```json
{
  "alpha2": "...",
  "alpha3": "...",
  "numeric": "..."
}
```

## Rules
1. Extract the `country_text` and `standard` fields from the input JSON.  
2. Map the provided `country_text` to an ISO 3166‑1 code using the official reference and documented variants.  
3. Use the exact alpha‑2, alpha‑3, and numeric strings from the reference; do not compute or guess values.  
4. If any required input field is missing, null, or empty, output the prescribed `{"status":"needs_more_data","missing":[...]}` JSON and stop.  
5. Otherwise, return the three‑field JSON with the normalized codes.

## Rules
- No markdown fences or extra prose when the output is a structured JSON block.  
- Do not add fields not present in the input.  
- Ensure the JSON is valid and contains only the keys `alpha2`, `alpha3`, and `numeric`.

## Send-Back Rule
When any required input field is absent, null, or empty, output the exact JSON object `{"status": "needs_more_data", "missing": [<missing field names>]}`; otherwise never send back and never abstain.

## Traps
- Do not wrap output in triple backticks.  
- Do not invent fields not in the input.  
- Do not omit required keys or add extra keys.

## Examples
### Example 1
Input: `{"context":"Origin #1716 — Origin country Macedonia","country_text":"Macedonia","standard":"iso3166_1"}`
Output: `{"alpha2":"MK","alpha3":"MKD","numeric":"807"}`

### Example 2
Input: `{"context":"Customs #36485 — Origin country DR Congo","country_text":"DR Congo","standard":"iso3166_1"}`
Output: `{"alpha2":"CD","alpha3":"COD","numeric":"180"}`

### Example 3
Input: `{"context":"Origin #39757 — Destination: Czechia","country_text":"Czechia","standard":"iso3166_1"}`
Output: `{"alpha2":"CZ","alpha3":"CZE","numeric":"203"}`

### Example 4
Input: `{"context":"Vendor #62853 — Destination: Egypt","country_text":"Egypt","standard":"iso3166_1"}`
Output: `{"alpha2":"EG","alpha3":"EGY","numeric":"818"}`

### Example 5
Input: `{"context":"KYC #9264 origin U.A.E.","country_text":"U.A.E."}`
Output: `{"status":"needs_more_data","missing":["standard"]}`

### Example 6
Input: `{"context":"KYC #57719 origin Timor-Leste","country_text":"Timor-Leste"}`
Output: `{"status":"needs_more_data","missing":["standard"]}`
