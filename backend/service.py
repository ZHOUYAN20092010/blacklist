"""业务层：校验、清洗、统计与导入导出。"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any

import db
import repository as repo
from errors import ApiError
from config import Config

_TEXT_FIELDS: dict[str, int] = {
    "title": 120,
    "brand": 60,
    "event": 200,
    "reasons": 300,
    "blocked_on": 10,
    "unblocked_on": 10,
    "unblock_note": 500,
    "note": 1000,
}
_INT_FIELDS: dict[str, tuple[int, int]] = {
    "level": (1, 3),
    "active": (0, 1),
}
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _today() -> str:
    return date.today().isoformat()


def _clean_names(value: Any, label: str, max_len: int = 60, limit: int = 20) -> str:
    """逗号分隔或数组 → 去重后的逗号分隔文本。"""
    if isinstance(value, list):
        parts = [str(p).strip() for p in value]
    elif isinstance(value, str):
        parts = [p.strip() for p in value.replace("，", ",").split(",")]
    else:
        raise ApiError(400, f"{label}格式不正确")
    out: list[str] = []
    for part in parts:
        if not part:
            continue
        if len(part) > max_len:
            raise ApiError(400, f"{label}单项不能超过 {max_len} 个字")
        if part not in out:
            out.append(part)
    if len(out) > limit:
        raise ApiError(400, f"{label}最多 {limit} 项")
    return ",".join(out)


def _clean_rating(value: Any) -> int | float:
    """踩雷指数：0-5 星，支持 0.5 半星；整数存整数，半星存 0.5 小数。"""
    if isinstance(value, bool):
        raise ApiError(400, "rating 必须是数字")
    try:
        num = float(value)
    except (TypeError, ValueError):
        raise ApiError(400, "rating 必须是数字") from None
    if num != num or num < 0 or num > 5:
        raise ApiError(400, "rating 应在 0 到 5 之间")
    doubled = num * 2
    if abs(doubled - round(doubled)) > 1e-9:
        raise ApiError(400, "rating 只能以 0.5 为步进")
    num = round(doubled) / 2
    return int(num) if num == int(num) else num


def _clean_date(value: Any, label: str) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    if not _DATE_RE.match(text):
        raise ApiError(400, f"{label}应为 YYYY-MM-DD 格式")
    try:
        date.fromisoformat(text)
    except ValueError as exc:
        raise ApiError(400, f"{label}不是有效日期") from exc
    return text


def _clean_entry_payload(payload: Any, *, creating: bool) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ApiError(400, "请求体必须是 JSON 对象")

    data: dict[str, Any] = {}
    for field, limit in _TEXT_FIELDS.items():
        if field not in payload:
            continue
        if field == "reasons":
            data[field] = _clean_names(payload[field], "拉黑原因")
        elif field in ("blocked_on", "unblocked_on"):
            data[field] = _clean_date(payload[field], field)
        else:
            val = payload[field]
            if val is None:
                val = ""
            text = str(val).strip()
            if len(text) > limit:
                raise ApiError(400, f"{field}不能超过 {limit} 个字")
            data[field] = text

    for field, (low, high) in _INT_FIELDS.items():
        if field not in payload:
            continue
        val = payload[field]
        if isinstance(val, bool):
            val = int(val)
        if field == "active" and isinstance(val, str):
            val = 1 if val.lower() in ("1", "true", "yes", "on") else 0
        try:
            num = int(val)
        except (TypeError, ValueError) as exc:
            raise ApiError(400, f"{field}必须是整数") from exc
        if not low <= num <= high:
            raise ApiError(400, f"{field}应在 {low} 到 {high} 之间")
        data[field] = num

    if "rating" in payload:
        data["rating"] = _clean_rating(payload["rating"])

    if creating:
        if not data.get("brand") and not data.get("title"):
            raise ApiError(400, "请填写品牌或名称")
        if not data.get("title") and data.get("brand"):
            data["title"] = "所有"
        data.setdefault("level", 2)
        data.setdefault("rating", 0)
        data.setdefault("active", 1)
        data.setdefault("blocked_on", _today())
        data.setdefault("created_at", _now())
        data["updated_at"] = _now()
    else:
        if "title" in data and not data["title"] and data.get("brand"):
            data["title"] = "所有"
        data["updated_at"] = _now()
    return data


def list_entries(
    cfg: Config,
    *,
    q: str = "",
    brand: str = "",
    event: str = "",
    reason: str = "",
    active: str = "",
    level: int | None = None,
    sort: str = "",
) -> list[dict[str, Any]]:
    with db.connect(cfg.db_path) as conn:
        return repo.list_entries(
            conn, q=q, brand=brand, event=event, reason=reason,
            active=active, level=level, sort=sort,
        )


def get_entry(cfg: Config, entry_id: int) -> dict[str, Any]:
    with db.connect(cfg.db_path) as conn:
        item = repo.get_entry(conn, entry_id)
        if item is None:
            raise ApiError(404, "记录不存在")
        return item


def create_entry(cfg: Config, payload: Any) -> dict[str, Any]:
    data = _clean_entry_payload(payload, creating=True)
    with db.connect(cfg.db_path) as conn:
        # 品牌自动进品牌字典：同名（忽略大小写 / 全半角 / 首尾空白）只保留唯一一个
        if data.get("brand"):
            data["brand"] = repo.resolve_brand(conn, data["brand"], data.get("created_at", ""))
        entry_id = repo.insert_entry(conn, data)
        return repo.get_entry(conn, entry_id) or {}


def update_entry(cfg: Config, entry_id: int, payload: Any) -> dict[str, Any]:
    data = _clean_entry_payload(payload, creating=False)
    with db.connect(cfg.db_path) as conn:
        existing = repo.get_entry(conn, entry_id)
        if existing is None:
            raise ApiError(404, "记录不存在")
        brand = data.get("brand", existing["brand"])
        title = data.get("title", existing["title"])
        if not brand and not title:
            raise ApiError(400, "请填写品牌或名称")
        if brand:
            canonical = repo.resolve_brand(conn, brand, _now())
            data["brand"] = canonical
            brand = canonical
        repo.update_entry(conn, entry_id, data)
        return repo.get_entry(conn, entry_id) or {}


def delete_entry(cfg: Config, entry_id: int) -> None:
    with db.connect(cfg.db_path) as conn:
        if repo.get_entry(conn, entry_id) is None:
            raise ApiError(404, "记录不存在")
        repo.delete_entry(conn, entry_id)


def set_active(cfg: Config, entry_id: int, active: bool, note: str = "") -> dict[str, Any]:
    now = _now()
    today = _today()
    if active:
        patch = {
            "active": 1,
            "unblocked_on": "",
            "unblock_note": "",
            "updated_at": now,
        }
    else:
        patch = {
            "active": 0,
            "unblocked_on": today,
            "unblock_note": str(note or "").strip()[:500],
            "updated_at": now,
        }
    with db.connect(cfg.db_path) as conn:
        if repo.get_entry(conn, entry_id) is None:
            raise ApiError(404, "记录不存在")
        repo.update_entry(conn, entry_id, patch)
        return repo.get_entry(conn, entry_id) or {}


# ------------------------------------------------- 自定义字典


def list_options(cfg: Config) -> dict[str, list[dict[str, Any]]]:
    with db.connect(cfg.db_path) as conn:
        return repo.list_options(conn)


def _check_kind(kind: str) -> None:
    if kind not in repo.OPTION_KINDS:
        raise ApiError(400, "字典类型必须是 brand")


def list_events(cfg: Config) -> list[dict[str, Any]]:
    with db.connect(cfg.db_path) as conn:
        return repo.list_events(conn)


def list_reasons(cfg: Config) -> list[dict[str, Any]]:
    with db.connect(cfg.db_path) as conn:
        return repo.list_reasons(conn)


def _clean_option_name(name: Any) -> str:
    text = str(name or "").strip()
    if not text:
        raise ApiError(400, "名称不能为空")
    if len(text) > 60:
        raise ApiError(400, "名称不能超过 60 个字")
    return text


def create_option(cfg: Config, kind: str, payload: Any) -> dict[str, Any]:
    _check_kind(kind)
    if not isinstance(payload, dict):
        raise ApiError(400, "请求体必须是 JSON 对象")
    name = _clean_option_name(payload.get("name"))
    note = str(payload.get("note") or "").strip()[:200]
    with db.connect(cfg.db_path) as conn:
        conflict = repo.find_brand_conflict(conn, name)
        if conflict:
            raise ApiError(409, f"品牌「{conflict['name']}」已存在，名称不能重复")
        option_id = repo.insert_option(conn, kind, name, note, _now())
        return repo.get_option(conn, kind, option_id) or {}


def update_option(cfg: Config, kind: str, option_id: int, payload: Any) -> dict[str, Any]:
    _check_kind(kind)
    if not isinstance(payload, dict):
        raise ApiError(400, "请求体必须是 JSON 对象")
    name = _clean_option_name(payload.get("name"))
    note = None if "note" not in payload else str(payload.get("note") or "").strip()[:200]
    with db.connect(cfg.db_path) as conn:
        if repo.get_option(conn, kind, option_id) is None:
            raise ApiError(404, "字典项不存在")
        conflict = repo.find_brand_conflict(conn, name, exclude_id=option_id)
        if conflict:
            raise ApiError(409, f"品牌「{conflict['name']}」已存在，名称不能重复")
        repo.rename_option(conn, kind, option_id, name, note)
        return repo.get_option(conn, kind, option_id) or {}


def delete_option(cfg: Config, kind: str, option_id: int) -> None:
    _check_kind(kind)
    with db.connect(cfg.db_path) as conn:
        item = repo.get_option(conn, kind, option_id)
        if item is None:
            raise ApiError(404, "字典项不存在")
        used = repo.option_usage(conn, kind, item["name"])
        if used:
            raise ApiError(409, f"还有 {used} 条记录在用「{item['name']}」，请先修改这些记录")
        repo.delete_option(conn, kind, option_id)


# ------------------------------------------------- 品牌关联


def _clean_brand_label(value: Any, label: str) -> str:
    text = str(value or "").strip()
    if not text:
        raise ApiError(400, f"{label}不能为空")
    if len(text) > 60:
        raise ApiError(400, f"{label}不能超过 60 个字")
    return text


def _clean_relation_note(value: Any) -> str:
    text = str(value or "").strip()
    if len(text) > repo.RELATION_NOTE_MAX:
        raise ApiError(400, f"关联备注不能超过 {repo.RELATION_NOTE_MAX} 个字")
    return text


def list_brand_relations(cfg: Config, brand: str = "") -> list[dict[str, Any]]:
    with db.connect(cfg.db_path) as conn:
        return repo.list_brand_relations(conn, brand)


def create_brand_relation(cfg: Config, payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ApiError(400, "请求体必须是 JSON 对象")
    brand = _clean_brand_label(payload.get("brand"), "品牌")
    related = _clean_brand_label(payload.get("related"), "关联品牌")
    if brand == related:
        raise ApiError(400, "品牌不能关联自己")
    note = _clean_relation_note(payload.get("note"))
    now = _now()
    with db.connect(cfg.db_path) as conn:
        # 关联里的新品牌自动补进品牌字典；同名品牌统一归到字典里已有的写法
        brand = repo.resolve_brand(conn, brand, now)
        related = repo.resolve_brand(conn, related, now)
        if brand == related:
            raise ApiError(400, "品牌不能关联自己")
        if repo.find_brand_relation(conn, brand, related):
            raise ApiError(409, "这两个品牌已经有关联了")
        rel_id = repo.insert_brand_relation(conn, brand, related, note, now, now)
        return repo.get_brand_relation(conn, rel_id) or {}


def update_brand_relation(cfg: Config, relation_id: int, payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ApiError(400, "请求体必须是 JSON 对象")
    if "note" not in payload:
        raise ApiError(400, "请提供 note")
    note = _clean_relation_note(payload.get("note"))
    with db.connect(cfg.db_path) as conn:
        if repo.get_brand_relation(conn, relation_id) is None:
            raise ApiError(404, "品牌关联不存在")
        repo.update_brand_relation_note(conn, relation_id, note, _now())
        return repo.get_brand_relation(conn, relation_id) or {}


def delete_brand_relation(cfg: Config, relation_id: int) -> None:
    with db.connect(cfg.db_path) as conn:
        if repo.get_brand_relation(conn, relation_id) is None:
            raise ApiError(404, "品牌关联不存在")
        repo.delete_brand_relation(conn, relation_id)


# ------------------------------------------------- 统计


def stats(cfg: Config) -> dict[str, Any]:
    with db.connect(cfg.db_path) as conn:
        entries = repo.all_entries(conn)
        options = repo.list_options(conn)
        relation_count = len(repo.list_brand_relations(conn))

    active = [e for e in entries if e["active"]]
    reasons: dict[str, int] = {}
    brands: dict[str, int] = {}
    months: dict[str, int] = {}
    by_level = {1: 0, 2: 0, 3: 0}

    for e in entries:
        for name in _split(e["reasons"]):
            reasons[name] = reasons.get(name, 0) + 1
        brand = e.get("brand", "").strip()
        if brand:
            brands[brand] = brands.get(brand, 0) + 1
        day = e.get("blocked_on", "")
        if len(day) >= 7:
            months[day[:7]] = months.get(day[:7], 0) + 1
        level = e.get("level", 2)
        if level in by_level:
            by_level[level] += 1

    top_reasons = sorted(reasons.items(), key=lambda kv: (-kv[1], kv[0]))[:8]
    top_brands = sorted(brands.items(), key=lambda kv: (-kv[1], kv[0]))[:8]
    today = date.today()
    recent_months: list[dict[str, Any]] = []
    for offset in range(5, -1, -1):
        year = today.year
        month = today.month - offset
        while month <= 0:
            month += 12
            year -= 1
        key = f"{year:04d}-{month:02d}"
        recent_months.append({"month": key, "count": months.get(key, 0)})

    return {
        "total": len(entries),
        "active": len(active),
        "unblocked": len(entries) - len(active),
        "brand_options": len(options["brand"]),
        "brand_relations": relation_count,
        "by_level": {str(k): v for k, v in by_level.items()},
        "top_reasons": [{"name": k, "count": v} for k, v in top_reasons],
        "top_brands": [{"name": k, "count": v} for k, v in top_brands],
        "by_month": recent_months,
    }


def _split(raw: str) -> list[str]:
    return [p.strip() for p in (raw or "").replace("，", ",").split(",") if p.strip()]


# ------------------------------------------------- 导入导出 / 清空


def export_data(cfg: Config) -> dict[str, Any]:
    with db.connect(cfg.db_path) as conn:
        entries = repo.all_entries(conn)
        options = repo.list_options(conn)
        relations = repo.list_brand_relations(conn)
    groups = {
        kind: [{"name": o["name"], "note": o["note"]} for o in items]
        for kind, items in options.items()
    }
    return {
        "app": "blacklist",
        "version": 2,
        "exported_at": _now(),
        "entries": entries,
        "options": groups,
        "brand_relations": [
            {"brand_a": r["brand_a"], "brand_b": r["brand_b"], "note": r["note"]}
            for r in relations
        ],
    }


def import_data(cfg: Config, payload: Any) -> dict[str, int]:
    if not isinstance(payload, dict):
        raise ApiError(400, "导入文件必须是 JSON 对象")
    entries = payload.get("entries", [])
    if not isinstance(entries, list):
        raise ApiError(400, "entries 必须是数组")
    raw_options = payload.get("options", {})
    if not isinstance(raw_options, dict):
        raise ApiError(400, "options 必须是对象")
    raw_relations = payload.get("brand_relations", [])
    if not isinstance(raw_relations, list):
        raise ApiError(400, "brand_relations 必须是数组")
    with db.connect(cfg.db_path) as conn:
        added_options = repo.import_options(conn, raw_options)
        added_relations = repo.import_brand_relations(conn, raw_relations, _now())
        added_entries = repo.import_entries(conn, entries, overwrite=cfg.import_overwrite)
    return {
        "entries": added_entries,
        "options": added_options,
        "brand_relations": added_relations,
    }


def clear_all(cfg: Config) -> dict[str, int]:
    with db.connect(cfg.db_path) as conn:
        count = conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
        conn.execute("DELETE FROM entries")
    return {"deleted": int(count)}
