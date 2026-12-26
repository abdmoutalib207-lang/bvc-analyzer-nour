from copy import deepcopy
import unittest
from tools.refresh_principal_archive import merge_history


class ArchiveRecovery(unittest.TestCase):
    def test_no_overwrite_interpolation_or_future_rows(self):
        bar = dict(d='2026-12-21', o=10, h=11, l=9, c=10, v=20)
        original = [bar]
        saved = deepcopy(original)
        incoming = [dict(bar, v=25), dict(bar, d='2026-12-23'),
                    dict(bar, d='2026-12-24', v=0), dict(bar, d='2026-12-28')]
        out, audit = merge_history(original, incoming, '2026-12-26')
        self.assertEqual(original, saved)
        self.assertEqual(out, [bar, incoming[1]])
        self.assertEqual(audit['conflicts'][0]['fields'], ['v'])
        self.assertEqual(audit['rejected'], ['2026-12-28'])
        self.assertEqual(merge_history(out, incoming, '2026-12-26')[0], out)

    def test_duplicate_dates_refused(self):
        with self.assertRaises(ValueError):
            merge_history([], [{'d':'2026-12-21'}, {'d':'2026-12-21'}], '2026-12-26')
