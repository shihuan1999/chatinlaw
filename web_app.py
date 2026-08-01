"""
openJiuwen Demos - Web 可视化界面

基于 Gradio 构建，在页面上填入 API Key 即可选择并运行所有 Demo。
用法:
    python web_app.py            # 启动 Web 服务 (默认 http://localhost:7860)
    python web_app.py --port 8080 # 指定端口
    python web_app.py --share     # 创建公网临时链接
"""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import importlib.util
import io
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

# ============================================================
# Provider 预设
# ============================================================
PROVIDERS = {
    "SiliconFlow": {"base": "https://api.siliconflow.cn/v1", "model": "Qwen/Qwen2.5-7B-Instruct"},
    "DashScope":   {"base": "https://dashscope.aliyuncs.com/compatible-mode/v1", "model": "qwen-turbo"},
    "DeepSeek":    {"base": "https://api.deepseek.com/v1", "model": "deepseek-chat"},
    "OpenAI":      {"base": "https://api.openai.com/v1", "model": "gpt-4o-mini"},
    "OpenRouter":  {"base": "https://openrouter.ai/api/v1", "model": "openai/gpt-4o-mini"},
}

# ============================================================
# 动态加载 Demo 模块 (目录名含数字，无法直接 import)
# ============================================================
_demo_modules: dict[int, object] = {}


