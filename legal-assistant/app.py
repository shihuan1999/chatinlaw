"""法智 — 法律知识助手 · 一键启动入口。

启动: python app.py  (或 ./run.sh)
访问: http://localhost:7860
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from core import config, laws, online_search, memory, agent

ROOT = Path(__file__).resolve().parent
STATIC_DIR = ROOT / "static"

app = FastAPI(title="法智 — 法律知识助手", version="1.0.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


# ---------------- 请求模型 ----------------

class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"
    history: Optional[list[dict]] = None


class SearchRequest(BaseModel):
    query: str
    top_k: int = 8


class OnlineSearchRequest(BaseModel):
    query: str
    size: int = 10


class SettingsRequest(BaseModel):
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    model: Optional[str] = None
    provider: Optional[str] = None
    embed_key: Optional[str] = None
    embed_base: Optional[str] = None
    embed_model: Optional[str] = None
    memory_enabled: Optional[bool] = None
    online_search_enabled: Optional[bool] = None
    host: Optional[str] = None
    port: Optional[int] = None


# ---------------- 页面 ----------------

@app.get("/", response_class=HTMLResponse)
async def index():
    index_html = STATIC_DIR / "index.html"
    return HTMLResponse(index_html.read_text(encoding="utf-8"))


# ---------------- 健康 & 设置 ----------------

@app.get("/api/health")
async def health():
    s = config.get()
    return {
        "ok": True,
        "name": "法智",
        "version": "1.0.0",
        "has_llm": s.has_llm,
        "has_embed": s.has_embed,
        "memory_enabled": s.memory_enabled,
        "online_search_enabled": s.online_search_enabled,
        "local_laws_count": len(laws.all_laws()),
    }


@app.get("/api/settings")
async def get_settings():
    return config.get().to_masked_dict()


@app.post("/api/settings")
async def save_settings(req: SettingsRequest):
    data = req.model_dump(exclude_none=True)
    new = config.save(data)
    config.set_settings(new)
    return {"ok": True, "settings": new.to_masked_dict()}


# ---------------- 本地条文 ----------------

@app.get("/api/laws/categories")
async def get_categories():
    return {"categories": laws.categories()}


@app.get("/api/laws")
async def list_laws(category: Optional[str] = None, limit: int = 100):
    if category:
        return {"laws": laws.by_category(category, limit)}
    return {"laws": laws.all_laws()[:limit]}


@app.post("/api/search/local")
async def search_local(req: SearchRequest):
    return {"results": laws.search(req.query, top_k=req.top_k)}


# ---------------- 在线检索 ----------------

@app.post("/api/search/online")
async def search_online(req: OnlineSearchRequest):
    res = await online_search.search_laws(req.query, size=req.size)
    return res


@app.get("/api/search/online/detail")
async def online_detail(id: str):
    return await online_search.get_detail(id)


# ---------------- 记忆 ----------------

@app.get("/api/memory/status")
async def memory_status():
    return memory.status()


@app.get("/api/memory/session")
async def memory_session(session_id: str = "default", limit: int = 30):
    return memory.list_session(session_id, limit)


@app.post("/api/memory/new-session")
async def memory_new_session():
    return {"session_id": memory.new_session()}


@app.delete("/api/memory")
async def memory_clear(session_id: Optional[str] = None):
    return memory.clear(session_id)


# ---------------- 对话（SSE 流式） ----------------

@app.post("/api/chat")
async def chat(req: ChatRequest):
    async def event_stream():
        try:
            async for chunk in agent.stream_answer(req.message, req.session_id, req.history):
                yield chunk
        except Exception as e:
            err = f"event: error\ndata: {json.dumps({'message': f'服务器错误：{e}'}, ensure_ascii=False)}\n\n"
            yield err

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ---------------- 启动 ----------------

def main():
    s = config.get()
    print("\n" + "═" * 56)
    print("  法智 · 法律知识助手  FaZhi Legal Knowledge Assistant")
    print("═" * 56)
    print(f"  本地条文 : {len(laws.all_laws())} 条")
    print(f"  在线检索 : {'已启用' if s.online_search_enabled else '已关闭'} (flk.npc.gov.cn)")
    print(f"  记忆模块 : {'已启用' if s.memory_enabled else '已关闭'} ({'向量召回' if s.has_embed else '关键词召回'})")
    print(f"  大模型   : {'已配置 (' + s.model + ')' if s.has_llm else '未配置 → 演示模式'}")
    print("─" * 56)
    print(f"  访问地址 : http://localhost:{s.port}")
    print(f"  配置文件 : {config.ENV_PATH}")
    print("═" * 56 + "\n")
    uvicorn.run(app, host=s.host, port=s.port, log_level="info")


if __name__ == "__main__":
    main()
