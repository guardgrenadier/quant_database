"""夜间调度的关键行为：未知日错误继续、恢复不重跑、熔断不跨日绕过。"""

import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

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


if __name__ == "__main__":
    unittest.main()
