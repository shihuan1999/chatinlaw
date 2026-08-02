"""在线法律检索 — 国家法律法规数据库（flk.npc.gov.cn）公开接口。"""
from __future__ import annotations

import re
from typing import List, Optional

import httpx

BASE = "https://flk.npc.gov.cn/api"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://flk.npc.gov.cn/",
    "Origin": "https://flk.npc.gov.cn",
}


async def search_laws(query: str, page: int = 1, size: int = 10, timeout: float = 12.0) -> dict:
    """按标题检索法律法规列表。

    返回:
        {"ok": bool, "results": [...], "total": int, "error": str|None}
    """
    query = (query or "").strip()
    if not query:
        return {"ok": False, "results": [], "total": 0, "error": "查询不能为空"}

    params = {
        "searchType": "title;accurate",
        "sortTr": "f_bbrq_s;desc",
        "gbRq": "",
        "lbRq": "",
        "t": "",
        "lsid": "",
        "fgbt": "",
        "fgxlmc": "",
        "fgxlid": "",
        "mlid": "",
        "page": str(page),
        "pageSize": str(size),
        "sort": "f_bbrq_s;desc",
        "title": query,
    }
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=timeout) as client:
            resp = await client.get(BASE + "/", params=params)
            ctype = resp.headers.get("content-type", "")
            body = resp.text
            # 国家法律法规数据库在数据center IP / 异常请求下会返回 SPA HTML 而非 JSON
            if resp.status_code != 200 or "html" in ctype.lower() or body.lstrip().startswith("<"):
                return {
                    "ok": False, "results": [], "total": 0,
                    "error": "国家法律法规数据库暂未返回数据（可能需从国内网络访问，或被临时限流）。请稍后重试，或使用本地条文库检索。",
                }
            data = resp.json()
    except httpx.RequestError as e:
        return {"ok": False, "results": [], "total": 0, "error": f"网络请求失败：{e.__class__.__name__}"}
    except Exception as e:
        return {"ok": False, "results": [], "total": 0, "error": f"解析失败：{e}"}

    results = []
    for item in data.get("result", {}).get("data", []) or []:
        results.append({
            "id": item.get("id", ""),
            "title": item.get("title", "").replace("<em>", "").replace("</em>", ""),
            "office": item.get("office", ""),          # 发布部门
            "publish": item.get("publish", ""),        # 发布号
            "type": item.get("type", ""),              # 类型
            "status": item.get("status", ""),          # 状态
            "publishDate": item.get("publishDate", ""),
            "effectDate": item.get("effectDate", ""),
            "expiryDate": item.get("expiryDate", ""),
        })
    total = data.get("result", {}).get("totalRecords", len(results))
    return {"ok": True, "results": results, "total": total, "error": None}


async def get_detail(law_id: str, timeout: float = 12.0) -> dict:
    """获取单部法律法规详情（含正文）。"""
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=timeout) as client:
            resp = await client.get(BASE + "/detail", params={"id": law_id})
            data = resp.json()
    except httpx.RequestError as e:
        return {"ok": False, "content": "", "error": f"网络请求失败：{e.__class__.__name__}"}
    except Exception as e:
        return {"ok": False, "content": "", "error": f"解析失败：{e}"}

    body = ""
    # 正文可能在 body 或 contentList
    if isinstance(data.get("result"), dict):
        result = data["result"]
        body = result.get("body", "") or ""
        if not body and result.get("contentList"):
            try:
                body = "\n".join(c.get("content", "") for c in result["contentList"])
            except Exception:
                body = ""
        # 清理 HTML
        body = _strip_html(body)
        title = result.get("title", "")
        return {
            "ok": True,
            "title": title,
            "content": body[:8000],  # 截断防止过长
            "office": result.get("office", ""),
            "publishDate": result.get("publishDate", ""),
            "effectDate": result.get("effectDate", ""),
            "error": None,
        }
    return {"ok": False, "content": "", "error": "未找到详情"}


def _strip_html(html: str) -> str:
    if not html:
        return ""
    text = re.sub(r"<br\s*/?>", "\n", html, flags=re.I)
    text = re.sub(r"</p\s*>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"&nbsp;", " ", text)
    text = re.sub(r"&amp;", "&", text)
    text = re.sub(r"&lt;", "<", text)
    text = re.sub(r"&gt;", ">", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


async def search_for_context(query: str, top_k: int = 3) -> str:
    """检索并返回可注入 Prompt 的在线条文摘要。失败时返回空串。"""
    res = await search_laws(query, size=top_k)
    if not res["ok"] or not res["results"]:
        return ""
    lines = []
    for item in res["results"][:top_k]:
        lines.append(
            f"《{item['title']}》（{item.get('office','')}，{item.get('publishDate','')}，"
            f"状态：{item.get('status','')}）"
        )
    return "在线检索到相关法规：\n" + "\n".join(lines)
