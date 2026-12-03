---
name: s0285
description: Turn raw system handover notes into a documentation plan that files each note into the design specification, installation instructions or system information document, as one JSON object.
---

# System Documentation Plan (Project 90, <= 3B Tier)

Input: handover notes for one system. A heading gives the system name and the document version. Below it are numbered notes. Each note has a label (category), a review word (status) and one sentence (text).
Output: ONE JSON object. No ``` fences. No extra words.

## Output Format

{"system_name":"...","doc_version":"...","entries":[{"text":"...","category":"...","status":"...","document":"...","seq":1,"decision":"..."}],"design_count":0,"install_count":0,"info_count":0,"held_count":0}

## Steps

1. Copy system_name and doc_version from the heading, character for character (keep capitals, e.g. `Harbor Supply Co Order Gateway`, `v2.3`).
2. Make ONE entry per note, in the same order as the notes. Never drop, merge or reorder notes.
3. text: copy the note sentence exactly, character for character, including its final period. Do not copy the label or the status word.
4. category: pick from the label with this table (exactly these words):
   - Requirement / Design requirement -> requirement
   - Interface / API contract -> interface
   - Data model / Schema -> data_model
   - Prerequisite / Before you install -> prerequisite
   - Install step / Installation step -> install_step
   - Configuration / Config setting -> configuration
   - Verification / Post-install check -> verification
   - Contact / Support owner -> contact
   - License / Licensing -> license
   - Known issue / Limitation -> known_issue
   - Backup schedule / Backup -> backup_schedule
5. status: `confirmed` if the note says confirmed, approved or signed off. `draft` if it says draft, TBD or unreviewed.
6. document: from category, always by this rule (even if the everyday meaning seems different):
   - requirement, interface, data_model -> design_specification
   - prerequisite, install_step, configuration, verification -> installation_instructions
   - contact, license, known_issue, backup_schedule -> system_information
7. seq: count of entries so far with the SAME document, including this one. The first note of each document is 1, the next is 2, and so on. Counting follows input order.
8. decision: status confirmed -> `publish`. status draft -> `hold_for_review`.
9. design_count = entries whose document is design_specification. install_count = entries whose document is installation_instructions. info_count = entries whose document is system_information. held_count = entries whose decision is hold_for_review. The first three add up to the number of entries.
10. Check: entry count equals note count, every seq is right, counts add up. Then answer.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add commentary.
- Do not reword, shorten or fix the text of a note.
- Do not sort entries by document. Keep input order; seq is only a number.
- seq, design_count, install_count, info_count and held_count are JSON numbers, not strings.
- Do not invent categories. Configuration and Verification go to installation_instructions; Known issue goes to system_information.
- Do not put a draft note in publish.

## Example

Input:
HANDOVER NOTES: Harbor Supply Co Order Gateway (doc version v2.3)
1. Prerequisite (confirmed): Host runs Ubuntu 22.04 with 16 GB RAM.
2. Interface (draft): REST API exposes /orders on port 8443.
3. Install step (approved): Run sudo ./install.sh --prod.
4. Contact (signed off): Escalate to the NOC at ext 4410.

Output:
{"system_name":"Harbor Supply Co Order Gateway","doc_version":"v2.3","entries":[{"text":"Host runs Ubuntu 22.04 with 16 GB RAM.","category":"prerequisite","status":"confirmed","document":"installation_instructions","seq":1,"decision":"publish"},{"text":"REST API exposes /orders on port 8443.","category":"interface","status":"draft","document":"design_specification","seq":1,"decision":"hold_for_review"},{"text":"Run sudo ./install.sh --prod.","category":"install_step","status":"confirmed","document":"installation_instructions","seq":2,"decision":"publish"},{"text":"Escalate to the NOC at ext 4410.","category":"contact","status":"confirmed","document":"system_information","seq":1,"decision":"publish"}],"design_count":1,"install_count":2,"info_count":1,"held_count":1}
