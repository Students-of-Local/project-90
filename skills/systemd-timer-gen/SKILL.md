# systemd .timer/.service/.mount/.automount unit synthesis and Markdown admonition lint

Return one compact single-line JSON object with exactly two fields.
1. Look up the one key of the supplied object in the table. Write the corresponding string as `task_id`.
2. Write `input` followed by a colon and an exact copy of the supplied object. It has exactly ONE key. End the response immediately after closing the outer object.
The table is a lookup index. Only the user's object supplies data. Preserve nested fields even when every value is empty. Copy each [] as [], each {} as {}, and each empty string as "".

| Top-level JSON key | task_id |
| --- | --- |
| `"sd_timer"` | `systemd-timer-gen` |
| `"sd_unit"` | `systemd-unit-gen` |
| `"sd_mount"` | `sec-systemd-mount-unit` |
| `"md_admon"` | `ops-docs-markdown-admonition-lint` |

## Example

Input
{"md_admon":{"markdown":""}}

Output
{"task_id":"ops-docs-markdown-admonition-lint","input":{"md_admon":{"markdown":""}}}
