"""
HTTP 控制器：解析请求 → 调 service → 返回 JSON。

路由总表（文件底部 register）：
  GET    /health                         存活检查
  GET    /api/entries                    列表（?q=&brand=&event=&reason=&active=&level=&sort=）
  POST   /api/entries                    新建，201
  GET    /api/entries/{id}               详情
  PUT/PATCH /api/entries/{id}            部分更新
  DELETE /api/entries/{id}               删除，204
  POST   /api/entries/{id}/cover         上传图片（multipart，字段名 file）
  DELETE /api/entries/{id}/cover         删除图片，204
  POST   /api/entries/{id}/unblock       解封 {note}
  POST   /api/entries/{id}/reblock       重新拉黑
  GET    /api/events                     已有事件（去重汇总，供建议与筛选）
  GET    /api/options                    自定义字典（品牌 / 原因，带引用数）
  POST   /api/options/{kind}             新增字典项，201
  PUT/PATCH /api/options/{kind}/{id}     重命名 / 改备注（联动已有记录与品牌关联）
  DELETE /api/options/{kind}/{id}        删除（有引用时 409）
  GET    /api/brand-relations            品牌关联列表（?brand= 只看某品牌）
  POST   /api/brand-relations            新建品牌关联 {brand, related, note}，201
  PUT/PATCH /api/brand-relations/{id}    修改关联备注 {note}
  DELETE /api/brand-relations/{id}       删除品牌关联，204
  GET    /api/stats                      统计
  GET    /api/export                     导出全部数据（JSON）
  POST   /api/import                     导入数据（JSON）
  POST   /api/clear                      清空全部记录（不可撤销）

【加接口】先在 service 写业务函数，再来这里加 handler 和 register 一行。
"""

from __future__ import annotations

from typing import Any

from aiohttp import web

import service
from errors import ApiError


def _cfg(request: web.Request) -> Any:
    return request.app["cfg"]


def _int_id(request: web.Request, label: str) -> int:
    try:
        return int(request.match_info["id"])
    except (TypeError, ValueError) as exc:
        raise ApiError(400, f"{label} id 必须是整数") from exc


def _query_int(value: str, label: str) -> int | None:
    if not value.strip():
        return None
    try:
        return int(value)
    except ValueError as exc:
        raise ApiError(400, f"{label}必须是整数") from exc


async def _json_body(request: web.Request) -> Any:
    try:
        return await request.json()
    except (ValueError, web.HTTPException) as exc:
        raise ApiError(400, "请求体不是合法 JSON") from exc


async def _read_image(request: web.Request) -> tuple[str, bytes]:
    try:
        reader = await request.multipart()
    except (AssertionError, ValueError, web.HTTPException) as exc:
        raise ApiError(400, "请用 multipart/form-data 上传图片，字段名 file") from exc
    field = await reader.next()
    if field is None or field.name != "file":
        raise ApiError(400, "请选择名为 file 的图片字段")
    return field.headers.get("Content-Type", ""), await field.read(decode=False)


async def health(_: web.Request) -> web.StreamResponse:
    return web.json_response({"ok": True})


async def entry_collection(request: web.Request) -> web.StreamResponse:
    cfg = _cfg(request)
    if request.method == "POST":
        return web.json_response(service.create_entry(cfg, await _json_body(request)), status=201)
    params = request.rel_url.query
    return web.json_response(
        service.list_entries(
            cfg,
            q=params.get("q", ""),
            brand=params.get("brand", ""),
            event=params.get("event", ""),
            reason=params.get("reason", ""),
            active=params.get("active", ""),
            level=_query_int(params.get("level", ""), "等级"),
            sort=params.get("sort", ""),
        )
    )


async def entry_item(request: web.Request) -> web.StreamResponse:
    cfg = _cfg(request)
    entry_id = _int_id(request, "记录")
    if request.method == "DELETE":
        service.delete_entry(cfg, entry_id)
        return web.Response(status=204)
    if request.method in ("PUT", "PATCH"):
        return web.json_response(
            service.update_entry(cfg, entry_id, await _json_body(request))
        )
    return web.json_response(service.get_entry(cfg, entry_id))


async def upload_cover(request: web.Request) -> web.StreamResponse:
    content_type, content = await _read_image(request)
    image = service.save_cover(
        _cfg(request), _int_id(request, "记录"), content_type, content
    )
    return web.json_response({"image": image})


