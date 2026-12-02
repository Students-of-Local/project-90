---
name: s0944
description: Read a residence hall housing packet (room inventory plus applicant roster) and assign every student to a room or the waitlist as one JSON object.
---

# Assign Rooms to Students (Project 90, <= 3B Tier)

You get a housing packet with a ROOM table and an APPLICANT table. You give every applicant a room number or put them on the waitlist. Follow the steps in order. Do not guess.

## Output Format

Reply with ONE JSON object and nothing else. No ``` fences. No notes.

{"assignments":[{"name":"<name>","status":"assigned","room_number":101},{"name":"<name>","status":"waitlisted","room_number":0}]}

- One entry per applicant, in the SAME order as the applicant table (not sorted).
- name: copy the applicant name character for character (keep capitals, e.g. Lee Ann Cho).
- status: only the word assigned or the word waitlisted.
- room_number: a plain number (no quotes). Use 0 when waitlisted.

## Steps

1. Build the open-bed list. For each room: open beds = Beds minus Held beds (beds already taken by returning residents). Cross out a room if its status says out of service, or if open beds is 0 or less.
2. Build the priority list of applicants. Sort in this order:
   a. First, everyone whose ADA says required (they go before everyone else).
   b. Then by class year: senior, then junior, then sophomore, then first-year (first-year is last).
   c. If still tied, the LOWER App number goes first.
3. Go down the priority list one applicant at a time. For each applicant, keep only rooms that pass ALL of these:
   - the room is in the same wing as the applicant's Wing (the applicant may never go in another wing);
   - the room still has an open bed;
   - ADA required: only rooms typed ADA accessible. ADA none: only rooms typed standard (accessible rooms are held for students who need them, even if empty).
4. From the rooms that remain, take the LOWEST room number. Give that room to the applicant and lower its open beds by 1. A room with 2 beds can be given to two applicants in a row.
5. If no room remains, the applicant is waitlisted with room_number 0. A waitlisted applicant does not change any room.
6. Write the entries in the original applicant table order and print the JSON.

Check before answering: no room is used more times than its open beds; every applicant appears once; every room_number is from the table or 0.

## Traps (Do Not Do These)

- Do not output in priority order. Output in applicant table order.
- Do not put a student in a different wing, even if that wing has space.
- Do not give an empty ADA accessible room to a student whose ADA says none.
- Do not use rooms that are out of service.
- Do not forget Held beds: a 2-bed room with 1 held bed has only 1 open bed.
- App# 07 means 7. Lower App number wins only after ADA and class year.
- Do not put quotes around room_number. Do not add other keys.

## Example

Input:
  ROOM INVENTORY (Room | Wing | Beds | Held beds | Type | Status)
  101 | North Wing | 2 | 1 | standard | available
  102 | North Wing | 2 | 0 | standard | out of service
  103 | North Wing | 1 | 0 | ADA accessible | available
  201 | South Wing | 2 | 0 | standard | available
  APPLICANTS (App# | Name | Wing | Year | ADA)
  12 | Dana Whitfield | North Wing | junior | ADA: none
  07 | Priya Natarajan | North Wing | senior | ADA: none
  15 | Lee Ann Cho | North Wing | first-year | ADA: required
  09 | Omar Haddad | South Wing | sophomore | ADA: none
  11 | Tom Brisk | North Wing | first-year | ADA: none

Work:
  Open beds: 101 has 1, 102 out of service (crossed out), 103 has 1, 201 has 2.
  Priority: Lee Ann Cho (ADA required), Priya (senior), Dana (junior), Omar (sophomore), Tom (first-year).
  Lee Ann Cho: North, accessible only -> 103.
  Priya Natarajan: North standard, lowest open -> 101 (now full).
  Dana Whitfield: North standard: 101 full, 102 out of service -> waitlisted.
  Omar Haddad: South standard -> 201.
  Tom Brisk: North standard: none -> waitlisted.

Output (applicant table order):
{"assignments":[{"name":"Dana Whitfield","status":"waitlisted","room_number":0},{"name":"Priya Natarajan","status":"assigned","room_number":101},{"name":"Lee Ann Cho","status":"assigned","room_number":103},{"name":"Omar Haddad","status":"assigned","room_number":201},{"name":"Tom Brisk","status":"waitlisted","room_number":0}]}
