"""串行维护窗口内的四文件整日派生发布；文件异常从已发布上游重算。"""

from datetime import date
import os
from pathlib import Path
import re
import shutil

import duckdb
import numpy as np
import polars as pl
import pyarrow as pa
import pyarrow.parquet as pq

from quant_data.db import transaction
from quant_data.datasets import stock_1min_storage as minute
from quant_data.datasets.stock_5min import _date_range, _literal
from .contracts import FACTORS, INDUSTRIES, LAYOUT_VERSION, SCHEMAS, STYLES
from .descriptors import describe, load_panel
from .exposures import daily_exposures
from .fingerprint import source_days
from .regression import daily_returns

DEFAULT_ROOT = Path('data/risk_model')
TABLES = tuple(SCHEMAS)
HASH_COLUMNS = ('exposures_sha256','factor_returns_sha256','specific_returns_sha256','diagnostics_sha256')
DAY_COLUMNS = ('trade_date','source_fingerprint','cov_count','est_count','reg_sample_count','specific_count',*HASH_COLUMNS,'updated_at')


def _config(con):
    kinds = dict(con.execute("""SELECT table_name,table_type FROM information_schema.tables
        WHERE table_schema='storage' AND table_name IN ('risk_model_config','risk_model_day')""").fetchall())
    if not kinds:
        return None
    if kinds != {'risk_model_config':'BASE TABLE','risk_model_day':'BASE TABLE'}:
        raise ValueError('incomplete risk storage tables')
    columns = [r[0] for r in con.execute('DESCRIBE storage.risk_model_day').fetchall()]
    if columns != list(DAY_COLUMNS):
        raise ValueError('incompatible risk_model_day schema')
    rows = con.execute('SELECT singleton,root_path,layout_version FROM storage.risk_model_config').fetchall()
    if len(rows)!=1 or rows[0][0]!=1 or rows[0][2]!=LAYOUT_VERSION or not Path(rows[0][1]).is_absolute():
        raise ValueError('invalid risk_model_config')
    return dict(root_path=rows[0][1],layout_version=rows[0][2])


def _records(con, config):
    if config is None:
        return {}
    return {r[0].isoformat():dict(zip(DAY_COLUMNS[1:-1],r[1:-1]))
            for r in con.execute('SELECT * FROM storage.risk_model_day ORDER BY trade_date').fetchall()}


def _path(root, table, day):
    return root/table/f'trade_date={day}'/'data.parquet'


def _scan(root):
    files,errors = {},[]
    # 链接包括根目录祖先；先检查再 resolve，禁止将陌生链接目标当成本模块目录。
    if any(p.is_symlink() for p in (root,*root.parents)):
        return {},[f'symlink risk root: {root}']
    if not root.exists():
        return {},[]
    if not root.is_dir():
        return {},[f'risk root is not a directory: {root}']
    for folder in sorted(root.iterdir()):
        if folder.is_symlink() or not folder.is_dir() or folder.name not in (*TABLES,'staging'):
            errors.append(f'unexpected risk path: {folder}')
            continue
        if folder.name=='staging':
            if any(p.is_symlink() for p in folder.rglob('*')):
                errors.append(f'symlink inside staging: {folder}')
            continue
        for partition in sorted(folder.iterdir()):
            match=re.fullmatch(r'trade_date=([0-9]{4}-[0-9]{2}-[0-9]{2})',partition.name)
            try:
                day=date.fromisoformat(match[1]).isoformat() if match else None
            except ValueError:
                day=None
            if day is None or partition.is_symlink() or not partition.is_dir():
                errors.append(f'unexpected risk partition: {partition}')
                continue
            files.setdefault(day,{})
            for path in partition.iterdir():
                if path.name!='data.parquet' or path.is_symlink() or not path.is_file():
                    errors.append(f'unexpected risk file: {path}')
                else:
                    files[day][folder.name]=path
    return files,errors


