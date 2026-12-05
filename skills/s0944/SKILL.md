---
name: s0944
description: Assign each student on a housing roster to a room (or the waitlist) using the room list, one fixed rule chain, and output one JSON object.
---

# Assign Rooms to Students (Project 90, <= 3B Tier)

You get a residence-hall room list and a roster of students. The layout can be a table, CSV, bullets, an email or a spreadsheet paste. You answer with ONE JSON object. No ``` fences, no extra words.

## Output Format

{"assignments":[{"student":"<name>","room":<number>,"status":"assigned"},{"student":"<name>","room":0,"status":"waitlist"}]}

- One entry per student, in the SAME order as the roster. Never skip, add, sort or merge students.
- `student`: copy the name character for character (keep capitals, hyphens, accents, middle names).
- `room`: the room number, digits only (214, not "Rm 214"). Waitlisted student: `0`.
- `status`: `assigned` or `waitlist`. Nothing else. `room` is 0 if and only if status is `waitlist`.

## Step 1: Read the rooms

For every room write down: number, wing, beds, filled, accessible, floor.
- `filled` = beds already taken by current residents (columns like Filled, Occupied, Residents, Current).
- If the sheet gives "open" or "vacant" beds instead, filled = beds - open.
- wing: `women`, `men` or `inclusive` (all-gender / gender-inclusive wing).
  Careful: the word "Women's" contains "men's". Read the whole word. "Women's" is `women`, only plain "Men's" is `men`.
- accessible: `yes` if the room is marked accessible / ADA / step-free, else `no`.
- floor: `quiet` if marked quiet floor / quiet hours, else `standard`.
  Accessible and floor are two separate columns. The word "standard" in an accessibility column means `no`.
- Keep a counter `left` for each room: left = beds - filled.

## Step 2: Read the students

The roster order is the priority order. Handle students from the top to the bottom, one at a time.
For each student note:
- wing the student must live in: `women`, `men` or `inclusive`.
- accessible need: `yes` only if an accessible room is required / approved. Otherwise `no`.
- quiet preference: `quiet` if the student asks for a quiet floor. Otherwise `any`.

## Step 3: Pick a room for ONE student (do the steps in this order)

A. Start with all rooms whose wing equals the student's wing AND whose `left` is more than 0.
   (A room with left 0 is full. A men student never gets a women room, and so on. No exceptions.)
B. Accessible rule:
   - Student needs accessible = `yes`: keep ONLY rooms with accessible `yes`.
   - Student needs accessible = `no`: if any room left in the list has accessible `no`, drop the accessible `yes` rooms. If every remaining room is accessible, keep them all.
C. Floor rule:
   - Student quiet = `quiet`: if any room left in the list is a `quiet` floor, keep only those. If none is quiet, keep all.
   - Student quiet = `any`: if any room left in the list is a `standard` floor, keep only those. If none, keep all.
D. From what is left, take the room with the LOWEST room number (compare as numbers: 98 is lower than 102).
   Assign it, and subtract 1 from that room's `left`. The next students see the new `left`.
E. If the list is empty after step A or B, the student is `waitlist` with room 0, and no `left` changes.
   Do not relax the wing rule or the accessible-need rule to find a room.

## Step 4: Check before answering

- Same number of entries as students, same order.
- No room got more students than its starting `left`.
- Every name is copied exactly. Output is JSON only.

## Traps (Do Not Do These)

- Do not use alphabetical order or room order for students. Use the roster order.
- Do not put a non-accessible student in an accessible room when a non-accessible room is available.
- Do not forget to subtract 1 from `left` after each assignment.
- Do not use the hall name or floor as part of `room`.
- Do not write ``` fences or notes.

## Example

Input:
Hall room list
Room | Wing | Beds | Filled | Accessible | Floor
101 | Women's | 2 | 1 | yes | standard
102 | Women's | 2 | 0 | no | quiet
103 | Women's | 3 | 3 | no | standard
201 | Men's | 2 | 0 | no | standard
202 | Men's | 2 | 1 | no | quiet
301 | all-gender | 2 | 0 | yes | quiet
302 | all-gender | 1 | 0 | no | standard

Waiting list (in priority order)
1. Priya Nair - women's wing, no accommodation, prefers quiet floor
2. Tom Okafor - men's wing, no accommodation, no floor preference
3. Ana Soto - women's wing, needs accessible room, no floor preference
4. Lee Chen - all-gender housing, no accommodation, prefers quiet floor
5. Omar Haddad - all-gender housing, needs accessible room, prefers quiet floor
6. Jo Park - women's wing, needs accessible room, no floor preference

Work (do not print):
- Priya: women rooms with space = 101, 102. No accessible need: drop 101. Left 102. 102 is quiet. Room 102 (left 1).
- Tom: men rooms 201, 202. Wants any floor: keep standard 201. Room 201.
- Ana: women rooms 101, 102 (102 left 1). Needs accessible: only 101. Room 101 (left 0).
- Lee: all-gender rooms 301, 302. No need: drop accessible 301. Left 302. No quiet room in list, keep 302. Room 302.
- Omar: all-gender with space: 301 only. Accessible yes. Room 301.
- Jo: women rooms with space: 102 only, not accessible. Needs accessible: nothing left. Waitlist.

Output:
{"assignments":[{"student":"Priya Nair","room":102,"status":"assigned"},{"student":"Tom Okafor","room":201,"status":"assigned"},{"student":"Ana Soto","room":101,"status":"assigned"},{"student":"Lee Chen","room":302,"status":"assigned"},{"student":"Omar Haddad","room":301,"status":"assigned"},{"student":"Jo Park","room":0,"status":"waitlist"}]}
