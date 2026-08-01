# Demo 4: 多智能体协作（研究报告流水线）

演示多 Agent 协同完成复杂任务：研究员 + 报告写手 + 质量评审，Leader 协调三角色共同产出一份研究报告。

## 演示能力

- ✅ 多 Agent 角色分工（Leader / Worker）
- ✅ 团队任务编排
- ✅ Agent 间消息传递与结果流转
- ✅ 三轮评审闭环（草稿 → 修改 → 最终稿）

## 角色配置

| 角色 | Agent | 职责 |
|------|-------|------|
| 👩‍💼 Leader | `coordinator` | 任务拆解、进度管理、最终交付 |
| 🔬 Researcher | `researcher` | 信息收集、要点梳理、列大纲 |
| ✍️ Writer | `writer` | 按大纲撰写正文、组织语言 |
| 🔍 Reviewer | `reviewer` | 质量检查、提出修改意见、打分 |

## 协作流程图

```
用户输入研究主题
      │
      ▼
  Coordinator(Leader)
   - 拆解任务
   - 制定计划
      │
      ▼
  Researcher Worker
   - 收集资料/列出要点
   - 输出报告大纲
      │
      ▼
  Writer Worker
   - 根据大纲写正文
   - 生成初稿
      │
      ▼
  Reviewer Worker
   - 质量评审(1-10分)
   - 列出修改建议
      │
   分数 >= 8?
      │No          │Yes
      ▼             ▼
  Writer修改    Coordinator 汇总交付
  (最多2轮)
```

## 运行

```bash
# Mock 模式 (强烈推荐，无需真实 API 即可完整演示流程)
python demos/04-multi-agent-collaboration/run.py --mock

# 真实模式（需要强模型 + 较长运行时间）
python demos/04-multi-agent-collaboration/run.py \
  --topic "2026年AI Agent 在中国企业落地的机遇与挑战" \
  --max-iterations 3
```
