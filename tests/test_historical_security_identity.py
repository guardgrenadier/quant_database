"""身份研究的关键边界：错证券、空交付不能被算成可用历史行情。"""

import importlib.util
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
spec=importlib.util.spec_from_file_location("identity_probe",Path(__file__).resolve().parents[1]/"scripts/probe_historical_security_identity.py")
probe=importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class HistoricalIdentityTest(unittest.TestCase):
    def test_empty_response_does_not_match_daily(self):
        stats=probe.bar_stats({"response":{"accepted":True,"callback_status":-76,"records":None}},
                              "300114.SZ","2025-01-02","minute")
        self.assertNotIn("volume_shares",stats)
        self.assertIsNone(probe.matches_daily(stats,{"vol":100}))

    def test_source_identity_and_duplicate_are_checked_before_comparison(self):
        row={"security_code":"300114","market_type":102,"kline_time":202501020930,
             "volume_trade":10000,"value_trade":20000000,"open_price":2000000,
             "close_price":2000000,"high_price":2000000,"low_price":2000000}
        payload={"response":{"accepted":True,"callback_status":None,"records":[row]}}
        stats=probe.bar_stats(payload,"300114.SZ","2025-01-02","minute")
        self.assertTrue(probe.matches_daily(stats,{"vol":1,"amount":0.2,"open":2,"high":2,"low":2,"close":2}))
        with self.assertRaises(ValueError):
            probe.bar_stats(payload,"302132.SZ","2025-01-02","minute")
        with self.assertRaises(ValueError):
            probe.bar_stats(payload,"300114.SZ","2025-01-03","minute")
        payload["response"]["records"]=[row,row]
        with self.assertRaises(ValueError):
            probe.bar_stats(payload,"300114.SZ","2025-01-02","minute")

    def test_auction_cannot_exceed_first_minute_or_be_one_sided(self):
        minute={"response":{"records":[{"kline_time":202501020930,"volume_trade":20000,
            "value_trade":40000000,"low_price":1900000,"high_price":2100000}]}}
        snapshot={"response":{"callback_status":0,"records":[{"trade_time":"2025-01-02T01:25:00+00:00",
            "volume":100,"amount":200,"last":2}]}}
        self.assertEqual(probe.auction_check(minute,snapshot),"PASS")
        snapshot["response"]["records"][0]["volume"]=200
        self.assertEqual(probe.auction_check(minute,snapshot),"CONFLICT")
        snapshot["error"]="ValueError: code entry is None"
        self.assertEqual(probe.auction_check(minute,snapshot),"SNAPSHOT_UNAVAILABLE")


if __name__=="__main__":
    unittest.main()
