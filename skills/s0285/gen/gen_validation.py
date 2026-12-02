import argparse
import hashlib
import json
import sys

TASKS = [{'sample_no': 285, 'task_id': '14668'}]

SYSTEM_NAMES = ['Helios Control Plane', 'Nimbus Data Fabric', 'Orion Edge Gateway', 'Cobalt Scheduler', 'Vela Storage Mesh', 'Atlas Compute Grid', 'Lyra Event Bus', 'Mira Identity Broker', 'Talon Queue Service', 'Quasar Cache Layer']
PACKAGE_NAMES = ['helios-agent-2.4', 'nimbus-fabric-1.8', 'orion-edge-3.1', 'cobalt-sched-2.0', 'vela-mesh-1.2', 'atlas-grid-4.3', 'lyra-bus-0.9', 'mira-idp-2.6', 'talon-q-1.1', 'quasar-cache-3.7']
DATES = ['2025-01-14', '2025-02-03', '2025-03-19', '2025-04-08', '2025-05-27', '2025-06-11', '2025-07-02', '2025-08-21', '2025-09-09', '2025-10-30']
ENV_VALUES = ['production', 'staging', 'disaster_recovery']
HA_VALUES = ['active_passive', 'active_active', 'standalone']
ENV_CUES = {
    'production': ['production', 'live prod', 'prod tier'],
    'staging': ['staging', 'pre-production', 'stage environment'],
    'disaster_recovery': ['disaster recovery', 'DR site', 'failover secondary']
}
HA_CUES = {
    'active_passive': ['active-passive', 'failover pair', 'standby secondary'],
    'active_active': ['active-active', 'dual active', 'multi-master load-balanced'],
    'standalone': ['standalone', 'single instance', 'non-clustered']
}

def make_row(seed, n):
    d = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
    system = SYSTEM_NAMES[d[18] % len(SYSTEM_NAMES)]
    package = PACKAGE_NAMES[d[17] % len(PACKAGE_NAMES)]
    release = DATES[d[16] % len(DATES)]
    env_value = ENV_VALUES[(n + d[3]) % len(ENV_VALUES)]
    ha_value = HA_VALUES[(n + d[4]) % len(HA_VALUES)]
    env_cue = ENV_CUES[env_value][d[5] % len(ENV_CUES[env_value])]
    ha_cue = HA_CUES[ha_value][d[6] % len(HA_CUES[ha_value])]
    cpu = 2 + int.from_bytes(d[7:9], 'big') % 63
    memory = 8 + int.from_bytes(d[9:11], 'big') % 505
    storage = 100 + int.from_bytes(d[11:13], 'big') % 901
    port = 1024 + int.from_bytes(d[13:15], 'big') % 64512
    retention = 1 + d[15] % 365
    s = system
    p = package
    r = release
    e = env_cue
    h = ha_cue
    c = cpu
    m = memory
    st = storage
    pt = port
    ret = retention
    t = (n + d[14]) % 10
    if t == 0:
        text = f'Design specification for {s}. Target release date {r}. Deployment target: {e}. Minimum CPU cores: {c}. RAM: {m} GB. Persistent storage: {st} GB. HA topology: {h}. Listening port: {pt}. Backup retention: {ret} days. Install package: {p}.'
    elif t == 1:
        text = f'Package {p} installs {s}. The documentation is dated {r} for the {e} environment. It needs {c} CPU cores, {m} GB memory, and {st} GB storage. High availability mode is {h}. Service port {pt}; snapshot retention {ret} days.'
    elif t == 2:
        text = f'System: {s}. Release: {r}. Environment: {e}. Compute: {c} cores. Memory: {m} GB. Disk: {st} GB. Availability: {h}. Port: {pt}. Retention: {ret} days. Binary: {p}.'
    elif t == 3:
        text = f'Installation instructions for {p} on {s}. This build targets {e} and is scheduled for {r}. Allocate at least {m} GB RAM, {st} GB disk, and {c} CPU cores. Configure {h} with port {pt}. Keep backups for {ret} days.'
    elif t == 4:
        text = f'Architecture note {r}: {s} will run in {e}. The package is {p}. Required resources are {c} CPU cores, {m} GB RAM, {st} GB storage. HA strategy: {h}. Primary port: {pt}. Backup retention: {ret} days.'
    elif t == 5:
        text = f'For {s}, document the {e} rollout on {r}. Use package {p}. Minimums: {c} cores; {m} GB memory; {st} GB storage. The cluster uses {h}. It listens on {pt} and retains backups {ret} days.'
    elif t == 6:
        text = f'Release {r} covers {s} in the {e} tier. Binary: {p}. Hardware floor: {c} CPU cores, {m} GB RAM, {st} GB disk. Availability design: {h}. Network port: {pt}. Snapshot retention: {ret} days.'
    elif t == 7:
        text = f'{s} deployment sheet. Date {r}. Target {e}. Package {p}. CPU {c} cores. RAM {m} GB. Storage {st} GB. HA {h}. Port {pt}. Retention {ret} days.'
    elif t == 8:
        text = f'System-related information for {s}: release {r}, environment {e}, package {p}. It requires {c} CPU cores and {m} GB memory with {st} GB persistent storage. The high availability topology is {h}. Listening port is {pt}. Backups are kept {ret} days.'
    else:
        text = f'Document {s} for {e} use. The target date is {r}. Install {p}. Resource request: {c} cores, {m} GB RAM, {st} GB storage. Failover mode: {h}. Port: {pt}. Retention window: {ret} days.'
    facts = {
        'system_name': system,
        'release_date': release,
        'target_environment': env_value,
        'cpu_cores': cpu,
        'memory_gb': memory,
        'storage_gb': storage,
        'ha_mode': ha_value,
        'service_port': port,
        'backup_retention_days': retention,
        'package_name': package
    }
    return {'id': f'v-285-{n:02d}', 'sample_no': 285, 'input': text, 'facts': facts}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    lines = []
    for task in TASKS:
        for n in range(args.per_task):
            row = make_row(args.seed, n)
            row['sample_no'] = task['sample_no']
            lines.append(json.dumps(row, ensure_ascii=False, separators=(',', ':')))
    sys.stdout.write(chr(10).join(lines) + (chr(10) if lines else ''))

if __name__ == '__main__':
    main()
