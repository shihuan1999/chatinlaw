# Demo 1: 简单对话 Agent

最简单的单 Agent 对话示例，演示 openJiuwen TeamAgent + DeepAgentSpec 的基础用法。

## 演示能力

- ✅ 基础 Agent 配置与启动
- ✅ 自然语言对话
- ✅ 自定义系统 Prompt
- ✅ 流式输出 (可选)

## 运行

```bash
# 需要真实 API Key (配置好 .env)
python demos/01-simple-chat-agent/run.py

# Mock 模式 (无需 API，演示流程)
python demos/01-simple-chat-agent/run.py --mock

# 自定义问题
python demos/01-simple-chat-agent/run.py --query "请介绍一下 Python 的装饰器"
```
