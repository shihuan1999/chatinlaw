"""
Demo 1: 最简单的单 Agent 对话

演示：
- 构建 TeamAgentSpec + DeepAgentSpec
- 配置模型池 + 单个 assistant agent
- 启动 agent 并执行对话
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

# 添加 src 到路径
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from common.config import (
    AppConfig,
    build_concurrency_limits,
    build_model_pool_entry,
    build_team_model_config,
    load_config,
)
from openjiuwen.agent_teams.agent import TeamAgent
from openjiuwen.agent_teams.schema import TeamAgentSpec
from openjiuwen.agent_teams.schema.deep_agent_spec import DeepAgentSpec

MOCK_REPLIES = {
    "你好": "你好！我是基于 openJiuwen 构建的演示助手。有什么我可以帮你的吗？😊",
    "介绍一下 python": (
        "Python 是一种高层次、解释型的编程语言，由 Guido van Rossum 于 1991 年首次发布。\n"
        "它的核心特点包括：\n"
        "  1. 语法简洁优雅，强调可读性\n"
        "  2. 丰富的标准库和第三方生态（NumPy, Pandas, Django, PyTorch等）\n"
        "  3. 支持面向对象、函数式、过程式多种编程范式\n"
        "  4. 跨平台（Windows/Linux/Mac）\n"
        "目前 Python 是 AI/数据科学领域最主流的语言之一。"
    ),
}


def build_assistant_spec(cfg: AppConfig) -> DeepAgentSpec:
    """构建单个助手 Agent 的规格"""
    return DeepAgentSpec(
        model=build_team_model_config(cfg),
        system_prompt=(
            "你是 openJiuwen 演示助手，一个友好、专业的 AI 助手。\n"
            "回答要求：\n"
            "1. 用简洁清晰的中文回答\n"
            "2. 适合分点说明时用列表形式\n"
            "3. 不知道的内容请坦率说明，不要编造答案\n"
            "4. 回答末尾可以适当给出相关的延伸建议"
        ),
        enable_task_loop=False,
        max_iterations=3,
        tools=[],
        subagents=None,
        skills=None,
        enable_skill_discovery=False,
        enable_task_planning=False,
        restrict_to_sandbox=False,
        auto_create_workspace=False,
        language="zh-CN",
    )


def build_team_spec(cfg: AppConfig) -> TeamAgentSpec:
    """构建包含单个 assistant 的团队规格"""
    return TeamAgentSpec(
        team_name="demo-simple-chat",
        display_name="简单对话演示团队",
        agents={"assistant": build_assistant_spec(cfg)},
        lifecycle="default",
        enable_team_plan=False,
        teammate_mode="build_mode",
        spawn_mode="inprocess",
        model_pool=[build_model_pool_entry(cfg, model_id="chat-model")],
        model_pool_strategy="round_robin",
        dispatch_mode="autonomous",
        enable_task_verification=False,
        verify_vote_threshold=0.5,
        default_max_review_rounds=3,
        review_stall_timeout=300,
        stale_claim_idle_timeout=600,
        stale_pending_idle_timeout=600,
        predefined_members=[],
        external_cli_agents=[],
        tiny_agents={},
        metadata={"demo": True, "scenario": "simple_chat"},
        enable_hitt=False,
        expose_human_agents_to_teammates=False,
        enable_bridge=False,
        enable_swarmflow=False,
        swarmflow_concurrency=build_concurrency_limits(),
        enable_permissions=False,
        language="zh-CN",
        build_context=None,
        build_context_seed=None,
        worktree=None,
        workspace=None,
        team_mode="default",
    )


def mock_reply(query: str) -> str:
    """Mock 模式：返回预设回答，无需真实 API"""
    q = query.strip().lower()
    for k, v in MOCK_REPLIES.items():
        if k.lower() in q:
            return v
    return (
        f"【Mock 回复】收到你的问题：{query}\n"
        "由于当前处于 --mock 模式，未调用真实大模型。\n"
        "配置好 .env 中的真实 API Key 后去掉 --mock 参数即可获得真实回复。\n"
        "示例可询问：'你好'、'介绍一下 python'、'写一个快速排序' 等。"
    )


async def run_chat(cfg: AppConfig, query: str) -> str:
    """执行对话"""
    if cfg.mock_mode:
        print("⚠️  当前为 Mock 模式，未使用真实 LLM API。")
        return mock_reply(query)

    print(f"🔧 构建 TeamAgent (模型: {cfg.model_name})...")
    team = TeamAgent(spec=build_team_spec(cfg))

    print("🚀 启动 assistant agent...")
    await team.start_agent("assistant")

    print(f"💬 发送查询: {query[:60]}{'...' if len(query) > 60 else ''}")
    inputs = {"query": query}
    result = await team.invoke(inputs, session="demo-session-001")

    # 尝试从结果中提取回复（不同版本结构略有差异，做兼容处理）
    reply = ""
    if isinstance(result, dict):
        reply = (
            result.get("response")
            or result.get("output")
            or result.get("answer")
            or result.get("text")
            or json.dumps(result, ensure_ascii=False, indent=2)
        )
    else:
        reply = str(result)
    return reply


def main():
    parser = argparse.ArgumentParser(description="Demo 1: 简单对话 Agent")
    parser.add_argument("--query", "-q", default="你好，请介绍一下你自己", help="对话内容")
    parser.add_argument("--mock", action="store_true", help="Mock 模式，无需真实 API")
    args = parser.parse_args()

    cfg = load_config(mock_mode=args.mock)
    if not cfg.mock_mode and not cfg.api_key:
        print("❌ 未检测到 MODEL_API_KEY 环境变量")
        print("   请先在 .env 中配置，或使用 --mock 运行演示模式")
        sys.exit(1)

    print("=" * 60)
    print("🤖 Demo 1: openJiuwen 简单对话 Agent")
    print("=" * 60)

    reply = asyncio.run(run_chat(cfg, args.query))

    print("\n" + "=" * 60)
    print("📝 Agent 回复:")
    print("-" * 60)
    print(reply)
    print("=" * 60)


if __name__ == "__main__":
    main()
