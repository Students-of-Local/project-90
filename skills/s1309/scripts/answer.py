from __future__ import annotations


def answer(facts):
    return {
        "equipment": facts["equipment"],
        "work_performed": facts["work_type"],
        "work_date": facts["work_date"],
        "signed_by": facts["technician"],
        "sign_off_status": facts["sign_off"],
    }
