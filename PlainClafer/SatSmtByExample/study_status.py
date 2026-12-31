"""Summarize study coverage, encoding baselines, blockers, and timing anomalies."""
import argparse
from collections import Counter
import json
from pathlib import Path
from harness.common import STUDY_ROOT


def summarize(root=STUDY_ROOT):
    traceability = json.loads((root / 'traceability.json').read_text())
    manifest = json.loads((root / 'encodings.json').read_text())
    tr_counts = Counter(e['status'] for e in traceability['entries'])
    enc_counts = Counter(e['status'] for e in manifest['encodings'])
    baseline_counts = Counter(
        e.get('checked_baseline', '(none)')
        for e in manifest['encodings'] if e['status'] == 'checked'
    )
    by_parent = {}
    for entry in traceability['entries']:
        by_parent.setdefault(entry['parent'], []).append(entry)

    def descendants(entry_id):
        result = []
        for child in by_parent.get(entry_id, []):
            result.append(child)
            result.extend(descendants(child['id']))
        return result

    chapters = []
    for entry in traceability['entries']:
        if entry['parent'] is None:
            desc = descendants(entry['id'])
            chapters.append({
                'id': entry['id'],
                'title': entry['title'],
                'status': entry['status'],
                'descendants': dict(sorted(Counter(d['status'] for d in desc).items())),
            })
    return {
        'traceability_total': len(traceability['entries']),
        'traceability_statuses': dict(sorted(tr_counts.items())),
        'encodings_total': len(manifest['encodings']),
        'encoding_statuses': dict(sorted(enc_counts.items())),
        'checked_baselines': dict(sorted(baseline_counts.items())),
        'chapters': chapters,
        'in_progress': [e['id'] for e in manifest['encodings'] if e['status'] == 'in-progress'],
        'blocked': [e['id'] for e in manifest['encodings'] if e['status'] == 'blocked-implementation'],
        'checked_on_patch': [e['id'] for e in manifest['encodings'] if e['status'] == 'checked-on-patch'],
    }


def timing_anomalies(verify_report, native_report=None, slow_threshold=15.0, fast_native=5.0):
    native_times = {}
    if native_report:
        for row in native_report:
            if 'elapsed_seconds' in row:
                native_times[row['case']] = row['elapsed_seconds']
    flagged = []
    for row in verify_report.get('checks', []):
        elapsed = row.get('elapsed_seconds')
        status = row.get('status')
        if status == 'timeout' or (elapsed is not None and elapsed >= slow_threshold):
            flagged.append({
                'case': row['case'],
                'backend': row.get('backend'),
                'status': status,
                'elapsed_seconds': elapsed,
                'native_fast_reference': {
                    k: v for k, v in native_times.items()
                    if v <= fast_native and (row['case'].startswith(k) or k.startswith(row['case'].split('-')[0]))
                } or None,
            })
    return flagged


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json', action='store_true', help='Emit machine-readable JSON summary')
    parser.add_argument('--verify-report', type=Path, help='Optional verify.py JSON report to inspect timings')
    parser.add_argument('--native-report', type=Path, help='Optional check_native.py JSON report for comparison')
    parser.add_argument('--slow-threshold', type=float, default=15.0)
    args = parser.parse_args()
    data = summarize()
    if args.verify_report:
        vrep = json.loads(args.verify_report.read_text())
        nrep = json.loads(args.native_report.read_text()) if args.native_report else None
        data['timing_anomalies'] = timing_anomalies(vrep, nrep, args.slow_threshold)
    if args.json:
        print(json.dumps(data, indent=2))
        return
    print(f"Traceability ({data['traceability_total']} entries; incomplete inventory, not a coverage %):")
    for status, count in data['traceability_statuses'].items():
        print(f"  {status:24s} {count}")
    print(f"\nEncodings ({data['encodings_total']} total):")
    for status, count in data['encoding_statuses'].items():
        print(f"  {status:24s} {count}")
    print("\nChecked baselines:")
    for baseline, count in data['checked_baselines'].items():
        print(f"  {baseline:24s} {count}")
    if data['in_progress']:
        print(f"\nIn-progress ({len(data['in_progress'])}):", ', '.join(data['in_progress']))
    if data['blocked']:
        print(f"\nBlocked-implementation ({len(data['blocked'])}):", ', '.join(data['blocked']))
    if 'timing_anomalies' in data:
        print(f"\nSlow/timeout checks (>= {args.slow_threshold}s): {len(data['timing_anomalies'])}")
        for item in data['timing_anomalies']:
            print(f"  {item['case']} / {item['backend']}: {item['status']} ({item['elapsed_seconds']}s)")


if __name__ == '__main__':
    main()
