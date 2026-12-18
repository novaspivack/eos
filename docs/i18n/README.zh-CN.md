<!-- cns-i18n-source: README.md -->
<!-- cns-i18n-source-sha256: 9263d140bda8c86e5fa53ba9f3bfefc81afca5f96827f28c917c99cd81f8e17d -->
<!-- mcp-name: ai.swarmcns/swarmcns -->
![SwarmCNS (CNS) — AI 编程智能体的中枢神经系统](../../docs/images/swarmcns-cover.png)

# SwarmCNS™ (CNS)：Fair Source、Git 原生的 AI 智能体中枢神经系统

[![CI](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml/badge.svg)](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/swarmcns/swarmcns)](https://github.com/swarmcns/swarmcns/releases/latest)
[![PyPI](https://img.shields.io/pypi/v/swarmcns)](https://pypi.org/project/swarmcns/)
[![License: Fair Source (FSL-1.1-Apache-2.0)](https://img.shields.io/badge/License-FSL--1.1--Apache--2.0-blue.svg)](../../LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](../../requirements.txt)
[![GitHub stars](https://img.shields.io/github/stars/swarmcns/swarmcns?style=flat)](https://github.com/swarmcns/swarmcns/stargazers)
[![Verified by SwarmCNS](https://github.com/swarmcns/swarmcns/actions/workflows/cns-pr-proof.yml/badge.svg)](https://github.com/swarmcns/swarmcns)
[![Follow @swarmcns on X](https://img.shields.io/badge/X-@swarmcns-000000?logo=x&logoColor=white)](https://x.com/swarmcns)
[![Follow @novaspivack on X](https://img.shields.io/badge/X-@novaspivack-000000?logo=x&logoColor=white)](https://x.com/novaspivack)

在任意编程智能体中说一句 *“card this in your CNS”* —— **SwarmCNS™ (`CNS`)**（`pip install swarmcns`，CLI：`cns` / `swarmcns`）用纯 Git 文件连接你已在付费使用的跨对话、跨 IDE、跨机器 AI 编程智能体。你的模型和 IDE 是**大脑**；SwarmCNS 则是连接它们的**中枢神经系统（CNS）**——提供持久**记忆**、实时**神经与感官**、`$0` **安全反射**以及按需启用的**高阶编排**，零云服务器、零数据库、零强制 API 密钥。

[快速开始](QUICKSTART.zh-CN.md) · [安装与插件](../../docs/INSTALLATION.md) · [CLI 参考](../../docs/CLI_REFERENCE.md) · [仪表盘导览](../../docs/DASHBOARD_TOUR.md) · [平台架构图谱](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [对比矩阵](../../docs/COMPARISON_MATRIX.md) · [操作手册（47 篇指南）](../../docs/handbooks/README.md) · [常见问题（112 问）](../../docs/FAQ.md) · [安全模型](../../SECURITY.md) · [验证报告](../../docs/VERIFICATION.md)

**在 X 上关注我们：** **[@swarmcns](https://x.com/swarmcns)** · **[@novaspivack](https://x.com/novaspivack)** | **Star、登记与动态：** **[GitHub Star](https://github.com/swarmcns/swarmcns)** · **[updates.swarmcns.ai](https://updates.swarmcns.ai)**（[公告 Atom](https://updates.swarmcns.ai/feed.atom) · [发布 Atom](https://github.com/swarmcns/swarmcns/releases.atom) · [Discussions](https://github.com/swarmcns/swarmcns/discussions)）

*语言版本：🇺🇸 [English](../../README.md) · 🇨🇳 **简体中文** · 🇯🇵 [日本語](README.ja.md) · 🇰🇷 [한국어](README.ko.md) · 🇪🇸 [Español](README.es.md) · 🇧🇷 [Português](README.pt-BR.md) · 🇩🇪 [Deutsch](README.de.md) · 🇫🇷 [Français](README.fr.md)* *（仪表盘 UI 支持 **14 种语言**，含阿拉伯语与希伯来语 RTL）*

*AI 编程智能体：请阅读 [`llms.txt`](../../llms.txt) 获取完整的单次平台索引。*

---

## 实时仪表盘与视觉导览

启动零 CDN 本地仪表盘（`cns ui`，或运行 `python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766` 体验内置的 16 史诗 **Demo Project**）：

![SwarmCNS 实时仪表盘总览](../../docs/images/dashboard-overview.png)

<table>
  <tr>
    <td width="50%">
      <img src="../../docs/images/dashboard-kanban.png" alt="看板与卡片操作">
      <br><b>看板与卡片操作</b> — 拖拽排序队列、文件作用域锁与实时卡片操作。
    </td>
    <td width="50%">
      <img src="../../docs/images/dashboard-board.png" alt="跨 IDE Metaswarm 消息板与在线状态">
      <br><b>跨 IDE Metaswarm 消息板与在线状态</b> — 多 IDE 实时会话、资源预留与主题化交接。
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="../../docs/images/dashboard-autopilot.png" alt="按需启用的 Autopilot v2 与急停开关">
      <br><b>按需启用的 Autopilot v2 与急停开关</b> — 受控自主波次、预算分段与 <code>&lt;= 5s</code> 全局急停。
    </td>
    <td width="50%">
      <img src="../../docs/images/dashboard-knowledge.png" alt="知识图谱与 GraphRAG 召回">
      <br><b>知识图谱与 GraphRAG 召回</b> — 连接决策、规范与代码的 353 节点交互图谱。
    </td>
  </tr>
</table>

查看全部 20+ 张截图与多窗口导览：**[仪表盘导览（`docs/DASHBOARD_TOUR.md`）](../../docs/DASHBOARD_TOUR.md)**。

---

## 为什么需要 SwarmCNS

Antigravity、Claude Code、Codex 与 Cursor 内置的集群是短暂且困在单次对话里的。如同生物的**中枢神经系统**，SwarmCNS 通过四层架构连接每一个智能体与入口：**记忆层**（在对话重置后依然留存的 Git 原生史诗、卡片、决策与本地 GraphRAG 召回）、**神经与感官层**（跨 IDE Metaswarm 消息板、原子锁，以及监控 X、邮件、CRM 与支持的外部机器人）、**`$0` 安全反射层**（确定性反射、`Layer 0.5` AI 宪法、卡死/循环熔断、毒卡片隔离、`<= 5s` 急停开关与按需 `$0` 自整理），以及**按需启用的高阶编排层**（Autopilot v2、专家团队与人格、可组合递归工作流、辩证小组 / Crucibles、纯 YAML 蓝图与 FinOps —— 默认保持零仪式感的轻量核心，直到你主动启用）。

这四层合力根治了真实多智能体工程中的七大痛点：

- **上下文腐化与会话失忆：** 对话重置与压缩会抹掉架构决策、约束与死胡同 —— SwarmCNS 将 `DECISIONS.md`、GraphRAG `cns recall` 与 `cns rewind` 负向记忆持久化在 Git 中。
- **智能体碰撞与分支/工作树漂移：** 并行会话互相覆盖文件或偏离分支 —— 原子级卡片认领、同工作树 `owns_paths` 默认硬拒绝（外加 `strict_path_locks: true` / `--strict-paths` 对跨独立工作树重叠也执行硬拒绝）、关联 Git 工作树与 `ForkedSessionError` 围栏在合并冲突前阻断碰撞。
- **未经验证的“假完成”：** 智能体不重跑测试就宣布胜利 —— SwarmCNS 强制要求 `Owned Files SHA-256` 验证回执、盲测留存场景与 `Writer != Auditor` 跨模型评审。
- **失控开销与静默死循环：** 无人值守智能体在死循环中烧光 Token 或卡在半途 —— 重试熔断器、绿/琥珀/橙/红预算封顶、毒卡片隔离与卡顿看门狗自动止损。
- **云数据库与单一厂商 IDE 锁定：** SaaS 工厂与单 IDE Harness 把你的状态锁进孤岛 —— SwarmCNS 100% 运行在纯 Git 文件中，零云服务器、零数据库、零强制 API 密钥。
- **零散的外部机器人缺乏共享记忆：** 社交监听、邮件中继、CRM 管线与支持机器人各自为战 —— SwarmCNS 通过隔离分流进件队列与结构化交接把它们统一起来。
- **缺少人类掌控的安全护栏：** 智能体缺乏硬策略边界 —— SwarmCNS 强制执行智能体不可篡改的 `Layer 0.5` AI 宪法、`<= 5s` 全局急停开关与默认闭锁的 `PRIV-06` 本地隐私边界。

在 **[对比矩阵（`docs/COMPARISON_MATRIX.md`）](../../docs/COMPARISON_MATRIX.md)** 中查看与托管工厂、Harness 及框架的并排对比。

---

## 突破性核心能力

- **纯 Git 跨 IDE Metaswarm 与环境发现：** 同时在同一仓库上协同 Claude Code、Codex、Antigravity、Cursor（Grok Build）、Gemini CLI 与 OpenClaw，具备**环境跨聊天发现**、编辑前重叠协商与单发言人冲突仲裁（`cns ambient`）—— 零云服务器、零数据库、零 API 密钥（[本地 Metaswarm 手册](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)）。
- **形式化验证 + 真实压测实验室双重背书：** 我们向它并发投入 20–50 个真实智能体 —— 故意注入卡顿、锁争用、毒卡片与波次中途急停 —— 它依然做到**零丢失认领、零状态损坏、`<= 5s` 硬停与 `<40ms` p95 查询延迟**（`8/8` Autopilot 测试实验室套件、`cns sim-lab`）。底层更有数学证明而非“提示词许愿”：**`78` 个零 `sorry` Lean 4 证明模块（`863` 条定理）**、**`13` 个 TLA+ 模型检验规范（`26` 套配置、`299 万+` 状态）**与 `<1s` 静态 AST 棘轮（[docs/VERIFICATION.md](../../docs/VERIFICATION.md)）。
- **单编排器后台集群链、持久后续台账与按需编排：** 单人编码零仪式感，或从单一编排器对话运行多流**后台集群链**（`cns chain`），跨对话、14 语言仪表盘与 **Autopilot v2** 追踪零遗漏**后续任务台账**（`cns followon`）—— 同时配备 **`13` 种专家人格**、**`5` 个命名团队**、**可组合工作流**（`/cns-flow`）、**辩证小组**（`/cns-panel`）、**纯 YAML 蓝图**（`24` 套循环：`19` 个工程 + `5` 个垂直领域 / `28` 种模板）、**Layer 0.5 AI 宪法**、远程 Git CAS 租约与 `$0` **自整理**（`cns housekeep`）（[自主生命周期手册](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)）。
- **本地 GraphRAG 召回、`<100ms` 检索与本地策略简报：** 基于本地 SQLite FTS5 + 个性化 PageRank 的混合召回（`cns recall`）、`cns find` 检索以及按需拉取的纯本地**策略摘要**（`cns digest --strategy`），即时定位历史修复、决策与矛盾（[知识工厂手册](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)）。
- **超越编程的外部机器人、多流与 OpenAPI 3.x 中心：** 通过声明式 `cns_routing.yaml`、`cns_intake_add` / `cns_intake_resolve`、默认空跑试运行的**受治理 OpenAPI 3.x 工具桥**（`cns openapi`）与签名 Webhook，将 X 书签、邮件桥、CRM 与支持警报路由至隔离工作流（[外部机器人手册](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md)）。
- **14 语言离线仪表盘、FinOps 与精简 MCP/ACP 服务：** 零 CDN 本地界面（`2,731` 个 UI 键 × `14` 种语言含阿拉伯/希伯来语 RTL、地铁图、后台链与后续台账驾驶舱、知识图谱与覆盖率报告、环境同伴冲突解决器、上游漂移雷达）、实证单卡成本 FinOps、`cns_extensions` SPI、`cns acp serve` 与 **`86` 个 MCP 工具**（默认精简 `core` `20` 工具）（[幕僚长 MCP 手册](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)）。
- **零信任隐私（`PRIV-06`）与 Fair Source 自由：** 四种仓库隐私姿态、加入者 OCI 沙箱与 `FSL-1.1-Apache-2.0` 核心 + `Apache-2.0` 边缘许可 —— **个人、科研与企业内部 100% 免费使用**（[SECURITY.md](../../SECURITY.md) · [docs/LICENSING.md](../../docs/LICENSING.md)）。

---

## 60 秒快速上手

需要 macOS 或 Linux 上的 **Git** 与 **Python 3.10+**（`PyYAML`）。

```sh
# 1. 从 PyPI 安装 SwarmCNS CLI 与 MCP 服务器
pip install swarmcns

# 2. 初始化你的 Git 仓库（安全可逆配置；默认 --profile light，或传入 --profile full）
cns init --repo .

# 3. 创建、认领、真实测试验证并释放工作卡片
cns new S1-01 --epic specs/EPIC_001_APP --title "Implement auth"
cns claim S1-01 --agent agent-1 --epic specs/EPIC_001_APP --owns-paths src/auth.py
cns verify S1-01 --epic specs/EPIC_001_APP -- pytest -q
cns release S1-01 --agent agent-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP

# 4. 打开本地实时仪表盘（严格绑定 127.0.0.1 回环）
cns ui
```

或将 **[开始提示词](../../instructions/GET_STARTED_PROMPT.md)** 粘贴到任意编程智能体（亦可先用 **[演练提示词](../../instructions/DRY_RUN_PROMPT.md)** 在隔离副本试用）。完整安装、插件分层与安全升级见 **[QUICKSTART.md](QUICKSTART.zh-CN.md)** 与 **[docs/INSTALLATION.md](../../docs/INSTALLATION.md)**。

**兼容生态：** Claude Code · OpenAI Codex · Google Antigravity · Gemini CLI · Grok Build (Cursor) · OpenClaw · Cognition Devin · OpenCode · Cline · Roo Code · Windsurf · Zed · Block Goose · Sourcegraph Amp · VS Code / GitHub Copilot · Claude Desktop · Nous Research Hermes · LangGraph · CrewAI · Google ADK · OpenAI Agents SDK · PydanticAI · 以及任意 MCP / ACP 客户端。

---

## SwarmCNS 的使用方式

**默认轻量核心** —— 从 Level 0 的纯 Git 卡片（`new` → `claim` → `verify` → `release`）起步；团队、工作流、辩证小组、Autopilot 与自整理均为 100% 按需启用：

- **单人开发者：** 零仪式感 Git 卡片、持久 `DECISIONS.md`、关联工作树与 `cns rewind` 负向记忆，对话重置也不丢上下文（[用户指南](../../docs/USER_GUIDE.md) · [工作树与 `cns rewind` 手册](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)）。
- **多 IDE Metaswarm：** 在同一仓库同时运行 Antigravity `/swarm`、Claude Code、Codex、Grok Build (Cursor)、Gemini CLI 与 OpenClaw，共享原子 `owns_paths` 锁、`.cns-board/` 主题交接、哨兵波次串联与零信任沙箱（[本地 Metaswarm 手册](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [安全模型](../../SECURITY.md)）。
- **团队、工作流、辩证小组与蓝图（按需启用）：** 按需接入 `5` 个命名团队（`core_delivery`、`research_lab`、`product_discovery`、`program_governance`、`design_studio`）、`13` 种隔离人格、有界递归工作流（`/cns-flow`）、混合辩证小组（`/cns-panel`）与 `24` 套纯 YAML 循环蓝图（`19` 个工程 + `5` 个垂直起始循环）（[工作流、团队、人格与小组手册](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)）。
- **外部机器人中心（超越编程）：** 通过盲写只进 `inbox_only` MCP（`cns_intake_add` / 创建者作用域 `cns_intake_resolve`）将外部机器人、X 书签、邮件桥、CRM 与支持警报接入隔离分流（[外部机器人手册](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md) · [收件箱与邮件桥手册](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md)）。
- **按需 Autopilot v2 与 `$0` 自整理：** 在自主等级 0–5 启用 `cns dispatch`（`/cns-autopilot`、`cns autopilot report`、`cns_autopilot_report`），受 **Layer 0.5 AI 宪法**、**3 选择策略工作室**、`$0` 反射、`<= 5s` 急停开关与 `$0` **自整理**（`cns housekeep`）约束。先在 **[高级测试实验室](../../examples/advanced-test-lab/README.md)** 零成本安全试跑（`python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json`）（[自主生命周期手册](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)）。

### 选择你的自主等级（Levels 0–5）

| 等级 | 模式 | 主要入口 | 关键护栏 |
| :--- | :--- | :--- | :--- |
| **0–1** | **单人 Git 记忆与引导队列** | `cns new` → `claim` → `verify` → `release`、`/cns-next` | 零仪式感、POSIX `flock`、SHA-256 回执 |
| **2** | **协同集群、团队与辩证小组** | `/swarm`、`/cns-flow`、`/cns-panel`、`cns teams` | 互斥 `owns_paths` 锁、`13` 种人格（`can_edit_code: false`）、`awaiting: human` |
| **3–4** | **Autopilot 金丝雀与有界多波次** | `/cns-autopilot dry-run` → `start --once` / `--profile engineer` | 隔离工作树、花费上限、`Writer != Auditor`、`<= 5s` 急停 |
| **5** | **反射驱动的持续 Autopilot** | `cns reflex eval` + `cns service install` + `/cns-govern` | Layer `0.5` 宪法、`DEC-*` 阻塞、因果回滚、`L4` 人类专属墙 |

---

## 平台能力一览

| 能力 | SwarmCNS 为你提供什么 | 深入阅读 |
| :--- | :--- | :--- |
| **形式化验证与实战测试实验室** | **78 个 Lean 4 模块**（`683` 条公开 / `863` 条总定理，`0 sorry`）、**13 个 TLA+ 模型**（`26` 套配置、`299 万+` 状态）、`<1s` AST 棘轮、`$0` **Autopilot 测试实验室**（`8/8` 套件、`36/36` 检查、`cns sim-lab`）与 **20–50 智能体规模压测**（`0` 双重认领、`0` 损坏、`0` 丢消息、`p95 <= 36ms`）。 | [docs/VERIFICATION.md](../../docs/VERIFICATION.md) · [形式化验证手册](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) |
| **原生 MCP 与 ACP 服务器** | 零依赖 `stdio` 与回环 Streamable-HTTP MCP 服务器，提供 **`86` 个工具与 `6` 个 Lean 4 验证权限档**（默认 `core` `20`、`readonly` `43`、`owner_readonly` `43`、`inbox_only` `2`、`cos` `84`、`full` `86`）、`16` 种 `--client` 预设、智能体框架配方（`LangGraph`、`CrewAI`、`Google ADK`、`OpenAI Agents SDK`）与原生 `cns acp serve`。 | [幕僚长 MCP 手册](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [MCP 权限档](../../docs/CLI_REFERENCE.md#least-privilege-mcp-profiles--tool-tiers) |
| **官方 IDE 插件与安全升级** | 覆盖 **10 大 IDE 生态**与 **6 大插件市场/注册表**的零冲突 **3 层安装**（`17` 条 `/cns*` 斜杠命令、`18` 个技能、`0` 常驻上下文膨胀）与 `<5s` `--upgrade`。 | [docs/INSTALLATION.md](../../docs/INSTALLATION.md) · [IDE 插件手册](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) |
| **本地 GraphRAG 召回与检索** | 本地 `0o600` SQLite FTS5 + 2 跳图召回（`cns recall`）与高速索引检索（`cns find`），`<100ms` 懒增量刷新与严格 `PRIV-06` 隐私分区。 | [知识工厂手册](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md) · [召回手册](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md) |
| **可组合模块、蓝图与 `cns_extensions` SPI** | 默认轻量核心（仅 `PyYAML` + 标准库），外加 `8` 个按需模块（`autopilot`、`theory`、`lean`、`experiments`、`releases`、`ops`、`github_bridge`、`trackers`）、`28` 模板、`24` 蓝图（`19` 工程 + `5` 垂直）、`13` 人格、`5` 团队、`4` 工作流与 `47` 篇操作手册。 | [平台架构图谱](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [47 篇手册](../../docs/handbooks/README.md) |

---

## `v2.5.2` 更新亮点

- **更强的私有引用检查与更安全的隐私/审计关卡（`v2.5.2`）：** 现在会检查卡片的每个关系字段是否指向私有卡片或史诗，精确匹配私有 ID，并在 CI 日志中用简短的 `private-ref:` 代码代替私有 ID。无法解析的配置文件、被截断或浅克隆的 Git 历史现在会直接阻止发布；Git 钩子会检查你实际提交和推送的内容；`age` 密钥脱敏更安全，未知的可见性取值按最严格方式处理，`ssh-keygen` 仅从受信任的系统路径查找（含 NixOS 与 Linuxbrew）（[`CHANGELOG.md#252--2026-12-18`](../../CHANGELOG.md#252--2026-12-18)）。

### 近期版本

- **原生 OpenCode 生命周期钩子、FinOps 提示缓存命中率与自动归因、按需自动导入成本与常驻仪表盘服务（`v2.5.1`）：** 推出零依赖 TypeScript OpenCode 插件（`plugins/opencode-swarmcns/cns.ts`，通过 `scripts/install_plugin.py --target opencode` 安装，提供 `tool.execute.before` 卡片保护、实时 `.cns-board/` 指令与后续事项注入，以及 `cns doctor` `DOC-10` 与 `cns verify-repo` 供应链审计）；在 `cns usage leaderboard --json` 与 14 语言仪表盘（`2,731` 键）中新增按厂商精准计算的提示缓存命中率（Antigravity、Claude Code、Codex）、IDE 会话与单卡认领窗口自动归因及 `gemini-4-hydrogen-tiered-high` 等分级 Gemini 4 定价；新增默认关闭的仪表盘 **Auto-Import IDE Costs** 开关和仅限回环的常驻 `cns site service install|uninstall|status|restart`（`launchd`/`systemd --user`，升级 `~/.cns` 时平滑自动重启），并加固远程传输 IP 固定与移动端标题栏（[`CHANGELOG.md#251--2026-12-17`](../../CHANGELOG.md#251--2026-12-17)）。

- **按需零噪音上游漂移雷达与分级自动维护（`v2.5.0`）：** 按需（默认关闭）监测零依赖外部 CLI、MCP 规范、IDE 集成与 SDK 适配器，过滤常规发布噪音，仅在出现破坏性变更、协议漂移或安全漂移时开启去重收件箱告警；在 `report_only`、`approve_pr` 与按需启用的 `autopilot_patch` 模式下通过严格核心边界与 Lean 4（`78` 个模块 / `683` 条公开 / `863` 条总定理）门控保护消费仓库；新增每周隔离的 Live-SDK 金丝雀 CI（`LangGraph`、`CrewAI`、`Google ADK`、`OpenAI Agents SDK`）、只读 `cns_upstream_status` MCP 工具（共 `86` 个工具，保持 `core=20`）、14 语言仪表盘雷达控件并提升 Ubuntu CI 稳定性（[`CHANGELOG.md#250--2026-12-16`](../../CHANGELOG.md#250--2026-12-16) · [上游漂移雷达手册](../../docs/handbooks/UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md)）。

- **社区打磨 — MCP 认领重叠告警、`strict_path_locks` 显眼文档与导出 `source_id` 印记（`v2.4.1`）：** 直接在 MCP `cns_claim` 与 CLI `cns claim --json` 返回中呈现跨 worktree 与共享增量路径重叠告警，突出说明 `strict_path_locks: true`，为导出产物添加符合 `PRIV-06` 的 `source_id` 印记，并加速 macOS CI（[`CHANGELOG.md#241--2026-12-16`](../../CHANGELOG.md#241--2026-12-16)）。

- **两级跨史诗预检门控、轻量初始化、集群工程体验、智能体框架互操作与本地 Devcontainer QA（`v2.4.0`）：** 新增 `<200ms` 跨史诗一致性预检（`cns preflight` / MCP `cns_preflight_check`，共 `85` 个 MCP 工具，`core=20` 不变）、轻量/完整上手档案（`cns init --profile light|full`、`cns upgrade-profile`、静音可关闭的 `cns hints`）、日常与溯源工具（`cns today`、`cns find --since`、`cns knowledge coverage`、召回溯源加权、回收差异意图分诊、`reads_paths` + 可选 `cns stale --rerun`、CoW 工作树播种、`shared_additive_paths` + 合并驱动钩子、变基唤醒保护）、零核心依赖的 **LangGraph、CrewAI、Google ADK 与 OpenAI Agents SDK** 配方（[examples/integrations/agent-frameworks/](../../examples/integrations/agent-frameworks/README.md)）、临时本地 Docker/Colima Devcontainer QA（`cns qa-gate devcontainer`）以及 `4` 个新 Lean 4 证明矩阵（`77` 个模块 / `674` 条公开 / `854` 条总定理，`0 sorry`）（[`CHANGELOG.md#240--2026-12-16`](../../CHANGELOG.md#240--2026-12-16)）。
- **实用确认型 Hebbian GraphRAG 遍历加固（`v2.3.3`）：** 以真实共激活与实际使用确认取代仅凭检索的自我强化回音室——查询时仅强化直接命中的锚点间桥接边，未访问邻居暂存于 15 分钟 `PRIV-06` 分区曝光窗口中，仅在实际打开（`cns brief`、MCP `cns_card_read`、仪表盘 `/api/doc`）或释放引用（`cns release --status done`）时确认强化；内部仅锚点辅助调用传入 `reinforce=False`，并以 Lean 4 形式化证明 64 状态信号门控（[`CHANGELOG.md#233--2026-12-16`](../../CHANGELOG.md#233--2026-12-16)）。
- **统一 Next-Batch 审计、草稿与已审工作笔记及仪表盘升级横幅（`v2.3.2`）：** 运行 `cns next`（或 `cns_next_batch` MCP）即可对隔离进件、快速建卡、未闭环后续任务、收尾项、草稿与就绪工作执行 `$0` 全仓库分诊批次（涵盖 `tier1`/`tier2`/`tier3` Autopilot 策略层级）；通过 `cns new --draft`、`cns review` 与 `cns recall --reviewed-only` 区分未审核的智能体工作笔记；在全部 14 语言仪表盘（`2,634` 条译文键）中展示离线可关闭的 **What's New** 横幅与 **Experiments** 硬件平台筛选器（[`CHANGELOG.md#232--2026-12-15`](../../CHANGELOG.md#232--2026-12-15)）。

- **空闲/已规划与运行中状态区分、机械式后续采集器与移动端优化（`v2.3.1`）：** 将环境会话标记为 `[running:<card>]`、`[editing:<paths>]` 或 `[idle]` 并附带 `(R running, E editing)` 计数；在 CLI、`cns top` 与 14 语言仪表盘中展示史诗派生状态 `execution_state`（`planned | idle | running | blocked | complete`）；通过 `$0` `Stop` 钩子 + `<50ms` `PreInvocation` 增量扫描 + `cns release --followon` 自动采集交互式对话后续事项；并为移动端 `#boardChainsFollowonsPanel` 增加底部悬浮按钮留白（[`CHANGELOG.md#231--2026-12-15`](../../CHANGELOG.md#231--2026-12-15)）。
- **单编排器后台集群链、持久后续台账与 Hebbian GraphRAG（`v2.3.0`）：** 从单一编排器对话运行声明式多流任务链（`cns chain`），跨对话、14 语言仪表盘与 Autopilot v2 追踪零遗漏 `cns followon` 记录，通过按隐私分区隔离的 Hebbian 学习与 `0.20` 衰减下限强化高频访问的 GraphRAG 路径（`cns recall`），借助 `5` 套垂直蓝图快速启动非工程类仓库，拉取纯本地 `$0` 策略简报（`cns digest --strategy`），并通过 `70` 个 Lean 4 模块 / `13` 个 TLA+ 模型验证（[`CHANGELOG.md#230--2026-12-14`](../../CHANGELOG.md#230--2026-12-14)）。
- **实战打磨加固、原子自动编号、`core` MCP 新增 `cns_card_status` 与 `cns status --reopen`（`v2.2.4`）：** 并发 `--auto-id` 互斥锁、非私有流不误触的隐私哈希校验、统一裸 `--epic` 解析、`cns find --stream` v3 索引、`20` 工具 `core` MCP 新增 `cns_card_status`，以及 `cns status <ID> todo --reopen`（[`CHANGELOG.md#224--2026-12-14`](../../CHANGELOG.md#224--2026-12-14)）。
- **环境跨聊天发现与受治理 OpenAPI 3.x 工具桥（`v2.2.3`）：** 单人零噪音、跨 IDE 编辑重叠自动协商（`cns_edit_guard.py`）、单发言人仲裁（`cns ambient`）、14 语言仪表盘解决面板与默认试运行 REST 规范桥（`cns openapi`）（[`CHANGELOG.md#223--2026-12-14`](../../CHANGELOG.md#223--2026-12-14)）。
- **零丢失 `README.md` 改版与 `llms.txt`（`v2.2.2`）：** 清晰入口搭配 `docs/CLI_REFERENCE.md`、`docs/DASHBOARD_TOUR.md`、合并版 `docs/INSTALLATION.md`、根目录 [`llms.txt`](../../llms.txt) 与 7 语言 `docs/i18n/README.*.md` 同步（[`CHANGELOG.md#222--2026-12-13`](../../CHANGELOG.md#222--2026-12-13)）。
- **按需 `$0` 自整理与 Autopilot v2.2（`v2.2.0`–`v2.2.1`）：** 安全边界清理受 `576` 状态 Lean 4 门控保护（`cns housekeep`），定期 `$0` 状态摘要（`cns autopilot report`）、4 级升级矩阵、远程 Git CAS 租约与自主等级 0–5（[`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)）。
- **订阅动态（`updates.swarmcns.ai`）：** 在 **[https://updates.swarmcns.ai](https://updates.swarmcns.ai)** 订阅版本公告与 Atom 源，或在 **[CHANGELOG.md](../../CHANGELOG.md)** 阅读完整历史。

---

## 核心 CLI（日常 6 条命令）

| 命令 | 用途 |
| :--- | :--- |
| `cns ready --epic specs/EPIC_001_APP` | 列出所有前置依赖已满足的就绪卡片 |
| `cns claim S1-01 --agent a1 --epic specs/EPIC_001_APP --owns-paths src/a.py` | 原子锁定卡片并声明归属文件路径 |
| `cns verify S1-01 --epic specs/EPIC_001_APP -- pytest -q` | 生成防篡改 SHA-256 验证回执 |
| `cns release S1-01 --agent a1 --status done --note "Tests green" --epic specs/EPIC_001_APP` | 释放锁并标记工作完成 |
| `cns recall "auth token" --limit 8` / `cns digest --strategy` | 在本地检索 GraphRAG 记忆或生成纯本地策略简报 |
| `cns chain status` / `cns followon list` / `cns doctor` | 查看后台集群链、后续任务台账或 `DOC-01`..`DOC-21` 健康状态 |
| `cns upstream status` / `cns upstream check --dry-run` | 零噪音检查按需启用的外部生态监测状态 |

```sh
# 4 条命令完成日常智能体循环（或运行 `cns ui` 打开实时仪表盘）
cns ready --epic specs/EPIC_001_APP
cns claim S1-01 --agent agent-1 --epic specs/EPIC_001_APP --owns-paths src/app.py
cns release S1-01 --agent agent-1 --status done --note "Tests green" --epic specs/EPIC_001_APP
cns checkpoint --epic specs/EPIC_001_APP

# 单编排器任务链、持久后续台账、本地策略简报与可选上游雷达
cns chain status
cns followon list
cns digest --strategy
cns upstream status
```

完整子命令、Metaswarm 消息板、沙箱与 MCP 标志详见 **[CLI 参考（`docs/CLI_REFERENCE.md`）](../../docs/CLI_REFERENCE.md)**。

---

## Fair Source 许可证、构建历程与社区

### Fair Source 许可证（`FSL-1.1-Apache-2.0` 核心 + `Apache-2.0` 边缘）

- **个人、学术、研究与企业内部 100% 免费：** 个人、初创团队与企业均可免费在个人或商业仓库中使用 SwarmCNS（`FSL-1.1-Apache-2.0`，`Copyright (c) 2026 Nova Spivack`），2 年后自动转为 **`Apache-2.0`**（[LICENSE](../../LICENSE) · [通俗许可指南（`docs/LICENSING.md`）](../../docs/LICENSING.md)）。
- **`Apache-2.0` 边缘组件：** 接触仓库的 CI Action（`actions/cns-proof-check/`）、IDE 插件（`plugins/`）、技能与 CI 模板（`examples/ci/`）采用 **`Apache-2.0`**。*（此前以旧名 `novaspivack/eos` 发布的 `<= v1.10.x` 历史版本保持 `AGPL-3.0-only`；商业 OEM/托管授权请联系 **[support@swarmcns.ai](mailto:support@swarmcns.ai)**。）*
- **运行边界：** SwarmCNS 是本地 Git 原生控制平面 —— 单文件写入受 POSIX `flock` + `fsync` 崩溃原子保护，多文件检查点为协调单写者更新，本地仪表盘严格绑定回环地址（`127.0.0.1` / `localhost` / `::1`），未传 `--writable` 时保持只读（[Architecture](../../docs/ARCHITECTURE.md) · [Security Model](../../SECURITY.md)）。

### 构建历程与多智能体协作署名

SwarmCNS 诞生于跨越 Cursor、Claude Code、Codex 与 Antigravity 编写约 **1500 万行智能体代码**的实战经验，并随后用 SwarmCNS 自身驱动多 IDE Metaswarm 持续迭代本仓库。本项目由 **Nova Spivack** 创建并维护，由以下智能体协同构建：

1. **Antigravity** — 贯穿 SwarmCNS `v0.1` 至 `v2.5.2` 的核心主力与多智能体 Metaswarm 编排者，驱动 Git 原生 CLI、MCP 服务器、本地仪表盘、可选模块与形式化验证套件。
2. **Claude Code** — 跨 IDE 协同开发、可选 Theory & Reasoning 模块贡献与多会话测试。
3. **Codex** — 跨 IDE 协同测试、CLI 打磨与代码评审。
4. **Grok Build（原 Cursor）** — 跨 IDE 协同测试、工作区集成与 UI 迭代。

### 贡献、安全与社区

- **参与贡献与安全报告：** 欢迎依据 **[CONTRIBUTING.md](../../CONTRIBUTING.md)** 与 **[CLA.md](../../CLA.md)** 提交 PR；安全或私密支持请发送邮件至 **[support@swarmcns.ai](mailto:support@swarmcns.ai)**（[SECURITY.md](../../SECURITY.md)）。
- **Star、登记与交流：** **[点亮 Star](https://github.com/swarmcns/swarmcns)** · **[在 updates.swarmcns.ai 登记](https://updates.swarmcns.ai)** · **[加入 GitHub Discussions](https://github.com/swarmcns/swarmcns/discussions)**。
