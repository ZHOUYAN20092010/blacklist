"""
数据层基础：连接管理 + 建表 + 首次默认字典。

沿用「屯屯鼠 / 食记」的三条约定：
- 显式 contextmanager，不用 `with sqlite3.connect(...)`（那个不会关连接）；
- 全局串行锁 + WAL，避免 "database is locked"；
- 表结构只定义在这里，加字段先改 SCHEMA 再改 repository.COLUMNS。
"""

from __future__ import annotations

import sqlite3
import unicodedata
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
    event         TEXT NOT NULL DEFAULT '',           -- 拉黑事件：发生了什么、为什么拉黑
    reasons       TEXT NOT NULL DEFAULT '',           -- 拉黑原因，逗号分隔，支持多选与自定义
    level         INTEGER NOT NULL DEFAULT 2,         -- 1=谨慎不推荐 2=踩雷别买 3=永久拉黑
    rating        NUMERIC NOT NULL DEFAULT 0,         -- 踩雷指数 0-5 星（支持 0.5 半星），0=未评
    blocked_on    TEXT NOT NULL DEFAULT '',           -- 拉黑日期 YYYY-MM-DD
    active        INTEGER NOT NULL DEFAULT 1,         -- 1=拉黑中 0=已解封
    unblocked_on  TEXT NOT NULL DEFAULT '',           -- 解封日期 YYYY-MM-DD
    unblock_note  TEXT NOT NULL DEFAULT '',           -- 解封原因
    note          TEXT NOT NULL DEFAULT '',           -- 备注
    created_at    TEXT NOT NULL DEFAULT '',
    updated_at    TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_entries_updated ON entries(updated_at);
CREATE INDEX IF NOT EXISTS idx_entries_brand ON entries(brand);
CREATE INDEX IF NOT EXISTS idx_entries_active ON entries(active);
CREATE INDEX IF NOT EXISTS idx_entries_blocked ON entries(blocked_on);

-- 自定义字典：只保留品牌（事件、拉黑原因随每条记录自由填写，不做成字典）
-- (kind, name) 唯一，改名时联动 entries，删除时检查引用数量。
CREATE TABLE IF NOT EXISTS options (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    kind       TEXT NOT NULL,                       -- brand
    name       TEXT NOT NULL,
    note       TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT '',
    UNIQUE(kind, name)
);
CREATE INDEX IF NOT EXISTS idx_options_kind ON options(kind);

-- 品牌关联：两个品牌之间的无向关联 + 自定义备注。
-- 为避免 A-B 与 B-A 重复，写入时按字典序归一化为 brand_a <= brand_b。
CREATE TABLE IF NOT EXISTS brand_relations (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    brand_a    TEXT NOT NULL,
    brand_b    TEXT NOT NULL,
    note       TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT '',
    UNIQUE(brand_a, brand_b)
);
CREATE INDEX IF NOT EXISTS idx_brand_relations_a ON brand_relations(brand_a);
CREATE INDEX IF NOT EXISTS idx_brand_relations_b ON brand_relations(brand_b);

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

# 0.1.2 精简字段：这些旧列不再使用。升级时先把非空内容并入备注，再删列，避免丢失已填数据。
_LEGACY_ENTRY_FIELDS = {
    "detail": "经过",
    "tags": "标签",
    "channel": "渠道",
    "price": "价格",
}


def _drop_legacy_entry_columns(conn: sqlite3.Connection) -> None:
    existing = {row["name"] for row in conn.execute("PRAGMA table_info(entries)")}
    legacy = [col for col in _LEGACY_ENTRY_FIELDS if col in existing]
    if not legacy:
        return
    rows = conn.execute(
        "SELECT id, note, " + ", ".join(legacy) + " FROM entries"
    ).fetchall()
    for row in rows:
        merged = str(row["note"] or "")
        for col in legacy:
            if len(merged) >= 1000:
                break
            val = str(row[col] or "").strip().replace("\r\n", "\n")
            if val:
                addition = f"{_LEGACY_ENTRY_FIELDS[col]}：{val}"
                merged = (merged + ("\n" if merged else "") + addition)[:1000]
        if merged != (row["note"] or ""):
            conn.execute("UPDATE entries SET note = ? WHERE id = ?", (merged, row["id"]))
    for col in legacy:
        conn.execute(f"ALTER TABLE entries DROP COLUMN {col}")
    conn.execute("DELETE FROM options WHERE kind = 'channel'")


