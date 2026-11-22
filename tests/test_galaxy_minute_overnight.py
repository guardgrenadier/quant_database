"""夜间调度的关键行为：未知日错误继续、恢复不重跑、熔断不跨日绕过。"""

import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import duckdb

from scripts import run_galaxy_minute_gap_repair as gap_repair
from scripts import run_galaxy_minute_overnight as runner


class GalaxyOvernightTest(unittest.TestCase):
    def test_unknown_day_error_continues_and_resume_does_not_rerun(self):
        with tempfile.TemporaryDirectory() as directory:
            args = SimpleNamespace(work_dir=Path(directory), db=Path(directory) / "test.duckdb", pilot_only=False)
            success = {"date": "20260420", "status": "SUCCESS", "published": 2, "publication_rows": 480}
            with patch.object(runner.overnight, "assert_no_lock"), \
                 patch.object(runner.overnight, "assert_resources"), \
                 patch.object(runner, "execute_day", side_effect=[RuntimeError("unknown input"), success]) as execute:
                state = runner.run_days(args, ["20260417", "20260420"])
                self.assertEqual(execute.call_count, 2)
                self.assertEqual(state["day_status_counts"], {"FAILED": 1, "SUCCESS": 1})
                issue = json.loads((args.work_dir / "issues.jsonl").read_text())
                self.assertIn("unknown input", issue["error"])
                runner.run_days(args, ["20260417", "20260420"])
                self.assertEqual(execute.call_count, 2)

    def test_circuit_stops_before_next_day(self):
        with tempfile.TemporaryDirectory() as directory:
            args = SimpleNamespace(work_dir=Path(directory), db=Path(directory) / "test.duckdb", pilot_only=False)
            result = {"date": "20260417", "status": "FAILED",
                      "request_errors": [{"provider_code": -82, "error": "flow over limit"}]}
            with patch.object(runner.overnight, "assert_no_lock"), \
                 patch.object(runner.overnight, "assert_resources"), \
                 patch.object(runner, "execute_day", return_value=result) as execute:
                with self.assertRaisesRegex(RuntimeError, "circuit breaker"):
                    runner.run_days(args, ["20260417", "20260420"])
                self.assertEqual(execute.call_count, 1)

    def test_gap_report_uses_latest_checks_and_excludes_synthetic_requests(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = SimpleNamespace(work_dir=root, db=root / "test.duckdb",
                                   start="2013-01-01", end="2013-01-31")
            unit = "000001.SZ:2013-01-04"
            with duckdb.connect(str(args.db)) as con:
                con.execute((runner.PROJECT_ROOT / "src/quant_data/core/meta.sql").read_text())
                con.execute("""
                    INSERT INTO meta.run(run_id,dataset,params,status,artifact_dir) VALUES
                    ('r','stock_1min','{"start_date":"20130104","end_date":"2013-01-04","ts_codes":["000001.SZ"]}',
                     'FAILED','test');
                    INSERT INTO meta.run_unit(run_id,dataset,unit_key,scope_decision,status,stage,request_ids,check_ids)
                    VALUES ('r','stock_1min','000001.SZ:2013-01-04','IN_SCOPE','FAILED','validation','["a"]','[1]');
                    INSERT INTO meta.coverage(dataset,unit_key,status)
                    VALUES ('stock_1min','000001.SZ:2013-01-04','FAILED');
                    INSERT INTO meta.validation_check VALUES
                    ('r',1,'ERROR','source.request','fetch','["000001.SZ:2013-01-04"]','{}');
                    INSERT INTO meta.request_attempt(
                        run_id,request_id,attempt,api_name,params,fields,requested_at,elapsed_seconds,returned_fields,error
                    ) VALUES ('r','a',1,'tgw.QueryKline','{}','[]',current_timestamp,0,'[]',
                              'Not scheduled after Galaxy circuit breaker -82');
                """)
            plan = {"started_at": "2013-01-01T00:00:00+08:00", "units": [(unit, "FAILED")],
                    "before": [("2013", "FAILED", 1)]}
            records = [{"date": "20130104", "submitted_count": 1, "status": "FAILED"}]
            summary = gap_repair.collect_results(args, plan, records)
            self.assertEqual(summary["units_with_request_audit"], 1)
            self.assertEqual(summary["units_with_sdk_attempt"], 0)
            self.assertEqual(summary["latest_gap_units"], 1)
            self.assertEqual(json.loads((root / "latest-gaps.json").read_text())[0]["error_rules"],
                             ["source.request"])


if __name__ == "__main__":
    unittest.main()
