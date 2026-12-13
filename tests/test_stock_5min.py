"""临时库中的五分钟语义、版本同步和中断恢复；不连接生产库或供应商。"""

from datetime import date, time
import io
import json
import math
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout

import duckdb
import polars as pl
import pyarrow.parquet as pq

from quant_data import db
from quant_data.datasets.stock_daily import StockDailyDataset
from quant_data.datasets.stock_1min import Stock1MinDataset
from quant_data.datasets import stock_1min_storage as minute
from quant_data.datasets import stock_5min as five


def traded(close, volume=100, amount=None, *, open=None, high=None, low=None):
    return ("TRADED", open if open is not None else close, high if high is not None else close,
            low if low is not None else close, close, volume, amount)


SUSPENDED = ("SUSPENDED", None, None, None, None, 0, 0)
NO_TRADE = ("NO_TRADE", None, None, None, None, 0, 0)


class Stock5MinTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.path = self.folder / "warehouse.duckdb"
        self.root = self.folder / "stock_5min"
        self.con = duckdb.connect(str(self.path))
        self.addCleanup(self.con.close)
        db.initialize(self.con, Stock1MinDataset())
        db.initialize(self.con, StockDailyDataset())
        self.con.execute("INSERT INTO meta.run(run_id,dataset,params,status,artifact_dir) VALUES ('fixture','fixture','{}','SUCCESS','test')")

    def publish(self, dataset, unit, row_count):
        publication = self.con.execute("""INSERT INTO meta.publication(dataset,unit_key,row_count,run_id)
            VALUES (?,?,?,'fixture') RETURNING publication_id""", [dataset, unit, row_count]).fetchone()[0]
        self.con.execute("""INSERT INTO meta.coverage(dataset,unit_key,status,publication_id) VALUES (?,?,'PUBLISHED',?)
            ON CONFLICT(dataset,unit_key) DO UPDATE SET status='PUBLISHED',publication_id=excluded.publication_id
        """, [dataset, unit, publication])
        return publication

    def seed(self, code="000001.SZ", day="2020-03-12", *, events=None, default=NO_TRADE, published=True):
        events = events or {}
        times = [time(h, m) for h, start, end in ((9, 30, 60), (10, 0, 60), (11, 0, 30),
                                                 (13, 0, 60), (14, 0, 60)) for m in range(start, end)]
        if code.endswith(".BJ"):
            times.extend([time(11, 30), time(15)])
        if "09:25" in events:
            times.append(time(9, 25))
        rows = [(code, date.fromisoformat(day), t, *events.get(t.strftime("%H:%M"), default)) for t in sorted(times)]
        frame = pl.DataFrame(rows, schema=Stock1MinDataset.schema, orient="row")
        with db.registered(self.con, "fixture_minutes", frame) as relation:
            self.con.execute(f"INSERT INTO canonical.stock_1min_hot SELECT * FROM {relation}")
        if published:
            self.publish("stock_1min", f"{code}:{day}", len(rows))

    def daily(self, code="000001.SZ", day="2020-03-12", pre_close=10, *, published=True):
        self.con.execute("""INSERT INTO canonical.stock_daily VALUES (?,?::DATE,10,10,10,10,?,0,0,1,1)""",
                         [code, day, pre_close])
        if published:
            count = self.con.execute("SELECT count(*) FROM canonical.stock_daily WHERE trade_date=?::DATE", [day]).fetchone()[0]
            self.publish("stock_daily", day, count)

    def sync(self, **kwargs):
        return five.sync(self.con, root=self.root, **kwargs)

    def row(self, code="000001.SZ", day="2020-03-12", bar="09:30"):
        cursor = self.con.execute("""SELECT * FROM serving.stock_5min
            WHERE ts_code=? AND trade_date=?::DATE AND bar_time=?::TIME""", [code, day, bar])
        return dict(zip([d[0] for d in cursor.description], cursor.fetchone()))

    def snapshot(self):
        # 派生维护不应新增采集审计或改动权威事实。
        return [self.con.execute(sql).fetchall() for sql in (
            "SELECT * FROM canonical.stock_1min ORDER BY ts_code,trade_date,bar_time",
            "SELECT * FROM canonical.stock_daily ORDER BY ts_code,trade_date",
            "SELECT * FROM meta.coverage ORDER BY dataset,unit_key",
            "SELECT * FROM meta.publication ORDER BY publication_id",
            "SELECT * FROM meta.run ORDER BY run_id")]

    def test_three_stages_features_schema_encodings_and_native_readers(self):
        self.daily()
        self.seed(events={"09:25": traded(11, 100, 1100),
                          "09:30": traded(10.5, 200, 2100, open=10.8, high=11, low=10.4),
                          "09:32": traded(11.5, 300, 3450, open=10.5, high=12, low=10.5),
                          "09:34": traded(11.5, 100, None, high=12, low=10.5)})
        before = self.snapshot()
        self.assertEqual(self.sync()["updated_days"], ["2020-03-12"])
        self.assertEqual(self.snapshot(), before)
        row = self.row()
        self.assertEqual([row[c] for c in ("status", "open", "high", "low", "close", "volume", "signed_volume", "traded_bar_cnt", "hl_order")],
                         ["TRADED", 11, 12, 10.4, 11.5, 700, 200, 3, 2])
        self.assertIsNone(row["amount"])
        self.assertIsNone(row["vwap"])
        self.assertEqual(row["reference_price"], 11.5)
        self.assertAlmostEqual(row["twap_1m"], 11.1, places=5)
        down, up = math.log(10.5 / 11), math.log(11.5 / 10.5)
        self.assertAlmostEqual(row["rv_1m"], down**2 + up**2, places=8)
        self.assertAlmostEqual(row["rv_up_1m"], up**2, places=8)
        next_row = self.row(bar="09:35")
        self.assertEqual([next_row[c] for c in ("status", "reference_price", "twap_1m", "volume", "signed_volume", "amount", "rv_1m", "traded_bar_cnt")],
                         ["NO_TRADE", 11.5, 11.5, 0, 0, 0, 0, 0])
        self.assertIsNone(next_row["hl_order"])
        self.assertEqual([(r[0], r[1]) for r in self.con.execute("DESCRIBE serving.stock_5min").fetchall()], five.VIEW_SCHEMA)
        path = minute.day_file(self.root, "2020-03-12")
        parquet = pq.ParquetFile(path)
        self.assertEqual(parquet.schema_arrow, five.FILE_SCHEMA)
        self.assertEqual(parquet.metadata.num_rows, 48)
        for i, name in enumerate(five.FILE_SCHEMA.names):
            meta = parquet.metadata.row_group(0).column(i)
            self.assertEqual(meta.compression, "ZSTD")
            self.assertIn(five.COLUMN_ENCODINGS.get(name, "RLE_DICTIONARY"), meta.encodings)
        self.assertEqual(pl.read_parquet(path).height, 48)
        self.assertEqual(self.con.execute("SELECT count(*) FROM read_parquet(?)", [str(path)]).fetchone()[0], 48)
        self.assertEqual(five.verify(self.con, with_hashes=True)["status"], "OK")
        # 真实只读 CLI 在已有文件上也只能检查，不能改库或清理 staging。
        from quant_data.__main__ import main
        leftover = self.root / "staging" / "leftover"
        leftover.parent.mkdir()
        leftover.write_text("keep on read-only commands")
        self.con.close()
        stamp = self.path.stat().st_mtime_ns
        for command in ("status", "verify"):
            argv = ["quant-data", "minute-5min", command, "--db", str(self.path)]
            if command == "verify":
                argv.append("--with-hashes")
            output = io.StringIO()
            with patch("sys.argv", argv), redirect_stdout(output):
                self.assertEqual(main(), 0, output.getvalue())
            self.assertEqual(json.loads(output.getvalue())["status"], "OK")
        self.assertEqual(self.path.stat().st_mtime_ns, stamp)
        self.assertTrue(leftover.exists())

    def test_no_auction_pre_close_anchor_unknown_propagation_and_all_suspended(self):
        self.daily()
        self.seed(events={"09:30": traded(11, 100, 1100)})
        self.daily("000002.SZ", pre_close=None)
        self.seed("000002.SZ", events={"09:32": traded(11, 100, 1100)})
        self.daily("000003.SZ", pre_close=10)
        self.seed("000003.SZ", default=SUSPENDED)
        self.daily("000004.SZ", pre_close=0)
        self.seed("000004.SZ", events={"09:30": traded(11, 100, 1100)})
        # 日线有残留行但无 PUBLISHED 版本时不得作为锚点（另一个交易日）。
        self.daily(day="2020-03-13", published=False)
        self.seed(day="2020-03-13", events={"09:30": traded(11, 100, 1100)})
        self.sync()
        self.assertAlmostEqual(self.row()["rv_1m"], math.log(11 / 10)**2, places=8)
        self.assertEqual(self.row()["vwap"], 11)
        unknown = self.row("000002.SZ")
        for column in ("signed_volume", "twap_1m", "rv_1m", "rv_up_1m"):
            self.assertIsNone(unknown[column])
        self.assertEqual(self.row("000002.SZ", bar="09:35")["rv_1m"], 0)
        suspended = self.row("000003.SZ")
        self.assertEqual(suspended["status"], "SUSPENDED")
        self.assertEqual(suspended["reference_price"], 10)
        self.assertIsNone(suspended["twap_1m"])
        self.assertIsNone(suspended["rv_1m"])
        self.assertIsNone(self.row(day="2020-03-13")["signed_volume"])
        self.assertIsNone(self.row(day="2020-03-13")["rv_1m"])
        self.assertEqual(self.row("000004.SZ")["signed_volume"], 100)
        self.assertIsNone(self.row("000004.SZ")["rv_1m"])

    def test_extrema_ties_take_earliest_traded_slot_and_ignore_no_trade_ohlc(self):
        self.daily(pre_close=100)
        self.seed(events={"09:30": ("NO_TRADE", 100, 100, 100, 100, 0, 0),
                          "09:31": traded(10, 100, 1000, high=12, low=9),
                          "09:32": traded(11, 100, 1100, low=8),
                          "09:33": traded(9, 100, 900, high=10, low=8),
                          "09:34": traded(10, 100, 1000, high=12, low=9)})
        self.sync()
        row = self.row()
        self.assertEqual([row[c] for c in ("open", "high", "low", "close", "hl_order", "traded_bar_cnt")],
                         [10, 12, 8, 10, -1, 4])

    def test_auction_does_not_make_suspended_slot_eligible_and_unknown_auction_direction(self):
        self.daily()
        self.seed(events={"09:25": traded(11, 100, 1100), **{f"09:{m}": SUSPENDED for m in range(30, 35)}})
        self.daily("000002.SZ", pre_close=None)
        self.seed("000002.SZ", events={"09:25": traded(12, 100, 1200)})
        self.sync()
        row = self.row()
        self.assertEqual([row[c] for c in ("status", "volume", "signed_volume", "traded_bar_cnt", "hl_order")],
                         ["TRADED", 100, 100, 1, 0])
        self.assertIsNone(row["twap_1m"])
        self.assertIsNone(row["rv_1m"])
        self.assertEqual(self.row(bar="09:35")["twap_1m"], 11)
        unknown = self.row("000002.SZ")
        self.assertIsNone(unknown["signed_volume"])
        self.assertEqual(unknown["twap_1m"], 12)
        self.assertEqual(unknown["rv_1m"], 0)

    def test_bj_boundaries_merge_before_features_and_all_status_priorities(self):
        code = "920001.BJ"
        self.daily(code)
        self.seed(code, events={"11:29": traded(11, 100, 1100), "11:30": traded(12, 200, None),
                                "14:59": SUSPENDED, "15:00": traded(9, 300, 2700)})
        self.daily("920002.BJ")
        self.seed("920002.BJ", default=SUSPENDED, events={"11:30": NO_TRADE})
        self.sync()
        morning = self.row(code, bar="11:25")
        self.assertEqual([morning[c] for c in ("open", "high", "low", "close", "volume", "signed_volume", "traded_bar_cnt", "hl_order")],
                         [11, 12, 11, 12, 300, 300, 1, 0])
        self.assertIsNone(morning["amount"])
        self.assertAlmostEqual(morning["twap_1m"], 10.4, places=5)
        self.assertAlmostEqual(morning["rv_1m"], math.log(12 / 10)**2, places=8)
        closing = self.row(code, bar="14:55")
        self.assertEqual([closing[c] for c in ("close", "volume", "signed_volume", "traded_bar_cnt", "vwap")], [9, 300, -300, 1, 9])
        self.assertAlmostEqual(closing["rv_1m"], math.log(9 / 12)**2, places=8)
        priority = self.row("920002.BJ", bar="11:25")
        self.assertEqual(priority["status"], "NO_TRADE")
        self.assertEqual(priority["twap_1m"], 10)
        self.assertEqual(priority["rv_1m"], 0)
        self.assertEqual(self.con.execute("SELECT count(*) FROM serving.stock_5min").fetchone()[0], 96)

    def test_industry_refresh_failure_does_not_block_sync_or_verify(self):
        self.daily()
        self.seed()
        # 行业本批失败且没有可借用的行业 Coverage；分钟与日线齐备即可独立维护。
        self.con.execute("""INSERT INTO meta.run(run_id,dataset,params,status,artifact_dir)
                            VALUES ('industry','index_member_all','{}','FAILED','test')""")
        before = self.snapshot()
        self.assertEqual(self.sync()["updated_days"], ["2020-03-12"])
        self.assertEqual(five.verify(self.con)["synchronization"], "UP_TO_DATE")
        self.assertEqual(self.snapshot(), before)

    def test_incremental_versions_published_filter_and_source_immutability(self):
        self.daily()
        self.seed()
        self.seed("000002.SZ", events={"09:30": traded(100, 100, 10000)}, published=False)
        self.sync()
        path = minute.day_file(self.root, "2020-03-12")
        stamp = path.stat().st_mtime_ns
        self.assertEqual(self.sync()["skipped_days"], ["2020-03-12"])
        self.assertEqual(stamp, path.stat().st_mtime_ns)
        self.assertEqual(self.con.execute("SELECT DISTINCT ts_code FROM serving.stock_5min").fetchall(), [("000001.SZ",)])
        self.con.execute("UPDATE canonical.stock_daily SET pre_close=12")
        self.publish("stock_daily", "2020-03-12", 1)
        self.assertEqual(five.status(self.con)["synchronization"], "STALE_OR_MISSING")
        self.assertEqual(self.sync()["updated_days"], ["2020-03-12"])
        # 在真正的状态事务内失败也必须回滚状态，保留可重算的已安装文件。
        self.publish("stock_1min", "000001.SZ:2020-03-12", 240)
        record = self.con.execute("SELECT * FROM storage.stock_5min_day").fetchall()
        with patch.object(five, "_ensure_view", side_effect=RuntimeError("transaction failure")):
            with self.assertRaisesRegex(RuntimeError, "transaction failure"):
                self.sync()
        self.assertEqual(self.con.execute("SELECT * FROM storage.stock_5min_day").fetchall(), record)
        self.assertEqual(self.sync()["updated_days"], ["2020-03-12"])
        self.assertEqual(self.row()["reference_price"], 12)
        self.publish("stock_1min", "000001.SZ:2020-03-12", 240)
        self.assertEqual(self.sync()["updated_days"], ["2020-03-12"])

    def test_missing_bad_schema_unreadable_and_wrong_row_count_are_rebuilt(self):
        self.daily()
        self.seed()
        self.sync()
        path = minute.day_file(self.root, "2020-03-12")
        for damage in ("missing", "unreadable", "schema", "rows"):
            with self.subTest(damage=damage):
                table = pq.ParquetFile(path).read()
                if damage == "missing":
                    path.unlink()
                elif damage == "unreadable":
                    path.write_bytes(b"interrupted parquet")
                else:
                    table = table.drop(["rv_1m"]) if damage == "schema" else table.slice(0, 47)
                    pq.write_table(table, path, compression="zstd", use_dictionary=[n for n in table.column_names if n not in five.COLUMN_ENCODINGS],
                                   column_encoding={k:v for k,v in five.COLUMN_ENCODINGS.items() if k in table.column_names})
                self.assertEqual(five.verify(self.con)["status"], "FAILED")
                self.assertEqual(self.sync()["updated_days"], ["2020-03-12"])
                self.assertEqual(five.verify(self.con, with_hashes=True)["status"], "OK")

    def test_install_without_state_commit_recomputes_orphan_and_cleans_staging(self):
        self.daily()
        self.seed()
        with patch.object(five, "_record_day", side_effect=RuntimeError("interrupted after install")):
            with self.assertRaisesRegex(RuntimeError, "after install"):
                self.sync()
        self.assertEqual(five.status(self.con)["orphan_files"], ["2020-03-12"])
        staging = self.root / "staging" / "abandoned" / "temp"
        staging.parent.mkdir(parents=True)
        staging.write_text("leftover")
        with patch.object(five, "_build_day", wraps=five._build_day) as build:
            self.assertEqual(five.sync(self.con)["updated_days"], ["2020-03-12"])
            build.assert_called_once()
        self.assertFalse((self.root / "staging").exists())
        self.assertEqual(five.verify(self.con)["status"], "OK")
        # 已登记日期也可能在替换新版本后中断；旧指纹要求重算而非接受磁盘上的新文件。
        self.publish("stock_1min", "000001.SZ:2020-03-12", 240)
        with patch.object(five, "_record_day", side_effect=RuntimeError("interrupted")):
            with self.assertRaises(RuntimeError):
                self.sync()
        self.assertEqual(self.sync()["updated_days"], ["2020-03-12"])

    def test_orphan_cleanup_unknown_paths_block_and_last_day_removes_view(self):
        self.daily()
        self.seed()
        self.sync()
        orphan = minute.day_file(self.root, "2020-03-11")
        orphan.parent.mkdir(parents=True)
        shutil.copyfile(minute.day_file(self.root, "2020-03-12"), orphan)
        self.assertEqual(self.sync()["removed_days"], ["2020-03-11"])
        unknown = self.root / "files" / "unrecognized"
        unknown.mkdir()
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            self.sync(start_date="20200312", end_date="20200312")
        self.assertTrue(unknown.is_dir())
        unknown.rmdir()
        self.con.execute("UPDATE meta.coverage SET status='FAILED',publication_id=NULL WHERE dataset='stock_1min'")
        self.assertEqual(self.sync()["removed_days"], ["2020-03-12"])
        self.assertFalse(minute.day_file(self.root, "2020-03-12").exists())
        self.assertFalse(five.status(self.con)["view_exists"])
        self.assertEqual(five.verify(self.con)["status"], "OK")

    def test_scoped_sync_keeps_unregistered_orphan_out_of_sql_view(self):
        self.seed()
        self.seed(day="2020-03-13", events={"09:30": traded(11, 100, 1100)})
        self.sync()
        self.con.execute("DELETE FROM storage.stock_5min_day WHERE trade_date='2020-03-13'")
        self.sync(start_date="20200312", end_date="20200312")
        self.assertEqual(self.con.execute("SELECT DISTINCT trade_date::VARCHAR FROM serving.stock_5min").fetchall(), [("2020-03-12",)])
        self.assertEqual(five.status(self.con)["orphan_files"], ["2020-03-13"])
        self.assertEqual(self.sync()["updated_days"], ["2020-03-13"])

    def test_unknown_partition_files_dates_and_symlinks_are_not_deleted(self):
        self.sync()
        for name in ("trade_date=2020-02-30", "misc"):
            path = self.root / "files" / name
            path.mkdir(parents=True)
            with self.assertRaisesRegex(ValueError, "Unexpected"):
                self.sync()
            self.assertTrue(path.exists())
            path.rmdir()
        partition = self.root / "files" / "trade_date=2020-03-12"
        partition.mkdir()
        outside = self.folder / "outside"
        outside.write_text("preserve")
        link = partition / "data.parquet"
        link.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            self.sync()
        self.assertEqual(outside.read_text(), "preserve")
        link.unlink()
        extra = partition / "notes.txt"
        extra.write_text("preserve")
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            self.sync()
        self.assertTrue(extra.exists())

    def test_cold_hot_routing_scoped_sync_and_unpublished_cold_residue(self):
        self.seed()
        self.seed("000002.SZ", published=False)
        self.seed(day="2020-03-13")
        cold = self.folder / "cold"
        minute.export_day_file(self.con, "canonical.stock_1min_hot", "2020-03-12", cold)
        minute.enable_cold_hot(self.con, "2020-03-12", cold)
        self.con.execute("DELETE FROM canonical.stock_1min_hot WHERE trade_date='2020-03-12'")
        self.assertEqual(self.sync(start_date="20200312", end_date="20200312")["updated_days"], ["2020-03-12"])
        self.assertEqual(five.status(self.con)["stale_or_missing_days"][0]["trade_date"], "2020-03-13")
        self.assertEqual(self.sync()["updated_days"], ["2020-03-13"])
        self.assertEqual(self.con.execute("SELECT count(*) FROM serving.stock_5min").fetchone()[0], 96)
        with self.assertRaisesRegex(ValueError, "root differs"):
            five.sync(self.con, root=cold)
        self.assertEqual(five.verify(self.con, with_hashes=True)["status"], "OK")

    def test_bad_upstream_grid_and_staging_failure_protect_existing_day(self):
        self.seed()
        self.sync()
        path = minute.day_file(self.root, "2020-03-12")
        digest = minute.file_sha256(path)
        record = self.con.execute("SELECT * FROM storage.stock_5min_day").fetchall()
        self.publish("stock_1min", "000001.SZ:2020-03-12", 240)
        with patch.object(five.pq, "write_table", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(OSError, "disk full"):
                self.sync()
        self.assertEqual(minute.file_sha256(path), digest)
        self.assertEqual(self.con.execute("SELECT * FROM storage.stock_5min_day").fetchall(), record)
        self.con.execute("DELETE FROM canonical.stock_1min_hot WHERE bar_time='09:31'")
        self.publish("stock_1min", "000001.SZ:2020-03-12", 239)
        with self.assertRaisesRegex(ValueError, "grid/Publication"):
            self.sync()
        self.assertEqual(minute.file_sha256(path), digest)

    def test_verify_checks_view_formulas_and_hashes_and_sync_repairs_view(self):
        self.seed()
        self.sync()
        self.con.execute("""CREATE OR REPLACE VIEW serving.stock_5min AS
            SELECT * REPLACE (0::DOUBLE AS vwap) FROM (""" + five._view_select(self.root) + ")")
        self.assertIn("stock_5min View definition differs from contract", five.verify(self.con)["errors"])
        self.assertEqual(self.sync()["skipped_days"], ["2020-03-12"])
        self.con.execute("UPDATE storage.stock_5min_day SET file_sha256='incorrect'")
        self.assertEqual(five.verify(self.con)["status"], "OK")
        self.assertEqual(five.verify(self.con, with_hashes=True)["status"], "FAILED")

    def test_cli_read_only_empty_initialization_date_gates_and_writer_gates(self):
        from quant_data.__main__ import main
        self.con.close()
        before = self.path.stat().st_mtime_ns
        for command in ("status", "verify"):
            output = io.StringIO()
            with patch("sys.argv", ["quant-data", "minute-5min", command, "--db", str(self.path)]), redirect_stdout(output):
                self.assertEqual(main(), 1)
            self.assertIsNone(json.loads(output.getvalue())["config"])
        self.assertEqual(self.path.stat().st_mtime_ns, before)
        self.assertFalse(self.root.exists())
        argv = ["quant-data", "minute-5min", "sync", "--db", str(self.path), "--root", str(self.root)]
        with patch("sys.argv", argv), redirect_stdout(io.StringIO()):
            self.assertEqual(main(), 0)
        self.con = duckdb.connect(str(self.path))
        self.addCleanup(self.con.close)
        self.assertEqual(five.verify(self.con)["status"], "OK")
        for start, end in (("20200312", None), ("2020-03-12", "20200312"), ("20200313", "20200312"), ("20200230", "20200312")):
            with self.subTest(start=start, end=end), self.assertRaises(ValueError):
                self.sync(start_date=start, end_date=end)
        with patch.object(minute, "pending_repairs", return_value=[{"run_id":"pending"}]):
            with self.assertRaisesRegex(ValueError, "recover first"):
                self.sync()
        self.con.execute("INSERT INTO meta.run(run_id,dataset,params,status,artifact_dir) VALUES ('active','stock_1min','{}','RUNNING','fixture')")
        with self.assertRaisesRegex(ValueError, "no active minute Run"):
            self.sync()
        self.assertEqual(self.con.execute("SELECT status FROM meta.run WHERE run_id='active'").fetchone()[0], "RUNNING")


if __name__ == "__main__":
    unittest.main()
