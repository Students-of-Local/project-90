from __future__ import annotations


def _frames(tc: str, fps: int) -> int:
    hh, mm, ss, ff = (int(p) for p in tc.split(":"))
    return ((hh * 60 + mm) * 60 + ss) * fps + ff


def answer(facts: dict) -> dict:
    fps = facts["frame_rate"]
    start = _frames(facts["start_tc"], fps)
    end = _frames(facts["end_tc"], fps)
    duration = round((end - start) / fps, 3)
    consistent = abs(duration - facts["reported_duration_seconds"]) <= 0.05
    return {
        "clip_name": facts["clip_name"],
        "duration_seconds": duration,
        "time_codes_consistent": consistent,
    }
