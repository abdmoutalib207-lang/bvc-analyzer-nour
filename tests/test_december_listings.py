"""New issuers and the documented corporate action have separate histories."""
import json
from copy import deepcopy
from datetime import datetime
from pathlib import Path
import unittest
import subprocess
import sys
import tempfile
from nour.engine import build_report
from nour.research import enrich

from nour.engine import analyze
from nour.issuer_status import apply_status
from nour.market import CASABLANCA, capture_intraday, import_session
from nour.resilience import validate_fixture

ROOT=Path(__file__).resolve().parents[1]


class DecemberListings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snapshot=json.loads((ROOT/'data/market_snapshot.json').read_text())
        cls.registry=json.loads((ROOT/'data/issuer_status.json').read_text())
        cls.codes=json.loads((ROOT/'data/source_codes.json').read_text())

    def test_admissions_have_unique_codes_and_no_inherited_history(self):
        validate_fixture(self.snapshot,self.codes)
        for symbol,isin,first in [('NRJ','MA0000012874','2026-11-16'),
                                  ('LBG','MA0000012908','2026-12-15'),
                                  ('WTC','MA0000012924','2026-12-24')]:
            row=self.snapshot['records'][symbol]
            self.assertEqual(row['isin'],isin)
            self.assertEqual(row['candles'][0]['d'],first)
            self.assertEqual(row['listing']['first_session'],first)
            self.assertEqual(self.codes[symbol],symbol)
            self.assertFalse(row['fundamentals'])
        self.assertEqual(self.snapshot['records']['LBG']['listing']['predecessor'],'LBV')

    def test_radiation_has_effective_date_and_preserves_archive(self):
        original=deepcopy(self.snapshot['records']['LBV'])
        before=apply_status(self.snapshot,self.registry,'2026-12-14')['records']['LBV']
        self.assertNotIn('issuer_status',before)
        after=apply_status(self.snapshot,self.registry,'2026-12-27')['records']['LBV']
        self.assertEqual(after['issuer_status']['trading_status'],'delisted')
        self.assertEqual(after['candles'],original['candles'])
        self.assertIsNone(after['price'])
        self.assertIsNone(after['day_shares'])
        self.assertEqual(analyze(after,'2026-12-27')['decision'],'SUSPENDU')
        self.assertEqual(self.snapshot['records']['LBV'],original)

    def test_delisted_rows_never_join_live_or_closed_quotes(self):
        fixture=deepcopy(self.snapshot)
        line=dict(Symbol='LBV',DateDernierCours='28/12/2026 15:30:00',
                  Cours=3650,Ouverture=3650,PlusHaut=3650,PlusBas=3650,
                  QteEchangee=100,Volumes=365000)
        active=dict(line,Symbol='LBG',Cours=5001,Ouverture=5001,PlusHaut=5001,PlusBas=5001,Volumes=500100)
        point=capture_intraday(fixture,[line,active],self.codes,now=datetime(2026,12,28,12,tzinfo=CASABLANCA))
        self.assertEqual(set(point['quotes']),{'LBG'})
        updated,_=import_session(fixture,[line,active],self.codes,minimum=1,now=datetime(2026,12,28,17,tzinfo=CASABLANCA))
        self.assertEqual(updated['records']['LBV'],fixture['records']['LBV'])
        self.assertEqual(updated['records']['LBG']['price'],5001)

    def test_independent_cli_audits_the_same_dated_radiation_contract(self):
        # A nonempty archive and documentary status must not make the
        # independent audit expect observations refused by the report.
        fixture=deepcopy(self.snapshot)
        fixture['symbols']=['LBV'];fixture['records']={'LBV':fixture['records']['LBV']}
        date='2026-12-27'
        effective=apply_status(fixture,self.registry,date)
        report=build_report(effective,date)
        report['masi_history']={b['d']:b['c'] for b in effective['records']['LBV']['candles']}
        enrich(report,effective)
        self.assertTrue(all(h['observations']==0 for h in report['results'][0]['historical_statistics']['horizons']))
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            (p/'snapshot.json').write_text(json.dumps(fixture))
            (p/'report.json').write_text(json.dumps(report))
            command=[sys.executable,str(ROOT/'tools/audit_calculations.py'),'--snapshot',str(p/'snapshot.json'),'--report',str(p/'report.json')]
            success=subprocess.run(command,capture_output=True,text=True)
            self.assertEqual(success.returncode,0,success.stdout+success.stderr)
            # A forged observation must still be detected.
            report['results'][0]['historical_statistics']['horizons'][0]['observations']=1
            (p/'report.json').write_text(json.dumps(report))
            failure=subprocess.run(command,capture_output=True,text=True)
            self.assertNotEqual(failure.returncode,0)
            self.assertTrue(any(x['metric']=='statistics.1.observations' for x in json.loads(failure.stdout)['failures']))
