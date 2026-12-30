# BuList · 拉黑记录

记录踩雷的商品、店铺或品牌，自定义品牌、拉黑原因与等级，支持品牌关联备注、解封 / 重新拉黑、统计与 JSON 备份。
沿用本系列项目的同一套架构：**Vue 3 + TypeScript + Pinia + Vite** 前端、**aiohttp + SQLite** 后端、**Home Assistant 加载项**（ingress 面板）形态。

## 功能

- **拉黑记录**：品牌（选填，排在最上方；单个输入框内嵌下拉箭头，可直接输入新品牌，也可点箭头展开已有品牌列表选择）、名称（选填，品牌和名称至少填一个；有品牌时留空默认为「所有」，表示拉黑该品牌全部商品）、事件（不做字典、单条：新建和编辑都只显示本条记录自己的事件，点 ＋ 添加或修改，不混入库里其他记录的事件）、拉黑原因（不做字典、可多选：新建和编辑都只显示本条记录自己的原因，点 ＋ 逐个添加本次原因）、拉黑等级（谨慎 / 踩雷 / 封杀）、踩雷指数（1–5 星，支持半星：单击选满星、再点同一颗为半星，双击直接设半星）、日期、备注。列表与确认弹窗中，有品牌时展示品牌，没有品牌时展示名称。列表里点记录卡片任意位置直接进入编辑页，卡片右侧只留「解除」按钮（已解封的显示「重新拉黑」）；卡片只展示名称、等级、踩雷指数、品牌关联与日期，不展示事件与拉黑原因，所有卡片保持统一高度；编辑页底部可删除记录，保存后回到列表。
- **品牌关联（可选属性）**：品牌之间可建立无向关联并写自定义备注（如同一集团旗下、换壳重来），关联对所有同品牌记录生效。新建 / 编辑记录时可直接关联品牌、修改或删除备注；列表卡片上会显示关联提示；字典页可统一管理全部关联。品牌改名会联动更新关联，删除品牌时自动清理相关关联。
- **品牌字典**：品牌随时增删改，名称唯一不可重复（忽略大小写、全半角与首尾空白，新建和改名都会校验）；改名自动联动已有记录与品牌关联；删除时检查引用数量，仍被使用会提示先改记录；新建记录时输入的新品牌由后端自动加入字典，重复品牌自动归到已有品牌。事件与拉黑原因不做字典：不预置任何示例选项，新建和编辑记录时都只展示本条记录自己的事件与原因，不沿用也不混入其他记录的历史值。
- **筛选与状态**：关键词搜索、按品牌 / 事件 / 原因 / 等级 / 状态筛选（原因筛选项按所有记录汇总）、多种排序；列表卡片右侧一键「解除」与「重新拉黑」，历史记录保留。
- **统计**：总数、拉黑中 / 已解封、等级分布、高频原因、高频品牌、近 6 个月新增。
- **数据备份**：一键导出全部记录、品牌字典与品牌关联为 JSON，导入时默认跳过同名同日期记录与已有关联（不覆盖），可切换 `import_overwrite: true` 覆盖记录。
- **外观风格**：默认 UBNT 控制台风格（冷中性、1px 结构线、紧凑密度，无毛玻璃），可切换 Apple 简约实体风格；Liquid Glass 毛玻璃作为可选项按需开启。深浅主题支持跟随系统 / 浅色 / 深色，设置页可随时切换并记忆；也支持 URL 参数 `?style=ubnt|apple|glass`、`?theme=dark|light` 临时指定。
- **适配 Home Assistant**：支持 ingress 前缀、iframe 嵌入与深浅主题；也可独立直连运行。

## 目录结构

