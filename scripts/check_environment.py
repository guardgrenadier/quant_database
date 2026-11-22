"""在临时文件中烟测 DuckDB、冷热 Parquet/View、Arrow 与 dbt 的协作。"""

from importlib.metadata import version
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from quant_data import db
from quant_data.datasets.stock_1min import Stock1MinDataset
from quant_data.datasets import stock_1min_storage as storage

ROOT = Path(__file__).resolve().parents[1]


def main():
    """验证工具链和关键 Schema 约束，临时目录退出后自动清理。

    不调用供应商接口，不写权威库；失败通过断言或子进程异常报告。
    """
    with TemporaryDirectory(prefix="quant-data-smoke-") as directory:
        temp = Path(directory)
        table = pa.table({"ts_code": ["T600018.SH", "920157.BJ"], "value": [1, 2]})
        # Arrow/Parquet 往返与 DuckDB 文件扫描共同验证列式数据交换能力。
        pq.write_table(table, temp / "sample.parquet")
        assert pq.read_table(temp / "sample.parquet").equals(table)
        with duckdb.connect(str(temp / "smoke.duckdb")) as con:
            # 业务结构：股票、停复牌都复用正式 DDL，不维护第二份约束定义。
            con.execute((ROOT / "src/quant_data/datasets/stock_basic.sql").read_text())
            con.execute((ROOT / "src/quant_data/datasets/suspend_daily.sql").read_text())
            assert con.execute("SELECT sum(value) FROM read_parquet(?)", [str(temp / "sample.parquet")]).fetchone()[0] == 3
            con.execute("INSERT INTO canonical.stock_basic (ts_code,symbol,name,exchange,list_status,list_date,delist_date) VALUES ('601198.SH','601198','example','SSE','L','2015-02-26','2026-10-19'), ('874396.BJ','920238','example','BSE','UN',NULL,NULL)")
            con.execute("INSERT INTO canonical.suspend_daily VALUES ('300819.SZ','2020-03-12','S','09:30-10:00'), ('300070.SZ','2020-03-12','R',NULL)")
            # 业务键相同而时间段不同仍应冲突，避免由描述字段改变记录粒度。
            try:
                con.execute("INSERT INTO canonical.suspend_daily VALUES ('300819.SZ','2020-03-12','S',NULL)")
            except duckdb.ConstraintException:
                pass
            else:
                raise AssertionError("duplicate business key was accepted")
            # 分钟冷文件使用正式写出/验证函数，dbt 稍后读取同一逻辑 View。
            db.initialize(con, Stock1MinDataset())
            con.execute("INSERT INTO canonical.stock_1min_hot VALUES "
                        "('000001.SZ','2020-03-12','09:30','TRADED',10,11,9,10.5,100,NULL)")
            storage.export_day_file(con, "canonical.stock_1min_hot", "2020-03-12", temp / "cold")
            storage.enable_cold_hot(con, "2020-03-12", temp / "cold")
            con.execute("DELETE FROM canonical.stock_1min_hot")
            assert con.execute("SELECT amount FROM canonical.stock_1min").fetchone()[0] is None
        # 关闭写连接后运行独立 dbt 进程，遵守同一 DuckDB 文件的串行访问约束。
        (temp / "models").mkdir()
        (temp / "dbt_project.yml").write_text("name: quant_data_smoke\nversion: '1.0'\nconfig-version: 2\nprofile: quant_data_smoke\nmodel-paths: ['models']\nmodels:\n  quant_data_smoke:\n    +materialized: view\n")
        (temp / "profiles.yml").write_text(f"quant_data_smoke:\n  target: dev\n  outputs:\n    dev:\n      type: duckdb\n      path: '{temp / 'smoke.duckdb'}'\n      schema: serving\n      threads: 1\n")
        (temp / "models/smoke.sql").write_text(
            "SELECT (SELECT count(*) FROM canonical.stock_basic) + "
            "(SELECT count(*) FROM canonical.stock_1min) AS n\n")
        result = subprocess.run([str(ROOT / ".venv/bin/dbt"), "run", "--project-dir", str(temp), "--profiles-dir", str(temp), "--no-use-colors"], capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(result.stdout + result.stderr)
        # 重新打开只读连接，确认 dbt 实际创建的 View 可同时读取股票表和分钟冷 View。
        with duckdb.connect(str(temp / "smoke.duckdb"), read_only=True) as con:
            assert con.execute("SELECT n FROM serving.smoke").fetchone()[0] == 3
    print("PASS: canonical DDL, business-key rejection, Arrow/Parquet roundtrip, cold/hot View, DuckDB scan, dbt serving view")
    print({name: version(name) for name in ("duckdb", "pyarrow", "dbt-core", "dbt-duckdb", "python-dotenv")})


if __name__ == "__main__":
    main()
