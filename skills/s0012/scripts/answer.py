def answer(facts):
    txs = facts["transactions"]
    out = []
    for t in txs:
        out.append({
            "payee": t["payee"],
            "authorized": t["authorized"],
            "budget_line": t["budget_line"],
        })
    return {
        "department": facts["department"],
        "payroll_remaining": facts["appropriation"] - facts["payroll_total"],
        "transactions": out,
    }
