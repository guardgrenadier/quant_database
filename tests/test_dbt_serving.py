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
from quant_data.datasets.stock_basic import StockBasicDataset
from quant_data.datasets.bse_mapping import BseMappingDataset
from quant_data.datasets.trade_calendar import TradeCalendarDataset
from quant_data.datasets.suspend_daily import SuspendDailyDataset
from quant_data.datasets.stock_st import StockStDataset
from quant_data.datasets.stk_limit import StkLimitDataset

ROOT = Path(__file__).resolve().parents[1]


class DbtServingTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / 'warehouse.duckdb'
        with duckdb.connect(str(self.path)) as con:
            for dataset in (StockDailyDataset(), AdjFactorDataset(), IndexMemberAllDataset(), Stock1MinDataset(),
                            StockBasicDataset(), BseMappingDataset(), TradeCalendarDataset(),
                            SuspendDailyDataset(), StockStDataset(), StkLimitDataset()):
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
            # 共享门禁的新增依赖同样使用明确的离线夹具；日历前置日不要求日频 Coverage。
            con.execute("""
                insert into canonical.stock_basic(ts_code,symbol,name,exchange,list_status,list_date,market)
                select code,split_part(code,'.',1),code,'SZSE','L',DATE '2010-01-01','主板'
                from (values ('000001.SZ'),('000002.SZ'),('000003.SZ')) as b(code);
                insert into canonical.bse_mapping values ('fixture','830001.BJ','920001.BJ','2020-07-27');
                insert into canonical.trade_calendar values
                    ('SSE','2020-03-11',true,'2020-03-10'),
                    ('SSE','2020-03-12',true,'2020-03-11'),
                    ('SSE','2020-03-13',true,'2020-03-12');
                insert into canonical.stk_limit
                select ts_code,trade_date,pre_close,100,0,NULL,NULL from canonical.stock_daily;
                insert into canonical.stock_st
                select '000001.SZ',NULL,day,'ST',NULL
                from (values (DATE '2020-03-12'),(DATE '2020-03-13')) as d(day);
                insert into meta.publication(dataset,unit_key,row_count,run_id)
                select dataset,unit_key,1,'fixture' from (values
                    ('stock_basic','SNAPSHOT'),('bse_mapping','SNAPSHOT'),
                    ('trade_calendar','SSE:2020-03-11'),('trade_calendar','SSE:2020-03-12'),
                    ('trade_calendar','SSE:2020-03-13')) as s(dataset,unit_key)
                union all
                select dataset,day,0,'fixture'
                from (values ('suspend_daily'),('stock_st'),('stk_limit')) as s(dataset)
                cross join (values ('2020-03-12'),('2020-03-13')) as d(day);
                insert into meta.coverage
                select p.dataset,p.unit_key,'PUBLISHED',p.publication_id,current_timestamp,NULL
                from meta.publication p
                where not exists (select 1 from meta.coverage c where c.dataset=p.dataset and c.unit_key=p.unit_key);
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
            # 明确的合成日历涵盖周末；新增开市日同时提供三张状态输入的成功指针。
            con.execute("""
                insert into canonical.trade_calendar
                select 'SSE',day::date,isodow(day)<=5,NULL
                from generate_series(DATE '2020-03-14',DATE '2020-03-20',INTERVAL 1 DAY) as d(day);
                insert into meta.publication(dataset,unit_key,row_count,run_id)
                select 'trade_calendar','SSE:'||strftime(cal_date,'%Y-%m-%d'),1,'fixture'
                from canonical.trade_calendar where cal_date>DATE '2020-03-13'
                union all
                select dataset,strftime(c.cal_date,'%Y-%m-%d'),0,'fixture'
                from canonical.trade_calendar c
                cross join (values ('suspend_daily'),('stock_st'),('stk_limit')) as s(dataset)
                where c.cal_date>DATE '2020-03-13' and c.is_open;
                insert into meta.coverage
                select p.dataset,p.unit_key,'PUBLISHED',p.publication_id,current_timestamp,NULL
                from meta.publication p
                where not exists (select 1 from meta.coverage c where c.dataset=p.dataset and c.unit_key=p.unit_key);
            """)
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

    def seed_trading_status(self):
        """合成跨上市、北交所开市和 60 日边界的离线输入，不冒充真实供应商交付。"""
        with duckdb.connect(str(self.path)) as con:
            for name in ('stock_basic', 'trade_calendar', 'stock_daily', 'adj_factor',
                         'suspend_daily', 'stk_limit', 'stock_st'):
                con.execute(f'delete from canonical.{name}')
            con.execute("""
                insert into canonical.stock_basic(ts_code,symbol,name,exchange,list_status,list_date,delist_date,market)
                select code,split_part(code,'.',1),code,exchange,status,listed::date,delisted::date,market
                from (values
                    ('000001.SZ','SZSE','L','2021-11-01',NULL,'主板'),
                    ('000002.SZ','SZSE','L','2000-01-01',NULL,NULL),
                    ('000003.SZ','SZSE','L','2021-08-31',NULL,'主板'),
                    ('000004.SZ','SZSE','L','2021-09-15',NULL,'创业板'),
                    ('000005.SZ','SZSE','D','2021-11-01','2021-11-03','主板'),
                    ('000006.SZ','SZSE','L','2022-03-01',NULL,'主板'),
                    ('920001.BJ','BSE','L','2021-09-01',NULL,'北交所')
                ) as b(code,exchange,status,listed,delisted,market);
                update canonical.bse_mapping set list_date=DATE '2021-09-01';
                -- 明确的合成日历；工作日规则仅构造测试输入，不进入生产日历链路。
                insert into canonical.trade_calendar
                select 'SSE',day::date,isodow(day)<=5,NULL
                from generate_series(DATE '2021-09-01',DATE '2022-03-01',INTERVAL 1 DAY) as d(day);
                insert into canonical.stock_daily
                select b.ts_code,c.cal_date,10,11,9,10,10,0,0,100,100
                from canonical.stock_basic b cross join canonical.trade_calendar c
                where c.is_open and c.cal_date between DATE '2021-11-01' and DATE '2022-02-28'
                  and c.cal_date>=b.list_date and c.cal_date<coalesce(b.delist_date,DATE 'infinity');
                -- 保留早期北交所挂牌日线作为网格外事实；全天停牌和未知无成交日删除日线行。
                delete from canonical.stock_daily where
                    (ts_code='000001.SZ' and trade_date in ('2021-11-02','2021-11-03','2021-11-09','2021-11-10'))
                    or (ts_code='920001.BJ' and trade_date='2021-11-16');
                insert into canonical.suspend_daily values
                    ('000001.SZ','2021-11-02','S',NULL),
                    ('000001.SZ','2021-11-04','S','10:00-10:30'),
                    ('000001.SZ','2021-11-05','S',NULL),
                    ('000001.SZ','2021-11-08','S',NULL),('000001.SZ','2021-11-08','R',NULL),
                    ('000001.SZ','2021-11-09','S',NULL),('000001.SZ','2021-11-09','R',NULL),
                    ('000001.SZ','2021-11-10','S','10:00-10:30'),
                    ('830001.BJ','2021-11-16','S',NULL);
                insert into canonical.stk_limit
                select case when b.ts_code='920001.BJ' then '830001.BJ' else b.ts_code end,
                    c.cal_date,10,11,9,NULL,b.exchange
                from canonical.stock_basic b cross join canonical.trade_calendar c
                where c.is_open and c.cal_date between DATE '2021-11-01' and DATE '2022-02-28'
                  and c.cal_date>=b.list_date and c.cal_date<coalesce(b.delist_date,DATE 'infinity');
                delete from canonical.stk_limit where ts_code='000001.SZ' and trade_date='2021-11-11';
                update canonical.stk_limit set pre_close=NULL,up_limit=NULL,down_limit=NULL
                where ts_code='000001.SZ' and trade_date='2021-11-24';
                update canonical.stock_daily set high=12 where ts_code='000001.SZ' and trade_date='2021-11-12';
                update canonical.stock_daily set low=8 where ts_code='000001.SZ' and trade_date='2021-12-02';
                update canonical.stock_daily set open=11,high=11,low=11,close=11
                where ts_code='000001.SZ' and trade_date='2021-11-15';
                update canonical.stock_daily set open=9,high=9,low=9,close=9
                where ts_code='000001.SZ' and trade_date='2021-11-16';
                update canonical.stock_daily set close=11 where ts_code='000001.SZ' and trade_date='2021-11-17';
                update canonical.stock_daily set close=9 where ts_code='000001.SZ' and trade_date='2021-11-18';
                update canonical.stock_daily set open=11 where ts_code='000001.SZ' and trade_date='2021-11-19';
                update canonical.stock_daily set open=9 where ts_code='000001.SZ' and trade_date='2021-11-22';
                update canonical.stock_daily set open=11.0000005,high=11.0000005,low=11.0000005,close=11.0000005
                where ts_code='000001.SZ' and trade_date='2021-11-23';
                update canonical.stock_daily set high=10.5,low=9.5 where ts_code='000001.SZ' and trade_date='2021-11-25';
                -- 日线 vol=0 合法；不借当前生产样本的 vol>0 观察修改 has_trade 公式。
                update canonical.stock_daily set vol=0,high=12 where ts_code='000001.SZ' and trade_date='2021-11-26';
                insert into canonical.adj_factor select ts_code,trade_date,1 from canonical.stock_daily;
                insert into canonical.stock_st
                select '000002.SZ',NULL,cal_date,'ST',NULL from canonical.trade_calendar
                where is_open and cal_date between DATE '2021-11-01' and DATE '2022-02-28';
                insert into canonical.stock_st values
                    ('830001.BJ',NULL,'2021-11-15','ST',NULL),('000001.SZ',NULL,'2021-11-03','ST',NULL);
                delete from meta.coverage;
                delete from meta.publication;
                insert into meta.publication(dataset,unit_key,row_count,run_id)
                select 'trade_calendar','SSE:'||strftime(cal_date,'%Y-%m-%d'),1,'fixture'
                from canonical.trade_calendar;
            """)
            # 控制元数据明确标记为夹具；按实际表内行数登记，不模拟 ingestion 成功结论。
            for name in ('stock_basic', 'bse_mapping', 'index_member_all'):
                con.execute(f"insert into meta.publication(dataset,unit_key,row_count,run_id) select ?, 'SNAPSHOT',count(*),'fixture' from canonical.{name}", [name])
            for name in ('stock_daily', 'adj_factor', 'suspend_daily', 'stk_limit', 'stock_st'):
                con.execute(f"""insert into meta.publication(dataset,unit_key,row_count,run_id)
                    select ?,strftime(c.cal_date,'%Y-%m-%d'),
                        (select count(*) from canonical.{name} d where d.trade_date=c.cal_date),'fixture'
                    from canonical.trade_calendar c
                    where c.is_open and c.cal_date between DATE '2021-11-01' and DATE '2022-02-28'""", [name])
            con.execute("insert into meta.coverage select dataset,unit_key,'PUBLISHED',publication_id,current_timestamp,NULL from meta.publication")

    def test_trading_status_fields_windows_prices_and_revision(self):
        self.seed_trading_status()
        before = self.snapshot()
        result = self.build(vars_dict={'trading_status_lookback_days': 0})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(before, self.snapshot())
        results = self.run_results()
        self.assertEqual(results['stock_trading_status_grain'], ('pass', 0))
        self.assertEqual(results['stock_trading_status_bse_mapping_collision'], ('pass', 0))
        self.assertEqual(results['stock_trading_status_suspend_conflict'], ('warn', 1))
        self.assertEqual(results['stock_trading_status_limit_breach_conflict'], ('warn', 2))
        with duckdb.connect(str(self.path)) as con:
            # 独立静态清单同时约束列顺序和类型，不从 SQL 实现反向生成预期。
            expected = [('ts_code','VARCHAR'),('trade_date','DATE'),('exchange','VARCHAR'),('market','VARCHAR'),
                ('has_trade','BOOLEAN'),('trade_status','VARCHAR'),('is_suspended','BOOLEAN'),
                ('is_suspended_20d','BOOLEAN'),('suspended_days_20d','UTINYINT'),('untraded_days_20d','UTINYINT'),
                ('up_limit','DOUBLE'),('down_limit','DOUBLE'),('is_up_limit','BOOLEAN'),('is_down_limit','BOOLEAN'),
                ('is_one_word_up','BOOLEAN'),('is_one_word_down','BOOLEAN'),('is_open_up_limit','BOOLEAN'),
                ('is_open_down_limit','BOOLEAN'),('is_touch_up_limit','BOOLEAN'),('is_touch_down_limit','BOOLEAN'),
                ('list_date','DATE'),('days_since_list','INTEGER'),('listed_trade_days','INTEGER'),
                ('is_new_stock_60d','BOOLEAN'),('is_st','BOOLEAN')]
            self.assertEqual([(r[0],r[1]) for r in con.execute('describe serving.stock_trading_status').fetchall()], expected)
            self.assertEqual(con.execute("select table_type from information_schema.tables where table_schema='serving' and table_name='stock_trading_status'").fetchone()[0], 'BASE TABLE')
            self.assertEqual(con.execute("select count(*) from serving.stock_trading_status where ts_code='000006.SZ'").fetchone()[0], 0)
            # 11-03 是退市生效日；只保留 11-01/11-02，不靠模型和 grain 测试相同写法互相证明。
            self.assertEqual(con.execute("select trade_date::varchar from serving.stock_trading_status where ts_code='000005.SZ' order by trade_date")
                             .fetchall(), [('2021-11-01',),('2021-11-02',)])
            self.assertEqual(con.execute("select min(trade_date)::varchar from serving.stock_trading_status where exchange='BSE'").fetchone()[0], '2021-11-15')
            self.assertEqual(con.execute("select count(*) from serving.stock_daily_panel where ts_code='920001.BJ' and trade_date<DATE '2021-11-15'").fetchone()[0], 10)
            self.assertEqual(con.execute("select listed_trade_days,is_st from serving.stock_trading_status where ts_code='920001.BJ' and trade_date='2021-11-15'").fetchone(), (54, True))
            self.assertEqual(con.execute("select trade_status,is_suspended_20d,suspended_days_20d from serving.stock_trading_status where ts_code='920001.BJ' and trade_date='2021-11-16'").fetchone(), ('SUSPENDED',True,None))
            self.assertEqual(con.execute("select is_new_stock_60d,listed_trade_days from serving.stock_trading_status where ts_code='000003.SZ' and trade_date='2021-11-01'").fetchone(), (None,None))
            self.assertEqual(con.execute("select is_new_stock_60d from serving.stock_trading_status where ts_code='000003.SZ' and trade_date='2022-02-28'").fetchone(), (False,))
            self.assertEqual(con.execute("select days_since_list,is_new_stock_60d from serving.stock_trading_status where ts_code='000003.SZ' and trade_date in ('2021-12-28','2021-12-29') order by trade_date").fetchall(), [(119,None),(120,False)])
            self.assertEqual(con.execute("select listed_trade_days from serving.stock_trading_status where ts_code='000004.SZ' and trade_date='2021-11-01'").fetchone(), (34,))
            self.assertEqual(con.execute("select market,listed_trade_days,is_new_stock_60d from serving.stock_trading_status where ts_code='000002.SZ' and trade_date='2021-11-01'").fetchone(), (None,None,False))
            # 用固定事件清单作为独立窗口 oracle，覆盖 TRUE 优先、未知、滚出窗口和新股短窗口。
            events = {'2021-11-02':'SUSPENDED','2021-11-03':'UNTRADED_NO_SUSPEND',
                '2021-11-04':'INTRADAY_SUSPENDED','2021-11-05':'CONFLICT',
                '2021-11-09':'SUSPENDED','2021-11-10':'UNTRADED_NO_SUSPEND','2021-11-26':'UNTRADED_NO_SUSPEND'}
            rows = con.execute("select trade_date::varchar,trade_status,has_trade,is_suspended,is_suspended_20d,suspended_days_20d,untraded_days_20d,listed_trade_days,is_new_stock_60d,is_st from serving.stock_trading_status where ts_code='000001.SZ' order by trade_date").fetchall()
            states = [events.get(r[0], 'TRADED') for r in rows]
            for i,row in enumerate(rows):
                day,status,has_trade,suspended,roll,sc,uc,listed,new,st = row
                with self.subTest(day=day):
                    self.assertEqual(status, states[i])
                    self.assertEqual(has_trade, status not in ('SUSPENDED','UNTRADED_NO_SUSPEND'))
                    self.assertIs(suspended, True if status in ('SUSPENDED','INTRADAY_SUSPENDED') else False if status=='TRADED' else None)
                    window = states[max(0,i-19):i+1]
                    observed = sum(s in ('SUSPENDED','INTRADAY_SUSPENDED') for s in window)
                    unknown = any(s in ('UNTRADED_NO_SUSPEND','CONFLICT') for s in window)
                    self.assertIs(roll, True if observed else None if unknown else False)
                    self.assertEqual((sc,uc), (observed,sum(s in ('SUSPENDED','UNTRADED_NO_SUSPEND') for s in window)))
                    self.assertEqual((listed,new,st),(i+1,i<60,day=='2021-11-03'))
            old = con.execute("select is_suspended_20d,suspended_days_20d,untraded_days_20d from serving.stock_trading_status where ts_code='000002.SZ' order by trade_date").fetchall()
            self.assertEqual(old[:19], [(None,None,None)]*19)
            self.assertEqual(old[19:], [(False,0,0)]*(len(old)-19))
            # 八项价格布尔顺序：收盘上/下、一字上/下、开盘上/下、触及上/下。
            price_cases = {
                '2021-11-01':(False,False,False,False,False,False,True,True),
                '2021-11-15':(True,False,True,False,True,False,True,False),
                '2021-11-16':(False,True,False,True,False,True,False,True),
                '2021-11-17':(True,False,False,False,False,False,True,True),
                '2021-11-18':(False,True,False,False,False,False,True,True),
                '2021-11-19':(False,False,False,False,True,False,True,True),
                '2021-11-22':(False,False,False,False,False,True,True,True),
                '2021-11-23':(True,False,True,False,True,False,True,False),
                '2021-11-25':(False,False,False,False,False,False,False,False),
            }
            for day,flags in price_cases.items():
                row = con.execute("select is_up_limit,is_down_limit,is_one_word_up,is_one_word_down,is_open_up_limit,is_open_down_limit,is_touch_up_limit,is_touch_down_limit from serving.stock_trading_status where ts_code='000001.SZ' and trade_date=?",[day]).fetchone()
                self.assertEqual(row,flags,day)
            for day in ('2021-11-11','2021-11-12','2021-11-24','2021-12-02'):
                self.assertEqual(con.execute("select up_limit,down_limit,is_up_limit,is_touch_down_limit from serving.stock_trading_status where ts_code='000001.SZ' and trade_date=?",[day]).fetchone(), (None,None,None,None))
            self.assertEqual(con.execute("select up_limit,down_limit,is_up_limit from serving.stock_trading_status where ts_code='000001.SZ' and trade_date='2021-11-26'").fetchone(), (11,9,None))
            con.execute("insert into canonical.suspend_daily values ('000001.SZ','2021-11-05','R',NULL)")
            # Table 不随源修订立即变化；下一次标准物化才刷新。
            self.assertEqual(con.execute("select trade_status from serving.stock_trading_status where ts_code='000001.SZ' and trade_date='2021-11-05'").fetchone()[0], 'CONFLICT')
        result = self.build()
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual(self.run_results()['stock_trading_status_limit_breach_conflict'],('pass',0))
        with duckdb.connect(str(self.path),read_only=True) as con:
            self.assertEqual(con.execute("select trade_status from serving.stock_trading_status where ts_code='000001.SZ' and trade_date='2021-11-05'").fetchone()[0], 'TRADED')

    def test_trading_status_new_dependencies_block_and_protect_existing_table(self):
        result = self.build()
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        with duckdb.connect(str(self.path),read_only=True) as con:
            old = con.execute('select * from serving.stock_trading_status order by ts_code,trade_date').fetchall()
        # 包含前置日历和全部五张日频表；缺旧成功指针必须在模型替换之前阻断。
        for dataset,unit in [('stock_basic','SNAPSHOT'),('bse_mapping','SNAPSHOT'),
                ('trade_calendar','SSE:2020-03-11')]+[(d,'2020-03-12') for d in ('stock_daily','adj_factor','suspend_daily','stk_limit','stock_st')]:
            with self.subTest(dataset=dataset,unit=unit):
                with duckdb.connect(str(self.path)) as con:
                    con.execute('delete from meta.coverage where dataset=? and unit_key=?',[dataset,unit])
                result = self.build()
                self.assertNotEqual(result.returncode,0,result.stdout+result.stderr)
                self.assertIn('Upstream data not published',result.stdout+result.stderr)
                with duckdb.connect(str(self.path)) as con:
                    self.assertEqual(con.execute('select * from serving.stock_trading_status order by ts_code,trade_date').fetchall(),old)
                    con.execute("insert into meta.coverage select dataset,unit_key,'PUBLISHED',publication_id,current_timestamp,NULL from meta.publication where dataset=? and unit_key=?",[dataset,unit])
        # 即便 Coverage 仍成功，缺日历事实也不能静默缩短网格。
        with duckdb.connect(str(self.path)) as con:
            con.execute("delete from canonical.trade_calendar where cal_date='2020-03-12'")
        result = self.build()
        self.assertNotEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('Upstream data not published',result.stdout+result.stderr)

    def test_trading_status_unregistered_dates_and_mapping_collisions(self):
        self.seed_trading_status()
        # 业务表中混入未登记日期，即使在网格外也阻断共享构建。
        with duckdb.connect(str(self.path)) as con:
            con.execute("insert into canonical.stock_st values ('000001.SZ',NULL,'2022-03-01','ST',NULL)")
        result = self.build()
        self.assertNotEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('Upstream data not published',result.stdout+result.stderr)
        with duckdb.connect(str(self.path)) as con:
            con.execute("delete from canonical.stock_st where trade_date='2022-03-01'")
            # 在三个原业务键上分别制造新旧码并存；不允许聚合或重复匹配掩盖碰撞。
            con.execute("insert into canonical.suspend_daily values ('920001.BJ','2021-11-16','S',NULL)")
            con.execute("insert into canonical.stk_limit select '920001.BJ',trade_date,pre_close,up_limit,down_limit,asset_type,exchange from canonical.stk_limit where ts_code='830001.BJ' and trade_date='2021-11-15'")
            con.execute("insert into canonical.stock_st values ('920001.BJ',NULL,'2021-11-15','ST',NULL)")
        result = self.build()
        self.assertNotEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual(self.run_results()['stock_trading_status_bse_mapping_collision'],('fail',3))
        # ERROR 数据测试不保证恢复旧 Table，遵守标准物化已确认的失败边界。
        with duckdb.connect(str(self.path),read_only=True) as con:
            self.assertGreater(con.execute("select count(*) from serving.stock_trading_status where ts_code='920001.BJ' and trade_date='2021-11-15'").fetchone()[0],1)


if __name__ == '__main__':
    unittest.main()
