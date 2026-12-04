---
name: s0944
description: Assign each student on a housing waiting list to a residence hall room by fixed rules and answer with a JSON list of room positions.
---

# Assign Rooms to Students (Project 90, <= 3B Tier)

You get a room inventory (a table or list of rooms) and a waiting list of students. You give each student a room.

## Output Format

Reply with ONE line of JSON and nothing else. No ``` fences, no explanation.

{"assignments":[{"student":"Maya Ortiz","room_position":1},{"student":"Jon Bell","room_position":0}]}

- One entry per student, in the SAME order as the waiting list.
- `student`: the name copied character for character (keep capital letters, e.g. `Maya Ortiz`).
- `room_position`: a whole number. It is the POSITION of the room in the inventory, NOT the room label.
  First room listed = 1, second = 2, third = 3, and so on. Use 0 if no room fits.

## Steps

1. Number the rooms in the inventory 1, 2, 3 ... in the order listed. For each room write down:
   - wing: `Women's Wing` / Women's Floor means female. `Men's Wing` / Men's Floor means male.
   - type: `accessible` (also called ADA) or `standard` (also called regular).
   - open beds = total beds (capacity) MINUS beds already filled (taken by returning residents).
2. Go through the students ONE AT A TIME in waiting-list order. For each student find:
   - gender: Female / F means female wing. Male / M means male wing.
   - accessibility: an approved accommodation / accessible room required means the student needs an accessible room.
     No accommodation / none means the student needs a standard room.
3. Pick the FIRST room in the numbered list that meets ALL of these:
   - its wing matches the student's gender;
   - it has at least 1 open bed;
   - its type is `accessible` if the student needs an accessible room, otherwise its type is `standard`.
4. Write that room's position number. Then lower that room's open beds by 1 (so the next student sees the new count).
5. If no room meets all three rules, write 0 for that student. Do not bend the rules. Do not stop; keep going with the next student.
6. Write the JSON line. Check: same number of entries as students, same order, names copied exactly.

## Traps (Do Not Do These)

- Do not give the room label (like 204B) as the answer. Give the position number (1, 2, 3 ...).
- Do not forget beds already filled. A room with 2 beds and 2 filled is full.
- Do not forget to lower the open beds after each placement.
- A student with no accessibility need must NOT go in an `accessible` room, even if it is empty.
- A student who needs an accessible room must NOT go in a `standard` room.
- Never mix wings: a female student never goes in a male wing room, and the reverse.
- Do not reorder students. Do not skip students. Do not add other fields.
- Do not use the best room or a room you like. Always the FIRST room that fits.

## Example

Input:
Room inventory (Harbor Hall)
Room 101 | Women's Wing | standard | 2 beds | 1 filled
Room 102 | Women's Wing | accessible | 2 beds | 0 filled
Room 201 | Men's Wing | standard | 3 beds | 2 filled
Room 202 | Men's Wing | standard | 2 beds | 2 filled

Waiting list
1. Maya Ortiz, F, no accommodation
2. Lena Park, F, accessible room required
3. Tom Reyes, M, no accommodation
4. Jon Bell, M, no accommodation
5. Ana Cruz, F, no accommodation

Work:
Rooms: 1=101 female standard open 1; 2=102 female accessible open 2; 3=201 male standard open 1; 4=202 male standard open 0.
- Maya: female, standard. Room 1 fits. Room 1 open becomes 0. Position 1.
- Lena: female, needs accessible. Room 1 is standard, no. Room 2 fits. Room 2 open becomes 1. Position 2.
- Tom: male, standard. Room 3 fits. Room 3 open becomes 0. Position 3.
- Jon: male, standard. Room 3 full, room 4 full. Position 0.
- Ana: female, standard. Room 1 full, room 2 is accessible (not allowed). Position 0.

Output:
{"assignments":[{"student":"Maya Ortiz","room_position":1},{"student":"Lena Park","room_position":2},{"student":"Tom Reyes","room_position":3},{"student":"Jon Bell","room_position":0},{"student":"Ana Cruz","room_position":0}]}