async def remove_cover(request: web.Request) -> web.StreamResponse:
    service.remove_cover(_cfg(request), _int_id(request, "记录"))
    return web.Response(status=204)


async def unblock_entry(request: web.Request) -> web.StreamResponse:
    body = await _json_body(request)
    note = body.get("note", "") if isinstance(body, dict) else ""
    return web.json_response(
        service.set_active(_cfg(request), _int_id(request, "记录"), False, note)
    )


async def reblock_entry(request: web.Request) -> web.StreamResponse:
    return web.json_response(
        service.set_active(_cfg(request), _int_id(request, "记录"), True)
    )


async def event_collection(request: web.Request) -> web.StreamResponse:
    return web.json_response(service.list_events(_cfg(request)))


async def option_collection(request: web.Request) -> web.StreamResponse:
    return web.json_response(service.list_options(_cfg(request)))


async def option_item(request: web.Request) -> web.StreamResponse:
    cfg = _cfg(request)
    kind = request.match_info["kind"]
    if request.method == "POST":
        return web.json_response(
            service.create_option(cfg, kind, await _json_body(request)), status=201
        )
    option_id = _int_id(request, "字典项")
    if request.method == "DELETE":
        service.delete_option(cfg, kind, option_id)
        return web.Response(status=204)
    return web.json_response(
        service.update_option(cfg, kind, option_id, await _json_body(request))
    )


async def brand_relation_collection(request: web.Request) -> web.StreamResponse:
    cfg = _cfg(request)
    if request.method == "POST":
        return web.json_response(
            service.create_brand_relation(cfg, await _json_body(request)), status=201
        )
    return web.json_response(
        service.list_brand_relations(cfg, request.rel_url.query.get("brand", ""))
    )


async def brand_relation_item(request: web.Request) -> web.StreamResponse:
    cfg = _cfg(request)
    relation_id = _int_id(request, "品牌关联")
    if request.method == "DELETE":
        service.delete_brand_relation(cfg, relation_id)
        return web.Response(status=204)
    return web.json_response(
        service.update_brand_relation(cfg, relation_id, await _json_body(request))
    )


async def get_stats(request: web.Request) -> web.StreamResponse:
    return web.json_response(service.stats(_cfg(request)))


async def export_data(request: web.Request) -> web.StreamResponse:
    return web.json_response(service.export_data(_cfg(request)))


async def import_data(request: web.Request) -> web.StreamResponse:
    return web.json_response(service.import_data(_cfg(request), await _json_body(request)))


async def clear_all(request: web.Request) -> web.StreamResponse:
    return web.json_response(service.clear_all(_cfg(request)))


def register(app: web.Application) -> None:
    app.router.add_get("/health", health)
    app.router.add_get("/api/entries", entry_collection)
    app.router.add_post("/api/entries", entry_collection)
    app.router.add_get("/api/entries/{id}", entry_item)
    app.router.add_put("/api/entries/{id}", entry_item)
    app.router.add_patch("/api/entries/{id}", entry_item)
    app.router.add_delete("/api/entries/{id}", entry_item)
    app.router.add_post("/api/entries/{id}/cover", upload_cover)
    app.router.add_delete("/api/entries/{id}/cover", remove_cover)
    app.router.add_post("/api/entries/{id}/unblock", unblock_entry)
    app.router.add_post("/api/entries/{id}/reblock", reblock_entry)
    app.router.add_get("/api/events", event_collection)
    app.router.add_get("/api/options", option_collection)
    app.router.add_post("/api/options/{kind}", option_item)
    app.router.add_put("/api/options/{kind}/{id}", option_item)
    app.router.add_patch("/api/options/{kind}/{id}", option_item)
    app.router.add_delete("/api/options/{kind}/{id}", option_item)
    app.router.add_get("/api/brand-relations", brand_relation_collection)
    app.router.add_post("/api/brand-relations", brand_relation_collection)
    app.router.add_put("/api/brand-relations/{id}", brand_relation_item)
    app.router.add_patch("/api/brand-relations/{id}", brand_relation_item)
    app.router.add_delete("/api/brand-relations/{id}", brand_relation_item)
    app.router.add_get("/api/stats", get_stats)
    app.router.add_get("/api/export", export_data)
    app.router.add_post("/api/import", import_data)
    app.router.add_post("/api/clear", clear_all)
