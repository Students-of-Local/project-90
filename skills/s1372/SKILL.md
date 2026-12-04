---
name: s1372
description: Read a plating line production schedule and report the setup needed for each job and whether the bath changes from the previous job on that machine.
---

# Plating Setups From Production Schedule (Project 90)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

```
{"machine_id": "<machine>", "setups": [{"job_no": "<job>", "bath": "<bath>", "setup_change": "<change>"}]}
```

- `machine_id`: copy the machine name character for character with its original capitalization, for example `Line PL-4`.
- `setups`: one entry per job, in the same order as the schedule rows.
- `job_no`: copy the job number character for character.
- `bath`: one of `zinc`, `nickel`, `chrome`, `copper`.
- `setup_change`: one of:
  - `first_job`: this is the first job on the machine.
  - `bath_change`: the bath differs from the previous job's bath.
  - `none`: the bath is the same as the previous job's bath.

## Steps

1. Copy the machine name exactly as written in the schedule.
2. Walk the job rows in the order they appear. Record job number and bath for each row.
3. For the first row, set `setup_change` to `first_job`.
4. For each later row, compare its bath with the bath of the row just before it. Different bath means `bath_change`; same bath means `none`.
5. Do not compare batch quantities or part families to decide setup change. Only the bath decides.
6. Check the JSON: keys are exactly `machine_id` and `setups`, every entry has exactly `job_no`, `bath`, `setup_change`.

## Reading the Schedule

- Bath names may appear as `zinc bath`, `Zn bath`, `nickel`, `Ni bath`, `chrome bath`, `Cr bath`, `copper bath`, or `Cu bath`. Map each to its enum value.
- The batch quantity is not part of the output, so you may ignore it. Do not change any other figure.
- Rows may come in a table, a list, or a line-by-line format. Treat each job row the same way.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not compare part families. Two jobs of the same family can need a bath change, and two different families can share one bath.
- Do not reorder jobs by start time. Keep the schedule order.
- Do not use `none` for the first job on a machine. The first job is always `first_job`.
- Do not copy the machine name in lowercase or with spaces removed.

## Examples

### Example 1
Input:
Machine: Line PL-4
J-2201 Harbor Bracket zinc bath 1200 06:30
J-2202 Quill Hinge nickel bath 450 11:00
J-2203 Quill Hinge nickel bath 300 15:45
Output:
{"machine_id": "Line PL-4", "setups": [{"job_no": "J-2201", "bath": "zinc", "setup_change": "first_job"}, {"job_no": "J-2202", "bath": "nickel", "setup_change": "bath_change"}, {"job_no": "J-2203", "bath": "nickel", "setup_change": "none"}]}

### Example 2
Input:
Machine: Line PL-9
J-3010 Sable Clip Cu bath 2,000 05:00
J-3011 Sable Clip Cu bath 2,000 09:15
J-3012 Ferro Pin Cr bath 800 13:30
Output:
{"machine_id": "Line PL-9", "setups": [{"job_no": "J-3010", "bath": "copper", "setup_change": "first_job"}, {"job_no": "J-3011", "bath": "copper", "setup_change": "none"}, {"job_no": "J-3012", "bath": "chrome", "setup_change": "bath_change"}]}
