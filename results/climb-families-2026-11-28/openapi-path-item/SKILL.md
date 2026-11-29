# openapi-path-item

## Output Format
```json
{
  "openapi": "3.1.1",
  "info": {
    "title": "Generated API",
    "version": "1.0.0"
  },
  "paths": {}
}
```

## Rules
1. Extract all required input fields from the provided JSON.
2. Validate each required field exists, is non‑empty, and is correctly typed.
3. Build the OpenAPI schema by mapping route specifications to the appropriate OpenAPI constructs.
4. Ensure deterministic output: no extra prose, no markdown fences, and exact JSON structure.

## Send-Back Rule
When any required input field is absent, null, or empty, output the exact JSON object `{"status": "needs_more_data", "missing": [<missing field names>]}`; otherwise never send back and never abstain.

## Traps
- Do not wrap output in triple‑backticks.
- Do not invent fields not present in the input.
- Include all required top‑level keys (`openapi`, `info`, `paths`) even if empty.

## Examples
### Example 1
Input: `{"context": "test", "route_spec": "GET /api", "openapi_version": "3.1.1"}`

Output: `{"openapi": "3.1.1", "info": {"title": "Generated API", "version": "1.0.0"}, "paths": {}}`

### Example 2
Input: `{"context": "test", "route_spec": "POST /api/items", "openapi_version": "3.1.1", "params": {"name": "required_string"}}`

Output: `{"openapi": "3.1.1", "info": {"title": "Generated API", "version": "1.0.0"}, "paths": {"/api/items": {"post": {"summary": "POST /api/items", "responses": {"200": {"description": "HTTP 200 response"}, "400": {"description": "HTTP 400 response"}}}}`

### Example 3
Input: `{"context": "test", "route_spec": "GET /resource", "openapi_version": "3.1.1"}`

Output: `{"status": "needs_more_data", "missing": ["openapi_version"]}`
