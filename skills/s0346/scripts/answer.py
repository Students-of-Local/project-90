#!/usr/bin/env python3
from __future__ import annotations


def answer(facts):
    return {
        "change_type": facts["change_type"],
        "site": facts["site"],
        "device": facts["device"],
        "date": facts["date"],
        "owner": facts["owner"],
        "summary": facts["summary"],
        "steps": list(facts["steps"]),
    }
