"""集合式替换合格范围，成功数据与元数据同事务提交。"""

import json

import polars as pl

from quant_data.core import deps
from quant_data.core.models import Publication
from quant_data.db import identifier, registered, relation, strings_frame, transaction


def _disposition_frame(con, run_id, passed_units):
    """把本 Run 已记录的处置复制到各成功 Unit，Publisher 不重新解释质量规则。"""
    by_unit = {unit: [] for unit in passed_units}
    rows = con.execute(
        "SELECT check_id,units,detail FROM meta.validation_check WHERE run_id=? ORDER BY check_id", [run_id]
    ).fetchall()
    for check_id, units, detail in rows:
        disposition = json.loads(detail).get("disposition")
        if disposition is None:
            continue
        # 处置必须能定位到 Unit；全局质量处置无法形成准确的版本档案。
        if units is None or not isinstance(disposition, dict):
            raise ValueError("A publication disposition must be a Unit-scoped object")
        for unit in json.loads(units):
            if unit in by_unit:
                by_unit[unit].append({**disposition, "source_check_id": check_id})
    return strings_frame(
        [(unit, json.dumps(by_unit[unit], ensure_ascii=False, allow_nan=False)) for unit in passed_units],
        ("unit_key", "dispositions"))


def publication_frames(con, run_id, passed_units):
    """为普通热发布和显式冷修复生成相同的许可与处置列式关系。"""
    accepted = pl.DataFrame({"unit_key": passed_units}, schema={"unit_key": pl.String})
    return accepted, _disposition_frame(con, run_id, passed_units)


def check_publication_scope(con, accepted_relation):
    """发布许可不得越出 Runner 已登记的 IN_SCOPE 关系。"""
    outside_scope_count = con.execute(f"""
        SELECT count(*)
        FROM {accepted_relation} AS a
        LEFT JOIN _scope_units AS s USING (unit_key)
        WHERE s.unit_key IS NULL
    """).fetchone()[0]
    if outside_scope_count:
        raise ValueError("Publication units outside resolved scope")


def write_success_metadata(con, dataset, candidate_relation, accepted_relation, disposition_relation, run_id):
    """在调用方的发布事务内写 Publication、Coverage 和成功 RunUnit。

    该函数是冷热发布共享的唯一成功元数据实现；外部文件协议不得复制这些 SQL。
    """
    candidate_key = dataset.unit_key_sql("c")
    # 业务转换：以许可 Unit 为左表统计，完整零行也生成版本；是否合法由 Validator 决定。
    publication_rows = con.execute(f"""
        INSERT INTO meta.publication (dataset, unit_key, row_count, run_id, dispositions)
        SELECT ?, a.unit_key, COALESCE(n.rows, 0), ?, d.dispositions::JSON
        FROM {accepted_relation} AS a
        JOIN {disposition_relation} AS d USING (unit_key)
        LEFT JOIN (
            SELECT ({candidate_key}) AS unit_key, count(*) AS rows
            FROM {candidate_relation} AS c
            GROUP BY 1
        ) AS n USING (unit_key)
        RETURNING unit_key, publication_id, row_count
    """, [dataset.name, run_id]).fetchall()
    # 业务关联：使用真实 RETURNING 的 Unit 和版本，不假定序号连续或结果顺序。
    publication_frame = pl.DataFrame(
        publication_rows, schema={"unit_key": pl.String, "pid": pl.Int64, "rows": pl.Int64}, orient="row")
    with registered(con, "_published_units", publication_frame) as publication_relation:
        # Coverage 与业务事实处于调用方的同一事务；失败不能清除旧成功指针。
        con.execute(f"""
            INSERT INTO meta.coverage
            SELECT ?, unit_key, 'PUBLISHED', pid, current_timestamp, NULL
            FROM {publication_relation}
            ON CONFLICT (dataset, unit_key) DO UPDATE SET
                status = excluded.status,
                publication_id = excluded.publication_id,
                updated_at = excluded.updated_at,
                note = NULL
        """, [dataset.name])
        # 成功 Unit 审计只能在实际发布事务内确认。
        con.execute(f"""
            UPDATE meta.run_unit AS u
            SET status = 'PUBLISHED',
                stage = 'publish',
                publication_id = p.pid,
                row_count = p.rows,
                error = NULL
            FROM {publication_relation} AS p
            WHERE u.run_id = ? AND u.dataset = ? AND u.unit_key = p.unit_key
        """, [run_id, dataset.name])
    return publication_rows


def publish(con, dataset, candidate, passed_units, pins, run_id):
    """按许可范围原子替换，返回已提交的 Publication，包含合法零行版本。

    调用前须在同一连接准备 _scope_units，以及已验收的 candidate 关系。
    candidate 是关系名；Publisher 信任 Validator 的发布许可，不重复验收业务质量。
    """
    if not passed_units:
        return ()
    # 业务检查：发布必须有显式 Candidate（允许零行）和不重复的 Unit 许可集合。
    if candidate is None or len(set(passed_units)) != len(passed_units):
        raise ValueError("An explicit candidate and unique publication units are required")
    accepted_frame, disposition_frame = publication_frames(con, run_id, passed_units)
    # 读取关系与物理写入关系可分离；未声明 write_table 的 Dataset 保持原行为。
    target_table = relation(getattr(dataset, "write_table", dataset.table))
    candidate_relation = relation(candidate)
    columns = ",".join(identifier(c) for c in dataset.schema.names())
    candidate_columns = ",".join("c." + identifier(c) for c in dataset.schema.names())
    candidate_key = dataset.unit_key_sql("c")
    target_key = dataset.unit_key_sql("t")
    with registered(con, "_accepted_units", accepted_frame) as accepted_relation, \
         registered(con, "_publication_dispositions", disposition_frame) as disposition_relation:
        check_publication_scope(con, accepted_relation)
        # 热表替换、依赖复核及共享成功元数据在一个 DuckDB 事务中整体提交。
        with transaction(con):
            deps.recheck(con, pins)
            con.execute(f"""
                DELETE FROM {target_table} AS t
                USING {accepted_relation} AS a
                WHERE ({target_key}) = a.unit_key
            """)
            con.execute(f"""
                INSERT INTO {target_table} ({columns})
                SELECT {candidate_columns}
                FROM {candidate_relation} AS c
                JOIN {accepted_relation} AS a ON ({candidate_key}) = a.unit_key
            """)
            publication_rows = write_success_metadata(
                con, dataset, candidate_relation, accepted_relation, disposition_relation, run_id)
    # 事务异常时不会返回成功结果；回滚允许版本序列留空隙。
    return tuple(Publication(*row) for row in publication_rows)
