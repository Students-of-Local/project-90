from __future__ import annotations


def answer(facts):
    subject = facts["investigation"]["subject"]
    gathered = []
    for doc in facts["documents"]:
        gathered.append({
            "doc_id": doc["doc_id"],
            "doc_type": doc["doc_type"],
            "included": doc["related"],
        })
    return {"subject": subject, "gathered": gathered}
