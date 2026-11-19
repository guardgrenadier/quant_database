"""零散 Unit 夜间修复的范围选择测试。"""

import unittest

from scripts.run_unit_quality_repair_overnight import select_rule


class QualitySelectionTest(unittest.TestCase):
    def test_field_quality_rules_are_selected(self):
        self.assertEqual(select_rule("2014-08-04", {"local.ohlc"}), "local.ohlc")
        self.assertEqual(select_rule("2023-07-11", {"local.volume"}), "local.volume")
        self.assertEqual(select_rule("2013-01-04", {"local.volume_amount", "local.ohlc"}),
                         "local.ohlc,local.volume_amount")

    def test_legacy_galaxy_request_and_status_are_selected_only_on_pilot_day(self):
        self.assertEqual(select_rule("2013-01-04", {"source.request"}), "source.request")
        self.assertEqual(select_rule("2013-01-04", {"source.request", "source.request_retry"}),
                         "source.request")
        self.assertEqual(select_rule("2013-01-04", {"stock_1min.status_values"}),
                         "stock_1min.status_values")
        self.assertIsNone(select_rule("2013-01-05", {"source.request"}))

    def test_state_delivery_and_code_change_residuals_are_excluded(self):
        self.assertIsNone(select_rule("2020-01-02", {"local.empty_ambiguous"}))
        self.assertIsNone(select_rule("2013-01-04", {"source.request", "source.daily_conflict"}))
        self.assertIsNone(select_rule("2021-01-04", {"suspend.timing_range"}))


if __name__ == "__main__":
    unittest.main()