def _migrate_category_to_event(conn: sqlite3.Connection) -> None:
    """0.1.3 把「分类」列改名为「事件」，保留已填内容；分类字典不再需要。"""
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(entries)")}
    if "category" in cols and "event" not in cols:
        conn.execute("ALTER TABLE entries RENAME COLUMN category TO event")
    conn.execute("DELETE FROM options WHERE kind = 'category'")


def _drop_image_column(conn: sqlite3.Connection) -> None:
    """0.1.5 起记录不再带图片属性，老库直接删掉 image 列。"""
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(entries)")}
    if "image" in cols:
        conn.execute("ALTER TABLE entries DROP COLUMN image")


def _drop_reason_dictionary(conn: sqlite3.Connection) -> None:
    """1.1.0 起拉黑原因不再做成字典：老库里的原因字典项清掉，原因只存在每条记录里（历史原因按记录汇总）。"""
    conn.execute("DELETE FROM options WHERE kind = 'reason'")


def _brand_key(name: str) -> str:
    return unicodedata.normalize("NFKC", str(name or "").strip()).casefold()


def _normalize_brands(conn: sqlite3.Connection) -> None:
    """品牌必须是唯一的：合并历史大小写/全半角重复的品牌，并把记录里用到但字典缺失的品牌补进字典。"""
    rows = conn.execute(
        "SELECT id, name FROM options WHERE kind = 'brand' ORDER BY id"
    ).fetchall()
    key_to_name: dict[str, str] = {}
    for row in rows:
        name = str(row["name"] or "").strip()
        key = _brand_key(name)
        if not key:
            continue
        canonical = key_to_name.get(key)
        if canonical is None:
            key_to_name[key] = name
            continue
        # 重复品牌：记录、关联都归到最早的那个品牌，再删掉重复字典项
        conn.execute("UPDATE entries SET brand = ? WHERE brand = ?", (canonical, row["name"]))
        rels = conn.execute(
            "SELECT id, brand_a, brand_b, note FROM brand_relations "
            "WHERE brand_a = ? OR brand_b = ?",
            (row["name"], row["name"]),
        ).fetchall()
        for rel in rels:
            a = canonical if rel["brand_a"] == row["name"] else rel["brand_a"]
            b = canonical if rel["brand_b"] == row["name"] else rel["brand_b"]
            if a == b:
                conn.execute("DELETE FROM brand_relations WHERE id = ?", (rel["id"],))
                continue
            if a > b:
                a, b = b, a
            conflict = conn.execute(
                "SELECT id FROM brand_relations WHERE brand_a = ? AND brand_b = ? AND id != ?",
                (a, b, rel["id"]),
            ).fetchone()
            if conflict:
                conn.execute("DELETE FROM brand_relations WHERE id = ?", (rel["id"],))
            else:
                conn.execute(
                    "UPDATE brand_relations SET brand_a = ?, brand_b = ? WHERE id = ?",
                    (a, b, rel["id"]),
                )
        conn.execute("DELETE FROM options WHERE id = ?", (row["id"],))

    if not key_to_name:
        conn.execute(
            "INSERT OR IGNORE INTO options(kind, name, note, created_at) "
            "SELECT DISTINCT 'brand', TRIM(brand), '', '' FROM entries "
            "WHERE TRIM(brand) <> ''"
        )
        return

    # 记录里使用但字典里缺失的品牌补进字典（按首次出现顺序去重）
    seen = dict(key_to_name)
    for row in conn.execute(
        "SELECT brand FROM entries WHERE TRIM(brand) <> '' ORDER BY id"
    ).fetchall():
        name = str(row["brand"] or "").strip()
        key = _brand_key(name)
        if not key or key in seen:
            continue
        seen[key] = name
        conn.execute(
            "INSERT OR IGNORE INTO options(kind, name, note, created_at) VALUES ('brand', ?, '', '')",
            (name,),
        )


# 首次启动不预置任何示例选项：品牌、拉黑原因都由用户自己输入，字典只保留品牌。
DEFAULT_OPTIONS: dict[str, tuple[str, ...]] = {}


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
        _drop_legacy_entry_columns(conn)
        _migrate_category_to_event(conn)
        _drop_image_column(conn)
        _drop_reason_dictionary(conn)
        _normalize_brands(conn)

        seeded = conn.execute("SELECT value FROM meta WHERE key='defaults_seeded'").fetchone()
        if not seeded:
            for kind, names in DEFAULT_OPTIONS.items():
                for name in names:
                    conn.execute(
                        "INSERT OR IGNORE INTO options(kind, name, note, created_at) VALUES (?, ?, '', '')",
                        (kind, name),
                    )
            conn.execute("INSERT INTO meta(key, value) VALUES ('defaults_seeded', '1')")
