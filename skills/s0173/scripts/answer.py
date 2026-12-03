"""Answer key for s0173: decide gather / already_held / exclude per tracker document."""
from __future__ import annotations

SOURCE = {
    "bank_statement": "bank",
    "cancelled_check": "bank",
    "wire_record": "bank",
    "invoice": "vendor",
    "payroll_register": "client_accounting",
    "general_ledger": "client_accounting",
    "expense_report": "client_accounting",
    "tax_return": "tax_authority",
}


def answer(facts):
    parties = [facts["subject_name"]] + list(facts["related_parties"])
    start = facts["scope_start"].strip()
    end = facts["scope_end"].strip()
    out = []
    count = 0
    for d in facts["documents"]:
        action = "exclude"
        source = "none"
        in_scope = (
            d["doc_type"] in SOURCE
            and d["holder"] in parties
            and start <= d["doc_date"].strip() <= end
        )
        if in_scope:
            if d["status"] == "in_file":
                action = "already_held"
            else:
                action = "gather"
                source = SOURCE[d["doc_type"]]
                count += 1
        out.append({"doc_id": d["doc_id"], "action": action, "source": source})
    return {"documents": out, "gather_count": count}
