import argparse
import hashlib
import json

SAMPLE_NO = 350
HEALTH_VALUES = ['optimal', 'degraded', 'critical']
CUES = {
    'optimal': ['optimal', 'healthy', 'normal operations'],
    'degraded': ['degraded', 'performance warning', 'elevated latency'],
    'critical': ['critical', 'severe outage', 'urgent escalation'],
}
ZONES = ['Northgate Core', 'Harbor Relay', 'Cedar Backbone', 'Atlas Edge', 'Pine Gateway', 'Summit Fabric', 'Riverbend Mesh', 'Ironwood Segment', 'Meadow Link', 'Quarry Ring']
TEMPLATES = [
    'Monthly report for {reporting_month}: zone {network_zone} logged {total_monitored_hours} monitored hours, {downtime_minutes} downtime minutes, and {incident_count} incidents. Uptime SLA target {sla_target_percent}%, average latency {avg_latency_ms} ms, packet loss {packet_loss_percent}%; status: {health_cue}.',
    'Network zone {network_zone} in {reporting_month} recorded {incident_count} incidents over {total_monitored_hours} hours monitored. Downtime totaled {downtime_minutes} minutes. The SLA target is {sla_target_percent} percent, with {avg_latency_ms} ms average latency and {packet_loss_percent} percent packet loss. Assessment: {health_cue}.',
    '{reporting_month} report - {network_zone}: monitored {total_monitored_hours} hours; downtime {downtime_minutes} min; incidents {incident_count}. SLA {sla_target_percent}%, latency {avg_latency_ms} ms, loss {packet_loss_percent}%. Health: {health_cue}.',
    'For {network_zone}, the {reporting_month} summary shows {total_monitored_hours} hours monitored and {downtime_minutes} minutes of downtime. Logged incidents: {incident_count}. Target uptime {sla_target_percent} percent; average latency {avg_latency_ms} ms; average packet loss {packet_loss_percent} percent. The zone is {health_cue}.',
    '{reporting_month} / {network_zone} / hours monitored {total_monitored_hours} / downtime {downtime_minutes} minutes / incidents {incident_count} / SLA target {sla_target_percent}% / avg latency {avg_latency_ms} ms / packet loss {packet_loss_percent}% / {health_cue}.',
    'Report month {reporting_month}. Zone: {network_zone}. Monitored hours: {total_monitored_hours}. Downtime minutes: {downtime_minutes}. Incident count: {incident_count}. SLA target percent: {sla_target_percent}%. Average latency ms: {avg_latency_ms}. Packet loss percent: {packet_loss_percent}%. Health status cue: {health_cue}.',
    'In {reporting_month}, {network_zone} had {incident_count} logged incidents while monitoring {total_monitored_hours} hours. Downtime was {downtime_minutes} minutes. Packet loss averaged {packet_loss_percent} percent and latency averaged {avg_latency_ms} ms against a {sla_target_percent}% SLA target. Result: {health_cue}.',
    '{network_zone} monthly figures for {reporting_month}: {total_monitored_hours} monitored hours, {downtime_minutes} downtime minutes, {incident_count} incidents, {sla_target_percent}% SLA target, {avg_latency_ms} ms average latency, {packet_loss_percent}% packet loss. Condition: {health_cue}.',
    'Monthly network report {reporting_month} for {network_zone}. Total monitored hours {total_monitored_hours}; total downtime minutes {downtime_minutes}; total logged incidents {incident_count}. Uptime SLA target {sla_target_percent} percent. Average latency {avg_latency_ms} milliseconds. Average packet loss {packet_loss_percent} percent. Assessed status: {health_cue}.',
    '{reporting_month}: {network_zone} report. Monitored {total_monitored_hours} hours. Downtime {downtime_minutes} minutes. Incidents {incident_count}. SLA {sla_target_percent}%. Latency {avg_latency_ms} ms. Packet loss {packet_loss_percent}%. {health_cue}.',
]

def digest(seed, n, salt=''):
    return hashlib.sha256(f'{seed}-{n}-{salt}'.encode()).digest()

def build_row(seed, n):
    d = digest(seed, n)
    reporting_month = f'{2022 + d[0] % 5}-{1 + d[1] % 12:02d}'
    network_zone = ZONES[d[2] % len(ZONES)]
    total_monitored_hours = 500 + d[3] % 300
    downtime_minutes = d[4] % 240
    incident_count = d[5] % 30
    sla_target_percent = 95.0 + (d[6] % 50) / 10.0
    avg_latency_ms = 5.0 + (d[7] % 150) / 10.0
    packet_loss_percent = (d[8] % 40) / 10.0
    health_offset = hashlib.sha256(f'{seed}-health'.encode()).digest()[0] % len(HEALTH_VALUES)
    health_status = HEALTH_VALUES[(n + health_offset) % len(HEALTH_VALUES)]
    cue = CUES[health_status][d[10] % len(CUES[health_status])]
    facts = {
        'reporting_month': reporting_month,
        'network_zone': network_zone,
        'total_monitored_hours': total_monitored_hours,
        'downtime_minutes': downtime_minutes,
        'incident_count': incident_count,
        'sla_target_percent': sla_target_percent,
        'avg_latency_ms': avg_latency_ms,
        'packet_loss_percent': packet_loss_percent,
        'health_status': health_status,
    }
    template_offset = hashlib.sha256(f'{seed}-template'.encode()).digest()[0] % len(TEMPLATES)
    template_idx = (n + template_offset) % len(TEMPLATES)
    input_text = TEMPLATES[template_idx].format(
        reporting_month=reporting_month,
        network_zone=network_zone,
        total_monitored_hours=total_monitored_hours,
        downtime_minutes=downtime_minutes,
        incident_count=incident_count,
        sla_target_percent=sla_target_percent,
        avg_latency_ms=avg_latency_ms,
        packet_loss_percent=packet_loss_percent,
        health_cue=cue,
    )
    row_id = 'v-' + hashlib.sha256(f'{seed}-{SAMPLE_NO}-{n}'.encode()).hexdigest()[:16]
    return {'id': row_id, 'sample_no': SAMPLE_NO, 'input': input_text, 'facts': facts}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for n in range(args.per_task):
        row = build_row(args.seed, n)
        print(json.dumps(row, separators=(',', ':')))

if __name__ == '__main__':
    main()
