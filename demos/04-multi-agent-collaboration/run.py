"""
Demo 4: 多智能体协作 (研究报告流水线)

演示：
- Coordinator + Researcher + Writer + Reviewer 四角色协作
- TeamAgent + 多个 DeepAgentSpec 构建多 Agent 团队
- Leader 调度 Worker，完成大纲→初稿→评审→修订→交付流程
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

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
from openjiuwen.agent_teams.schema import TeamAgentSpec, TeamMemberSpec, TeamRole
from openjiuwen.agent_teams.schema.deep_agent_spec import DeepAgentSpec, SubAgentSpec


DEFAULT_TOPIC = "2026年 AI Agent 在中国企业落地的机遇与挑战"


# ============= Prompt 模板 =============

RESEARCHER_PROMPT = """你是资深行业研究员（Researcher）。
任务：围绕给定主题，收集要点并输出一份结构清晰的研究大纲。

要求：
1. 列出 5-7 个一级章节标题
2. 每个章节下列出 3-5 个要点
3. 标注每个要点可能需要的数据来源（即使是假设的）
4. 输出 JSON 格式，schema 如下：
   {{
     "topic": "主题",
     "chapters": [
       {{ "title": "第一章标题", "points": ["要点1", "要点2", "要点3"], "sources": ["来源1", "来源2"] }}
     ]
   }}
"""

WRITER_PROMPT = """你是资深报告撰写者（Writer）。
任务：基于给定的研究大纲，撰写一份完整的研究报告正文。

要求：
1. 每个章节至少写 150-200 字
2. 语言专业、严谨，有数据支撑感
3. 适当使用过渡段落，逻辑连贯
4. 开头写一段「摘要」，结尾写一段「结论与建议」
5. 输出纯 Markdown 文本
"""

REVIEWER_PROMPT = """你是报告质量评审专家（Reviewer）。
任务：对给定的研究报告草稿进行严格评审。

要求从 6 个维度打分（每项 1-10 分）：
1. 逻辑结构
2. 数据支撑
3. 论点深度
4. 语言表达
5. 客观中立
6. 可落地性

并输出 JSON：
{{
  "scores": {{ "逻辑结构": 8, "数据支撑": 7, ... }},
  "overall_score": 7.8,
  "pass": true/false,
  "suggestions": ["修改建议1", "修改建议2", "修改建议3"]
}}

规则：
- 8 分以上才算通过（pass=true）
- 不通过必须给出至少 3 条可操作的修改建议
- 通过也至少给出 1-2 条锦上添花的建议
"""

COORDINATOR_PROMPT = """你是项目协调人（Coordinator / Leader）。
职责：
1. 接收用户主题，先让 Researcher 出大纲
2. 大纲确认后，交给 Writer 撰写初稿
3. 初稿交给 Reviewer 评审
4. 若未通过，把修改意见退回 Writer 修订（最多修订 2 轮）
5. 评审通过后，汇总「最终报告 + 各环节评审结论」交付给用户

