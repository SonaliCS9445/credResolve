import unittest

from credresolve.sandbox import dashboard, exclude_pending, records, settled_only, validate


class CollectionTests(unittest.TestCase):
    def test_report_reproduces(self):
        self.assertEqual(dashboard(records("2026-12-01", "North")), 1500)
        self.assertEqual(len(validate(dashboard)), 2)

    def test_partial_fix_fails_regression(self):
        self.assertEqual(validate(exclude_pending), [
            dict(day="2026-12-02", team="North", expected=500, actual=700)
        ])

    def test_reference_passes_all_checks(self):
        self.assertEqual(validate(settled_only), [])

    def test_filters_isolate_team_and_day(self):
        self.assertEqual(records("2026-12-02", "South"), [])
        self.assertEqual(len(records("2026-12-01", "North")), 2)

