"""首次冷热迁移的独立旧库、逐日无损对账与新路径安装 Pilot。"""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import duckdb

from quant_data import db
from quant_data.datasets.stock_1min import Stock1MinDataset
from quant_data.datasets import stock_1min_storage as storage
from scripts import migrate_stock_1min_cold_hot as migration


class Stock1MinMigrationTest(unittest.TestCase):
    def make_legacy_source(self, root, *, amount_not_null=False):
        path = root / "source-backup.duckdb"
        con = duckdb.connect(str(path))
        for dataset in migration.DATASETS:
            if dataset.name != "stock_1min":
                db.initialize(con, dataset)
        # 默认模拟已允许 NULL 成交额的旧原生表；amount_not_null 覆盖真实历史库的既有物理约束。
        legacy_ddl = Stock1MinDataset.ddl.split("-- 下游始终")[0].replace(
            "canonical.stock_1min_hot", "canonical.stock_1min")
        if amount_not_null:
            legacy_ddl = legacy_ddl.replace(
                "amount          DOUBLE CHECK", "amount          DOUBLE NOT NULL CHECK")
        con.execute(legacy_ddl)
        # 迁移只能放宽可空性，不能把既有非空成交额改成 NULL；两种夹具的其余业务值完全一致。
        con.execute("""
            INSERT INTO canonical.stock_1min VALUES
            ('000001.SZ','2020-03-11','09:30','TRADED',9,10,8,9.5,100,950),
            ('000001.SZ','2020-03-12','09:30','TRADED',10,11,9,10.5,100,?),
            ('000001.SZ','2020-03-13','09:30','TRADED',20,21,19,20.5,200,4100)
        """, [1050 if amount_not_null else None])
        con.execute("""
            INSERT INTO canonical.stock_daily VALUES
            ('000001.SZ','2020-03-11',9,10,8,9.5,9.0,0.5,5.5,10,95),
            ('000001.SZ','2020-03-12',10,11,9,10.5,9.5,1,10,10,100),
            ('000001.SZ','2020-03-13',20,21,19,20.5,19.5,1,20,20,200);
            INSERT INTO canonical.adj_factor VALUES
            ('000001.SZ','2020-03-11',1.0),
            ('000001.SZ','2020-03-12',1.0),
            ('000001.SZ','2020-03-13',1.0);
            INSERT INTO canonical.index_member_all VALUES
            ('L1',NULL,'L2',NULL,'L3',NULL,'000001.SZ',NULL,'2010-01-01',NULL,'Y');
            INSERT INTO meta.run(run_id,dataset,params,status,artifact_dir)
            VALUES ('fixture','fixture','{}','SUCCESS','fixture');
        """)
        publications = [("stock_1min", "000001.SZ:2020-03-11", 1),
                        ("stock_1min", "000001.SZ:2020-03-12", 1),
                        ("stock_1min", "000001.SZ:2020-03-13", 1),
                        ("stock_daily", "2020-03-11", 1), ("stock_daily", "2020-03-12", 1),
                        ("stock_daily", "2020-03-13", 1),
                        ("adj_factor", "2020-03-11", 1), ("adj_factor", "2020-03-12", 1),
                        ("adj_factor", "2020-03-13", 1),
                        ("index_member_all", "SNAPSHOT", 1)]
        for dataset, unit, rows in publications:
            publication = con.execute("""
                INSERT INTO meta.publication(dataset,unit_key,row_count,run_id) VALUES (?,?,?,'fixture')
                RETURNING publication_id
            """, [dataset, unit, rows]).fetchone()[0]
            con.execute("INSERT INTO meta.coverage VALUES (?,?,'PUBLISHED',?,current_timestamp,NULL)",
                        [dataset, unit, publication])
        con.close()
        return path

    def test_independent_candidate_reconciliation_dbt_and_path_install(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = self.make_legacy_source(root)
            source_identity = migration._identity(source)
            candidate = root / "candidate.duckdb"
            export = root / "export-cold"
            final_db = root / "installed" / "warehouse.duckdb"
            final_cold = root / "installed-cold"
            report_path = root / "pilot-report.json"
            arguments = ["--source-backup", str(source), "--cutoff", "2020-03-12",
                         "--export-root", str(export), "--candidate-path", str(candidate),
                         "--final-db-path", str(final_db), "--final-cold-root", str(final_cold),
                         "--report", str(report_path), "--install"]
            self.assertEqual(migration.main(arguments), 0)
            self.assertEqual(migration._identity(source), source_identity)
            report = __import__("json").loads(report_path.read_text())
            self.assertTrue(report["installed"])
            self.assertEqual([(row["rows"], row["source_only"], row["candidate_only"])
                              for row in report["daily_reconciliation"]], [(1, 0, 0), (1, 0, 0), (1, 0, 0)])
            self.assertEqual(report["sequence"]["source"], report["sequence"]["candidate"])
            self.assertEqual(report["cold_install_action"], "RENAMED_SAME_FILESYSTEM")
            self.assertFalse(export.exists())
            self.assertFalse((final_cold / "staging").exists())
            self.assertFalse((final_db.parent / f"{final_db.name}-validation").exists())
            self.assertEqual(report["canonical_reconciliation"]["stock_daily"],
                             {"rows": 3, "source_only": 0, "candidate_only": 0})
            self.assertEqual(report["queries"]["single_day_cold"]["rows"], 1)
            self.assertEqual(report["queries"]["single_day_cold"]["scanned_files"], 1)
            self.assertEqual(report["queries"]["single_day_cold"]["total_files"], 2)
            self.assertEqual(report["queries"]["single_week_cold"]["rows"], 2)
            self.assertEqual(report["dbt"]["status"], "OK")
            self.assertEqual(report["final_dbt"]["status"], "OK")
            with duckdb.connect(str(candidate), read_only=True) as con:
                self.assertEqual(con.execute("SELECT trade_date::VARCHAR FROM canonical.stock_1min_hot").fetchall(),
                                 [("2020-03-13",)])
                self.assertEqual(con.execute("SELECT count(*) FROM canonical.stock_1min").fetchone()[0], 3)
                self.assertEqual(con.execute("SELECT count(*) FROM meta.publication").fetchone()[0], 10)
            with duckdb.connect(str(final_db), read_only=True) as con:
                self.assertEqual(con.execute("SELECT count(*) FROM canonical.stock_1min").fetchone()[0], 3)
                self.assertEqual(storage.load_state(con)["cold_root"], str(final_cold))
                self.assertEqual(con.execute("SELECT amount FROM canonical.stock_1min "
                                             "WHERE trade_date='2020-03-12'").fetchone()[0], None)
                self.assertEqual(storage.verify(con, with_hashes=True)["status"], "OK")
                self.assertEqual(con.execute("SELECT count(*) FROM serving.stock_1min_with_reference").fetchone()[0], 3)

    def test_two_phase_legacy_not_null_amount_install_and_wal_guard(self):
        import json
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = self.make_legacy_source(root, amount_not_null=True)
            candidate = root / "candidate.duckdb"
            export = root / "export-cold"
            final_db = root / "installed" / "warehouse.duckdb"
            final_cold = root / "installed-cold"
            report_path = root / "pilot-report.json"
            build_args = ["--source-backup", str(source), "--cutoff", "2020-03-12",
                          "--export-root", str(export), "--candidate-path", str(candidate),
                          "--final-db-path", str(final_db), "--final-cold-root", str(final_cold),
                          "--report", str(report_path)]
            self.assertEqual(migration.main(build_args), 0)
            built = json.loads(report_path.read_text())
            self.assertFalse(built["installed"])
            self.assertFalse(built["source_amount_nullable"])
            self.assertEqual(built["duckdb_resources"], {"threads": 4, "memory_limit": "4GB"})
            self.assertFalse(final_db.exists())
            self.assertFalse(final_cold.exists())
            # 候选库存在未 checkpoint 的 WAL 时必须拒绝安装。
            wal = Path(str(candidate) + ".wal")
            wal.write_bytes(b"pending-wal")
            self.assertEqual(migration.main(["--install-from-report", str(report_path)]), 1)
            wal.unlink()
            # 第二阶段仅凭报告完成安装，不重复全历史导出。
            self.assertEqual(migration.main(["--install-from-report", str(report_path)]), 0)
            installed = json.loads(report_path.read_text())
            self.assertTrue(installed["installed"])
            self.assertTrue(final_db.is_file())
            self.assertTrue(final_cold.is_dir())
            with duckdb.connect(str(final_db), read_only=True) as con:
                # 旧非空约束放宽后，原成交额数值保持不变，当前逻辑关系允许未来的合法 NULL。
                self.assertEqual(con.execute("SELECT amount FROM canonical.stock_1min "
                                             "WHERE trade_date='2020-03-12'").fetchone()[0], 1050.0)
                self.assertEqual(con.execute("""
                    SELECT is_nullable FROM information_schema.columns
                    WHERE table_schema='canonical' AND table_name='stock_1min' AND column_name='amount'
                """).fetchone()[0], "YES")
            # 已安装报告拒绝重复安装。
            self.assertEqual(migration.main(["--install-from-report", str(report_path)]), 1)

    def test_reuse_cold_files_builds_new_candidate_without_rewriting_files(self):
        import json
        from unittest.mock import patch
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = self.make_legacy_source(root)
            export = root / "export-cold"
            final_db = root / "installed" / "warehouse.duckdb"
            final_cold = root / "installed-cold"
            common = ["--source-backup", str(source), "--cutoff", "2020-03-12",
                      "--export-root", str(export), "--final-db-path", str(final_db),
                      "--final-cold-root", str(final_cold)]
            initial_candidate = root / "initial-candidate.duckdb"
            initial_report = root / "initial-report.json"
            self.assertEqual(migration.main(common + ["--candidate-path", str(initial_candidate),
                                                      "--report", str(initial_report)]), 0)
            self.assertFalse(json.loads(initial_report.read_text())["cold_files_reused"])
            cold_files = sorted(export.glob("files/trade_date=*/data.parquet"))
            before = {path: (path.stat().st_mtime_ns, storage.file_sha256(path)) for path in cold_files}
            reused_candidate = root / "reused-candidate.duckdb"
            reused_report = root / "reused-report.json"
            arguments = common + ["--candidate-path", str(reused_candidate),
                                  "--report", str(reused_report), "--reuse-cold-files"]
            # 复用模式不得调用日文件导出，否则即使结果相同也不算只读复用。
            with patch("scripts.migrate_stock_1min_cold_hot.storage.export_day_file",
                       side_effect=AssertionError("reuse must not export daily files")):
                self.assertEqual(migration.main(arguments), 0)
            self.assertEqual({path: (path.stat().st_mtime_ns, storage.file_sha256(path)) for path in cold_files},
                             before)
            report = json.loads(reused_report.read_text())
            self.assertTrue(report["cold_files_reused"])
            self.assertTrue(all(item["reused"] for item in report["files"]))
            self.assertEqual(report["daily_reconciliation"], json.loads(initial_report.read_text())["daily_reconciliation"])
            self.assertNotEqual(report["candidate_path"], str(initial_candidate))
            with duckdb.connect(str(reused_candidate), read_only=True) as con:
                self.assertEqual(con.execute("SELECT count(*) FROM canonical.stock_1min").fetchone()[0], 3)
                self.assertEqual(storage.verify(con, with_hashes=True)["status"], "OK")
            # 复用构建报告必须直接兼容既有第二阶段，而不是需要手工补字段或改写文件清单。
            self.assertEqual(migration.main(["--install-from-report", str(reused_report)]), 0)
            installed = json.loads(reused_report.read_text())
            self.assertTrue(installed["installed"])
            self.assertFalse(export.exists())
            with duckdb.connect(str(final_db), read_only=True) as con:
                self.assertEqual(storage.load_state(con)["cold_root"], str(final_cold))
                self.assertEqual(con.execute("SELECT count(*) FROM canonical.stock_1min").fetchone()[0], 3)
                self.assertEqual(storage.verify(con, with_hashes=True)["status"], "OK")

    def test_reuse_rejects_unexpected_staging_and_missing_files(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            export = root / "export-cold"
            days = ("2020-03-11", "2020-03-12")
            for day in days:
                path = storage.day_file(export, day)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"set-check-fixture")
            with duckdb.connect(":memory:") as con:
                stray = storage.day_file(export, days[0]).with_name("stray.parquet")
                stray.write_bytes(b"unexpected")
                with self.assertRaisesRegex(ValueError, "unexpected=1"):
                    migration._reuse_day_files(con, days, export)
                stray.unlink()
                staged = export / "staging" / "interrupted" / "operation.json"
                staged.parent.mkdir(parents=True, exist_ok=True)
                staged.write_text("{}")
                with self.assertRaisesRegex(ValueError, "unfinished staging"):
                    migration._reuse_day_files(con, days, export)
                staged.unlink()
                storage.day_file(export, days[0]).unlink()
                with self.assertRaisesRegex(ValueError, "missing=1"):
                    migration._reuse_day_files(con, days, export)

    def test_reduced_recovery_replays_wal_and_marks_waiver(self):
        import json
        import shutil
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = self.make_legacy_source(root)
            export = root / "export-cold"
            initial_candidate = root / "initial-candidate.duckdb"
            initial_report = root / "initial-report.json"
            final_db = root / "installed" / "warehouse.duckdb"
            final_cold = root / "installed-cold"
            common = ["--source-backup", str(source), "--cutoff", "2020-03-12",
                      "--export-root", str(export), "--final-db-path", str(final_db),
                      "--final-cold-root", str(final_cold)]
            self.assertEqual(migration.main(common + ["--candidate-path", str(initial_candidate),
                                                      "--report", str(initial_report)]), 0)
            interrupted_dir = root / "interrupted"
            interrupted_dir.mkdir()
            interrupted = interrupted_dir / "candidate.duckdb"
            with duckdb.connect(str(initial_candidate)) as con:
                con.execute("CREATE TABLE recovery_marker(value INTEGER)")
                con.execute("INSERT INTO recovery_marker VALUES (42)")
                # 提交后保持连接打开，数据库主文件与真实 WAL 一起构成可恢复的中断副本。
                self.assertTrue(Path(str(initial_candidate) + ".wal").is_file())
                shutil.copyfile(initial_candidate, interrupted)
                shutil.copyfile(Path(str(initial_candidate) + ".wal"), Path(str(interrupted) + ".wal"))
            self.assertTrue(Path(str(interrupted) + ".wal").is_file())
            recovered = root / "recovered" / "candidate.duckdb"
            report_path = root / "recovered" / "acceptance.json"
            self.assertEqual(migration.main(common + ["--candidate-path", str(recovered),
                                                      "--report", str(report_path),
                                                      "--recover-reduced-from", str(interrupted)]), 0)
            report = json.loads(report_path.read_text())
            self.assertEqual(report["status"], "OK_WITH_WAIVERS")
            self.assertEqual(report["acceptance_mode"], "REDUCED")
            self.assertEqual(report["waiver"]["code"], "STOCK_1MIN_FULL_DAILY_EXCEPT_ALL")
            self.assertEqual(report["installation_stage"], "RECOVERED_REDUCED_CANDIDATE")
            self.assertFalse(report["installed"])
            self.assertTrue(report["cold_files_reused"])
            self.assertIn("wal", report["candidate_recovery"])
            self.assertFalse(Path(str(recovered) + ".wal").exists())
            self.assertTrue(Path(str(interrupted) + ".wal").exists())
            self.assertEqual([(row["trade_date"], row["source_rows"], row["candidate_rows"])
                              for row in report["daily_count_reconciliation"]],
                             [("2020-03-11", 1, 1), ("2020-03-12", 1, 1), ("2020-03-13", 1, 1)])
            self.assertEqual({row["trade_date"] for row in report["sample_reconciliation"]},
                             {"2020-03-11", "2020-03-12", "2020-03-13"})
            self.assertTrue(Path(report["cold_manifest"]["path"]).is_file())
            self.assertEqual(report["dbt"]["status"], "OK")
            with duckdb.connect(str(recovered), read_only=True) as con:
                # WAL 中的已提交变更必须进入恢复副本，候选业务结构也仍须通过正式验证。
                self.assertEqual(con.execute("SELECT value FROM recovery_marker").fetchone()[0], 42)
                self.assertEqual(storage.verify(con, with_hashes=True)["status"], "OK")
            # 普通安装只接受完整 status=OK，不得把带豁免报告当成原 Spec 验收通过。
            self.assertEqual(migration.main(["--install-from-report", str(report_path)]), 1)
            # 已存在的生产路径必须保持字节不变；REDUCED 安装准备只创建同目录唯一临时库。
            final_db.parent.mkdir(parents=True, exist_ok=True)
            final_db.write_bytes(b"existing-production-fixture")
            self.assertEqual(migration.main(["--stage-reduced-install", str(report_path)]), 0)
            report = json.loads(report_path.read_text())
            self.assertEqual(report["installation_stage"], "STAGED_REDUCED_D_ROOT")
            self.assertFalse(report["installed"])
            self.assertFalse(report["production_replaced"])
            self.assertEqual(final_db.read_bytes(), b"existing-production-fixture")
            self.assertTrue(final_cold.is_dir())
            self.assertFalse(export.exists())
            staged = Path(report["staged_db_path"])
            self.assertTrue(staged.is_file())
            self.assertFalse(Path(str(staged) + ".wal").exists())
            self.assertEqual(report["staged_dbt"]["status"], "OK")
            with duckdb.connect(str(staged), read_only=True) as con:
                self.assertEqual(storage.load_state(con)["cold_root"], str(final_cold))
                self.assertEqual(con.execute("SELECT count(*) FROM canonical.stock_1min").fetchone()[0], 3)
                self.assertEqual(con.execute("SELECT value FROM recovery_marker").fetchone()[0], 42)
                self.assertEqual(storage.verify(con, with_hashes=True)["status"], "OK")
            # 已完成的安装准备报告不得再次移动冷目录或创建另一套临时库。
            self.assertEqual(migration.main(["--stage-reduced-install", str(report_path)]), 1)
            self.assertEqual(final_db.read_bytes(), b"existing-production-fixture")
            # 用真实旧原生库替换文本保护夹具，模拟生产激活前的旧布局。
            shutil.copyfile(source, final_db)
            staged_wal = Path(str(staged) + ".wal")
            staged_wal.write_bytes(b"pending-wal")
            self.assertEqual(migration.main(["--activate-reduced-install", str(report_path)]), 1)
            with duckdb.connect(str(final_db), read_only=True) as con:
                self.assertEqual(con.execute("""
                    SELECT table_type FROM information_schema.tables
                    WHERE table_schema='canonical' AND table_name='stock_1min'
                """).fetchone()[0], "BASE TABLE")
            staged_wal.unlink()
            self.assertEqual(migration.main(["--activate-reduced-install", str(report_path)]), 0)
            report = json.loads(report_path.read_text())
            self.assertEqual(report["installation_stage"], "ACTIVE_REDUCED_D_ROOT")
            self.assertTrue(report["installed"] and report["production_replaced"])
            self.assertFalse(staged.exists())
            self.assertTrue(source.is_file())
            with duckdb.connect(str(final_db), read_only=True) as con:
                self.assertEqual(storage.load_state(con)["cold_root"], str(final_cold))
                self.assertEqual(con.execute("SELECT count(*) FROM canonical.stock_1min").fetchone()[0], 3)
                self.assertEqual(con.execute("SELECT value FROM recovery_marker").fetchone()[0], 42)
            # D 冷目录仍在，WSL 搬迁只复制新副本并切换生产逻辑 View。
            self.assertEqual(migration.main(["--move-reduced-cold-to-wsl", str(report_path)]), 0)
            report = json.loads(report_path.read_text())
            wsl_cold = final_db.parent / "stock_1min_cold"
            self.assertEqual(report["installation_stage"], "ACTIVE_REDUCED_WSL_ROOT")
            self.assertTrue(report["cold_move"]["source_retained"])
            self.assertTrue(final_cold.is_dir())
            self.assertTrue(wsl_cold.is_dir())
            self.assertFalse(Path(str(final_db) + ".wal").exists())
            with duckdb.connect(str(final_db), read_only=True) as con:
                self.assertEqual(storage.load_state(con)["cold_root"], str(wsl_cold))
                self.assertEqual(con.execute("SELECT count(*) FROM canonical.stock_1min").fetchone()[0], 3)
                self.assertEqual(con.execute("SELECT count(*) FROM canonical.stock_1min "
                                             "WHERE trade_date<=DATE '2020-03-12'").fetchone()[0], 2)
                self.assertEqual(con.execute("SELECT count(*) FROM canonical.stock_1min "
                                             "WHERE trade_date>DATE '2020-03-12'").fetchone()[0], 1)
            self.assertEqual(migration.main(["--move-reduced-cold-to-wsl", str(report_path)]), 1)
            self.assertEqual(list(final_db.parent.glob("stock_1min_cold-installing-*")), [])

    def test_recovered_sequence_is_advanced_and_persistent(self):
        import shutil
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.duckdb"
            with duckdb.connect(str(source)) as con:
                con.execute("CREATE SCHEMA meta; CREATE SEQUENCE meta.publication_seq")
                con.execute("CREATE TABLE meta.publication("
                            "publication_id BIGINT PRIMARY KEY DEFAULT nextval('meta.publication_seq'))")
                con.execute("INSERT INTO meta.publication SELECT nextval('meta.publication_seq') FROM range(10)")
            original = root / "original.duckdb"
            recovered = root / "recovered.duckdb"
            with duckdb.connect(str(original)) as con:
                con.execute("CREATE SCHEMA meta; CREATE SEQUENCE meta.publication_seq")
                con.execute("CREATE TABLE meta.publication("
                            "publication_id BIGINT PRIMARY KEY DEFAULT nextval('meta.publication_seq'))")
                con.execute("INSERT INTO meta.publication SELECT * FROM range(1,11)")
                con.execute("CREATE TABLE recovery_marker(value INTEGER)")
                # 未推进的中断副本模拟 DuckDB WAL 不恢复 nextval 位置的真实行为。
                shutil.copyfile(original, recovered)
                shutil.copyfile(Path(str(original) + ".wal"), Path(str(recovered) + ".wal"))
            repair = migration._checkpoint_recovered_candidate(recovered, source)
            self.assertEqual(repair["source"], repair["candidate"])
            self.assertIn("START 11", repair["candidate"])
            self.assertFalse(Path(str(recovered) + ".wal").exists())
            with duckdb.connect(str(recovered), read_only=True) as con:
                # 重建后的 START 在 CHECKPOINT 和重开后持久化，last_value 可为空而语义仍是下一个值为 11。
                self.assertEqual(con.execute("""
                    SELECT start_value,last_value FROM duckdb_sequences()
                    WHERE schema_name='meta' AND sequence_name='publication_seq'
                """).fetchone(), (11, None))
                self.assertEqual(con.execute("""
                    SELECT column_default FROM duckdb_columns()
                    WHERE schema_name='meta' AND table_name='publication' AND column_name='publication_id'
                """).fetchone()[0], "nextval('meta.publication_seq')")
            with duckdb.connect(str(recovered)) as con:
                con.execute("INSERT INTO meta.publication DEFAULT VALUES")
                self.assertEqual(con.execute("SELECT max(publication_id) FROM meta.publication").fetchone()[0], 11)

    def test_reduced_daily_count_mismatch_is_blocked(self):
        with duckdb.connect(":memory:") as con:
            con.execute("""
                CREATE SCHEMA backup;
                CREATE TABLE backup.stock_1min(trade_date DATE);
                INSERT INTO backup.stock_1min VALUES ('2020-03-11'),('2020-03-11'),('2020-03-12');
                CREATE SCHEMA canonical;
                CREATE TABLE canonical.stock_1min(trade_date DATE);
                INSERT INTO canonical.stock_1min VALUES ('2020-03-11'),('2020-03-12');
            """)
            with self.assertRaisesRegex(ValueError, "Reduced daily count reconciliation failed"):
                migration._compare_day_counts(con, "backup.stock_1min")

    def test_install_never_overwrites_existing_final_database(self):
        from types import SimpleNamespace
        with TemporaryDirectory() as directory:
            final = Path(directory) / "warehouse.duckdb"
            final.write_bytes(b"existing-production-fixture")
            args = SimpleNamespace(final_db_path=final)
            with self.assertRaisesRegex(ValueError, "already exists"):
                migration.install_candidate(args, {})
            self.assertEqual(final.read_bytes(), b"existing-production-fixture")


if __name__ == "__main__":
    unittest.main()
