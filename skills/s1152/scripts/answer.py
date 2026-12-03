from __future__ import annotations


def answer(facts):
    return {
        "entry_record": {
            "account_holder": facts["account_holder"],
            "account_type": facts["account_type"],
            "account_number": facts["account_number"],
            "opened_on": facts["opened_on"],
            "branch": facts["branch"],
        },
        "files": [{"name": d["name"], "kind": d["kind"]} for d in facts["documents"]],
    }
