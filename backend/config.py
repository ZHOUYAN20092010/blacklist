"""
配置收口：环境变量 + HA 加载项的 /data/options.json → Config。启动时校验，不合法直接退出。

业务代码只读 Config，不直接读 os.getenv。
读取优先级：环境变量 > /data/options.json > 代码默认值。
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent


class ConfigError(RuntimeError):
    """配置缺失或非法，由 app.main() 捕获后退出。"""


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} 必须是整数，当前值：{raw!r}") from exc


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name, "").strip().lower()
    if not raw:
        return default
    return raw in ("1", "true", "yes", "on")


def _env_list(name: str) -> tuple[str, ...]:
    raw = os.getenv(name, "").strip()
    if not raw:
        return ()
    return tuple(item.strip().rstrip("/") for item in raw.split(",") if item.strip())


def _load_options() -> dict[str, Any]:
    """HA 加载项把界面里填的配置写到 /data/options.json；本地开发没有这个文件。"""
    path = Path("/data/options.json")
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


@dataclass(frozen=True)
class Config:
    """只读配置快照。"""

    port: int
    db_path: str
    static_dir: str
    media_dir: str
    cors_origins: tuple[str, ...]
    # 允许哪些页面把界面嵌进 iframe（Home Assistant 仪表盘用）；默认 "*"
    frame_ancestors: tuple[str, ...]
    # 是否允许导入覆盖同名记录（默认合并追加，不覆盖）
    import_overwrite: bool


def load() -> Config:
    options = _load_options()

    def _text(env_name: str, option_key: str, default: str = "") -> str:
        value = os.getenv(env_name, "").strip()
        if value:
            return value
        option = options.get(option_key)
        return str(option).strip() if option not in (None, "") else default

    def _int(env_name: str, option_key: str, default: int) -> int:
        if os.getenv(env_name, "").strip():
            return _env_int(env_name, default)
        option = options.get(option_key)
        if option in (None, ""):
            return default
        try:
            return int(option)
        except (TypeError, ValueError) as exc:
            raise ConfigError(f"options.{option_key} 必须是整数") from exc

    def _flag(env_name: str, option_key: str, default: bool = False) -> bool:
        if os.getenv(env_name, "").strip():
            return _env_bool(env_name, default)
        option = options.get(option_key)
        if isinstance(option, bool):
            return option
        if option in (None, ""):
            return default
        return str(option).strip().lower() in ("1", "true", "yes", "on")

    cfg = Config(
        port=_int("PORT", "port", 8104),
        db_path=_text("DB_PATH", "db_path", str(BASE_DIR / "data" / "blacklist.db")),
        static_dir=_text(
            "STATIC_DIR", "static_dir", str(BASE_DIR.parent / "frontend" / "dist")
        ),
        media_dir=_text("MEDIA_DIR", "media_dir", str(BASE_DIR / "data" / "media")),
        cors_origins=_env_list("CORS_ORIGINS"),
        frame_ancestors=_env_list("FRAME_ANCESTORS") or ("*",),
        import_overwrite=_flag("IMPORT_OVERWRITE", "import_overwrite"),
    )
    if not 0 <= cfg.port <= 65535:
        raise ConfigError(f"PORT 超出范围：{cfg.port}")
    return cfg
