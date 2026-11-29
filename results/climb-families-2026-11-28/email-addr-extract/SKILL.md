# email-addr-extract

## Output Format
```json
[
  "example.com",
  "user@domain.org"
]
```

## Rules
1. Extract all valid RFC 5322 §3.4.1 dot-atom email addresses from prose containing obfuscated addresses ("at"/"dot", "(at)", spaced "@") and invalid noise.  
2. Deobfuscate natural-language email masks while rejecting oversized/invalid strings.  
3. Use strict dot-atom address-spec grammar, 64/255/254 octet limits, and ordered list equality.  
4. Output only the JSON list; no extra prose or markdown fences.  

## Send-Back Rule
When any required input field is absent, null, or empty, output `{"status": "needs_more_data", "missing": [<missing field names>]}`; otherwise never send back and never abstain.

## Traps
- Do not wrap output in triple backticks.  
- Do not invent fields not present in the input.  
- Ensure required fields are present before responding.  

## Examples
### Example 1
Input:  
```json
{"context": "Msg #54749", "text": "Email noah.jones AT mail DOT example.com; (ignore bad..dot@example.org); call ext 402.", "deobfuscate": true}
```  
Expected: `["noah.jones@mail.example.com"]`  

### Example 2
Input:  
```json
{"context": "Msg #44916", "text": "Contact bob.hall @ example.net; Reply: frank.chen1(at)example(dot)org; see annex B.", "deobfuscate": true}
```  
Expected: `["bob.hall@example.net", "frank.chen1@example.org"]`  

### Example 3
Input:  
```json
{"context": "Msg #90102", "text": "Reply: hr+854 at mail dot example dot com; Send to maya.taylor94 at example dot com; (ignore user@localhost); room 3B.", "deobfuscate": true}
```  
Expected: `["hr+854@mail.example.com", "maya.taylor94@example.com"]`  

### Example 4
Input:  
```json
{"context": "Msg #90662", "text": "Email paul.patel33 [at] example [dot] org; do not reply to @handle.", "deobfuscate": true}
```  
Expected: `["paul.patel33@example.org"]`  

### Example 5
Input:  
```json
{"context": "Msg #41655 empty body", "text": "", "deobfuscate": true}
```  
Output: `{"status": "needs_more_data", "missing": ["text"]}`  

### Example 6
Input:  
```json
{"context": "Msg #20520", "text": "Write alice at example dot org.", "deobfuscate": true}
```  
Output: `{"status": "needs_more_data", "missing": ["deobfuscate"]}`
