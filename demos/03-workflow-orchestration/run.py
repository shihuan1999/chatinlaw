"""
Demo 3: 工作流编排 Agent

演示：
- 「翻译 → 润色 → 摘要 + 关键词提取」 DAG 工作流
- 多 LLMComponent 节点串并行
- 节点间通过 inputs_schema 的 ${xxx.yyy} 引用传递数据
- End 组件模板化输出
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from common.config import (
    AppConfig,
    build_concurrency_limits,
    build_model_client_config,
    build_model_pool_entry,
    build_model_request_config,
    load_config,
)

# openJiuwen 工作流核心组件 (顶层导出)
from openjiuwen.core.workflow import (
    Workflow,
    WorkflowCard,
    Start,
    End,
    LLMComponent,
    LLMCompConfig,
    generate_workflow_key,
)
from openjiuwen.core.runner.runner import Runner
from openjiuwen.core.single_agent.legacy import WorkflowAgentConfig
from openjiuwen.core.application.workflow_agent import WorkflowAgent

from openjiuwen.agent_teams.agent import TeamAgent
from openjiuwen.agent_teams.schema import TeamAgentSpec
from openjiuwen.agent_teams.schema.deep_agent_spec import DeepAgentSpec

DEFAULT_TEXT = """
人工智能正在深刻改变软件开发行业。大语言模型不仅能生成代码，还能帮助开发者进行架构设计、
代码审查、测试用例生成等工作。根据 GitHub 2024 年报告，使用 AI 辅助编程工具的开发者
生产效率平均提升了 55%。未来，人机协同编程将成为主流，而开发者的角色也将从手写代码转向
设计更高层次的系统架构和业务逻辑。然而这也带来了新的挑战，如代码质量审核、AI 生成代码的
安全漏洞检测、以及知识产权归属等问题，亟需行业共同应对。
"""


@dataclass
class WorkflowStepResult:
    translate: str = ""
    polish: str = ""
    summary: str = ""
    keywords: list[str] = None
    final_output: str = ""


def build_llm_config(
    cfg: AppConfig,
    system_prompt: str,
    user_template: str,
    output_schema: dict,
    strong: bool = False,
) -> LLMCompConfig:
    return LLMCompConfig(
        model_client_config=build_model_client_config(cfg, strong=strong),
        model_config=build_model_request_config(cfg, strong=strong, temperature=0.3),
        template_content=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_template},
        ],
        output_config=output_schema,
    )


def build_workflow(cfg: AppConfig) -> Workflow:
    """构建翻译→润色→摘要+关键词工作流"""
    card = WorkflowCard(
        id="content-processing-workflow",
        name="内容处理流水线",
        version="1.0",
        description="翻译、润色、摘要、关键词提取多步骤工作流",
        input_params={
            "type": "object",
            "properties": {"query": {"type": "string", "description": "待处理的中文长文本"}},
            "required": ["query"],
        },
    )
    flow = Workflow(card=card)

    # ===== 1. Start =====
    start = Start()

    # ===== 2. 翻译 (中→英) =====
    translate_cfg = build_llm_config(
        cfg,
        system_prompt="你是专业的中英翻译员。请将用户给出的中文文本准确翻译成自然地道的英文，保持原意，不添加额外说明。",
        user_template="{{query}}",
        output_schema={
            "type": "object",
            "properties": {"output": {"type": "string", "description": "翻译后的英文文本"}},
            "required": ["output"],
        },
    )
    translate = LLMComponent(translate_cfg)

    # ===== 3. 润色 =====
    polish_cfg = build_llm_config(
        cfg,
        system_prompt=(
            "你是资深文字编辑。请对给定文本进行润色：使其更流畅、专业、有逻辑。"
            "不要改变原意，不要添加新信息，只优化表达。"
        ),
        user_template="{{text}}",
        output_schema={
            "type": "object",
            "properties": {"output": {"type": "string", "description": "润色后的文本"}},
            "required": ["output"],
        },
    )
    polish = LLMComponent(polish_cfg)

    # ===== 4. 摘要 (与关键词并行) =====
    summary_cfg = build_llm_config(
        cfg,
        system_prompt="你是文本摘要专家。请将给定文本浓缩为 3-5 句话的摘要，保留核心信息和关键数据。",
        user_template="{{text}}",
        output_schema={
            "type": "object",
            "properties": {"output": {"type": "string", "description": "摘要文本"}},
            "required": ["output"],
        },
        strong=True,
    )
    summary = LLMComponent(summary_cfg)

    # ===== 5. 关键词提取 (与摘要并行) =====
    keywords_cfg = build_llm_config(
        cfg,
        system_prompt="你是文本分析专家。请从给定文本中提取 5-8 个最重要的关键词或短语，按重要性排序。",
        user_template="{{text}}",
        output_schema={
            "type": "object",
            "properties": {
                "output": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "关键词列表",
                }
            },
            "required": ["output"],
        },
    )
    keywords = LLMComponent(keywords_cfg)

    # ===== 6. End (模板化输出) =====
    end = End({
        "responseTemplate": (
            "📄 【文本处理流水线结果】\n\n"
            "🌐 英文翻译:\n{{translate.output}}\n\n"
            "✨ 中文润色:\n{{polish.output}}\n\n"
            "📝 内容摘要:\n{{summary.output}}\n\n"
            "🔑 核心关键词: {{keywords.output}}\n"
        )
    })

    # ===== 注册节点 & 连线 =====
    flow.set_start_comp("start", start, inputs_schema={"query": "${query}"})
    flow.add_workflow_comp("translate", translate, inputs_schema={"query": "${start.query}"})
    flow.add_workflow_comp("polish", polish, inputs_schema={"text": "${start.query}"})
    # 并行分支：摘要和关键词都使用润色后的文本
    flow.add_workflow_comp("summary", summary, inputs_schema={"text": "${polish.output}"})
    flow.add_workflow_comp("keywords", keywords, inputs_schema={"text": "${polish.output}"})
    flow.set_end_comp(
        "end",
        end,
        inputs_schema={
            "translate.output": "${translate.output}",
            "polish.output": "${polish.output}",
            "summary.output": "${summary.output}",
            "keywords.output": "${keywords.output}",
        },
    )

    # 连线
    flow.add_connection("start", "translate")
    flow.add_connection("start", "polish")
    flow.add_connection("polish", "summary")
    flow.add_connection("polish", "keywords")
    flow.add_connection("translate", "end")
    flow.add_connection("summary", "end")
    flow.add_connection("keywords", "end")

    return flow


def build_workflow_agent(cfg: AppConfig, flow: Workflow) -> WorkflowAgent:
    agent_config = WorkflowAgentConfig(
        id="content-processing-agent",
        version="0.1.0",
        description="内容处理工作流 Agent",
    )
    agent = WorkflowAgent(agent_config)
    agent.add_workflows([flow])
    return agent


def mock_workflow(text: str) -> WorkflowStepResult:
    res = WorkflowStepResult()
    res.translate = (
        "Artificial Intelligence is profoundly transforming the software development industry. "
        "Large Language Models not only generate code, but also assist developers in architecture "
        "design, code review, and test case generation. According to the 2024 GitHub Report, "
        "developers using AI coding tools report an average 55% productivity increase..."
    )
    res.polish = (
        "人工智能正在深刻重塑软件开发行业格局。大语言模型的作用已超越单纯的代码生成，"
        "正成为支撑架构设计、代码审查、测试用例生成等核心环节的重要助手。"
        "据 GitHub 2024 年报告显示，使用 AI 辅助编程工具的开发者生产力平均提升 55%。"
        "展望未来，人机协同编程将成为主流范式，开发者角色也将从逐行手写代码转向更高层次的"
        "系统架构设计与业务逻辑编排。然而，变革亦伴随挑战——AI 代码的质量审核、安全漏洞检测"
        "及知识产权归属等问题，亟待行业共同探索应对之道。"
    )
    res.summary = (
        "大语言模型正深刻改变软件开发，推动 AI 辅助编程普及，使开发者生产力平均提升 55%。"
        "未来人机协同编程将成为主流，开发者角色从手写代码转向高层架构设计，"
        "但也面临代码质量、安全与知识产权等新挑战。"
    )
    res.keywords = [
        "人工智能", "大语言模型", "软件开发", "AI 辅助编程", "人机协同",
        "GitHub 报告", "生产力提升", "代码安全",
    ]
    res.final_output = (
        "📄 【文本处理流水线结果 (Mock)】\n\n"
        f"🌐 英文翻译:\n{res.translate}\n\n"
        f"✨ 中文润色:\n{res.polish}\n\n"
        f"📝 内容摘要:\n{res.summary}\n\n"
        f"🔑 核心关键词: {res.keywords}\n\n"
        "注：以上为 Mock 输出，去掉 --mock 即可使用真实 LLM 执行实际工作流 DAG。"
    )
    return res


async def run_workflow(cfg: AppConfig, text: str) -> str:
    if cfg.mock_mode:
        print("⚠️  当前为 Mock 模式，展示各节点预期输出结构。")
        print(f"📝 输入文本: {text[:60]}...")
        return mock_workflow(text).final_output

    print("🔧 构建 DAG 工作流...")
    flow = build_workflow(cfg)
    agent = build_workflow_agent(cfg, flow)

    # 注册到全局 Runner
    from openjiuwen.core.workflow import generate_workflow_key
    Runner.resource_mgr.add_workflow(
        WorkflowCard(id=generate_workflow_key(flow.card.id, flow.card.version)),
        lambda: flow,
    )

    print("🚀 执行工作流...")
    print("   节点顺序: Start → [Translate ‖ Polish] → Polish → [Summary ‖ Keywords] → End")
    result = await Runner.run_agent(agent, {"query": text})

    output = result.get("output", None)
    if output is None:
        return json.dumps({k: str(v)[:200] for k, v in result.items()}, ensure_ascii=False, indent=2)
    if hasattr(output, "result"):
        resp = output.result
        if isinstance(resp, dict):
            return resp.get("response", json.dumps(resp, ensure_ascii=False, indent=2))
        return str(resp)
    return str(output)


def main():
    parser = argparse.ArgumentParser(description="Demo 3: 工作流编排 Agent")
    parser.add_argument("--text", "-t", default=DEFAULT_TEXT.strip(), help="待处理的中文文本")
    parser.add_argument("--mock", action="store_true", help="Mock 模式")
    args = parser.parse_args()

    cfg = load_config(mock_mode=args.mock)
    if not cfg.mock_mode and not cfg.api_key:
        print("❌ 未检测到 MODEL_API_KEY，自动切换到 --mock 模式")
        cfg.mock_mode = True

    print("=" * 60)
    print("🔀 Demo 3: 工作流编排 (翻译 → 润色 → 摘要+关键词)")
    print("=" * 60)

    result = asyncio.run(run_workflow(cfg, args.text.strip()))

    print("\n" + "=" * 60)
    print("📝 工作流最终输出:")
    print("-" * 60)
    print(result)
    print("=" * 60)


if __name__ == "__main__":
    main()
