"""
Demo 2: ReAct 工具调用 Agent

演示：
- 注册自定义 Tool 到 Agent
- 启用 enable_task_loop 触发 ReAct 推理-行动循环
- Agent 自主调用 calculator / query_weather / get_current_datetime 等工具
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from common.config import (
    AppConfig,
    build_concurrency_limits,
    build_model_pool_entry,
    build_team_model_config,
    load_config,
)
from common.mock_tools import CalculatorTool, DateTimeTool, WeatherTool, get_default_tools

from openjiuwen.agent_teams.agent import TeamAgent
from openjiuwen.agent_teams.schema import TeamAgentSpec
from openjiuwen.agent_teams.schema.deep_agent_spec import DeepAgentSpec


TOOL_DESCRIPTION = """
当前可用工具列表：
1. calculator - 计算任何数学表达式，支持 + - * / sqrt sin cos log pow 等
2. query_weather - 查询城市天气预报，参数是城市名和日期
3. get_current_datetime - 获取现在的日期、时间和星期几
"""

REACT_PROMPT = f"""你是一个具备工具使用能力的 ReAct Agent。你可以调用内置工具来解决问题。

{TOOL_DESCRIPTION}

工作方式（ReAct 循环）：
1. Think: 分析用户问题，判断是否需要工具，以及用哪个工具、什么参数
2. Action: 如果需要工具，调用工具并等待结果
3. Observation: 读取工具返回的结果
4. 重复以上步骤，直到可以直接给出最终答案

