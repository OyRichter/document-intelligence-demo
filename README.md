# 文献智能化处理 Demo

一个面向文献/档案资料的轻量级智能化处理示例：把一批文档切成片段，建立检索索引，支持带引用的问答、时间轴抽取和实体抽取。前端是原生 HTML/CSS/JS（含本地引入的 TimelineJS 3），后端是 Flask，运行时不依赖外部 CDN。

> 这是一个**通用示例项目**，示例文献均为虚构，不包含任何企业数据、企业代码或真实档案。

![界面预览](docs/screenshot.png)

## 功能

- **文献库**：自动读取 `data/docs` 下的 `.md` / `.txt` 文件，展示标题、年份范围、片段数和摘要。
- **检索增强问答**：中文按字和二元组切分，使用 BM25 检索相关片段，回答时附带引用来源。
- **两种回答模式**：
  - 未配置 API Key：离线抽取式回答，直接引用检索到的原文句子。
  - 配置 `DEEPSEEK_API_KEY`：调用大模型生成更自然的回答，并保留引用编号。
- **时间轴**：从文档中抽取带年份的句子，按时间排序展示；点击事件可回看原文。
- **TimelineJS 视图**：同一批事件可切换到 TimelineJS 3 的交互式时间轴（`/timelinejs`），支持横向浏览、年份刻度、事件分组和书签定位。
- **实体抽取**：抽取机构、地点、文献/作品名称，按出现次数展示。
- **全文回看**：点击文献卡片、时间轴事件或引用卡片，弹出原文。

## 技术栈

- Python 3.10+
- Flask 3
- 原生 HTML / CSS / JavaScript
- BM25（纯 Python 实现，无额外检索依赖）
- TimelineJS 3（Northwestern University Knight Lab，MPL 2.0，本地引入）
- DeepSeek Chat API（可选）

## 架构

```mermaid
flowchart LR
    A[文献 .md / .txt] --> B[段落与句子切分]
    B --> C[中文分词 + BM25 索引]
    D[用户问题] --> C
    C --> E[Top-K 相关片段]
    E --> F{是否配置 API Key}
    F -- 是 --> G[DeepSeek 生成回答]
    F -- 否 --> H[抽取式回答]
    G --> I[回答 + 引用]
    H --> I
    A --> J[年份 / 机构 / 地点抽取]
    J --> K[时间轴 + 实体面板]
    K --> L[内置时间轴]
    K --> M[TimelineJS 3 交互视图]
```

## 快速开始

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env      # Windows
# cp .env.example .env      # macOS / Linux

python app.py
```

打开 <http://127.0.0.1:5010>。

### 启用大模型回答（可选）

编辑 `.env`：

```env
DEEPSEEK_API_KEY=你的_key
DEEPSEEK_MODEL=deepseek-chat
```

不配置也能完整运行，此时使用离线抽取模式。

## API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/health` | 服务状态、文档数、片段数、当前模式 |
| GET | `/api/documents` | 文献列表与全文 |
| POST | `/api/ask` | 请求体 `{"question": "..."}`，返回回答与引用 |
| GET | `/api/timeline` | 抽取出的时间轴事件 |
| GET | `/api/timelinejs` | TimelineJS 格式的时间轴 JSON |
| GET | `/timelinejs` | TimelineJS 交互式时间轴页面 |
| GET | `/api/entities` | 机构、地点、文献/作品实体 |

示例：

```bash
curl -X POST http://127.0.0.1:5010/api/ask ^
  -H "Content-Type: application/json" ^
  -d "{\"question\":\"老厂区是哪一年停产的？\"}"
```

## 目录结构

```text
document-intelligence-demo/
├─ app.py                 # Flask 入口与 API
├─ rag.py                 # 切分、分词、BM25、抽取式回答
├─ extract.py             # 时间轴与实体抽取
├─ llm.py                 # 可选的 DeepSeek 调用
├─ data/docs/             # 示例文献（虚构）
├─ templates/index.html   # 主页面结构
├─ templates/timelinejs.html  # TimelineJS 时间轴页面
├─ static/style.css       # 页面样式
├─ static/app.js          # 前端交互
├─ static/vendor/timeline/    # TimelineJS 3（MPL 2.0）
├─ requirements.txt
├─ .env.example
└─ README.md
```

## 设计说明

- 这是一个**从零实现的通用示例**，用于展示“文献入库 → 切分 → 检索 → 问答 → 结构化展示”的完整链路。
- 不包含任何企业项目代码、企业数据、真实档案或第三方业务模板；仅引入 TimelineJS 3 作为开源可视化组件。
- 检索层刻意保持轻量：BM25 + 字符二元组，不依赖向量数据库，方便在普通笔记本上直接运行。
- 如果要做生产版本，可以把 `rag.py` 的检索层替换为向量检索（如 bge-m3 + FAISS），把 `extract.py` 的规则抽取替换为 NER 模型，并增加 PDF/OCR 解析。

## 已知限制

- 仅支持 `.md` / `.txt`，不解析 PDF、Word、扫描件。
- 时间轴基于正则匹配年份，适合结构清晰的档案文本，不适合复杂表格。
- BM25 对同义词和长距离语义匹配有限；需要更强语义能力时请接入向量检索。
- 离线抽取模式只做原文摘录，不做改写；LLM 模式需要自行配置 Key 并注意调用成本。

## 第三方组件与许可

- **TimelineJS 3**：Northwestern University Knight Lab，Mozilla Public License 2.0。
  - 源码：<https://github.com/NUKnightLab/TimelineJS3>
  - 本仓库在 `static/vendor/timeline/` 中本地引入其构建产物，未修改源码；许可证见该目录下的 `LICENSE`。
  - 时间轴页面：`/timelinejs`，数据接口：`/api/timelinejs`。

## License

MIT
