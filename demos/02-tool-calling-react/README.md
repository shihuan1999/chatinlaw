# Demo 2: ReAct 工具调用 Agent

演示 ReAct (Reasoning + Action) 模式下的 Agent 自主工具调用能力。

## 演示能力

- ✅ ReAct 推理-行动循环
- ✅ 自定义 Tool 注册（Calculator / Weather / DateTime）
- ✅ Agent 自主判断何时调用哪个工具
- ✅ 工具结果注入上下文进行二次推理

## 内置工具

| 工具名 | 功能 | 示例参数 |
|--------|------|---------|
| `calculator` | 数学表达式计算 | `{expression: "(2+3)*sqrt(16)"}` |
| `query_weather` | 查询城市天气 | `{city: "北京", date: "2026-08-01"}` |
| `get_current_datetime` | 获取当前时间 | `{}` |

## 运行

```bash
# Mock 模式 (无需真实 API，推荐第一次运行)
python demos/02-tool-calling-react/run.py --mock

# 使用真实 LLM (需要较强推理能力的模型，如 DeepSeek-V3 / Qwen3-Max)
python demos/02-tool-calling-react/run.py \
  --query "今天北京的天气怎么样？温度是华氏多少度？"

# 数学计算场景
python demos/02-tool-calling-react/run.py \
  --query "请计算 sqrt(144) + (2^10) / 16 的结果"
```
