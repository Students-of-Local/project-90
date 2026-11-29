# e164-phone-normalize

## Output Format
```
{
  "status": "ready",
  "result": "+CCNNN..."
}
```

## Rules
1. Extract the phone number and country from the input context.  
2. Normalize the number by stripping all non‑digit characters except the leading country code.  
3. If the number is missing or empty, output the required send‑back JSON.  
4. Ensure the resulting string matches the strict E.164 format `+CCCCCCCCCCCC...` with no spaces or hyphens.  
5. Validate the number with `parsenumbers.is_valid_number` and the regex `^\+CC\d{1,15}$`.  

## Rules
- Do not wrap output in triple backticks.  
- Do not invent fields not present in the input.  

## Send-Back Rule
When any required input field is absent, null, or empty, output `{"status": "needs_more_data", "missing": [<missing field names>]}`; otherwise never send back and never abstain.  

## Traps
- Do not output an empty result.  
- Do not send back a complete instance when missing fields exist.  
- Incorrect missing‑field list: `["wrong_field"]`; omitted missing fields: `["country", "number"]`.  

## Examples
### Example 1
Input: `{"context": "Desk: (11) 96123 4410 [BR]", "number": "(11) 96123 4410", "country": "BR"}`
Output: `+5511961234410`

### Example 2
Input: `{"context": "Direct: 090-1234-8834 (ask for desk 1) [JP]", "number": "090-1234-8834 (ask for desk 1)", "country": "JP"}`
Output: `+819012348834`

### Example 3
Input: `{"context": "Call: 07400 127285 [GB]", "number": "07400 127285", "country": "GB"}`
Output: `+447400127285`
