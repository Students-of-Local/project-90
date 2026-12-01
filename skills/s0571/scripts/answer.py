from __future__ import annotations


def answer(facts):
    return {
        "client_id": facts["client_id"],
        "session_date": facts["session_date"],
        "session_type": facts["session_type"],
        "duration_minutes": facts["duration_minutes"],
        "presenting_concern": facts["presenting_concern"],
        "interventions": list(facts["interventions"]),
        "status": facts["status"],
        "next_session": facts["next_session"],
    }
