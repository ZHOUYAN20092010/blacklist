#!/usr/bin/env bash
# 把项目打成可以直接丢进 HA /addons 的干净目录。
# 用法：bash scripts/pack-addon.sh（Git Bash / WSL / macOS 都行）
# 打包的是前端源码，dist 由 HA 构建镜像时 Node 阶段现打（见 Dockerfile）。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/.build/addon"

rm -rf "$OUT"
mkdir -p "$OUT"
cp "$ROOT/config.yaml" "$ROOT/Dockerfile" "$ROOT/.dockerignore" "$OUT/"

cp -r "$ROOT/backend" "$OUT/backend"
rm -rf "$OUT/backend/.venv" "$OUT/backend/data" "$OUT/backend/__pycache__"

mkdir -p "$OUT/frontend"
(cd "$ROOT/frontend" && tar cf - \
  --exclude=node_modules --exclude=dist --exclude=.vscode --exclude=.env --exclude='.env.*' .) \
  | (cd "$OUT/frontend" && tar xf -)

echo "打包完成：$OUT"
echo "下一步：把 $OUT 里的所有内容拷到 HA 的 /addons/blacklist_notes/（不是拷这个文件夹本身）"
