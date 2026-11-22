CREATE SCHEMA IF NOT EXISTS storage;

-- 唯一的分钟存储控制表；文件清单和修复日志不进入既有七张审计 Meta 表。
CREATE TABLE IF NOT EXISTS storage.stock_1min_state (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    cold_cutoff DATE NOT NULL,
    cold_root VARCHAR NOT NULL,
    layout_version VARCHAR NOT NULL CHECK (layout_version = 'CANONICAL_DAILY_V1'),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
);