```
blacklist/
├── config.yaml          # HA 加载项配置（端口 8104、ingress、构建参数）
├── repository.yaml      # HA 加载项仓库清单
├── Dockerfile           # 两阶段构建：Node 打前端 + Python 跑后端
├── backend/
│   ├── app.py           # 入口、日志、中间件、IngressRouter、静态托管
│   ├── config.py        # 环境变量 / /data/options.json → Config
│   ├── db.py            # SQLite 建表、连接管理、轻量迁移（不预置示例选项）
│   ├── repository.py    # SQL 层
│   ├── service.py       # 校验、统计、导入导出
│   ├── routes.py        # HTTP 控制器
│   └── errors.py        # ApiError
├── frontend/
│   ├── src/views/       # Home / EntryEdit / EntryDetail / Options / Stats / Settings
│   ├── src/components/  # SideBar / TabBar / EntryCard / ConfirmDialog
│   └── src/stores/      # Pinia 状态与筛选
└── scripts/
    ├── test_api.py      # 后端接口集成测试
    └── pack-addon.sh    # 打成 HA /addons 目录
```

## 本地运行

一键起前后端（后端 8104 + 前端 5173，Ctrl+C 全停）：

```bash
node scripts/dev.mjs
```

或分开启动 —— 后端（默认端口 8104，SQLite 自动建在 `backend/data/blacklist.db`）：

```bash
python -m pip install -r backend/requirements.txt
python backend/app.py
```

前端开发（另开一个终端；Vite 5173 自动代理 `/api` 到 8104）：

```bash
cd frontend
npm install
npm run dev
```

前端生产构建：

```bash
cd frontend && npm run build
```

后端接口测试：

```bash
python scripts/test_api.py
```

## 安装到 Home Assistant

两种方式，与屯屯鼠 / 食记一致：

1. **加载项仓库方式**：把本项目推送到 GitHub（仓库地址见 `repository.yaml`），在 HA 里 `设置 → 加载项 → 加载项商店 → 右上角 ⋮ → 仓库` 添加该仓库，安装「BuList · 拉黑记录」。
2. **本地加载项方式**：执行 `bash scripts/pack-addon.sh`，把 `.build/addon` 里的内容拷到 HA 的 `/addons/blacklist_notes/`，再在 HA 里安装。

安装后如果侧栏没出现入口，到加载项详情页手动打开「在侧边栏显示」（新版 Supervisor 有时会忽略 `ingress_panel`）。直连入口为 `http://<HA-IP>:8104`。

HA 加载项模式下数据位于 `/data/blacklist.db`；升级加载项不会删除 `/data`。

## API 一览

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 存活检查 |
| GET / POST | `/api/entries` | 列表（支持 `q/brand/event/reason/active/level/sort`）/ 新建 |
| GET / PUT / PATCH / DELETE | `/api/entries/{id}` | 详情 / 更新 / 删除 |
| POST | `/api/entries/{id}/unblock` | 解封 `{note}` |
| POST | `/api/entries/{id}/reblock` | 重新拉黑 |
| GET | `/api/events` | 已有事件去重汇总（供输入建议与筛选） |
| GET | `/api/reasons` | 已有拉黑原因按记录汇总（供输入建议与筛选） |
| GET | `/api/options` | 品牌字典（含引用计数，仅 `brand`） |
| POST | `/api/options/brand` | 新增品牌字典项 |
| PUT / PATCH / DELETE | `/api/options/brand/{id}` | 改名（联动记录与品牌关联）/ 删除（有引用返回 409） |
| GET / POST | `/api/brand-relations` | 品牌关联列表（`?brand=` 只看某品牌）/ 新建 `{brand, related, note}` |
| PUT / PATCH / DELETE | `/api/brand-relations/{id}` | 修改关联备注 `{note}` / 删除关联 |
| GET | `/api/stats` | 统计 |
| GET / POST | `/api/export` / `/api/import` | 导出 / 导入 JSON |
| POST | `/api/clear` | 清空全部记录 |

## 端口

| 项目 | 端口 |
|---|---|
| 屯屯鼠（Guoqi） | 8100 |
| 食记（cook） | 8101 |
| 我的奋斗（bigger） | 8102 |
| 我的衣橱（wardrobe） | 8103 |
| **BuList（blacklist）** | **8104** |
