---
name: openapi-path-item
description: "Synthesize valid OpenAPI 3.1.1 document from prose route specification"
---

# openapi-path-item

- **Standard:** OpenAPI Specification (3.1.1 (openapi-spec-validator==0.9.0)) — https://spec.openapis.org/oas/v3.1.1.html
- **Certification variant:** `messy`
- **Checker:** `families/openapi-path-item/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `route_spec`
- `openapi_version`

## Model Role

Extracts nested parameter locations/requiredness and JSON requestBody schemas from prose route descriptions.

## Scope

Turn a prose route spec (HTTP method, path, path/query params with required flags, JSON requestBody required properties, and response status codes) into a schema-validated OpenAPI 3.1.1 JSON document.
