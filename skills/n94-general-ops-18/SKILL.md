---
name: n94-general-ops-18
description: Route health-ed, training, civic, case-record, AV power, tour ratio, wedding load-in, wine cellar, seating, Airbnb, turnover, benchmark, link-rot, GitHub health, SEO, JSON-LD, DOI, HN, CKAN, and OSM GeoJSON memos to 1 of 20 workflows.
---

# N94 General Ops 18

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Prepare and distribute health education materials | `onet-20236-prepare-distribute-health-education-reports` |
| Design and administer training programs for new employees and continuing education for existing employees | `onet-20237-design-administer-training-programs-new` |
| Organize or engage in interfaith, community, civic, educational | `onet-20749-organize-engage-interfaith-community-civic` |
| Maintain case history records and prepare reports | `onet-237-maintain-case-history-records-prepare` |
| Stage audio/lighting gear watt list to 20A circuit allocation plan | `event-av-power-load-check` |
| Rafting/zipline/guided-tour daily bookings CSV to guide ratio & waiver gate | `gov-trv-tour-guide-ratio-waiver` |
| Wedding/gala vendor contracts (florist, DJ, baker, photo) to load-in & pay .ics | `gov-trv-wedding-vendor-loadin-ics` |
| Restaurant wine-cellar bin-count CSV + POS bottle sales to par reorder & audit | `gov-trv-wine-cellar-par-corkage` |
| Guest list + table caps + keep-together/apart rules to valid seating CSV | `seating-table-assign-check` |
| Airbnb/VRBO payout CSV to gross, host-fee, cleaning & occupancy-tax tie | `str-airbnb-payout-tax` |
| Short-term rental booking CSV to same-day turnover cleaning .ics pack | `str-cleaner-turnover-ics` |
| Paper/blog benchmark text to normalized CSV | `benchmark-table-parse` |
| HTTP status check CSV to broken/redirected link repair plan | `bookmark-link-rot-triage` |
| GitHub repo API JSON to structured adoption & maintenance scorecard | `github-repo-health-card` |
| Raw HTML head to SEO/OG/JSON-LD audit JSON | `html-metadata-extract` |
| HTML JSON-LD blocks to Schema.org required-property audit | `jsonld-schema-validate` |
| Raw DOI list + CrossRef JSON payloads to valid, deduplicated BibTeX | `ops-web-doi-crossref-bibtex-sync` |
| Exported HN/Lobsters bookmark JSONL to deduplicated topic archive MD | `ops-web-hackernews-archive-index` |
| Municipal CKAN/Socrata metadata JSON to stale-refresh & license audit | `ops-web-open-data-ckan-catalog` |
| OSM GeoJSON feature export to winding order, WGS84 bounds & tag audit | `ops-web-osm-geojson-bbox-clip` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that exact `workflow` slug (read to the final words of the title).
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`, never add `\"` quotes, never drop duplicates, and never change letter case). Example: `- tags: "x|y|y"` -> `{"tags":"x|y|y"}`, `- p: "a/b"` -> `{"p":"a/b"}`.
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
