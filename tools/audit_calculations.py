"""Fail CI on an arithmetic discrepancy for any issuer in the supplied universe."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nour.calculation_audit import audit_calculations
from nour.issuer_status import apply_status


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, default=ROOT/'web/report.json')
    parser.add_argument('--snapshot', type=Path, default=ROOT/'data/market_snapshot.json')
    args = parser.parse_args()
    from nour.resilience import health_with_quarantines
    report=json.loads(args.report.read_text())
    # The report is calculated on the dated documentary universe.
    # Apply the same source contract before independently recomputing arithmetic.
    registry = json.loads((ROOT/'data/issuer_status.json').read_text())
    fixture = apply_status(json.loads(args.snapshot.read_text()), registry, report['analysis_date'])
    result = health_with_quarantines(audit_calculations(fixture,report),report)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(bool(result['failures']))
