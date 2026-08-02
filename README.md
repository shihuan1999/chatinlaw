# 法智 · 法律知识助手 (chatinlaw)

> 基于真实法律条文的智能法律知识助手 —— 本地条文库 + 国家法律法规数据库在线检索 + 五类记忆管理。

提供 API Key 即可一键部署、完整可用。

## 一键启动

```bash
cd legal-assistant
./run.sh          # 自动创建虚拟环境、装依赖、启动
```

启动后访问 **http://localhost:7860**。首次使用在「设置」页填入任一 OpenAI 兼容接口的 API Key 即可（DeepSeek / 通义千问 / Kimi / 智谱 / OpenAI 均可，内置一键填入）。未配置 Key 时自动进入演示模式，可体验检索与记忆模块。

## 功能

| 模块 | 说明 |
| --- | --- |
| 咨询 | 流式法律问答，引用真实法条为依据，右侧实时展示援引条文与历史记忆 |
| 法典 | 本地条文库检索（含分类筛选）+ 国家法律法规数据库（flk.npc.gov.cn）在线检索 |
| 记忆 | 自动抽取并管理五类记忆（用户画像 / 语义 / 情景 / 变量 / 摘要），支持向量或关键词召回 |
| 设置 | API Key / Base URL / 模型配置，Embedding 可选，记忆与在线检索开关，即时生效 |

## 目录结构

```
legal-assistant/
├── app.py                # FastAPI 入口（一键启动）
├── run.sh                # 一键启动脚本
├── requirements.txt
├── .env.example          # 配置示例（也可在前端设置页配置）
├── core/                 # 后端模块
│   ├── config.py         # 配置管理
│   ├── laws.py           # 本地条文检索
│   ├── online_search.py  # 国家法律法规数据库在线检索
│   ├── memory.py         # 五类记忆管理
│   └── agent.py          # LLM 编排（SSE 流式）
├── data/laws.json        # 本地法律条文库
└── static/               # 前端（墨与印设计）
    ├── index.html
    ├── styles.css
    ├── app.js
    └── favicon.svg
```

## 说明

- 本工具基于公开法律条文，仅供学习参考，**不构成法律意见**；重大权益问题请咨询执业律师。
- 在线检索依赖国家法律法规数据库公开接口，从国内网络访问效果最佳。
- `openjiuwen-demos/` 为前期基于 openJiuwen-ai 框架的分析与示例（见 `openjiuwen-demos-initial.patch`）。
