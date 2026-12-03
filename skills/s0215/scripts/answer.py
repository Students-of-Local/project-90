"""Compute the expected answer from facts for family s0215."""


def answer(facts):
    licenses = []
    total = 0
    for item in facts["licenses"]:
        fee_due = item["fee_due"]
        collected = item["amount_paid"]
        if collected == 0:
            status = "unpaid"
        elif collected == fee_due:
            status = "paid_in_full"
        else:
            status = "partially_paid"
        licenses.append({
            "license_id": item["license_id"],
            "fee_due": fee_due,
            "collected": collected,
            "status": status,
        })
        total += collected
    return {
        "currency": facts["schedule_currency"],
        "licenses": licenses,
        "total_collected": total,
    }
