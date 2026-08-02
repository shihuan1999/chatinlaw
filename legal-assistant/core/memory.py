"""记忆模块 — 轻量级文件存储，五类记忆自动抽取与检索。

五类记忆（参考 JiuwenMemory 设计）：
  - user_profile   用户画像（身份、偏好）
  - semantic       语义记忆（涉及的法律知识点）
  - episodic       情景记忆（具体咨询事件）
  - variable       变量记忆（金额、日期、地点等关键事实）
  - summary        会话摘要

检索策略：配置了 Embedding 时使用语义向量召回，否则退化为关键词加权匹配。
"""
from __future__ import annotations

import json
import re
import time
import uuid
from pathlib import Path
from typing import List, Optional

import httpx

from . import config

MEMORY_PATH = Path(__file__).resolve().parent.parent / "data" / "memory.json"

MEMORY_TYPES = ["user_profile", "semantic", "episodic", "variable", "summary"]


def _load() -> dict:
    if not MEMORY_PATH.exists():
        return {"sessions": {}}
    try:
        return json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"sessions": {}}


def _save(data: dict) -> None:
    MEMORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    MEMORY_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------- Embedding ----------

async def _embed(text: str) -> Optional[List[float]]:
    s = config.get()
    if not s.has_embed:
        return None
    base = s.embed_base or s.base_url
    model = s.embed_model or "text-embedding-3-small"
    key = s.embed_key or s.api_key
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                f"{base.rstrip('/')}/embeddings",
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                json={"input": text[:8000], "model": model},
            )
            resp.raise_for_status()
            return resp.json()["data"][0]["embedding"]
    except Exception:
        return None


def _cosine(a: List[float], b: List[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(y * y for y in b) ** 0.5
    return dot / (na * nb + 1e-9)


def _kw_score(text: str, query: str) -> float:
    if not query:
        return 0.0
    t = text.lower()
    q = query.lower()
    score = 0.0
    if q in t:
        score += 3.0
    for w in re.split(r"[\s,，。、；;:：()（）]+", q):
        if len(w) >= 2 and w in t:
            score += 1.0
    return score


# ---------- 记忆抽取（启发式） ----------

_VAR_PATTERN = re.compile(
    r"(金额|工资|月薪|赔偿|赔偿金|欠款|借款|租金|费用|年限|期限|时间|日期|地点|地址|公司|单位)"
    r"[是为约：:]\s*([^\s，。、；;]{1,40})"
)
_PROFILE_PATTERN = re.compile(
    r"我是(一名|一个)?\s*([^\s，。、；;]{2,20})"
)


def extract_memories(user_message: str) -> List[dict]:
    """从用户消息中启发式抽取记忆条目。"""
    out: List[dict] = []
    ts = time.time()
    # 情景记忆：每条用户消息本身即一个情景
    out.append({"type": "episodic", "content": user_message[:500], "ts": ts})
    # 用户画像
    m = _PROFILE_PATTERN.search(user_message)
    if m:
        out.append({"type": "user_profile", "content": f"用户身份/背景：{m.group(0)}", "ts": ts})
    # 变量记忆
    for vm in _VAR_PATTERN.finditer(user_message):
        out.append({"type": "variable", "content": f"{vm.group(1)}：{vm.group(2)}", "ts": ts})
    return out


# ---------- 公共 API ----------

async def save_message(user_message: str, assistant_response: str, session_id: str = "default") -> dict:
    """保存一轮对话并抽取记忆。返回本轮抽取到的记忆条目数。"""
    data = _load()
    sessions = data.setdefault("sessions", {})
    sess = sessions.setdefault(session_id, {"messages": [], "extracted": []})
    ts = time.time()
    sess["messages"].append({"role": "user", "content": user_message, "ts": ts})
    sess["messages"].append({"role": "assistant", "content": assistant_response, "ts": ts})

    extracted = extract_memories(user_message)
    # 语义记忆：从用户消息中提取法律关键词作为语义点（简化）
    law_kw = re.findall(r"(合同|离婚|继承|侵权|工伤|劳动|诈骗|盗窃|交通事故|消费|物业|租赁|借款|赔偿|违约)",
                        user_message)
    seen = set()
    for kw in law_kw:
        if kw not in seen:
            seen.add(kw)
            extracted.append({"type": "semantic", "content": f"咨询涉及法律主题：{kw}", "ts": ts})

    # 为每条记忆生成 embedding（若可用）
    for mem in extracted:
        mem["embedding"] = await _embed(mem["content"])

    sess["extracted"].extend(extracted)
    # 限制存储量
    if len(sess["extracted"]) > 500:
        sess["extracted"] = sess["extracted"][-500:]
    _save(data)
    return {"saved": len(extracted), "types": [m["type"] for m in extracted]}


async def retrieve_relevant(query: str, session_id: str = "default", top_k: int = 5) -> List[dict]:
    """检索与当前查询相关的历史记忆。"""
    data = _load()
    sess = data.get("sessions", {}).get(session_id)
    if not sess or not sess.get("extracted"):
        return []

    memories = sess["extracted"]
    q_emb = await _embed(query)

    scored = []
    for mem in memories:
        if q_emb and mem.get("embedding"):
            sc = _cosine(q_emb, mem["embedding"])
        else:
            sc = _kw_score(mem["content"], query)
        scored.append((sc, mem))
    scored.sort(key=lambda x: -x[0])
    out = []
    for sc, mem in scored[:top_k]:
        if sc <= 0:
            break
        out.append({
            "type": mem["type"],
            "content": mem["content"],
            "score": round(float(sc), 4),
        })
    return out


def status() -> dict:
    data = _load()
    sessions = data.get("sessions", {})
    total_msgs = sum(len(s.get("messages", [])) for s in sessions.values())
    type_counts: dict[str, int] = {t: 0 for t in MEMORY_TYPES}
    total_mems = 0
    for s in sessions.values():
        for m in s.get("extracted", []):
            type_counts[m["type"]] = type_counts.get(m["type"], 0) + 1
            total_mems += 1
    return {
        "enabled": config.get().memory_enabled,
        "has_embed": config.get().has_embed,
        "sessions": len(sessions),
        "total_messages": total_msgs,
        "total_memories": total_mems,
        "by_type": type_counts,
        "retrieval_mode": "embedding" if config.get().has_embed else "keyword",
    }


def list_session(session_id: str = "default", limit: int = 20) -> dict:
    data = _load()
    sess = data.get("sessions", {}).get(session_id, {"messages": [], "extracted": []})
    msgs = sess.get("messages", [])[-limit:]
    extracted = sess.get("extracted", [])[-limit:]
    return {
        "messages": msgs,
        "memories": [{"type": m["type"], "content": m["content"], "ts": m.get("ts")} for m in extracted],
    }


def clear(session_id: Optional[str] = None) -> dict:
    data = _load()
    if session_id:
        data.get("sessions", {}).pop(session_id, None)
    else:
        data["sessions"] = {}
    _save(data)
    return {"cleared": session_id or "all"}


def new_session() -> str:
    return uuid.uuid4().hex[:12]
