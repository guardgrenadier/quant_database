"""风险模型隔离验证；人工数据不代表供应商发布或生产验收。"""

from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

import duckdb
import numpy as np
import polars as pl
import pyarrow as pa
import pyarrow.parquet as pq

from quant_data import db
from quant_data.datasets.stock_basic import StockBasicDataset
from quant_data.datasets.stock_daily import StockDailyDataset
from quant_data.datasets.daily_basic import DailyBasicDataset
from quant_data.datasets.trade_calendar import TradeCalendarDataset
from quant_data.datasets.index_member_all import IndexMemberAllDataset
from quant_data.datasets.stock_st import StockStDataset
from quant_data.datasets.suspend_daily import SuspendDailyDataset
from quant_data.datasets.adj_factor import AdjFactorDataset
from quant_data.datasets.stk_limit import StkLimitDataset
from quant_data.datasets.bse_mapping import BseMappingDataset
from quant_data.risk.contracts import INDUSTRIES, STYLES
from quant_data.risk.fingerprint import source_days
from quant_data.risk.descriptors import load_panel, describe
from quant_data.risk.exposures import daily_exposures
from quant_data.risk.neutralize import neutralize_factor
from quant_data.risk.regression import fit_wls, daily_returns
from quant_data.risk import storage
from quant_data.risk.fingerprint import SQL


