"""stock_1min 热表、逻辑 View、外部冷文件及恢复协议测试。"""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import duckdb

from quant_data import db
from quant_data.datasets.stock_1min import Stock1MinDataset


class HotOnlyStorageTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.con = duckdb.connect(str(self.root / "warehouse.duckdb"))
        self.addCleanup(self.con.close)
        self.dataset = Stock1MinDataset()
        db.initialize(self.con, self.dataset)

    def test_hot_only_view_write_and_nullable_amount(self):
        kinds = dict(self.con.execute("""
            SELECT table_name,table_type FROM information_schema.tables
            WHERE table_schema='canonical' AND table_name IN ('stock_1min','stock_1min_hot')
        """).fetchall())
        self.assertEqual(kinds, {"stock_1min": "VIEW", "stock_1min_hot": "BASE TABLE"})
        self.con.execute("""
            INSERT INTO canonical.stock_1min_hot VALUES
            ('000001.SZ','2020-03-12','09:30','TRADED',10,11,9,10.5,100,NULL)
        """)
        self.assertEqual(self.con.execute(
            "SELECT ts_code,bar_time::VARCHAR,amount FROM canonical.stock_1min").fetchone(),
            ("000001.SZ", "09:30:00", None))
        # 重复初始化只能核对既有布局，不能把业务 View 或热行重置。
        db.initialize(self.con, self.dataset)
        self.assertEqual(self.con.execute("SELECT count(*) FROM canonical.stock_1min").fetchone()[0], 1)
        self.assertEqual(self.con.execute("""
            SELECT is_nullable FROM information_schema.columns
            WHERE table_schema='canonical' AND table_name='stock_1min_hot' AND column_name='amount'
        """).fetchone()[0], "YES")

    def test_legacy_native_logical_table_requires_explicit_migration(self):
        with duckdb.connect(":memory:") as legacy:
            legacy.execute("""
                CREATE SCHEMA canonical;
                CREATE TABLE canonical.stock_1min(
                    ts_code VARCHAR,trade_date DATE,bar_time TIME,status VARCHAR,
                    open DOUBLE,high DOUBLE,low DOUBLE,close DOUBLE,volume BIGINT,amount DOUBLE
                );
                INSERT INTO canonical.stock_1min VALUES
                ('old','2020-01-01','09:30','TRADED',1,1,1,1,1,1)
            """)
            with self.assertRaisesRegex(ValueError, "explicit migration"):
                db.initialize(legacy, Stock1MinDataset())
            self.assertEqual(legacy.execute("SELECT ts_code FROM canonical.stock_1min").fetchall(), [("old",)])
            self.assertEqual(legacy.execute("""
                SELECT count(*) FROM information_schema.tables
                WHERE table_schema='canonical' AND table_name='stock_1min_hot'
            """).fetchone()[0], 0)

    def test_status_verify_and_plan_promotion_reject_legacy_native_table_read_only(self):
        import io
        import json
        from contextlib import redirect_stdout
        from unittest.mock import patch
        from quant_data.__main__ import main
        legacy_path = self.root / "legacy.duckdb"
        with duckdb.connect(str(legacy_path)) as legacy:
            legacy.execute((Path(__file__).resolve().parent.parent / "src/quant_data/core/meta.sql").read_text())
            legacy.execute("""
                CREATE SCHEMA canonical;
                CREATE TABLE canonical.stock_1min(
                    ts_code VARCHAR,trade_date DATE,bar_time TIME,status VARCHAR,
                    open DOUBLE,high DOUBLE,low DOUBLE,close DOUBLE,volume BIGINT,amount DOUBLE
                );
            """)
        before_mtime = legacy_path.stat().st_mtime_ns
        for argv in (
            ["quant_data", "minute-storage", "status", "--db", str(legacy_path)],
            ["quant_data", "minute-storage", "verify", "--db", str(legacy_path)],
            ["quant_data", "minute-storage", "plan-promotion", "--db", str(legacy_path),
             "--cutoff", "2020-03-12", "--cold-root", str(self.root / "cold")],
        ):
            output = io.StringIO()
            with self.subTest(argv=argv[2]), patch("sys.argv", argv), redirect_stdout(output):
                self.assertEqual(main(), 1)
            payload = json.loads(output.getvalue())
            self.assertEqual(payload["status"], "FAILED")
            joined = payload.get("error", "") + " ".join(payload.get("errors", []))
            self.assertIn("explicit migration", joined)
        # 只读命令不得写入或留下 WAL 文件。
        self.assertFalse(Path(str(legacy_path) + ".wal").exists())
        self.assertEqual(legacy_path.stat().st_mtime_ns, before_mtime)


class ColdHotStorageTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.cold_root = self.root / "cold"
        self.con = duckdb.connect(str(self.root / "warehouse.duckdb"))
        self.addCleanup(self.con.close)
        self.dataset = Stock1MinDataset()
        db.initialize(self.con, self.dataset)

    def _publish(self, unit, run_id):
        self.con.execute("INSERT INTO meta.run(run_id,dataset,params,status,artifact_dir) "
                         "VALUES (?,'stock_1min','{}','SUCCESS','fixture')", [run_id])
        self.con.execute("INSERT INTO meta.coverage(dataset,unit_key,status) VALUES ('stock_1min',?,'PENDING')", [unit])
        publication = self.con.execute("""
            INSERT INTO meta.publication(dataset,unit_key,row_count,run_id) VALUES ('stock_1min',?,1,?)
            RETURNING publication_id
        """, [unit, run_id]).fetchone()[0]
        self.con.execute("UPDATE meta.coverage SET status='PUBLISHED',publication_id=? WHERE dataset='stock_1min' AND unit_key=?",
                         [publication, unit])

    def make_cold_hot(self):
        from quant_data.datasets import stock_1min_storage as storage
        self.con.execute("""
            INSERT INTO canonical.stock_1min_hot VALUES
            ('000001.SZ','2020-03-12','09:30','TRADED',10,11,9,10.5,100,NULL),
            ('000001.SZ','2020-03-13','09:30','TRADED',20,21,19,20.5,200,4100)
        """)
        self._publish("000001.SZ:2020-03-12", "cold-fixture")
        self._publish("000001.SZ:2020-03-13", "hot-fixture")
        storage.export_day_file(self.con, "canonical.stock_1min_hot", "2020-03-12", self.cold_root)
        storage.enable_cold_hot(self.con, "2020-03-12", self.cold_root)
        self.con.execute("DELETE FROM canonical.stock_1min_hot WHERE trade_date<=DATE '2020-03-12'")
        db.initialize(self.con, self.dataset)
        return storage

    def test_daily_file_view_schema_pruning_and_verify(self):
        storage = self.make_cold_hot()
        path = storage.day_file(self.cold_root, "2020-03-12")
        report = storage.inspect_day_file(self.con, path, "2020-03-12", with_hash=True)
        self.assertEqual((report["rows"], report["row_groups"]), (1, 1))
        self.assertEqual(self.con.execute("""
            SELECT trade_date::VARCHAR,bar_time::VARCHAR,amount FROM canonical.stock_1min ORDER BY trade_date
        """).fetchall(), [("2020-03-12", "09:30:00", None), ("2020-03-13", "09:30:00", 4100.0)])
        cold_plan = "\n".join(r[1] for r in self.con.execute(
            "EXPLAIN SELECT * FROM canonical.stock_1min WHERE trade_date=DATE '2020-03-12'").fetchall())
        hot_plan = "\n".join(r[1] for r in self.con.execute(
            "EXPLAIN SELECT * FROM canonical.stock_1min WHERE trade_date=DATE '2020-03-13'").fetchall())
        self.assertIn("READ_PARQUET", cold_plan.upper())
        self.assertNotIn("STOCK_1MIN_HOT", cold_plan.upper())
        self.assertIn("STOCK_1MIN_HOT", hot_plan.upper())
        self.assertNotIn("READ_PARQUET", hot_plan.upper())
        self.assertEqual(storage.status(self.con)["mode"], "COLD_HOT")
        verified = storage.verify(self.con, with_hashes=True)
        self.assertEqual(verified["status"], "OK", verified)
        self.assertEqual(verified["files"][0]["sha256"], report["sha256"])

    def test_missing_and_unexpected_files_fail_verification(self):
        storage = self.make_cold_hot()
        path = storage.day_file(self.cold_root, "2020-03-12")
        payload = path.read_bytes()
        path.unlink()
        missing = storage.verify(self.con)
        self.assertEqual(missing["status"], "FAILED")
        self.assertTrue(any("no daily file" in error or "Cannot query" in error for error in missing["errors"]))
        path.write_bytes(payload)
        extra = storage.day_file(self.cold_root, "2020-03-11")
        extra.parent.mkdir(parents=True)
        extra.write_bytes(payload)
        unexpected = storage.verify(self.con)
        self.assertEqual(unexpected["status"], "FAILED")
        self.assertTrue(any("no current published rows" in error for error in unexpected["errors"]))

    def test_hot_and_cold_request_boundaries(self):
        storage = self.make_cold_hot()
        storage.assert_hot_request(self.con, {"start_date": "20200313", "end_date": "20200314"})
        for start, end in (("20200312", "20200312"), ("20200312", "20200313")):
            with self.subTest(start=start, end=end), self.assertRaisesRegex(ValueError, "only writes dates after"):
                storage.assert_hot_request(self.con, {"start_date": start, "end_date": end})
        storage.assert_cold_request(self.con, {"start_date": "20130101", "end_date": "20200312"})
        with self.assertRaisesRegex(ValueError, "wholly cold"):
            storage.assert_cold_request(self.con, {"start_date": "20200312", "end_date": "20200313"})

    def test_status_and_verify_cli_need_no_credentials(self):
        import io
        import json
        from contextlib import redirect_stdout
        from unittest.mock import patch
        from quant_data.__main__ import main
        self.make_cold_hot()
        # 独立只读 CLI 遵循单库串行访问，先关闭写连接再启动只读命令。
        self.con.close()
        for name in ("status", "verify"):
            output = io.StringIO()
            with self.subTest(command=name), patch("sys.argv", ["quant_data", "minute-storage", name,
                                                                 "--db", str(self.root / "warehouse.duckdb")]), \
                    redirect_stdout(output):
                self.assertEqual(main(), 0)
            self.assertEqual(json.loads(output.getvalue())["status"], "OK")
        self.con = duckdb.connect(str(self.root / "warehouse.duckdb"))
        self.addCleanup(self.con.close)

    def test_inspect_lightweight_vs_ordering_and_null_hive_date(self):
        from quant_data.datasets import stock_1min_storage as storage
        self.make_cold_hot()
        bad_dir = self.root / "unsorted" / "trade_date=2020-03-12"
        bad_dir.mkdir(parents=True)
        bad_file = bad_dir / "data.parquet"
        self.con.execute(f"""
            COPY (
                SELECT * FROM (VALUES
                    ('000002.SZ', TIME '09:30:00', 'TRADED', 10.0::DOUBLE, 11.0::DOUBLE, 9.0::DOUBLE, 10.5::DOUBLE, 100::BIGINT, 1050.0::DOUBLE),
                    ('000001.SZ', TIME '09:30:00', 'TRADED', 10.0::DOUBLE, 11.0::DOUBLE, 9.0::DOUBLE, 10.5::DOUBLE, 100::BIGINT, 1050.0::DOUBLE)
                ) AS t(ts_code,bar_time,status,open,high,low,close,volume,amount)
            ) TO '{bad_file}' (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 1048576)
        """)
        # 轻量元数据模式只校验 Parquet footer 与目录名，不执行全表排序扫描。
        light = storage.inspect_day_file(self.con, bad_file, "2020-03-12", check_ordering=False)
        self.assertEqual(light["rows"], 2)
        with self.assertRaisesRegex(ValueError, "not sorted"):
            storage.inspect_day_file(self.con, bad_file, "2020-03-12", check_ordering=True)
        # Hive 默认空分区名会使 trade_date 解析为 NULL；IS DISTINCT FROM 必须拦截而非放过。
        null_dir = self.root / "null_hive" / "trade_date=__HIVE_DEFAULT_PARTITION__"
        null_dir.mkdir(parents=True)
        null_file = null_dir / "data.parquet"
        null_file.write_bytes(storage.day_file(self.cold_root, "2020-03-12").read_bytes())
        with self.assertRaisesRegex(ValueError, "trade_date"):
            storage.inspect_day_file(self.con, null_file, check_ordering=True)

    def test_verify_detects_inverted_view_cutoff_operators(self):
        storage = self.make_cold_hot()
        glob = str((self.cold_root / "files" / "*" / "*.parquet").resolve())
        # 两处都使用 <= cutoff 时，正则必须发现热分支比较符缺失。
        self.con.execute(f"""
            CREATE OR REPLACE VIEW canonical.stock_1min AS
            SELECT ts_code,trade_date::DATE AS trade_date,bar_time::TIME AS bar_time,status,
                   open,high,low,close,volume::BIGINT AS volume,amount::DOUBLE AS amount
            FROM read_parquet('{glob}', hive_partitioning=true, hive_types={{'trade_date':'DATE'}})
            WHERE trade_date <= DATE '2020-03-12'
            UNION ALL
            SELECT ts_code,trade_date,bar_time,status,open,high,low,close,volume,amount
            FROM canonical.stock_1min_hot
            WHERE trade_date <= DATE '2020-03-12'
        """)
        result = storage.verify(self.con)
        self.assertEqual(result["status"], "FAILED")
        self.assertTrue(any("Logical View" in error for error in result["errors"]))

    def test_ingest_cli_rejects_cold_and_cross_cutoff_ranges(self):
        import io
        import json
        from contextlib import redirect_stdout
        from unittest.mock import patch
        from quant_data.__main__ import main
        self.make_cold_hot()
        self.con.close()
        for start, end in (("20200312", "20200312"), ("20200312", "20200313")):
            output = io.StringIO()
            argv = ["quant_data", "ingest", "stock_1min", "--db", str(self.root / "warehouse.duckdb"),
                    "--start-date", start, "--end-date", end]
            with self.subTest(start=start, end=end), patch("sys.argv", argv), \
                    patch("quant_data.__main__.dotenv_values", return_value={"AD_USERNAME": "u", "AD_PASSWORD": "p"}), \
                    redirect_stdout(output):
                self.assertEqual(main(), 1)
            self.assertIn("cold_cutoff", json.loads(output.getvalue())["error"])
        self.con = duckdb.connect(str(self.root / "warehouse.duckdb"))
        self.addCleanup(self.con.close)


class PromotionStorageTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.cold_root = self.root / "cold"
        self.path = self.root / "warehouse.duckdb"
        self.con = duckdb.connect(str(self.path))
        self.addCleanup(self.con.close)
        db.initialize(self.con, Stock1MinDataset())

    def seed(self):
        self.con.execute("""
            INSERT INTO canonical.stock_1min_hot VALUES
            ('000001.SZ','2020-03-12','09:30','TRADED',10,11,9,10.5,100,NULL),
            ('000001.SZ','2020-03-13','09:30','TRADED',20,21,19,20.5,200,4100)
        """)
        for day in ("2020-03-12", "2020-03-13"):
            unit = f"000001.SZ:{day}"
            self.con.execute("INSERT INTO meta.run(run_id,dataset,params,status,artifact_dir) "
                             "VALUES (?,'stock_1min','{}','SUCCESS','fixture')", [f"run-{day}"])
            publication = self.con.execute("""
                INSERT INTO meta.publication(dataset,unit_key,row_count,run_id) VALUES ('stock_1min',?,1,?)
                RETURNING publication_id
            """, [unit, f"run-{day}"]).fetchone()[0]
            self.con.execute("INSERT INTO meta.coverage VALUES ('stock_1min',?,'PUBLISHED',?,current_timestamp,NULL)",
                             [unit, publication])

    def metadata(self):
        return [self.con.execute(sql).fetchall() for sql in (
            "SELECT * FROM meta.publication ORDER BY publication_id",
            "SELECT * FROM meta.coverage ORDER BY unit_key")]

    def test_promote_twice_moves_only_physical_rows(self):
        from quant_data.datasets import stock_1min_storage as storage
        self.seed()
        before = self.metadata()
        plan = storage.plan_promotion(self.con, "2020-03-12", self.cold_root)
        self.assertEqual((plan["previous_cutoff"], plan["hot_rows"]), (None, 1))
        first = storage.promote(self.con, "2020-03-12", self.cold_root)
        self.assertEqual(first["status"], "OK")
        self.assertEqual(self.con.execute(
            "SELECT trade_date::VARCHAR FROM canonical.stock_1min_hot").fetchall(), [("2020-03-13",)])
        self.assertEqual(self.con.execute("SELECT count(*) FROM canonical.stock_1min").fetchone()[0], 2)
        self.assertEqual(self.metadata(), before)
        second = storage.promote(self.con, "2020-03-13")
        self.assertEqual(second["plan"]["previous_cutoff"], "2020-03-12")
        self.assertEqual(self.con.execute("SELECT count(*) FROM canonical.stock_1min_hot").fetchone()[0], 0)
        self.assertEqual(self.con.execute("SELECT count(*) FROM canonical.stock_1min").fetchone()[0], 2)
        self.assertEqual(self.metadata(), before)
        self.assertEqual(storage.verify(self.con)["status"], "OK")
        with self.assertRaisesRegex(ValueError, "must advance"):
            storage.plan_promotion(self.con, "2020-03-13")

    def test_transaction_failure_restores_hot_only_and_cleans_new_file(self):
        from unittest.mock import Mock
        from quant_data.datasets import stock_1min_storage as storage
        self.seed()
        before = self.metadata()
        proxy = Mock(wraps=self.con)
        def execute(sql, *args):
            if " ".join(sql.split()).startswith("DELETE FROM canonical.stock_1min_hot"):
                raise RuntimeError("injected promotion transaction failure")
            return self.con.execute(sql, *args)
        proxy.execute.side_effect = execute
        with self.assertRaisesRegex(RuntimeError, "injected promotion"):
            storage.promote(proxy, "2020-03-12", self.cold_root)
        self.assertIsNone(storage.load_state(self.con))
        self.assertFalse(storage.day_file(self.cold_root, "2020-03-12").exists())
        self.assertEqual(self.con.execute("SELECT count(*) FROM canonical.stock_1min_hot").fetchone()[0], 2)
        self.assertEqual(self.con.execute("SELECT count(*) FROM canonical.stock_1min").fetchone()[0], 2)
        self.assertEqual(self.metadata(), before)

    def test_interrupted_residual_is_revalidated_and_reused(self):
        from quant_data.datasets import stock_1min_storage as storage
        self.seed()
        storage.export_day_file(self.con, "canonical.stock_1min_hot", "2020-03-12", self.cold_root)
        plan = storage.plan_promotion(self.con, "2020-03-12", self.cold_root)
        self.assertTrue(plan["days"][0]["existing_file"])
        self.assertTrue(plan["days"][0]["reusable_file"])
        result = storage.promote(self.con, "2020-03-12", self.cold_root)
        self.assertTrue(result["files"][0]["reused"])
        self.assertEqual(storage.verify(self.con)["status"], "OK")

    def test_corrupted_residual_is_rebuilt_and_stray_file_rejected_before_commit(self):
        from quant_data.datasets import stock_1min_storage as storage
        self.seed()
        residual = storage.day_file(self.cold_root, "2020-03-12")
        residual.parent.mkdir(parents=True, exist_ok=True)
        residual.write_bytes(b"corrupted-partial-parquet")
        plan = storage.plan_promotion(self.con, "2020-03-12", self.cold_root)
        self.assertTrue(plan["days"][0]["existing_file"])
        self.assertFalse(plan["days"][0]["reusable_file"])
        # 杂文件必须在事务提交和删除热行前被拦截。
        stray = self.cold_root / "files" / "trade_date=2020-03-12" / "stray.parquet"
        stray.write_bytes(b"stray")
        with self.assertRaisesRegex(ValueError, "Unexpected file in cold query path"):
            storage.promote(self.con, "2020-03-12", self.cold_root)
        self.assertIsNone(storage.load_state(self.con))
        self.assertEqual(self.con.execute("SELECT count(*) FROM canonical.stock_1min_hot").fetchone()[0], 2)
        stray.unlink()
        result = storage.promote(self.con, "2020-03-12", self.cold_root)
        self.assertFalse(result["files"][0]["reused"])
        self.assertEqual(storage.verify(self.con)["status"], "OK")

    def test_plan_and_promote_cli(self):
        import io
        import json
        from contextlib import redirect_stdout
        from unittest.mock import patch
        from quant_data.__main__ import main
        self.seed()
        self.con.close()
        for name in ("plan-promotion", "promote"):
            output = io.StringIO()
            argv = ["quant_data", "minute-storage", name, "--db", str(self.path),
                    "--cutoff", "2020-03-12", "--cold-root", str(self.cold_root)]
            with patch("sys.argv", argv), redirect_stdout(output):
                self.assertEqual(main(), 0)
            self.assertEqual(json.loads(output.getvalue())["status"], "OK")
        self.con = duckdb.connect(str(self.path))
        self.addCleanup(self.con.close)


