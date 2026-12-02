from __future__ import annotations
from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    env = facts["target_environment"]
    if env == "production":
        cmd = "systemctl status service"
    elif env == "staging":
        cmd = "service --check-health"
    elif env == "disaster_recovery":
        cmd = "healthcheck.sh --verify"
    else:
        raise ValueError(f"Unknown environment: {env}")

    return {
        "specification_document": {
            "system_name": facts["system_name"],
            "release_date": facts["release_date"],
            "environment": facts["target_environment"],
            "hardware_requirements": {
                "cpu_cores": int(facts["cpu_cores"]),
                "memory_gb": int(facts["memory_gb"]),
                "storage_gb": int(facts["storage_gb"]),
            },
            "architecture_design": {
                "high_availability_mode": facts["ha_mode"],
                "service_port": int(facts["service_port"]),
                "backup_retention_days": int(facts["backup_retention_days"]),
            },
            "installation_instructions": {
                "package_name": facts["package_name"],
                "verification_command": cmd,
            },
        }
    }
