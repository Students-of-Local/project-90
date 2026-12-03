from __future__ import annotations


def answer(facts):
    sources = []
    total = 0.0
    for s in facts["sources"]:
        sources.append({"system": s["system"], "status": s["status"], "size_gb": float(s["size_gb"])})
        total += float(s["size_gb"])
    return {
        "job_name": facts["job_name"],
        "target": facts["target"],
        "sources": sources,
        "total_gb": round(total, 2),
    }
