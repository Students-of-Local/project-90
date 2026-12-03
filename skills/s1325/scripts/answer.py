def answer(facts):
    records = []
    pass_count = 0
    fail_count = 0
    for r in facts["records"]:
        ok = r["install_status"] == "installed" and r["port_count"] > 0
        status = "pass" if ok else "fail"
        if ok:
            pass_count += 1
        else:
            fail_count += 1
        records.append({"record_id": r["record_id"], "status": status})
    return {"records": records, "pass_count": pass_count, "fail_count": fail_count}