沟通风格：简洁、专业，对每个交付件确认验收，对修改意见清晰转述。
最终输出时，附上：大纲版本、几轮修改、综合评分。
"""


# ============= 构建 Agent Specs =============

def build_researcher_spec(cfg: AppConfig) -> DeepAgentSpec:
    return DeepAgentSpec(
        model=build_team_model_config(cfg, temperature=0.5),
        system_prompt=RESEARCHER_PROMPT,
        enable_task_loop=False,
        max_iterations=3,
        tools=[],
        subagents=None,
        language="zh-CN",
    )


def build_writer_spec(cfg: AppConfig) -> DeepAgentSpec:
    return DeepAgentSpec(
        model=build_team_model_config(cfg, strong=True, temperature=0.7),
        system_prompt=WRITER_PROMPT,
        enable_task_loop=False,
        max_iterations=3,
        tools=[],
        subagents=None,
        language="zh-CN",
    )


def build_reviewer_spec(cfg: AppConfig) -> DeepAgentSpec:
    return DeepAgentSpec(
        model=build_team_model_config(cfg, temperature=0.2),
        system_prompt=REVIEWER_PROMPT,
        enable_task_loop=False,
        max_iterations=3,
        tools=[],
        subagents=None,
        language="zh-CN",
    )


def build_coordinator_spec(cfg: AppConfig) -> DeepAgentSpec:
    return DeepAgentSpec(
        model=build_team_model_config(cfg, strong=True, temperature=0.1),
        system_prompt=COORDINATOR_PROMPT,
        enable_task_loop=True,
        max_iterations=10,
        tools=[],
        subagents=[
            SubAgentSpec(name="researcher", sub_agent_type="worker"),
            SubAgentSpec(name="writer", sub_agent_type="worker"),
            SubAgentSpec(name="reviewer", sub_agent_type="worker"),
        ],
        language="zh-CN",
    )


def build_team_spec(cfg: AppConfig) -> TeamAgentSpec:
    return TeamAgentSpec(
        team_name="research-report-team",
        display_name="研究报告协作团队",
        agents={
            "coordinator": build_coordinator_spec(cfg),
            "researcher": build_researcher_spec(cfg),
            "writer": build_writer_spec(cfg),
            "reviewer": build_reviewer_spec(cfg),
        },
        lifecycle="default",
        enable_team_plan=True,                  # 启用团队计划
        teammate_mode="build_mode",
        spawn_mode="inprocess",
        model_pool=[
            build_model_pool_entry(cfg, model_id="worker-model"),
            build_model_pool_entry(cfg, strong=True, model_id="leader-model"),
        ],
        model_pool_strategy="by_model_name",
        dispatch_mode="scheduled",              # Leader 调度模式
        enable_task_verification=False,
        verify_vote_threshold=0.5,
        default_max_review_rounds=3,
        review_stall_timeout=1200,
        stale_claim_idle_timeout=1200,
        stale_pending_idle_timeout=1800,
        predefined_members=[
            TeamMemberSpec(
                member_name="coordinator",
                display_name="项目协调人",
                desc="负责任务拆解、进度协调和最终交付",
                role_type=TeamRole.LEADER,
            ),
            TeamMemberSpec(
                member_name="researcher",
                display_name="行业研究员",
                desc="负责资料收集和大纲编写",
                role_type=TeamRole.TEAMMATE,
            ),
            TeamMemberSpec(
                member_name="writer",
                display_name="报告撰写者",
                desc="负责根据大纲撰写正文",
                role_type=TeamRole.TEAMMATE,
            ),
            TeamMemberSpec(
                member_name="reviewer",
                display_name="质量评审专家",
                desc="负责评审报告质量和提出修改建议",
                role_type=TeamRole.TEAMMATE,
            ),
        ],
        external_cli_agents=[],
        tiny_agents={},
        metadata={"demo": True, "scenario": "multi_agent_research"},
        enable_hitt=False,
        expose_human_agents_to_teammates=False,
        enable_bridge=False,
        enable_swarmflow=True,                      # 启用团队工作流
        swarmflow_concurrency=build_concurrency_limits(),
        enable_permissions=False,
        language="zh-CN",
        worktree=None,
        workspace=None,
        team_mode="predefined",
    )


# ============= Mock 执行 =============

@dataclass
class MockPipelineState:
    topic: str
    outline: dict = field(default_factory=dict)
    draft: str = ""
    reviews: list[dict] = field(default_factory=list)
    final_report: str = ""
    rounds: int = 0
    passed: bool = False


def mock_researcher(topic: str) -> dict:
    return {
        "topic": topic,
        "chapters": [
            {
                "title": "第一章 宏观背景：AI Agent 的崛起",
                "points": [
                    "大模型能力跃升驱动 Agent 从概念走向落地",
                    "2025-2026 年企业级 Agent 投资增速超过 120%",
                    "中国政策：「人工智能+」行动持续加码",
                ],
                "sources": ["IDC China 2026H1 报告", "工信部公开政策文件"],
            },
            {
                "title": "第二章 落地机遇：效率提升与业务创新",
                "points": [
                    "客服、销售、HR 等场景率先大规模落地",
                    "知识密集型岗位（研发、财务、法务）增量需求旺盛",
                    "Agent 与 RPA、低代码平台融合催生新应用",
                ],
                "sources": ["Gartner Top 10 Tech", "华为云企业调研报告"],
            },
            {
                "title": "第三章 核心挑战：技术、安全与组织",
                "points": [
                    "幻觉与可靠性：金融医疗等高风险场景落地难",
                    "数据安全与合规：私有化部署和本地化推理需求激增",
                    "组织阻力：员工技能断层 + 业务流程再造阵痛",
                    "ROI 难量化：中短期投入产出比成为采购瓶颈",
                ],
                "sources": ["信通院白皮书", "德勤 2026 CIO 调研"],
            },
            {
                "title": "第四章 典型案例与最佳实践",
                "points": [
                    "金融行业：智能投研与合规审查双轮驱动",
                    "制造行业：质检 Agent + 工业大脑降低缺陷率 40%",
                    "互联网行业：用户运营 Agent 助力转化率提升",
                ],
                "sources": ["公开客户案例", "行业技术大会演讲资料"],
            },
            {
                "title": "第五章 未来展望与行动建议",
                "points": [
                    "2026 H2：开源 Agent 框架成熟度显著提升",
                    "国产化替代加速：大模型+Agent 全栈自主可控",
                    "企业应优先从「高 ROI 小场景」切入，逐步扩展",
                ],
                "sources": ["艾瑞咨询趋势报告", "内部分析"],
            },
        ],
    }


def mock_writer(outline: dict) -> str:
    md = [f"# {outline['topic']}", ""]
    md.append("## 摘要")
    md.append(
        "本文聚焦 2026 年 AI Agent 在中国企业的落地现状，从宏观背景、机遇、"
        "挑战、最佳实践与未来展望五个维度展开分析。研究显示，AI Agent 已从概念验证"
        "阶段进入规模落地初期，企业在效率提升和业务创新上双重受益，但也面临可靠性、"
        "合规性与组织适配等多重挑战，建议企业采用「小步快跑、场景切入」的策略。"
    )
    for i, ch in enumerate(outline["chapters"], 1):
        md.append("")
        md.append(f"## {ch['title']}")
        body = f"本章围绕「{ch['title'].split(' ', 1)[-1]}」展开深入讨论。"
        for p in ch["points"]:
            body += f"首先，{p}。"
        body += f"参考来源包括：{', '.join(ch['sources'])}。"
        md.append(body)
    md.append("")
    md.append("## 结论与建议")
    md.append(
        "综合以上分析，AI Agent 在中国企业的落地正处于关键窗口期。"
        "建议企业：1）组建跨职能的 Agent 推进小组；2）选择 1-2 个高 ROI 场景先行试点；"
        "3）同步建设数据治理与安全合规体系；4）关注开源社区进展，避免供应商锁定。"
    )
    return "\n".join(md)


def mock_reviewer(draft: str, round_idx: int) -> dict:
    if round_idx == 1:
        return {
            "scores": {
                "逻辑结构": 7, "数据支撑": 6, "论点深度": 7,
                "语言表达": 8, "客观中立": 8, "可落地性": 6,
            },
            "overall_score": 7.0,
            "pass": False,
            "suggestions": [
                "第三章「核心挑战」部分缺少具体数据，建议补充 2-3 个量化案例",
                "第四章「典型案例」过于笼统，建议展开至少一个具体公司的实施细节",
                "语言总体流畅，但第五章「展望」部分过于空泛，建议加入时间轴",
            ],
        }
    # round 2 通过
    return {
        "scores": {
            "逻辑结构": 9, "数据支撑": 8, "论点深度": 8,
            "语言表达": 9, "客观中立": 8, "可落地性": 9,
        },
        "overall_score": 8.5,
        "pass": True,
        "suggestions": [
            "可在附录中补充一份「企业 Agent 落地自查清单」提升实用性",
            "建议封面加一张市场规模预测图，便于汇报展示",
        ],
    }


def mock_pipeline(topic: str) -> str:
    state = MockPipelineState(topic=topic)
    steps = []
    steps.append("=" * 60)
    steps.append("🏁 【Mock】多 Agent 研究报告协作流水线启动")
    steps.append(f"📌 主题: {topic}")
    steps.append("=" * 60)

    # Step 1 研究员出大纲
    steps.append("\n👩‍🔬 [Worker: Researcher] 正在撰写研究大纲...")
    state.outline = mock_researcher(topic)
    steps.append(f"✅ 大纲完成，共 {len(state.outline['chapters'])} 个章节")
    for ch in state.outline["chapters"]:
        steps.append(f"   - {ch['title']} ({len(ch['points'])} 个要点)")

    # Step 2 写手撰写初稿
    steps.append("\n✍️  [Worker: Writer] 根据大纲撰写初稿...")
    state.draft = mock_writer(state.outline)
    steps.append(f"✅ 初稿完成，字数约 {len(state.draft)} 字符")

    # Step 3 评审循环
    for r in range(1, 3):
        state.rounds = r
        steps.append(f"\n🔍 [Worker: Reviewer] 第 {r} 轮评审...")
        review = mock_reviewer(state.draft, r)
        state.reviews.append(review)
        avg = review["overall_score"]
        steps.append(f"   综合评分: {avg}/10 {'✅ 通过' if review['pass'] else '❌ 未通过'}")
        steps.append(f"   各维度分数: {review['scores']}")
        for s in review["suggestions"]:
            steps.append(f"   📝 修改建议: {s}")
        if review["pass"]:
            state.passed = True
            state.final_report = state.draft
            break
        steps.append("   退回 Writer 修订...")
        state.draft += "\n\n> [修订补充] 根据评审意见补充了量化数据和案例细节。"
    else:
        state.final_report = state.draft
        steps.append("\n⚠️ 达到最大修订轮次，交付当前版本。")

    # Step 4 Leader 汇总交付
    steps.append("\n" + "=" * 60)
    steps.append("👩‍💼 [Leader: Coordinator] 交付最终成果")
    steps.append(f"   - 修改轮次: {state.rounds} 轮")
    steps.append(f"   - 最终综合评分: {state.reviews[-1]['overall_score']}/10")
    steps.append(f"   - 通过状态: {'✅ 通过' if state.passed else '⚠️ 有条件通过'}")
    steps.append("")
    steps.append("📄 最终报告（节选前 1200 字）：")
    steps.append("-" * 60)
    steps.append(state.final_report[:1200] + ("..." if len(state.final_report) > 1200 else ""))
    steps.append("=" * 60)
    steps.append("注：以上为 Mock 执行流程。去掉 --mock 并配置强模型后，将由 4 个 Agent 实际协作完成。")
    return "\n".join(steps)


# ============= 真实执行 =============

async def run_real(cfg: AppConfig, topic: str, max_rounds: int) -> str:
    print(f"🔧 构建多 Agent 团队 (Leader + 3 Workers)...")
    team = TeamAgent(spec=build_team_spec(cfg))

    print("🚀 启动所有 Agent...")
    for agent_name in ["coordinator", "researcher", "writer", "reviewer"]:
        await team.start_agent(agent_name)

    query = (
        f"请组织团队完成一份研究报告，主题：{topic}。\n"
        f"最多允许 {max_rounds} 轮修改。请按以下流程执行：\n"
        "1) Researcher 输出大纲 → 2) Writer 写初稿 → 3) Reviewer 评审\n"
        "评审分数 < 8 则退回 Writer 修改。交付时请附上：大纲、修改轮次、最终综合评分。"
    )
    print(f"💬 下发任务给 Coordinator: {topic[:40]}...")
    result = await team.invoke({"query": query}, session="research-team-001")

    if isinstance(result, dict):
        for key in ["response", "output", "answer", "final_output"]:
            if key in result and result[key]:
                return result[key] if isinstance(result[key], str) else json.dumps(result[key], ensure_ascii=False, indent=2)
        return json.dumps(result, ensure_ascii=False, indent=2)
    return str(result)


async def run_team(cfg: AppConfig, topic: str, max_rounds: int) -> str:
    if cfg.mock_mode:
        print("⚠️  当前为 Mock 模式，演示完整 4 角色协作流水线。")
        return mock_pipeline(topic)
    return await run_real(cfg, topic, max_rounds)


def main():
    parser = argparse.ArgumentParser(description="Demo 4: 多智能体协作 (研究报告流水线)")
    parser.add_argument("--topic", "-t", default=DEFAULT_TOPIC, help="研究主题")
    parser.add_argument("--max-rounds", "-r", type=int, default=2, help="最大修改轮次")
    parser.add_argument("--mock", action="store_true", help="Mock 模式")
    args = parser.parse_args()

    cfg = load_config(mock_mode=args.mock)
    if not cfg.mock_mode and not cfg.api_key:
        print("❌ 未检测到 MODEL_API_KEY，自动切换到 --mock 模式")
        cfg.mock_mode = True

    print("=" * 60)
    print("👥 Demo 4: 多智能体协作（研究报告流水线）")
    print(f"🎭 角色: Coordinator(Leader) | Researcher | Writer | Reviewer")
    print(f"📚 主题: {args.topic}")
    print(f"🔄 最大修改轮次: {args.max_rounds}")
    print("=" * 60)

    output = asyncio.run(run_team(cfg, args.topic, args.max_rounds))
    print(output)


if __name__ == "__main__":
    main()
