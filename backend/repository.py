"""SQL 层：只负责读写数据库，不做业务校验。"""

from __future__ import annotations

import sqlite3
import unicodedata
from typing import Any

from errors import ApiError

ENTRY_COLUMNS = (
    "title",
    "brand",
    "event",
    "reasons",
    "level",
    "rating",
    "blocked_on",
    "active",
    "unblocked_on",
    "unblock_note",
    "note",
)

# 字典只保留品牌；拉黑原因随记录自由填写，按记录汇总成历史建议
OPTION_KINDS = ("brand",)

OPTION_COLUMN = {
    "brand": "brand",
}

# 品牌关联备注的最大长度（与 service 共用）
RELATION_NOTE_MAX = 300


def canonical_brand_pair(a: str, b: str) -> tuple[str, str]:
    """无向关联归一化：保证 brand_a <= brand_b，避免 A-B / B-A 存两份。"""
    return (a, b) if a <= b else (b, a)


def _row_to_entry(row: sqlite3.Row) -> dict[str, Any]:
    item = dict(row)
    # 布尔字段统一给前端布尔，避免各处写 === 1
    item["active"] = bool(item.get("active", 1))
    return item


def brand_key(name: str) -> str:
    """品牌名归一化键：全角/半角、大小写、首尾空白都视为同一个品牌。"""
    return unicodedata.normalize("NFKC", str(name or "").strip()).casefold()


def find_brand_conflict(
    conn: sqlite3.Connection, name: str, exclude_id: int | None = None
) -> dict[str, Any] | None:
    """按归一化键查找是否已有同名品牌（可排除指定字典项）。"""
    key = brand_key(name)
    if not key:
        return None
    for row in conn.execute("SELECT id, name FROM options WHERE kind = 'brand' ORDER BY id"):
        if exclude_id is not None and row["id"] == exclude_id:
            continue
        if brand_key(row["name"]) == key:
            return dict(row)
    return None


def resolve_brand(conn: sqlite3.Connection, name: str, created_at: str = "") -> str:
    """把记录里的品牌归一到字典：已有同名品牌就用字典里的写法，没有才新增，保证品牌唯一。"""
    text = str(name or "").strip()
    if not text:
        return ""
    existing = find_brand_conflict(conn, text)
    if existing:
        return existing["name"]
    ensure_option(conn, "brand", text, created_at)
    return text


def _split_names(raw: str) -> list[str]:
    return [p.strip() for p in (raw or "").replace("，", ",").split(",") if p.strip()]


def _has_name(raw: str, name: str) -> bool:
    return name in _split_names(raw)


def _usage_sql(kind: str) -> str:
    """统计某个字典项被多少条拉黑记录引用。"""
    column = OPTION_COLUMN[kind]
    return f"SELECT COUNT(*) FROM entries WHERE {column} = ?"


def option_usage(conn: sqlite3.Connection, kind: str, name: str) -> int:
    return int(conn.execute(_usage_sql(kind), (name,)).fetchone()[0])


