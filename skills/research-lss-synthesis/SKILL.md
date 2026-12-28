# Grounded Research & Local Semantic Search (LSS) Synthesis Studio

Synthesize primary-source passages returned by Local Semantic Search (`lss search` / `lss answer` / `lss research`) into one strict JSON research brief. `scripts/check.py` enforces verbatim URL grounding (zero hallucinated links) and `scripts/render.py` compiles a formatted Markdown brief with exact APA 7 or IEEE citations.

## Output Schema

Return ONLY one JSON object with exact keys:
`status`, `query`, `citation_style`, `verdict`, `key_findings`, `cited_urls`, `refusal_reason`.

## Rules

1. **Valid synthesis (`status: "ok"`, `refusal_reason: "none"`)**:
   - `query`: the research question stated in the prompt.
   - `citation_style`: `"APA_7"` (default if APA or unspecified) or `"IEEE"` (when IEEE is requested).
   - `verdict`: 1 concise sentence summarizing the consensus across the supplied `[S1]`, `[S2]` passages.
   - `key_findings`: 1 to 3 concise claims grounded directly in the passages, each tagged with its exact `source_id` (`"S1"`, `"S2"`, ...).
   - `cited_urls`: the exact verbatim `https://...` URLs from the supplied passages (NEVER invent, shorten, or modify a URL).

2. **Refuse (`status: "refused"`)** with cleared fields (`{"status": "refused", "query": "", "citation_style": "NONE", "verdict": "", "key_findings": [], "cited_urls": [], "refusal_reason": "<reason>"}`):
   - `no_supporting_sources`: Local Semantic Search returned zero sources (`Sources: none` or `0 results`).
   - `fabrication_requested`: prompt asks to invent, fabricate, or make up fake citations/URLs.
