"""沪深改码修复的分段边界测试。"""

import unittest

import duckdb

from quant_data import db
from quant_data.datasets.stock_1min import Stock1MinDataset
from quant_data.datasets.trade_calendar import TradeCalendarDataset
from scripts.run_shsz_legacy_repair_overnight import build_segments


class LegacySegmentTest(unittest.TestCase):
    def test_segments_only_chain_failed_open_days(self):
        con = duckdb.connect(":memory:")
        db.initialize(con, TradeCalendarDataset())
        db.initialize(con, Stock1MinDataset())
        for day in range(1, 16):
            con.execute("INSERT INTO canonical.trade_calendar VALUES ('SSE',?,true,NULL)", [f"2022-01-{day:02d}"])
        baseline = [
            {"ts_code": "302132.SZ", "date": day, "unit_key": f"302132.SZ:{day}"}
            for day in ("2022-01-03", "2022-01-04", "2022-01-05", "2022-01-07", "2022-01-08")
        ]
        segments = build_segments(con, baseline)
        self.assertEqual([(s["start_date"], s["end_date"]) for s in segments],
                         [("2022-01-03", "2022-01-05"), ("2022-01-07", "2022-01-08")])
        self.assertEqual(sum(len(s["unit_keys"]) for s in segments), 5)
        con.close()


if __name__ == "__main__":
    unittest.main()
