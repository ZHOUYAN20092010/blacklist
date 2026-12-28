# 默认用 DaoCloud 镜像，绕开连不上 Docker Hub 的机器。
# 想回官方只改这两行：docker.io/library/python:3.13-slim / docker.io/library/node:22-alpine
ARG BUILD_FROM=docker.m.daocloud.io/library/python:3.13-slim
ARG BUILD_NODE=docker.m.daocloud.io/library/node:22-alpine

# ---- 阶段 1：在容器里构建前端 ----
FROM ${BUILD_NODE} AS frontend-build
WORKDIR /build
ENV npm_config_registry=https://registry.npmmirror.com \
    npm_config_audit=false \
    npm_config_fund=false
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---- 阶段 2：运行时 ----
FROM ${BUILD_FROM}

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple \
    PORT=8104 \
    DB_PATH=/data/blacklist.db \
    MEDIA_DIR=/data/media \
    STATIC_DIR=/app/static

WORKDIR /app

COPY backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY backend /app/backend
COPY --from=frontend-build /build/dist /app/static

EXPOSE 8104

CMD ["python", "/app/backend/app.py"]
