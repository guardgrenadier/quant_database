"""连接、事务和短生命周期的列式关系，统一由调用方持有连接。"""

from contextlib import contextmanager
from pathlib import Path

import duckdb
import polars as pl

META_COLUMNS = {
    "run": "run_id dataset params started_at finished_at status summary error failed_stage artifact_dir artifact_status artifacts_complete export_errors reconciled_at audit_state audit_archive_path",
    "run_unit": "run_id dataset unit_key scope_decision reason status stage delivery_state request_ids check_ids publication_id row_count error",
    "run_dependency": "run_id upstream_dataset upstream_unit publication_id",
    "request_attempt": "run_id request_id attempt api_name params fields requested_at elapsed_seconds http_status provider_code returned_fields row_count has_more error evidence_path",
    "validation_check": "run_id check_id level rule stage units detail",
    "publication": "publication_id dataset unit_key row_count run_id published_at dispositions",
    "coverage": "dataset unit_key status publication_id updated_at note",
}


@contextmanager
def transaction(con):
    """事务块成功才提交，异常（包括中断）回滚并保留最初错误。"""
    # 发布方用同一事务包住数据替换与成功元数据，保证外部看不到只完成一半的发布。
    con.execute("BEGIN TRANSACTION")
    try:
        yield
        con.execute("COMMIT")
    except BaseException:
        try:
            con.execute("ROLLBACK")
        except duckdb.Error:
            pass
        raise


def identifier(name):
    """引用单个标识符；数据值另使用绑定参数。"""
    return '"' + name.replace('"', '""') + '"'


def relation(name):
    """分别引用 Schema 和表名。"""
    return ".".join(identifier(part) for part in name.split("."))


@contextmanager
def registered(con, name, frame):
    """注册 Arrow 视图供一次批量操作使用，退出后解绑；不复制业务行为 Python 对象。"""
    con.register(name, frame.to_arrow())
    try:
        yield relation(name)
    finally:
        con.unregister(name)


def strings_frame(rows, names):
    """将小规模控制记录组装为明确的字符串列；SQL 中转换 ID、计数和时间类型。"""
    return pl.DataFrame(rows, schema={name: pl.String for name in names}, orient="row")


def check_meta(con):
    """检查已有 Meta 布局并返回是否存在；供初始化与独立维护共用。"""
    # 兼容性检查先于建表：已有 Meta 的表/字段布局必须完全匹配本版，不改写旧库。
    actual_meta = {}
    for table, column in con.execute(
        "SELECT table_name,column_name FROM information_schema.columns "
        "WHERE table_schema='meta' ORDER BY table_name,ordinal_position"
    ).fetchall():
        actual_meta.setdefault(table, []).append(column)
    if actual_meta and actual_meta != {name: value.split() for name, value in META_COLUMNS.items()}:
        raise ValueError("Meta schema is incompatible with the current audit schema; use a new --db path (no automatic migration)")
    return bool(actual_meta)


def _contract_schema(con, dataset):
    """从 Arrow 空关系取得正式列顺序和 SQL 类型，不另维护类型映射。"""
    with registered(con, "_schema_check", pl.DataFrame(schema=dataset.schema)) as source:
        expected = [(r[0], r[1]) for r in con.execute(f"DESCRIBE SELECT * FROM {source}").fetchall()]
    return expected


def _check_schema(con, dataset, name, expected):
    actual = [(r[0], r[1]) for r in con.execute(f"DESCRIBE {relation(name)}").fetchall()]
    # Polars Time 只有纳秒表示；只有实际关系明确为微秒 TIME 时才接受该等价转换。
    if len(expected) == len(actual):
        expected = [(column, "TIME" if kind == "TIME_NS" and actual_kind == "TIME" else kind)
                    for (column, kind), (_, actual_kind) in zip(expected, actual)]
    # 业务检查：列顺序、名称和 SQL 类型须同时符合 Dataset；不自动迁移或强转。
    if actual != expected:
        raise ValueError(f"Existing {name} schema differs from the dataset contract; no automatic migration")


def _check_split_minute_layout(con, dataset, expected):
    """分钟逻辑关系必须是 View，物理关系必须是热表；旧原生表只能显式迁移。"""
    schema, logical_name = dataset.table.split(".")
    _, write_name = dataset.write_table.split(".")
    kinds = dict(con.execute(
        "SELECT table_name,table_type FROM information_schema.tables "
        "WHERE table_schema=? AND table_name IN (?,?)", [schema, logical_name, write_name]).fetchall())
    # CREATE VIEW IF NOT EXISTS 遇到旧原生表会静默成功，因此必须显式核对对象类型。
    if kinds.get(logical_name) != "VIEW":
        if kinds.get(logical_name) == "BASE TABLE":
            raise ValueError("Legacy native canonical.stock_1min requires explicit migration to cold/hot storage")
        raise ValueError("canonical.stock_1min must be a VIEW")
    if kinds.get(write_name) != "BASE TABLE":
        raise ValueError("canonical.stock_1min_hot must be a BASE TABLE")
    _check_schema(con, dataset, dataset.table, expected)
    _check_schema(con, dataset, dataset.write_table, expected)
    nullable = dict(con.execute(
        "SELECT table_name,is_nullable FROM information_schema.columns "
        "WHERE table_schema=? AND table_name IN (?,?) AND column_name='amount'",
        [schema, logical_name, write_name]).fetchall())
    # TRADED 的未知成交额是合法 NULL；物理表和逻辑 View 都不能重新变成必填字段。
    if nullable != {logical_name: "YES", write_name: "YES"}:
        raise ValueError("stock_1min amount must remain nullable in both logical and hot relations")


def check_split_minute_layout(con, dataset):
    """只读检查分钟逻辑 View 与热表布局，不建表也不开启写事务。"""
    expected = _contract_schema(con, dataset)
    _check_split_minute_layout(con, dataset, expected)


def initialize(con, dataset):
    """初始化新版 Meta 和业务关系；旧 Meta/旧分钟原生表明确报错，不自动迁移。"""
    check_meta(con)
    # 业务时间：审计时间展示和 SQL current_date 使用上海时区，未来日期告警也以此为基准。
    con.execute("SET TimeZone = 'Asia/Shanghai'")
    with transaction(con):
        con.execute(Path(__file__).with_name("core").joinpath("meta.sql").read_text())
        con.execute(dataset.ddl)
        expected = _contract_schema(con, dataset)
        if getattr(dataset, "write_table", dataset.table) != dataset.table:
            # 分钟存储控制表与业务 DDL 一起幂等建立；热-only 不需要状态行。
            con.execute(Path(__file__).with_name("datasets").joinpath("stock_1min_storage.sql").read_text())
            _check_split_minute_layout(con, dataset, expected)
        else:
            _check_schema(con, dataset, dataset.table, expected)
