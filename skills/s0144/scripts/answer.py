from __future__ import annotations


def answer(facts: dict) -> dict:
    return {"subject": facts["subject_line"], "body": facts["body_text"]}
