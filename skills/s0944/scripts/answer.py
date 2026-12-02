#!/usr/bin/env python3
"""Reference answer for s0944: assign rooms to students."""
from __future__ import annotations

YEAR_RANK = {'senior': 0, 'junior': 1, 'sophomore': 2, 'first_year': 3}


def answer(facts):
    students = facts['students']
    rooms = facts['rooms']
    open_beds = [max(0, r['beds'] - r['held_beds']) for r in rooms]
    order = sorted(
        range(len(students)),
        key=lambda i: (
            0 if students[i]['accessibility_need'] == 'required' else 1,
            YEAR_RANK[students[i]['class_year']],
            students[i]['app_no'],
            i,
        ),
    )
    placed = [0] * len(students)
    for i in order:
        s = students[i]
        need = s['accessibility_need'] == 'required'
        best = None
        for j, r in enumerate(rooms):
            if r['status'] != 'available' or open_beds[j] <= 0:
                continue
            if r['wing'] != s['eligible_wing']:
                continue
            if (r['room_type'] == 'accessible') != need:
                continue
            if best is None or r['number'] < rooms[best]['number']:
                best = j
        if best is not None:
            open_beds[best] -= 1
            placed[i] = rooms[best]['number']
    out = []
    for i, s in enumerate(students):
        out.append({
            'name': s['name'],
            'status': 'assigned' if placed[i] > 0 else 'waitlisted',
            'room_number': placed[i],
        })
    return {'assignments': out}
