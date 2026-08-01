# openJiuwen Agent Demos

> 基于 openJiuwen (openjiuwen 0.1.16+) SDK 构建的 5 个可运行 Agent Demo
> 配套文档：`docs/01-技术总结报告.md` 和 `docs/02-架构设计文档.md`

## 📁 目录结构

```
openjiuwen-demos/
├── docs/                                          # 技术文档
│   ├── 01-技术总结报告.md                          # 完整技术总结
│   └── 02-架构设计文档.md                          # 架构设计详解
├── demos/
│   ├── 01-simple-chat-agent/                      # Demo 1: 单 Agent 对话
│   ├── 02-tool-calling-react/                     # Demo 2: ReAct 工具调用
│   ├── 03-workflow-orchestration/                 # Demo 3: 工作流编排
│   ├── 04-multi-agent-collaboration/              # Demo 4: 多智能体协作（研究员+写手+评审）
│   └── 05-memory-enhanced-agent/                  # Demo 5: 记忆增强 Agent
├── src/
│   ├── common/                                     # 公共工具
│   │   ├── config.py                               # 模型配置加载
│   │   └── mock_tools.py                           # 示例自定义工具
│   └── requirements.txt
├── web_app.py                                      # Web 可视化界面 (Gradio)
├── run.py                                          # CLI 一键启动脚本
├── .env.example                                    # 环境变量模板
└── README.md                                       # 本文件
```

## 🚀 快速开始

### 方式一：Web 可视化界面（推荐）

只需一个 API Key，在网页上选择并运行所有 Demo：

```bash
# 安装依赖
pip install -U openjiuwen python-dotenv pydantic gradio

# 启动 Web 界面（自动打开浏览器）
python run.py --api-key sk-your-key --web

# 或直接启动（在页面上填 Key）
python web_app.py
```

打开 `http://localhost:7860`，在页面上：
1. 填入 API Key
2. 选择 Provider（SiliconFlow / DeepSeek / OpenAI 等，自动填充 Base URL 和模型名）
3. 切换 Demo 标签页
4. 点击运行，查看输出

### 方式二：CLI 一键运行

```bash
# 运行指定 Demo（自动写入 .env）
python run.py --api-key sk-your-key --demo 1
python run.py --api-key sk-your-key --demo 2 -q "今天北京天气怎么样？"
python run.py --api-key sk-your-key --demo 3 -t "你的文本内容"
python run.py --api-key sk-your-key --demo 4 --topic "AI Agent 落地"
python run.py --api-key sk-your-key --demo 5

# 指定 Provider
python run.py --api-key sk-your-key --provider DeepSeek --demo 1

# Mock 模式（无需 API Key）
python run.py --demo 1 --mock
```

### 方式三：手动配置

```bash
# 推荐 Python 3.11.4+
pyenv local 3.11.15   # 或使用你本地的 3.11+

# 安装依赖
pip install -U openjiuwen
pip install -r src/requirements.txt   # 含 gradio

# 如果需要记忆系统
pip install JiuwenMemory[sqlite]

# 拷贝环境变量
cp .env.example .env
# 然后编辑 .env 填入你的 API Key
```

编辑 `.env` 文件，填入你的大模型 API：

```env
# ====== LLM 模型配置 (任选其一或多个) ======
# 方案 A: SiliconFlow (推荐，有免费额度)
MODEL_PROVIDER=SiliconFlow
MODEL_API_BASE=https://api.siliconflow.cn/v1
MODEL_API_KEY=sk-your-siliconflow-key
MODEL_NAME=Qwen/Qwen2.5-7B-Instruct

# 方案 B: 阿里云 DashScope
# MODEL_PROVIDER=DashScope
# MODEL_API_BASE=https://dashscope.aliyuncs.com/compatible-mode/v1
# MODEL_API_KEY=sk-your-dashscope-key
# MODEL_NAME=qwen-turbo

# 方案 C: DeepSeek
# MODEL_PROVIDER=DeepSeek
# MODEL_API_BASE=https://api.deepseek.com/v1
# MODEL_API_KEY=sk-your-deepseek-key
# MODEL_NAME=deepseek-chat

# 方案 D: OpenAI 兼容 (OpenRouter / 本地 OLLAMA / OneAPI 等)
# MODEL_PROVIDER=OpenAI
# MODEL_API_BASE=https://openrouter.ai/api/v1
# MODEL_API_KEY=sk-your-openrouter-key
# MODEL_NAME=openai/gpt-4o-mini
```

直接运行各 Demo 脚本：

```bash
# Demo 1: 最简单的单 Agent 对话
python demos/01-simple-chat-agent/run.py

# Demo 2: ReAct 工具调用 (计算器 + 天气查询)
python demos/02-tool-calling-react/run.py

# Demo 3: 工作流编排 (翻译→润色→摘要 流水线)
python demos/03-workflow-orchestration/run.py

# Demo 4: 多智能体协作 (研究报告流水线)
python demos/04-multi-agent-collaboration/run.py

# Demo 5: 记忆增强对话 (记住用户偏好与历史)
python demos/05-memory-enhanced-agent/run.py
```

所有 demo 都支持 `--mock` 参数，使用内置 mock 回复，无需真实 API Key 即可演示架构流程：

```bash
python demos/01-simple-chat-agent/run.py --mock
```

## 🧩 Demo 能力覆盖

| Demo | 核心能力 | 涉及组件 | 场景 |
|------|---------|---------|------|
| 1 | 单 Agent 对话、流式输出 | `TeamAgent` + `DeepAgentSpec` | 日常问答 |
| 2 | ReAct 推理-行动循环、自定义 Tool 注册 | `@tool` + `ReAct Loop` | 数学计算/天气查询 |
| 3 | DAG 工作流编排、多组件串并行 | `Workflow` + 多 `Component` | 内容处理流水线 |
| 4 | 多 Agent 协作、Leader/Worker 角色 | `TeamSpec` + 多 `DeepAgentSpec` | 研究报告/复杂任务 |
| 5 | 长期记忆、画像提取、语义检索、Dreaming | `JiuwenMemory` + 5 类记忆 | 个性化助理 |

## ⚠️ 注意事项

1. **Python 版本约束**：openjiuwen 需要 Python >= 3.11 且 < 3.14
2. **模型效果依赖**：生成质量高度依赖底层 LLM，复杂场景（多协作/长工作流）推荐使用较强模型（如 Qwen3-Max、GLM-5、DeepSeek-V3 等）
3. **速率限制**：请关注所用 API 平台的 RPM/TPM 限制，多 Agent 并发时可能触发限流
4. **数据安全**：所有示例中，真实 API Key 通过 `.env` 注入，**不要**把含密钥的 `.env` 提交到 Git（已在 `.gitignore` 中排除）

## 📚 更多学习

- 技术原理：见 `docs/01-技术总结报告.md`
- 架构详解：见 `docs/02-架构设计文档.md`
- 官方项目：<https://github.com/openJiuwen-ai/>
- 官方文档：<https://www.openjiuwen.com/>
