"""后端接口集成测试（用 aiohttp TestClient，不依赖 pytest）。

运行：python scripts/test_api.py
"""

from __future__ import annotations

import asyncio
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

import app as app_module  # noqa: E402
import config  # noqa: E402


async def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        cfg = config.Config(
            port=0,
            db_path=str(Path(tmp) / "test.db"),
            static_dir=str(ROOT / "frontend" / "dist"),
            media_dir=str(Path(tmp) / "media"),
            cors_origins=(),
            frame_ancestors=("*",),
            import_overwrite=False,
        )
        application = app_module.create_app(cfg)
        async with TestClient(TestServer(application)) as client:
            # 1. 默认字典
            res = await client.get("/api/options")
            assert res.status == 200
            options = await res.json()
            assert "味道踩雷" in [o["name"] for o in options["reason"]]
            assert options["brand"] == []

            # 2. 自定义品牌 + 原因
            res = await client.post("/api/options/brand", json={"name": "某奶制品"})
            assert res.status == 201
            brand_id = (await res.json())["id"]
            res = await client.post("/api/options/reason", json={"name": "喝完拉肚子"})
            assert res.status == 201
            reason_id = (await res.json())["id"]

            # 3. 新建记录
            res = await client.post(
                "/api/entries",
                json={
                    "title": "草莓酸奶",
                    "brand": "某奶制品",
                    "category": "饮品",
                    "reasons": ["喝完拉肚子", "价格虚高"],
                    "detail": "喝完半小时就不舒服",
                    "level": 3,
                    "rating": 5,
                    "blocked_on": "2026-12-20",
                    "tags": "乳制品, 踩雷",
                },
            )
            assert res.status == 201, await res.text()
            entry = await res.json()
            eid = entry["id"]
            assert entry["active"] is True
            assert set(entry["reasons"].split(",")) == {"喝完拉肚子", "价格虚高"}

            # 4. 筛选：精确匹配原因，不会子串误伤
            res = await client.get("/api/entries?reason=" + "喝完拉肚子")
            assert len(await res.json()) == 1
            res = await client.get("/api/entries?q=酸奶&brand=某奶制品&level=3")
            assert len(await res.json()) == 1
            res = await client.get("/api/entries?reason=拉肚子")
            assert len(await res.json()) == 0

            # 5. 字典引用保护 + 改名联动
            res = await client.delete(f"/api/options/reason/{reason_id}")
            assert res.status == 409
            res = await client.patch(
                f"/api/options/reason/{reason_id}", json={"name": "肠胃不适"}
            )
            assert res.status == 200
            res = await client.get(f"/api/entries/{eid}")
            assert "肠胃不适" in (await res.json())["reasons"]

            # 6. 更新 / 解封 / 重新拉黑
            res = await client.patch(f"/api/entries/{eid}", json={"note": "已退货"})
            assert res.status == 200
            assert (await res.json())["note"] == "已退货"
            res = await client.post(f"/api/entries/{eid}/unblock", json={"note": "换了批次"})
            unblocked = await res.json()
            assert unblocked["active"] is False and unblocked["unblock_note"] == "换了批次"
            res = await client.get("/api/entries?active=0")
            assert len(await res.json()) == 1
            res = await client.post(f"/api/entries/{eid}/reblock")
            assert (await res.json())["active"] is True

            # 7. 封面上传与删除
            from aiohttp import FormData

            bad = FormData()
            bad.add_field("wrong", b"x")
            res = await client.post(f"/api/entries/{eid}/cover", data=bad)
            assert res.status == 400

            form = FormData()
            form.add_field("file", b"\x89PNG\r\n\x1a\nfake", content_type="image/png")
            res = await client.post(f"/api/entries/{eid}/cover", data=form)
            assert res.status == 200, await res.text()
            image = (await res.json())["image"]
            assert image.startswith("/media/")
            res = await client.get(image)
            assert res.status == 200
            res = await client.delete(f"/api/entries/{eid}/cover")
            assert res.status == 204

            # 8. 统计 / 导出 / 导入（不覆盖模式）
            res = await client.get("/api/stats")
            st = await res.json()
            assert st["total"] == 1 and st["active"] == 1
            assert "肠胃不适" in [r["name"] for r in st["top_reasons"]]
            res = await client.get("/api/export")
            dump = await res.json()
            assert len(dump["entries"]) == 1 and len(dump["options"]["brand"]) == 1
            res = await client.post("/api/import", json=dump)
            assert (await res.json())["entries"] == 0  # 已存在，默认不重复导入

            # 9. ingress 前缀下 API 与首页都能访问
            res = await client.get(
                "/api/hassio_ingress/tok123/api/entries",
                headers={"X-Ingress-Path": "/api/hassio_ingress/tok123"},
            )
            assert res.status == 200, await res.text()
            res = await client.get(
                "/api/hassio_ingress/tok123/",
                headers={"X-Ingress-Path": "/api/hassio_ingress/tok123"},
            )
            assert res.status in (200, 404)  # 前端未构建时是 404，构建后 200

            # 10. 删除记录后品牌字典引用归零，可删
            res = await client.delete(f"/api/entries/{eid}")
            assert res.status == 204
            res = await client.get("/api/options")
            assert [o["name"] for o in (await res.json())["brand"]] == ["某奶制品"]
            assert [o["count"] for o in (await res.json())["brand"]] == [0]
            res = await client.delete(f"/api/options/brand/{brand_id}")
            assert res.status == 204

            # 11. 清空
            res = await client.post("/api/clear")
            assert (await res.json())["deleted"] == 0

    print("ALL API TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(main())