def _file_errors(files, record, *, with_hashes=False):
    errors=[]
    counts=(record['cov_count'],41,record['specific_count'],1)
    for table,count,hash_column in zip(TABLES,counts,HASH_COLUMNS):
        path=files.get(table)
        if path is None:
            errors.append(f'{table}: missing file')
            continue
        try:
            parquet=pq.ParquetFile(path)
            if not parquet.schema_arrow.equals(SCHEMAS[table],check_metadata=False):
                errors.append(f'{table}: incompatible schema')
            if parquet.metadata.num_rows!=count:
                errors.append(f'{table}: row count differs')
            if with_hashes and minute.file_sha256(path)!=record[hash_column]:
                errors.append(f'{table}: SHA-256 differs')
        except (OSError,ValueError,pa.ArrowException) as exc:
            errors.append(f'{table}: unreadable Parquet: {exc}')
    return errors


def _view_select(root,table):
    fields=','.join('p.'+name for name in SCHEMAS[table].names)
    glob=root/table/'trade_date=*'/'data.parquet'
    return f"""SELECT {fields},p.trade_date FROM read_parquet({_literal(glob)},
        hive_partitioning=true,hive_types={{'trade_date':'DATE'}}) p
        JOIN storage.risk_model_day d ON p.trade_date=d.trade_date"""


def _ensure_views(con,root):
    has_days=con.execute('SELECT count(*) FROM storage.risk_model_day').fetchone()[0]>0
    con.execute('CREATE SCHEMA IF NOT EXISTS serving')
    for table in TABLES:
        kind=con.execute("SELECT table_type FROM information_schema.tables WHERE table_schema='serving' AND table_name=?",['risk_'+table]).fetchone()
        if kind and kind[0]!='VIEW':
            raise ValueError(f'serving.risk_{table} must be a View')
        if has_days:
            con.execute(f'CREATE OR REPLACE VIEW serving.risk_{table} AS {_view_select(root,table)}')
        else:
            con.execute(f'DROP VIEW IF EXISTS serving.risk_{table}')


def _view_errors(con,root,has_days):
    errors=[]
    for table in TABLES:
        row=con.execute("SELECT table_type FROM information_schema.tables WHERE table_schema='serving' AND table_name=?",['risk_'+table]).fetchone()
        if not has_days:
            if row:
                errors.append(f'risk_{table}: unexpected View without days')
            continue
        if row!=('VIEW',):
            errors.append(f'risk_{table}: missing View')
            continue
        try:
            actual=con.execute("SELECT view_definition FROM information_schema.views WHERE table_schema='serving' AND table_name=?",['risk_'+table]).fetchone()[0]
            # 独立内存库规范化 DuckDB View SQL，不在只读被检库创建任何对象。
            with duckdb.connect() as expected:
                expected.execute('CREATE SCHEMA storage; CREATE SCHEMA serving; CREATE TABLE storage.risk_model_day(trade_date DATE)')
                expected.execute(f'CREATE VIEW serving.risk_{table} AS {_view_select(root,table)}')
                wanted=expected.execute("SELECT view_definition FROM information_schema.views WHERE table_schema='serving' AND table_name=?",['risk_'+table]).fetchone()[0]
                schema=expected.execute(f'DESCRIBE serving.risk_{table}').fetchall()
            if actual!=wanted or [(r[0],r[1]) for r in con.execute(f'DESCRIBE serving.risk_{table}').fetchall()]!=[(r[0],r[1]) for r in schema]:
                errors.append(f'risk_{table}: View definition/schema differs')
        except (duckdb.Error,OSError,ValueError) as exc:
            errors.append(f'risk_{table}: cannot inspect View: {exc}')
    return errors


