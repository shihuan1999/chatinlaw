# Demo 5: 记忆增强对话 Agent

演示 agent-memory 长期记忆系统的核心能力：自动画像提取、多轮记忆、语义检索、Dreaming 离线巩固。

## 演示能力

- ✅ 5 类记忆自动提取（画像/语义/情景/变量/摘要）
- ✅ 对话过程中自动写入记忆
- ✅ 基于语义的历史记忆检索
- ✅ Dreaming 离线记忆巩固（可选）
- ✅ 记忆加密 + 并发安全（可选）

## 记忆类型演示

| 类型 | 示例触发语句 | 预期提取结果 |
|------|-------------|-------------|
| UserProfile | "我叫张三，喜欢打篮球，在北京工作" | 姓名=张三、爱好=篮球、地点=北京 |
| SemanticMemory | "Python 的 GIL 是全局解释器锁" | 事实知识条目 |
| EpisodicMemory | "昨天下午我和朋友在朝阳公园打了3小时羽毛球" | 时间+地点+事件条目 |
| Variable | "我的邮箱是 zhangsan@example.com" | key=email, value=... |
| Summary | 多轮对话自动 | 1-2 句对话摘要 |

## 运行

```bash
# Mock 模式（展示记忆提取流程，无需任何外部依赖）
python demos/05-memory-enhanced-agent/run.py --mock

# 真实模式（需要 JiuwenMemory + LLM + Embedding API Key）
pip install JiuwenMemory[sqlite,chromadb]
python demos/05-memory-enhanced-agent/run.py \
  --user-id user-zhangsan \
  --scope-id my-demo-app \
  --rounds 4
```
