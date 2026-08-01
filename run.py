#!/usr/bin/env python3
"""
openJiuwen Demos - CLI 一键启动脚本

只需提供 API Key 即可运行任意 Demo，自动完成 .env 配置。

用法:
    # 运行 Web 界面 (推荐)
    python run.py --api-key sk-xxx --web

    # 运行指定 Demo
    python run.py --api-key sk-xxx --demo 1
    python run.py --api-key sk-xxx --demo 2 --query "今天北京天气"
    python run.py --api-key sk-xxx --demo 3 --text "你的文本"
    python run.py --api-key sk-xxx --demo 4 --topic "AI Agent 落地"
    python run.py --api-key sk-xxx --demo 5

    # 使用 Mock 模式 (无需 API Key)
    python run.py --demo 1 --mock

    # 指定 Provider
    python run.py --api-key sk-xxx --provider DeepSeek --demo 1
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

PROVIDERS = {
    "SiliconFlow": {"base": "https://api.siliconflow.cn/v1", "model": "Qwen/Qwen2.5-7B-Instruct"},
    "DashScope":   {"base": "https://dashscope.aliyuncs.com/compatible-mode/v1", "model": "qwen-turbo"},
    "DeepSeek":    {"base": "https://api.deepseek.com/v1", "model": "deepseek-chat"},
    "OpenAI":      {"base": "https://api.openai.com/v1", "model": "gpt-4o-mini"},
    "OpenRouter":  {"base": "https://openrouter.ai/api/v1", "model": "openai/gpt-4o-mini"},
}

DEMO_PATHS = {
    1: "demos/01-simple-chat-agent/run.py",
    2: "demos/02-tool-calling-react/run.py",
    3: "demos/03-workflow-orchestration/run.py",
    4: "demos/04-multi-agent-collaboration/run.py",
    5: "demos/05-memory-enhanced-agent/run.py",
}

DEMO_NAMES = {
    1: "简单对话 Agent",
    2: "ReAct 工具调用",
    3: "工作流编排",
    4: "多 Agent 协作",
    5: "记忆增强 Agent",
}


def write_env_file(
    api_key: str,
    provider: str,
    model_name: str,
    api_base: str,
    embed_key: str = "",
    strong_model: str = "",
    strong_key: str = "",
) -> Path:
    """写入 .env 文件"""
    lines = [
        f"MODEL_PROVIDER={provider}",
        f"MODEL_API_BASE={api_base}",
        f"MODEL_API_KEY={api_key}",
        f"MODEL_NAME={model_name}",
    ]
    if embed_key:
        lines += [
            f"EMBED_PROVIDER={provider}",
            f"EMBED_API_BASE={api_base}",
            f"EMBED_API_KEY={embed_key}",
            "EMBED_MODEL_NAME=BAAI/bge-m3",
        ]
    if strong_model and strong_key:
        lines += [
            f"STRONG_MODEL_PROVIDER={provider}",
            f"STRONG_MODEL_API_BASE={api_base}",
            f"STRONG_MODEL_API_KEY={strong_key}",
            f"STRONG_MODEL_NAME={strong_model}",
        ]
    env_path = ROOT / ".env"
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return env_path


def run_web(args) -> None:
    """启动 Web 界面"""
    if args.api_key:
        provider = args.provider
        info = PROVIDERS.get(provider, {})
        api_base = args.api_base or info.get("base", "")
        model_name = args.model or info.get("model", "")
        write_env_file(args.api_key, provider, model_name, api_base, args.embed_key, args.strong_model, args.strong_key)
        print(f"✅ .env 已写入 (Provider: {provider}, Model: {model_name})")

    cmd = [sys.executable, str(ROOT / "web_app.py")]
    if args.port:
        cmd += ["--port", str(args.port)]
    if args.share:
        cmd += ["--share"]
    if args.host:
        cmd += ["--host", args.host]

    print(f"🌐 启动 Web 界面: http://localhost:{args.port or 7860}")
    subprocess.run(cmd, cwd=str(ROOT))


def run_demo_cli(args) -> None:
    """通过 subprocess 运行指定 Demo"""
    demo_path = ROOT / DEMO_PATHS[args.demo]

    if not args.mock:
        provider = args.provider
        info = PROVIDERS.get(provider, {})
        api_base = args.api_base or info.get("base", "")
        model_name = args.model or info.get("model", "")

        if not args.api_key:
            print("❌ 请提供 --api-key，或使用 --mock 模式")
            sys.exit(1)

        write_env_file(args.api_key, provider, model_name, api_base, args.embed_key, args.strong_model, args.strong_key)
        print(f"✅ .env 已写入 (Provider: {provider}, Model: {model_name})")

    # 构建 demo 命令参数
    cmd = [sys.executable, str(demo_path)]

    if args.mock:
        cmd.append("--mock")

    # Demo 特定参数
    if args.demo == 1 and args.query:
        cmd += ["--query", args.query]
    elif args.demo == 2 and args.query:
        cmd += ["--query", args.query]
    elif args.demo == 3 and args.text:
        cmd += ["--text", args.text]
    elif args.demo == 4:
        if args.topic:
            cmd += ["--topic", args.topic]
        if args.max_rounds:
            cmd += ["--max-rounds", str(args.max_rounds)]
    elif args.demo == 5:
        if args.user_id:
            cmd += ["--user-id", args.user_id]
        if args.scope_id:
            cmd += ["--scope-id", args.scope_id]
        if args.rounds:
            cmd += ["--rounds", str(args.rounds)]

    print(f"🚀 运行 Demo {args.demo}: {DEMO_NAMES[args.demo]}")
    print("=" * 60)
    subprocess.run(cmd, cwd=str(ROOT))


def main():
    parser = argparse.ArgumentParser(
        description="openJiuwen Demos 一键启动",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python run.py --api-key sk-xxx --web              # 启动 Web 界面
  python run.py --api-key sk-xxx --demo 1            # 运行 Demo 1
  python run.py --api-key sk-xxx --demo 2 -q "天气"   # 运行 Demo 2 带参数
  python run.py --demo 1 --mock                      # Mock 模式运行
  python run.py --api-key sk-xxx --provider DeepSeek --demo 1
        """,
    )

    # 基本参数
    parser.add_argument("--api-key", "-k", default="", help="大模型 API Key")
    parser.add_argument("--provider", "-p", default="SiliconFlow", choices=list(PROVIDERS.keys()), help="模型 Provider")
    parser.add_argument("--model", "-m", default="", help="模型名称 (留空使用 Provider 默认)")
    parser.add_argument("--api-base", default="", help="API Base URL (留空使用 Provider 默认)")
    parser.add_argument("--mock", action="store_true", help="Mock 模式，无需 API Key")

    # 高级配置
    parser.add_argument("--embed-key", default="", help="Embedding API Key (Demo 5 需要)")
    parser.add_argument("--strong-model", default="", help="强模型名称 (Demo 4 推荐)")
    parser.add_argument("--strong-key", default="", help="强模型 API Key")

    # 运行模式
    parser.add_argument("--web", "-w", action="store_true", help="启动 Web 界面")
    parser.add_argument("--demo", "-d", type=int, choices=[1, 2, 3, 4, 5], help="运行指定 Demo (1-5)")
    parser.add_argument("--port", type=int, default=7860, help="Web 界面端口")
    parser.add_argument("--host", default="0.0.0.0", help="Web 界面监听地址")
    parser.add_argument("--share", action="store_true", help="创建公网临时链接 (Web 模式)")

    # Demo 特定参数
    parser.add_argument("--query", "-q", default="", help="对话/问题内容 (Demo 1, 2)")
    parser.add_argument("--text", "-t", default="", help="待处理文本 (Demo 3)")
    parser.add_argument("--topic", default="", help="研究主题 (Demo 4)")
    parser.add_argument("--max-rounds", type=int, default=2, help="最大修改轮次 (Demo 4)")
    parser.add_argument("--user-id", default="user-zhangsan", help="用户 ID (Demo 5)")
    parser.add_argument("--scope-id", default="demo-app", help="Scope ID (Demo 5)")
    parser.add_argument("--rounds", type=int, default=4, help="对话轮次 (Demo 5)")

    args = parser.parse_args()

    if args.web:
        run_web(args)
    elif args.demo:
        run_demo_cli(args)
    else:
        # 默认启动 Web 界面
        print("未指定 --demo 或 --web，默认启动 Web 界面。\n")
        run_web(args)


if __name__ == "__main__":
    main()
