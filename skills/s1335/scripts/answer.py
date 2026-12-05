from __future__ import annotations


def answer(facts):
    records = []
    for wo in facts["work_orders"]:
        reports = []
        for r in wo["reports"]:
            reports.append({
                "report_type": r["report_type"],
                "report_date": r["report_date"],
                "result": r["result"],
                "reading": r["reading"],
            })
        records.append({
            "order_number": wo["order_number"],
            "site": wo["site"],
            "equipment": wo["equipment"],
            "opened_on": wo["opened_on"],
            "status": wo["status"],
            "technician": wo["technician"],
            "reports": reports,
        })
    return {"records": records}