def status(con, *, with_hashes=False):
    """只读汇总上游、文件和 View 状态；未初始化时也不创建控制表。"""
    config=_config(con)
    sources=source_days(con)
    records=_records(con,config)
    root=Path(config['root_path']) if config else DEFAULT_ROOT.absolute()
    files,errors=_scan(root) if config else ({},[])
    tail=[]; historical=[]; unavailable=[]; stale=[]
    maximum=max(records,default='')
    candidates={d:v for d,v in sources.items() if v['rn']>=275}
    for day in sorted(set(candidates)|set(records)|set(files)):
        source=candidates.get(day); record=records.get(day); reasons=[]
        if (source is None or source['source_fingerprint'] is None) and record:
            unavailable.append(day)
            reasons.append('upstream unavailable')
        if source and source['source_fingerprint']:
            if not record:
                (tail if day>maximum else historical).append(day)
                reasons.append('missing state')
            elif source['source_fingerprint']!=record['source_fingerprint']:
                historical.append(day)
                reasons.append('stale fingerprint')
        if record:
            reasons.extend(_file_errors(files.get(day,{}),record,with_hashes=with_hashes))
        elif day in files:
            reasons.append('unregistered files')
        if reasons:
            stale.append(dict(trade_date=day,reasons=reasons))
    errors.extend(_view_errors(con,root,bool(records)))
    if minute.pending_repairs(con):
        errors.append('unfinished minute cold repair')
    # 尚未产生 275 日窗口或未发布的尾部也显式报告，不将空集称为同步完成。
    if not candidates:
        errors.append('fewer than 275 market days')
    missing_input=[d for d,v in sources.items() if not v['upstream_ok']]
    if missing_input:
        errors.append(f'upstream daily/calendar/snapshot coverage unavailable: {missing_input[:5]}')
    return dict(status='OK' if config and not errors and not stale else 'ATTENTION_REQUIRED',config=config,
        registered_days=len(records),first_day=min(records,default=None),last_day=max(records,default=None),
        stale_historical_days=sorted(set(historical)),upstream_unavailable_days=unavailable,
        pending_tail_days=tail,orphan_days=sorted(set(files)-set(records)),
        synchronization='UP_TO_DATE' if config and not errors and not stale else 'STALE_OR_MISSING',
        stale_or_missing_days=stale,errors=errors)


def verify(con, *, with_hashes=False):
    report=status(con,with_hashes=with_hashes)
    report['status']='OK' if report['status']=='OK' else 'FAILED'
    return report


def _validate(frames,counts,day):
    """重读输出后的数学及集合验收；失败不得安装任何一份新文件。"""
    expected=(counts['cov_count'],41,counts['specific_count'],1)
    for table,n in zip(TABLES,expected):
        frame=frames[table]
        if frame.height!=n:
            raise ValueError(f'{day}: {table} row count mismatch')
        for field in SCHEMAS[table]:
            col=frame[field.name]
            if not field.nullable and col.null_count():
                raise ValueError(f'{day}: {table}.{field.name} unexpected null')
            if pa.types.is_floating(field.type) and frame.select((pl.col(field.name).is_not_null() & ~pl.col(field.name).is_finite()).any()).item():
                raise ValueError(f'{day}: {table}.{field.name} nonfinite')
        if 'ts_code' in frame.columns and (frame['ts_code'].is_duplicated().any() or not frame['ts_code'].is_sorted()):
            raise ValueError(f'{day}: {table} keys not unique ascending')
    exposures=frames['exposures']; est=exposures.filter(pl.col('in_est_universe'))
    if est.height!=counts['est_count']:
        raise ValueError(f'{day}: est_count mismatch')
    values=est.select(STYLES).to_numpy(); cap=est['circ_mv'].to_numpy()
    if np.max(np.abs(np.average(values,weights=cap,axis=0)))>=1e-9 or np.max(np.abs(values.std(axis=0,ddof=1)-1))>=1e-9:
        raise ValueError(f'{day}: exposure standardization invariant')
    if (exposures['wls_weight']-exposures['circ_mv'].sqrt()).abs().max()>1e-12:
        raise ValueError(f'{day}: raw weight invariant')
    w=np.sqrt(cap);w/=w.sum()
    for a,b in [('nl_size','size'),('res_vol','beta'),('res_vol','size')]:
        va=est[a].to_numpy();vb=est[b].to_numpy()
        corr=np.dot(w,(va-w@va)*(vb-w@vb))/np.sqrt(np.dot(w,(va-w@va)**2)*np.dot(w,(vb-w@vb)**2))
        if abs(corr)>=1e-12:
            raise ValueError(f'{day}: orthogonal exposure invariant {a}/{b}')
    factor=frames['factor_returns']
    if factor['factor_name'].to_list()!=list(FACTORS):
        raise ValueError(f'{day}: factor enumeration/order differs')
    industry=factor.filter(pl.col('factor_group')=='industry')
    if abs(industry['industry_cap_share'].sum()-1)>=1e-9 or abs((industry['industry_cap_share']*industry['factor_return']).sum())>=1e-12:
        raise ValueError(f'{day}: industry constraint invariant')
    specific=frames['specific_returns']
    if (specific['raw_return']-specific['factor_predicted_return']-specific['specific_return']).abs().max()>=1e-12:
        raise ValueError(f'{day}: specific return identity invariant')
    if counts['cov_count']+counts['excluded_no_industry']+counts['excluded_invalid_mv_or_price']!=counts['sse_szse_traded_rows']:
        raise ValueError(f'{day}: exclusion partition invariant')


