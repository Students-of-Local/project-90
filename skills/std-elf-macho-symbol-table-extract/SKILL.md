# ELF/Mach-O nm symbols, SNMP MIB OIDs, IANA IPFIX IEs, ISO 286 fits and ISO 3166-2 lint

Return one compact single-line JSON object with exactly two fields.
1. Look up the one key of the supplied object in the table. Write the corresponding string as `task_id`.
2. Write `input` followed by a colon and an exact copy of the supplied object. It has exactly ONE key. End the response immediately after closing the outer object.
The table is a lookup index. Only the user's object supplies data. Preserve nested fields even when every value is empty. Copy each [] as [], each {} as {}, and each empty string as "".

| Top-level JSON key | task_id |
| --- | --- |
| `"bin_sym"` | `std-elf-macho-symbol-table-extract` |
| `"snmp_mib"` | `std-snmp-mib-oid-tree-extract` |
| `"ipfix_ie"` | `std-netflow-ipfix-ie-map` |
| `"iso286"` | `std-iso286-shaft-hole-fits` |
| `"iso3166_2"` | `std-iso3166-2-subdivision-lint` |

## Example

Input
{"ipfix_ie":{"template_id":407,"fields":[]}}

Output
{"task_id":"std-netflow-ipfix-ie-map","input":{"ipfix_ie":{"template_id":407,"fields":[]}}}
