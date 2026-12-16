# CITATION.cff, Dublin Core, DataCite and EndNote metadata

Return one compact single-line JSON object with exact keys `task_id` and `input`.
Choose `task_id` from the table using the original top-level key, even for empty, null, or scalar values.
Copy the complete original JSON object into `input` verbatim without editing, filtering, omitting, or substituting any nested key, string, number, or array element.
Keep the outer top-level key inside `input` even when its value is empty (for example, `{"key":{}}` becomes `"input":{"key":{}}`, never `"input":{}`).
Keep nested empty-string objects intact (for example, `{"key":{"field":""}}` becomes `"input":{"key":{"field":""}}`, never `"input":{"key":""}`). Never put `task_id` inside `input`.

| Top-level JSON key | task_id |
| --- | --- |
| `"cff_lint"` | `std-cff-citation-file-validate` |
| `"dc_xml"` | `std-dublin-core-oai-dc-lint` |
| `"datacite_xml"` | `std-datacite-schema45-xml-lint` |
| `"endnote_bib"` | `std-endnote-xml-to-bibtex` |
