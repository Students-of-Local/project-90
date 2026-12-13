# 2024 Postmortem (Archive)

- Root cause: an expired certificate on the gateway.
- The vendor termination period of 20 days was too short for the finance team.
- Impact: two hours of failed logins for the whole region.
- Action items: add certificate expiry alerts and a rollback drill.