def _load_demo_modules() -> None:
    demo_paths = {
        1: ROOT / "demos/01-simple-chat-agent/run.py",
        2: ROOT / "demos/02-tool-calling-react/run.py",
        3: ROOT / "demos/03-workflow-orchestration/run.py",
        4: ROOT / "demos/04-multi-agent-collaboration/run.py",
        5: ROOT / "demos/05-memory-enhanced-agent/run.py",
    }
    for num, path in demo_paths.items():
        mod_name = f"_demo_{num}"
        spec = importlib.util.spec_from_file_location(mod_name, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[mod_name] = mod
        spec.loader.exec_module(mod)
        _demo_modules[num] = mod


_load_demo_modules()

from common.config import load_config  # noqa: E402

# ============================================================
# 环境变量注入
# ============================================================


def _set_env(
    api_key: str,
    provider: str,
    model_name: str,
    api_base: str,
    embed_key: str,
    strong_model: str,
    strong_key: str,
) -> None:
    os.environ["MODEL_PROVIDER"] = provider
    os.environ["MODEL_API_BASE"] = api_base
    os.environ["MODEL_API_KEY"] = api_key
    os.environ["MODEL_NAME"] = model_name
    if embed_key:
        os.environ["EMBED_PROVIDER"] = provider
        os.environ["EMBED_API_BASE"] = api_base
        os.environ["EMBED_API_KEY"] = embed_key
        os.environ["EMBED_MODEL_NAME"] = "BAAI/bge-m3"
    if strong_model and strong_key:
        os.environ["STRONG_MODEL_PROVIDER"] = provider
        os.environ["STRONG_MODEL_API_BASE"] = api_base
        os.environ["STRONG_MODEL_API_KEY"] = strong_key
        os.environ["STRONG_MODEL_NAME"] = strong_model


def _make_config(mock: bool):
    return load_config(mock_mode=mock)


# ============================================================
# Demo 执行器
# ============================================================


def _execute(demo_num: int, mock: bool, **kwargs) -> str:
    """同步包装: 设置环境 -> 加载配置 -> 执行 demo -> 捕获 stdout"""
    cfg = _make_config(mock)
    mod = _demo_modules[demo_num]

    stdout_buf = io.StringIO()
    with contextlib.redirect_stdout(stdout_buf):
        try:
            if demo_num == 1:
                result = asyncio.run(mod.run_chat(cfg, kwargs["query"]))
            elif demo_num == 2:
                from common.mock_tools import get_default_tools
                result = asyncio.run(mod.run_react(cfg, kwargs["query"], get_default_tools()))
            elif demo_num == 3:
                result = asyncio.run(mod.run_workflow(cfg, kwargs["text"]))
            elif demo_num == 4:
                result = asyncio.run(mod.run_team(cfg, kwargs["topic"], kwargs["max_rounds"]))
            elif demo_num == 5:
                result = asyncio.run(
                    mod.run_memory(cfg, kwargs["user_id"], kwargs["scope_id"], kwargs["rounds"])
                )
            else:
                result = "未知 Demo"
        except Exception as e:
            result = f"运行出错: {e}\n\n请检查:\n1. API Key 是否正确\n2. openjiuwen 是否已安装 (pip install -U openjiuwen)\n3. 网络是否可访问模型 API"

    logs = stdout_buf.getvalue().strip()
    return f"{logs}\n\n{'='*60}\n结果:\n{'='*60}\n{result}" if logs else str(result)


# ============================================================
# 各 Demo 的 Gradio 回调
# ============================================================


def run_demo1(api_key, provider, model_name, api_base, embed_key, strong_model, strong_key, mock, query):
    if not mock and not api_key.strip():
        return "请先输入 API Key，或勾选 Mock 模式。"
    _set_env(api_key, provider, model_name, api_base, embed_key, strong_model, strong_key)
    return _execute(1, mock, query=query)


def run_demo2(api_key, provider, model_name, api_base, embed_key, strong_model, strong_key, mock, query):
    if not mock and not api_key.strip():
        return "请先输入 API Key，或勾选 Mock 模式。"
    _set_env(api_key, provider, model_name, api_base, embed_key, strong_model, strong_key)
    return _execute(2, mock, query=query)


def run_demo3(api_key, provider, model_name, api_base, embed_key, strong_model, strong_key, mock, text):
    if not mock and not api_key.strip():
        return "请先输入 API Key，或勾选 Mock 模式。"
    _set_env(api_key, provider, model_name, api_base, embed_key, strong_model, strong_key)
    return _execute(3, mock, text=text)


def run_demo4(api_key, provider, model_name, api_base, embed_key, strong_model, strong_key, mock, topic, max_rounds):
    if not mock and not api_key.strip():
        return "请先输入 API Key，或勾选 Mock 模式。"
    _set_env(api_key, provider, model_name, api_base, embed_key, strong_model, strong_key)
    return _execute(4, mock, topic=topic, max_rounds=max_rounds)


def run_demo5(api_key, provider, model_name, api_base, embed_key, strong_model, strong_key, mock, user_id, scope_id, rounds):
    if not mock and not api_key.strip():
        return "请先输入 API Key，或勾选 Mock 模式。"
    if not mock and not embed_key.strip():
        return "Demo 5 真实模式需要 Embedding API Key（用于向量化记忆）。请填写 Embedding Key 或勾选 Mock 模式。"
    _set_env(api_key, provider, model_name, api_base, embed_key, strong_model, strong_key)
    return _execute(5, mock, user_id=user_id, scope_id=scope_id, rounds=rounds)


# ============================================================
# Provider 联动
# ============================================================


def on_provider_change(provider):
    info = PROVIDERS.get(provider, {})
    return gr.update(value=info.get("base", "")), gr.update(value=info.get("model", ""))


# ============================================================
# 构建 Gradio 界面
# ============================================================

DEFAULT_TEXT_DEMO3 = (
    "人工智能正在深刻改变软件开发行业。大语言模型不仅能生成代码，还能帮助开发者进行架构设计、"
    "代码审查、测试用例生成等工作。根据 GitHub 2024 年报告，使用 AI 辅助编程工具的开发者"
    "生产效率平均提升了 55%。未来，人机协同编程将成为主流，而开发者的角色也将从手写代码转向"
    "设计更高层次的系统架构和业务逻辑。"
)

DEFAULT_TOPIC_DEMO4 = "2026年 AI Agent 在中国企业落地的机遇与挑战"


def build_ui():
    import gradio as gr

    theme = gr.themes.Soft(
        primary_hue="blue",
        secondary_hue="cyan",
        neutral_hue="slate",
        font=["Inter", "system-ui", "sans-serif"],
        font_mono=["JetBrains Mono", "Consolas", "monospace"],
    )

    with gr.Blocks(title="openJiuwen Agent Demos", theme=theme, css="""
        .demo-header { text-align: center; margin-bottom: 8px; }
        .config-row { gap: 8px; }
    """) as app:
        gr.Markdown(
            "<div class='demo-header'>"
            "<h1>🤖 openJiuwen Agent Demos</h1>"
            "<p>填入 API Key，选择 Demo，点击运行即可。支持 Mock 模式无需 Key。</p>"
            "</div>"
        )

        # ---- 全局配置 ----
        with gr.Group(label="⚙️ 模型配置"):
            with gr.Row():
                api_key = gr.Textbox(
                    label="API Key", type="password",
                    placeholder="sk-...",
                    info="你的大模型 API Key",
                    scale=2,
                )
                provider = gr.Dropdown(
                    choices=list(PROVIDERS.keys()),
                    value="SiliconFlow",
                    label="Provider",
                    scale=1,
                )
                model_name = gr.Textbox(
                    label="Model",
                    value="Qwen/Qwen2.5-7B-Instruct",
                    scale=1,
                )
                api_base = gr.Textbox(
                    label="API Base URL",
                    value="https://api.siliconflow.cn/v1",
                    scale=2,
                )

            with gr.Accordion("高级配置 (Embedding / 强模型)", open=False):
                with gr.Row():
                    embed_key = gr.Textbox(
                        label="Embedding API Key",
                        type="password",
                        placeholder="Demo 5 真实模式需要",
                        scale=1,
                    )
                    strong_model = gr.Textbox(
                        label="强模型名称 (Demo 4 推荐)",
                        placeholder="deepseek-ai/DeepSeek-V3",
                        scale=1,
                    )
                    strong_key = gr.Textbox(
                        label="强模型 API Key",
                        type="password",
                        placeholder="留空则使用主 Key",
                        scale=1,
                    )

        provider.change(on_provider_change, inputs=[provider], outputs=[api_base, model_name])

        # ---- Demo Tabs ----
        with gr.Tabs():
            # ===== Demo 1 =====
            with gr.Tab("1️⃣ 简单对话"):
                gr.Markdown("### 单 Agent 对话\n构建 TeamAgent + DeepAgentSpec，与 AI 进行简单问答。")
                with gr.Row():
                    d1_query = gr.Textbox(
                        label="对话内容",
                        value="你好，请介绍一下你自己",
                        scale=4,
                    )
                    d1_mock = gr.Checkbox(label="Mock 模式", value=False)
                    d1_btn = gr.Button("运行", variant="primary", scale=1)
                d1_out = gr.Textbox(label="输出", lines=18, interactive=False)
                d1_btn.click(
                    run_demo1,
                    inputs=[api_key, provider, model_name, api_base, embed_key, strong_model, strong_key, d1_mock, d1_query],
                    outputs=d1_out,
                )

            # ===== Demo 2 =====
            with gr.Tab("2️⃣ ReAct 工具调用"):
                gr.Markdown("### ReAct 推理-行动循环\nAgent 自主调用计算器、天气查询、日期时间等工具解决问题。")
                with gr.Row():
                    d2_query = gr.Textbox(
                        label="问题",
                        value="今天北京的天气怎么样？如果用华氏度表示是多少？",
                        scale=4,
                    )
                    d2_mock = gr.Checkbox(label="Mock 模式", value=False)
                    d2_btn = gr.Button("运行", variant="primary", scale=1)
                d2_out = gr.Textbox(label="执行过程与结果", lines=18, interactive=False)
                d2_btn.click(
                    run_demo2,
                    inputs=[api_key, provider, model_name, api_base, embed_key, strong_model, strong_key, d2_mock, d2_query],
                    outputs=d2_out,
                )

            # ===== Demo 3 =====
            with gr.Tab("3️⃣ 工作流编排"):
                gr.Markdown("### DAG 工作流：翻译 → 润色 → 摘要 + 关键词\n多 LLMComponent 节点串并行处理文本。")
                with gr.Row():
                    d3_text = gr.Textbox(
                        label="待处理文本",
                        value=DEFAULT_TEXT_DEMO3,
                        lines=6,
                        scale=4,
                    )
                    d3_mock = gr.Checkbox(label="Mock 模式", value=False)
                d3_btn = gr.Button("运行工作流", variant="primary")
                d3_out = gr.Textbox(label="工作流输出", lines=22, interactive=False)
                d3_btn.click(
                    run_demo3,
                    inputs=[api_key, provider, model_name, api_base, embed_key, strong_model, strong_key, d3_mock, d3_text],
                    outputs=d3_out,
                )

            # ===== Demo 4 =====
            with gr.Tab("4️⃣ 多 Agent 协作"):
                gr.Markdown("### 研究报告协作流水线\nCoordinator(Leader) → Researcher → Writer → Reviewer 四角色协作。")
                with gr.Row():
                    d4_topic = gr.Textbox(
                        label="研究主题",
                        value=DEFAULT_TOPIC_DEMO4,
                        scale=3,
                    )
                    d4_rounds = gr.Slider(
                        label="最大修改轮次",
                        minimum=1, maximum=5, value=2, step=1,
                        scale=1,
                    )
                    d4_mock = gr.Checkbox(label="Mock 模式", value=False)
                    d4_btn = gr.Button("启动团队", variant="primary", scale=1)
                d4_out = gr.Textbox(label="协作过程与最终报告", lines=25, interactive=False)
                d4_btn.click(
                    run_demo4,
                    inputs=[api_key, provider, model_name, api_base, embed_key, strong_model, strong_key, d4_mock, d4_topic, d4_rounds],
                    outputs=d4_out,
                )

            # ===== Demo 5 =====
            with gr.Tab("5️⃣ 记忆增强 Agent"):
                gr.Markdown("### 5 类记忆提取 + 语义检索 + Dreaming 巩固\n对话自动提取记忆，语义检索历史，离线巩固知识。")
                gr.Markdown("> ⚠️ 真实模式需要 Embedding API Key（在高级配置中填写）")
                with gr.Row():
                    d5_user = gr.Textbox(label="User ID", value="user-zhangsan", scale=1)
                    d5_scope = gr.Textbox(label="Scope ID", value="demo-app", scale=1)
                    d5_rounds = gr.Slider(label="对话轮次", minimum=1, maximum=4, value=4, step=1, scale=1)
                    d5_mock = gr.Checkbox(label="Mock 模式", value=True)
                    d5_btn = gr.Button("运行", variant="primary", scale=1)
                d5_out = gr.Textbox(label="记忆增强流程输出", lines=28, interactive=False)
                d5_btn.click(
                    run_demo5,
                    inputs=[api_key, provider, model_name, api_base, embed_key, strong_model, strong_key, d5_mock, d5_user, d5_scope, d5_rounds],
                    outputs=d5_out,
                )

        gr.Markdown("---\n<p align='center'>基于 <a href='https://www.openjiuwen.com/'>openJiuwen</a> SDK 构建 | <a href='https://github.com/openJiuwen-ai/'>GitHub</a></p>")

    return app


def main():
    parser = argparse.ArgumentParser(description="openJiuwen Demos Web UI")
    parser.add_argument("--host", default="0.0.0.0", help="监听地址")
    parser.add_argument("--port", type=int, default=7860, help="监听端口")
    parser.add_argument("--share", action="store_true", help="创建公网临时链接")
    args = parser.parse_args()

    app = build_ui()
    app.launch(
        server_name=args.host,
        server_port=args.port,
        share=args.share,
        inbrowser=True,
    )


if __name__ == "__main__":
    main()
