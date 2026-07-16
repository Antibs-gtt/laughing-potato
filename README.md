# 🎛️ SynthWise

> 你说出想要的音色感觉，AI Agent 帮你设计合成器架构、生成试听音频、输出电路级参数。

[![Deploy on Railway](https://railway.app/button.svg)](https://railway.app/template/placeholder)

## 快速开始

```bash
# 1. 配置 API Key
cp .env.example .env
# 编辑 .env，填入你的 SiliconFlow API Key

# 2. Docker 一键启动
docker compose up --build

# 3. 打开浏览器
# http://localhost:8000
```

## 功能

- 🎵 **自然语言 → 音频**：输入"温暖、颤动、带有空间感的电子钢琴"，立刻生成 5 秒试听
- 📊 **参数透明展示**：滤波器类型、截止频率、ADSR 包络、LFO 调制、效果器
- 🔌 **信号流可视化**：VCO → VCF → VCA → Reverb → OUT
- 💬 **参数解释**：用通俗语言解释"为什么是这个声音"
- 🏷️ **80+ 关键词**：支持情感、场景、乐器、风格、季节、口语等多种描述方式

## 一键部署

[Railway](https://railway.app) | [Docker](docker-compose.yml) | 任意 VPS

## 技术栈

| 层 | 技术 |
|----|------|
| 前端 | HTML5 + CSS3 + Vanilla JS |
| 后端 | Python FastAPI |
| AI Agent | LangChain + DeepSeek (SiliconFlow) |
| 音频合成 | NumPy DSP (VCO/VCF/ADSR/LFO/Reverb) |
| 部署 | Docker + Nginx |

## 项目结构

```
├── frontend/          # 单页 Web UI（暗色主题）
├── backend/
│   ├── app/api/       # FastAPI 路由
│   ├── app/agent/     # LangChain Agent + DSP 知识库
│   ├── app/dsp/       # 音频合成引擎
│   ├── app/schemas/   # Pydantic 数据模型
│   └── app/tools/     # Agent 工具模块
├── Dockerfile
├── docker-compose.yml
└── nginx.conf
```

## 许可证

MIT