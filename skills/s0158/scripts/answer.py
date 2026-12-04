def answer(facts):
    records = facts["records"]
    limit = facts["retention_days"]
    complete = sum(1 for r in records if r["status"] == "complete")
    incomplete = sum(1 for r in records if r["status"] == "incomplete")
    missing = sum(1 for r in records if r["status"] == "missing_fields")
    breaches = sum(1 for r in records if r["age_days"] > limit)
    return {
        "policy_name": facts["policy_name"],
        "total_records": len(records),
        "complete_count": complete,
        "incomplete_count": incomplete,
        "missing_fields_count": missing,
        "retention_breaches": breaches,
    }
