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
    def make_legacy_source(self, root):
        path = root / "source-backup.duckdb"
        con = duckdb.connect(str(path))
        for dataset in migration.DATASETS:
            if dataset.name != "stock_1min":
                db.initialize(con, dataset)
        # 只把正式热表 DDL 改回旧原生对象，保留十列约束和 amount 可空语义。
        legacy_ddl = Stock1MinDataset.ddl.split("-- 下游始终")[0].replace(
            "canonical.stock_1min_hot", "canonical.stock_1min")
        con.execute(legacy_ddl)
        con.execute("""
            INSERT INTO canonical.stock_1min VALUES
            ('000001.SZ','2020-03-11','09:30','TRADED',9,10,8,9.5,100,950),
            ('000001.SZ','2020-03-12','09:30','TRADED',10,11,9,10.5,100,NULL),
            ('000001.SZ','2020-03-13','09:30','TRADED',20,21,19,20.5,200,4100);
            INSERT INTO canonical.stock_daily VALUES
            ('000001.SZ','2020-03-11',9,10,8,9.5,9.0,0.5,5.5,10,95),
            ('000001.SZ','2020-03-12',10,11,9,10.5,9.5,1,10,10,100),
            ('000001.SZ','2020-03-13',20,21,19,20.5,19.5,1,20,20,200);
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
                self.assertEqual(con.execute("SELECT count(*) FROM meta.publication").fetchone()[0], 7)
            with duckdb.connect(str(final_db), read_only=True) as con:
                self.assertEqual(con.execute("SELECT count(*) FROM canonical.stock_1min").fetchone()[0], 3)
                self.assertEqual(storage.load_state(con)["cold_root"], str(final_cold))
                self.assertEqual(con.execute("SELECT amount FROM canonical.stock_1min "
                                             "WHERE trade_date='2020-03-12'").fetchone()[0], None)
                self.assertEqual(storage.verify(con, with_hashes=True)["status"], "OK")
                self.assertEqual(con.execute("SELECT count(*) FROM serving.stock_1min_with_reference").fetchone()[0], 3)

    def test_two_phase_build_then_install_from_report_and_wal_guard(self):
        import json
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = self.make_legacy_source(root)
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
            # 已安装报告拒绝重复安装。
            self.assertEqual(migration.main(["--install-from-report", str(report_path)]), 1)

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
