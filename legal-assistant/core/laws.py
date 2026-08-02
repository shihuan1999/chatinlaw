"""本地法律条文数据库检索。"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import List

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "laws.json"

# 中文数字 -> 阿拉伯数字，用于条文序号模糊匹配
CN_NUM = {
    "零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
    "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
}
UNIT = {"百": 100, "千": 1000}


def cn2num(s: str) -> int:
    """简易中文数字转 int，支持『第三十六条』『第一百零七十九条』等。"""
    digits = re.findall(r"[\u4e00-\u9fff]", s)
    if not digits:
        return -1
    total, cur = 0, 0
    for ch in digits:
        if ch in CN_NUM:
            cur = CN_NUM[ch]
        elif ch in UNIT:
            cur = (cur or 1) * UNIT[ch]
            total += cur
            cur = 0
        elif ch in ("第", "条", "章", "编", "节"):
            continue
    total += cur
    return total


@lru_cache(maxsize=1)
def load_db() -> dict:
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def all_laws() -> List[dict]:
    return load_db().get("laws", [])


def categories() -> List[dict]:
    """返回分类统计。"""
    counts: dict[str, int] = {}
    for law in all_laws():
        counts[law["category"]] = counts.get(law["category"], 0) + 1
    return [{"category": k, "count": v} for k, v in sorted(counts.items(), key=lambda x: -x[1])]


def _score(law: dict, query: str) -> float:
    q = query.strip().lower()
    if not q:
        return 0.0
    haystack = " ".join([
        law.get("law", ""), law.get("category", ""), law.get("number", ""),
        law.get("title", ""), law.get("article", ""), law.get("content", ""),
        " ".join(law.get("tags", [])),
    ]).lower()
    score = 0.0
    # 整句子串命中权重最高
    if q in haystack:
        score += 5.0
    # 关键词分词命中
    keywords = [w for w in re.split(r"[\s,，。、；;:：()（）]+", q) if len(w) >= 1]
    for kw in keywords:
        if kw in haystack:
            score += 1.0
        if kw in law.get("title", "").lower():
            score += 1.5
        if kw in law.get("number", "").lower():
            score += 1.5
        if kw in " ".join(law.get("tags", [])).lower():
            score += 1.2
    # 中文数字条文号匹配：『第三十六条』『36条』
    qnum = cn2num(q)
    if qnum > 0:
        lawnum = cn2num(law.get("number", ""))
        if lawnum == qnum:
            score += 3.0
    return score


def search(query: str, top_k: int = 6) -> List[dict]:
    """按相关度返回本地条文。"""
    laws = all_laws()
    scored = [(_score(l, query), l) for l in laws]
    scored = [s for s in scored if s[0] > 0]
    scored.sort(key=lambda x: -x[0])
    return [l for _, l in scored[:top_k]]


def by_category(category: str, limit: int = 50) -> List[dict]:
    return [l for l in all_laws() if l["category"] == category][:limit]


def format_for_llm(laws: List[dict]) -> str:
    """格式化为可注入 Prompt 的参考条文文本。"""
    if not laws:
        return "（本地数据库未检索到直接相关条文）"
    lines = []
    for l in laws:
        lines.append(
            f"【{l['law']} · {l['number']}】{l['title']}\n{l['content']}"
        )
    return "\n\n".join(lines)
