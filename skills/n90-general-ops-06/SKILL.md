---
name: n90-general-ops-06
description: Route engineering survey, site-plan, CAD/drafting, solar single-line, and building-code memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N90 General Ops 06

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | `fields` |
| --- | --- | --- |
| Analyze control or survey data to ensure adherence to project specifications or land survey standards | `onet-16299-analyze-control-survey-data-adherence` | `closures_mm, max_mm` |
| Assess the quality of control data to determine the need for additional survey data for engineering, construction | `onet-16300-assess-quality-control-data-need` | `point_count, min_points, gaps` |
| Determine orientation of tracts of land | `onet-16301-orientation-tracts-land-position-boundaries` | `azimuth_deg` |
| Create electrical single-line diagrams, panel schedules, or connection diagrams for solar electric systems | `onet-16572-create-electrical-single-diagrams-panel` | `string_watts, inverter_w` |
| Prepare graphic representations or drawings of proposed plans or designs | `onet-18470-prepare-graphic-representations-drawings-proposed` | `sheet_ids` |
| Prepare site plans, specifications, or cost estimates for land development | `onet-20370-prepare-site-plans-specifications-cost` | `line_costs_c, contingency_pct` |
| Analyze data on conditions such as site location, drainage | `onet-20371-analyze-data-conditions-site-location` | `slope_pcts, min_drain_pct` |
| Prepare conceptual drawings, graphics | `onet-20381-prepare-conceptual-drawings-graphics-visual` | `views, has_scale` |
| Prepare scale drawings or architectural designs, using computer-aided design or other tools | `onet-20479-prepare-scale-drawings-architectural-designs` | `scale_denom, sheet_mm` |
| Create three-dimensional or interactive representations of designs, using computer-assisted design software | `onet-20488-create-three-dimensional-interactive-representati` | `tri_counts, budget_tris` |
| Produce three-dimensional models, using computer-aided design (CAD) software | `onet-20964-produce-three-dimensional-models-computer` | `parts_mm, max_mm` |
| Produce drawings, using computer-assisted drafting systems (CAD) or drafting machines, or by hand | `onet-21917-produce-drawings-computer-assisted-drafting` | `layers, req_layers` |
| Draft plans and detailed drawings for structures, installations, and construction projects | `onet-21918-draft-plans-detailed-drawings-structures` | `spans_cm, max_span_cm` |
| Analyze building codes, by-laws, space and site requirements | `onet-21920-analyze-building-codes-laws-space` | `setback_ft, min_setback_ft` |
| Determine procedures and instructions to be followed | `onet-21929-instructions-followed-according-design-specificat` | `steps` |
| Determine quality, cost, strength, and quantity of required materials, and enter figures on materials lists | `onet-21933-quality-cost-strength-quantity-required` | `unit_qtys, unit_costs_c` |
| Create freehand drawings and lettering to accompany drawings | `onet-21935-create-freehand-drawings-lettering-accompany` | `callouts, min_callouts` |
| Draft working drawings, wiring diagrams, wiring connection specifications | `onet-21945-draft-working-drawings-wiring-diagrams` | `circuits, max_circuits` |
| Assemble documentation packages and produce drawing sets to be checked by an engineer or an architect | `onet-21946-assemble-documentation-packages-produce-drawing` | `docs_ready, docs_req` |
| Determine the order of work and the method of presentation, such as orthographic or isometric drawing | `onet-21964-order-method-presentation-orthographic-isometric` | `method, view_count` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore the Subject title and lead-in text when choosing field keys. Extract only explicit bullet lines (key before `:`, value strictly after `: `).
3. Include ONLY keys that have an explicit `- key:` bullet in the memo. Omit every absent key completely (never write `""`, `null`, `0`, or `false` for an absent key). If zero bullets appear, output `"fields":{}`.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted bullet text (including pipe-separated numbers like `"10|20|30"`) -> copy characters strictly INSIDE the quotes as ONE JSON text value (preserve every `|` verbatim, one pair of quotes ONLY, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
