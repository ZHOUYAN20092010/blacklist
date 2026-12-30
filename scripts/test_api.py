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
            cors_origins=(),
            frame_ancestors=("*",),
            import_overwrite=False,
        )
        application = app_module.create_app(cfg)
        async with TestClient(TestServer(application)) as client:
            # 1. 字典只保留品牌，不再预置任何示例选项；拉黑原因不做字典
            res = await client.get("/api/options")
            assert res.status == 200
            options = await res.json()
            assert options == {"brand": []}
            for kind in ("reason", "channel", "category", "event"):
                res = await client.post(f"/api/options/{kind}", json={"name": "测试"})
                assert res.status == 400

            # 2. 自定义品牌
            res = await client.post("/api/options/brand", json={"name": "某奶制品"})
            assert res.status == 201
            brand_id = (await res.json())["id"]
            assert await (await client.get("/api/reasons")).json() == []

            # 3. 新建记录（品牌选填，品牌和名称至少填一个；有品牌时名称留空默认为「所有」；已删字段提交时忽略）
            res = await client.post("/api/entries", json={})
            assert res.status == 400
            res = await client.post("/api/entries", json={"title": "无品牌商品"})
            assert res.status == 201, await res.text()
            no_brand = await res.json()
            assert no_brand["brand"] == "" and no_brand["title"] == "无品牌商品"
            res = await client.delete(f"/api/entries/{no_brand['id']}")
            assert res.status == 204
            res = await client.post(
                "/api/entries",
                json={
                    "brand": "某奶制品",
                    "event": "喝完半小时拉肚子",
                    "reasons": ["喝完拉肚子", "价格虚高"],
                    "detail": "已删字段",
                    "tags": "已删字段",
                    "channel": "已删字段",
                    "price": "已删字段",
                    "level": 3,
                    "rating": 5,
                    "blocked_on": "2026-12-20",
                },
            )
            assert res.status == 201, await res.text()
            entry = await res.json()
            eid = entry["id"]
            assert entry["title"] == "所有"
            assert entry["active"] is True
            assert set(entry["reasons"].split(",")) == {"喝完拉肚子", "价格虚高"}
            for removed in ("detail", "tags", "channel", "price", "category", "image"):
                assert removed not in entry

            # 3.1 踩雷指数支持 0.5 半星，非法值被拒绝
            res = await client.post("/api/entries", json={"title": "半星测试", "rating": 3.5})
            assert res.status == 201, await res.text()
            half = await res.json()
            assert half["rating"] == 3.5
            res = await client.patch(f"/api/entries/{half['id']}", json={"rating": 4.5})
            assert res.status == 200 and (await res.json())["rating"] == 4.5
            res = await client.patch(f"/api/entries/{half['id']}", json={"rating": 4})
            assert res.status == 200 and (await res.json())["rating"] == 4
            for bad in (3.3, 5.5, -0.5, "abc"):
                res = await client.patch(f"/api/entries/{half['id']}", json={"rating": bad})
                assert res.status == 400, (bad, await res.text())
            res = await client.delete(f"/api/entries/{half['id']}")
            assert res.status == 204

            # 3.5 品牌关联：创建 / 自动补品牌 / 去重 / 备注
            res = await client.get("/api/brand-relations")
            assert await res.json() == []
            res = await client.post(
                "/api/brand-relations", json={"brand": "某奶制品", "related": "某奶制品"}
            )
            assert res.status == 400
            res = await client.post("/api/brand-relations", json={"brand": "某奶制品"})
            assert res.status == 400
            res = await client.post(
                "/api/brand-relations",
                json={"brand": "某奶制品", "related": "某乳业", "note": "同一集团旗下"},
            )
            assert res.status == 201, await res.text()
            rel = await res.json()
            rid = rel["id"]
            assert {rel["brand_a"], rel["brand_b"]} == {"某奶制品", "某乳业"}
            assert rel["note"] == "同一集团旗下"
            options = await (await client.get("/api/options")).json()
            assert "某乳业" in [o["name"] for o in options["brand"]]
            related_brand_id = next(o["id"] for o in options["brand"] if o["name"] == "某乳业")
            res = await client.post(
                "/api/brand-relations",
                json={"brand": "某乳业", "related": "某奶制品", "note": "反向重复"},
            )
            assert res.status == 409
            res = await client.get("/api/brand-relations?brand=" + "某乳业")
            assert len(await res.json()) == 1
            res = await client.patch(
                f"/api/brand-relations/{rid}", json={"note": "同一集团的子品牌"}
            )
            assert res.status == 200
            assert (await res.json())["note"] == "同一集团的子品牌"
            res = await client.patch(f"/api/brand-relations/{rid}", json={"note": "x" * 301})
            assert res.status == 400

            # 4. 筛选：精确匹配原因，不会子串误伤；事件 / 原因按记录汇总
            res = await client.get("/api/events")
            assert await res.json() == [{"name": "喝完半小时拉肚子", "count": 1}]
            res = await client.get("/api/reasons")
            assert {r["name"]: r["count"] for r in await res.json()} == {"喝完拉肚子": 1, "价格虚高": 1}
            res = await client.get("/api/entries?event=" + "喝完半小时拉肚子")
            assert len(await res.json()) == 1
            res = await client.get("/api/entries?q=半小时")
            assert len(await res.json()) == 1
            res = await client.get("/api/entries?reason=" + "喝完拉肚子")
            assert len(await res.json()) == 1
            res = await client.get("/api/entries?q=所有&brand=某奶制品&level=3")
            assert len(await res.json()) == 1
            res = await client.get("/api/entries?reason=拉肚子")
            assert len(await res.json()) == 0

            # 5. 拉黑原因不能做成字典项：任何原因字典操作都会被拒绝
            res = await client.post("/api/options/reason", json={"name": "肠胃不适"})
            assert res.status == 400
            res = await client.patch("/api/options/reason/1", json={"name": "肠胃不适"})
            assert res.status == 400
            res = await client.delete("/api/options/reason/1")
            assert res.status == 400

            # 品牌改名联动关联（含重新归一化）
            res = await client.patch(
                f"/api/options/brand/{related_brand_id}", json={"name": "某乳业集团"}
            )
            assert res.status == 200
            rels = await (await client.get("/api/brand-relations?brand=" + "某乳业集团")).json()
            assert len(rels) == 1
            assert {rels[0]["brand_a"], rels[0]["brand_b"]} == {"某乳业集团", "某奶制品"}
            assert rels[0]["note"] == "同一集团的子品牌"

            # 6. 更新 / 解封 / 重新拉黑
            res = await client.patch(f"/api/entries/{eid}", json={"note": "已退货"})
            assert res.status == 200
            assert (await res.json())["note"] == "已退货"
            res = await client.patch(f"/api/entries/{eid}", json={"brand": "", "title": ""})
            assert res.status == 400
            res = await client.post(f"/api/entries/{eid}/unblock", json={"note": "换了批次"})
            unblocked = await res.json()
            assert unblocked["active"] is False and unblocked["unblock_note"] == "换了批次"
            res = await client.get("/api/entries?active=0")
            assert len(await res.json()) == 1
            res = await client.post(f"/api/entries/{eid}/reblock")
            assert (await res.json())["active"] is True

            # 7. 图片属性已移除，封面接口不存在
            res = await client.post(f"/api/entries/{eid}/cover")
            assert res.status in (404, 405)

            # 8. 统计 / 导出 / 导入（不覆盖模式）
            res = await client.get("/api/stats")
            st = await res.json()
            assert st["total"] == 1 and st["active"] == 1
            assert "喝完拉肚子" in [r["name"] for r in st["top_reasons"]]
            assert "reason_options" not in st
            res = await client.get("/api/export")
            dump = await res.json()
            assert len(dump["entries"]) == 1 and len(dump["options"]["brand"]) == 2
            assert set(dump["options"].keys()) == {"brand"}
            assert len(dump["brand_relations"]) == 1
            exported_rel = dump["brand_relations"][0]
            assert {exported_rel["brand_a"], exported_rel["brand_b"]} == {"某奶制品", "某乳业集团"}
            assert exported_rel["note"] == "同一集团的子品牌"
            res = await client.post("/api/import", json=dump)
            imported = await res.json()
            assert imported["entries"] == 0  # 已存在，默认不重复导入
            assert imported["brand_relations"] == 0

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
            brand_options = (await res.json())["brand"]
            assert {o["name"] for o in brand_options} == {"某奶制品", "某乳业集团"}
            assert next(o["count"] for o in brand_options if o["name"] == "某奶制品") == 0
            res = await client.delete(f"/api/options/brand/{brand_id}")
            assert res.status == 204
            # 品牌被删后，它的关联也一并清理
            assert await (await client.get("/api/brand-relations")).json() == []

            # 11. 清空
            res = await client.post("/api/clear")
            assert (await res.json())["deleted"] == 0

            # 11.5 导入品牌关联：自动补品牌、重复跳过、删除 / 404
            res = await client.post(
                "/api/import",
                json={
                    "entries": [],
                    "options": {},
                    "brand_relations": [
                        {"brand_a": "甲", "brand_b": "乙", "note": "同一公司"},
                        {"brand_a": "丙", "brand_b": "丙", "note": "自关联忽略"},
                    ],
                },
            )
            assert (await res.json())["brand_relations"] == 1
            res = await client.get("/api/options")
            brand_names = [o["name"] for o in (await res.json())["brand"]]
            assert "甲" in brand_names and "乙" in brand_names
            rels = await (await client.get("/api/brand-relations")).json()
            assert len(rels) == 1 and rels[0]["note"] == "同一公司"
            imported_rel_id = rels[0]["id"]
            res = await client.post(
                "/api/import",
                json={
                    "entries": [],
                    "options": {},
                    "brand_relations": [{"brand_a": "乙", "brand_b": "甲", "note": "重复"}],
                },
            )
            assert (await res.json())["brand_relations"] == 0
            res = await client.delete(f"/api/brand-relations/{imported_rel_id}")
            assert res.status == 204
            res = await client.delete(f"/api/brand-relations/{imported_rel_id}")
            assert res.status == 404

            # 11.6 品牌唯一性：新建 / 改名去重（忽略大小写与全半角）；记录里的品牌自动归一到字典
            res = await client.post("/api/options/brand", json={"name": "TestBrand"})
            assert res.status == 201, await res.text()
            tb_id = (await res.json())["id"]
            for dup in ("TestBrand", "testbrand", "ＴｅｓｔＢｒａｎｄ"):
                res = await client.post("/api/options/brand", json={"name": dup})
                assert res.status == 409, (dup, await res.text())
                assert "TestBrand" in (await res.json())["error"]
            res = await client.patch(f"/api/options/brand/{tb_id}", json={"name": "甲"})
            assert res.status == 409
            res = await client.patch(f"/api/options/brand/{tb_id}", json={"name": "TestBrand"})
            assert res.status == 200

            res = await client.post("/api/entries", json={"brand": "testbrand", "title": "归一测试"})
            assert res.status == 201, await res.text()
            canon = await res.json()
            assert canon["brand"] == "TestBrand"
            res = await client.post("/api/entries", json={"brand": "  TestBrand  "})
            assert (await res.json())["brand"] == "TestBrand"
            res = await client.post("/api/entries", json={"brand": "全新品牌", "title": "新品牌"})
            assert res.status == 201, await res.text()
            new_entry = await res.json()
            assert new_entry["brand"] == "全新品牌"
            res = await client.post("/api/entries", json={"brand": "全新品牌", "title": "再用"})
            assert (await res.json())["brand"] == "全新品牌"
            brands = [o["name"] for o in (await (await client.get("/api/options")).json())["brand"]]
            assert sum(1 for b in brands if b.strip().lower() == "testbrand") == 1
            assert brands.count("全新品牌") == 1
            # 更新记录时同样归一：改成已有品牌的大小写变体，落库仍是字典里的写法
            res = await client.patch(f"/api/entries/{new_entry['id']}", json={"brand": "testbrand"})
            assert (await res.json())["brand"] == "TestBrand"
            # 品牌关联里的品牌也按字典归一，不会产生重复品牌
            res = await client.post(
                "/api/brand-relations", json={"brand": "testbrand", "related": "全新品牌"}
            )
            assert res.status == 201, await res.text()
            rel_new = await res.json()
            assert {rel_new["brand_a"], rel_new["brand_b"]} == {"TestBrand", "全新品牌"}
            res = await client.delete(f"/api/brand-relations/{rel_new['id']}")
            assert res.status == 204

    # 12. 老库升级：旧字段内容并入备注后删列，渠道字典清理
    import sqlite3

    import db

    with tempfile.TemporaryDirectory() as tmp2:
        legacy_db = Path(tmp2) / "legacy.db"
        conn = sqlite3.connect(str(legacy_db))
        conn.executescript(
            """
            CREATE TABLE entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT DEFAULT '', brand TEXT DEFAULT '',
                category TEXT DEFAULT '', reasons TEXT DEFAULT '', detail TEXT DEFAULT '',
                level INTEGER DEFAULT 2, rating INTEGER DEFAULT 0, tags TEXT DEFAULT '',
                channel TEXT DEFAULT '', price TEXT DEFAULT '', blocked_on TEXT DEFAULT '',
                active INTEGER DEFAULT 1, unblocked_on TEXT DEFAULT '', unblock_note TEXT DEFAULT '',
                note TEXT DEFAULT '', image TEXT DEFAULT '', created_at TEXT DEFAULT '', updated_at TEXT DEFAULT ''
            );
            CREATE TABLE options (id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, name TEXT NOT NULL,
                note TEXT DEFAULT '', created_at TEXT DEFAULT '', UNIQUE(kind, name));
            CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT DEFAULT '');
            INSERT INTO entries(title, brand, category, detail, tags, channel, price, note)
                VALUES ('草莓酸奶', '某奶制品', '饮品', '喝完不舒服', '乳制品', '电商', '29.9 元', '已退货');
            INSERT INTO options(kind, name) VALUES ('channel', '电商'), ('category', '饮品'), ('reason', '味道踩雷');
            INSERT INTO options(kind, name) VALUES ('brand', '某奶制品'), ('brand', '某奶制品 ');
            INSERT INTO options(kind, name) VALUES ('brand', 'CaseBrand'), ('brand', 'casebrand');
            """
        )
        conn.commit()
        conn.close()
        db.init_db(str(legacy_db))
        conn = sqlite3.connect(str(legacy_db))
        conn.row_factory = sqlite3.Row
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(entries)")}
        assert not (cols & {"detail", "tags", "channel", "price", "category", "image"})
        assert "event" in cols
        row = conn.execute("SELECT event, note FROM entries").fetchone()
        assert row["event"] == "饮品"
        assert "经过：喝完不舒服" in row["note"] and "标签：乳制品" in row["note"]
        assert "渠道：电商" in row["note"] and "价格：29.9 元" in row["note"]
        assert conn.execute("SELECT COUNT(*) FROM options WHERE kind IN ('channel','category','reason')").fetchone()[0] == 0
        brand_names = [r["name"] for r in conn.execute("SELECT name FROM options WHERE kind = 'brand' ORDER BY id")]
        assert brand_names == ["某奶制品", "CaseBrand"], brand_names
        conn.close()

    print("ALL API TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(main())