def list_entries(
    conn: sqlite3.Connection,
    *,
    q: str = "",
    brand: str = "",
    event: str = "",
    reason: str = "",
    active: str = "",
    level: int | None = None,
    sort: str = "",
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []

    if q.strip():
        like = f"%{q.strip()}%"
        clauses.append(
            "(title LIKE ? OR brand LIKE ? OR event LIKE ? OR reasons LIKE ? OR note LIKE ?)"
        )
        params.extend([like] * 5)
    if brand.strip():
        clauses.append("brand = ?")
        params.append(brand.strip())
    if event.strip():
        clauses.append("event = ?")
        params.append(event.strip())
    if reason.strip():
        clauses.append("(',' || reasons || ',') LIKE ('%,' || ? || ',%')")
        params.append(reason.strip())
    if active in ("1", "true", "yes"):
        clauses.append("active = 1")
    elif active in ("0", "false", "no"):
        clauses.append("active = 0")
    if level is not None:
        clauses.append("level = ?")
        params.append(level)

    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    order = {
        "oldest": " ORDER BY blocked_on ASC, id ASC",
        "level": " ORDER BY level DESC, updated_at DESC, id DESC",
        "brand": " ORDER BY brand ASC, updated_at DESC, id DESC",
    }.get(sort, " ORDER BY updated_at DESC, id DESC")

    rows = conn.execute(f"SELECT * FROM entries{where}{order}", params).fetchall()
    return [_row_to_entry(row) for row in rows]


def get_entry(conn: sqlite3.Connection, entry_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM entries WHERE id = ?", (entry_id,)).fetchone()
    return _row_to_entry(row) if row else None


_INSERT_DEFAULTS: dict[str, Any] = {
    "level": 2,
    "rating": 0,
    "active": 1,
}


def insert_entry(conn: sqlite3.Connection, data: dict[str, Any]) -> int:
    cols = ", ".join(ENTRY_COLUMNS)
    marks = ", ".join("?" for _ in ENTRY_COLUMNS)
    values = [
        data.get(col) if data.get(col) is not None else _INSERT_DEFAULTS.get(col, "")
        for col in ENTRY_COLUMNS
    ]
    cur = conn.execute(f"INSERT INTO entries({cols}) VALUES ({marks})", values)
    return int(cur.lastrowid)


def update_entry(conn: sqlite3.Connection, entry_id: int, patch: dict[str, Any]) -> None:
    cols = [col for col in ENTRY_COLUMNS if col in patch]
    if not cols:
        return
    assigns = ", ".join(f"{col} = ?" for col in cols)
    conn.execute(
        f"UPDATE entries SET {assigns} WHERE id = ?",
        [patch[col] for col in cols] + [entry_id],
    )


def delete_entry(conn: sqlite3.Connection, entry_id: int) -> None:
    conn.execute("DELETE FROM entries WHERE id = ?", (entry_id,))


def list_events(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """从已有记录里汇总去重的事件（名称 + 使用次数），供输入建议与筛选使用。"""
    rows = conn.execute(
        "SELECT event AS name, COUNT(*) AS count FROM entries "
        "WHERE TRIM(event) <> '' GROUP BY event ORDER BY count DESC, event ASC"
    ).fetchall()
    return [dict(row) for row in rows]


def list_reasons(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """从已有记录的 reasons 列汇总去重的原因（名称 + 使用次数），供输入建议与筛选使用。"""
    counts: dict[str, int] = {}
    for row in conn.execute("SELECT reasons FROM entries WHERE TRIM(reasons) <> ''"):
        for name in _split_names(row["reasons"]):
            counts[name] = counts.get(name, 0) + 1
    items = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [{"name": name, "count": count} for name, count in items]


def list_options(conn: sqlite3.Connection) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {kind: [] for kind in OPTION_KINDS}
    rows = conn.execute(
        "SELECT id, kind, name, note, created_at FROM options ORDER BY kind, id"
    ).fetchall()
    for row in rows:
        kind = row["kind"]
        if kind not in result:
            continue
        item = dict(row)
        item["count"] = option_usage(conn, kind, item["name"])
        result[kind].append(item)
    return result


def get_option(conn: sqlite3.Connection, kind: str, option_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT id, kind, name, note, created_at FROM options WHERE kind = ? AND id = ?",
        (kind, option_id),
    ).fetchone()
    return dict(row) if row else None


def insert_option(conn: sqlite3.Connection, kind: str, name: str, note: str = "", created_at: str = "") -> int:
    cur = conn.execute(
        "INSERT INTO options(kind, name, note, created_at) VALUES (?, ?, ?, ?)",
        (kind, name, note, created_at),
    )
    return int(cur.lastrowid)


def ensure_option(conn: sqlite3.Connection, kind: str, name: str, created_at: str = "") -> bool:
    """选项不存在时补一条（用于品牌关联自动把新品牌纳入字典）。"""
    cur = conn.execute(
        "INSERT OR IGNORE INTO options(kind, name, note, created_at) VALUES (?, ?, '', ?)",
        (kind, name, created_at),
    )
    return cur.rowcount > 0


def rename_option(
    conn: sqlite3.Connection, kind: str, option_id: int, name: str, note: str | None
) -> None:
    old = get_option(conn, kind, option_id)
    if old is None:
        raise ApiError(404, "字典项不存在")
    old_name = old["name"]
    new_note = old["note"] if note is None else note
    conn.execute(
        "UPDATE options SET name = ?, note = ? WHERE id = ?",
        (name, new_note, option_id),
    )
    if old_name == name:
        return

    # 联动已引用记录：单值列等号替换
    column = OPTION_COLUMN[kind]
    conn.execute(
        f"UPDATE entries SET {column} = ? WHERE {column} = ?", (name, old_name)
    )
    if kind == "brand":
        _rename_brand_relations(conn, old_name, name)


def _merge_relation_notes(*notes: str) -> str:
    parts: list[str] = []
    for raw in notes:
        text = (raw or "").strip()
        if text and text not in parts:
            parts.append(text)
    return "；".join(parts)[:RELATION_NOTE_MAX]


def _rename_brand_relations(conn: sqlite3.Connection, old_name: str, new_name: str) -> None:
    """品牌改名时同步关联；若改名后与已有配对撞车，合并备注并去重。"""
    rows = conn.execute(
        "SELECT id, brand_a, brand_b, note FROM brand_relations "
        "WHERE brand_a = ? OR brand_b = ?",
        (old_name, old_name),
    ).fetchall()
    for row in rows:
        a = new_name if row["brand_a"] == old_name else row["brand_a"]
        b = new_name if row["brand_b"] == old_name else row["brand_b"]
        if a == b:
            # 例如把 A 改名成 B，原有的 A-B 关联就成了自己关联自己，直接删掉
            conn.execute("DELETE FROM brand_relations WHERE id = ?", (row["id"],))
            continue
        a, b = canonical_brand_pair(a, b)
        conflict = conn.execute(
            "SELECT id, note FROM brand_relations WHERE brand_a = ? AND brand_b = ? AND id != ?",
            (a, b, row["id"]),
        ).fetchone()
        if conflict:
            merged = _merge_relation_notes(conflict["note"], row["note"])
            conn.execute(
                "UPDATE brand_relations SET note = ? WHERE id = ?",
                (merged, conflict["id"]),
            )
            conn.execute("DELETE FROM brand_relations WHERE id = ?", (row["id"],))
        else:
            conn.execute(
                "UPDATE brand_relations SET brand_a = ?, brand_b = ? WHERE id = ?",
                (a, b, row["id"]),
            )


def delete_option(conn: sqlite3.Connection, kind: str, option_id: int) -> None:
    old = get_option(conn, kind, option_id)
    if kind == "brand" and old:
        # 品牌被删掉后，跟它相关的关联也没有意义了，一并清理
        conn.execute(
            "DELETE FROM brand_relations WHERE brand_a = ? OR brand_b = ?",
            (old["name"], old["name"]),
        )
    conn.execute("DELETE FROM options WHERE kind = ? AND id = ?", (kind, option_id))


# ------------------------------------------------- 品牌关联


def list_brand_relations(conn: sqlite3.Connection, brand: str = "") -> list[dict[str, Any]]:
    target = brand.strip()
    if target:
        rows = conn.execute(
            "SELECT * FROM brand_relations WHERE brand_a = ? OR brand_b = ? "
            "ORDER BY updated_at DESC, id DESC",
            (target, target),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM brand_relations ORDER BY updated_at DESC, id DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def get_brand_relation(conn: sqlite3.Connection, relation_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM brand_relations WHERE id = ?", (relation_id,)
    ).fetchone()
    return dict(row) if row else None


def find_brand_relation(
    conn: sqlite3.Connection, brand_a: str, brand_b: str
) -> dict[str, Any] | None:
    a, b = canonical_brand_pair(brand_a, brand_b)
    row = conn.execute(
        "SELECT * FROM brand_relations WHERE brand_a = ? AND brand_b = ?", (a, b)
    ).fetchone()
    return dict(row) if row else None


def insert_brand_relation(
    conn: sqlite3.Connection,
    brand_a: str,
    brand_b: str,
    note: str = "",
    created_at: str = "",
    updated_at: str = "",
) -> int:
    a, b = canonical_brand_pair(brand_a, brand_b)
    cur = conn.execute(
        "INSERT INTO brand_relations(brand_a, brand_b, note, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (a, b, note, created_at, updated_at or created_at),
    )
    return int(cur.lastrowid)


def update_brand_relation_note(
    conn: sqlite3.Connection, relation_id: int, note: str, updated_at: str
) -> None:
    conn.execute(
        "UPDATE brand_relations SET note = ?, updated_at = ? WHERE id = ?",
        (note, updated_at, relation_id),
    )


def delete_brand_relation(conn: sqlite3.Connection, relation_id: int) -> None:
    conn.execute("DELETE FROM brand_relations WHERE id = ?", (relation_id,))


def all_entries(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM entries ORDER BY id").fetchall()
    return [_row_to_entry(row) for row in rows]


def all_options(conn: sqlite3.Connection) -> dict[str, list[dict[str, Any]]]:
    return list_options(conn)


def import_options(conn: sqlite3.Connection, groups: dict[str, Any]) -> int:
    count = 0
    for kind, items in groups.items():
        if kind not in OPTION_KINDS or not isinstance(items, list):
            continue
        for item in items:
            name = str(item.get("name", "")).strip() if isinstance(item, dict) else str(item).strip()
            if not name or len(name) > 60:
                continue
            if kind == "brand" and find_brand_conflict(conn, name):
                # 导入时按归一化名称去重，只保留唯一品牌
                continue
            note = str(item.get("note", "")).strip() if isinstance(item, dict) else ""
            cur = conn.execute(
                "INSERT OR IGNORE INTO options(kind, name, note, created_at) VALUES (?, ?, ?, '')",
                (kind, name, note[:200]),
            )
            count += cur.rowcount
    return count


def import_brand_relations(
    conn: sqlite3.Connection, items: list[Any], created_at: str = ""
) -> int:
    """导入品牌关联；重复配对跳过，缺失的品牌自动补进字典。"""
    count = 0
    for item in items:
        if not isinstance(item, dict):
            continue
        a = str(item.get("brand_a") or item.get("brand") or "").strip()[:60]
        b = str(item.get("brand_b") or item.get("related") or "").strip()[:60]
        if not a or not b or a == b:
            continue
        note = str(item.get("note", "") or "").strip()[:RELATION_NOTE_MAX]
        a = resolve_brand(conn, a, created_at)
        b = resolve_brand(conn, b, created_at)
        if a == b:
            continue
        ca, cb = canonical_brand_pair(a, b)
        cur = conn.execute(
            "INSERT OR IGNORE INTO brand_relations"
            "(brand_a, brand_b, note, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (ca, cb, note, created_at, created_at),
        )
        count += cur.rowcount
    return count


def import_entries(conn: sqlite3.Connection, items: list[dict[str, Any]], overwrite: bool = False) -> int:
    count = 0
    for item in items:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title", "")).strip()
        brand = str(item.get("brand", "")).strip()
        if not title and not brand:
            continue
        if brand:
            brand = resolve_brand(conn, brand)
        existing = conn.execute(
            "SELECT id FROM entries WHERE title = ? AND brand = ? AND blocked_on = ?",
            (title, brand, str(item.get("blocked_on", "")).strip()),
        ).fetchone()
        if existing:
            if not overwrite:
                continue
            data = {col: item.get(col, "") for col in ENTRY_COLUMNS}
            _normalize_types(data)
            update_entry(conn, int(existing["id"]), data)
        else:
            data = {col: item.get(col, "") for col in ENTRY_COLUMNS}
            _normalize_types(data)
            insert_entry(conn, data)
        count += 1
    return count


def _normalize_types(data: dict[str, Any]) -> None:
    for col in ("level", "active"):
        val = data.get(col)
        try:
            data[col] = int(val)
        except (TypeError, ValueError):
            data[col] = 2 if col == "level" else 1
    # 踩雷指数支持 0.5 半星：取 0-5 范围，按 0.5 步进
    try:
        rating = float(data.get("rating", 0))
    except (TypeError, ValueError):
        rating = 0.0
    if rating != rating:
        rating = 0.0
    rating = max(0.0, min(5.0, round(rating * 2) / 2))
    data["rating"] = int(rating) if rating == int(rating) else rating
