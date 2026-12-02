import argparse
import hashlib
import json
import datetime
import re

ENVS = {
    "production": ["production", "live prod", "prod tier"],
    "staging": ["staging", "stage environment"],
    "disaster_recovery": ["disaster recovery", "DR site"],
}
HAS = {
    "active_passive": ["active-passive", "failover pair", "standby secondary"],
    "active_active": ["active-active", "dual active", "multi-master load-balanced"],
    "standalone": ["standalone", "single instance", "non-clustered"],
}
ENV_KEYS = ["production", "staging", "disaster_recovery"]
HA_KEYS = ["active_passive", "active_active", "standalone"]

PRE = ["Apex", "Core", "Nimbus", "Quartz", "Harbor", "Lumen", "Vertex", "Cedar", "Orbit", "Delta", "Tidal", "Maple"]
MID = ["Gateway", "Index", "Worker", "Ledger", "Broker", "Cache", "Scheduler", "Relay", "Portal", "Vault"]
SUF = ["", "-v2", "-v4", "-2", "Service", "-edge", ""]
EXT = [".rpm", ".deb", ".tar.gz", ".msi", ".pkg", ".zip"]
PORTS = [22, 443, 1433, 3306, 5432, 6379, 8080, 8443, 9000, 9200, 5671, 27017]


def h(seed, n, tag):
    d = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return int(d[:12], 16)


TEMPLATES = [
    "Design note for {name}. Deployment target: {env}. Planned release {date}. Minimum hardware is {cpu} CPU cores, {mem} GB RAM and {stg} GB of persistent storage. Topology: {ha}. The service listens on port {port}, and snapshot backups are retained for {ret} days. Install the distribution file {pkg} and then run the verification step.",
    "SYSTEM SPECIFICATION\nSystem: {name}\nRelease date: {date}\nEnvironment: {env}\nCPU cores: {cpu}\nMemory: {mem} GB\nStorage: {stg} GB\nHA: {ha}\nPort: {port}\nBackup retention: {ret} days\nPackage: {pkg}\n",
    "Hi team,\n\nPlease document the build of {name} for the {env} rollout, due {date}. Sizing agreed with ops: {cpu} cores, {mem} GB memory, {stg} GB disk. We run it as {ha}, exposed on port {port}. Keep backups for {ret} days. The installer to reference is {pkg}\n\nThanks,\nPlatform group",
    "Runbook draft\n1. Provision a host for {name} ({env}) with at least {cpu} cores, {mem} GB RAM, {stg} GB storage.\n2. Configure the cluster mode as {ha}.\n3. Open port {port} for the primary listener.\n4. Set snapshot retention to {ret} days.\n5. Install {pkg}\n6. Record the release as {date}.",
    "TICKET: architecture documentation request\nService {name} is going to the {env}; target date {date}.\nRequirements - cpu: {cpu} cores; ram: {mem} GB; disk: {stg} GB; availability: {ha}; listening port: {port}; backups kept {ret} days; artifact: {pkg}\n",
    "{name} | {date} | {env} | {cpu} cores / {mem} GB / {stg} GB | {ha} | port {port} | {ret} day backups | {pkg}",
    "Architecture review minutes: the {name} design was approved on the basis of a {ha} layout. It will be deployed to the {env} with a minimum of {cpu} cores and {mem} GB of memory plus {stg} GB storage. Clients connect on port {port}. Backups are held for {ret} days. Release is set for {date}. Artifact name: {pkg}\nAction: write up the installation guide.",
]


def make_row(seed, i):
    n = i
    env_key = ENV_KEYS[(i + seed) % 3]
    ha_key = HA_KEYS[(i // 3 + i * 2 + seed) % 3]
    env_cue = ENVS[env_key][h(seed, n, "ec") % len(ENVS[env_key])]
    ha_cue = HAS[ha_key][h(seed, n, "hc") % len(HAS[ha_key])]
    name = PRE[h(seed, n, "p") % len(PRE)] + MID[h(seed, n, "m") % len(MID)] + SUF[h(seed, n, "s") % len(SUF)]
    ver = "%d.%d.%d" % (1 + h(seed, n, "v1") % 6, h(seed, n, "v2") % 10, h(seed, n, "v3") % 20)
    arch = ["", "-x86_64", "-amd64", "-noarch"][h(seed, n, "a") % 4]
    pkg = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") + "-" + ver + arch + EXT[h(seed, n, "e") % len(EXT)]
    d = datetime.date(2026, 1, 1) + datetime.timedelta(days=h(seed, n, "d") % 700)
    cpu = [2, 4, 8, 12, 16, 24, 32, 48, 64][h(seed, n, "c") % 9]
    mem = [4, 8, 16, 32, 64, 128, 256][h(seed, n, "r") % 7]
    stg = [50, 100, 120, 250, 500, 800, 1000, 2000, 4000][h(seed, n, "g") % 9]
    if h(seed, n, "pt") % 3 == 0:
        port = 1024 + h(seed, n, "pp") % 60000
    else:
        port = PORTS[h(seed, n, "pl") % len(PORTS)]
    ret = [7, 14, 30, 45, 60, 90, 180, 365][h(seed, n, "b") % 8]
    stg_txt = f"{stg:,}" if stg >= 1000 and h(seed, n, "cm") % 2 == 0 else str(stg)
    t = TEMPLATES[(h(seed, n, "t") + i) % len(TEMPLATES)]
    text = t.format(name=name, date=d.isoformat(), env=env_cue, cpu=cpu, mem=mem,
                    stg=stg_txt, ha=ha_cue, port=port, ret=ret, pkg=pkg)
    facts = {
        "system_name": name,
        "release_date": d.isoformat(),
        "target_environment": env_key,
        "cpu_cores": cpu,
        "memory_gb": mem,
        "storage_gb": stg,
        "ha_mode": ha_key,
        "service_port": port,
        "backup_retention_days": ret,
        "package_name": pkg,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        text, facts = make_row(a.seed, i)
        key = " ".join(text.lower().split())
        k = 0
        while key in seen:
            k += 1
            text, facts = make_row(a.seed, i + 1000 * k)
            key = " ".join(text.lower().split())
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t285-{i:02d}", "sample_no": 285, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
