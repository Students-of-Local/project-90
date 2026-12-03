from __future__ import annotations


def answer(facts):
    return {
        "transcription": {
            "speaker": facts["dictation"]["speaker_label"],
            "text": facts["dictation"]["transcribed_text"],
        },
        "proofreading": [
            {"wrong": e["wrong"], "correct": e["correct"]}
            for e in facts["correspondence"]["errors"]
        ],
        "filings": [
            {"form_number": f["form_number"], "action": f["action"], "destination": f["destination"]}
            for f in facts["forms"]
        ],
        "schedule": [
            {"client_name": a["client_name"], "date": a["date"], "time": a["time"]}
            for a in facts["appointments"]
        ],
    }
