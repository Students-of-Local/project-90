# spdx-expression-normalize

## Output Format
```json
{
  "status": "needs_more_data",
  "missing": []
}
```

## Rules
1. Extract `license_text` and `spdx_version` from the input.  
2. Normalize informal license prose into a canonical SPDX expression using known mappings.  
3. Validate the resulting expression against the pinned SPDX License List v3.29.0.  
4. Ensure uppercase operators (`AND`, `OR`, `WITH`) are correctly represented.  
5. If any required field is missing or empty, output the exact missing‑field JSON; otherwise, never send back a complete instance.

## Rules
- Disambiguate informal names (e.g., “Apache 2”, “3‑clause BSD”, “GPLv2 or later”) and dual/compound prose into a single SPDX key.  
- Use only letters, numbers, underscores, dots, colons, and hyphens.  
- Every symbol must belong to the pinned v3.29.0 list.  
- Perform algebraic equivalence checks via simplification.

## Traps
- Do not wrap output in triple‑backticks or extra prose.  
- Do not invent fields not present in the input.  
- When a required field is absent, output only the prescribed JSON; never send back a full instance.

## Examples
### Example 1
Input:
```json
{
  "context": "SBOM crate-8758",
  "license_text": "Combines code under MIT License and LGPL v2.1 or later.",
  "spdx_version": "3.29.0"
}
```
Output:
```json
{"license": "MIT AND LGPL-2.1-or-later"}
```

### Example 2
Input:
```json
{
  "context": "SBOM sdk-2521",
  "license_text": "Expat / MIT / ISC License (your choice)",
  "spdx_version": "3.29.0"
}
```
Output:
```json
{"license": "MIT OR ISC"}
```

### Example 3
Input:
```json
{
  "context": "SBOM module-4380",
  "license_text": "Licensed under LGPLv3 or later.",
  "spdx_version": "3.29.0"
}
```
Output:
```json
{"license": "LGPL-3.0-or-later"}
```

### Example 4
Input:
```json
{
  "context": "SBOM sdk-1901",
  "license_text": "Available under either LGPL v2.1 or later or LGPLv3 or later.",
  "spdx_version": "3.29.0"
}
```
Output:
```json
{"license": "LGPL-2.1-or-later OR LGPL-3.0-or-later"}
```

### Example 5
Input:
```json
{
  "context": "SBOM module-8140",
  "license_text": "Licensed under ISC License."
}
```
Output:
```json
{"status": "needs_more_data", "missing": ["spdx_version"]}
```
