"""
公共配置模块：从 .env 读取并构造 openJiuwen 所需的各种配置对象
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv
from pydantic import BaseModel

from openjiuwen.core.foundation.llm.schema.config import (
    ModelClientConfig,
    ModelRequestConfig,
)
from openjiuwen.agent_teams.schema.deep_agent_spec import TeamModelConfig
from openjiuwen.agent_teams.models.pool import ModelPoolEntry
from openjiuwen.agent_teams.workflow.concurrency import ConcurrencyLimits

load_dotenv()


@dataclass
class AppConfig:
    """应用层配置"""
    provider: str
    api_base: str
    api_key: str
    model_name: str

    strong_provider: Optional[str] = None
    strong_api_base: Optional[str] = None
    strong_api_key: Optional[str] = None
    strong_model_name: Optional[str] = None

    embed_provider: Optional[str] = None
    embed_api_base: Optional[str] = None
    embed_api_key: Optional[str] = None
    embed_model_name: Optional[str] = None

    mock_mode: bool = False


def load_config(mock_mode: bool = False) -> AppConfig:
    """从环境变量加载配置"""
    cfg = AppConfig(
        provider=os.getenv("MODEL_PROVIDER", "SiliconFlow"),
        api_base=os.getenv("MODEL_API_BASE", "https://api.siliconflow.cn/v1"),
        api_key=os.getenv("MODEL_API_KEY", ""),
        model_name=os.getenv("MODEL_NAME", "Qwen/Qwen2.5-7B-Instruct"),
        strong_provider=os.getenv("STRONG_MODEL_PROVIDER"),
        strong_api_base=os.getenv("STRONG_MODEL_API_BASE"),
        strong_api_key=os.getenv("STRONG_MODEL_API_KEY"),
        strong_model_name=os.getenv("STRONG_MODEL_NAME"),
        embed_provider=os.getenv("EMBED_PROVIDER"),
        embed_api_base=os.getenv("EMBED_API_BASE"),
        embed_api_key=os.getenv("EMBED_API_KEY"),
        embed_model_name=os.getenv("EMBED_MODEL_NAME", "BAAI/bge-m3"),
        mock_mode=mock_mode,
    )
    return cfg


def build_model_client_config(cfg: AppConfig, strong: bool = False) -> ModelClientConfig:
    """构建 ModelClientConfig"""
    if strong and cfg.strong_provider:
        return ModelClientConfig(
            client_provider=cfg.strong_provider,
            api_key=cfg.strong_api_key or "",
            api_base=cfg.strong_api_base or "",
            verify_ssl=False,
        )
    return ModelClientConfig(
        client_provider=cfg.provider,
        api_key=cfg.api_key,
        api_base=cfg.api_base,
        verify_ssl=False,
    )


def build_model_request_config(cfg: AppConfig, strong: bool = False, **kwargs) -> ModelRequestConfig:
    """构建 ModelRequestConfig"""
    model_name = cfg.strong_model_name if (strong and cfg.strong_model_name) else cfg.model_name
    return ModelRequestConfig(model_name=model_name, **kwargs)


def build_team_model_config(cfg: AppConfig, strong: bool = False, **req_kwargs) -> TeamModelConfig:
    """构建 TeamModelConfig (DeepAgentSpec.model 需要)"""
    return TeamModelConfig(
        model_client_config=build_model_client_config(cfg, strong=strong),
        model_request_config=build_model_request_config(cfg, strong=strong, **req_kwargs),
    )


def build_model_pool_entry(cfg: AppConfig, strong: bool = False, model_id: str = "default") -> ModelPoolEntry:
    """构建 ModelPoolEntry (TeamAgentSpec.model_pool 需要)"""
    if strong and cfg.strong_provider:
        return ModelPoolEntry(
            model_name=cfg.strong_model_name or "",
            api_key=cfg.strong_api_key or "",
            api_base_url=cfg.strong_api_base or "",
            api_provider=cfg.strong_provider,
            model_id=model_id + "-strong",
            metadata={},
        )
    return ModelPoolEntry(
        model_name=cfg.model_name,
        api_key=cfg.api_key,
        api_base_url=cfg.api_base,
        api_provider=cfg.provider,
        model_id=model_id,
        metadata={},
    )


def build_concurrency_limits() -> ConcurrencyLimits:
    """构建默认并发限制"""
    return ConcurrencyLimits()
