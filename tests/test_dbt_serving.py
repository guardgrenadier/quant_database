"""真实 dbt 子进程验证 Serving 契约；所有输入均为明确的临时库夹具。"""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import duckdb

from quant_data import db
from quant_data.datasets.adj_factor import AdjFactorDataset
from quant_data.datasets.index_member_all import IndexMemberAllDataset
from quant_data.datasets.stock_daily import StockDailyDataset
from quant_data.datasets.stock_1min import Stock1MinDataset

ROOT = Path(__file__).resolve().parents[1]


class DbtServingTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / 'warehouse.duckdb'
        with duckdb.connect(str(self.path)) as con:
            for dataset in (StockDailyDataset(), AdjFactorDataset(), IndexMemberAllDataset(), Stock1MinDataset()):
                db.initialize(con, dataset)
            # 明确测试夹具：
            # - 000001.SZ 覆盖除权日（3-12 close=11, adj=2 -> 3-13 pre_close=5.5, adj=4，后复权衔接无偏差）
            #   及申万行业旧区间结束日/新区间开始日切换；
            # - 000002.SZ 覆盖缺复权因子且无行业归属（保留 NULL，不填 1）；
            # - 000003.SZ 覆盖合法 pre_close/change=NULL 传播与行业历史断档。
            con.execute("""
                insert into canonical.stock_daily values
                ('000001.SZ','2020-03-12',10.0,12.0,9.0,11.0,10.0,1.0,10.0,2.5,3.0),
                ('000001.SZ','2020-03-13',5.5,6.0,5.0,5.6,5.5,0.1,1.8182,4.0,5.0),
                ('000002.SZ','2020-03-13',10.0,12.0,9.0,11.0,10.0,1.0,10.0,2.5,3.0),
                ('000003.SZ','2020-03-13',10.0,12.0,9.0,11.0,NULL,NULL,NULL,2.5,3.0)
            """)
            con.execute("""
                insert into canonical.adj_factor values
                ('000001.SZ','2020-03-12',2.0),
                ('000001.SZ','2020-03-13',4.0),
                ('000003.SZ','2020-03-13',1.5)
            """)
            con.execute("""
                insert into canonical.index_member_all values
                ('L1-old',NULL,'L2-old',NULL,'L3-old',NULL,'000001.SZ',NULL,'2010-01-01','2020-03-12','N'),
                ('L1-new',NULL,'L2-new',NULL,'L3-new',NULL,'000001.SZ',NULL,'2020-03-13',NULL,'Y'),
                ('L1-gap',NULL,'L2-gap',NULL,'L3-gap',NULL,'000003.SZ',NULL,'2010-01-01','2020-03-12','N'),
                ('L1-gap',NULL,'L2-gap',NULL,'L3-gap',NULL,'000003.SZ',NULL,'2020-03-16',NULL,'Y')
            """)
            # 分钟夹具覆盖日线初始化、TRADED 前向继承及停牌期间的连续参考价。
            con.execute("""
                insert into canonical.stock_1min_hot values
                ('000001.SZ','2020-03-12','09:30','TRADED',11,12,10,11,100,1100),
                ('000001.SZ','2020-03-12','09:31','NO_TRADE',11,11,11,11,0,0),
                ('000001.SZ','2020-03-12','09:32','SUSPENDED',NULL,NULL,NULL,NULL,0,0),
                ('000002.SZ','2020-03-13','09:30','NO_TRADE',10,10,10,10,0,0),
                ('000002.SZ','2020-03-13','09:31','TRADED',10,11,10,10.5,100,1050),
                ('000002.SZ','2020-03-13','09:32','NO_TRADE',10.5,10.5,10.5,10.5,0,0)
            """)
            # 成功元数据为测试夹具，不将手工插入称作真实 ingestion 或供应商发布。
            con.execute("""
                insert into meta.run(run_id,dataset,params,status,artifact_dir)
                values ('fixture','fixture','{}','SUCCESS','test-fixture');
                insert into meta.publication(dataset,unit_key,row_count,run_id) values
                    ('stock_daily','2020-03-12',1,'fixture'),('stock_daily','2020-03-13',3,'fixture'),
                    ('adj_factor','2020-03-12',1,'fixture'),('adj_factor','2020-03-13',2,'fixture'),
                    ('index_member_all','SNAPSHOT',4,'fixture');
                insert into meta.coverage
                select dataset,unit_key,'PUBLISHED',publication_id,current_timestamp,NULL from meta.publication
            """)

    def build(self, *, vars_dict=None):
        # 复用已安装的 dbt，不调用安装器或供应商；产物及日志写入测试临时目录。
        env = {**os.environ, 'QUANT_DATA_DB': str(self.path), 'DBT_TARGET_PATH': str(self.root/'target'),
               'DBT_LOG_PATH': str(self.root/'logs'), 'DBT_SEND_ANONYMOUS_USAGE_STATS': 'false'}
        cmd = [str(Path(sys.executable).with_name('dbt')), 'build', '--project-dir', str(ROOT/'dbt'),
               '--profiles-dir', str(ROOT/'dbt'), '--no-use-colors']
        if vars_dict is not None:
            cmd.extend(['--vars', json.dumps(vars_dict)])
        return subprocess.run(cmd, env=env, cwd=ROOT, capture_output=True, text=True, timeout=90)

    def run_results(self):
        return {
            r['unique_id'].rsplit('.', 1)[-1]: (r['status'], r['failures'])
            for r in json.loads((self.root/'target/run_results.json').read_text())['results']
        }

    def snapshot(self):
        with duckdb.connect(str(self.path), read_only=True) as con:
            return [con.execute(sql).fetchall() for sql in (
                'select * from canonical.stock_daily order by ts_code,trade_date',
                'select * from canonical.adj_factor order by ts_code,trade_date',
                'select * from canonical.index_member_all order by ts_code,in_date',
                'select * from canonical.stock_1min order by ts_code,trade_date,bar_time',
                'select * from meta.coverage order by dataset,unit_key',
                'select * from meta.publication order by publication_id')]

    def test_panel_adjustment_industry_nulls_grain_and_live_view_revision(self):
        before = self.snapshot()
        result = self.build()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.snapshot(), before)
        results = self.run_results()
        self.assertEqual(results['stock_daily_panel_grain'], ('pass', 0))
        self.assertEqual(results['stock_daily_panel_industry_unmatched'], ('warn', 2))
        self.assertEqual(results['stock_daily_panel_adj_factor_unmatched'], ('warn', 1))
        self.assertEqual(results['stock_daily_panel_adj_factor_continuity'], ('pass', 0))
        self.assertEqual(results['stock_daily_panel_adj_factor_market_shift'], ('pass', 0))
        with duckdb.connect(str(self.path)) as con:
            self.assertEqual(con.execute(
                "select table_type from information_schema.tables where table_schema='serving' "
                "and table_name='stock_daily_panel'").fetchone()[0], 'VIEW')
            # View 应保留原始日线 11 列，并按约定顺序追加复权 7 列与申万行业 3 列。
            columns = [r[0] for r in con.execute('describe serving.stock_daily_panel').fetchall()]
            self.assertEqual(
                columns,
                StockDailyDataset.schema.names() + [
                    'adj_factor', 'open_hfq', 'high_hfq', 'low_hfq', 'close_hfq', 'pre_close_hfq', 'change_hfq',
                    'sw_l1_code', 'sw_l2_code', 'sw_l3_code',
                ],
            )
            rows = con.execute("""
                select ts_code, trade_date::varchar, adj_factor,
                       round(open_hfq, 4), round(high_hfq, 4), round(low_hfq, 4),
                       round(close_hfq, 4), round(pre_close_hfq, 4), round(change_hfq, 4),
                       sw_l1_code, sw_l2_code, sw_l3_code
                from serving.stock_daily_panel
                order by ts_code, trade_date
            """).fetchall()
            self.assertEqual(rows, [
                ('000001.SZ', '2020-03-12', 2.0, 20.0, 24.0, 18.0, 22.0, 20.0, 2.0, 'L1-old', 'L2-old', 'L3-old'),
                ('000001.SZ', '2020-03-13', 4.0, 22.0, 24.0, 20.0, 22.4, 22.0, 0.4, 'L1-new', 'L2-new', 'L3-new'),
                ('000002.SZ', '2020-03-13', None, None, None, None, None, None, None, None, None, None),
                ('000003.SZ', '2020-03-13', 1.5, 15.0, 18.0, 13.5, 16.5, None, None, None, None, None),
            ])
            # 分钟 View 只增加派生参考价，不重写 Canonical 的十列事实。
            minute_columns = [r[0] for r in con.execute('describe serving.stock_1min_with_reference').fetchall()]
            self.assertEqual(minute_columns, Stock1MinDataset.schema.names() + ['reference_price'])
            references = con.execute("""
                select ts_code, bar_time::varchar, reference_price
                from serving.stock_1min_with_reference order by ts_code, trade_date, bar_time
            """).fetchall()
            self.assertEqual(references, [
                ('000001.SZ', '09:30:00', 11.0), ('000001.SZ', '09:31:00', 11.0),
                ('000001.SZ', '09:32:00', 11.0), ('000002.SZ', '09:30:00', 10.0),
                ('000002.SZ', '09:31:00', 10.5), ('000002.SZ', '09:32:00', 10.5)])
            # 普通 View 实时读取上游修订，不固定历史版本。
            con.execute("update canonical.index_member_all set l3_code='L3-revised' where l3_code='L3-new'")
            con.execute("update canonical.adj_factor set adj_factor=4.5 "
                        "where ts_code='000001.SZ' and trade_date='2020-03-13'")
            self.assertEqual(con.execute(
                "select round(close_hfq, 4), sw_l3_code from serving.stock_daily_panel "
                "where ts_code='000001.SZ' and trade_date='2020-03-13'").fetchone(), (25.2, 'L3-revised'))
            con.execute("update canonical.stock_daily set pre_close=9.75 "
                        "where ts_code='000002.SZ' and trade_date='2020-03-13'")
            self.assertEqual(con.execute(
                "select reference_price from serving.stock_1min_with_reference "
                "where ts_code='000002.SZ' and bar_time=time '09:30'").fetchone()[0], 9.75)

    def test_unpublished_snapshot_daily_or_adj_factor_blocks_before_view(self):
        for dataset, unit in (
            ('index_member_all', 'SNAPSHOT'),
            ('stock_daily', '2020-03-13'),
            ('adj_factor', '2020-03-13'),
        ):
            with duckdb.connect(str(self.path)) as con:
                con.execute("update meta.coverage set status='FAILED',publication_id=NULL where dataset=? and unit_key=?",
                            [dataset, unit])
            result = self.build()
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('Upstream data not published', result.stdout + result.stderr)
            with duckdb.connect(str(self.path)) as con:
                self.assertEqual(con.execute(
                    "select count(*) from information_schema.tables where table_schema='serving' "
                    "and table_name='stock_daily_panel'").fetchone()[0], 0)
                con.execute("update meta.coverage set status='PUBLISHED',publication_id=p.publication_id "
                            "from meta.publication p where meta.coverage.dataset=p.dataset "
                            "and meta.coverage.unit_key=p.unit_key")

    def test_multiple_matches_fail_grain_without_deduplicating(self):
        # 验证行业归属重叠和复权因子重复键都能触发粒度 ERROR，不被静默去重。
        with duckdb.connect(str(self.path)) as con:
            con.execute("insert into canonical.index_member_all values "
                        "('L1-conflict',NULL,'L2-conflict',NULL,'L3-conflict',NULL,'000001.SZ',NULL,'2019-01-01',NULL,'Y')")
        result = self.build()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.run_results()['stock_daily_panel_grain'], ('fail', 2))

        with duckdb.connect(str(self.path)) as con:
            con.execute("delete from canonical.index_member_all where l1_code='L1-conflict'")
            con.execute("insert into canonical.adj_factor values ('000001.SZ','2020-03-13',4.0)")
        result = self.build()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.run_results()['stock_daily_panel_grain'], ('fail', 1))

    def test_adj_factor_continuity_warns_and_respects_lookback_var(self):
        # 注入 2020-03-13 的单股重标定跳变（000001.SZ 无除权但 adj_factor 从 2.0 跳到 2.5），
        # 同时加入 1 只低价股（0.01 元除权分位舍入偏差 > 0.5% 但 <= 0.02 元）验证不误报。
        with duckdb.connect(str(self.path)) as con:
            con.execute("""
                update canonical.stock_daily set pre_close=11.0, open=11.0, high=11.5, low=10.8, close=11.2, change=0.2
                where ts_code='000001.SZ' and trade_date='2020-03-13';
                update canonical.adj_factor set adj_factor=2.5
                where ts_code='000001.SZ' and trade_date='2020-03-13';
                insert into canonical.stock_daily values
                ('000004.SZ','2020-03-12',1.00,1.02,0.99,1.00,1.00,0.00,0.0,10.0,10.0),
                ('000004.SZ','2020-03-13',0.99,1.01,0.98,1.00,0.99,0.01,1.01,10.0,10.0);
                insert into canonical.adj_factor values
                ('000004.SZ','2020-03-12',1.000),
                ('000004.SZ','2020-03-13',1.004);
            """)
        result = self.build()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.run_results()['stock_daily_panel_adj_factor_continuity'], ('warn', 1))

        # 追加 5 个正常交易日将 2020-03-13 接缝推出默认 5 日回看窗口；验证默认 pass、vars=0 审计全历史捕获。
        with duckdb.connect(str(self.path)) as con:
            for day in ('2020-03-16', '2020-03-17', '2020-03-18', '2020-03-19', '2020-03-20'):
                con.execute(
                    "insert into canonical.stock_daily values ('000001.SZ',?,11.2,11.5,11.0,11.2,11.2,0.0,0.0,1.0,1.0)",
                    [day],
                )
                con.execute("insert into canonical.adj_factor values ('000001.SZ',?,2.5)", [day])
                for ds in ('stock_daily', 'adj_factor'):
                    pub_id = con.execute(
                        "insert into meta.publication(dataset,unit_key,row_count,run_id) "
                        "values (?, ?, 1, 'fixture') returning publication_id",
                        [ds, day],
                    ).fetchone()[0]
                    con.execute("insert into meta.coverage values (?,?,'PUBLISHED',?,current_timestamp,NULL)",
                                [ds, day, pub_id])
        result = self.build()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.run_results()['stock_daily_panel_adj_factor_continuity'], ('pass', 0))

        full_audit = self.build(vars_dict={'adj_continuity_lookback_days': 0})
        self.assertEqual(full_audit.returncode, 0, full_audit.stdout + full_audit.stderr)
        self.assertEqual(self.run_results()['stock_daily_panel_adj_factor_continuity'], ('warn', 1))

    def test_adj_factor_market_shift_errors_on_batch_drift(self):
        # 构造 20 只无除权日股票在 2020-03-13 同步微调 5 bps（低于个股 0.5% 阈值）：
        # market_shift 应以 ERROR 阻断构建，而 continuity 不误报，验证两项测试互补。
        with duckdb.connect(str(self.path)) as con:
            con.execute("""
                insert into canonical.stock_daily
                select printf('600%03d.SH', i), day::date, 10.0, 10.5, 9.5, 10.0, 10.0, 0.0, 0.0, 10.0, 100.0
                from range(1, 21) as r(i)
                cross join (values ('2020-03-12'), ('2020-03-13')) as d(day);
                insert into canonical.adj_factor
                select printf('600%03d.SH', i), DATE '2020-03-12', 1.0000 from range(1, 21) as r(i)
                union all
                select printf('600%03d.SH', i), DATE '2020-03-13', 1.0005 from range(1, 21) as r(i);
            """)
        result = self.build()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        results = self.run_results()
        self.assertEqual(results['stock_daily_panel_adj_factor_market_shift'], ('fail', 1))
        self.assertEqual(results['stock_daily_panel_adj_factor_continuity'], ('pass', 0))


if __name__ == '__main__':
    unittest.main()
