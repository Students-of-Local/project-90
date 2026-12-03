"""Compute the expected notice for a facts object."""


def answer(facts):
    return {
        "notice_type": facts["notice_type"],
        "site": facts["site"],
        "feature": facts["feature"],
        "status": facts["status"],
        "effective_date": facts["effective_date"],
        "user_action": facts["user_action"],
        "message": facts["message"],
    }
