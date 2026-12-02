from __future__ import annotations


def answer(facts):
    table = facts["coding_table"]
    coded = []
    for line in facts["lines"]:
        coded.append({
            "description": line["description"],
            "account_code": table[line["category"]],
            "amount": int(line["amount"]),
        })
    return {"document_id": facts["document_id"], "coded_lines": coded}
