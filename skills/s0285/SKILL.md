---
name: s0285
description: Generate system design specifications and installation instructions from architectural parameters.
---

# System Design & Installation Documentation (Project 90, <= 3B Tier)

Produce valid JSON matching the exact schema for computer systems design specifications.

## Output Format

```json
{
  "specification_document": {
    "system_name": "<system_name>",
    "release_date": "<YYYY-MM-DD>",
    "environment": "production | staging | disaster_recovery",
    "hardware_requirements": {
      "cpu_cores": 16,
      "memory_gb": 64,
      "storage_gb": 500
    },
    "architecture_design": {
      "high_availability_mode": "active_passive | active_active | standalone",
      "service_port": 8443,
      "backup_retention_days": 30
    },
    "installation_instructions": {
      "package_name": "<package_name>",
      "verification_command": "<command>"
    }
  }
}
```

## Verification Command Mapping Rule

Determine `verification_command` strictly from `target_environment`:
- If `target_environment` is `production` -> `"systemctl status service"`
- If `target_environment` is `staging` -> `"service --check-health"`
- If `target_environment` is `disaster_recovery` -> `"healthcheck.sh --verify"`

## Steps

1. Extract `system_name`, `release_date` (YYYY-MM-DD), and `package_name` exactly as written.
2. Map target environment cue to enum: `production`, `staging`, or `disaster_recovery`.
3. Extract numeric values for `cpu_cores`, `memory_gb`, and `storage_gb`.
4. Map HA mode cue to enum: `active_passive`, `active_active`, or `standalone`.
5. Extract numeric values for `service_port` and `backup_retention_days`.
6. Select `verification_command` based on the environment rule above.
7. Output only pure JSON without markdown fences.

## Examples

### Example 1
Input:
System ApexGateway-v4 releases on 2026-05-15 targeting live prod tier. Needs 16 CPU cores, 64 GB RAM, and 500 GB storage. Configured in dual active topology listening on service port 8443 with 30 days backup retention. Package: apexgateway-4.1.0-x86_64.rpm.

Output:
{
  "specification_document": {
    "system_name": "ApexGateway-v4",
    "release_date": "2026-05-15",
    "environment": "production",
    "hardware_requirements": {
      "cpu_cores": 16,
      "memory_gb": 64,
      "storage_gb": 500
    },
    "architecture_design": {
      "high_availability_mode": "active_active",
      "service_port": 8443,
      "backup_retention_days": 30
    },
    "installation_instructions": {
      "package_name": "apexgateway-4.1.0-x86_64.rpm",
      "verification_command": "systemctl status service"
    }
  }
}
