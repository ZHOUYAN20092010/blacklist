"""
数据层基础：连接管理 + 建表 + 首次默认字典。

沿用「屯屯鼠 / 食记」的三条约定：
- 显式 contextmanager，不用 `with sqlite3.connect(...)`（那个不会关连接）；
- 全局串行锁 + WAL，避免 "database is locked"；
- 表结构只定义在这里，加字段先改 SCHEMA 再改 repository.COLUMNS。
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from typing import Iterator

_LOCK = Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS entries (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    title         TEXT NOT NULL DEFAULT '',           -- 商品 / 店铺 / 对象名称
    brand         TEXT NOT NULL DEFAULT '',           -- 品牌（可自定义字典，也可直接输入）
    category      TEXT NOT NULL DEFAULT '',           -- 分类：食品 / 饮品 / 日用……
    reasons       TEXT NOT NULL DEFAULT '',           -- 拉黑原因，逗号分隔，支持多选与自定义
    detail        TEXT NOT NULL DEFAULT '',           -- 具体踩雷经过
    level         INTEGER NOT NULL DEFAULT 2,         -- 1=谨慎不推荐 2=踩雷别买 3=永久拉黑
    rating        INTEGER NOT NULL DEFAULT 0,         -- 踩雷指数 0-5 星，0=未评
    tags          TEXT NOT NULL DEFAULT '',           -- 自由标签，逗号分隔
    channel       TEXT NOT NULL DEFAULT '',           -- 购买 / 接触渠道
    price         TEXT NOT NULL DEFAULT '',           -- 价格文本，如 "29.9 元"
    blocked_on    TEXT NOT NULL DEFAULT '',           -- 拉黑日期 YYYY-MM-DD
    active        INTEGER NOT NULL DEFAULT 1,         -- 1=拉黑中 0=已解封
    unblocked_on  TEXT NOT NULL DEFAULT '',           -- 解封日期 YYYY-MM-DD
    unblock_note  TEXT NOT NULL DEFAULT '',           -- 解封原因
    note          TEXT NOT NULL DEFAULT '',           -- 备注
    image         TEXT NOT NULL DEFAULT '',           -- 图片：/media/xxx.jpg
    created_at    TEXT NOT NULL DEFAULT '',
    updated_at    TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_entries_updated ON entries(updated_at);
CREATE INDEX IF NOT EXISTS idx_entries_brand ON entries(brand);
CREATE INDEX IF NOT EXISTS idx_entries_active ON entries(active);
CREATE INDEX IF NOT EXISTS idx_entries_blocked ON entries(blocked_on);

-- 自定义字典：品牌 / 拉黑原因 / 分类 / 渠道
-- (kind, name) 唯一，改名时联动 entries，删除时检查引用数量。
CREATE TABLE IF NOT EXISTS options (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    kind       TEXT NOT NULL,                       -- brand | reason | category | channel
    name       TEXT NOT NULL,
    note       TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT '',
    UNIQUE(kind, name)
);
CREATE INDEX IF NOT EXISTS idx_options_kind ON options(kind);

CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL DEFAULT ''
);
"""

# 轻量迁移：只做加列，老库不用删库重建。
_MIGRATIONS: tuple[tuple[str, str, str], ...] = ()

_POST_MIGRATION_SQL = """
CREATE INDEX IF NOT EXISTS idx_entries_future ON entries(level);
"""

# 首次启动写入的示例选项。品牌留空，完全由用户自定义；
# 原因 / 分类 / 渠道给一组常见候选，可增删改。
DEFAULT_OPTIONS: dict[str, tuple[str, ...]] = {
    "reason": (
        "味道踩雷",
        "质量差",
        "价格虚高",
        "配料表不干净",
        "分量缩水",
        "服务差",
        "售后差",
        "临期 / 过期",
        "包装破损",
        "重复踩雷",
        "其他",
    ),
    "category": ("食品", "饮品", "日用", "餐饮", "服务", "其他"),
    "channel": ("超市", "便利店", "电商", "外卖", "线下门店", "其他"),
}


@contextmanager
def connect(db_path: str) -> Iterator[sqlite3.Connection]:
    """打开连接并保证关闭：正常退出 commit，异常 rollback。"""
    target = Path(db_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    with _LOCK:
        conn = sqlite3.connect(str(target), timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def init_db(db_path: str) -> None:
    """启动时建表 + 补列 + 首次默认选项。重复调用安全。"""
    with connect(db_path) as conn:
        conn.executescript(SCHEMA)
        for table, column, ddl in _MIGRATIONS:
            existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
            if column not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
        conn.executescript(_POST_MIGRATION_SQL)

        seeded = conn.execute("SELECT value FROM meta WHERE key='defaults_seeded'").fetchone()
        if not seeded:
            for kind, names in DEFAULT_OPTIONS.items():
                for name in names:
                    conn.execute(
                        "INSERT OR IGNORE INTO options(kind, name, note, created_at) VALUES (?, ?, '', '')",
                        (kind, name),
                    )
            conn.execute("INSERT INTO meta(key, value) VALUES ('defaults_seeded', '1')")