回答规则：
- 优先使用工具获取准确数据，不要凭感觉回答
- 如果查询天气，温度单位是摄氏度，若用户问华氏度请用 calculator 换算（F = C * 9/5 + 32）
- 涉及日期计算时先 get_current_datetime 获取当前日期
- 最终答案要清晰、明确，包含计算过程和结果
"""


def build_react_agent_spec(cfg: AppConfig, tools: list) -> DeepAgentSpec:
    """构建启用工具循环的 ReAct Agent Spec"""
    tool_cards = [t.card for t in tools]
    return DeepAgentSpec(
        model=build_team_model_config(cfg, temperature=0.2),
        system_prompt=REACT_PROMPT,
        enable_task_loop=True,          # 开启 ReAct 循环
        max_iterations=8,               # 最多 8 轮迭代
        tools=tool_cards,               # 注册工具
        subagents=None,
        enable_task_planning=False,
        restrict_to_sandbox=False,
        auto_create_workspace=False,
        completion_timeout=300.0,
        language="zh-CN",
    )


def build_team_spec(cfg: AppConfig, tools: list) -> TeamAgentSpec:
    return TeamAgentSpec(
        team_name="demo-react-tool-calling",
        display_name="ReAct 工具调用演示",
        agents={"react_agent": build_react_agent_spec(cfg, tools)},
        lifecycle="default",
        enable_team_plan=False,
        teammate_mode="build_mode",
        spawn_mode="inprocess",
        model_pool=[build_model_pool_entry(cfg, model_id="react-model")],
        model_pool_strategy="round_robin",
        dispatch_mode="autonomous",
        enable_task_verification=False,
        verify_vote_threshold=0.5,
        default_max_review_rounds=3,
        review_stall_timeout=600,
        stale_claim_idle_timeout=900,
        stale_pending_idle_timeout=900,
        predefined_members=[],
        external_cli_agents=[],
        tiny_agents={},
        metadata={"demo": True, "scenario": "react_tool_calling"},
        enable_hitt=False,
        expose_human_agents_to_teammates=False,
        enable_bridge=False,
        enable_swarmflow=False,
        swarmflow_concurrency=build_concurrency_limits(),
        enable_permissions=False,
        language="zh-CN",
        worktree=None,
        workspace=None,
        team_mode="default",
    )


def mock_react(query: str) -> str:
    """模拟 ReAct 循环流程"""
    q = query.lower()
    steps = []

    # 天气查询场景
    if any(w in q for w in ["天气", "气温", "温度", "weather"]):
        steps.append("🤔 [Think 1] 用户问的是天气，我需要调用 query_weather 工具获取准确数据")
        city = "北京" if "北京" in query else "上海" if "上海" in query else "深圳"
        date = "2026-08-01"
        steps.append(f"🔧 [Action 1] 调用 query_weather(city='{city}', date='{date}')")
        steps.append(
            "👁️  [Observation 1] 返回: {condition: '多云', temp: 25°C, humidity: 55%, wind: 3级, "
            f"advice: '天气舒适，适宜出行'}}"
        )
        if "华氏" in q:
            steps.append("🤔 [Think 2] 用户需要华氏度，用 calculator 换算 F = 25*9/5 + 32")
            steps.append("🔧 [Action 2] 调用 calculator(expression='25*9/5 + 32')")
            steps.append("👁️  [Observation 2] 返回: {result: 77.0}")
        steps.append(
            f"✅ [Final Answer] {city} {date} 天气多云，气温 25°C（77°F），"
            f"湿度 55%，风力 3 级。天气舒适，适宜出行。"
        )
    # 数学计算场景
    elif any(w in q for w in ["计算", "calc", "sqrt", "等于", "结果"]):
        steps.append("🤔 [Think 1] 这是数学计算问题，需要用 calculator 工具获得精确结果")
        expr = "sqrt(144) + (2**10) / 16"
        steps.append(f"🔧 [Action 1] 调用 calculator(expression='{expr}')")
        steps.append(f"👁️  [Observation 1] 返回: {{result: 12 + 1024/16 = 12+64 = 76.0}}")
        steps.append("✅ [Final Answer] sqrt(144) + 2^10 / 16 = 12 + 64 = 76.0")
    else:
        steps.append("🤔 [Think 1] 这个问题不需要外部工具，我可以直接回答")
        steps.append(
            f"✅ [Final Answer] 【Mock 回复】你问的是：{query}\n"
            f"此场景未命中预设 mock，配置真实 API 后去掉 --mock 即可体验真正的 ReAct 推理循环。"
        )
    return "\n".join(steps)


async def run_react(cfg: AppConfig, query: str, tools: list) -> str:
    if cfg.mock_mode:
        print("⚠️  当前为 Mock 模式，展示 ReAct 循环流程的伪执行过程。")
        return mock_react(query)

    print(f"🔧 构建 ReAct Agent (模型: {cfg.model_name}, 工具数: {len(tools)})...")
    team = TeamAgent(spec=build_team_spec(cfg, tools))

    # 注册工具到运行时（部分版本除了 card 外还需 register）
    for t in tools:
        try:
            team.register_skill(t)
        except Exception:
            pass

    print("🚀 启动 react_agent...")
    await team.start_agent("react_agent")

    print(f"💬 发送查询: {query}")
    result = await team.invoke({"query": query}, session="demo-react-001")

    if isinstance(result, dict):
        for key in ["response", "output", "answer", "text", "final_answer"]:
            if key in result and result[key]:
                return result[key] if isinstance(result[key], str) else json.dumps(result[key], ensure_ascii=False, indent=2)
        return json.dumps(result, ensure_ascii=False, indent=2)
    return str(result)


def main():
    parser = argparse.ArgumentParser(description="Demo 2: ReAct 工具调用 Agent")
    parser.add_argument(
        "--query", "-q",
        default="今天北京的天气怎么样？如果用华氏度表示是多少？",
        help="要询问的问题",
    )
    parser.add_argument("--mock", action="store_true", help="Mock 模式，展示流程")
    args = parser.parse_args()

    cfg = load_config(mock_mode=args.mock)
    if not cfg.mock_mode and not cfg.api_key:
        print("❌ 未检测到 MODEL_API_KEY，使用 --mock 模式运行")
        cfg.mock_mode = True

    tools = get_default_tools()

    print("=" * 60)
    print("🧠 Demo 2: ReAct 推理-行动工具调用 Agent")
    print(f"🔧 注册工具: {', '.join(t.card.name for t in tools)}")
    print("=" * 60)

    reply = asyncio.run(run_react(cfg, args.query, tools))

    print("\n" + "=" * 60)
    print("📝 执行过程与结果:")
    print("-" * 60)
    print(reply)
    print("=" * 60)


if __name__ == "__main__":
    main()
