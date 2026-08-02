/* ============================================================
   法智 · 法律知识助手 — 前端逻辑
   ============================================================ */

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

const state = {
  sessionId: "default",
  streaming: false,
  history: [],
  categories: [],
  activeCat: null,
};

/* ---------- 工具 ---------- */
function toast(msg, type = "") {
  const wrap = $("#toastWrap");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  wrap.appendChild(el);
  setTimeout(() => {
    el.classList.add("out");
    setTimeout(() => el.remove(), 350);
  }, 3200);
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

/* 极简 Markdown 渲染（适配法律回答） */
function renderMarkdown(md) {
  let t = escapeHtml(md);
  // 代码块
  t = t.replace(/```([\s\S]*?)```/g, (_, c) => `<pre class="md-pre"><code>${c.trim()}</code></pre>`);
  // 行内代码
  t = t.replace(/`([^`\n]+)`/g, '<code>$1</code>');
  // 标题
  t = t.replace(/^###\s+(.+)$/gm, '<h3>$1</h3>');
  t = t.replace(/^##\s+(.+)$/gm, '<h3>$1</h3>');
  t = t.replace(/^#\s+(.+)$/gm, '<h3>$1</h3>');
  // 引用
  t = t.replace(/^&gt;\s?(.+)$/gm, '<blockquote>$1</blockquote>');
  // 粗体
  t = t.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
  // 无序列表
  const lines = t.split("\n");
  let html = [], inUl = false, inOl = false;
  for (let line of lines) {
    const ul = line.match(/^[-•]\s+(.*)$/);
    const ol = line.match(/^\d+[.、)]\s+(.*)$/);
    if (ul) {
      if (inOl) { html.push("</ol>"); inOl = false; }
      if (!inUl) { html.push("<ul>"); inUl = true; }
      html.push(`<li>${ul[1]}</li>`);
    } else if (ol) {
      if (inUl) { html.push("</ul>"); inUl = false; }
      if (!inOl) { html.push("<ol>"); inOl = true; }
      html.push(`<li>${ol[1]}</li>`);
    } else {
      if (inUl) { html.push("</ul>"); inUl = false; }
      if (inOl) { html.push("</ol>"); inOl = false; }
      if (line.trim()) html.push(`<p>${line}</p>`);
    }
  }
  if (inUl) html.push("</ul>");
  if (inOl) html.push("</ol>");
  return html.join("\n");
}

/* ---------- 导航 ---------- */
function initNav() {
  $$(".nav-item").forEach(btn => {
    btn.addEventListener("click", () => {
      const view = btn.dataset.view;
      $$(".nav-item").forEach(b => b.classList.toggle("active", b === btn));
      $$(".view").forEach(v => v.classList.toggle("active", v.id === `view-${view}`));
      if (view === "memory") loadMemory();
      if (view === "laws") loadCategories();
      if (view === "settings") loadSettings();
    });
  });
}

/* ---------- 状态检测 ---------- */
async function checkHealth() {
  try {
    const r = await fetch("/api/health");
    const d = await r.json();
    const dot = $("#statusDot"), text = $("#statusText");
    if (d.has_llm) {
      dot.className = "status-dot ok";
      text.textContent = `已就绪 · ${d.model || d.has_llm}`;
    } else {
      dot.className = "status-dot demo";
      text.textContent = "演示模式";
    }
    $("#localLawCount") && ($("#localLawCount").textContent = `${d.local_laws_count} 条`);
  } catch (e) {
    $("#statusDot").className = "status-dot";
    $("#statusText").textContent = "服务未连接";
  }
}

/* ---------- 咨询：SSE 流式 ---------- */
function appendMsg(role, content = "", opts = {}) {
  const wrap = $("#chatMessages");
  const el = document.createElement("div");
  el.className = `msg ${role}`;
  const roleLabel = role === "user" ? "You · 问" : "法智 · 答";
  el.innerHTML = `
    <div class="msg-role"><span class="role-mark"></span>${roleLabel}</div>
    <div class="msg-bubble${opts.mock ? " mock" : ""}${opts.streaming ? " streaming-caret" : ""}">${content}</div>`;
  wrap.appendChild(el);
  const scroll = $("#chatScroll");
  scroll.scrollTop = scroll.scrollHeight;
  return el.querySelector(".msg-bubble");
}

function renderContext(ctx) {
  const body = $("#ctxBody");
  let html = "";
  if (ctx.local_laws && ctx.local_laws.length) {
    html += `<div class="ctx-block"><div class="ctx-block-title">本地条文 · ${ctx.local_laws.length}</div>`;
    ctx.local_laws.forEach(l => {
      html += `<div class="law-ref">
        <div class="law-ref-law">${escapeHtml(l.law)}</div>
        <div class="law-ref-title">${escapeHtml(l.title)}</div>
        <span class="law-ref-num">${escapeHtml(l.number)}</span>
      </div>`;
    });
    html += "</div>";
  }
  if (ctx.online_text) {
    html += `<div class="ctx-block"><div class="ctx-block-title">在线法规</div>
      <p class="mem-ref" style="white-space:pre-wrap">${escapeHtml(ctx.online_text)}</p></div>`;
  }
  if (ctx.memories && ctx.memories.length) {
    html += `<div class="ctx-block"><div class="ctx-block-title">历史记忆 · ${ctx.memories.length}</div>`;
    ctx.memories.forEach(m => {
      html += `<p class="mem-ref"><span class="mem-ref-type">${escapeHtml(m.type)}</span>${escapeHtml(m.content)}</p>`;
    });
    html += "</div>";
  }
  body.innerHTML = html || `<p class="ctx-empty">本次咨询未检索到直接相关依据。</p>`;
}

async function sendMessage(text) {
  if (state.streaming || !text.trim()) return;
  state.streaming = true;
  $("#sendBtn").disabled = true;
  $("#chatEmpty").style.display = "none";

  appendMsg("user", escapeHtml(text));
  state.history.push({ role: "user", content: text });

  const bubble = appendMsg("bot", "", { streaming: true });
  let full = "";

  try {
    const resp = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text, session_id: state.sessionId, history: state.history.slice(-10) }),
    });

    const reader = resp.body.getReader();
    const dec = new TextDecoder();
    let buf = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      const parts = buf.split("\n\n");
      buf = parts.pop();
      for (const part of parts) {
        const ev = (part.match(/^event: (.+)$/m) || [])[1];
        const dataStr = (part.match(/^data: (.+)$/m) || [])[1];
        if (!dataStr) continue;
        let data;
        try { data = JSON.parse(dataStr); } catch { continue; }

        if (ev === "context") renderContext(data);
        else if (ev === "delta") {
          full += data.token;
          bubble.innerHTML = renderMarkdown(full);
          $("#chatScroll").scrollTop = $("#chatScroll").scrollHeight;
        } else if (ev === "done") {
          bubble.classList.remove("streaming-caret");
          if (data.mock) bubble.classList.add("mock");
          bubble.innerHTML = renderMarkdown(data.full || full);
          state.history.push({ role: "assistant", content: data.full || full });
        } else if (ev === "error") {
          bubble.classList.remove("streaming-caret");
          bubble.innerHTML = `<blockquote>⚠ ${escapeHtml(data.message)}</blockquote>`;
        }
      }
    }
    if (!bubble.innerHTML) {
      bubble.classList.remove("streaming-caret");
      bubble.innerHTML = `<blockquote>未收到响应。</blockquote>`;
    }
  } catch (e) {
    bubble.classList.remove("streaming-caret");
    bubble.innerHTML = `<blockquote>⚠ 请求失败：${escapeHtml(e.message)}</blockquote>`;
  } finally {
    state.streaming = false;
    $("#sendBtn").disabled = false;
    $("#chatScroll").scrollTop = $("#chatScroll").scrollHeight;
  }
}

function initChat() {
  const input = $("#chatInput");
  const btn = $("#sendBtn");

  const autoGrow = () => {
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 160) + "px";
    btn.disabled = state.streaming || !input.value.trim();
  };
  input.addEventListener("input", autoGrow);
  input.addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      const v = input.value.trim();
      if (v) { sendMessage(v); input.value = ""; autoGrow(); }
    }
  });
  btn.addEventListener("click", () => {
    const v = input.value.trim();
    if (v) { sendMessage(v); input.value = ""; autoGrow(); }
  });

  $$(".suggest-chip").forEach(chip => {
    chip.addEventListener("click", () => {
      input.value = chip.dataset.q;
      autoGrow();
      sendMessage(chip.dataset.q);
      input.value = "";
      autoGrow();
    });
  });

  $("#newSessionBtn").addEventListener("click", async () => {
    if (state.streaming) return toast("请等待当前回答结束", "err");
    try {
      const r = await fetch("/api/memory/new-session", { method: "POST" });
      const d = await r.json();
      state.sessionId = d.session_id;
      state.history = [];
      $("#chatMessages").innerHTML = "";
      $("#chatEmpty").style.display = "";
      $("#ctxBody").innerHTML = `<p class="ctx-empty">每次咨询，法智会在此处列出引用的法律条文与历史记忆。</p>`;
      toast(`新会话已开启 · ${d.session_id}`, "ok");
    } catch (e) { toast("开启新会话失败", "err"); }
  });
}

/* ---------- 法典视图 ---------- */
async function loadCategories() {
  if (state.categories.length) { renderCategories(); return; }
  try {
    const r = await fetch("/api/laws/categories");
    const d = await r.json();
    state.categories = d.categories || [];
    renderCategories();
  } catch {}
}
function renderCategories() {
  const wrap = $("#catChips");
  wrap.innerHTML = `<button class="cat-chip ${!state.activeCat ? "active" : ""}" data-cat="">全部<span class="chip-count">${state.categories.reduce((s, c) => s + c.count, 0)}</span></button>`
    + state.categories.map(c => `<button class="cat-chip ${state.activeCat === c.category ? "active" : ""}" data-cat="${escapeHtml(c.category)}">${escapeHtml(c.category)}<span class="chip-count">${c.count}</span></button>`).join("");
  $$(".cat-chip", wrap).forEach(ch => ch.addEventListener("click", () => {
    state.activeCat = ch.dataset.cat || null;
    renderCategories();
    loadLocalLawsByCat();
  }));
}
async function loadLocalLawsByCat() {
  const list = $("#localLawsList");
  list.innerHTML = `<p class="laws-empty">加载中……</p>`;
  try {
    const url = state.activeCat ? `/api/laws?category=${encodeURIComponent(state.activeCat)}` : "/api/laws?limit=100";
    const r = await fetch(url);
    const d = await r.json();
    renderLocalLaws(d.laws || []);
  } catch { list.innerHTML = `<p class="laws-empty">加载失败</p>`; }
}
function renderLocalLaws(laws) {
  const list = $("#localLawsList");
  if (!laws.length) { list.innerHTML = `<p class="laws-empty">无相关条文</p>`; return; }
  list.innerHTML = laws.map(l => `
    <div class="law-card">
      <div class="law-card-head">
        <span class="law-card-law">${escapeHtml(l.law)}</span>
        <span class="law-card-num">${escapeHtml(l.number)}</span>
      </div>
      <div class="law-card-title">${escapeHtml(l.title)}</div>
      <div class="law-card-content">${escapeHtml(l.content)}</div>
      ${l.tags && l.tags.length ? `<div class="law-card-tags">${l.tags.map(t => `<span class="law-card-tag">${escapeHtml(t)}</span>`).join("")}</div>` : ""}
    </div>`).join("");
}
async function searchLocal(q) {
  const list = $("#localLawsList");
  if (!q.trim()) { loadLocalLawsByCat(); return; }
  list.innerHTML = `<p class="laws-empty">检索中……</p>`;
  try {
    const r = await fetch("/api/search/local", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ query: q, top_k: 12 }) });
    const d = await r.json();
    renderLocalLaws(d.results || []);
  } catch { list.innerHTML = `<p class="laws-empty">检索失败</p>`; }
}
async function searchOnline(q) {
  const list = $("#onlineLawsList");
  if (!q.trim()) return;
  list.innerHTML = `<p class="laws-empty">正在检索国家法律法规数据库……</p>`;
  try {
    const r = await fetch("/api/search/online", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ query: q, size: 12 }) });
    const d = await r.json();
    if (!d.ok) { list.innerHTML = `<p class="laws-empty">${escapeHtml(d.error || "检索失败")}</p>`; return; }
    if (!d.results.length) { list.innerHTML = `<p class="laws-empty">未检索到相关法规</p>`; return; }
    list.innerHTML = d.results.map(l => {
      const statusCls = l.status && l.status.includes("有效") ? "valid" : "invalid";
      return `<div class="online-card">
        <div class="online-card-title">${escapeHtml(l.title)}</div>
        <div class="online-card-meta">
          ${l.type ? `<span><span class="meta-label">类型:</span>${escapeHtml(l.type)}</span>` : ""}
          ${l.office ? `<span><span class="meta-label">发布:</span>${escapeHtml(l.office)}</span>` : ""}
          ${l.publishDate ? `<span><span class="meta-label">公布:</span>${escapeHtml(l.publishDate)}</span>` : ""}
          ${l.effectDate ? `<span><span class="meta-label">施行:</span>${escapeHtml(l.effectDate)}</span>` : ""}
          ${l.status ? `<span class="online-status ${statusCls}">${escapeHtml(l.status)}</span>` : ""}
        </div>
      </div>`;
    }).join("");
  } catch (e) { list.innerHTML = `<p class="laws-empty">检索失败：${escapeHtml(e.message)}</p>`; }
}
function initLaws() {
  $("#localSearchBtn").addEventListener("click", () => searchLocal($("#localSearchInput").value));
  $("#localSearchInput").addEventListener("keydown", e => { if (e.key === "Enter") searchLocal(e.target.value); });
  $("#onlineSearchBtn").addEventListener("click", () => searchOnline($("#onlineSearchInput").value));
  $("#onlineSearchInput").addEventListener("keydown", e => { if (e.key === "Enter") searchOnline(e.target.value); });
}

/* ---------- 记忆视图 ---------- */
async function loadMemory() {
  try {
    const [s, sess] = await Promise.all([
      fetch("/api/memory/status").then(r => r.json()),
      fetch(`/api/memory/session?session_id=${encodeURIComponent(state.sessionId)}&limit=30`).then(r => r.json()),
    ]);
    $("#memUserProfile").textContent = s.by_type.user_profile || 0;
    $("#memSemantic").textContent = s.by_type.semantic || 0;
    $("#memEpisodic").textContent = s.by_type.episodic || 0;
    $("#memVariable").textContent = s.by_type.variable || 0;
    $("#memSummary").textContent = s.by_type.summary || 0;
    $("#memMode").textContent = s.retrieval_mode === "embedding" ? "向量召回" : "关键词召回";
    $("#memMode").className = "mem-meta-val" + (s.retrieval_mode === "embedding" ? " embed" : "");
    $("#memSessions").textContent = s.sessions;
    $("#memMsgs").textContent = s.total_messages;
    $("#memTotal").textContent = s.total_memories;
    $("#memSessionId").textContent = state.sessionId;

    const tl = $("#memTimeline");
    if (!sess.memories || !sess.memories.length) {
      tl.innerHTML = `<p class="laws-empty">本会话尚无记忆记录。开始一次咨询，法智会自动抽取并管理五类记忆。</p>`;
      return;
    }
    tl.innerHTML = sess.memories.map(m => {
      const t = new Date((m.ts || 0) * 1000);
      const ts = `${String(t.getHours()).padStart(2, "0")}:${String(t.getMinutes()).padStart(2, "0")}:${String(t.getSeconds()).padStart(2, "0")}`;
      return `<div class="mem-item" data-type="${escapeHtml(m.type)}">
        <span class="mem-item-type">${escapeHtml(m.type)}</span>
        <span class="mem-item-content">${escapeHtml(m.content)}</span>
        <span class="mem-item-time">${ts}</span>
      </div>`;
    }).join("");
  } catch (e) { toast("记忆加载失败", "err"); }
}
function initMemory() {
  $("#clearMemoryBtn").addEventListener("click", async () => {
    if (!confirm("确认清空全部记忆？此操作不可撤销。")) return;
    try {
      await fetch(`/api/memory?session_id=${encodeURIComponent(state.sessionId)}`, { method: "DELETE" });
      toast("本会话记忆已清空", "ok");
      loadMemory();
    } catch { toast("清空失败", "err"); }
  });
}

/* ---------- 设置视图 ---------- */
async function loadSettings() {
  try {
    const r = await fetch("/api/settings");
    const d = await r.json();
    $("#setApiKey").value = d.api_key || "";
    $("#setBaseUrl").value = d.base_url || "";
    $("#setModel").value = d.model || "";
    $("#setProvider").value = d.provider || "openai";
    $("#setEmbedKey").value = d.embed_key || "";
    $("#setEmbedBase").value = d.embed_base || "";
    $("#setEmbedModel").value = d.embed_model || "";
    $("#setMemory").checked = !!d.memory_enabled;
    $("#setOnline").checked = !!d.online_search_enabled;
    $("#setHost").value = d.host || "0.0.0.0";
    $("#setPort").value = d.port || 7860;
  } catch { toast("配置加载失败", "err"); }
}
function initSettings() {
  $$(".quick-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      $("#setProvider").value = btn.dataset.provider;
      $("#setBaseUrl").value = btn.dataset.base;
      $("#setModel").value = btn.dataset.model;
      if (!$("#setApiKey").value) $("#setApiKey").focus();
      toast(`已填入 ${btn.textContent} 默认配置，请补充 API Key`, "");
    });
  });

  $("#saveSettingsBtn").addEventListener("click", async () => {
    const payload = {
      api_key: $("#setApiKey").value,
      base_url: $("#setBaseUrl").value,
      model: $("#setModel").value,
      provider: $("#setProvider").value,
      embed_key: $("#setEmbedKey").value,
      embed_base: $("#setEmbedBase").value,
      embed_model: $("#setEmbedModel").value,
      memory_enabled: $("#setMemory").checked,
      online_search_enabled: $("#setOnline").checked,
      host: $("#setHost").value,
      port: parseInt($("#setPort").value) || 7860,
    };
    const status = $("#settingsStatus");
    try {
      const r = await fetch("/api/settings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      const d = await r.json();
      if (d.ok) {
        status.className = "settings-status show ok";
        status.textContent = "配置已保存并即时生效。";
        toast("配置已保存", "ok");
        checkHealth();
        setTimeout(() => status.classList.remove("show"), 4000);
      } else throw new Error("保存失败");
    } catch (e) {
      status.className = "settings-status show err";
      status.textContent = `保存失败：${e.message}`;
    }
  });
}

/* ---------- 启动 ---------- */
window.addEventListener("DOMContentLoaded", () => {
  initNav();
  initChat();
  initLaws();
  initMemory();
  initSettings();
  checkHealth();
});
