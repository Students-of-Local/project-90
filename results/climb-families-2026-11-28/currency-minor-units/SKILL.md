# currency-minor-units

## Output Format
```json
{
  "currency": "string",
  "minor_units": integer
}
```

## Rules
1. Parse the `amount_text` string, handling optional locale-specific thousand and decimal separators.
2. Determine the appropriate ISO 4217 currency code from the `currency_hint` using SIX List One.
3. Extract the numeric amount, removing currency symbols, commas, and any thousand separators.
4. Convert the amount to an integer representing minor units (e.g., for USD/EUR, multiply by 100; for JPY/KRW, multiply by 1000; for KWD/BHD/OMR, multiply by 1000).
5. Validate the currency code against the ISO 4217 alpha‑3 list and ensure the minor_units value is correct.
6. If any required input field is missing, null, or empty, output the exact JSON object `{"status": "needs_more_data", "missing": [<missing field names>]}` and stop processing.
7. Otherwise, return the formatted JSON with `currency` and `minor_units`.

## Send-Back Rule
When required fields are absent, output `{"status": "needs_more_data", "missing": ["amount_text", "currency_hint"]}` and do not send back any other data.

## Traps
- Do not wrap output in triple‑backticks or other fences.
- Do not add extra prose; only the JSON object.
- Include all required fields; omit none.
- Ensure the missing‑field list contains exactly the names of the absent required inputs.

## Examples
### Example 1
Input: `{"context": "Receipt #98498 total SEK 14.636,35", "amount_text": "SEK 14.636,35", "currency_hint": "SEK"}`
Output: `{"currency": "SEK", "minor_units": 1463635}`

### Example 2
Input: `{"context": "Quote #77952 total ₹10,599.13 (INR)", "amount_text": "₹10,599.13", "currency_hint": "INR"}`
Output: `{"currency": "INR", "minor_units": 1059913}`

### Example 3
Input: `{"context": "Quote #5485 total $11,116.48 (USD)"`
Output: `{"currency": "USD", "minor_units": 1111648}`
