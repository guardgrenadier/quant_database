"""北交所银河修复执行器的 Unit 集合与已知错误边界测试。"""

import json
import unittest

import duckdb

from quant_data import db
from quant_data.datasets.stock_1min import Stock1MinDataset
from scripts import run_bj_minute_repair_overnight as repair


class BjRepairPolicyTest(unittest.TestCase):
    def setUp(self):
        self.con = duckdb.connect(":memory:")
        db.initialize(self.con, Stock1MinDataset())
        self.units = {"920000.BJ:2022-01-04", "920001.BJ:2022-01-04"}

    def tearDown(self):
        self.con.close()

    def write_partial_run(self, error_rule="source.daily_conflict", global_error=False):
        run_id = "repair-run"
        self.con.execute("""
            INSERT INTO meta.run(run_id,dataset,params,status,summary,artifact_dir)
            VALUES (?,'stock_1min','{}','PARTIAL',?, 'test')
        """, [run_id, json.dumps({"request_attempts": 2})])
        published, failed = sorted(self.units)
        self.con.execute("""
            INSERT INTO meta.run_unit(run_id,dataset,unit_key,scope_decision,status,stage,row_count)
            VALUES (?,'stock_1min',?,'IN_SCOPE','PUBLISHED','publish',242)
        """, [run_id, published])
        self.con.execute("""
            INSERT INTO meta.run_unit(run_id,dataset,unit_key,scope_decision,status,stage,row_count)
            VALUES (?,'stock_1min',?,'IN_SCOPE','FAILED','validation',0)
        """, [run_id, failed])
        publication_id = self.con.execute("""
            INSERT INTO meta.publication(dataset,unit_key,row_count,run_id) VALUES ('stock_1min',?,242,?)
            RETURNING publication_id
        """, [published, run_id]).fetchone()[0]
        self.con.execute("UPDATE meta.run_unit SET publication_id=? WHERE run_id=? AND unit_key=?",
                         [publication_id, run_id, published])
        self.con.execute("INSERT INTO meta.coverage VALUES ('stock_1min',?,'PUBLISHED',?,current_timestamp,NULL)",
                         [published, publication_id])
        self.con.execute("INSERT INTO meta.coverage VALUES ('stock_1min',?,'FAILED',NULL,current_timestamp,NULL)",
                         [failed])
        self.con.execute("""
            INSERT INTO meta.validation_check(run_id,check_id,level,rule,stage,units,detail)
            VALUES (?,0,'ERROR',?,'prepare',?,'{}')
        """, [run_id, error_rule, None if global_error else json.dumps([failed])])
        self.con.execute("UPDATE meta.run_unit SET check_ids='[0]' WHERE run_id=? AND unit_key=?",
                         [run_id, failed])
        return {"run_id": run_id, "status": "PARTIAL"}

    def test_known_unit_delivery_failure_allows_partial_repair(self):
        output = self.write_partial_run()
        result = repair.inspect_galaxy_run(self.con, output, self.units)
        self.assertEqual(result["problems"], [])
        self.assertEqual(result["published"], 1)
        self.assertEqual(result["failed"], 1)
        self.assertEqual(result["publication_rows"], 242)
        self.assertEqual(result["error_rules"], {"source.daily_conflict": 1})

    def test_global_or_unknown_rules_stop(self):
        output = self.write_partial_run(global_error=True)
        result = repair.inspect_galaxy_run(self.con, output, self.units)
        self.assertIn("Global check is not allowed: ERROR/source.daily_conflict", result["problems"])

    def test_unexpected_error_rule_stops(self):
        output = self.write_partial_run(error_rule="source.unexpected")
        result = repair.inspect_galaxy_run(self.con, output, self.units)
        self.assertIn("Unexpected ERROR rule: source.unexpected", result["problems"])

    def test_baseline_selects_only_latest_failed_daily_unit(self):
        self.write_partial_run(error_rule="local.daily_conflict")
        baseline = repair.current_bj_baseline(self.con)
        self.assertEqual(len(baseline), 1)
        self.assertEqual(baseline[0]["unit_key"], "920001.BJ:2022-01-04")
        self.assertEqual(baseline[0]["rule"], "local.daily_conflict")

    def test_multi_day_range_allows_out_of_scope_calendar_units(self):
        output = self.write_partial_run()
        self.con.execute("""
            INSERT INTO meta.run_unit(run_id,dataset,unit_key,scope_decision,status,stage,row_count)
            VALUES ('repair-run','stock_1min','920000.BJ:2022-01-08','OUT_OF_SCOPE','OUT_OF_SCOPE','scope',0)
        """)
        result = repair.inspect_galaxy_run(self.con, output, self.units, allow_out_of_scope=True)
        self.assertEqual(result["problems"], [])


if __name__ == "__main__":
    unittest.main()
