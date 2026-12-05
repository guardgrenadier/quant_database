"""已发布事实的日期身份；不依赖 Serving 物化表或快照 Publication 空刷。"""

from pathlib import Path

SQL = Path(__file__).with_suffix('.sql').read_text()


def source_days(con):
    """保留预热日期及缺失状态，避免缺 Coverage 后静默收缩交易日序列。"""
    return {row[0].isoformat(): dict(zip(('rn', 'cal_idx', 'upstream_ok', 'source_fingerprint'), row[1:]))
            for row in con.execute(SQL).fetchall()}
