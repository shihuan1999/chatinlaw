"""
Demo 5: 记忆增强对话 Agent

演示：
- 对话 → 自动提取 5 类记忆（UserProfile / Semantic / Episodic / Variable / Summary）
- 基于语义检索历史记忆 → 注入到当前对话上下文
- Dreaming 后台离线巩固（可选）
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from common.config import AppConfig, load_config

# ============================================================
# 对话剧本：按顺序触发 5 类记忆提取
# ============================================================

SCRIPTED_DIALOGUE = [
    {
        "user": "你好，我叫张三。我在北京工作，是一名后端工程师，平时喜欢打篮球和看科幻电影。",
        "expect_memory_types": ["UserProfile"],
        "note": "自我介绍 → 触发 UserProfile 提取（姓名、职业、地点、爱好）",
    },
    {
        "user": "小知识：Python 里的 list 是动态数组，append 操作平均时间复杂度是 O(1)，但 insert(0,x) 是 O(n)。",
        "expect_memory_types": ["SemanticMemory"],
        "note": "陈述客观知识 → 触发 SemanticMemory 提取",
    },
    {
        "user": "昨天下午 3 点我和同事李四在公司附近的朝阳公园打了两个小时羽毛球，最后我们 21 比 18 险胜。",
        "expect_memory_types": ["EpisodicMemory"],
        "note": "带时间地点人物的事件 → 触发 EpisodicMemory 提取",
    },
    {
        "user": "对了，我的邮箱是 zhangsan.dev@example.com，工号是 SRE-2023-0891，常用 SSH key 存在 ~/.ssh/id_ed25519.pub。",
        "expect_memory_types": ["Variable"],
        "note": "结构化键值对信息 → 触发 Variable 提取",
    },
]

RETRIEVAL_QUERY = "你知道我叫什么名字吗？还有我喜欢什么运动？能否也说说 Python list 的性能特点？"


# ============================================================
# Mock 状态与流程
# ============================================================

@dataclass
class MockMemoryStore:
    user_profile: list[str] = field(default_factory=list)
    semantic_memory: list[str] = field(default_factory=list)
    episodic_memory: list[str] = field(default_factory=list)
    variables: dict[str, str] = field(default_factory=dict)
    summaries: list[str] = field(default_factory=list)

    def describe(self) -> str:
        lines = ["📦 当前记忆存储概览:"]
        lines.append(f"  👤 UserProfile  ({len(self.user_profile)} 条): " + "；".join(self.user_profile))
        lines.append(f"  🧠 SemanticMemory ({len(self.semantic_memory)} 条): " + "；".join(self.semantic_memory))
        lines.append(f"  📅 EpisodicMemory ({len(self.episodic_memory)} 条): " + "；".join(self.episodic_memory))
        lines.append(f"  🔖 Variables      ({len(self.variables)} 个): " + json.dumps(self.variables, ensure_ascii=False))
        lines.append(f"  📝 Summary        ({len(self.summaries)} 条): " + "；".join(self.summaries))
        return "\n".join(lines)


def _today_offset(days: int) -> str:
    return (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")


def mock_extract(user_utterance: str, store: MockMemoryStore) -> dict[str, list[str]]:
    """模拟 LLM 提取 5 类记忆"""
    extracted: dict[str, list[str]] = {
        "UserProfile": [],
        "SemanticMemory": [],
        "EpisodicMemory": [],
        "Variable": [],
        "Summary": [],
    }
    u = user_utterance

    # UserProfile
    if "张三" in u:
        extracted["UserProfile"].append("用户姓名是张三")
    if "北京" in u and "工作" in u:
        extracted["UserProfile"].append("用户在北京工作")
    if "后端工程师" in u:
        extracted["UserProfile"].append("用户职业是后端工程师")
    if "打篮球" in u:
        extracted["UserProfile"].append("用户爱好打篮球")
    if "科幻电影" in u:
        extracted["UserProfile"].append("用户爱好是看科幻电影")

    # SemanticMemory
    if "Python" in u and ("list" in u or "GIL" in u or "append" in u):
        extracted["SemanticMemory"].append(
            "Python list 是动态数组，append 平均 O(1)，insert(0,x) 为 O(n)"
        )

    # EpisodicMemory
    if "昨天" in u and "朝阳公园" in u:
        extracted["EpisodicMemory"].append(
            f"{_today_offset(-1)} 下午15:00，用户张三和同事李四"
            f"在朝阳公园打了 2 小时羽毛球，最终比分 21:18 获胜"
        )

    # Variable
    if "zhangsan.dev@example.com" in u:
        extracted["Variable"].append("email = zhangsan.dev@example.com")
        store.variables["email"] = "zhangsan.dev@example.com"
    if "SRE-2023-0891" in u:
        extracted["Variable"].append("employee_id = SRE-2023-0891")
        store.variables["employee_id"] = "SRE-2023-0891"

    # Summary
    if extracted["UserProfile"] or extracted["SemanticMemory"] or extracted["EpisodicMemory"]:
        summary_parts = []
        if extracted["UserProfile"]:
            summary_parts.append(f"用户自我介绍：{extracted['UserProfile'][0]}")
        if extracted["SemanticMemory"]:
            summary_parts.append(f"分享知识点：{extracted['SemanticMemory'][0][:40]}...")
        if extracted["EpisodicMemory"]:
            summary_parts.append(f"事件回忆：{extracted['EpisodicMemory'][0][:30]}...")
        extracted["Summary"] = ["；".join(summary_parts)] if summary_parts else []

    # 写入 store
    store.user_profile.extend(extracted["UserProfile"])
    store.semantic_memory.extend(extracted["SemanticMemory"])
    store.episodic_memory.extend(extracted["EpisodicMemory"])
    store.summaries.extend(extracted["Summary"])

    return extracted


def mock_semantic_search(query: str, store: MockMemoryStore, topk: int = 5) -> list[tuple[str, float]]:
    """模拟语义检索（基于关键词做伪相关性打分）"""
    all_items = []
    for s in store.user_profile:
        all_items.append(("UserProfile", s))
    for s in store.semantic_memory:
        all_items.append(("SemanticMemory", s))
    for s in store.episodic_memory:
        all_items.append(("EpisodicMemory", s))
    q_kw = [w for w in ["张三", "名字", "篮球", "运动", "Python", "list", "性能", "北京", "爱好"] if w in query]
    scored = []
    for t, c in all_items:
        score = 0.0
        for kw in q_kw:
            if kw in c:
                score += 0.3
        if score > 0:
            scored.append((f"[{t}] {c}", round(min(score, 1.0), 2)))
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:topk]


def mock_dreaming(store: MockMemoryStore) -> list[str]:
    """模拟 Dreaming 离线巩固：合并重复、提炼抽象知识"""
    new_memories = []
    if "用户姓名是张三" in store.user_profile and "用户在北京工作" in store.user_profile:
        new_mem = "UserProfile(由Dreaming巩固)：张三是一名在北京工作的后端工程师，爱好篮球和科幻电影"
        new_memories.append(new_mem)
        # 合并（移除被替代的）
        for old in ["用户姓名是张三", "用户在北京工作", "用户职业是后端工程师", "用户爱好打篮球", "用户爱好是看科幻电影"]:
            if old in store.user_profile:
                store.user_profile.remove(old)
        store.user_profile.append("【巩固后】张三：北京的后端工程师，爱好篮球/科幻电影")
    return new_memories


# ============================================================
# Mock 主流程
# ============================================================

def run_mock_pipeline(user_id: str, scope_id: str, rounds: int) -> str:
    store = MockMemoryStore()
    log: list[str] = []

    log.append("=" * 60)
    log.append("🧠 Demo 5: 记忆增强 Agent (Mock 模式)")
    log.append(f"   user_id={user_id}  scope_id={scope_id}  对话轮次={rounds}")
    log.append("=" * 60)

    # Step 1: 剧本化对话，逐轮写入记忆
    log.append("\n📥 第一阶段：多轮对话 → 自动提取记忆写入")
    log.append("-" * 60)
    for i, turn in enumerate(SCRIPTED_DIALOGUE[:max(1, rounds)], 1):
        log.append(f"\n🔹 第 {i} 轮对话")
        log.append(f"   用户: {turn['user']}")
        log.append(f"   💡 说明: {turn['note']}")
        extracted = mock_extract(turn["user"], store)
        any_ex = sum(len(v) for v in extracted.values())
        log.append(f"   📝 提取结果 (共 {any_ex} 条):")
        for mt, items in extracted.items():
            if items:
                log.append(f"     ➕ {mt}:")
                for item in items:
                    log.append(f"        · {item}")
        log.append(f"   🤖 Mock 回复: 好的，我已经记住了！(已写入 {any_ex} 条记忆)")

    # Step 2: 概览
    log.append("\n" + store.describe())

    # Step 3: 语义检索验证
    log.append("\n🔍 第二阶段：语义检索历史记忆")
    log.append("-" * 60)
    log.append(f"   检索 Query: {RETRIEVAL_QUERY}")
    hits = mock_semantic_search(RETRIEVAL_QUERY, store, topk=5)
    log.append(f"   命中 {len(hits)} 条相关记忆 (Top5):")
    for rank, (content, score) in enumerate(hits, 1):
        log.append(f"     {rank}. score={score:.2f}  {content}")

    # Step 4: Agent 结合检索回答
    log.append("\n💬 使用检索到的记忆生成回答：")
    log.append("-" * 60)
    has_name = any("张三" in h[0] for h in hits)
    has_bball = any("篮球" in h[0] for h in hits)
    has_py = any("Python" in h[0] and "list" in h[0] for h in hits)
    answer_parts = []
    if has_name:
        answer_parts.append("你好张三！记得你叫张三 ✅")
    if has_bball:
        answer_parts.append("你喜欢的运动是打篮球 ✅")
    if has_py:
        answer_parts.append(
            "关于 Python list 的性能：list 是动态数组，append() 平均 O(1)，"
            "但在头部 insert(0,x) 需要移动所有元素，所以是 O(n) ✅"
        )
    if not answer_parts:
        answer_parts.append("抱歉，未能从记忆中检索到相关信息。")
    log.append("   " + "\n   ".join(answer_parts))

    # Step 5: Dreaming 离线巩固
    log.append("\n🌙 第三阶段：Dreaming 离线记忆巩固 (后台异步)")
    log.append("-" * 60)
    consolidated = mock_dreaming(store)
    if consolidated:
        log.append("   ✨ 本轮巩固生成的抽象知识:")
        for m in consolidated:
            log.append(f"      · {m}")
    else:
        log.append("   (此轮无可巩固的新增记忆)")
    log.append("\n" + store.describe())

    log.append("\n" + "=" * 60)
    log.append("✅ Mock 记忆增强流程完成！")
    log.append("   真实模式下：")
    log.append("   · 记忆提取由 LLM 实际调用 agent-memory 的 add_messages() 完成")
    log.append("   · 语义检索由 embedding 模型 + 向量数据库 (Chroma/Milvus) 完成")
    log.append("   · Dreaming 是独立后台定时任务，逐页扫描历史会话重放提取")
    log.append("=" * 60)
    return "\n".join(log)


# ============================================================
# 真实模式：使用 JiuwenMemory
# ============================================================

async def run_real_pipeline(cfg: AppConfig, user_id: str, scope_id: str, rounds: int) -> str:
    try:
        from memory_core import LongTermMemory
        from memory_core.config.config import (
            MemoryEngineConfig, MemoryScopeConfig, AgentMemoryConfig,
        )
        from foundation.llm.schema.config import ModelClientConfig, ModelRequestConfig
        from foundation.llm import UserMessage
        from foundation.store.kv.in_memory_kv_store import InMemoryKVStore
        from foundation.store.db.default_db_store import DefaultDbStore
        from foundation.store.vector.chroma_vector_store import ChromaVectorStore
        from retrieval.embedding.api_embedding import APIEmbedding
        from retrieval.common.config import EmbeddingConfig
        from sqlalchemy.ext.asyncio import create_async_engine
        import tempfile
    except ImportError as e:
        return (
            "❌ 缺少 JiuwenMemory 依赖。请先安装：\n"
            "   pip install JiuwenMemory[sqlite,chromadb]\n"
            f"   原始错误: {e}\n"
            "   或者使用 --mock 模式演示流程"
        )

    if not cfg.embed_api_key:
        return "❌ 真实模式需要配置 EMBED_API_KEY（用于向量化），或使用 --mock 模式。"

    print("🔧 初始化 LongTermMemory (KV+SQLite+Chroma)...")
    memory = LongTermMemory()

    mcc = ModelClientConfig(
        client_provider=cfg.provider,
        api_key=cfg.api_key,
        api_base=cfg.api_base,
        verify_ssl=False,
    )
    mrc = ModelRequestConfig(model=cfg.model_name)
    ec = EmbeddingConfig(
        model_name=cfg.embed_model_name or "BAAI/bge-m3",
        base_url=cfg.embed_api_base or cfg.api_base,
        api_key=cfg.embed_api_key or cfg.api_key,
    )

    await memory.register_store(
        kv_store=InMemoryKVStore(),
        db_store=DefaultDbStore(create_async_engine("sqlite+aiosqlite:///:memory:")),
        vector_store=ChromaVectorStore(persist_directory=tempfile.mkdtemp()),
        embedding_model=APIEmbedding(config=ec),
    )
    memory.set_config(MemoryEngineConfig(
        default_model_cfg=mrc,
        default_model_client_cfg=mcc,
    ))
    await memory.set_scope_config(scope_id, MemoryScopeConfig(
        model_cfg=mrc,
        model_client_cfg=mcc,
        embedding_cfg=ec,
    ))

    amc = AgentMemoryConfig(
        enable_long_term_mem=True,
        enable_user_profile=True,
        enable_semantic_memory=True,
        enable_episodic_memory=True,
        enable_summary_memory=True,
    )

    output = ["=" * 60, f"🧠 真实模式: user={user_id} scope={scope_id}", "=" * 60]

    # 写入对话
    for i, turn in enumerate(SCRIPTED_DIALOGUE[:max(1, rounds)], 1):
        output.append(f"\n🔹 第 {i} 轮: {turn['note']}")
        output.append(f"   用户: {turn['user'][:60]}...")
        try:
            res = await memory.add_messages(
                messages=[UserMessage(content=turn["user"])],
                agent_config=amc,
                user_id=user_id,
                scope_id=scope_id,
                session_id=f"sess-{i}",
            )
            output.append(f"   ✅ UserProfile: {[m.content[:40] for m in res.user_profile]}")
            output.append(f"   ✅ Semantic:    {[m.content[:40] for m in res.semantic_memory]}")
            output.append(f"   ✅ Episodic:    {[m.content[:40] for m in res.episodic_memory]}")
            output.append(f"   ✅ Summary:     {[s.summary[:40] for s in res.summary]}")
        except Exception as e:
            output.append(f"   ⚠️  写入失败 (可能 LLM API 返回异常): {e}")

    # 检索
    output.append(f"\n🔍 语义检索 query={RETRIEVAL_QUERY[:40]}...")
    try:
        hits = await memory.search_user_mem(
            query=RETRIEVAL_QUERY, num=5, user_id=user_id, scope_id=scope_id,
        )
        for h in hits:
            output.append(f"   · score={h.score:.2f} [{h.mem_info.type_name}] {h.mem_info.content[:60]}")
    except Exception as e:
        output.append(f"   ⚠️  检索失败: {e}")

    try:
        vars_ = await memory.get_variables(user_id=user_id, scope_id=scope_id)
        output.append(f"\n🔖 Variables: {vars_}")
    except Exception as e:
        output.append(f"   ⚠️  变量读取失败: {e}")

    output.append("\n✅ 真实模式运行完毕（如需启用 Dreaming，请参考 JiuwenMemory 的 start_dreaming() API）")
    return "\n".join(output)


async def run_memory(cfg: AppConfig, user_id: str, scope_id: str, rounds: int) -> str:
    if cfg.mock_mode:
        return run_mock_pipeline(user_id, scope_id, rounds)
    return await run_real_pipeline(cfg, user_id, scope_id, rounds)


def main():
    parser = argparse.ArgumentParser(description="Demo 5: 记忆增强对话 Agent")
    parser.add_argument("--user-id", default="user-zhangsan", help="用户 ID")
    parser.add_argument("--scope-id", default="demo-app", help="Scope ID（多应用隔离）")
    parser.add_argument("--rounds", type=int, default=4, help="运行多少轮剧本对话（1-4）")
    parser.add_argument("--mock", action="store_true", help="Mock 模式")
    args = parser.parse_args()

    cfg = load_config(mock_mode=args.mock)
    if not cfg.mock_mode and (not cfg.api_key or not cfg.embed_api_key):
        print("⚠️  真实模式需要 LLM + Embedding API Key，自动切换到 --mock 模式")
        cfg.mock_mode = True

    output = asyncio.run(run_memory(cfg, args.user_id, args.scope_id, args.rounds))
    print(output)


if __name__ == "__main__":
    main()