def seed(con, count=280):
    for dataset in (StockBasicDataset(),StockDailyDataset(),DailyBasicDataset(),TradeCalendarDataset(),
                    IndexMemberAllDataset(),StockStDataset(),SuspendDailyDataset()):
        db.initialize(con,dataset)
    start=date(2020,1,1)
    days=[]
    natural=[]
    day=start
    while len(days)<count:
        natural.append((day,day.weekday()<5))
        if day.weekday()<5:
            days.append(day)
        day+=timedelta(days=1)
    rng=np.random.default_rng(129)
    codes=[f'{j:06}.SZ' for j in range(186)]
    con.executemany("INSERT INTO canonical.stock_basic(ts_code,symbol,name,exchange,list_status,list_date) VALUES (?,?,?,'SZSE','L','2009-01-01')",[(c,c,c) for c in codes])
    con.executemany("INSERT INTO canonical.trade_calendar VALUES ('SSE',?,?,NULL)",natural)
    con.executemany("INSERT INTO canonical.index_member_all VALUES (?,NULL,?,NULL,?,NULL,?,NULL,'2009-01-01',NULL,'Y')",
                    [(INDUSTRIES[j//6],'L2',f'L3-{j}',c) for j,c in enumerate(codes)])
    n=len(days)*len(codes)
    daily=[]; basic=[]
    market=rng.normal(0,.008,len(days))
    beta=rng.uniform(.4,1.8,len(codes))
    for j,c in enumerate(codes):
        cap=float(np.exp(rng.normal(12,1)))
        for t,day in enumerate(days):
            ret=market[t]*beta[j]+rng.normal(0,.012)
            close=10*(1+ret)
            daily.append((c,day,10,max(10,close),min(10,close),close,10,close-10,ret*100,100.,1000.))
            mv=cap*np.exp(rng.normal(0,.05))
            basic.append((c,day,close,float(rng.uniform(.1,8)),None,None,float(rng.uniform(5,80)),
                          float(rng.uniform(5,80)),float(rng.uniform(.4,8)),None,None,None,float(rng.uniform(.1,5)),
                          None,None,None,mv,mv*.7))
    con.register('_daily_seed',pl.DataFrame(daily,schema=StockDailyDataset.schema,orient='row').to_arrow())
    con.execute('INSERT INTO canonical.stock_daily SELECT * FROM _daily_seed')
    con.unregister('_daily_seed')
    con.register('_basic_seed',pl.DataFrame(basic,schema=DailyBasicDataset.schema,orient='row').to_arrow())
    con.execute('INSERT INTO canonical.daily_basic SELECT * FROM _basic_seed')
    con.unregister('_basic_seed')
    con.execute("INSERT INTO meta.run(run_id,dataset,params,status,artifact_dir) VALUES ('fixture','fixture','{}','SUCCESS','fixture')")
    units=[('stock_basic','SNAPSHOT'),('index_member_all','SNAPSHOT')]
    units += [('trade_calendar','SSE:'+d.isoformat()) for d,_ in natural]
    units += [(s,d.isoformat()) for d in days for s in ('stock_daily','daily_basic','stock_st','suspend_daily')]
    con.executemany("INSERT INTO meta.publication(dataset,unit_key,row_count,run_id) VALUES (?,?,0,'fixture')",units)
    con.execute("INSERT INTO meta.coverage SELECT dataset,unit_key,'PUBLISHED',publication_id,now(),NULL FROM meta.publication")
    return days


class RiskMathTest(unittest.TestCase):
    def test_constrained_factor_coefficients_and_tstats_against_kkt_oracle(self):
        rng=np.random.default_rng(773);n=186;day=date(2020,1,2)
        labels=np.repeat(INDUSTRIES,6);cap=rng.uniform(1,20,n)
        controls=rng.normal(size=(n,9))
        previous=pl.DataFrame({'ts_code':[f'{j:06}.SZ' for j in range(n)],'sw_l1_code':labels,
            'in_est_universe':[True]*n,'circ_mv':cap,'wls_weight':np.sqrt(cap),
            **{name:controls[:,j] for j,name in enumerate(STYLES)}})
        dummy=np.column_stack([labels==label for label in INDUSTRIES]).astype(float)
        x=np.column_stack((np.ones(n),dummy,controls))
        y=x@rng.normal(0,.01,41)+rng.normal(0,.003,n)
        current=pl.DataFrame({'ts_code':previous['ts_code'],'raw_return':y})
        actual,specific,_=daily_returns(previous,current,day)
        w=np.sqrt(cap)/np.sqrt(cap).sum()
        shares=np.array([cap[labels==label].sum()/cap.sum() for label in INDUSTRIES])
        constraint=np.r_[0,shares,np.zeros(9)]
        # 独立 KKT 法直接求解 41 维受约束正规方程，不复用生产的消元或 QR。
        gram=x.T@(w[:,None]*x)
        kkt=np.block([[gram,constraint[:,None]],[constraint[None,:],np.zeros((1,1))]])
        expected=np.linalg.solve(kkt,np.r_[x.T@(w*y),0])[:41]
        sse=np.dot(w,(y-x@expected)**2)
        variance=np.diag(np.linalg.inv(kkt)[:41,:41])*sse/(n-40)
        np.testing.assert_allclose(actual['factor_return'],expected,atol=1e-12,rtol=1e-11)
        np.testing.assert_allclose(actual['t_stat'],expected/np.sqrt(variance),atol=1e-10,rtol=1e-10)
        np.testing.assert_allclose(specific['specific_return'],y-x@expected,atol=1e-12)
        with self.assertRaisesRegex(ValueError,f'{day}: empty regression industry'):
            daily_returns(previous.filter(pl.col('sw_l1_code')!=INDUSTRIES[-1]),current,day)

    def test_python_and_dbt_fingerprints_share_identical_sql(self):
        macro=(Path(__file__).resolve().parents[1]/'dbt/macros/risk_source_fingerprints.sql').read_text()
        self.assertEqual(macro.split('\n',1)[1].rsplit('{% endmacro %}',1)[0].strip(),SQL.strip())

    def test_wls_and_neutralization_restore_categories_and_order(self):
        rng=np.random.default_rng(32); n=90
        x=rng.normal(size=n); labels=np.array(['A','B','C']*(n//3)); weights=rng.uniform(.2,2,n)
        y=2*x+np.where(labels=='A',1,np.where(labels=='B',-1,0))+rng.normal(0,.1,n)
        day=date(2020,1,1)
        factors=pl.DataFrame({'ts_code':[str(i) for i in range(n)],'trade_date':[day]*n,'alpha':y})
        exposure=factors.select('ts_code','trade_date').with_columns(pl.Series('size',x),pl.Series('group',labels),pl.Series('w',weights))
        result=neutralize_factor(factors,exposure,factor_col='alpha',continuous_cols=['size'],category_col='group',weighting='w')
        residual=result.data['alpha_neutral'].to_numpy()
        self.assertEqual(result.data['ts_code'].to_list(),factors['ts_code'].to_list())
        for control in [np.ones(n),x,*[labels==label for label in ('A','B','C')]]:
            self.assertLess(abs(np.dot(weights,residual*control)/weights.sum()),1e-12)
        self.assertAlmostEqual(np.dot(weights,residual**2)/weights.sum(),1)
        self.assertEqual(result.diagnostics.filter(pl.col('factor_group')=='category').height,3)
        design=np.column_stack((np.ones(n),x,labels=='A',labels=='B')).astype(float)
        fit=fit_wls(y,design,weights,context='test')
        inverse=np.linalg.inv(design.T@(weights[:,None]*design))
        np.testing.assert_allclose(fit['cov'],(np.dot(weights,fit['residual']**2)/(n-4))*inverse,rtol=1e-12,atol=1e-14)
        self.assertAlmostEqual(result.diagnostics['r2_wls'][0],fit['r2'])

    def test_neutralization_single_category_exact_fit_and_invalid_inputs(self):
        factor=pl.DataFrame({'ts_code':['a','b','c','d'],'trade_date':[date(2020,1,1)]*4,'alpha':[1.,2.,3.,4.]})
        exposure=factor.select('ts_code','trade_date').with_columns(pl.lit('A').alias('group'),pl.Series('x',[1.,2.,3.,4.]))
        result=neutralize_factor(factor,exposure,factor_col='alpha',continuous_cols=['x'],category_col='group',weighting='equal',standardize_output=False)
        self.assertEqual(result.diagnostics['factor_group'].to_list(),['continuous','intercept'])
        self.assertTrue(result.diagnostics['t_stat'].is_null().all())
        np.testing.assert_allclose(result.data['alpha_neutral'],0,atol=1e-14)
        with self.assertRaisesRegex(ValueError,'zero residual'):
            neutralize_factor(factor,exposure,factor_col='alpha',continuous_cols=['x'],category_col='group',weighting='equal')
        with self.assertRaisesRegex(ValueError,'duplicate'):
            neutralize_factor(pl.concat([factor,factor]),exposure,factor_col='alpha')
        with self.assertRaisesRegex(ValueError,'nonfinite'):
            neutralize_factor(factor.with_columns(pl.lit(float('nan')).alias('alpha')),exposure,factor_col='alpha',continuous_cols=['x'],category_col='group',weighting='equal')

    def test_neutralization_defaults_custom_weights_and_unmatched_rows(self):
        rng=np.random.default_rng(44);n=90;day=date(2020,1,1)
        exposure=pl.DataFrame({'ts_code':[str(i) for i in range(n)],'trade_date':[day]*n,
            'sw_l1_code':['A','B']*(n//2),'circ_mv':rng.uniform(1,10,n),
            'in_est_universe':[i%3!=0 for i in range(n)],**{s:rng.normal(size=n) for s in STYLES}})
        factor=exposure.select('ts_code','trade_date').with_columns(pl.Series('alpha',rng.normal(size=n)))
        result=neutralize_factor(factor,exposure,factor_col='alpha')
        self.assertEqual(result.data.height,n)
        est=neutralize_factor(factor,exposure,factor_col='alpha',est_only=True)
        self.assertEqual(est.data['alpha_neutral'].null_count(),n//3)
        partial=neutralize_factor(factor,exposure.head(60),factor_col='alpha',continuous_cols=['size'],weighting='cap')
        self.assertEqual(partial.data['alpha_neutral'].null_count(),30)
        custom=neutralize_factor(factor,exposure.with_columns(pl.col('circ_mv').sqrt().alias('custom')),
            factor_col='alpha',continuous_cols=[],category_col=None,weighting='custom')
        self.assertEqual(custom.diagnostics['factor_group'].to_list(),['intercept'])
        with self.assertRaisesRegex(ValueError,'rank deficient'):
            neutralize_factor(factor,exposure.with_columns(pl.col('size').alias('duplicate')),
                factor_col='alpha',continuous_cols=['size','duplicate'])


class RiskInputsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=TemporaryDirectory(); cls.path=Path(cls.temp.name)/'fixture.duckdb'
        cls.con=duckdb.connect(str(cls.path)); cls.days=seed(cls.con)

    @classmethod
    def tearDownClass(cls):
        cls.con.close(); cls.temp.cleanup()

    def test_fingerprint_coverage_and_snapshot_identity(self):
        days=source_days(self.con)
        self.assertEqual(sum(v['source_fingerprint'] is not None for v in days.values()),6)
        before=days[self.days[-1].isoformat()]['source_fingerprint']
        self.con.execute('BEGIN')
        try:
            self.con.execute("UPDATE meta.coverage SET publication_id=999999 WHERE dataset='stock_basic'")
            self.assertEqual(source_days(self.con)[self.days[-1].isoformat()]['source_fingerprint'],before)
            self.con.execute("DELETE FROM meta.coverage WHERE dataset='stock_st' AND unit_key=?",[self.days[-3].isoformat()])
            self.assertIsNone(source_days(self.con)[self.days[-1].isoformat()]['source_fingerprint'])
        finally:
            self.con.execute('ROLLBACK')

    def test_historical_fingerprint_span_and_semantic_snapshot_changes(self):
        initial=source_days(self.con)
        self.con.execute('BEGIN')
        try:
            revision=self.days[3].isoformat()
            self.con.execute("UPDATE meta.coverage SET publication_id=publication_id+10000 WHERE dataset='daily_basic' AND unit_key=?",[revision])
            current=source_days(self.con)
            changed=[d for d in current if current[d]['source_fingerprint']!=initial[d]['source_fingerprint']]
            self.assertEqual(changed,[d.isoformat() for d in self.days[274:278]])
            self.con.execute("UPDATE meta.coverage SET publication_id=publication_id-10000 WHERE dataset='daily_basic' AND unit_key=?",[revision])
            # 今日新增证券的快照内容不应污染此前日期身份。
            self.con.execute("INSERT INTO canonical.stock_basic(ts_code,symbol,name,exchange,list_status,list_date) VALUES ('999999.SZ','999999','new','SZSE','L',?)",[self.days[-1]])
            current=source_days(self.con)
            self.assertEqual([d for d in current if current[d]['source_fingerprint']!=initial[d]['source_fingerprint']],[self.days[-1].isoformat()])
        finally:
            self.con.execute('ROLLBACK')

    def test_delist_effective_day_panel_and_fingerprint_keep_industry_end_inclusive(self):
        """证券在退市日退出；行业 out_date 仍含当日，两个退出事件不能一起平移。"""
        baseline=source_days(self.con)
        code='000000.SZ'; boundary=self.days[-2]
        self.con.execute('BEGIN')
        try:
            # 保留边界及之后的日线夹具，证明风险加载器主动排除而非依赖源刚好无行。
            self.con.execute("UPDATE canonical.stock_basic SET delist_date=? WHERE ts_code=?",[boundary,code])
            panel=load_panel(self.con,self.days[-3],self.days[-1]).filter(pl.col('ts_code')==code)
            self.assertEqual(panel['trade_date'].to_list(),[self.days[-3]])
            current=source_days(self.con)
            self.assertEqual([d for d in current if current[d]['source_fingerprint']!=baseline[d]['source_fingerprint']],
                             [d.isoformat() for d in self.days[-2:]])
            self.assertEqual(self.con.execute('SELECT count(*) FROM canonical.stock_daily WHERE ts_code=? AND trade_date>=?',
                                             [code,boundary]).fetchone()[0],2)
            # 独立检验行业区间：退出应从 out_date 后一天生效，边界日仍有行业归属。
            self.con.execute('UPDATE canonical.stock_basic SET delist_date=NULL WHERE ts_code=?',[code])
            self.con.execute("UPDATE canonical.index_member_all SET out_date=?,is_new='N' WHERE ts_code=?",[boundary,code])
            current=source_days(self.con)
            self.assertEqual([d for d in current if current[d]['source_fingerprint']!=baseline[d]['source_fingerprint']],
                             [self.days[-1].isoformat()])
            panel=load_panel(self.con,boundary,self.days[-1]).filter(pl.col('ts_code')==code)
            self.assertEqual(panel['sw_l1_code'].to_list(),[INDUSTRIES[0],None])
        finally:
            self.con.execute('ROLLBACK')

    def test_gates_preheat_and_missing_coverage_do_not_initialize(self):
        root=Path(self.temp.name)/'never-initialized'
        self.con.execute('BEGIN')
        try:
            self.con.execute('DELETE FROM canonical.stock_daily WHERE trade_date>?',[self.days[100]])
            with self.assertRaisesRegex(ValueError,'fewer than 275'):
                storage.sync(self.con,root=root)
            self.assertIsNone(storage._config(self.con))
            self.assertFalse(root.exists())
        finally:
            self.con.execute('ROLLBACK')
        self.con.execute('BEGIN')
        try:
            self.con.execute("DELETE FROM meta.coverage WHERE dataset='stock_st' AND unit_key=?",[self.days[-1].isoformat()])
            with self.assertRaisesRegex(ValueError,'Coverage unavailable'):
                storage.sync(self.con,root=root)
            self.assertIsNone(storage._config(self.con))
            self.assertFalse(root.exists())
        finally:
            self.con.execute('ROLLBACK')

    def test_observation_masks_imputation_and_independent_rolling_oracle(self):
        days=source_days(self.con)
        panel=load_panel(self.con,self.days[0],self.days[-1])
        code='000000.SZ';last=self.days[-1]
        # 有价格但无成交的行不参与收益与换手；行业断档不裁掉描述符历史。
        self.con.execute('BEGIN')
        try:
            self.con.execute("UPDATE canonical.stock_daily SET vol=0 WHERE ts_code=? AND trade_date=?",[code,self.days[50]])
            self.con.execute("UPDATE canonical.index_member_all SET in_date=? WHERE ts_code=?",[last,code])
            self.con.execute("UPDATE canonical.daily_basic SET pb=NULL,pe_ttm=-2,dv_ttm=NULL WHERE ts_code=? AND trade_date=?",[code,last])
            changed=load_panel(self.con,self.days[0],last)
            masked=changed.filter((pl.col('ts_code')==code)&(pl.col('trade_date')==self.days[50]))
            self.assertIsNone(masked['raw_return'][0])
            raw=describe(changed,days,first_output=self.days[274].isoformat())
            stock=raw.filter(pl.col('ts_code')==code)
            self.assertIsNotNone(stock['momentum'][-1])
            self.assertEqual(stock['traded_252d'][-1],251)
            # 动量独立逐日 oracle 明确只取 t-272..t-21，保留市场日衰减位置。
            r=changed.filter(pl.col('ts_code')==code)['raw_return'].to_list()
            offsets=np.arange(21,273)
            values=np.array([r[len(r)-1-int(k)] if r[len(r)-1-int(k)] is not None else np.nan for k in offsets])
            valid=np.isfinite(values);weights=.5**((offsets-21)/126)
            expected=252*np.average(np.log1p(values[valid]),weights=weights[valid])
            self.assertAlmostEqual(stock['momentum'][-1],expected,places=13)
            cov=raw.filter(pl.col('trade_date')==last)
            with patch('quant_data.risk.exposures._standardize',wraps=__import__('quant_data.risk.exposures',fromlist=['_standardize'])._standardize) as standard:
                daily_exposures(cov,last)
            for name in ('btop','ep_ttm','div_yield'):
                call=next(c for c in standard.call_args_list if c.args[-1]==f'{last} {name}')
                self.assertEqual(call.args[0][0],0)
            # 深跌对数超额仍在合法定义域；不使用 log(1+累计算术收益) 的替代式。
            self.con.execute("UPDATE canonical.stock_daily SET close=1,low=1,pre_close=10 WHERE ts_code=? AND trade_date=?",[code,last])
            deep=describe(load_panel(self.con,self.days[0],last),days,first_output=self.days[274].isoformat())
            self.assertTrue(np.isfinite(deep.filter((pl.col('ts_code')==code)&(pl.col('trade_date')==last))['cmra'][0]))
        finally:
            self.con.execute('ROLLBACK')

    def test_descriptors_exposures_and_regression(self):
        days=source_days(self.con)
        panel=load_panel(self.con,self.days[0],self.days[-1])
        raw=describe(panel,days,first_output=self.days[274].isoformat())
        previous,_=daily_exposures(raw.filter(pl.col('trade_date')==self.days[-2]),self.days[-2])
        current,counts=daily_exposures(raw.filter(pl.col('trade_date')==self.days[-1]),self.days[-1])
        est=current['in_est_universe'].to_numpy(); cap=current['circ_mv'].to_numpy()
        values=current.select(STYLES).to_numpy()
        np.testing.assert_allclose(np.average(values[est],axis=0,weights=cap[est]),0,atol=1e-12)
        np.testing.assert_allclose(values[est].std(axis=0,ddof=1),1,atol=1e-12)
        w=np.sqrt(cap[est]); w/=w.sum()
        for a,b in [('nl_size','size'),('res_vol','beta'),('res_vol','size')]:
            va=current[a].to_numpy()[est]; vb=current[b].to_numpy()[est]
            self.assertLess(abs(np.dot(w,(va-w@va)*(vb-w@vb))),1e-12)
        factors,specific,fit=daily_returns(previous,raw.filter(pl.col('trade_date')==self.days[-1]),self.days[-1])
        self.assertEqual(factors.height,41); self.assertEqual(specific.height,counts['cov_count'])
        industry=factors.filter(pl.col('factor_group')=='industry')
        self.assertLess(abs((industry['factor_return']*industry['industry_cap_share']).sum()),1e-12)
        self.assertGreater(fit['r2_wls'],0)
        # 昨日估计池外的股票今日即使有极端收益，也只改变自身特质收益。
        edge=previous.with_columns(pl.when(pl.col('ts_code')=='000000.SZ').then(False)
                                   .otherwise(pl.col('in_est_universe')).alias('in_est_universe'))
        today=raw.filter(pl.col('trade_date')==self.days[-1])
        base_factor,base_specific,_=daily_returns(edge,today,self.days[-1])
        extreme=today.with_columns(pl.when(pl.col('ts_code')=='000000.SZ').then(10.)
                                  .otherwise(pl.col('raw_return')).alias('raw_return'))
        edge_factor,edge_specific,_=daily_returns(edge,extreme,self.days[-1])
        np.testing.assert_array_equal(base_factor['factor_return'],edge_factor['factor_return'])
        self.assertNotEqual(base_specific['specific_return'][0],edge_specific['specific_return'][0])
        # 增量加载左界移动后，目标日所有有限窗描述符必须与完整加载相同。
        truncated_days={d:v for d,v in days.items() if d>=self.days[5].isoformat()}
        local=describe(panel.filter(pl.col('trade_date')>=self.days[5]),truncated_days,first_output=self.days[-1].isoformat())
        names=['beta','momentum','dastd','cmra','hsigma','stom','stoq','stoa','traded_252d']
        full_values=raw.filter(pl.col('trade_date')==self.days[-1]).select(names).to_numpy()
        local_values=local.filter(pl.col('trade_date')==self.days[-1]).select(names).to_numpy()
        np.testing.assert_array_equal(full_values,local_values)

    def test_storage_bundle_recovery_and_readonly_cli(self):
        root=Path(self.temp.name)/'risk'
        def authority():
            return [self.con.execute(f'SELECT count(*),bit_xor(hash(t)) FROM {name} t').fetchall()
                for name in ('canonical.stock_daily','canonical.daily_basic','meta.coverage','meta.publication','meta.run')]
        before=authority()
        built=storage.sync(self.con,root=root)
        self.assertEqual(len(built['updated_days']),6)
        self.assertEqual(authority(),before)
        self.assertEqual(storage.verify(self.con,with_hashes=True)['status'],'OK')
        self.assertEqual(storage.sync(self.con)['updated_days'],[])
        day=self.days[-1].isoformat()
        saved=self.con.execute('SELECT source_fingerprint FROM storage.risk_model_day WHERE trade_date=?',[day]).fetchone()[0]
        # 受控注入中断：第一份文件替换成功后第二份安装失败，状态仍应保留旧指纹。
        self.con.execute("UPDATE meta.coverage SET publication_id=publication_id+10000 WHERE dataset='stock_daily' AND unit_key=?",[day])
        install=storage.minute.install_staged_day
        calls=[]
        def interrupt(report):
            calls.append(report)
            if len(calls)==2:
                raise OSError('injected installation interruption')
            return install(report)
        with patch.object(storage.minute,'install_staged_day',side_effect=interrupt):
            with self.assertRaisesRegex(OSError,'injected'):
                storage.sync(self.con)
        self.assertEqual(self.con.execute('SELECT source_fingerprint FROM storage.risk_model_day WHERE trade_date=?',[day]).fetchone()[0],saved)
        self.assertEqual(storage.sync(self.con)['updated_days'],[day])
        self.assertEqual(storage.verify(self.con,with_hashes=True)['status'],'OK')
        # 相同 Schema/行数的内容损坏仅在显式哈希模式检查，修复必须整日重建。
        path=storage._path(root,'factor_returns',day)
        original=pq.ParquetFile(path).read()
        altered=original.set_column(2,original.schema.field(2),pa.array([99.]*original.num_rows))
        pq.write_table(altered,path)
        self.assertEqual(storage.sync(self.con)['updated_days'],[])
        self.assertEqual(storage.verify(self.con,with_hashes=True)['status'],'FAILED')
        self.assertEqual(storage.sync(self.con,with_hashes=True)['updated_days'],[day])
        self.assertEqual(storage.verify(self.con,with_hashes=True)['status'],'OK')
        storage._path(root,'exposures',day).unlink()
        self.assertEqual(storage.sync(self.con)['updated_days'],[day])
        # 缺失 Coverage 在任何清理/写入前阻断；恢复发布后重新核验不变量。
        digest={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*.parquet')}
        self.con.execute('BEGIN')
        self.con.execute("DELETE FROM meta.coverage WHERE dataset='stock_st' AND unit_key=?",[day])
        with self.assertRaisesRegex(ValueError,'upstream unavailable'):
            storage.sync(self.con)
        self.assertIn(day,storage.verify(self.con)['upstream_unavailable_days'])
        self.assertEqual({p:hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*.parquet')},digest)
        self.con.execute('ROLLBACK')
        # 未登记且不可算的合法残留可清理，陌生路径必须原样保留并硬阻断。
        orphan=root/'exposures'/'trade_date=1999-01-01'/'data.parquet'
        orphan.parent.mkdir();orphan.write_bytes(b'not-authoritative')
        self.assertEqual(storage.sync(self.con)['removed_days'],['1999-01-01'])
        unknown=root/'unknown.txt';unknown.write_text('keep')
        with self.assertRaisesRegex(ValueError,'unexpected risk path'):
            storage.sync(self.con)
        self.assertEqual(unknown.read_text(),'keep');unknown.unlink()
        for table,schema in storage.SCHEMAS.items():
            self.assertEqual(self.con.execute(f'SELECT count(*) FROM serving.risk_{table}').fetchone()[0],
                             sum(pq.ParquetFile(p).metadata.num_rows for p in (root/table).rglob('*.parquet')))
            self.assertEqual(len(self.con.execute(f'DESCRIBE serving.risk_{table}').fetchall()),len(schema)+1)
        # 真正重开数据库后执行只读 CLI，避免只在创建 View 的连接中验证。
        self.con.close()
        try:
            command=[sys.executable,'-m','quant_data','risk','verify','--db',str(self.path),'--with-hashes']
            result=subprocess.run(command,capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(json.loads(result.stdout)['status'],'OK')
        finally:
            self.__class__.con=duckdb.connect(str(self.path))

    def test_z_dbt_staleness_warn_and_missing_upstream(self):
        # 此测试也能独立运行，不依赖 unittest 的其他方法先建立风险状态。
        if storage._config(self.con) is None:
            storage.sync(self.con,root=Path(self.temp.name)/'risk')
        # dbt 的既有全局前置门禁仍生效，夹具显式补齐它要求的非风险依赖。
        for dataset in (AdjFactorDataset(),StkLimitDataset(),BseMappingDataset()):
            db.initialize(self.con,dataset)
        self.con.execute('INSERT INTO canonical.adj_factor SELECT ts_code,trade_date,1 FROM canonical.stock_daily')
        self.con.execute("INSERT INTO meta.publication(dataset,unit_key,row_count,run_id) VALUES ('bse_mapping','SNAPSHOT',0,'fixture')")
        self.con.execute("INSERT INTO meta.publication(dataset,unit_key,row_count,run_id) SELECT dataset,trade_date::VARCHAR,0,'fixture' FROM (VALUES ('adj_factor'),('stk_limit')) s(dataset) CROSS JOIN (SELECT DISTINCT trade_date FROM canonical.stock_daily) d")
        self.con.execute("INSERT INTO meta.coverage SELECT dataset,unit_key,'PUBLISHED',publication_id,now(),NULL FROM meta.publication p WHERE NOT EXISTS (SELECT 1 FROM meta.coverage c WHERE c.dataset=p.dataset AND c.unit_key=p.unit_key)")
        root=Path(self.temp.name)
        env={**os.environ,'QUANT_DATA_DB':str(self.path),'DBT_TARGET_PATH':str(root/'target'),
             'DBT_LOG_PATH':str(root/'logs'),'DBT_SEND_ANONYMOUS_USAGE_STATS':'false'}
        command=[str(Path(sys.executable).with_name('dbt')),'test','--project-dir','dbt','--profiles-dir','dbt',
                 '--select','risk_model_sync_staleness','--vars','{"risk_sync_tail_grace_days":0}','--no-use-colors']
        def invoke():
            result=subprocess.run(command,env=env,capture_output=True,text=True,timeout=90)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            items=json.loads((root/'target/run_results.json').read_text())['results']
            return next(r for r in items if r['unique_id'].endswith('.risk_model_sync_staleness'))
        self.con.close()
        try:
            self.assertEqual(invoke()['status'],'pass')
            with duckdb.connect(str(self.path)) as change:
                change.execute("UPDATE meta.coverage SET publication_id=publication_id+20000 WHERE dataset='daily_basic' AND unit_key=?",[self.days[-1].isoformat()])
            result=invoke()
            self.assertEqual(result['status'],'warn');self.assertEqual(result['failures'],1)
            with duckdb.connect(str(self.path)) as change:
                change.execute("DELETE FROM meta.coverage WHERE dataset='daily_basic' AND unit_key=?",[self.days[-1].isoformat()])
            result=invoke()
            self.assertEqual(result['status'],'warn');self.assertEqual(result['failures'],1)
        finally:
            self.__class__.con=duckdb.connect(str(self.path))
