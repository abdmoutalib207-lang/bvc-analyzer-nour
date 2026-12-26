"""Explicit append-only recovery from a pinned read-only principal checkout."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nour.history_import import valid_bar


def merge_history(existing, incoming, asof):
    result = {b['d']: deepcopy(b) for b in existing}
    if len(result) != len(existing) or len({b.get('d') for b in incoming}) != len(incoming):
        raise ValueError('Duplicate sessions')
    added, conflicts, rejected = [], [], []
    for bar in incoming:
        if not valid_bar(bar, asof):
            rejected.append(bar.get('d'))
            continue
        day = bar['d']
        if day in result:
            fields = [k for k in ('o', 'h', 'l', 'c', 'v') if result[day].get(k) != bar[k]]
            if fields:
                conflicts.append({'session': day, 'fields': fields,
                    'retained': {k: result[day].get(k) for k in fields},
                    'principal': {k: bar[k] for k in fields}})
        elif bar['v'] > 0:
            result[day] = {k: bar[k] for k in ('d', 'o', 'h', 'l', 'c', 'v')}
            added.append(day)
    return [result[d] for d in sorted(result)], dict(added=added, conflicts=conflicts, rejected=rejected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--commit', required=True)
    parser.add_argument('--asof', required=True)
    args = parser.parse_args()
    head = subprocess.check_output(['git', '-C', str(args.source), 'rev-parse', 'HEAD'], text=True).strip()
    dirty = subprocess.check_output(['git', '-C', str(args.source), 'status', '--porcelain'], text=True)
    if head != args.commit or dirty:
        raise ValueError('Source must be clean and pinned to the requested commit')
    path = ROOT / 'data/market_snapshot.json'
    snapshot = json.loads(path.read_text())
    audit = dict(source_commit=head, asof=args.asof, policy='append_only_no_conflict_resolution', issuers={})
    for symbol, record in snapshot['records'].items():
        source = args.source / 'pipeline/candles' / (symbol + '.json')
        if not source.exists():
            continue
        bars, detail = merge_history(record['candles'], json.loads(source.read_text()), args.asof)
        detail['sha256'] = hashlib.sha256(source.read_bytes()).hexdigest()
        detail['source_url'] = f'https://github.com/abdmoutalib207-lang/-bvc-analyzer/blob/{head}/pipeline/candles/{symbol}.json'
        audit['issuers'][symbol] = detail
        record['candles'] = bars
        record['full_history_count_reported'] = len(bars)
        if detail['added']:
            record['archive_recovery'] = dict(source_commit=head, source_url=detail['source_url'],
                source_file_sha256=detail['sha256'], added_dates=detail['added'],
                notice='Archive principale figée, lecture seule ; observations divergentes Nour conservées. Aucun contrôle indépendant revendiqué.')
    path.write_text(json.dumps(snapshot, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n')
    (ROOT / f'docs/principal-history-{args.asof}.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'issuers_updated': sum(bool(x['added']) for x in audit['issuers'].values()),
        'added': sum(len(x['added']) for x in audit['issuers'].values()),
        'conflicts_preserved': sum(len(x['conflicts']) for x in audit['issuers'].values())}))


if __name__ == '__main__':
    main()
