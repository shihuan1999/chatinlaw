"""配置管理 — 读写 .env，统一暴露运行时配置。"""
from __future__ import annotations

import os
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / ".env"


@dataclass
class Settings:
    # 大模型
    api_key: str = ""
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4o-mini"
    provider: str = "openai"
    # Embedding（可选，记忆语义检索用；留空则退化为关键词检索）
    embed_key: str = ""
    embed_base: str = ""
    embed_model: str = ""
    # 功能开关
    memory_enabled: bool = True
    online_search_enabled: bool = True
    # 服务
    host: str = "0.0.0.0"
    port: int = 7860

    @property
    def has_llm(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    @property
    def has_embed(self) -> bool:
        return bool(self.embed_key and self.embed_key.strip())

    def to_masked_dict(self) -> dict:
        d = asdict(self)
        if d.get("api_key"):
            d["api_key"] = d["api_key"][:4] + "****" + d["api_key"][-2:] if len(d["api_key"]) > 8 else "****"
        if d.get("embed_key"):
            d["embed_key"] = d["embed_key"][:4] + "****" + d["embed_key"][-2:] if len(d["embed_key"]) > 8 else "****"
        return d


def load() -> Settings:
    """从 .env 载入配置（不存在则用默认值）。"""
    if ENV_PATH.exists():
        load_dotenv(ENV_PATH, override=True)

    def _get(key: str, default: str = "") -> str:
        return os.getenv(key, default)

    def _bool(key: str, default: bool) -> bool:
        v = os.getenv(key)
        if v is None:
            return default
        return v.strip().lower() in ("1", "true", "yes", "on")

    return Settings(
        api_key=_get("LLM_API_KEY"),
        base_url=_get("LLM_BASE_URL", "https://api.openai.com/v1"),
        model=_get("LLM_MODEL", "gpt-4o-mini"),
        provider=_get("LLM_PROVIDER", "openai"),
        embed_key=_get("EMBED_API_KEY"),
        embed_base=_get("EMBED_BASE_URL"),
        embed_model=_get("EMBED_MODEL"),
        memory_enabled=_bool("MEMORY_ENABLED", True),
        online_search_enabled=_bool("ONLINE_SEARCH_ENABLED", True),
        host=_get("HOST", "0.0.0.0"),
        port=int(_get("PORT", "7860") or 7860),
    )


def save(partial: dict) -> Settings:
    """合并写入 .env，返回最新配置。保留未提供字段。"""
    current = load()
    merged = asdict(current)
    for k, v in partial.items():
        if k in merged and v is not None and v != "":
            # 空字符串若为敏感字段且形如 **** 则视为未改动
            if isinstance(v, str) and "****" in v:
                continue
            merged[k] = v
        elif k in merged and v is False:
            merged[k] = False
        elif k in merged and v is True:
            merged[k] = True

    lines = [
        f"# 法智 — 法律知识助手 配置（自动生成）",
        f"LLM_API_KEY={merged['api_key']}",
        f"LLM_BASE_URL={merged['base_url']}",
        f"LLM_MODEL={merged['model']}",
        f"LLM_PROVIDER={merged['provider']}",
        f"EMBED_API_KEY={merged['embed_key']}",
        f"EMBED_BASE_URL={merged['embed_base']}",
        f"EMBED_MODEL={merged['embed_model']}",
        f"MEMORY_ENABLED={'true' if merged['memory_enabled'] else 'false'}",
        f"ONLINE_SEARCH_ENABLED={'true' if merged['online_search_enabled'] else 'false'}",
        f"HOST={merged['host']}",
        f"PORT={merged['port']}",
    ]
    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    # 重新载入以同步环境变量
    return load()


_settings: Optional[Settings] = None


def get() -> Settings:
    global _settings
    if _settings is None:
        _settings = load()
    return _settings


def refresh() -> Settings:
    global _settings
    _settings = load()
    return _settings


def set_settings(s: Settings) -> None:
    global _settings
    _settings = s
