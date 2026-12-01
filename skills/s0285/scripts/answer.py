from __future__ import annotations


def answer(facts: dict) -> dict:
    components = [
        {"name": c["name"], "version": c["version"]} for c in facts["components"]
    ]
    return {
        "system_name": facts["system_name"],
        "design_specification": {
            "component_count": len(components),
            "components": components,
        },
        "installation_steps": list(facts["installation_steps"]),
    }
