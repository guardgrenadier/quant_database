"""研究比较的关键边界：空数据、复牌和重复行不能被误判为正常交易。"""

import importlib.util
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
spec = importlib.util.spec_from_file_location(
    "suspension_round1", Path(__file__).resolve().parents[1] / "scripts/compare_suspension_round1.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class DailyClassificationTest(unittest.TestCase):
    def test_delist_day_is_not_counted_as_in_lifetime_coverage_gap(self):
        days=['2026-12-03','2026-12-04']
        inputs={
            'plan.json': {'anchors':[{'code':'688121.SH','date':days[-1],'days':days,'group':'fixture'}]},
            'local_snapshot.json': {'suspend':[]},
            'local_membership.json': {'records':[{'ts_code':'688121.SH','list_date':'2021-09-06',
                                                 'delist_date':days[-1]}]},
        }
        with TemporaryDirectory() as folder, patch.object(probe,'read',side_effect=lambda p: inputs.get(p.name,{'records':[]})):
            with redirect_stdout(io.StringIO()):
                probe.analyze(Path(folder))
            result=json.loads((Path(folder)/'comparison_days.json').read_text())
        self.assertEqual([r['applicability'] for r in result],['IN_LIFETIME','AFTER_DELISTING'])

    def test_unknown_and_resume_are_not_full_day(self):
        self.assertEqual(probe.daily_ts_state([]), "NO_REPORT")
        self.assertEqual(probe.daily_ts_state([{"suspend_type": "R", "suspend_timing": None}]), "R_ONLY")
        self.assertEqual(probe.daily_ts_state([
            {"suspend_type": "S", "suspend_timing": None},
            {"suspend_type": "R", "suspend_timing": None}]), "S_AND_R")
        self.assertEqual(probe.daily_ts_state([
            {"suspend_type": "S", "suspend_timing": "09:30-10:00"}]), "INTRADAY_REPORTED")

    def test_galaxy_missing_duplicate_error_and_code_mismatch_remain_unknown(self):
        row = {"TRD_DATE": 20130104, "STK_CODE": "000001", "TRD_MKT_CODE": "SZ", "IS_SUSP_SEC": "0"}
        payload = {"response": {"accepted": True, "callback_status": None, "records": [row]}}
        self.assertEqual(probe.galaxy_state(payload, "000001.SZ", "2013-01-04")[0], "NOT_SUSPENDED")
        self.assertEqual(probe.galaxy_state(payload, "000002.SZ", "2013-01-04")[0], "MISSING_DAY")
        self.assertEqual(probe.galaxy_state(payload, "000001.SZ", "2013-01-07")[0], "MISSING_DAY")
        payload["response"]["records"] = [row, row]
        self.assertEqual(probe.galaxy_state(payload, "000001.SZ", "2013-01-04")[0], "DUPLICATE")
        payload["response"]["callback_status"] = -76
        self.assertEqual(probe.galaxy_state(payload, "000001.SZ", "2013-01-04")[0], "EMPTY_RESPONSE")
        payload["error"] = "TimeoutError"
        self.assertEqual(probe.galaxy_state(payload, "000001.SZ", "2013-01-04")[0], "REQUEST_ERROR")

    def test_wrong_day_and_duplicate_bars_cannot_prove_trading(self):
        row = {"security_code": "000001", "market_type": 102, "kline_time": 20130104,
               "volume_trade": 10000, "value_trade": 2000000}
        payload = {"response": {"accepted": True, "callback_status": None, "records": [row]}}
        result = probe.bar_summary(payload, "000001.SZ", "2013-01-04", "day")
        self.assertEqual(result["volume_shares"], 100)
        self.assertEqual(result["amount_yuan"], 20)
        with self.assertRaises(ValueError):
            probe.bar_summary(payload, "000001.SZ", "2013-01-07", "day")
        payload["response"]["records"] = [row, row]
        with self.assertRaises(ValueError):
            probe.bar_summary(payload, "000001.SZ", "2013-01-04", "day")


if __name__ == "__main__":
    unittest.main()