class ColdRepairTest(unittest.TestCase):
    DAY = "2020-03-12"
    DAY_NUMBER = "20200312"
    SOURCE_SCHEMA = __import__("polars").Schema({
        "code": __import__("polars").String, "trade_time": __import__("polars").String,
        "date": __import__("polars").String, "open": __import__("polars").Float32,
        "high": __import__("polars").Float32, "low": __import__("polars").Float32,
        "close": __import__("polars").Float32, "vol": __import__("polars").Float32,
        "amount": __import__("polars").Float32, "pre_close": __import__("polars").Float32,
        "change": __import__("polars").Float32, "pct_chg": __import__("polars").Float32,
    })

    def setUp(self):
        import polars as pl
        from quant_data.core import runner
        from quant_data.core.models import RunOptions
        from quant_data.datasets.bse_mapping import BseMappingDataset
        from quant_data.datasets.stock_basic import StockBasicDataset
        from quant_data.datasets.stock_daily import StockDailyDataset
        from quant_data.datasets.suspend_daily import SuspendDailyDataset
        from quant_data.datasets.trade_calendar import TradeCalendarDataset
        from quant_data.datasets import stock_1min_storage as storage
        from quant_data.sources.local.stock_1min import LocalParquetStock1MinAdapter
        self.pl, self.runner, self.RunOptions = pl, runner, RunOptions
        self.LocalAdapter, self.storage = LocalParquetStock1MinAdapter, storage
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.cold_root = self.root / "cold"
        self.path = self.root / "warehouse.duckdb"
        self.con = duckdb.connect(str(self.path))
        self.addCleanup(self.con.close)
        self.datasets = (TradeCalendarDataset(), SuspendDailyDataset(), StockBasicDataset(),
                         StockDailyDataset(), BseMappingDataset(), Stock1MinDataset())
        for dataset in self.datasets:
            db.initialize(self.con, dataset)
        self.con.execute("INSERT INTO canonical.trade_calendar VALUES ('SSE',?,true,NULL)", [self.DAY])
        self.con.execute("INSERT INTO meta.coverage VALUES ('trade_calendar','SSE:2020-03-12','PUBLISHED',1,current_timestamp,NULL)")
        for name in ("suspend_daily", "stock_daily"):
            self.con.execute("INSERT INTO meta.coverage VALUES (?,?,'PUBLISHED',1,current_timestamp,NULL)", [name, self.DAY])
        for code in ("000001.SZ", "000002.SZ"):
            self.con.execute("INSERT INTO canonical.stock_basic(ts_code,symbol,name,exchange,list_status,list_date) "
                             "VALUES (?,?,?,'SZSE','L','1991-04-03')", [code, code[:6], code])
        self.con.execute("INSERT INTO meta.coverage VALUES ('stock_basic','SNAPSHOT','PUBLISHED',1,current_timestamp,NULL)")
        self.con.execute("INSERT INTO canonical.bse_mapping VALUES ('映射','832000.BJ','920000.BJ','2017-03-29')")
        self.con.execute("INSERT INTO meta.coverage VALUES ('bse_mapping','SNAPSHOT','PUBLISHED',1,current_timestamp,NULL)")
        self.con.execute("INSERT INTO canonical.suspend_daily VALUES ('000002.SZ',?,'S',NULL)", [self.DAY])
        self.con.execute("INSERT INTO canonical.stock_daily VALUES ('000001.SZ',?,10,11,9,10.5,9.5,1,10,10,100)", [self.DAY])
        self.dataset = Stock1MinDataset()
        result = self.local_run(self.normal_rows())
        self.assertEqual(result.status, "SUCCESS", result.error)
        self.storage.promote(self.con, self.DAY, self.cold_root)
        self.assertEqual(self.storage.verify(self.con)["status"], "OK")

    @staticmethod
    def source_row(code, label, *, volume=100, amount=1000, close=10.0, high=10.0):
        return {"code": code, "trade_time": label, "date": ColdRepairTest.DAY_NUMBER,
                "open": 10.0, "high": high, "low": 9.0, "close": close,
                "vol": volume, "amount": amount, "pre_close": 9.5, "change": 0.5, "pct_chg": 5.0}

    def normal_rows(self):
        return [
            self.source_row("000001.SZ", "2020-03-12 09:30:00", volume=200, amount=2000),
            self.source_row("000001.SZ", "09:31", amount=1050, close=10.5, high=11.0),
            self.source_row("000001.SZ", "09:32", volume=0, amount=0),
            self.source_row("000001.SZ", "15:00"),
            self.source_row("000002.SZ", "09:30", volume=0, amount=0),
        ]

    def local_run(self, rows, *, cold=False):
        source_path = self.root / f"{self.DAY_NUMBER}.parquet"
        self.pl.DataFrame(rows, schema=self.SOURCE_SCHEMA, infer_schema_length=None).write_parquet(source_path)
        source = self.LocalAdapter.inspect(source_path)
        params = {"start_date": self.DAY_NUMBER, "end_date": self.DAY_NUMBER, "source": source}
        return self.runner.run(self.con, self.dataset, self.LocalAdapter(source), params,
                               self.RunOptions(self.root / "landing"),
                               publish_fn=self.storage.publish_cold if cold else __import__(
                                   "quant_data.core.publisher", fromlist=["publish"]).publish)

    def changed_rows_with_failure(self):
        rows = self.normal_rows()
        rows[1] = self.source_row("000001.SZ", "09:31", amount=1200, close=12.0, high=12.0)
        rows[-1] = self.source_row("000002.SZ", "09:31")
        return rows

    def test_partial_repair_preserves_failed_unit_and_full_day_file(self):
        unit = "000002.SZ:2020-03-12"
        old_coverage = self.con.execute("SELECT * FROM meta.coverage WHERE dataset='stock_1min' AND unit_key=?", [unit]).fetchone()
        result = self.local_run(self.changed_rows_with_failure(), cold=True)
        self.assertEqual(result.status, "PARTIAL", result.error)
        self.assertEqual([p.unit_key for p in result.publications], ["000001.SZ:2020-03-12"])
        self.assertEqual(result.publications[0].row_count, 241)
        self.assertEqual(self.con.execute("SELECT close FROM canonical.stock_1min WHERE ts_code='000001.SZ' "
                                          "AND bar_time='09:31'").fetchone()[0], 12.0)
        self.assertEqual(self.con.execute("SELECT status,count(*) FROM canonical.stock_1min "
                                          "WHERE ts_code='000002.SZ' GROUP BY status").fetchall(), [("SUSPENDED", 240)])
        self.assertEqual(self.con.execute("SELECT * FROM meta.coverage WHERE dataset='stock_1min' AND unit_key=?", [unit]).fetchone(),
                         old_coverage)
        self.assertEqual(self.storage.verify(self.con)["status"], "OK")
        self.assertEqual(self.storage.pending_repairs(self.con), [])

    def test_galaxy_repair_preserves_dispositions(self):
        from datetime import datetime, timezone
        from quant_data.core.models import RequestAttempt
        from quant_data.sources.galaxy.client import GalaxyResponse
        from quant_data.sources.galaxy.stock_1min import GalaxyStock1MinAdapter
        class Client:
            def fetch(self, requests, artifacts, allow_unrelated_evidence=False):
                responses, attempts = [], []
                for request in requests:
                    if request.kind == "kline":
                        def row(minute, volume=1000, amount=10000):
                            return {"security_code": "000001", "kline_time": 202003120000 + minute,
                                    "open_price": 10_000_000, "high_price": 11_000_000,
                                    "low_price": 9_000_000, "close_price": 10_500_000,
                                    "volume_trade": volume * 100, "value_trade": int(amount * 100000)}
                        rows = (row(930), row(931, 100, 1050), row(950, 1, 0))
                    else:
                        rows = ({"ts_code": "000001.SZ", "trade_time": "2020-03-12T01:25:00+00:00",
                                 "open": 10.0, "high": 10.0, "low": 10.0, "last": 10.0,
                                 "volume": 200, "amount": 2000},)
                    response = GalaxyResponse(request, "COMPLETE", tuple(rows), None, 0)
                    responses.append(response)
                    attempt = RequestAttempt(request.request_id, 1, "test.galaxy", {}, (),
                                             datetime.now(timezone.utc), 0, 200, 0, (), len(rows), None)
                    attempts.append(artifacts.record_attempt(attempt, {"rows": rows}))
                return tuple(responses), tuple(attempts)
        mapping = dict(self.con.execute("SELECT n_code,o_code FROM canonical.bse_mapping").fetchall())
        result = self.runner.run(self.con, self.dataset, GalaxyStock1MinAdapter(Client(), mapping),
                                 {"start_date": self.DAY_NUMBER, "end_date": self.DAY_NUMBER,
                                  "parallel": 2, "ts_codes": ["000001.SZ"]},
                                 self.RunOptions(self.root / "landing"), publish_fn=self.storage.publish_cold)
        self.assertEqual(result.status, "SUCCESS", result.error)
        self.assertEqual(self.con.execute("SELECT amount FROM canonical.stock_1min WHERE ts_code='000001.SZ' "
                                          "AND bar_time='09:50'").fetchone()[0], None)
        stored = self.con.execute("SELECT dispositions FROM meta.publication WHERE run_id=?", [result.run_id]).fetchone()[0]
        self.assertEqual(__import__("json").loads(stored)[0]["action"], "NULLIFY_INVALID_AMOUNT")
        self.assertEqual(self.storage.verify(self.con)["status"], "OK")

    def test_recover_precommit_restores_old_file_before_reconcile(self):
        import io
        import json
        from contextlib import redirect_stdout
        from unittest.mock import patch
        from quant_data.__main__ import main
        final = self.storage.day_file(self.cold_root, self.DAY)
        old_hash = self.storage.file_sha256(final)
        with patch("quant_data.core.publisher.write_success_metadata", side_effect=RuntimeError("before commit")), \
                patch.object(self.storage, "_restore_operation_files", side_effect=RuntimeError("interrupted cleanup")):
            result = self.local_run(self.changed_rows_with_failure(), cold=True)
        self.assertEqual(result.status, "FAILED")
        self.assertEqual(len(self.storage.pending_repairs(self.con)), 1)
        self.assertNotEqual(self.storage.file_sha256(final), old_hash)
        commands = [
            ["quant_data", "meta", "reconcile", "--db", str(self.path)],
            ["quant_data", "ingest", "stock_1min", "--db", str(self.path),
             "--start-date", self.DAY_NUMBER, "--end-date", self.DAY_NUMBER,
             "--source-parquet", str(self.root / f"{self.DAY_NUMBER}.parquet")],
        ]
        for argv in commands:
            output = io.StringIO()
            with patch("sys.argv", argv), patch("quant_data.__main__.dotenv_values", return_value={}), \
                    redirect_stdout(output):
                self.assertEqual(main(), 1)
            self.assertIn("recover", json.loads(output.getvalue())["error"])
            self.assertEqual(len(self.storage.pending_repairs(self.con)), 1)
        recovered = self.storage.recover(self.con)
        self.assertEqual(recovered["action"], "RESTORED_PRECOMMIT_FILES")
        self.assertEqual(self.storage.file_sha256(final), old_hash)
        self.assertEqual(self.con.execute("SELECT status FROM meta.run WHERE run_id=?", [result.run_id]).fetchone()[0], "FAILED")
        self.assertEqual(self.storage.verify(self.con)["status"], "OK")

    def test_recover_postcommit_keeps_new_file_and_detects_hash_change(self):
        import io
        import json
        from contextlib import redirect_stdout
        from unittest.mock import patch
        from quant_data.__main__ import main
        final = self.storage.day_file(self.cold_root, self.DAY)
        old_hash = self.storage.file_sha256(final)
        with patch.object(self.storage, "_verify_repair_files", side_effect=RuntimeError("post-commit interruption")):
            result = self.local_run(self.changed_rows_with_failure(), cold=True)
        self.assertEqual(result.status, "PARTIAL")
        committed_bytes = final.read_bytes()
        self.assertNotEqual(self.storage.file_sha256(final), old_hash)
        with final.open("ab") as stream:
            stream.write(b"corruption")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            self.storage.recover(self.con)
        final.write_bytes(committed_bytes)
        output = io.StringIO()
        with patch("sys.argv", ["quant_data", "minute-storage", "recover", "--db", str(self.path)]), \
                redirect_stdout(output):
            self.assertEqual(main(), 0)
        recovered = json.loads(output.getvalue())
        self.assertEqual(recovered["action"], "KEPT_COMMITTED_FILES")
        self.assertEqual(final.read_bytes(), committed_bytes)
        self.assertEqual(self.storage.verify(self.con)["status"], "OK")

    def test_local_repair_cli_uses_cold_publisher(self):
        import io
        import json
        from contextlib import redirect_stdout
        from unittest.mock import patch
        from quant_data.__main__ import main
        source = self.root / f"{self.DAY_NUMBER}.parquet"
        self.pl.DataFrame(self.normal_rows(), schema=self.SOURCE_SCHEMA).write_parquet(source)
        self.con.close()
        argv = ["quant_data", "minute-storage", "repair", "--db", str(self.path),
                "--landing-dir", str(self.root / "cli-landing"), "--start-date", self.DAY_NUMBER,
                "--end-date", self.DAY_NUMBER, "--source-parquet", str(source)]
        output = io.StringIO()
        with patch("sys.argv", argv), patch("quant_data.__main__.dotenv_values", return_value={}), redirect_stdout(output):
            self.assertEqual(main(), 0)
        self.assertEqual(json.loads(output.getvalue())["status"], "SUCCESS")
        self.con = duckdb.connect(str(self.path))
        self.addCleanup(self.con.close)
        self.assertEqual(self.storage.verify(self.con)["status"], "OK")

    def test_publish_cold_rejects_hot_units_and_rolls_back_on_dep_change(self):
        from unittest.mock import patch
        with self.assertRaisesRegex(ValueError, "rejects Units after cutoff"):
            self.storage.publish_cold(self.con, self.dataset, "candidate", ("000001.SZ:2020-03-13",), (), "hot-unit-run")
        final = self.storage.day_file(self.cold_root, self.DAY)
        old_hash = self.storage.file_sha256(final)
        with patch("quant_data.core.deps.recheck", side_effect=ValueError("upstream dependency changed")):
            result = self.local_run(self.changed_rows_with_failure(), cold=True)
        self.assertEqual(result.status, "FAILED")
        # 依赖变化触发自动回滚，旧冷文件完好且不残留待恢复日志或临时表。
        self.assertEqual(self.storage.file_sha256(final), old_hash)
        self.assertEqual(self.storage.pending_repairs(self.con), [])
        self.assertEqual(self.storage.verify(self.con)["status"], "OK")
        temp_tables = {r[0] for r in self.con.execute("SHOW TABLES").fetchall()}
        self.assertNotIn("_cold_expected", temp_tables)

    def test_precommit_rollback_removes_newly_created_cold_day_file(self):
        from unittest.mock import patch
        # 构造一个 cutoff 内原本无日文件的冷日（2020-03-11），测试首次创建失败时的文件清理。
        new_day = "2020-03-11"
        new_day_num = "20200311"
        self.con.execute("INSERT INTO canonical.trade_calendar VALUES ('SSE',?,true,NULL)", [new_day])
        self.con.execute("INSERT INTO meta.coverage VALUES ('trade_calendar','SSE:2020-03-11','PUBLISHED',1,current_timestamp,NULL)")
        for name in ("suspend_daily", "stock_daily"):
            self.con.execute("INSERT INTO meta.coverage VALUES (?,?,'PUBLISHED',1,current_timestamp,NULL)", [name, new_day])
        self.con.execute("INSERT INTO canonical.suspend_daily VALUES ('000002.SZ',?,'S',NULL)", [new_day])
        self.con.execute("INSERT INTO canonical.stock_daily VALUES ('000001.SZ',?,10,11,9,10.5,9.5,1,10,10,100)", [new_day])
        rows = [
            {**self.source_row("000001.SZ", "2020-03-11 09:30:00", volume=200, amount=2000), "date": new_day_num},
            {**self.source_row("000001.SZ", "09:31", amount=1050, close=10.5, high=11.0), "date": new_day_num},
            {**self.source_row("000001.SZ", "15:00"), "date": new_day_num},
            {**self.source_row("000002.SZ", "09:30", volume=0, amount=0), "date": new_day_num},
        ]
        source_path = self.root / f"{new_day_num}.parquet"
        self.pl.DataFrame(rows, schema=self.SOURCE_SCHEMA, infer_schema_length=None).write_parquet(source_path)
        source = self.LocalAdapter.inspect(source_path)
        params = {"start_date": new_day_num, "end_date": new_day_num, "source": source}
        new_final = self.storage.day_file(self.cold_root, new_day)
        self.assertFalse(new_final.exists())
        with patch("quant_data.core.publisher.write_success_metadata", side_effect=RuntimeError("commit failure")):
            result = self.runner.run(self.con, self.dataset, self.LocalAdapter(source), params,
                                     self.RunOptions(self.root / "landing"), publish_fn=self.storage.publish_cold)
        self.assertEqual(result.status, "FAILED")
        self.assertFalse(new_final.exists())
        self.assertFalse(new_final.parent.exists())
        self.assertEqual(self.storage.pending_repairs(self.con), [])
        self.assertEqual(self.storage.verify(self.con)["status"], "OK")

    def test_recover_reconciles_running_run_and_blocks_other_dataset_ingest(self):
        import io
        import json
        from contextlib import redirect_stdout
        from unittest.mock import patch
        from quant_data.__main__ import main
        final = self.storage.day_file(self.cold_root, self.DAY)
        old_hash = self.storage.file_sha256(final)
        # 模拟进程强杀（BaseException 绕过 runner.py 的 except Exception），留下真正的 RUNNING Run。
        with patch("quant_data.core.publisher.write_success_metadata", side_effect=KeyboardInterrupt("sigkill")), \
                patch.object(self.storage, "_restore_operation_files", side_effect=KeyboardInterrupt("sigkill")):
            with self.assertRaises(KeyboardInterrupt):
                self.local_run(self.changed_rows_with_failure(), cold=True)
        running_runs = self.con.execute("SELECT run_id FROM meta.run WHERE status='RUNNING'").fetchall()
        self.assertEqual(len(running_runs), 1)
        run_id = running_runs[0][0]
        self.assertEqual(len(self.storage.pending_repairs(self.con)), 1)
        # 未闭合冷修复期间，其他 Dataset 的普通 ingest 也必须先拒绝，不能触发 audit.reconcile。
        self.con.close()
        output = io.StringIO()
        argv = ["quant_data", "ingest", "stock_basic", "--db", str(self.path)]
        with patch("sys.argv", argv), patch("quant_data.__main__.dotenv_values", return_value={"TUSHARE_TOKEN": "tok"}), \
                redirect_stdout(output):
            self.assertEqual(main(), 1)
        self.assertIn("recover", json.loads(output.getvalue())["error"])
        self.con = duckdb.connect(str(self.path))
        self.addCleanup(self.con.close)
        self.assertEqual(self.con.execute("SELECT status FROM meta.run WHERE run_id=?", [run_id]).fetchone()[0], "RUNNING")
        # recover 先恢复旧文件，再经 audit.reconcile 收尾 RUNNING Run。
        recovered = self.storage.recover(self.con)
        self.assertEqual(recovered["action"], "RESTORED_PRECOMMIT_FILES")
        self.assertEqual(recovered["reconciled_runs"], [{"run_id": run_id, "status": "FAILED"}])
        self.assertEqual(self.storage.file_sha256(final), old_hash)
        self.assertEqual(self.con.execute("SELECT status FROM meta.run WHERE run_id=?", [run_id]).fetchone()[0], "FAILED")
        self.assertEqual(self.storage.verify(self.con)["status"], "OK")

    def test_recover_postcommit_reconciles_running_run_as_partial(self):
        from unittest.mock import patch
        final = self.storage.day_file(self.cold_root, self.DAY)
        old_hash = self.storage.file_sha256(final)
        with patch.object(self.storage, "_verify_repair_files", side_effect=KeyboardInterrupt("post-commit kill")):
            with self.assertRaises(KeyboardInterrupt):
                self.local_run(self.changed_rows_with_failure(), cold=True)
        running_runs = self.con.execute("SELECT run_id FROM meta.run WHERE status='RUNNING'").fetchall()
        self.assertEqual(len(running_runs), 1)
        run_id = running_runs[0][0]
        self.assertNotEqual(self.storage.file_sha256(final), old_hash)
        recovered = self.storage.recover(self.con)
        self.assertEqual(recovered["action"], "KEPT_COMMITTED_FILES")
        self.assertEqual(recovered["reconciled_runs"], [{"run_id": run_id, "status": "PARTIAL"}])
        self.assertEqual(self.con.execute("SELECT status FROM meta.run WHERE run_id=?", [run_id]).fetchone()[0], "PARTIAL")
        self.assertEqual(self.storage.verify(self.con)["status"], "OK")


if __name__ == "__main__":
    unittest.main()
