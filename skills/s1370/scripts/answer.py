#!/usr/bin/env python3
"""Deterministic answer for s1370: compute welding machine settings from job facts."""
from __future__ import annotations

import math


def _r1(x: float) -> float:
    return round(x + 0.0, 1)


def answer(facts: dict) -> dict:
    job = facts["job"]
    mat = facts["material"]
    proc = facts["process"]
    tg = facts["targets"]

    heat = float(tg["heat_input_kj_per_mm"])
    travel = float(tg["travel_speed_mm_per_min_target"])
    gas = float(tg["gas_flow_l_per_min"])
    thick = float(mat["thickness_mm"])
    wire_d = float(proc["wire_diameter_mm"])
    process = proc["welding_process"]

    # Current from heat input: H = (V * I * 60) / (travel * 1000)  => I = H*travel*1000/(60*V)
    # Voltage estimate from process: MIG ~ 22 V, TIG ~ 12 V, stick ~ 24 V.
    volts = {"mig": 22.0, "tig": 12.0, "stick": 24.0}[process]
    current = heat * travel * 1000.0 / (60.0 * volts)

    # Wire feed (m/min) proportional to current and wire diameter (simple rule).
    wire_feed = 0.0
    if process in ("mig",):
        wire_feed = (current / 100.0) * (wire_d / 1.2)

    return {
        "job_number": job["job_number"],
        "part_name": job["part_name"],
        "process": process,
        "current_a": _r1(current),
        "voltage_v": _r1(volts),
        "wire_feed_m_per_min": _r1(wire_feed),
        "travel_speed_mm_per_min": _r1(travel),
        "gas_flow_l_per_min": _r1(gas),
        "heat_input_kj_per_mm": _r1(heat),
    }
