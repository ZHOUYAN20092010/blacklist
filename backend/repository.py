"""SQL 层：只负责读写数据库，不做业务校验。"""

from __future__ import annotations

import sqlite3
from typing import Any

from errors import ApiError

ENTRY_COLUMNS = (
    "title",
    "brand",
    "category",
    "reasons",
    "detail",
    "level",
    "rating",
    "tags",
    "channel",
    "price",
    "blocked_on",
    "active",
    "unblocked_on",
    "unblock_note",
    "note",
    "image",
)

OPTION_KINDS = ("brand", "reason", "category", "channel")

# 字典类型 → entries 里对应的列（reason 是逗号分隔的多选列）
OPTION_COLUMN = {
    "brand": "brand",
    "reason": "reasons",
    "category": "category",
    "channel": "channel",
}


def _row_to_entry(row: sqlite3.Row) -> dict[str, Any]:
    item = dict(row)
    # 布尔字段统一给前端布尔，避免各处写 === 1
    item["active"] = bool(item.get("active", 1))
    return item


def _split_names(raw: str) -> list[str]:
    return [p.strip() for p in (raw or "").replace("，", ",").split(",") if p.strip()]


def _has_name(raw: str, name: str) -> bool:
    return name in _split_names(raw)


def _usage_sql(kind: str) -> str:
    """统计某个字典项被多少条拉黑记录引用。"""
    column = OPTION_COLUMN[kind]
    if kind == "reason":
        # 逗号包裹，精确匹配单个原因，避免子串误伤
        return f"SELECT COUNT(*) FROM entries WHERE (',' || {column} || ',') LIKE ('%,' || ? || ',%')"
    return f"SELECT COUNT(*) FROM entries WHERE {column} = ?"


def option_usage(conn: sqlite3.Connection, kind: str, name: str) -> int:
    return int(conn.execute(_usage_sql(kind), (name,)).fetchone()[0])


def list_entries(
    conn: sqlite3.Connection,
    *,
    q: str = "",
    brand: str = "",
    category: str = "",
    reason: str = "",
    active: str = "",
    level: int | None = None,
    tag: str = "",
    sort: str = "",
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []

    if q.strip():
        like = f"%{q.strip()}%"
        clauses.append(
            "(title LIKE ? OR brand LIKE ? OR category LIKE ? OR reasons LIKE ? "
            "OR detail LIKE ? OR tags LIKE ? OR note LIKE ? OR channel LIKE ?)"
        )
        params.extend([like] * 8)
    if brand.strip():
        clauses.append("brand = ?")
        params.append(brand.strip())
    if category.strip():
        clauses.append("category = ?")
        params.append(category.strip())
    if reason.strip():
        clauses.append("(',' || reasons || ',') LIKE ('%,' || ? || ',%')")
        params.append(reason.strip())
    if tag.strip():
        clauses.append("(',' || tags || ',') LIKE ('%,' || ? || ',%')")
        params.append(tag.strip())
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


def set_entry_image(conn: sqlite3.Connection, entry_id: int, image: str) -> None:
    conn.execute("UPDATE entries SET image = ? WHERE id = ?", (image, entry_id))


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

    # 联动已引用记录：单值列直接等号替换，多值列逐项替换
    column = OPTION_COLUMN[kind]
    rows = conn.execute(
        f"SELECT id, {column} AS val FROM entries WHERE {column} LIKE ?",
        (f"%{old_name}%",),
    ).fetchall()
    for row in rows:
        val = row["val"] or ""
        if kind == "reason":
            names = [_name if _name != old_name else name for _name in _split_names(val)]
            # 去重并保持顺序
            seen: set[str] = set()
            unique = [n for n in names if not (n in seen or seen.add(n))]
            new_val = ",".join(unique)
        else:
            new_val = name if val == old_name else val
        conn.execute(f"UPDATE entries SET {column} = ? WHERE id = ?", (new_val, row["id"]))


def delete_option(conn: sqlite3.Connection, kind: str, option_id: int) -> None:
    conn.execute("DELETE FROM options WHERE kind = ? AND id = ?", (kind, option_id))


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
            note = str(item.get("note", "")).strip() if isinstance(item, dict) else ""
            cur = conn.execute(
                "INSERT OR IGNORE INTO options(kind, name, note, created_at) VALUES (?, ?, ?, '')",
                (kind, name, note[:200]),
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
    for col in ("level", "rating", "active"):
        val = data.get(col)
        try:
            data[col] = int(val)
        except (TypeError, ValueError):
            data[col] = 2 if col == "level" else (1 if col == "active" else 0)
