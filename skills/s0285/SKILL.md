---
name: s0285
description: Turn an engineer's raw system handoff notes into a JSON documentation plan that files each note into the design specification, the installation instructions, or the other system information document.
---

# System Documentation Plan (Project 90, <= 3B Tier)

Input: handoff notes. A header line has the system name and release label. Then come tagged notes like `[E01] ...`.
Output: ONE JSON object. No ``` fences. No other text.

## Output Format

{
  "system": "<system name, copied exactly>",
  "release": "<release label, copied exactly>",
  "items": [
    {"entry_id": "<tag without brackets>", "document": "<document>", "section": "<section>"}
  ],
  "design_count": 0,
  "install_count": 0,
  "info_count": 0,
  "missing_documents": []
}

## Cue table (find the cue phrase in the note)

| cue phrase in the note | document | section |
|---|---|---|
| design decision, we decided, chosen because | design_specification | architecture |
| interface contract, API endpoint, message format | design_specification | interfaces |
| data model, table schema, record layout | design_specification | data_model |
| prerequisite, must be present before install | installation_instructions | before_you_begin |
| install step, run the installer, deploy the package | installation_instructions | procedure |
| configuration step, edit the config file, set the parameter | installation_instructions | procedure |
| verification step, smoke test, confirm after install | installation_instructions | post_install_checks |
| support contact, on-call owner, escalate to | system_information | contacts |
| capacity limit, sizing, maximum of | system_information | limits |
| known issue, workaround | system_information | troubleshooting |
| backup, restore procedure, recovery | system_information | operations |

The three documents are exactly: `design_specification`, `installation_instructions`, `system_information`.
If a note has two cues, use the first cue that appears in the note.
The subject of a note (what it is about) does not matter. Ignore it.

## Steps

1. Copy the system name from the header character for character, with capitals and all words (for example `Harbor Supply Co Order Gateway`). Do not add the release label to it.
2. Copy the release label exactly, with its leading `v` (for example `v2.4.1`).
3. Go through the notes from top to bottom. For EVERY note write one item, in the same order. Never skip, merge or reorder notes.
4. For each note: `entry_id` is the tag without brackets (`[E04]` becomes `E04`, copy its capitals and digits). Find its cue phrase in the table and copy that row's document and section.
5. Count the items per document: `design_count` = items with design_specification, `install_count` = items with installation_instructions, `info_count` = items with system_information. The three counts add up to the number of notes.
6. `missing_documents` lists each document whose count is 0, in this fixed order: design_specification, installation_instructions, system_information. If no count is 0, write `[]`.
7. Output the JSON object only.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanation.
- Do not invent sections or documents. Use only the names in the table.
- Do not keep brackets in entry_id.
- Do not drop a note because it seems minor. Every note gets an item.
- A `known issue` note goes to system_information, even if it mentions the install.
- A `configuration step` goes to installation_instructions / procedure, not to system_information.
- Counts are integers (`2`, not `"2"`).

## Examples

### Example 1
Input:
SYSTEM HANDOFF NOTES - Harbor Supply Co Order Gateway - release v2.4.1
[E01] We decided to put the billing queue in front of the ledger.
[E02] Interface contract for order intake: JSON over HTTPS.
[E03] Prerequisite: java 17 runtime on every host.
[E04] Install step: run the installer for the gateway package.
[E05] Known issue: slow first login; workaround is to retry.

Output:
{"system": "Harbor Supply Co Order Gateway", "release": "v2.4.1", "items": [{"entry_id": "E01", "document": "design_specification", "section": "architecture"}, {"entry_id": "E02", "document": "design_specification", "section": "interfaces"}, {"entry_id": "E03", "document": "installation_instructions", "section": "before_you_begin"}, {"entry_id": "E04", "document": "installation_instructions", "section": "procedure"}, {"entry_id": "E05", "document": "system_information", "section": "troubleshooting"}], "design_count": 2, "install_count": 2, "info_count": 1, "missing_documents": []}

### Example 2 (a document is empty)
Input:
Handoff - Quillon Depot Scheduler - v1.0.3
[A1] Install step: deploy the package to the job host.
[A2] Smoke test: confirm the job runner starts.
[A3] Support contact: night shift on-call owner.

Output:
{"system": "Quillon Depot Scheduler", "release": "v1.0.3", "items": [{"entry_id": "A1", "document": "installation_instructions", "section": "procedure"}, {"entry_id": "A2", "document": "installation_instructions", "section": "post_install_checks"}, {"entry_id": "A3", "document": "system_information", "section": "contacts"}], "design_count": 0, "install_count": 2, "info_count": 1, "missing_documents": ["design_specification"]}