def _stage(root,day,frames,counts):
    reports={};readback={}
    for table,schema in SCHEMAS.items():
        path=root/'staging'/table/f'{day}.parquet'
        path.parent.mkdir(parents=True,exist_ok=True)
        arrow=frames[table].select(schema.names).to_arrow().cast(schema)
        floats=[f.name for f in schema if pa.types.is_floating(f.type)]
        pq.write_table(arrow,path,compression='zstd',compression_level=9,
            use_dictionary=[n for n in schema.names if n not in floats],
            column_encoding={n:'BYTE_STREAM_SPLIT' for n in floats})
        written=pq.ParquetFile(path).read()
        if not written.equals(arrow):
            raise ValueError(f'{day}: {table} staged content differs')
        readback[table]=pl.from_arrow(written)
        with path.open('rb') as stream:
            os.fsync(stream.fileno())
        reports[table]=dict(staged_path=str(path),final_path=str(_path(root,table,day)),
                            sha256=minute.file_sha256(path))
    _validate(readback,counts,day)
    return reports


def sync(con, *, root=None, start_date=None, end_date=None, with_hashes=False):
    """校验全部门禁后按日替换；四文件和 DuckDB 提交点之间由维护窗口隔离读者。"""
    start,end=_date_range(start_date,end_date)
    minute.assert_no_pending_repair(con)
    minute.assert_no_active_minute_run(con)
    config=_config(con)
    selected=Path(root) if root is not None else Path(config['root_path']) if config else DEFAULT_ROOT
    if any(p.is_symlink() for p in (selected.absolute(),*selected.absolute().parents)):
        raise ValueError('symlink risk root')
    selected=selected.resolve()
    if config and config['root_path']!=str(selected):
        raise ValueError('--root differs from registered risk root')
    protected=[Path('/mnt/d/quant_data_backups').resolve(),Path('data/stock_5min').resolve()]
    minute_state=minute.load_state(con)
    if minute_state:
        protected.append(Path(minute_state['cold_root']).resolve())
    five=con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema='storage' AND table_name='stock_5min_config'").fetchone()[0]
    if five:
        protected.extend(Path(r[0]).resolve() for r in con.execute('SELECT root_path FROM storage.stock_5min_config').fetchall())
    if any(selected==p or selected.is_relative_to(p) or p.is_relative_to(selected) for p in protected):
        raise ValueError('risk root overlaps protected backup/minute/5min directory')
    files,errors=_scan(selected)
    if errors:
        raise ValueError('; '.join(errors))
    sources=source_days(con);records=_records(con,config)
    eligible={d:v for d,v in sources.items() if v['rn']>=275 and v['source_fingerprint']}
    inside=lambda d: (start is None or d>=start) and (end is None or d<=end)
    targets=sorted(d for d in set(eligible)|set(records)|set(files) if inside(d))
    # 门禁先于清理或初始化：已登记日失去窗口时，即使在日期过滤外也保护旧成果。
    unavailable=[d for d in records if d not in eligible]
    if unavailable:
        raise ValueError(f'upstream unavailable for registered dates: {unavailable[:5]}')
    if not sources or not any(v['rn']>=275 for v in sources.values()):
        raise ValueError('fewer than 275 market days')
    target_end=end or max(sources)
    target_start=start or min(sources)
    all_days=list(sources)
    first_index=next((j for j,d in enumerate(all_days) if d>=target_start),len(all_days))
    warm_start=all_days[max(0,first_index-274)] if all_days else target_start
    if any(not v['upstream_ok'] for d,v in sources.items() if warm_start<=d<=target_end):
        raise ValueError('upstream daily/calendar/snapshot Coverage unavailable')
    dirty=[d for d in targets if d in eligible and (d not in records or
        records[d]['source_fingerprint']!=eligible[d]['source_fingerprint'] or
        _file_errors(files.get(d,{}),records[d],with_hashes=with_hashes))]
    # 空目录也必须登记后才能写文件，首次使用自定义根目录中断后能找到原现场。
    if config is None:
        with transaction(con):
            con.execute("""CREATE SCHEMA IF NOT EXISTS storage;
                CREATE TABLE storage.risk_model_config(singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                    root_path VARCHAR NOT NULL,layout_version VARCHAR NOT NULL,updated_at TIMESTAMPTZ NOT NULL);
                CREATE TABLE storage.risk_model_day(trade_date DATE PRIMARY KEY,source_fingerprint VARCHAR NOT NULL,
                    cov_count BIGINT NOT NULL,est_count BIGINT NOT NULL,reg_sample_count BIGINT NOT NULL,
                    specific_count BIGINT NOT NULL,exposures_sha256 VARCHAR NOT NULL,factor_returns_sha256 VARCHAR NOT NULL,
                    specific_returns_sha256 VARCHAR NOT NULL,diagnostics_sha256 VARCHAR NOT NULL,updated_at TIMESTAMPTZ NOT NULL)
            """)
            con.execute('INSERT INTO storage.risk_model_config VALUES (1,?,?,now())',[str(selected),LAYOUT_VERSION])
    if (selected/'staging').exists():
        shutil.rmtree(selected/'staging')
    removed=[]
    for day in targets:
        if day in eligible or day in records:
            continue
        # 仅清除未登记且确认不可算的合法派生残留；未知路径已在扫描处阻断。
        for table in TABLES:
            path=_path(selected,table,day)
            if path.exists():
                path.unlink()
                minute._fsync_directory(path.parent)
            if path.parent.exists():
                path.parent.rmdir()
                minute._fsync_directory(path.parent.parent)
        removed.append(day)
    if dirty:
        begin=all_days[max(0,all_days.index(min(dirty))-274)]
        loaded={d:v for d,v in sources.items() if begin<=d<=max(dirty)}
        panel=load_panel(con,begin,max(dirty))
        raw=describe(panel,loaded,first_output=min(dirty))
        del panel
        required=set(dirty)|{all_days[all_days.index(d)-1] for d in dirty}
        daily={day.isoformat():frame for (day,),frame in raw.filter(pl.col('trade_date').is_in(
            [date.fromisoformat(d) for d in required])).partition_by('trade_date',as_dict=True).items()}
        del raw
        cache={}
        for day in dirty:
            prev=all_days[all_days.index(day)-1]
            # 只保留相邻两日暴露，避免全历史暴露矩阵与原始面板同时占用内存。
            for needed in (prev,day):
                if needed not in cache:
                    cache[needed]=daily_exposures(daily[needed],needed)
            factor,specific,stats=daily_returns(cache[prev][0],daily[day],day)
            count={**cache[day][1],**stats}
            frames=dict(exposures=cache[day][0],factor_returns=factor,specific_returns=specific,
                        daily_diagnostics=pl.DataFrame([count]).select(SCHEMAS['daily_diagnostics'].names))
            reports=_stage(selected,day,frames,count)
            for table in TABLES:
                minute.install_staged_day(reports[table])
                minute._fsync_directory(selected/table)
            with transaction(con):
                con.execute('''INSERT INTO storage.risk_model_day VALUES (?::DATE,?,?,?,?,?,?,?,?,?,now())
                    ON CONFLICT(trade_date) DO UPDATE SET source_fingerprint=excluded.source_fingerprint,
                    cov_count=excluded.cov_count,est_count=excluded.est_count,reg_sample_count=excluded.reg_sample_count,
                    specific_count=excluded.specific_count,exposures_sha256=excluded.exposures_sha256,
                    factor_returns_sha256=excluded.factor_returns_sha256,specific_returns_sha256=excluded.specific_returns_sha256,
                    diagnostics_sha256=excluded.diagnostics_sha256,updated_at=now()''',
                    [day,eligible[day]['source_fingerprint'],count['cov_count'],count['est_count'],count['reg_sample_count'],count['specific_count'],
                     *[reports[t]['sha256'] for t in TABLES]])
                _ensure_views(con,selected)
            cache={day:cache[day]}
    with transaction(con):
        _ensure_views(con,selected)
    if (selected/'staging').exists():
        shutil.rmtree(selected/'staging')
    return dict(status='OK',root_path=str(selected),updated_days=dirty,removed_days=removed,
                skipped_days=[d for d in targets if d in eligible and d not in dirty])
