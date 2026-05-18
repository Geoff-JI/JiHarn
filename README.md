# JiHarn

面向个人日常使用的 IM 优先成长型 AI 助理平台。

> 中文名：JiHarn
>
> 英文名：JiHarn
>
> Slogan：让知识有脉络，让助理会成长。

JiHarn 是一个以微信、飞书等 IM 场景为入口的个人 AI 助理平台。它把意图识别、记忆注入、技能调用、工具执行和知识沉淀串成一条连续流程，让助理不仅能回答问题，还能持续积累用户偏好、长期记忆、可复用技能与知识图谱。

![JiHarn preview](photo.png)

📺 **项目演示视频**：[bilibili.com/video/BV1bc5S6dEq6](https://www.bilibili.com/video/BV1bc5S6dEq6/)

项目基于 `FastAPI`、`PostgreSQL + pgvector`、`Neo4j`、`Redis`、`MCP` 和 OpenAI 兼容大模型构建。系统采用 **先识别意图与技能，再注入记忆与知识，再调用工具执行，最后沉淀技能、偏好与知识图谱** 的流程，可在微信 / 飞书等 IM 场景下完成论文查询、旅游规划、日报订阅、定时任务、知识沉淀、图谱抽取等日常任务。

**品牌定位**：一个会记住你、会调用工具、会沉淀经验的 IM 原生 AI 助理。

![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-green)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-336791)
![Neo4j](https://img.shields.io/badge/Neo4j-5.x-008CC1)
![Redis](https://img.shields.io/badge/Redis-7.x-DC382D)
![MCP](https://img.shields.io/badge/MCP-Tools-black)
![Docker](https://img.shields.io/badge/Docker-Ready-2496ED)
![License](https://img.shields.io/badge/License-MIT-informational)
![Version](https://img.shields.io/badge/version-1.0.0-blue)

---

## 设计哲学：分层抽象

参考计算机网络的分层模型，按"用户能否参与"把系统切成三层。**外层包内层，内层对用户完全透明**：

```text
        ┌──────────────────────────────────────────┐
        │   外壳层（IM 对话 / Docker 部署）         │  ← 用户在这一层
        │  ┌────────────────────────────────────┐  │
        │  │   工具层（Tools / MCP，可插拔）      │  │  ← 用户能装、能开关、能提权
        │  │  ┌──────────────────────────────┐  │  │
        │  │  │   核心层（Agent / Memory /     │  │  │  ← 用户从不需要碰
        │  │  │   Skills / GraphRAG /         │  │  │
        │  │  │   Wiki / ContextEngine）       │  │  │
        │  │  └──────────────────────────────┘  │  │
        │  └────────────────────────────────────┘  │
        └──────────────────────────────────────────┘
```

| 网络分层类比 | JiHarn 对应层 | 用户感知 |
|---|---|---|
| 应用层（HTTP） | 外壳层：IM 自然语言对话 | ✅ 直接交互 |
| 传输层（TCP / UDP） | 工具层：内置工具 + MCP，可装可卸 | ⚠️ 装一次即可，平时不管 |
| 网络层（IP） | 核心层：Agent / Memory / Skills / Graph | ❌ 完全屏蔽 |
| 链路层 | LLM API / PostgreSQL / Neo4j / Redis | ❌ 完全屏蔽 |

**使用抽象化**：

1. **装**：IM 里说"我需要 X 工具" → agent 自动搜 MCP 注册表 → 用户 yes → 装好
2. **用**：之后只说话，agent 自己挑工具、自己注入记忆、自己选技能

记忆怎么存、技能怎么选、图谱怎么抽、上下文怎么压缩、失败怎么恢复——**用户全程不需要知道**。

---

## 核心数据流

```text
用户消息（微信 / 飞书 / Webhook）
        |
        v
Intent Detector + Router LLM
识别 durable instruction，选定候选 Skill / Knowledge Mode
        |
        v
Memory Injection
读 PostgreSQL 长期记忆，按 <memory-context> 围栏注入 system prompt
        |
        v
Skill Loader
按需加载磁盘上的 SKILL.md，避免全量注入
        |
        v
Agent Loop（LLM + Tools）
调用内置工具或 MCP 工具，三级权限（safe / confirm / deny）
        |
        v
Wiki Answer Cache  →  Knowledge Mode Wiki  →  GraphRAG Snapshot
答案 / 文档 / 图谱三层复用
        |
        v
Background Review Fork + Graph Extraction
turn 结束异步沉淀技能、写长期记忆、抽取 LLM 知识图谱
```

核心思路：

> **先选意图，再注记忆；先收敛技能与工具，再调 LLM；沉淀的产物分三层——答案缓存、文档 wiki、知识图谱。**

## 路由与写入安全边界

为了避免上下文污染，JiHarn 对“确认词”和“补槽词”做了区分：

- 纯确认词，如 `可以`、`好的`、`嗯`、`行`、`继续`
  - 不应被当作新意图
  - 不应触发新的技能继承
  - 不应写入 wiki 或长期记忆

- 真正的补槽短句，如 `三天吧`、`预算 2000`、`从上海出发`
  - 可以继承上一轮有效上下文
  - 可以作为当前技能的参数补全

系统在路由层、写入层、知识沉淀层都设置了防污染检查，避免把低信息量回复误写成可复用知识。

---

## 三层各自的内容

### 外壳层（用户直接接触）

| 路径 | 内容 |
|---|---|
| `backend/gateways/` | IM 适配：`webhook` / `weixin` / `wecom_bot` / `feishu`，统一 `OutgoingMessage` 调度，含 `GatewayCounters` 收发计数 |
| `backend/api/` | FastAPI 路由：`health` `doctor` `memory` `cron` `skills` `curator` `gateways` `mcp` `knowledge_bases` `graph_rag` `wiki` `confirmations` `delivery_targets` `review` `llm` `tools` `plugins` `nightly` `runtime` `weixin` `maintenance` + `harness` / `harness_obs` |
| `backend/cli/` | 命令行入口 |
| `Dockerfile` + `docker-compose.yml` | 一键部署，命名卷持久化（含 jiharn / redis / postgres / neo4j 四服务） |

### 工具层（用户可装可管）

| 路径 | 内容 |
|---|---|
| `backend/tools/builtins/` | 15 个内置工具（`memory_manage` / `skill_manage` / `cron_manage` / `mcp_manage` / `web_search` / `read_url` / `read_file` / `write_file` / `code_execution` / `send_message` / `knowledge_ingest` / `knowledge_mode_manage` / `knowledge_inspect` / `tool_search` / `delegate`） |
| `backend/mcp/` | MCP 子系统（stdio + streamable-http 双 transport），运行时安装 npm / pip / uvx / git_npm / git_pip |
| `config/mcp_servers.yaml` | MCP 服务器持久化配置（也可通过 `mcp_manage` 工具运行时增删） |
| `workspace/skills/` | 磁盘上的 SKILL.md，用户可直接手写或让 agent 沉淀 |
| `workspace/knowledge_modes/<mode>/` | 用户自定义知识模式：`MODE.md` + `schema.md` + `wiki/` 输出页 + `raw/` 原始素材 |

**用户可在 IM 内做的工具层管理**：

- 装新工具：`我需要一个查股票的工具` → `mcp_manage(install_and_add, package='stock-mcp', ...)`
- 工具提权：`mcp_manage(promote, name='amap', tool_pattern='search_*', permission='safe')`
- 卸载：`mcp_manage(remove, name='stock')`
- 查看已装：`mcp_manage(list)` / `mcp_manage(installed)`
- 写技能：往 `workspace/skills/<name>/SKILL.md` 写一个 markdown 即可热加载

### 核心层（用户从不碰）

| 路径 | 内容 |
|---|---|
| `backend/agent/loop.py` | AgentLoop 主控制循环 |
| `backend/agent/tool_loop/` | 工具调用阶段拆分（preparer / runner / types） |
| `backend/agent/tool_guardrails.py` | 失败 / 无进展检测 |
| `backend/agent/context_engine.py` + `summary_compressor.py` | 上下文压缩与摘要 |
| `backend/agent/routing/llm_router.py` | 可选 Flash 模型 intent router |
| `backend/agent/skill_provenance.py` | ContextVar 标记写来源 |
| `backend/agent/delegation.py` | 子 agent 调度 + 工具黑名单 |
| `backend/agent/failure_learning.py` | 失败模式持久化 |
| `backend/memory/` | 记忆子系统（详见后文） |
| `backend/skills/` | 技能子系统（loader / curator / guard / usage / history） |
| `backend/graph/` | LLM GraphRAG（详见后文） |
| `backend/wiki/` | 答案缓存 + crystallizer + normalizer + geo_store |
| `backend/cron/` | 定时任务 |
| `backend/harness/` | 控制面（progress / observability / operations / extensions / accelerate） |
| `backend/domains/travel/` | 旅行领域包：行程编排 / 实时查询 / 路线 / visited_map |
| `backend/plugins/` | 插件运行时 |
| `backend/llm/` | OpenAI 兼容客户端 + sanitize |
| `backend/db/` | SQLAlchemy 模型 + 轻量迁移 |
| `backend/storage/` | 文件 / 对象存储抽象 |
| `backend/runtime/` | 运行时状态概览 |
| `backend/core/config.py` | 配置 |

---

## 技能、记忆与知识沉淀流程

JiHarn 的“沉淀”分为三类：

1. **长期记忆**
   - 用户偏好、固定习惯、可复用事实
   - 由 `memory` 子系统管理，持久化到 PostgreSQL

2. **答案与事实缓存**
   - 高频问答、稳定知识、可复用事实
   - 由 `wiki` 子系统与 `crystallizer` 管理

3. **知识图谱**
   - 从记忆、论文、知识模式 wiki 页中抽取结构化关系
   - 由 `graph` 子系统异步沉淀到 Neo4j

### 关于技能沉淀

系统可以辅助生成、审查和维护技能，但不会在没有控制的情况下随意“自动长出”新技能文件。  
技能通常通过以下方式产生：

- 人工编写 `workspace/skills/<name>/SKILL.md`
- 通过 `skill_manage` / `curator` 流程创建或更新
- 经 review / 审查后进入可用状态

也就是说，JiHarn 会自动沉淀知识和记忆，但技能本身仍然是受控演进的。

## 适用场景与边界

JiHarn 适合以下场景：

- 个人 IM 日常助理
- 论文 / 旅行 / 天气 / 记忆 / 定时任务等高频对话任务
- 需要长期记忆、技能沉淀、MCP 工具扩展的助理系统
- 需要在微信 / 飞书 / Webhook 里直接完成自然语言交互的场景

JiHarn 不适合以下场景：

- 强实时交易系统或高频低延迟业务核心
- 必须强事务一致性的在线业务主系统
- 超大规模多人协作知识库的完整替代品
- 需要完全无审核自动写入生产技能的场景

---

## 架构概览

```mermaid
flowchart TD
    A[User Message via WeChat / Feishu / Webhook] --> B[IM Gateway]
    B --> C[FastAPI API Layer]
    C --> D[Agent Loop]

    D --> E[Intent Detector + Router LLM]
    E --> F{Pick Skill / Knowledge Mode}
    F --> G[Memory Manager]
    G --> H[Skill Loader]
    H --> I[LLM Call with Tools]

    I --> J1[Built-in Tools]
    I --> J2[MCP Tools - stdio / http]
    I --> J3[Wiki Answer Cache Hit?]

    J3 -->|hit| K[Cached Answer]
    J3 -->|miss| L[Continue LLM]

    J1 --> M[Permission Gate]
    J2 --> M
    M -->|safe| N[Execute]
    M -->|confirm| O[Pending Confirmation]
    O -->|user yes in IM| N
    N --> P[Tool Result]
    P --> I

    I --> Q[Final Answer to IM]
    Q --> R[Background Review Fork]
    R --> S1[Persist Skill / Memory]
    R --> S2[Knowledge Ingest -> wiki page]
    S2 --> T[LLM Graph Extractor]
    T --> U[Neo4j + JSON Cache]
    U --> V[GraphRAG Dashboard]
```

---

## 记忆系统的实现

参考 Hermes Agent 的长期记忆生命周期，Python 重新实现。

| 模块 | 路径 | 职责 |
|---|---|---|
| 存储 | `backend/memory/store.py` | `UserMemory` 表：kind / content / source / pinned / recall_count / knowledge_base_id；硬上限 200 条 / 500 字符；LRU 优先驱逐 `source=review` 中 recall_count 最低的；支持按 `knowledge_base_id` 分库。 |
| 注入 | `backend/memory/manager.py` | `system_prompt_block()` 拼装 `<memory-context>` 围栏，每 turn 一次快照保 LLM prefix cache 命中；`sanitize_untrusted()` 清除用户消息中的伪标签。 |
| 召回 | `backend/memory/retrieval.py` | substring + recency + recall_count 加权召回，命中即 `touch_recall()`。 |
| 写入扫描 | `backend/memory/scanner.py` | 12 条威胁正则（prompt injection / role hijack / curl-exfil / ssh backdoor 等）+ 10 类不可见 Unicode 拒绝；所有写入路径共用。 |
| 意图识别 | `backend/memory/intent.py` | 中文 durable instruction 触发器：「以后 / 之后都 / 从现在开始 / 默认 / 每次 / 我喜欢 / 我习惯 / 记住」。 |
| Provider 协议 | `backend/memory/provider.py` | `system_prompt_block` / `prefetch` / `sync_turn` / `on_pre_compress` / `reset_session` / `shutdown`。 |
| 默认 Provider | `backend/memory/session_context.py` | 本地 JSONL 持久化，启动 reload 最近 N turns，零外部依赖；`/new` `/reset` 命令归档当前会话到 Markdown。 |
| 写入来源标记 | `backend/agent/skill_provenance.py` | ContextVar 区分 foreground / background_review；`memory_manage(remember)` 自动打 `source=explicit` 或 `source=review`。 |
| 工具入口 | `backend/tools/builtins/memory_manage.py` | 6 actions：remember / recall / forget / list / pin / unpin。 |
| REST | `backend/api/memory.py` | GET / POST / DELETE / pin / unpin / archive / unarchive 共 8 个端点。 |

---

## 工具系统的实现

参考 OpenClaw 的工具生命周期与 MCP 安全管线，Python 重新实现。

| 模块 | 路径 | 职责 |
|---|---|---|
| 工具基类 | `backend/tools/base.py` | `Tool` 抽象类字段：`permission` (safe/confirm/deny)、`is_read_only`、`is_concurrency_safe`、`is_destructive`、`is_action_read_only(args)` 参数级 hook。 |
| 注册表 | `backend/tools/registry.py` | 按 permission 分类；read / write 工具分批并发执行；`to_tool_definitions()` 输出 LLM 看到的 schema。 |
| Permission Gate | `backend/agent/loop.py` | safe 直跑 / confirm 写 `pending_confirmations` 等 IM yes / deny 拒绝；用户回 yes 走 fast-path 不再调 LLM。 |
| 失败检测 | `backend/agent/tool_guardrails.py` | `sha256(tool_name + canonical_json(args))` 签名；三种 anti-pattern：同 args 失败、跨 args 失败、read-only 无进展；决策：allow / warn / block / halt。 |
| 技能安全扫描 | `backend/skills/guard.py` | 写技能前扫描 prompt injection / 凭证外泄 / 破坏操作；按 origin 分级（foreground 拒 dangerous，background_review 拒 caution）。 |
| 子 Agent 黑名单 | `backend/agent/delegation.py` | `SUBAGENT_FORBIDDEN_TOOLS`：禁止 delegate 调 `send_message` / `knowledge_ingest` / `mcp_manage`。 |
| MCP 安装 | `backend/mcp/installer.py` | 5 种 package manager；包名 / git URL 正则白名单；`extra_args` 黑名单（`--unsafe-perm` / `--script-shell` / shell metachars 等）；npm 强制 `--ignore-scripts` + `NPM_CONFIG_IGNORE_SCRIPTS=true`；输出 tail 写 `workspace/logs/mcp-install.log`。 |
| MCP 生命周期 | `backend/mcp/manager.py` + `connection.py` | stdio + streamable-http 双 transport；circuit breaker；错误信息 `redact_for_log` 脱敏（剥离 basic-auth / token / api_key 查询参数）。 |
| MCP 工具入口 | `backend/tools/builtins/mcp_manage.py` | 9 actions：list / inspect / add / remove / reconnect / install / installed / install_and_add / promote。 |
| MCP REST | `backend/api/mcp.py` | servers CRUD + install + installed + install_and_add 共 7 个端点。 |

`install_and_add` 复合 action：一次 confirm 完成「装包 + 注册 MCP server」，三路径覆盖（双 ok / install fail 短路 / install ok + attach fail 双块）。

`promote` action：按 glob 批量改某 MCP server 下的工具 permission（如把 amap 的 `search_*` 全部提到 safe），持久化到 `MCPServerConfig.tool_override_permission`，重启保留。

---

## 网页搜索的实现

`backend/tools/builtins/web_search.py` 采用 **Tavily 优先 + 三级回退** 的 provider 链。每一级 best-effort，前一级失败或无结果就自动落到下一级，全部失败才向 agent 返回 `ok=False`。

| 顺序 | Provider | 触发条件 | 实现 |
|---|---|---|---|
| 1 | **Tavily** | 配置了 `TAVILY_API_KEY` | `POST https://api.tavily.com/search`，`search_depth=advanced`，最多 10 条；语义检索质量最稳 |
| 2 | **DuckDuckGo HTML** | Tavily 未配置 / HTTP 错 / 空结果 | `POST https://html.duckduckgo.com/html/`，正则解析 `result__a` + `result__snippet` 块，自动还原 `/l/?uddg=` 重定向真实 URL |
| 3 | **Bing HTML** | DuckDuckGo 失败（验证码 / 标记变化） | `GET https://www.bing.com/search?setlang=zh-cn`，正则解析 `<li class="b_algo">`，解码 `bing.com/ck/a?...&u=` 重定向 |
| 4 | **SearXNG**（可选） | 配置了 `JIHARN_SEARXNG_URL` 或 `SEARXNG_URL` | 自托管 meta-search 实例的 `/search?format=json` 接口，作为兜底 |

特性：

- **失败信息透明**：错误字符串明确写出哪一级 provider 失败、为什么（HTTP 码 / non-json / empty results / captcha）
- **结果归一**：所有 provider 输出统一格式 `{title, url, snippet}`，agent 只看到一种 schema
- **超时统一**：默认 20s，单个 provider 超时不影响后续回退
- **零配置可用**：什么 key 都不配也能跑（DuckDuckGo + Bing 双 HTML 直接用）；Tavily 是质量加成，不是必须

`web_search` 工具自身权限为 `safe`，read-only，可并发。

---

## GraphRAG 系统的实现

把"记忆 / 论文 / 知识模式 wiki 页"通过 LLM 抽取成结构化知识图谱，写入 Neo4j，前端可视化。整个 GraphRAG 不在同步请求路径上 —— 用户发消息时永远只读缓存，抽取在后台异步发生。

### 双 Schema

`backend/graph/llm_extractor.py` 定义两套抽取 prompt：

| Schema | 节点类型 | 边类型 | 触发来源 |
|---|---|---|---|
| `paper` | `Paper` / `Keyword` / `Author` / `Venue` | `has_keyword` / `authored_by` / `published_at` | wiki 输出页（来自 `knowledge_ingest` 写入或论文导入）|
| `memory` | `Memory` / `Topic` / `Preference` / `Entity` | `about` / `prefers` / `mentions` / `relates_to` | `UserMemory` 行 |

抽取严格要求 JSON 输出；`_extract_json_object` 兼容 plain / `` ```json `` fenced / 前缀散文三种回包；id 强制小写 slug，Paper / Memory 固定 id 保证幂等。

### 缓存

`backend/graph/cache.py` —— 每条记录一份 JSON sidecar：

- 缓存键 = `sha1(record_content[:4000])[:16]`，内容变化即自动失效
- 原子写：`tempfile.mkstemp` + `os.replace`
- Fail-open 读：缓存损坏不影响请求路径

### 构建器

`backend/graph/builder.py` —— `KnowledgeGraphBuilder.build_from_records(records)`：

- 输出 `GraphSnapshot(nodes, edges, mindmap_branches, review)`
- 节点带 `knowledge_base_id` 分库标签，可按 KB 渲染独立子图
- mindmap 自动按 KB 分组（Entities / Relations 两支）
- LLM 提取失败时落回启发式抽取（关键词共现 + 类型映射），保证页面总是有内容

### 调度与后台管线

| 模块 | 职责 |
|---|---|
| `backend/graph/source.py` | 从 `UserMemory` 和 `workspace/knowledge_modes/*/wiki/` 收集 `GraphSourceRecord`；按 `knowledge_base_id` 分桶 |
| `backend/graph/scheduler.py` | `KnowledgeGraphScheduler`：异步触发抽取任务 |
| `backend/graph/nightly.py` | `NightlyGraphPipeline`：夜间全量重建，超时保护 |
| `backend/graph/notifier.py` | 图谱变更后通过 `dispatch_fn` 推送 IM 摘要 |
| `backend/graph/exporter.py` | 导出 JSON 快照 |
| `backend/tools/builtins/knowledge_ingest.py` | 工具内写完 wiki 页后异步 schedule 一次抽取，无阻塞 |

### 持久化

- 抽取结果落 **Neo4j 5**（`bolt://neo4j:7687`），节点 / 边 / 属性按 schema 入图
- JSON 缓存同时落 `workspace/.graph_cache/<kb>/<record_id>.json`
- 记忆侧落 **PostgreSQL + pgvector**

### REST

```
GET  /api/graph-rag                                总览（knowledge_bases + node/edge count + selected_node）
GET  /api/knowledge-bases                          KB 列表（合并 memory + filesystem 模式）
GET  /api/knowledge-bases/{kb_id}/graph?limit=100  返回 GraphSnapshot
POST /api/knowledge-bases/{kb_id}/rebuild-graph    强制 LLM 重抽取（60s 同步上限）
POST /api/knowledge-bases/{kb_id}/papers/import    论文批量导入触发抽取
```

---

## 知识与缓存三层

| 层 | 模块 | 内容 | 命中速度 |
|---|---|---|---|
| 答案缓存 | `backend/wiki/store.py` + `normalizer.py` + `crystallizer.py` | `(skill_id, normalized_query) → answer + TTL`；近义合并归一为 canonical key | 毫秒级 |
| 文档 wiki | `workspace/knowledge_modes/<mode>/wiki/` + `knowledge_ingest` 工具 | 写入页 markdown + `index.md` + `log.md`，按 mode 分库 | 文件读 |
| 知识图谱 | `backend/graph/` + Neo4j | LLM 抽取的结构化关系网络 | Neo4j Bolt |

三层互相独立，可独立 opt-in：某 skill 可只用答案缓存不参与图谱；某 mode 可只产 wiki 不缓存。

---

## 旅行领域包

`backend/domains/travel/`，专属子模块（不是 skill），处理高频且对实时性敏感的旅行场景：

| 模块 | 职责 |
|---|---|
| `realtime.py` | 12306 / 航班 / 天气实时查询，含车次时间正则解析 |
| `routing.py` | 多段路线编排（高铁 + 飞机 + 城内交通） |
| `visited_map.py` | 已游历地点图谱 |
| `visited_map_tool.py` | 暴露给 agent 的工具 |
| `api.py` | 旅行专属 REST 端点 |
| `bootstrap.py` | 子模块装载入口 |

---

## 技术栈

| 类型 | 技术 |
|---|---|
| Web 服务 | FastAPI + Uvicorn |
| Agent 编排 | 自研 AgentLoop + ContextEngine + ToolRegistry + Harness 控制面 |
| LLM | OpenAI 兼容（DeepSeek / Qwen / OpenAI 等） |
| 关系数据库 | PostgreSQL 16 + pgvector |
| 图数据库 | Neo4j 5 Community |
| 缓存 / Session | Redis 7（LRU 256MB） |
| 工具协议 | MCP（stdio + streamable-http） |
| 包管理 | npm / pip / uvx / git+ |
| 长期记忆 | PostgreSQL `UserMemory` 表 + JSONL 会话归档 |
| 知识库 | 文件型 markdown + LLM GraphRAG |
| 运行环境 | Python 3.11+ / Docker / Windows PowerShell |

---

## 快速开始

### 1. 克隆项目

```powershell
git clone https://github.com/Kkkirito-123/JiHarn.git
cd JiHarn
```

### 2. 配置环境变量

```powershell
copy .env.example .env
notepad .env
```

至少需要配置：

```env
OPENAI_API_KEY=your-llm-api-key
OPENAI_BASE_URL=https://api.deepseek.com/v1
OPENAI_MODEL=deepseek-chat
```

可选：

```env
JIHARN_ROUTER_LLM_ENABLED=true
JIHARN_ROUTER_LLM_MODEL=deepseek-v4-flash

WEIXIN_BASE_URL=http://...
WECOM_BOT_WEBHOOK=https://...

NEO4J_PASSWORD=jiharn123
```

### 3. Docker 一键启动（推荐）

```powershell
docker compose up -d --build
```

会拉起四个服务：

```text
jiharn           http://localhost:8020
postgres+pgvector localhost:5432
neo4j             http://localhost:7474  (browser) / bolt://localhost:7687
redis             localhost:6379
```

### 4. 验证

```powershell
docker compose exec jiharn python scripts/smoke_llm_graph.py          # LLM GraphRAG 抽取闭环
docker compose exec jiharn python scripts/mcp_e2e_check.py            # MCP stdio 端到端
docker compose exec jiharn python scripts/mcp_e2e_http_check.py       # MCP HTTP 端到端
docker compose exec jiharn python scripts/demo_e2e.py                 # 离线 demo（无需 LLM key）
docker compose exec jiharn python -m compileall -q backend scripts    # 编译检查
```

健康检查：`GET http://localhost:8020/api/health` → `{"status":"ok","version":"1.0.0"}`

八组件自检：`GET http://localhost:8020/api/doctor`

---

## 使用示例

### 论文查询

```text
帮我找几篇最近关于 LLM 长上下文的顶会论文
```

系统命中 `paper-search` skill，调用 arxiv + Semantic Scholar，排序去重后回 IM；同时把结果异步落入 wiki 页 → LLM 抽取 paper schema → 图谱可见。

### 旅行规划

```text
帮我规划下周五去成都三天的行程，预算 3000
```

进入 `domains/travel/`：行程编排 → 12306 实时余票 → 路线优化；若已查过相似问题，命中 wiki 缓存直接返回。

### 主动记住偏好

```text
我以后默认坐高铁不坐飞机
```

Intent Detector 识别 durable instruction，触发 background review fork 写入 `user_fact`；同时异步抽取 memory schema 图谱（`Memory --prefers--> Preference`）。下次规划行程时自动套用。

### 安装新工具

```text
我需要一个查实时航班的工具
```

Agent 检测能力缺口，从 MCP 注册表搜索候选；用户确认后走 `install_and_add` 一次完成安装与注册；可选 `promote` 把只读工具提到 safe，免后续确认。

### 定时任务

```text
每天早上 8 点把昨晚的 arxiv ai 论文整理推给我
```

`cron_manage(create)` 写入定时任务，到点跑 skill，结果统一推送 IM。

### 知识沉淀

```text
记一下：项目 X 的截止日是 6 月 30 日，负责人是张三
```

`knowledge_ingest` 写入指定 knowledge mode 的 wiki 页 → 异步抽取 → 图谱里出现 `Memory --mentions--> Entity(张三)` + `Memory --about--> Topic(项目 X 截止)` 节点。

---

## 能力分层说明

JiHarn 中不同概念的职责如下：

- **skills**
  - 行为模板和任务范式
  - 决定“怎么回答 / 怎么执行”

- **memory**
  - 用户偏好、历史上下文、长期事实
  - 决定“记住什么”

- **wiki**
  - 可复用答案缓存
  - 决定“什么可以直接复用”

- **knowledge_modes**
  - 面向特定主题或场景的知识库
  - 决定“某类知识如何组织”

- **graph**
  - 从记忆和知识中抽取关系网络
  - 决定“知识之间如何关联”

---

## 接入 IM 渠道

| 平台 | 标识 (`platform`) | 方向 | 状态 |
|---|---|---|---|
| 个人微信 | `weixin` | 双向 | ✅ **作者已端到端验证过**，下面给出完整步骤 |
| 企业微信群机器人 | `wecom_bot` | 仅出 | ⚠️ 代码与接口已提供，**未实测**，请自行调试 |
| 通用 Webhook | `webhook` | 双向 | ⚠️ 代码与接口已提供，**未实测**，请自行调试 |

`feishu` / `email` / `telegram` 在 `Settings` 里有 feature flag 但**尚未实现具体 adapter**，处于占位状态。

### 1. 个人微信（Weixin）

**实现原理**：vendored 自 Hermes Agent 的 iLink Bot 协议（MIT 协议，见 `THIRD_PARTY_NOTICES.md`），扫码后用拿到的 token 长轮询拉消息。

#### 一键搞定（推荐）

**前提**：JiHarn 主服务已经在跑（`docker compose up -d --build`）。

```powershell
docker compose run --rm weixin-login
```

`weixin-login` 是 `docker-compose.yml` 里专门为扫码注册场景准备的一次性服务，挂 `setup` profile（默认 `up` 不启动），复用 jiharn 的 image 和 `jiharn_workspace` named volume，所以凭据直接落到主容器能看到的位置。

CLI 会自动跑完整套流程：

1. 终端打印二维码 → 用手机微信扫
2. 凭据保存到 `workspace/credentials/weixin/accounts/<account_id>.json`（chmod 600）
3. 自动 `POST /api/gateways/weixin/reload` 让 gateway 热加载新凭据
4. 自动 `POST /api/delivery-targets` 注册一条 `platform=weixin` 的投递目标
5. 自动 `POST /api/delivery-targets/{id}/test` 给你的微信发一条测试消息

看到 `✓ 全部完成。请在微信里查收来自 iLink bot 的测试消息。` 就成了，打开微信能看到 `[JiHarn] test message for '我的微信'`。

#### 可选参数

通过 `docker compose run` 透传：

```powershell
# 自定义投递目标显示名
docker compose run --rm weixin-login `
  python -m backend.cli.weixin_login `
  --api-base http://jiharn:8020 --display-name "工作微信"

# 只扫码、不自动注册
docker compose run --rm weixin-login `
  python -m backend.cli.weixin_login `
  --api-base http://jiharn:8020 --no-auto-register
```

#### 手动流程（仅 `--no-auto-register` 时需要）

`--no-auto-register` 跑完后 CLI 会打印 PowerShell `Invoke-RestMethod` 三步命令，照着粘即可。或参考下面：

<details>
<summary>展开手动 PowerShell / curl 命令</summary>

```powershell
# 1. 注册 DeliveryTarget
$body = @{
    platform     = "weixin"
    target_type  = "user"
    target_id    = "<CLI 打印的 user_id>"
    display_name = "我的微信"
} | ConvertTo-Json

Invoke-RestMethod -Method Post `
  -Uri http://localhost:8020/api/delivery-targets `
  -ContentType "application/json" -Body $body

# 2. 热加载
Invoke-RestMethod -Method Post -Uri http://localhost:8020/api/gateways/weixin/reload

# 3. 发测试消息（id 用上一步返回的）
Invoke-RestMethod -Method Post -Uri http://localhost:8020/api/delivery-targets/1/test
```

</details>

### 2. 企业微信群机器人（WeCom Bot） ⚠️ 未实测

> 接口与代码路径都已铺好（`backend/gateways/wecom_bot.py`），作者本人未走通端到端流程。下面是按代码读出来的预期用法，**请自行调试**，遇到问题欢迎反馈。

**仅 outbound**——不能接收群消息，只能往群里推。适合 cron 告警 / 知识沉淀提醒。

**步骤**：

1. 群管理员添加群机器人，复制 webhook URL，形如：
   ```text
   https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=<uuid>
   ```

2. 注册 DeliveryTarget，`target_id` 直接填完整 webhook URL：

   ```powershell
   $body = @{
       platform     = "wecom_bot"
       target_type  = "webhook"
       target_id    = "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=xxx"
       display_name = "运维告警群"
   } | ConvertTo-Json

   Invoke-RestMethod -Method Post `
     -Uri http://localhost:8020/api/delivery-targets `
     -ContentType "application/json" -Body $body
   ```

3. 测试：

   ```powershell
   Invoke-RestMethod -Method Post -Uri http://localhost:8020/api/delivery-targets/2/test
   ```

   群里看到 `[JiHarn] test message for '运维告警群'` 即成功。

`OutgoingMessage` 带 `rich` 时会自动渲染为 `msgtype=markdown`（粗体 / 表格 / 链接卡片原生显示），失败回退纯文本。

### 3. 通用 Webhook（测试 / 自集成） ⚠️ 未实测

> 接口已挂载（`backend/gateways/webhook.py` + 路由），作者本人未在生产链路里跑过。同样**请自行调试**。

应用启动后自动挂载 `POST /api/gateways/webhook`。任何能发 HTTP 的客户端都可以模拟 IM 消息：

```powershell
$body = @{
    platform = "webhook"
    user_id  = "alice"
    text     = "今天天气怎么样"
} | ConvertTo-Json

Invoke-RestMethod -Method Post `
  -Uri http://localhost:8020/api/gateways/webhook `
  -ContentType "application/json" -Body $body
```

返回 `{"status":"accepted","message_id":"..."}`，agent 处理完之后把回复打到 `jiharn` 容器 stderr（webhook 是 push-only 没有真实 outbound 通道）。可用于跑 e2e 测试 / 自己接其它 IM。

### 4. 排查清单

| 现象 | 排查点 |
|---|---|
| `weixin reload` 报 `gateway not registered` | `pip install aiohttp cryptography qrcode`（缺一不可） |
| 扫码后 CLI 卡死 480s | 网络无法访问 `ilinkai.weixin.qq.com`，需放行 |
| 发消息 errcode=-14 | session 过期，gateway 会自动重连一次；连续多次失败需重新跑 `weixin_login` |
| WeCom 群机器人 errcode!=0 | 看 `workspace/logs` 或 `docker compose logs jiharn`；常见原因：webhook key 拼错 / 群机器人被禁用 / 频率超限 |
| `/api/delivery-targets/{id}/test` 502 | gateway 没注册成功，先看 `/api/gateways` 列表里是否含目标 platform |

健康概览：`GET /api/gateways` 列出所有已注册 gateway 的 kind / configured / 收发计数。

---

## API 概览

| 功能 | 方法 | 路径 |
|---|---|---|
| 健康检查 | GET | `/api/health` |
| 八组件自检 | GET | `/api/doctor` |
| 运行时概览 | GET | `/api/runtime` |
| 网关列表与计数 | GET | `/api/gateways` |
| 记忆 CRUD | GET/POST/DELETE | `/api/memory` |
| 记忆 pin / archive | POST | `/api/memory/{id}/pin` |
| 技能列表 | GET | `/api/skills` |
| 技能审查触发 | POST | `/api/curator/run` |
| 定时任务 CRUD | GET/POST/DELETE | `/api/cron` |
| 投递目标 | GET/POST | `/api/delivery-targets` |
| 等待确认 | GET | `/api/confirmations` |
| 工具列表 | GET | `/api/tools` |
| LLM 状态 | GET | `/api/llm` |
| MCP server 列表 | GET | `/api/mcp/servers` |
| MCP 安装 | POST | `/api/mcp/install` |
| MCP 安装 + 注册 | POST | `/api/mcp/install_and_add` |
| 已安装包列表 | GET | `/api/mcp/installed` |
| 知识库列表 | GET | `/api/knowledge-bases` |
| 知识库图谱 | GET | `/api/knowledge-bases/{id}/graph` |
| 图谱重抽取 | POST | `/api/knowledge-bases/{id}/rebuild-graph` |
| 论文批量导入 | POST | `/api/knowledge-bases/{id}/papers/import` |
| GraphRAG 总览 | GET | `/api/graph-rag` |
| Wiki 缓存查询 | GET | `/api/wiki` |
| Review 触发 | POST | `/api/review` |
| 维护任务 | POST | `/api/maintenance` |
| 夜间任务状态 | GET | `/api/nightly` |
| 插件列表 | GET | `/api/plugins` |

---

## 版本状态说明

- **已验证**：微信接入、离线 demo、GraphRAG smoke、MCP 端到端脚本
- **部分验证**：企业微信群机器人、通用 Webhook、部分知识模式
- **设计中 / 占位**：Feishu、Email、Telegram 等未完整实现的 adapter

---

## 项目结构

```text
JiHarn/
├── backend/
│   ├── app.py                FastAPI 入口
│   ├── agent/                AgentLoop / Guardrails / Provenance / Router / FailureLearning  ← 核心层
│   ├── api/                  HTTP 路由（含健康 / 记忆 / cron / MCP / GraphRAG 等）             ← 外壳层
│   ├── gateways/             IM 适配 + 计数器                                                ← 外壳层
│   ├── memory/               记忆子系统                                                      ← 核心层
│   ├── skills/               技能子系统（loader / curator / guard / usage / history）        ← 核心层
│   ├── tools/                工具子系统（base / registry / builtins）                        ← 工具层
│   ├── mcp/                  MCP 子系统（installer / manager / connection / store）          ← 工具层
│   ├── graph/                LLM GraphRAG（extractor / cache / builder / nightly / source）  ← 核心层
│   ├── wiki/                 答案缓存 + crystallizer + normalizer + geo_store                ← 核心层
│   ├── cron/                 定时任务                                                        ← 核心层
│   ├── domains/travel/       旅行领域包（realtime / routing / visited_map）                  ← 核心层
│   ├── harness/              控制面（progress / observability / operations）                 ← 核心层
│   ├── plugins/              插件运行时                                                      ← 工具层
│   ├── runtime/              运行时状态概览                                                  ← 核心层
│   ├── llm/                  LLM 客户端 + sanitize                                           ← 核心层
│   ├── storage/              文件 / 对象存储抽象                                             ← 核心层
│   ├── db/                   SQLAlchemy 模型 + 轻量迁移                                      ← 核心层
│   ├── rich/                 富文本渲染                                                      ← 核心层
│   ├── bootstrap/            子系统装载                                                      ← 核心层
│   ├── cli/                  命令行入口                                                      ← 外壳层
│   └── core/                 配置
├── workspace/                                                                                ← 用户数据
│   ├── skills/               磁盘技能（SKILL.md）                                             ← 工具层（用户可手写）
│   ├── memory/               记忆持久化（会话归档）
│   ├── knowledge/            通用知识库
│   ├── knowledge_modes/<m>/  分模式知识库（MODE.md + schema.md + wiki/ + raw/）              ← 工具层
│   └── logs/                 运行日志（mcp-install.log / mcp-stderr.log）
├── config/                   配置（mcp_servers.yaml）                                        ← 工具层
├── data/                     SQLite fallback / 持久化
├── scripts/
│   ├── smoke_llm_graph.py    GraphRAG LLM 抽取闭环
│   ├── demo_e2e.py           离线 demo（无需 LLM key）
│   ├── mcp_e2e_check.py      MCP stdio 端到端验证
│   ├── mcp_e2e_http_check.py MCP HTTP 端到端验证
│   ├── mcp_mock_server.py    用于测试的本地 MCP 服务器
│   └── build_visited_map.py  生成旅行已游历地点快照
├── Dockerfile                                                                                ← 外壳层
├── docker-compose.yml        jiharn + postgres + neo4j + redis 四服务                       ← 外壳层
├── docker-entrypoint.py
├── requirements.txt
├── .env.example
└── THIRD_PARTY_NOTICES.md
```

---

## 验证与质量

```powershell
docker compose exec jiharn python -m compileall -q backend scripts    # 编译检查
docker compose exec jiharn python scripts/smoke_llm_graph.py          # GraphRAG LLM 抽取闭环
docker compose exec jiharn python scripts/mcp_e2e_check.py            # MCP stdio 端到端真子进程
docker compose exec jiharn python scripts/mcp_e2e_http_check.py       # MCP HTTP 端到端真子进程
docker compose exec jiharn python scripts/demo_e2e.py                 # 离线 demo（无需 LLM key）
```

---

## 配置项

完整字段见 `backend/core/config.py`。所有项支持环境变量覆盖（前缀 `JIHARN_` 或工具自带前缀如 `OPENAI_` / `NEO4J_`）。

```env
# LLM
OPENAI_API_KEY=
OPENAI_BASE_URL=
OPENAI_MODEL=

# 可选 intent router（Flash 小模型预筛）
JIHARN_ROUTER_LLM_ENABLED=false
JIHARN_ROUTER_LLM_MODEL=

# 记忆
JIHARN_MEMORY_MAX_ENTRIES=200
JIHARN_MEMORY_MAX_ENTRY_CHARS=500

# 工具安全
JIHARN_TOOL_GUARDRAILS_HARD_STOP_ENABLED=true
JIHARN_SKILL_GUARD_ENABLED=true
JIHARN_SKILL_GUARD_STRICT_FOR_AGENT=true

# 上下文压缩
JIHARN_CONTEXT_SUMMARY_ENABLED=true
JIHARN_CONTEXT_SUMMARY_THRESHOLD_CHARS=49152

# GraphRAG
JIHARN_GRAPH_LLM_ENABLED=true

# 后端服务
DATABASE_URL=postgresql+psycopg://jiharn:jiharn@postgres:5432/jiharn
NEO4J_URI=bolt://neo4j:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=jiharn123
JIHARN_REDIS_URL=redis://redis:6379/0

# MCP
JIHARN_MCP_ENABLED=true

# 网页搜索（全部可选；不配也能跑 DuckDuckGo + Bing）
TAVILY_API_KEY=
JIHARN_SEARXNG_URL=
```

---

## License

本项目代码以 **MIT License** 发布。

项目设计参考了以下开源项目，公开发布时请遵守各自的许可与署名要求：

- **[Hermes Agent](https://github.com/NousResearch/hermes-agent)**（MIT，© 2025 Nous Research）
  - **代码 vendored**：`backend/gateways/_vendor/weixin_ilink.py` 是 Hermes `gateway/platforms/weixin.py` 的 iLink Bot 协议精简移植（MIT 协议文头已内嵌）
  - **设计参考、Python 重新实现**：长期记忆生命周期 + `<memory-context>` 围栏注入（`backend/memory/`）、tool-call 三模式 guardrail（`backend/agent/tool_guardrails.py`）、trajectory 二阶段压缩（`backend/agent/trajectory.py`）、tool-context 通过 `contextvars` 透传（`backend/agent/tool_context.py`）、skill_manager 六动作 + `metadata.hermes.*` schema（`backend/tools/builtins/skill_manage.py` + `workspace/skills/`）、cron+skill 工作流（`backend/tools/builtins/cron_manage.py`）、`mcp-discovery` / `systematic-debugging` 两个 skill 改编
- **[OpenClaw](https://github.com/steipete/openclaw)**（MIT，© 2025 Peter Steinberger）
  - **设计参考、Python 重新实现**：工具三维元数据（read-only / concurrency-safe / destructive）+ permission 三档（safe / confirm / deny）+ MCP 安装安全管线（`--ignore-scripts` 默认 + 参数白名单 + 子进程超时），位于 `backend/tools/` 与 `backend/mcp/`
- **[nvk/llm-wiki](https://github.com/nvk/llm-wiki)**（公开设计笔记，无源码 vendor）
  - **设计参考、Python 重新实现**：知识沉淀（"recall, don't regenerate"）的核心机制 —— atomic-fact 结晶（`backend/wiki/crystallizer.py`）、Wiki v2 frontmatter 字段（`confidence` / `sources` / `aliases` / `superseded_by` / `last_confirmed_at`，见 `backend/db/models.py`）、置信度三档与遗忘曲线（`backend/wiki/store.py`）、`skills → workspace/knowledge/wiki/` 概念页 + `[[wikilinks]]` 树（`backend/skills/consolidator.py`）
- **[andrej-karpathy-skills](https://github.com/forrestchang/andrej-karpathy-skills)**（MIT，Forrest Chang 整理自 [Andrej Karpathy 推文](https://x.com/karpathy/status/2015883857489522876)）
  - **prompt 参考**：四条原则（Think Before Coding / Simplicity First / Surgical Changes / Goal-Driven Execution）译写为中文 `KARPATHY_CODING_PRINCIPLES` 常量，拼入 `SYSTEM_PROMPT_DM` 与 `SKILL_REVIEW_PROMPT`

完整授权声明（含每个上游 MIT 全文）见 [`THIRD_PARTY_NOTICES.md`](./THIRD_PARTY_NOTICES.md)。后续引入任何第三方代码也统一登记到那个文件。
