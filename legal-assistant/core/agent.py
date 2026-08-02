"""法智智能体 — LLM 编排，整合本地检索、在线检索与记忆上下文。"""
from __future__ import annotations

import json
from typing import AsyncIterator, List, Optional

import httpx
from openai import AsyncOpenAI

from . import config, laws, online_search, memory

SYSTEM_PROMPT = """你是「法智」，一位严谨、专业、克制的中国法律知识助手。

你的核心职责：
1. 基于真实有效的法律条文回答用户的法律咨询，始终优先引用具体法条（法律法规名称＋条文序号）作为依据。
2. 当提供的「参考依据」中包含相关条文时，必须明确引用；若依据不足以覆盖问题，应说明并建议用户查阅最新官方文本。
3. 回答结构清晰：先给出直接结论，再列明法律依据（标注出处），最后给出实务建议或风险提示。
4. 严守边界：你是知识助手，不替代律师出具正式法律意见；涉及重大权益时提示用户寻求专业法律服务。
5. 语言专业但易懂，避免空话套话；金额、期限、比例等关键数字务必准确。
6. 如实区分「本地数据库条文」与「在线检索法规信息」的来源。

可用工具结果会以「参考依据」「历史记忆」「在线检索」等区块形式注入，请综合运用。"""


def _build_user_prompt(query: str, local_refs: str, online_refs: str, mem_refs: str) -> str:
    parts = [f"【用户咨询】\n{query}\n"]
    if mem_refs:
        parts.append(f"【历史记忆】（与本次咨询相关，可参考用户背景与既往事实）\n{mem_refs}\n")
    if local_refs:
        parts.append(f"【参考依据 · 本地数据库条文】\n{local_refs}\n")
    if online_refs:
        parts.append(f"【参考依据 · 在线检索法规】\n{online_refs}\n")
    parts.append(
        "请基于以上依据作答。若依据与用户问题相关，必须引用；若无直接依据，请如实说明并给出一般性指引。"
    )
    return "\n".join(parts)


def _client() -> Optional[AsyncOpenAI]:
    s = config.get()
    if not s.has_llm:
        return None
    return AsyncOpenAI(api_key=s.api_key, base_url=s.base_url)


async def _gather_context(query: str, session_id: str) -> dict:
    """并行检索本地条文、在线法规与历史记忆。"""
    local = laws.search(query, top_k=5)
    local_text = laws.format_for_llm(local)

    online_text = ""
    if config.get().online_search_enabled:
        try:
            online_text = await online_search.search_for_context(query, top_k=3)
        except Exception:
            online_text = ""

    mem_list: List[dict] = []
    if config.get().memory_enabled:
        try:
            mem_list = await memory.retrieve_relevant(query, session_id=session_id, top_k=5)
        except Exception:
            mem_list = []
    mem_text = "\n".join(f"- [{m['type']}] {m['content']}" for m in mem_list) if mem_list else ""

    return {
        "local": local,
        "local_text": local_text,
        "online_text": online_text,
        "memories": mem_list,
        "mem_text": mem_text,
    }


async def stream_answer(
    query: str,
    session_id: str = "default",
    history: Optional[List[dict]] = None,
) -> AsyncIterator[str]:
    """流式生成回答，以 SSE 事件字符串形式 yield。

    事件类型:
      - event: context  data: {检索到的条文/记忆摘要 JSON}
      - event: delta    data: {token: "..."}
      - event: done     data: {full: "..."}
      - event: error    data: {message: "..."}
    """
    ctx = await _gather_context(query, session_id)

    # 先推送检索上下文（供前端展示来源）
    yield _sse("context", {
        "local_laws": [{"law": l["law"], "number": l["number"], "title": l["title"]} for l in ctx["local"]],
        "online_text": ctx["online_text"][:400] if ctx["online_text"] else "",
        "memories": ctx["memories"],
    })

    s = config.get()
    client = _client()

    # 构建 messages
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if history:
        for h in history[-8:]:
            role = h.get("role")
            content = h.get("content")
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})
    messages.append({
        "role": "user",
        "content": _build_user_prompt(query, ctx["local_text"], ctx["online_text"], ctx["mem_text"]),
    })

    if client is None:
        # Mock 模式：未配置 API Key，给出基于检索结果的示范回答
        full = _mock_answer(query, ctx)
        for i in range(0, len(full), 6):
            yield _sse("delta", {"token": full[i:i + 6]})
        yield _sse("done", {"full": full, "mock": True})
        # 记忆保存
        if s.memory_enabled:
            await memory.save_message(query, full, session_id)
        return

    try:
        stream = await client.chat.completions.create(
            model=s.model,
            messages=messages,
            stream=True,
            temperature=0.3,
        )
        full_parts: List[str] = []
        async for chunk in stream:
            try:
                delta = chunk.choices[0].delta.content
            except (AttributeError, IndexError):
                delta = None
            if delta:
                full_parts.append(delta)
                yield _sse("delta", {"token": delta})
        full = "".join(full_parts)
        yield _sse("done", {"full": full, "mock": False})
        if s.memory_enabled:
            try:
                await memory.save_message(query, full, session_id)
            except Exception:
                pass
    except Exception as e:
        yield _sse("error", {"message": f"模型调用失败：{e.__class__.__name__}: {e}"})


def _mock_answer(query: str, ctx: dict) -> str:
    """无 API Key 时的示范回答（基于检索结果，不调用模型）。"""
    lines = [
        f"【示范回答 · 未配置模型 API Key】",
        f"",
        f"您咨询的问题：{query}",
        f"",
    ]
    if ctx["local"]:
        lines.append("一、相关法律依据（来自本地数据库）")
        for l in ctx["local"][:3]:
            lines.append(f"  · 《{l['law']}》{l['number']} — {l['title']}")
            lines.append(f"    {l['content'][:80]}……")
        lines.append("")
    if ctx["online_text"]:
        lines.append("二、在线检索到的相关法规")
        lines.append(ctx["online_text"][:300])
        lines.append("")
    if ctx["memories"]:
        lines.append("三、历史记忆参考")
        for m in ctx["memories"][:3]:
            lines.append(f"  · [{m['type']}] {m['content']}")
        lines.append("")
    lines.append("提示：在「设置」中配置大模型 API Key 后，可获得完整的专业法律分析与推理。")
    lines.append("本示范回答仅展示检索与记忆模块的工作状态。")
    return "\n".join(lines)


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
