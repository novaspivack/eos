<!-- cns-i18n-source: README.md -->
<!-- cns-i18n-source-sha256: 64bb0bede24960eb88fe07af040528cfbe1d86cbb8c537374b64e32cfbb8c2b0 -->
<!-- mcp-name: ai.swarmcns/swarmcns -->
# SwarmCNS™：Fair Source、Git 原生的多智能体操作系统

[![CI](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml/badge.svg)](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/swarmcns/swarmcns)](https://github.com/swarmcns/swarmcns/releases/latest)
[![PyPI](https://img.shields.io/pypi/v/swarmcns)](https://pypi.org/project/swarmcns/)
[![License: Fair Source (FSL-1.1-Apache-2.0)](https://img.shields.io/badge/License-FSL--1.1--Apache--2.0-blue.svg)](../../LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](../../requirements.txt)
[![GitHub stars](https://img.shields.io/github/stars/swarmcns/swarmcns?style=flat)](https://github.com/swarmcns/swarmcns/stargazers)
[![Verified by SwarmCNS](https://github.com/swarmcns/swarmcns/actions/workflows/cns-pr-proof.yml/badge.svg)](https://github.com/swarmcns/swarmcns)
[![Follow @swarmcns on X](https://img.shields.io/badge/X-@swarmcns-000000?logo=x&logoColor=white)](https://x.com/swarmcns)
[![Follow @novaspivack on X](https://img.shields.io/badge/X-@novaspivack-000000?logo=x&logoColor=white)](https://x.com/novaspivack)

> **SwarmCNS 是智能体神经系统。**
> **突破性的跨平台 AI 智能体与集群协同层。**

SwarmCNS 是一个 100% 免费、Git 原生的控制平面，在纯 Git 文件中连接你已在付费使用的跨对话、跨 IDE、跨机器编程智能体——将孤立的工具转化为具备持久记忆、防碰撞、并经形式化验证的工程集群，零云服务器、零数据库、零 API 密钥。

[快速开始](QUICKSTART.zh-CN.md) · [平台架构图谱](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [对比矩阵](../../docs/COMPARISON_MATRIX.md) · [CLI 速查表](#cli-速查表) · [常见问题（106 问）](../../docs/FAQ.md) · [操作手册（46 篇指南）](../../docs/handbooks/README.md) · [安全模型](../../SECURITY.md) · [验证报告](../../docs/VERIFICATION.md) · [版本发布](https://github.com/swarmcns/swarmcns/releases) · [登记与邮件列表](https://updates.swarmcns.ai)

![SwarmCNS — The Agentic Nervous System for AI Coding Agents](../../docs/images/swarmcns-cover.png)

- **跨 IDE Metaswarm：** 通过原子级卡片认领、声明式文件作用域锁与 Git 同步消息板，在同一仓库上协同独立的对话、工具与笔记本（Claude Code、OpenAI Codex、Antigravity、Cursor、Gemini CLI、OpenClaw）——零云服务器、零 API 密钥。
- **以证明取代乐观假设：** 任务只有生成防篡改的 SHA-256 验证回执、可选的盲测留存场景（Holdout Scenarios）与机械化跨模型评审（`Writer != Auditor`）后才会关闭，底层由 Lean 4 与 TLA+ 形式化不变量保驾护航。
- **宪法级自主运行：** 在单人编程时保持零仪式感，或按需启用受智能体不可变的默认 AI 宪法（`Layer 0.5`）、`$0` 确定性反射机制与 `<= 5s` 全局急停开关约束的 Autopilot v2。

> **默认采用轻量核心——所有专家人格（Personas）、团队、可组合工作流、辩证小组（Panels）、门控与模型路由均为 100% 按需启用（opt-in）。** 日常单人或小规模集群编程除了纯 Git 卡片（`new` → `claim` → `verify` → `release`）外无需任何额外配置。

**兼容生态：** Claude Code · OpenAI Codex · Google Antigravity · Gemini CLI（含 Google Workspace Gemini）· Grok Build (Cursor) · OpenClaw · Cognition Devin · OpenCode · Cline · Roo Code · Windsurf · Zed · Block Goose · Sourcegraph Amp · VS Code / GitHub Copilot · Claude Desktop · 以及任意支持 MCP 或 ACP 的客户端或智能体框架（LangGraph、CrewAI、PydanticAI、OpenAI / Anthropic Agent SDK）。详见[支持的 MCP 客户端与协调器](#支持的-mcp-客户端与协调器)。

**SwarmCNS 与同类方案的对比：** 不同于托管式软件工厂或单一厂商的 Harness，SwarmCNS 从不取代你现有的编程智能体，也不强迫你把状态迁入云数据库——请阅读并排对比 **[SwarmCNS 对比矩阵（`docs/COMPARISON_MATRIX.md`）](../../docs/COMPARISON_MATRIX.md)**。

**在 X 上关注我们：** **[@swarmcns](https://x.com/swarmcns)** — 官方 X 账号 · **[@novaspivack](https://x.com/novaspivack)** — SwarmCNS 创建者

**点亮 Star 并订阅动态：** 如果 SwarmCNS 对你的工作流有帮助，请 **[⭐ 为本仓库点亮 Star](https://github.com/swarmcns/swarmcns)**，关注 **Watch → Custom → Releases**（或订阅 [Releases Atom 订阅源](https://github.com/swarmcns/swarmcns/releases.atom)），并加入 [Discussions](https://github.com/swarmcns/swarmcns/discussions)。

*其他语言版本：🇺🇸 [English](../../README.md) · 🇨🇳 **简体中文** · 🇯🇵 [日本語](README.ja.md) · 🇰🇷 [한국어](README.ko.md) · 🇪🇸 [Español](README.es.md) · 🇧🇷 [Português](README.pt-BR.md) · 🇩🇪 [Deutsch](README.de.md) · 🇫🇷 [Français](README.fr.md)* *（交互式 **SwarmCNS 仪表盘界面**支持 **14 种语言**，含阿拉伯语与希伯来语 RTL）*

---

## 为什么需要 SwarmCNS

任何使用 AI 编程智能体（**Antigravity、Claude Code、Codex、Grok Build（原 Cursor）**）构建真实软件或科研项目的人，很快都会撞上五堵墙：

- **上下文腐化与会话失忆：** 长对话一旦压缩或重置，智能体就会遗忘架构决策、未修复的 Bug 或昨天定下的约束原因。
- **状态漂移：** 计划写在一个 Markdown 文件里，复选框在另一个文件里，对话摘要又在第三个地方——最终没人知道究竟什么已完成、什么被阻塞，或下一步该做什么才安全。
- **未经验证的“已完成”声明：** 代码后来改了、测试根本没重跑，或缺少独立校验，智能体却直接宣布胜利完成。
- **多智能体与人类之间的冲突碰撞：** 并行会话互相覆盖同一份文件，或在智能体编辑到一半时人类调整了工作优先级。
- **孤岛式的对话与工具锁定：** 独立对话、不同 IDE 以及外部 PM SaaS 工具之间缺乏共享方式来协商文件所有权、干净暂停或把状态保存在 Git 内。

SwarmCNS 直接脱胎于跨越 Cursor、Claude Code、Codex 与 Antigravity 编写约 **1500 万行智能体代码**的实战经验（[阅读起源故事](#swarmcns-是如何构建的)）。你的编程模型和 IDE 是**大脑**；SwarmCNS 则是连接它们的 **Git 原生神经系统**——提供共享记忆（`DECISIONS.md`、GraphRAG `cns recall`、`cns rewind` 负向记忆）、在唤醒 LLM 前先行拦截的 `$0` 本地反射机制、协调与信号传递（`.cns-board/`、原子锁、文件作用域预留）以及安全稳态（宪法级护栏、预算节流、`<= 5s` 急停开关、防篡改验证回执）。

### 为什么 SwarmCNS 能强力增强内置 IDE 集群（而非冗余重复）

Antigravity、Claude Code、Codex 与 Cursor 内置的集群（Swarm）非常擅长在单次对话中拉起并行子智能体——但这些 Worker 依然是短暂的、绑定单一工具且局限在单次会话内的。SwarmCNS 作为底层的共享 Git 原生控制平面，让每一个内置集群的可靠性实现质的飞跃：

- **跨 IDE Metaswarm：** 将孤立的单 IDE 集群转化为统一的 **Metaswarm**，让 Antigravity、Claude Code、Codex 与 Cursor 在同一仓库上共享实时在线状态、文件作用域锁与主题化消息板对话。
- **抗压缩 Git 记忆 + `cns rewind` 负向记忆：** 决策、计划与卡片状态持久化保存在 Git 中，无惧对话压缩重置；失败的尝试会被干净归档并记录为负向记忆，让下一位智能体不再重蹈覆辙。
- **防碰撞工作树 + 防篡改 PR 证明包：** 重叠的文件编辑会在合并冲突发生前被提前拦截，且每个合入的 PR 都携带与精确 `HEAD` 提交绑定的 SHA-256 验证回执。
- **可选的宪法式自动驾驶（Autopilot）：** 当你需要持续无人值守执行时，可按需启用受策略约束的 Autopilot，配合 `$0` 确定性反射机制、因果决策回滚以及 `<= 5s` 急停开关。

---

## 快速上手（60 秒）

需要 macOS 或 Linux 上的 **Git** 与 **Python 3.10+**（`PyYAML`）。零云服务器、零数据库、无需 API 密钥。

```sh
# 1. 预览 SwarmCNS 将对你的仓库做什么（只读 X 射线扫描，不修改任何文件）
uvx swarmcns init --dry-run

# 2. 从 PyPI 安装 CLI
pip install swarmcns
```

随后在你的 Git 仓库内向**任意**编程智能体（Claude Code、Codex、Antigravity、Cursor、Windsurf 或 Gemini CLI）粘贴以下一行指令：

```text
Set up this repo to use SwarmCNS by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/GET_STARTED_PROMPT.md
```

想先在隔离的同级副本上 100% 可逆地试用？请使用 **[试运行提示词](../../instructions/DRY_RUN_PROMPT.md)**。需要手动 CLI 参数、新手示例 Epic、可选模块或 IDE 插件配置？请查看 **[QUICKSTART.zh-CN.md](QUICKSTART.zh-CN.md)** 或直接跳至 **[完整安装、官方 IDE 插件与安全升级](#完整安装官方-ide-插件与安全升级)**。

---

## 目录

> **完整平台架构树（`1.` – `11.3`）：** 想在一份文档中按编号层级总览 SwarmCNS 的全部子系统、集成、安全护栏、可选模块、方法论与手册？请直接查看 **[SwarmCNS 平台架构与能力图谱（`docs/PLATFORM_ARCHITECTURE_MAP.md`）](../../docs/PLATFORM_ARCHITECTURE_MAP.md)**。

1. [使用 SwarmCNS 的方式](#使用-swarmcns-的方式)
   - [1. 在单个 IDE 中进行日常编程](#1-在单个-ide-中进行日常编程)
   - [2. 在多个 IDE 间同时进行日常编程](#2-在多个-ide-间同时进行日常编程)
   - [3. Metaswarm（跨对话、IDE 与机器的集群之集群）](#3-metaswarm跨对话ide-与机器的集群之集群)
   - [4. 可选的智能宪法式自动驾驶（Autopilot）](#4-可选的智能宪法式自动驾驶autopilot)
   - [5. 领域工厂与专业用例](#5-领域工厂与专业用例)
2. [`v2.2.1` 新增功能](#v221-新增功能)
3. [完整安装、官方 IDE 插件与安全升级](#完整安装官方-ide-插件与安全升级)
4. [核心词汇与运行模型](#核心词汇与运行模型)
5. [Metaswarm、多 IDE 协同与多用户安全](#metaswarm多-ide-协同与多用户安全)
6. [原生 MCP 服务器、主协调器与告警桥接](#原生-mcp-服务器主协调器与告警桥接)
7. [仪表盘导览与实时交互演示](#仪表盘导览与实时交互演示)
8. [形式化验证与工程护栏](#形式化验证与工程护栏)
9. [智能体指令、运行规则与仪表盘对话](#智能体指令运行规则与仪表盘对话)
10. [可组合可选模块与纯 YAML 蓝图](#可组合可选模块与纯-yaml-蓝图)
11. [CLI 速查表](#cli-速查表)
12. [文档与示例](#文档与示例)
13. [运行边界](#运行边界)
14. [SwarmCNS 是如何构建的](#swarmcns-是如何构建的)
15. [贡献、安全与多智能体致谢](#贡献安全与多智能体致谢)
16. [许可证](#许可证)

---

## 使用 SwarmCNS 的方式

从最契合当下工作的层级起步——每一层在底层都共享同一套纯文件 Git 状态，单人作业时没有任何额外仪式负担。

### 选择你的自主等级（Levels 0–5）

日常开发从 **Level 0** 起步即可——每一个更高等级都是 100% 按需开启的，并在底层完整保留 Git 安全、文件锁与验证凭证。

| 等级 | 模式 | 由谁驱动执行 | 最适合场景 | 主要命令 / 入口 | 安全护栏 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **0** | **单人 Git 记忆** | 你 + 1 个编程对话 | 日常功能开发、缺陷修复，以及跨对话重置保留关键决策 | `cns new` -> `claim` -> `verify` -> `release` (`/cns-card`) | 零仪式感、POSIX `flock`、SHA-256 验证凭证 |
| **1** | **引导式下一卡循环** | 1 个智能体从优先级队列领取任务 | 稳定推进小型积压队列，且每张卡片都由人工评审 | `/cns-next` | 前置依赖检查、`owns_paths` 冲突锁、严格 `verify` |
| **2** | **协同集群、团队、辩证小组与工作流** | 并行对话/IDE（`/swarm`）+ 可选 `13` 个专家人格、`5` 个具名团队与混合辩证小组 | 跨文件特性、跨 IDE 协作、架构辩论及可复用 SDLC / 研发流水线 | `/swarm` + `/cns-flow`、`/cns-panel`、`cns teams enable` | 互斥 `owns_paths` 锁、只读人格（`can_edit_code: false`）、`awaiting: human` 护盾 |
| **3** | **Autopilot 金丝雀** *(首次无人值守步骤)* | 按需启用的本地 Autopilot，**一次只运行 1 张卡** | 在限定范围任务或 `$0` 测试实验室中安全试用无人值守执行 | `/cns-autopilot dry-run <epic>` -> `/cns-autopilot start <epic> --once` | 隔离 Git 工作树、金丝雀第 1 波次锁、`basic` 配置、`<= 5s` 急停开关 |
| **4** | **有界多波次 Autopilot** | Autopilot v2（`3A–3D`）在硬性上限内推进多卡 DAG | 夜间冲刺：带有限自愈与可供晨间评审的 Draft PR | `/cns-autopilot start <epic> --profile engineer --max-waves 2 --budget-cap-usd 5` | Green/Amber/Orange/Red 预算上限、单调 `3A` 自愈、跨模型 `@verifier`、仅限 Draft 自动 PR |
| **5** | **反应树驱动的持续 Autopilot** | `$0` 本地 Reflex 规则仅在可操作事件出现时唤醒 Worker | 持续收件箱分诊、CI 修复或跨天自主研发工厂 | `cns reflex eval` + `cns service install` + `/cns-govern` | Layer `0.5` 宪法、三选一策略工作室、`DEC-*` 阻塞决策、因果回滚、`L4` 人工专属墙 |

**四层按需编排栈：** 当 Level 2+ 需要结构化协作时，可按需组合 **`13` 个专家人格**（`cns personas catalog`）、带 `human:<handle>` 席位的 **`5` 个具名团队**（`cns teams list`）、**混合辩证小组**（`/cns-panel`）与**有界可组合工作流**（`/cns-flow`、`cns workflow list`）——未启用时保持严格的零税静默（[工作流、团队、人格与辩证小组手册](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)）。

**60 秒安全体验 Levels 3–5（`$0` Token）：** 在触碰真实项目之前，可先在一次性临时 Git 仓库中运行 SwarmCNS 的洁净室高级测试实验室：

```sh
# 运行全部确定性 Autopilot、熔断器、辩证小组、团队与工作流测试套件（$0 Token）
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
```

### 1. 在单个 IDE 中进行日常编程

即便只有一位开发者与一个 IDE（**Antigravity、Claude Code、Codex 或 Cursor**），SwarmCNS 也能用 Spec 驱动的卡片、原子认领、关联 Git 工作树与 `cns rewind` 负向记忆取代脆弱的对话记忆。随着代码库增长，架构决策、历史修复（`cns recall`）与验证回执都会在 Git 中持续沉淀而不会随线程压缩蒸发；而当你在同一 IDE 内同时打开两三个并行对话时，SwarmCNS 会锁定声明的 `owns_paths`，确保并行会话绝不会互相覆盖文件（[用户指南](../../docs/USER_GUIDE.md) · [工作树与 `cns rewind` 手册](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)）。

### 2. 在多个 IDE 间同时进行日常编程

在一台机器上同时并排运行 **Antigravity、Claude Code、Codex 与 Cursor** 处理同一仓库，零邀请、零服务器。每个会话都会带着 `owns_paths` 锁认领自己的卡片，通过本地跨会话消息板（`.cns-board/`）协调契约，受 `ForkedSessionError` 保护免受分叉会话碰撞，并在本地回环仪表盘上实时展示进度（[本地 Metaswarm 手册](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)）。

### 3. Metaswarm（跨对话、IDE 与机器的集群之集群）

**Metaswarm** 将跨独立 IDE 对话、CLI 会话、队友笔记本或云端 Worker 容器的多个独立集群协调为一个紧密协作的团队。内置的**集群串联哨兵（Swarm Chaining Sentinels）**让多波次通宵任务在上游提交通过 CI 前保持干净等待，而可选的**项目协调器（Program Orchestrator）**（`--role program-lead`）与**主协调器（Master Orchestrator）**负责监督多工作树执行。针对外部贡献者与多设备同步，SwarmCNS 强制执行仓库外供应链校验（`~/.cns/bin/cns verify-repo`）、加固 OCI 沙盒以及零 PII 公开门户（**Community Team Swarm**）。

两个彼此独立的 Antigravity `/swarm` 会话（`S4-01` 与 `S4-02`）在提示词中完全未提及消息板的情况下启动——双方通过 `AGENTS.md` 自动发现了彼此、锁定各自的文件作用域、经由 5 条主题化消息协商共享契约、联合通过 107/107 项测试，并干净地先后提交代码：

![SwarmCNS 消息板上的实时双集群 Metaswarm 协商](../../docs/images/metaswarm-live-negotiation.jpg)

### 4. 可选的智能宪法式自动驾驶（Autopilot）

普通的无头循环会盲目烧掉 Token 并轻信退出码 `0`。SwarmCNS 可按需启用的 **Autopilot v2**（`--with-module autopilot`）将有界的 `cns dispatch` 执行与智能体不可变的**默认 SwarmCNS AI 宪法（`Layer 0.5`）**、**三选一策略工作室（3-Choice Policy Studio）**中的 **8 个可调自主旋钮**（从严格受限到创造性目标探索）、**`$0` 确定性反应式事件树（Reflexes）**、**`<= 5s` 全局急停开关**以及在人类提交时自动停机并保留菱形依赖的**因果决策回滚（Causal Decision Rollback）**结合在一起（[自主项目生命周期手册](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [Autopilot、反应树、技能与 ACP 手册](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)）。

> [!TIP]
> **智能三层模型路由（让持续运行既快速又经济）：** 始终由你自主选择——为了在不牺牲架构或评审严谨度的前提下保持无人值守 Autopilot 高速低成本运行：
> 1. **`$0` 确定性层：** 使用 `cns reflex` 与 `wake_on:` 触发器处理轮询、收件箱过滤和事件分诊（`$0` LLM Token）。
> 2. **持续循环采用本地或高性价比托管模型：** 建议将长时间无人值守的 Autopilot 循环路由至本地托管模型（**Ollama**、**LM Studio**、**vLLM**）或高性价比托管模型（**DeepSeek**、**OpenRouter** Flash/mini），而非昂贵的前沿旗舰模型。
> 3. **前沿模型用于高杠杆决策：** 将前沿模型保留给架构设计（`/cns-design`）、复杂多文件调试，以及独立的跨模型 `@verifier` 审计（`Writer != Auditor`）。

### 5. 领域工厂与专业用例

因为 SwarmCNS 的核心是纯 Git 原生卡片、流与机械化验证门控，同一套引擎可通过可选的零依赖模块与蓝图驱动多种专业工作流：

- **软件工厂：** 将进入隔离区 `#1 Inbox` 的事项（`cns intake`、邮件桥接、Turnstile 表单、Jira/Linear/GitHub 同步）转化为经过评审测试、附带 `Verified by SwarmCNS` 证明包与 Merge Confidence 的 PR（[收件箱与邮件桥接手册](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [PR 证明包手册](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)）。
- **知识工厂：** 将零散的团队经验沉淀为与所治理代码和决策关联的 Git 版本化 `KFL`/`DEC` 知识卡片（*Skills*、*Domain Knowledge*、*Data Access*），并支持通过 `O(N)` GraphRAG `cns recall` 检索。**SwarmCNS 绝不删除、清除或静默过期任何知识**——有效期字段（`valid_until`、`ttl_days`）严格仅作为非破坏性的文档陈旧复查提醒（[Git 原生知识工厂手册](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)）。
- **理论研究：** 在数学、物理与理论研究项目中追踪假设、推导、反驳与 `stale_premise` 告警（[研究与理论手册](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)）。
- **Lean 4 证明集群：** 协调 5–100+ 并行智能体基于冻结定义与互不相交的叶级证明文件证明 Lean 4 定理，并自动执行 `#print axioms` 检查（[Lean 4 证明集群手册](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)）。
- **CRM 与业务运营（CRM & Business Operations）：** 在 gitignore 隔离的私有流中管理合作伙伴/投资人管线、外联节奏与关注列表，并配备硬性 PII 提交防护——与 DevOps/SRE 明确区分（[CRM 与业务运营手册](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)）。
- **AutoResearch / 评测棘轮：** 使用锁定的评测脚本与仅追加排行榜运行 Karpathy 风格的机械预言机优化循环（`greedy` 或 top-$k$ `beam`）（[实验与 AutoResearch 手册](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)）。
- **主协调器 / 幕僚长与外部 Bot 舰队：** 通过最小权限 MCP（`73` 个工具、`6` 个配置文件，默认使用精简的 `core`〔`20` 个工具〕；`inbox_only` `2` 个工具含 `cns_intake_add` 与仅限创建者的 `cns_intake_resolve`；`--profile cos` `71` / `--profile full` `73`）连接 OpenClaw、Claude Desktop/Cowork、Antigravity、Cursor、Gemini CLI 或外部社交/书签/邮件 Bot，监督多仓库工程研发、社区/销售/支持流与个人知识仓库（[幕僚长 MCP 手册](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [外部 Bot 与自动化流手册](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md) · [自主 Bot 舰队手册](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)）。
- **SRE 与事件运维：** 执行严格只读的多平面健康巡检，将异常隔离登记为 `INC-*`/`BUG-*` 卡片，并闭环无指责复盘流程（[SRE 与事件运维手册](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md)）。
- **演示项目、高级测试实验室与碰撞实验室：** 探索内置 16-Epic 展示项目、运行 `$0` 的 8 套件高级测试实验室与 20–50 智能体混沌规模基准测试，或在 30 秒内本地压测实时多 IDE 协同（[演示项目与碰撞实验室手册](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md) · [高级测试实验室](../../examples/advanced-test-lab/README.md)）。

[↑ 返回顶部](#目录)

---

## `v2.2.1` 新增功能

**`v2.2.1`：按需启用 `$0` 自我维护引擎（`cns housekeep`）、一等公民监督在线状态字段、SPDX 许可证 `DOC-02`/`DOC-03` 修复、锁顺序 AST 棘轮对齐、本地化报告周期徽章与 Discussion `#8` 发布路由** *（[`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13) · [安装指南](../../docs/INSTALLATION.md) · [验证报告](../../docs/VERIFICATION.md)）*：

> **默认采用轻量核心——所有专家人格、团队、可组合工作流、辩证小组、门控、自我维护与模型路由均为 100% 按需启用（opt-in）。**

- **按需启用 `$0` 自我维护（`cns housekeep --dry-run`）：** 启用后（`housekeeping.enabled: true`），SwarmCNS 会在安全边界（`post_checkpoint`、`post_gc`、`post_wave`）或定期执行零删除、零抖动的清理扫描——自动关闭已交付 Epic、清理过期消息板预留、预热过时 Recall/搜索索引、创建去重接入卡片（`Tier 2`），并将策略/体检问题升级给所有者（`Tier 3`），受 **`576` 状态 Lean 4 动作门控**（`HousekeepActionGateMatrix.lean`，将形式化验证扩展至 `65` 个 Lean 4 模块 / `569` 条公开定理）及两个 MCP 工具（`cns_housekeep_plan`、`cns_housekeep_run`，将 MCP 扩展至 `35/35/2/20/71/73`）保护（[`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)）。

- **一等公民监督在线状态与锁顺序 AST 棘轮：** 将 `autopilot` 纳入 `VALID_PRESENCE_ROLES`，并在 `cns_board.record_presence()` 中原生保留 `supervisor_run_id`、`supervised_by_autopilot`、`wave_card_ids` 与 `max_workers`，将 Antigravity `/swarm` 波次桥接简化为单次原子写入，同时在静态锁顺序棘轮中注册 `autopilot_quarantine_lock` 与 `autopilot_fuse_lock`（[`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)）。
- **SPDX 许可证 `DOC-02`/`DOC-03` 修复、本地化报告周期徽章与 Discussion `#8` 路由：** 防止 Fair Source 与 SPDX 许可证标识（`FSL-1.1-Apache-2.0`、`Apache-2.0`、`GPL-2.0` 等）在 `cns doctor` 中触发误报，实现仪表盘报告周期徽章在全部 14 种语言中的本地化显示，并将发布公告更新至置顶的 Discussion `#8`（[`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)）。

### 近期版本（`v1.9.3`–`v2.2.0`）

- **`v2.2.0` — Autopilot v2.2 无人值守可靠性、多用户远程租约、Epic 作用域并发、Antigravity `/swarm` 波次桥接、`/cns-autopilot` 与零开销编排界面（[`CHANGELOG.md#220--2026-12-13`](../../CHANGELOG.md#220--2026-12-13)）：** 周期性 `$0` 状态报告（`cns autopilot report`、`cns_autopilot_report` MCP `34/34/2/20/69/71`、`autopilot_status_digest` Webhook）、4 级升级矩阵与 4 部分 Stop-and-Ask 交接、回合中停滞看门狗、毒丸卡片隔离（`cns autopilot unquarantine`）与连续失败熔断器、会话限额与真实成本解析、多用户远程 Git CAS 租约与波次边界看板同步、Epic 作用域并发（`--allow-shared-epic`）、可选 `--llm-proxy`（`127.0.0.1` + `CNS_RUN_TOKEN`）、升级版 **`1,600` 状态** `ControlLoopAuthorityGateMatrix.lean`（`64` 个 Lean 4 模块 / `561` 条公开 / `725` 条总定理，`0 sorry`）与 `CnsSwarmAutopilotBridge.tla`（`11` 个 TLA+ 模型 / `22/22` 配置）、可选 `antigravity-swarm` 波次监督桥接、`/cns-autopilot`（第 `18` 个技能 / 第 `17` 条斜杠命令）与自主级别 0–5、14 语言 Autopilot 与零开销编排界面，以及 6 项核心可靠性修复。

- **`v2.1.0`：** 多流 MCP/邮件接入路由（`cns_routing.py`、`IntakeRoutingGateMatrix.lean` `96` 状态）与多地址 Cloudflare Email Worker 生成器、已交付卡片非破坏性清理（`DOC-21`、`cns gc --shipped`）、精简 `20` 工具默认 `core` MCP 配置与创建者限定 `cns_intake_resolve`、核心扩展钩子 SPI（`cns_extensions.py`）、零遥测注册与邮件列表门户（`https://updates.swarmcns.ai`）、`install.py --upgrade` 与 `cns doctor --fix` 加固，以及可随仓库交付的 7+1 `$0` 高级测试实验室与 20–50 智能体混沌规模压测（[`CHANGELOG.md#210--2026-12-13`](../../CHANGELOG.md#210--2026-12-13)）。

- **`v2.0.1`：** 统一的严格 PR 回执完整性校验、Diff 级测试弱化启发式检查、可选本地认领范围钩子、诚实的未计量/未定价 FinOps CLI 输出、交替 `A/B/A/B` 重试死循环检测、单调 Owner Inbox `Acked At` 锚点、结构化 `StaleClaimEpochError` 与 4 信号存活诊断，以及深海蓝底珊瑚色 Neural Splat 品牌焕新（[`CHANGELOG.md#201--2026-12-13`](../../CHANGELOG.md#201--2026-12-13)）。

- **`v2.0.0`：** 由 EOS 更名为 **SwarmCNS™（`CNS`）**（`swarmcns.ai`、`github.com/swarmcns/swarmcns`、PyPI `swarmcns`、`ai.swarmcns/swarmcns`），采用 Fair Source（`FSL-1.1-Apache-2.0`）核心 + `Apache-2.0` 边缘许可（`docs/LICENSING.md`），规范化 `cns/` 默认路径 + `DOC-20`（`cns doctor --fix-legacy-paths` / `cns migrate`），并为遗留 `_eos/` 仓库提供零破坏双读兼容性（[`CHANGELOG.md#200--2026-12-12`](../../CHANGELOG.md#200--2026-12-12)）。

- **`v1.10.4`：** 设计方向冲刺蓝图与 `design-to-delivery` 工作流、只读 `product_designer` 人格与 `design_studio` 团队、更安静的仪表盘自动刷新、FinOps 打磨与更简短的安全升级文档（[`CHANGELOG.md#1104--2026-12-12`](../../CHANGELOG.md#1104--2026-12-12)）。

- **`v1.10.3`：** 单条命令 `< 5s` 极速 `install.py --upgrade`，含按仓库范围的 FinOps 自动摄取、按仓库范围的 Claude Code 与 Codex 会话日志、覆盖全部 14 种界面语言的仪表盘一键**导入 IDE 成本**按钮、符合 RFC 的 `304` 轮询，以及每次推送前强制进行的真实浏览器 QA（[`CHANGELOG.md#1103--2026-12-11`](../../CHANGELOG.md#1103--2026-12-11)）。
- **`v1.10.2`：** 单锁 `O(N)` 批量 FinOps 用量摄取、有界解析警告、不可读目录容错、`--since-hours` 别名，以及 `gpt-6` / `codex-auto` 起始定价（[`CHANGELOG.md#1102--2026-12-11`](../../CHANGELOG.md#1102--2026-12-11)）。
- **`v1.10.1`：** 亚 3 秒 `site serve`、快速 `check_privacy` 与 `doctor --ack`、`< 100ms` SQLite 卡片检索、`< 1s` 快速建卡与 `bug` 对等、被动自动哨兵、Antigravity `PreToolUse` 修复、多 IDE FinOps 转录摄取，以及 `Acked At` 看门狗锚点（[`CHANGELOG.md#1101--2026-12-11`](../../CHANGELOG.md#1101--2026-12-11)）。
- **`v1.10.0`：** 具名智能体团队（`4` 个）、`12` 个专家人格、可组合工作流（`/cns-flow`）、混合辩证小组（`/cns-panel`）、按任务模型路由（`cns models`）、远程 Git CAS 租约、基于已批准基准的 PR 证明、贡献者 Fork 模式、可选 Plan/QA 门控，以及由 `63` 个 Lean 4 模块和 `10` 个 TLA+ 模型支撑的 `69` 个 MCP 工具（[`CHANGELOG.md#1100--2026-12-11`](../../CHANGELOG.md#1100--2026-12-11)）。
- **`v1.9.3`：** 基于姿态的防御性隐私保护（`public`/`private_may_publish`/`private_team`/`local_only`）、离线 5 平面 `cns audit-public`、`< 3s` 快速路径建卡 + 纯标准库 `cns_yaml_fallback.py`、上下文预算 CI 棘轮以及 14 种语言设置的隐私界面（[`CHANGELOG.md#193--2026-12-10`](../../CHANGELOG.md#193--2026-12-10)）。

<details>
<summary><b>查看 `v1.10.0`、`v1.9.3`、`v1.9.2`、`v1.9.1`、`v1.9.0` 及更早版本新增功能</b></summary>

- **`v1.10.0` — 具名智能体团队、`12` 个专家人格、可组合工作流（`/cns-flow`）、混合辩证小组（`/cns-panel`）、模型路由（`cns models`）、流治理、远程 CAS 租约与可选 Plan/QA 门控（[`CHANGELOG.md#1100--2026-12-11`](../../CHANGELOG.md#1100--2026-12-11) · [工作流、团队、人格与小组](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md) · [质量门控、远程租约与 Fork 模式](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md)）：** `4` 个按需启用的具名智能体团队 + `12` 个按需启用的专家人格（`cns personas`/`teams`）、`3` 个可组合起始工作流（`cns workflow`/`loop evaluate`、`/cns-flow`）、带实时人类席位的混合辩证小组（`cns panel`、`/cns-panel`）、`breakthrough-discovery`、Autopilot 人格/模型/方法论路由 + `--kind consult` + Gherkin 验收标准 + `docs_sync`、`$0` `backlog hygiene` 与 dry-run `bulk`、`PreToolUse` 建卡守卫、`cns models`（`12` 个预设 + OpenRouter）、可选 `skills.trusted_catalogs`、流作用域怀疑者 + 三层 `--override-skeptic` + 10 秒回收站撤销、`$0` `wait-card`、远程 Git CAS 租约（`cns lease`）、基于已批准基准的单调 PR 证明 + SLSA PyPI 证明、`gh work-issue` + Fork 模式、可选 `plan-gate`/`qa-gate`、`cns sandbox reviewer`、`$0` `cns digest`、`cns deps check`、`69` 个 MCP 工具（`33/33/1/67/69`，`2025-06-18`）、`16` 条斜杠命令 / `17` 个技能、`63` 个 Lean 4 模块（`550` 条公开定理）以及 `10` 个 TLA+ 模型（`20` 份配置）。

- **`v1.9.3` — 基于姿态的防御性隐私保护、5 平面离线审计 `cns audit-public`、`< 3s` 快速路径建卡与上下文预算 CI 棘轮（[`CHANGELOG.md#193--2026-12-10`](../../CHANGELOG.md#193--2026-12-10) · [安全模型](../../SECURITY.md)）：** 四种仓库姿态（`public`、`private_may_publish`、`private_team`、`local_only`）、带外人工锁定、仅限人类的 TOCTOU 例外（`VisibilityExceptionGateMatrix.lean`）、`PRIV-06` 单向 `Private -> Public` 拆分、离线 5 平面 `cns audit-public`、配备纯标准库 YAML 回退的 `< 3s` `cns new --private --auto-id`、CI 常驻上下文预算棘轮，以及 `58` 个 Lean 4 模块 / `480` 条公开定理。

- **`v1.9.2` — 首页与定位全面重构、全部 41 篇操作手册统一 5 段式架构与智能模型路由指南（[`CHANGELOG.md#192--2026-12-10`](../../CHANGELOG.md#192--2026-12-10) · [文档风格指南](../../docs/DOCS_STYLE_GUIDE.md)）：** 突破优先的**智能体神经系统**与**“增强器而非冗余”**定位、目录前移、5 种通俗易懂的*使用 SwarmCNS 的方式*、内联双集群协同实证、全部 `41` 篇手册统一 5 段式架构、知识工厂非破坏性文档陈旧语义澄清、`CRM & Business Operations` 定位重塑、智能三层模型路由建议，以及 14 个 `docs/i18n/` 文件 SHA-256 同步。

- **`v1.9.1` — 全栈安全与控制加固、破坏性命令守卫（`cns guard`）、常驻自动哨兵、跨平台后台服务与 Turnstile 表单接入（[`CHANGELOG.md#191--2026-12-10`](../../CHANGELOG.md#191--2026-12-10) · [后台服务手册](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md)）：** 新增纯 Python `cns guard check-cmd` + `/freeze`（由 Lean 4 第 57 号模块 `DestructiveGuardGateMatrix.lean` 背书）、被动 `cns skills context-bill`、机械化 `review_contract` 门控以及 `garrytan/gstack` MIT 互操作；每次操作自动维护每 Epic `.cns-board/sentinels/`；跨平台非 root `cns service`（`launchd`、`systemd --user`、Windows 任务计划程序）；Cloudflare Turnstile 网页联系表单；DeepSeek、xAI/Grok、Groq 与 Mistral LLM 预设（`local` + `11` 预设）；`--client codex`（`16` MCP 预设）；`60` 个 MCP 工具（`25/25/1/58/60`，MCP `2025-06-18`）；`2×+` 更快的冷快照索引；以及 `24` 项跨接缝安全/控制修复（`57` 个 Lean 4 模块 / `471` 条定理、`9` 个 TLA+ 模型、`41` 篇手册、`84` 条 FAQ、`2,178` UI 词条 × 14 种语言、`12` 场景 Sim-Lab）。

- **`v1.9.0` — 自主项目生命周期、默认 AI 宪法（`Layer 0.5`）、双层社区支持（`support@swarmcns.ai`）与 Git 原生知识工厂（[`CHANGELOG.md#190--2026-12-09`](../../CHANGELOG.md#190--2026-12-09)）：** 非 Autopilot 零税默认、智能体不可变 5 条 AI 宪法（`Layer 0.5`）、三选一策略工作室（`9` 模板、`8` 旋钮、Shadow 模式）、Autopilot v2（`3A–3D`）、因果决策回滚、`support@swarmcns.ai` 双层支持 + 环回 HTTP MCP（`owner_readonly`）、Git 原生知识工厂（`KFL`/`DEC`）、`O(N)` GraphRAG `cns recall`、跨仓库链接、`wait-human`、可逆归档/回收站、`DOC-19` 与 `/cns-govern`。

- **`v1.8.0` — 从收件箱到交付的 AI 工厂、邮件接入桥接、严谨 `/cns-design` 与发布剧本自动化（[`CHANGELOG.md#180--2026-12-09`](../../CHANGELOG.md#180--2026-12-09)）：** 隔离 Stream #1 `Inbox`（`cns intake`）+ 只写盲投 `inbox_only` MCP + 双模式邮件桥接、Doctor `DOC-18`（`--fix-stale-locks`）、可定制发布剧本（`rel init-playbook`/`gate-check`）、`/cns-design`、`ready --score`、PR 证明 `Merge Confidence`、`cns_factory.yaml` 以及独立 `--client gemini-cli`。

- **`v1.7.0` — 可选 Autopilot 自动驾驶与 Layer-1 安全内核（[`CHANGELOG.md#170--2026-12-09`](../../CHANGELOG.md#170--2026-12-09) · [Autopilot 与 ACP 手册](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)）：** 可选 `cns dispatch` Autopilot（`modules/autopilot/`）、Layer-1 不可变 `allow:`/`deny:` 权限格、绿/琥珀/橙/红预算节流、`<= 5s` 全局急停开关（`os.killpg` + 消息板暂停）、`$0.00` `cns reflex` 反应式事件树、SHA-256 钉扎的 `cns skills`、原生 `cns acp serve` JSON-RPC 2.0 适配器，以及 SuperPlane × `Verified by SwarmCNS` 集成。

- **`v1.6.0` — 开源 AI 软件工厂控制面（[`CHANGELOG.md#160--2026-12-09`](../../CHANGELOG.md#160--2026-12-09)）：** 本地混合记忆召回 `cns recall`（双表 FTS5 + 45 天衰减 + 2 跳图谱桥接）、只读 `wake_on:` 条件触发器（`DOC-16`）、双角色栈 `cns bakeoff` 评测（`1200×630` SVG 评分卡）、留存场景验证（`verify --holdout`）、类型化人格（`can_edit_code: false`）、实时 `#epic` 工厂房间、打包入轮子的 `$0` `cns sim-lab`、`cns top --portfolio`、OTLP/OpenCode/Devin FinOps，以及 `zed`/`goose`/`amp` 预设。

- **`v1.5.0`–`v1.5.2` — 安全审计、通用 `Verified by SwarmCNS` 徽章与高阶舰队包（[`CHANGELOG.md#152--2026-12-09`](../../CHANGELOG.md#152--2026-12-09)）：** 端到端 `exclude_private` 隐私一致性、直接推送与 Release 的 `Verified by SwarmCNS` 徽章、原生 Git 工作树（`claim --worktree`）、`cns rewind` 负向记忆、`cns top` 终端控制室、实证 FinOps 排行榜，以及原生 `/cns*` 斜杠命令。

- **`v1.0.0`–`v1.4.0` — PR 证明包、`cns init`、`cns replay`、跨模型门控、追踪器与 14 语言 RTL 界面（[`CHANGELOG.md#140--2026-12-09`](../../CHANGELOG.md#140--2026-12-09)）：** 5 行 `Verified by SwarmCNS` PR 证明动作、10 秒 `uvx swarmcns init`、零 CDN `cns replay` 构建影片、可选 `Writer != Auditor` 门控、PyPI 安装包 + 应用市场包、Jira/Linear/Trello/Notion/Salesforce/Sentry 同步、`/fork` 安全围栏（`ForkedSessionError`），以及 14 语言 RTL 仪表盘。

完整技术细节与发布历史：**[CHANGELOG.md](../../CHANGELOG.md)** · **[最新版本发布](https://github.com/swarmcns/swarmcns/releases/latest)**

</details>

[↑ 返回顶部](#目录)

---

## 完整安装、官方 IDE 插件与安全升级

如需自动化 1 条提示词引导安装或零风险试用副本，请使用 **[QUICKSTART.zh-CN.md 中的方案 A](QUICKSTART.zh-CN.md#1-方案-a使用你的编程智能体自动配置推荐)**（[GET_STARTED_PROMPT.md](../../instructions/GET_STARTED_PROMPT.md) · [DRY_RUN_PROMPT.md](../../instructions/DRY_RUN_PROMPT.md)）。以下是完整的手动安装、第 1 天工作流、插件架构与安全升级路径。

### 方案 B：手动安装（分步 CLI）

#### 1. 将 SwarmCNS 安装到你的项目中（10 秒 `cns init` 或 PyPI / `install.py`）

使用 `uvx swarmcns init` 在 10 秒内快速初始化任意 Git 仓库（`cns init` — 安全的只读仓库 X-Ray、跨 13 种原生客户端（含 `gemini-cli`）的可逆 `<!-- cns:start -->` 标记，以及 `--uninstall`），或通过 PyPI 全局安装 `cns` 与 `cns-mcp`（`pip install swarmcns`），也可以将完整自包含的 SwarmCNS 运行时复制到仓库中——绝不覆盖你原有的 `AGENTS.md`：

```sh
# 10 秒快速接入（先通过 --dry-run 预览只读 X-Ray，或从 PyPI 安装独立 CLI）
uvx swarmcns init --dry-run
pip install swarmcns
```

```sh
# 标准安装 —— 完整 SwarmCNS 运行时，不含示例卡片（推荐用于现有仓库）
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo

# 入门安装 —— 添加包含 4 张卡片的新手示例 Epic（specs/EPIC_000_CNS + specs/CNS_HOME.md）
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# 可选领域模块（可重复传入：autopilot、experiments、github_bridge、lean、ops、releases、theory、trackers）
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module experiments --with-module releases

# 可选的全局受信任 CLI（~/.cns/bin/cns）与 IDE 插件包（antigravity | claude | cursor | codex | opencode | cline | roo | zed | goose | amp | gemini）
python3 /path/to/swarmcns/scripts/install_global.py
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity
```

将 SwarmCNS 本地生成的文件加入 `.gitignore`（或运行 `python3 cns/epic.py doctor --fix-gitignore`）：

```gitignore
.cns-site/
.cns-chat/
.cns-board/
.cns-local/
**/.cns.lock
cns/cns_local_streams.yaml
```

#### 2. 第 1 天核心工作流（安装完成后）

你不需要手动输入底层的卡片命令——一旦将 `cns/CNS_AGENT_RULES.md` 接入你的工具（`AGENTS.md`、`CLAUDE.md` 或 `.cursor/rules/cns.mdc`），你的编程智能体就会自动运行 `claim`、`release`、`comment` 和 `validate`：

1. **接入现有仓库——或与智能体一起规划新项目：**
   - **现有代码库：** 将 **[instructions/ADOPT_EXISTING_REPO_PROMPT.md](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** 粘贴给你的编程智能体，使其读取现有的 PRD、路线图与代码，并在不重命名现有文档的前提下将活跃工作映射进 SwarmCNS Epic（[接入现有仓库手册](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)）。
   - **新项目：** 告诉你的编程智能体你要构建什么，让它撰写首个 Epic、Spec 和工作卡片——每当设计涉及高风险时，调用 **Crucible**（并行专家安全/架构/UX 评审）或 SwarmCNS 内置的 `hardened-epic` 蓝图（[最佳实践与 Crucibles 手册](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)）。
2. **打开实时仪表盘：** 启动本地可写仪表盘（或在运行 `scripts/install_global.py` 后通过 `~/.cns/bin/cns` 启动多仓库组合模式），查看地铁图（Subway Map）、拖拽调整看板队列优先级并审批待定决策：

```sh
# 单仓库仪表盘（仅监听本地回环地址 127.0.0.1）
python3 cns/epic.py site serve --writable --port 8765

# 多仓库组合仪表盘（需先运行 scripts/install_global.py）
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765
```

3. **启动编程智能体或并行智能体：** 指示你的编程智能体——或启动并行多智能体任务（如 Claude Code / Codex / Cursor 子智能体、Antigravity `/swarm` 或多 IDE Metaswarm）——从 `specs/CNS_HOME.md` 领取就绪工作。SwarmCNS 会在幕后自动处理原子级卡片锁、声明式文件作用域、仅追加决策、哈希绑定证据与严格校验。

> 想看看智能体在底层运行的确切 CLI 命令——或者自己执行高阶检查、暂停/恢复控制、安全扫描与模块命令？请跳至 **[CLI 速查表](#cli-速查表)**。

### 在本检出目录中直接试用 SwarmCNS（Demo Project）

想在改动自己的仓库之前先试驾体验？直接在你的 SwarmCNS 检出目录中运行测试套件，并探索包含 16 个 Epic 的合成**演示项目（Demo Project）**：

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q

# 检查演示项目（Demo Project）或启动其交互式仪表盘（仅监听回环地址 127.0.0.1）
python3 framework/epic.py stale --strict --repo examples/showcase-demo
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

### 安全升级

升级现有仓库只需几秒：SwarmCNS 会保留你的仓库配置、自定义页脚以及 `AGENTS.md`，阻止在存在活跃认领时执行不安全的覆盖（仅当某张已废弃的卡片仍处于 `in_progress` 时才传入 `--force`），运行快速的 `--no-epics` **升级后体检（Post-Upgrade Doctor）**，并自动刷新仓库范围的 7 天 FinOps 遥测数据（传入 `--no-ingest` 可跳过）（[安装指南](../../docs/INSTALLATION.md)）：

```sh
# 1. 拉取最新的 SwarmCNS 版本（若通过 PyPI 安装，则运行 `pip install -U swarmcns`）
git -C /path/to/swarmcns pull

# 2. 一条快速命令升级你的仓库（已包含快速体检与仓库范围的 FinOps 刷新）
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade

# 3. 刷新全局受信任 CLI（~/.cns/bin/cns）以及已安装的 IDE 插件
python3 /path/to/swarmcns/scripts/install_global.py --upgrade --upgrade-plugins

# 4. 重启本地仪表盘以加载升级后的界面（FinOps 中新增一键“导入 IDE 成本”）
cd /path/to/your-repo && python3 cns/epic.py site serve --writable
```

### 官方 IDE 插件与仓库安装对比（零冲突）

SwarmCNS 采用三个彼此独立、互不重叠的层级——因此安装 IDE 插件与直接从仓库更新**绝不会冲突**：

| 层级 | 位置 | 提供的能力 | 升级方式 |
| :--- | :--- | :--- | :--- |
| **1. 单仓库运行时** | `<repo>/cns/` | 仓库本地 CLI、规则（`cns/CNS_AGENT_RULES.md`）、模板、蓝图与本地仪表盘 | `scripts/install.py --destination <repo> --upgrade` |
| **2. 全局受信任 CLI** | `~/.cns/trusted/` 与 `~/.cns/bin/cns` | 多仓库组合仪表盘、外部仓库的零信任校验以及实时 MCP 服务器二进制入口 | `scripts/install_global.py --upgrade` |
| **3. 官方 IDE 插件** *（可选，推荐）* | `~/.gemini/config/plugins/cns/`（或 `~/.claude/`、`~/.cursor/`、`~/.codex/`、`~/.config/opencode/`、`~/.cline/`、`~/.roo/`、`~/.config/zed/`、`~/.config/goose/`、`~/.amp/`） | 自动跨每个工作区注册 SwarmCNS 的 71 工具（`cos`）**幕僚长 MCP** 服务器，安装 **17 条原生 `/cns*` 斜杠命令**（含 `/cns-autopilot`、`/cns-panel`、`/cns-flow`、`/cns-design` 与 `/cns-govern`） + **`18` 个技能**（零常驻上下文膨胀），并添加 8 行精简指引规则 | `scripts/install_plugin.py --target all --upgrade` *（或向 `install_global.py` 追加 `--upgrade-plugins`）* |

- **如果我已经按仓库安装了 SwarmCNS，为什么还要安装插件？** 按仓库安装会为智能体提供该项目内的本地 `cns/` 文件；而插件会自动跨*所有*仓库将 `~/.cns/bin/cns mcp serve --profile cos` 接入 **Antigravity、Claude Code、Cursor（Grok Build）、Codex、OpenCode、Cline、Roo Code、Zed、Goose、Amp 或 Hermes**，在每轮对话前自动推送未读的 Antigravity 消息板指令，并按需加载深度 SwarmCNS 检查清单，避免占用你的常驻全局规则预算。
- **6 大生态应用市场与注册表支持：** 除本地安装器（`scripts/install_plugin.py`）外，SwarmCNS 还提供面向 **Antigravity**、**Claude Code**（`/plugin marketplace add swarmcns/swarmcns`）、**Cursor / Grok Build**（[.cursor-plugin/plugin.json](../../.cursor-plugin/plugin.json)）、**OpenAI Codex / `skills.sh`**（`npx skills add swarmcns/swarmcns`）、**Nous Research Hermes**（[plugins/hermes-swarmcns/README.md](../../plugins/hermes-swarmcns/README.md)）以及 **Official MCP Registry**（[server.json](../../server.json)）的原生清单。
- **如果在刷新插件之前先更新了仓库或全局 CLI 会怎样？** 一切正常不会中断——插件的 MCP 配置直接实时运行 `~/.cns/bin/cns`，其 8 行指引规则也会直接委托给每个仓库自身的 `cns/CNS_AGENT_RULES.md`。仅有可选的 `cns-workflow` 技能副本可能会滞后，而 `epic.py doctor` 中的 **`DOC-10`**（以及 `install_global.py --upgrade`）会自动跨所有已安装的 IDE 提醒你何时可更新（[IDE 插件与 GitHub 桥接手册](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)）。

```sh
# 1. 一次性安装全局受信任 CLI（~/.cns/bin/cns）
python3 /path/to/swarmcns/scripts/install_global.py

# 2. 为你的工具安装 IDE 插件（antigravity | claude | cursor | codex）
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity

# 3. 之后可通过一条命令刷新所有已安装的 IDE 插件（绝不会触碰未使用的 IDE）
python3 /path/to/swarmcns/scripts/install_plugin.py --target all --upgrade
```

### 选择你的工作流（8 篇快速上手指南）

完整的可直接复制粘贴命令位于 **[QUICKSTART.zh-CN.md](QUICKSTART.zh-CN.md)** 以及 **[46 本操作手册](../../docs/handbooks/README.md)**：

1. **单人编程（Solo Coding）：** 运行单个编程智能体，拥有持久化 Spec、原子卡片、哈希绑定证据与实时本地仪表盘（[用户指南](../../docs/USER_GUIDE.md)）。
2. **本地多 IDE 集群（Local Multi-IDE Swarm）：** 在同一仓库上同时运行 Antigravity `/swarm`、Claude Code、Codex 与 Cursor，互不覆盖文件（[本地 Metaswarm 手册](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)）。
3. **社区团队集群与公开门户（Community Team Swarm）：** 通过零信任校验、沙盒执行与可嵌入的公开进度微件邀请队友或外部贡献者（[社区集群门户手册](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)）。
4. **Lean 4 证明集群（Lean 4 Proof Swarm）：** 协调并行智能体基于锁定定义与互不相交的叶级证明文件证明定理，并附带自动化公理检查（[Lean 4 证明集群手册](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)）。
5. **AutoResearch / 评测棘轮（AutoResearch / Eval Ratchet）：** 使用锁定的评测脚本与仅追加排行榜运行自主基准测试或优化循环（[实验与 AutoResearch 手册](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)）。
6. **主协调器 / 幕僚长（Master Orchestrator / Chief of Staff）：** 通过原生 MCP 连接常驻执行助理（OpenClaw、Claude Desktop、Antigravity、Cursor、VS Code），跨单仓库或多仓库进行监控、分诊与引导（[幕僚长 MCP 手册](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [主协调器手册](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)）。
7. **演示项目与碰撞实验室（Demo Project & Collision Lab）：** 探索内置的 16-Epic **演示项目（Demo Project）**，或在 30 秒一次性**碰撞实验室（Collision Lab）**中压测实时多 IDE 协同（[演示与碰撞实验室手册](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)）。
8. **安全试用 Autopilot（`/cns-autopilot` 与 `$0` 测试实验室）：** 先用 `/cns-autopilot dry-run <epic>` 预览资格，并通过 `cns autopilot report` 查看状态摘要或运行 `$0` 高级测试实验室，再启动有界金丝雀波次（[Autopilot 与 ACP 手册](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)）。

[↑ 返回顶部](#目录)

---

## 核心词汇与运行模型

SwarmCNS 为人类与智能体定义了一套精炼的共享词汇表（完整词典与提示词短语库见 **[docs/VOCABULARY.md](../../docs/VOCABULARY.md)**）：

- **Epic：** 一个内聚的功能波次、倡议或研究轨道，拥有自己的章程、依赖图和仅追加决策日志。
- **Spec：** 设计真值（*要构建或验证什么*）。Spec 保持简洁纯粹，绝不重复维护实时状态复选框。
- **Card（卡片）：** 实时状态的单一事实来源——包含状态、依赖关系、活跃智能体锁、声明的文件作用域、历史记录、评论与哈希绑定证据。
- **Stream（流）：** 仪表盘中显示的任意具名卡片泳道——工程 Epic、缺陷、暂缓想法、观察清单、研究笔记，或被 gitignore 忽略的私有 CRM/运维轨道。
- **Swarm（集群）：** 在单台机器的单次对话中运行的协调者及其子智能体。
- **Metaswarm：** 横跨多个对话、不同编程工具、队友笔记本或云端 Worker 容器的“集群之集群”——全部通过同一份共享 SwarmCNS 状态协同。
- **“Card it”（建卡记录）：** 将任何想法、缺陷、决策或跟进事项转化为持久化卡片，确保没有任何工作会消失在聊天记录中。
- **具名严谨工程实践：** 按需调用结构化工作流——**Crucibles**（并行专家评审）、**Cold-Eye & Align** 审计、**Cross-Seam Bug Hunts（跨接缝缺陷排查）** 与 **Architectural Hardening（架构加固）**（[最佳实践手册](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)）。

### SwarmCNS 的独特之处

| 能力 | 核心价值 | 深入了解 |
| :--- | :--- | :--- |
| **零数据库，零锁定** | 纯 Python 3.10+ 标准库 + `PyYAML`。一切都以普通 Git 文件的形式紧邻代码存放。 | [架构设计](../../docs/ARCHITECTURE.md) |
| **模型无关，零 API 税** | 核心 SwarmCNS 从不调用 LLM，也无需 API 密钥——你现有的编程智能体直接读写 SwarmCNS 文件。 | [常见问题](../../docs/FAQ.md) |
| **实时多 IDE 与跨设备 Metaswarm** | 独立对话、不同 AI 工具以及队友的机器通过原子锁、文件作用域与 Git 同步消息板实时协同——无需任何云端后端。 | [本地 Metaswarm](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) |
| **零信任安全与加入者沙盒** | 在你自己的单人仓库上零阻力运行；当你加入他人仓库时，SwarmCNS 会自动扫描隐藏陷阱、强制容器沙盒隔离并限制每日计算/Token 花费。 | [安全模型](../../SECURITY.md) |
| **原生 MCP 服务器与主协调器** | 将 Claude Desktop、OpenClaw、Antigravity、Cursor、Codex 或 VS Code 接入为跨越单仓库或多仓库的幕僚长——配备最小权限配置与仅限人类的安全逃生机制。 | [幕僚长 MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) |
| **已认领卡片不可变性与崩溃安全** | 正在执行的已认领卡片在运行期间会被锁定，防止人类和并行智能体覆盖正在进行的工作，底层由原子文件写入与单锁并发安全保障。 | [用户指南](../../docs/USER_GUIDE.md) |
| **可视化仪表盘与实时进度图** | 单文件、零 CDN 的本地仪表盘，提供交互式地铁图（Subway Map）、完成网格、甘特时间线、看板、知识图谱、规则健康度与多仓库组合切换器。 | [仪表盘导览](#仪表盘导览与实时交互演示) |
| **形式化验证护栏** | 核心并发与安全规则通过 TLA+、Lean 4、快速 AST 棘轮与多进程混沌模拟进行机器级校验——且不增加任何额外运行时依赖。 | [形式化验证](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) |

[↑ 返回顶部](#目录)

---

## Metaswarm、多 IDE 协同与多用户安全

由于 SwarmCNS 完全存在于普通 Git 文件中，你可以在同一仓库上同时运行 **Antigravity、Claude Code、Codex 与 Grok Build（原 Cursor）**——无论是在同一个应用中的多个独立对话之间、同一台笔记本上的不同 IDE 之间，还是横跨队友的机器与云端 Worker 节点。

```sh
# 1. 原子化预留 Epic 编号或尚未创建的文件路径
python cns/epic.py board reserve epic --agent antigravity-1 --role coordinator --note "Next telemetry epic"
python cns/epic.py board reserve path src/telemetry/ring_buffer.py --agent antigravity-1 --note "Ring buffer"

# 2. 声明文件作用域并原子化认领卡片
python cns/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/a.py --branch feat/s1-01
python cns/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/b.py --branch feat/s1-02

# 3. 通过主题化消息在对话或 IDE 之间协同
python cns/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-01 --message "Freeze OTLP v2.1 payload?"
python cns/epic.py board post --from claude-code-1 --to @antigravity-1 --kind answer --reply-to MSG-... --message "Yes — frozen on feat/s1-02."
python cns/epic.py board read --for antigravity-1 --unread --kind answer

# 4. 在不触碰 main 分支的情况下跨笔记本同步在线状态与消息
python cns/epic.py board sync

# 5. 完成后干净释放卡片
python cns/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
```

### 并行协同如何保持安全

- **单人模式静默无感，多智能体即时感知：** 单智能体运行保持完全静默；一旦有两个或更多会话或集群同时活跃，SwarmCNS 会自动呈现实时在线状态、资源预留与主题化消息（[本地 Metaswarm 手册](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)）。
- **硬性文件作用域保护：** 智能体认领卡片时必须声明其拥有的文件，因此重叠认领会在合并冲突发生之前就被直接拒绝。
- **队列纪律与陈旧锁围栏：** 智能体无法越过更高优先级的任务或已批准的负责人指令抢跑，被取代的会话也无法意外覆盖更新后的认领。
- **对话分叉安全（`ForkedSessionError`）：** 机械会话围栏可阻止分叉后的 IDE 或 CLI 对话与父对话当前持有的卡片发生冲突或误释放（[本地 Metaswarm 手册](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md#conversation-forking-safety-fork--forkedsessionerror)）。
- **即时暂停与崩溃恢复：** 点击一次 **Pause** 即可在全部对话和笔记本上暂停所有活跃集群直至恢复；如果笔记本休眠、智能体中途崩溃，或者会话陷入失败工具重试循环，SwarmCNS 会检查 4 项活性信号并安全回收卡死锁（[故障与恢复运维手册](../../docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md)）。
- **直达实时集群的引导与项目协调器：** 将运行中指令直接路由至特定 Epic 的活跃集群（`epic.py board post --to-epic`），使用零 LLM Token 消耗的机制在新消息到达时唤醒监督者（`epic.py board watch --wake-on-message`），并通过可选的交互式项目协调器在对话与仪表盘之间同步更新（[项目协调器手册](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md)）。
- **安全的终端白名单与 Grok Bot 访问：** 在[智能体权限指南](../../docs/AGENT_PERMISSIONS.md)中为 Antigravity、Claude Code、Codex CLI、Cursor / Grok Build 与 Windsurf 配置经过实战验证的终端允许/拒绝预设——或让 Grok Bot 以只读权限连接至你的实时 SwarmCNS 消息板。
- **30 秒极速体验：** 在 [examples/collision-lab/README.md](../../examples/collision-lab/README.md) 中拉起一个一次性的多 IDE 压测仓库。

### 多用户团队与本地主权

- **你始终掌控自己的机器：** 本地策略、审批与硬件限制都存储在你本地磁盘的 Git 之外——任何远程队友或对端智能体都无法覆写你的本地安全规则（[安全模型](../../SECURITY.md)）。
- **提示词注入围栏与显式卡片同意：** 对端编写的卡片与消息会剥离隐藏的终端/Unicode 欺骗字符，明确标定为不可信数据边界，并且在多用户模式下必须经你本地批准后方可执行。
- **用户可控的硬件与预算上限：** 每位贡献者都可以直接从仪表盘或 CLI 决定愿意向共享 Metaswarm 提供的 CPU、内存、磁盘、GPU 以及每日 Token/美元预算额度（[多用户管理手册](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)）。
- **无服务器团队治理：** 无需中心服务器即可管理角色、10 分钟单次有效邀请、基于 SSH 签名的每用户 Git 引用、审核队列以及成员撤销。

### 零信任供应链与加入者沙盒

单人仓库以及团队负责人在自己仓库上运行时完全零额外阻力。当你加入外部或共享的 Metaswarm 时，SwarmCNS 会自动保护你的宿主机、凭据与 Token 预算：

```sh
# 1. 从官方 swarmcns/swarmcns 安装一次仓库外的全局受信任 CLI
python3 scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. 在 AI IDE 中打开任何外部仓库或加入其 Metaswarm 之前先严格校验
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# 3. 通过负责人邀请加入（自动设置保守上限 + 容器沙盒）并在沙盒内安全工作
~/.cns/bin/cns team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.cns/bin/cns sandbox init-devcontainer --repo /path/to/external-repo
~/.cns/bin/cns sandbox shell --repo /path/to/external-repo

# 4. 查看滚动 24 小时贡献用量与预算
~/.cns/bin/cns usage show --repo /path/to/external-repo
```

- **绝不直接执行不可信仓库中的代码：** 从你的只读全局安装运行 `~/.cns/bin/cns`，这样 SwarmCNS 会在你打开仓库前校验其清单哈希，并扫描 Git Hooks、IDE 任务、DevContainer、MCP 配置与规则文件中的隐藏陷阱（[安全模型](../../SECURITY.md)）。
- **加入者默认启用容器沙盒：** 协作者任务会在加固且资源受限的 Docker/DevContainer 沙盒中运行（原生自动识别 Cognition Devin、OpenHands、Cursor Cloud Agents、Codex Cloud、GitHub Codespaces 与云端 GPU 容器实例），除非人类显式选择退出（[云端 Worker 与沙盒手册](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [沙盒示例](../../examples/zero-trust-sandbox/README.md)）。
- **内置防搭便车与单卡预算：** 对并发智能体数、卡片数、Token 消耗与美元花费实施滚动 24 小时上限与单卡预算控制，确保共享集群绝不会意外耗尽你的账户额度。

[↑ 返回顶部](#目录)

---

## 原生 MCP 服务器、主协调器与告警桥接

SwarmCNS 内置**零依赖的 Model Context Protocol（MCP）服务器**（`cns mcp serve`），并配有可选的**Metaswarm 主协调器（Master Orchestrator）**。你可以将任意支持 MCP 的桌面助手、编程 IDE 或自定义智能体框架（见下方客户端矩阵）作为跨单仓库或多仓库的**幕僚长（Chief of Staff，CoS）**接入，无需 Node 或第三方 SDK。

- **实时桌面、Webhook 与移动端告警：** 在仪表盘顶部开启 **`🔔 Alerts`** 启用浏览器桌面通知；为 Zapier/IFTTT/n8n/Make/Slack/Discord/PagerDuty 配置仅限本地出站的签名 Webhook（`epic.py notify`）；或将 OpenClaw 的 Telegram/WhatsApp/Slack/Discord 中继与 SwarmCNS MCP 结合，实现双向移动端审批（[Webhook 与自动化桥接手册](../../docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [幕僚长 MCP 手册](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)）。

### 支持的 MCP 客户端与协调器

| 类别 | 兼容客户端与中枢 | 配置预设 / 目标 |
| :--- | :--- | :--- |
| **全天候幕僚长中枢** | **OpenClaw** *(通过 Telegram、WhatsApp、Slack、Discord 或 Web UI 7×24 驱动 SwarmCNS)* | `--client openclaw` → `~/.openclaw/openclaw.json`（`mcp.servers`） |
| **桌面执行助手** | **Claude Desktop / Claude Cowork**、**Antigravity** *(ops 对话 + `/schedule`)* | `--client claude` 或 `--client antigravity`（`mcpServers`） |
| **智能体编程 IDE 与 CLI** | **Claude Code**、**Cognition Devin** *(Cloud/Desktop/CLI/Outposts)*、**Gemini CLI**、**Grok Build（Cursor）**、**OpenCode**、**Cline**、**Roo Code**、**Windsurf**、**Zed**、**Block Goose**、**Sourcegraph Amp**、**VS Code / GitHub Copilot**、**OpenAI Codex** | `--client claude\|devin\|gemini-cli\|cursor\|codex\|opencode\|cline\|roo\|windsurf\|zed\|goose\|amp\|vscode`（Gemini CLI 为 `~/.gemini/settings.json`；VS Code 为 `servers`；Codex 为 `~/.codex/config.toml` 中的 `[mcp_servers.cns]`） |
| **自定义智能体框架** | **LangGraph**、**CrewAI**、**PydanticAI**、**OpenAI / Anthropic Agent SDK**、内部协调器 | `--client generic`（标准本地 `stdio` JSON-RPC 2.0） |

> [!TIP]
> **多仓库幕僚长控制面：** 在同一个客户端中注册多个具名 MCP 条目（例如 `cns-app`、`cns-api`、`cns-research`），即可让同一位执行助手在单次对话中跨整个项目组合跟踪状态、提交缺陷并协调各集群。

### 你的幕僚长与主协调器能做什么

- **即时全局态势感知：** 一次调用即可读取跨仓库的实时 Epic 进度、阻塞项、活跃会话、信任状态与花费情况。
- **在任意对话中“建卡记录（Card it）”：** 无需接触原始 YAML，即可直接创建缺陷单、跟进事项、想法或新工作卡片。
- **安全引导集群：** 投递负责人收件箱指令、向活跃协调器发消息，或在不破坏文件锁的情况下暂停/恢复整个 Metaswarm。
- **外环主协调器：** 可在单人模式下选择启用（`solo`）或在多用户模式下自动运行（`multi_user`），提供层级化的策略上限、始终收敛终止于人类负责人的递归升级树、自动冲突裁决以及怀疑者（Skeptic）QA 审计（[Metaswarm 主协调器手册](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)）。

### 1 条命令配置客户端

```sh
# 标准 mcpServers JSON（Claude Desktop、Antigravity、Claude Code、Cursor、Windsurf、generic）
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos

# Cognition Devin、Gemini CLI、Codex、OpenCode、Cline、Roo Code、Zed、Goose 或 Amp
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client codex
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client amp

# 专用只写盲投接入配置（1 个工具：cns_intake_add，0 个读取或资源暴露面）
~/.cns/bin/cns mcp config --repo /path/to/repo --profile inbox_only --client gemini-cli

# OpenClaw（~/.openclaw/openclaw.json -> mcp.servers，transport 为 "stdio"）
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client openclaw

# VS Code / GitHub Copilot（用户级 mcp.json -> servers，type 为 "stdio"）
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client vscode
```

将生成的配置块粘贴到你的用户级 MCP 客户端配置中：

```json
{
  "mcpServers": {
    "cns": {
      "command": "~/.cns/bin/cns",
      "args": ["--repo", "/path/to/repo", "mcp", "serve", "--profile", "cos", "--agent", "cos-agent"]
    }
  }
}
```

### 最小权限配置与安全边界

每一次 MCP 工具调用都会经过经 Lean 4 验证的权限配置门控（[幕僚长 MCP 手册](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)）：

| 配置文件 | 允许的工具层级 | 适用角色 |
| :--- | :--- | :--- |
| **`core`** *(`cns-mcp` 默认)* | `read`（`10`）+ `inbox_write`（`2`）+ `cos_write`（`6`）+ `execution_claim`（`2`） | 精简默认 MCP 接口（通过 `CORE_PROFILE_TOOLS` 提供 `20` 个工具：状态/就绪/读取/搜索/召回/消息板/校验/证明/验证/信任、`cns_intake_add`/`cns_intake_resolve`、卡片/缺陷/评论/收件箱/消息板/检查点，以及 `cns_claim`/`cns_release`；传入 `--profile cos` 启用 `71` 个工具，或 `--profile full` 启用 `73` 个工具） |
| **`readonly`** | `read`（`cns_overview`、`cns_ready`、`cns_card_read`、`cns_search`、`cns_recall_related`、`cns_autopilot_status`、`cns_autopilot_report`、`cns_backlog_hygiene`、`cns_bulk_preview`、`cns_housekeep_plan`、`cns_reflex_status`、`cns_models_status`、`cns_personas_catalog`、`cns_teams_list`、`cns_workflows_list`、`cns_workflow_plan`、`cns_skills_status`、`cns_skills_catalog_search`、`cns_cross_repo_status`、`cns_mandate_check_change`、`cns_board_snapshot`、`cns_verify_repo`、`cns_trust_status`、`cns_usage_show`、`cns_validate`、`cns_check_rules`、`cns_sentinel_check`、`cns_orchestrator_tick`、`cns_ops_due`、`cns_notify_status`、`cns_get_card_dirty_diff`、`cns_check_pr_proof`、`cns_list_worktrees`、`cns_worktree_status`、`cns_finops_leaderboard`）外加 `8` 个经隐私过滤的 `cns://` 资源 | 状态仪表盘、`O(N)` GraphRAG 召回（`cns_recall_related`）、积压项卫生与批量/自我维护预览（`cns_backlog_hygiene`、`cns_bulk_preview`、`cns_housekeep_plan`）、人格/团队/工作流检查（`cns_personas_catalog`、`cns_teams_list`、`cns_workflows_list`、`cns_workflow_plan`）、模型路由检查（`cns_models_status`）、跨仓库状态（`cns_cross_repo_status`）、`L0..L4` 策略检查（`cns_mandate_check_change`）、Autopilot/反应树/技能/目录检查、PR 证明就绪度、关联工作树检查、FinOps 排行榜、脏工作树 Diff 检查、Webhook 状态、规则/哨兵/协调器看门狗以及只读审计（`35` 个工具） |
| **`owner_readonly`** | `read`（相同的 `35` 个只读工具）外加所有者授权的私有流只读权限与 `8` 个 `cns://` 资源 | 供远程个人助理通过加固环回 HTTP MCP（`cns mcp serve --transport http`）+ 零开放端口 Cloudflare Tunnel 使用（`35` 个工具；零写入） |
| **`inbox_only`** | `inbox_write`（`cns_intake_add` 与仅限创建者的 `cns_intake_resolve`，零 `cns://` 资源） | 面向 Cloudflare Email Worker、`support@swarmcns.ai` 后台、社交/社区 Bot、Google Workspace Gemini 与 Webhook 中继的盲投接入与创建者结单——零仓库读取暴露面（`2` 个工具） |
| **`cos`** *(插件预设)* | `read` + `cos_write` + `inbox_write`（`36` 个编排与接入写入工具） | 幕僚长编排——建卡、盲投接入与结单、隔离外部技能提案、原子化积压项晋升、按需 `$0` 自我维护（`cns_housekeep_run`）、工作树 GC、归档/回溯/回收站、收件箱指令、消息板发帖、暂停/恢复、`<= 5s` 急停开关、策略提案、`DEC-*` 决议、`wait-human`、`$0` 回复草稿、Owner Email-to-CoS、哨兵、冲突裁决与怀疑者 QA（`71` 个工具） |
| **`full`** | `read` + `cos_write` + `inbox_write` + `execution_claim`（`cns_claim`、`cns_release`） | 位于授权工作区内的执行智能体（`73` 个工具；MCP `2025-06-18` `ToolAnnotations` 含 `openWorldHint` + `structuredContent`、类型化 `effect_class` + `outcome_state` 并强制执行所有安全、宪法与配额门控） |

- **用户级注册与加固环回 HTTP：** 务必在指向 `~/.cns/bin/cns` 的个人配置中注册 SwarmCNS MCP——切勿自动运行来自不可信仓库的 `.mcp.json`（当同级 `.mcp.json` 在 `/freeze` 或只读人格旁同时挂载根可写的 `filesystem`/`git` 服务器时，`cns doctor` / `cns guard` 会发出警告）。如需连接远程个人助理，请使用 `cns mcp serve --transport http`（严格环回绑定 + `0o600` SHA-256 Bearer 令牌 + `60 req/min` 速率限制）。
- **仅限人类的宪法与安全逃生通道保持隔离：** 破坏性回收站彻底清理、策略激活、授权引导、人工决策决议与回滚、怀疑者覆写、外部技能准入、实时外发邮件/GitHub 发送、沙盒退出、配额覆写、危险卡片审批与团队踢人在全部 `6` 个配置文件中均从 `tools/list` 隐藏并无条件拒绝（请参阅[幕僚长 MCP 手册](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)）。

[↑ 返回顶部](#目录)

---

## 仪表盘导览与实时交互演示

*以下所有截图均来自内置的合成**演示项目（Demo Project）**（`examples/showcase-demo/`——包含 16 个 Epic、152 张卡片、38 项决策以及跨 947 条边的 353 个知识图谱节点）。`examples/` 中的任何内容都不会被复制到你的仓库中。*

- **14 语言本地化与完整 RTL 支持：** 在**设置**中即可于英语、西班牙语、法语、德语、葡萄牙语、日语、简体与繁体中文、阿拉伯语（RTL）、韩语、印地语、意大利语、荷兰语及希伯来语（RTL）之间切换仪表盘，覆盖可写服务、只读服务以及离线静态构建版本——包括已本地化的 `<cns-progress-map>` 公开嵌入微件。
- **多显示器弹出与停靠标签页：** 点击 **Collapse All** 旁边的 **`↗ Pop Out`**，即可将任意当前标签页（包括 **Modules**）弹出到独立精简窗口，支持 **`↙ Dock Back`** 停靠回原位，并在窗口间实时同步主题、语言以及卡片或消息板更新。

一条命令即可在本地启动完整的交互式演示（请参阅 **[演示项目与碰撞实验室手册](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)**）：

```sh
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

*（追加 `--writable` 可体验人类控制面、看板拖拽排序与实时卡片操作。）*

### 总览与 3 模式实时进度图
![SwarmCNS 仪表盘总览 — 深色模式](../../docs/images/dashboard-overview.png)

<details>
<summary>预览浅色模式总览、完成网格、甘特时间线、一键嵌入弹窗与独立嵌入微件</summary>

![SwarmCNS 仪表盘总览 — 浅色模式](../../docs/images/dashboard-overview-light.png)
![SwarmCNS 仪表盘进度图 — 完成网格](../../docs/images/dashboard-progress-grid.png)
![SwarmCNS 仪表盘进度图 — 甘特时间线](../../docs/images/dashboard-progress-gantt.png)
![SwarmCNS 仪表盘一键嵌入弹窗](../../docs/images/dashboard-embed-dialog.png)
![SwarmCNS 独立嵌入微件](../../docs/images/dashboard-embed-standalone.png)

</details>

### 多仓库组合切换器与动态 `Modules ▾` 菜单
<details>
<summary>预览多仓库组合抽屉与 Modules 下拉菜单</summary>

![SwarmCNS 仪表盘多仓库组合](../../docs/images/dashboard-portfolio.png)
![SwarmCNS 仪表盘 Modules 下拉菜单](../../docs/images/dashboard-modules-dropdown.png)

</details>

### 看板与通用卡片操作
![SwarmCNS 仪表盘看板](../../docs/images/dashboard-kanban.png)

<details>
<summary>预览通用卡片详情抽屉（向 @agent 发消息、在消息板讨论、评论与强制释放）</summary>

![SwarmCNS 仪表盘卡片详情抽屉](../../docs/images/dashboard-card-actions.png)

</details>

### Epic 与规范阅读器
![SwarmCNS 仪表盘 Epic 与规范](../../docs/images/dashboard-epics.png)

### 图谱 — 依赖 DAG
![SwarmCNS 仪表盘依赖图 — 最新 Epic](../../docs/images/dashboard-dag-latest.png)

![SwarmCNS 仪表盘依赖图 — 全 Epic 集群图谱](../../docs/images/dashboard-dag.png)

### 图谱 — 知识图谱与全局搜索（353 节点 · 947 条边）
![SwarmCNS 仪表盘知识图谱](../../docs/images/dashboard-knowledge.png)

### 审计与规则 — 决策、证据审计与 4 层规则健康度
![SwarmCNS 仪表盘决策与审计 — 深色模式](../../docs/images/dashboard-audit.png)

<details>
<summary>预览浅色模式决策与审计</summary>

![SwarmCNS 仪表盘决策与审计 — 浅色模式](../../docs/images/dashboard-audit-light.png)

</details>

### 时序时间线
![SwarmCNS 仪表盘时序时间线](../../docs/images/dashboard-chronology.png)

### 消息板与集群 — 实时在线状态、哨兵、主协调器与收件箱
![SwarmCNS 仪表盘消息板与集群](../../docs/images/dashboard-board.png)

### 人类收件箱与消息阅读托盘
![SwarmCNS 仪表盘人类收件箱阅读托盘](../../docs/images/dashboard-inbox-tray.png)

### 团队治理、供应链信任与硬件/预算上限
在 **Identity & Team Governance（身份与团队治理）** 中，团队负责人可以签发 10 分钟单次有效邀请链接、批准加入申请、管理消息与卡死回收策略，并查看实时供应链信任状态。每位协作者也可以一键限制自己本地的 CPU、内存、GPU 以及每日/单卡 Token 与美元预算（[多用户管理手册](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)）。

![SwarmCNS 仪表盘身份与团队治理](../../docs/images/dashboard-governance.png)

<details>
<summary>预览本地设备容量限制与贡献配额</summary>

![SwarmCNS 仪表盘本地设备容量](../../docs/images/dashboard-device-capacity.png)

</details>

### 设置、流治理与可选模型路由（`cns models`）
使用 SwarmCNS 内置的 `$0` 离线本地模式，或仅通过环境变量名称（绝不保存明文 API 密钥）在 Ollama、LM Studio（支持一键检测模型）、OpenRouter、OpenAI、Anthropic、Gemini、DeepSeek、xAI / Grok、Groq、Mistral 或自定义 OpenAI 兼容端点（`12` 个预设）间配置可选的按任务路由（[模型路由与 API 密钥手册](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [用户指南](../../docs/USER_GUIDE.md)）。在 **设置 → 流（Settings → Streams）** 中管理各流前缀（`card_id_prefix`）与质量检查（`skeptic_policy`）。

![SwarmCNS 仪表盘设置与模型配置](../../docs/images/dashboard-settings.png)

<details>
<summary>预览零 CDN 导出菜单（PNG 截图、JSON、Markdown 与 PDF）</summary>

![SwarmCNS 仪表盘导出菜单](../../docs/images/dashboard-export-menu.png)

</details>

### 即时 `⌘K` / `Ctrl+K` 命令面板
![SwarmCNS 仪表盘命令面板](../../docs/images/dashboard-cmd-palette.png)

[↑ 返回顶部](#目录)

---

## 形式化验证与工程护栏

**安装到使用方仓库中的 `cns/` 副本严格保持零额外依赖（仅依赖 Python 3.10+ 标准库 + `PyYAML`）。** 而在 SwarmCNS 源码仓库内部，关键锁、并发协议与安全边界在 CI 中通过四层机制接受机器校验（[形式化 CI 工作流](../../.github/workflows/formal.yml) · [形式化验证手册](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) · [验证记录](../../docs/VERIFICATION.md#formal-proof--benchmark-inventory)）：

- **TLA+ 并发模型：** 十一个穷尽式 TLC 模型（`2,992,474` 个通过状态，覆盖 `22/22` Fixed+Buggy 配置）证明了无死锁加锁、原子卡片认领、暂停/恢复因果支配、邀请吊销、跨仓库 CSRF 隔离、工作树回溯纪元、急停与自愈循环、陈旧锁恢复、策略纪元阻塞、远程 CAS 租约以及 Autopilot `/swarm` 所有权。每个通过的规约均配有一个故意构造的失效反例，确证不变量能够捕获真实并发竞态。
- **Lean 4 决策矩阵证明：** 实时 Python 安全、治理与授权表自动导出为 **65 个 Lean 4 模块，包含 `569` 条公开定理**（`480` `decide`、`165` 条私有定理、`734` 条总定理、`0 sorry`、`0 axiom`、零 Mathlib 依赖），并在每次 PR 时检测漂移。
- **静态 AST 与安全棘轮：** 亚秒级标准库检查强制执行零依赖纯度、模块隔离、安全序列化、HTTP Host/CSRF/SSRF 守卫、隐私与密钥泄漏防护、宪法不可变性、CI 供应链钉扎，以及 14 种语言 UI（`2,472` 词条 × `14` 种语言）与形式化模型同步。
- **种子混沌模糊测试、Eval 门控与实时竞态端到端测试：** 确定性轨迹与 UI Reducer 模糊测试器、定量评估回归门控、实时 6 进程操作系统碰撞模拟器（`623` 次并发操作零违规）、12 智能体工作树压测实验室、8 套件 `$0` 高级测试实验室以及 20–50 智能体 POSIX `flock` + `--chaos` 规模基准测试，端到端验证真实磁盘与浏览器行为。

### 测试实验室与集群规模基准测试

可复现的离线基准测试位于 [examples/advanced-test-lab/README.md](../../examples/advanced-test-lab/README.md)（完整遥测数据见 [docs/VERIFICATION.md](../../docs/VERIFICATION.md)）：

| 基准测试 | 规模与成本 | 关键已验证结果 |
| :--- | :--- | :--- |
| **高级测试实验室（`--bench all`）** | `8/8` 套件（`36/36` 项检查）、`$0.00`、`~47–51s` | Autopilot `3A` 自愈、理论推导、自主旋钮、6 个断路器（`<= 5s` 急停开关）、多用户竞态、混合辩证小组、13 个人格、5 个团队以及 4 个可组合工作流 |
| **集群规模与混沌模拟（20 智能体）** | `20` 个并发操作系统进程（`~17–24s`、`24–26 claim ops/s`） | `0` 次重复认领、`0` 张损坏卡片、`0` 条丢失 `.cns-board/` 消息 |
| **集群规模与混沌模拟（50 智能体）** | `50` 个并发操作系统进程（`~25–34s`、`27–34 claim ops/s`） | `720` 条消息板消息、`138` 次过期纪元/重叠拒绝、`0` 次重复认领、`0` 张损坏卡片、`0` 条丢失消息，完整混沌恢复（`validate --strict` PASS） |

```sh
# 复现 8 套件 $0 高级测试实验室与 50 智能体混沌规模基准测试
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
python3 examples/advanced-test-lab/scale_sim.py --agents 50 --chaos --json
```

<details>
<summary><b>查看详细的形式化证明与基准测试清单（TLA+ 状态数、65 个 Lean 4 模块与混沌套件）</b></summary>

完整细节见 [docs/VERIFICATION.md](../../docs/VERIFICATION.md#formal-proof--benchmark-inventory) 与[形式化验证手册](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md)。

#### TLA+ / TLC 并发模型（[`formal/tla/`](../../formal/tla/) · [`scripts/run_tlc.py`](../../scripts/run_tlc.py)）

| 模型 | 已验证结果（`11` 个模型 / `22` 份配置，`2,992,474` Fixed 状态） |
| :--- | :--- |
| `CnsClaimReorder.tla` | `11,448` 个状态 **PASS**（`NoDoubleClaim`、`NoOverlappingActivePaths`、`ClaimedCardImmutable`、`PrecedenceRespected`、`NoNestedLockDeadlock`、`ClaimEpochFencing`）；`_Buggy` 在 `22` 个状态内捕获 `NoNestedLockDeadlock` |
| `CnsControlSync.tla` | `2,922,408` 个状态 **PASS**（`PauseBeatsConcurrentResume`、`PausedBlocksNewClaims`、`SingleWinnerReservation`、`NoCrossUserMessageTamper`）；`_Buggy` 在 `1,824` 个状态内捕获 `PauseBeatsConcurrentResume` |
| `CnsCommunityApplicationFlow.tla` | `401` 个状态 **PASS**；`_Buggy` 在 `192` 个状态内捕获 `RevokedNeverReplaysInvite` |
| `CnsPortfolioCsrfIsolation.tla` | `270` 个状态 **PASS**；`_Buggy` 在 `39` 个状态内捕获 `NoCrossRepoCsrfMutation` |
| `CnsRemoteCasLease.tla` | `4,568` 个状态 **PASS**；`_Buggy` 在 `24` 个状态内触发 `InvSingleActiveFencedWriter` 违规 |
| `CnsSwarmAutopilotBridge.tla` | `136` 个状态 **PASS**；`_Buggy` 捕获单 Swarm 冲突 `InvSingleActiveOwnerPerEpic` |
| `CnsWorktreeRewind.tla`、`CnsAutopilotKillSwitch.tla`、`CnsStaleLockRace.tla`、`CnsAutopilotSelfHealLoop.tla`、`CnsPolicyEpochDecisionBlock.tla` | 全部 `5` 份 Fixed 配置 **PASS**，且对应 `_Buggy` 反例均按预期失败 |

#### Lean 4 有限决策矩阵（[`formal/lean/`](../../formal/lean/) · [`scripts/export_cns_tables_to_lean.py`](../../scripts/export_cns_tables_to_lean.py)）

从实时 Python 表自动导出（`0` 漂移），包含 `569` 条公开定理（`480` `decide`、`165` 条私有定理、`734` 条总定理、`0 sorry`、`0 axiom`、零 Mathlib）：

- **治理、权限与信任（`13`）：** `GovernanceMatrix.lean`、`ControlLattice.lean`、`ZeroTrustClaimMatrix.lean`、`McpProfileMatrix.lean`（含 `core` 与 `owner_readonly` 的 `30` 个状态）、`McpHttpAuthGateMatrix.lean`、`McpResourcePrivacyMatrix.lean`、`CommunityMembershipMatrix.lean`、`OrchestratorAuthorityMatrix.lean`、`ControlLoopAuthorityGateMatrix.lean`（`1,600` 个状态）、`MandateEnforcementGateMatrix.lean`、`PolicyAmendmentGateMatrix.lean`、`DecisionBlockGateMatrix.lean`、`OwnerEmailCosGateMatrix.lean`
- **隐私、导出与护栏（`12`）：** `PublicExportFilterMatrix.lean`、`PortfolioHttpGateMatrix.lean`、`CardPrivacyGateMatrix.lean`、`VisibilityExceptionGateMatrix.lean`、`ReplayExportFilterMatrix.lean`、`RecallPrivacyBridgeMatrix.lean`、`RecallEmbeddingSsrfMatrix.lean`、`WebhookSsrfMatrix.lean`、`DestructiveGuardGateMatrix.lean`、`DirtyDiffGateMatrix.lean`、`InitSafetyGateMatrix.lean`、`LeanProofAuditMatrix.lean`
- **卡片生命周期、租约与 Git/CI 门控（`18`）：** `SkepticDoneGateMatrix.lean`、`ForkedSessionGateMatrix.lean`、`RetryLoopStallGateMatrix.lean`、`BacklogPromotionGateMatrix.lean`、`CrossModelAuditGateMatrix.lean`、`PrProofGateMatrix.lean`、`WorktreeReleaseGateMatrix.lean`、`RewindGateMatrix.lean`、`StaleLockRemediationGateMatrix.lean`、`ReleaseGateDriftMatrix.lean`、`CardArchiveTrashGateMatrix.lean`、`HumanWaitGateMatrix.lean`、`CrossRepoLinkGateMatrix.lean`、`KnowledgeCurationGateMatrix.lean`、`RemoteCasLeaseGateMatrix.lean`、`ForkContributorClaimGateMatrix.lean`、`PlanAndQaGateMatrix.lean`、`AutoPrGateMatrix.lean`
- **Autopilot、反射树、接入、路由、自我维护与技能（`22`）：** `AutopilotCapabilityGateMatrix.lean`、`BudgetPacingBandGateMatrix.lean`、`ReflexDispatchGateMatrix.lean`、`AutopilotDispatchGateMatrix.lean`、`SelfHealRetryGateMatrix.lean`、`AdmittedSkillPromotionGateMatrix.lean`、`SkillPolicySandboxGateMatrix.lean`、`ExternalSkillAdmissionGateMatrix.lean`、`ModelRoutingBudgetGateMatrix.lean`、`CapabilityPreflightGateMatrix.lean`、`BakeoffDispatchGateMatrix.lean`、`WakeOnTriggerGateMatrix.lean`、`InboxQuarantineGateMatrix.lean`、`EmailIntakeGateMatrix.lean`、`IntakeRoutingGateMatrix.lean`（`96` 个状态）、`HousekeepActionGateMatrix.lean`（`576` 个状态）、`OutboundReplyGateMatrix.lean`、`FactoryApplyPolicyMatrix.lean`、`TrackerImportGateMatrix.lean`、`TopControlGateMatrix.lean`、`FinopsAttributionGateMatrix.lean`、`OtlpReceiverGateMatrix.lean`

#### 静态 AST 棘轮与种子混沌 / 压测套件

- **静态 AST 与卫生棘轮（[`scripts/check_cns_invariants.py`](../../scripts/check_cns_invariants.py)）：** `<1s` 检查强制保障 stdlib+PyYAML 纯度、模块隔离、`importlib` 白名单、禁用 API 与 LLM SDK 检查、锁顺序安全、HTTP `POST` Host/CSRF/可写守卫、防 SSRF 传输与仅限环回的 OTLP/嵌入/HTTP-MCP 门控、宪法 `Layer 0.5` 与 `HUMAN_ONLY_ESCAPE_TOOLS` 墙、`PRIV-05`/`PRIV-06` 与 `ops` PII 检查、CI 40 位 SHA 钉扎、常驻上下文预算、14 语言仪表盘 UI 本地化一致性、零 CDN/XSS 资源卫生，以及 TLA+/Lean 同步。
- **混沌模糊测试器、Eval 门控与模拟器：** [`tests/test_chaos_and_sim.py`](../../tests/test_chaos_and_sim.py)、[`tests/test_v191_eval_regression_gate.py`](../../tests/test_v191_eval_regression_gate.py)、[`tests/test_v191_hardening_chaos.py`](../../tests/test_v191_hardening_chaos.py)、[`tests/test_v191_stress_sim_and_wheel_e2e.py`](../../tests/test_v191_stress_sim_and_wheel_e2e.py)、[`tests/test_v120_formal_and_fuzz.py`](../../tests/test_v120_formal_and_fuzz.py)、[`tests/test_v130_formal_and_chaos.py`](../../tests/test_v130_formal_and_chaos.py)、[`tests/test_v140_chaos_fuzz.py`](../../tests/test_v140_chaos_fuzz.py)、[`tests/test_worktree_rewind_chaos.py`](../../tests/test_worktree_rewind_chaos.py)、[`tests/test_top_finops_chaos.py`](../../tests/test_top_finops_chaos.py)、[`tests/test_v160_formal_and_chaos.py`](../../tests/test_v160_formal_and_chaos.py)、[`tests/test_v170_formal_and_chaos.py`](../../tests/test_v170_formal_and_chaos.py)、[`tests/test_v18_chaos_fuzz.py`](../../tests/test_v18_chaos_fuzz.py)，以及 [`examples/collision-lab/metaswarm_sim.py`](../../examples/collision-lab/metaswarm_sim.py)（`623` 次多进程并发操作零违规、12 智能体工作树压测实验室、`12` 场景 `$0` Sim-Lab、隔离虚拟环境 Wheel 陌生人端到端测试，以及 50-Epic / 1,500-卡片 `--scale-bench`）。

</details>

在本地运行验证套件（参阅 [docs/VERIFICATION.md](../../docs/VERIFICATION.md)）：

```sh
python3 scripts/check_cns_invariants.py
python3 scripts/export_cns_tables_to_lean.py --check
python3 scripts/run_tlc.py --jar /path/to/tla2tools.jar --workers auto
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json
python3 -m pytest -q tests/test_formal_tla.py tests/test_formal_lean.py tests/test_chaos_and_sim.py
```

[↑ 返回顶部](#目录)

---

## 智能体指令、运行规则与仪表盘对话

仅安装 Python CLI 还不够——SwarmCNS 是**人类与编程智能体之间的共享契约**。如果未将清晰的规则加载到智能体的指令中，智能体就会退回到依赖对话记忆、跳过检查点或在编辑时相互碰撞。

SwarmCNS 在 [`instructions/`](../../instructions/) 目录下提供了四个干净、独立于仓库的指令文件：

| 文件 | 角色 | 使用方式 |
| :--- | :--- | :--- |
| **[`instructions/CNS_AGENT_RULES.md`](../../instructions/CNS_AGENT_RULES.md)** | **必需**的核心 SwarmCNS 契约 | 接入每个 SwarmCNS 仓库；定义上下文重建、卡片、检查点、原子锁与负责人收件箱纪律。 |
| **[`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](../../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md)** | **可选**工程实践剧本 | 零上下文成本被动安装；涵盖 Spec 优先设计、Crucibles、形式化验证与精简规则分层。 |
| **[`instructions/AGENTS.example.md`](../../instructions/AGENTS.example.md)** | 起始仓库规则模板 | 合并到你的 `AGENTS.md`、`CLAUDE.md` 或 `.cursor/rules/cns.mdc` 中。 |
| **[`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** | 现有仓库接入提示词 | 粘贴到编程智能体中，在不移动现有文档的前提下干净接入 SwarmCNS。 |

### 规则优先级与冲突检查器（`epic.py check-rules`）

SwarmCNS 从不覆盖你现有的 `AGENTS.md`、`CLAUDE.md` 或个人 IDE 规则。它采用清晰的**四层优先级栈**（`本地主机安全` → `SwarmCNS 机械不变量` → `共享仓库契约` → `个人用户规则`），并提供只读检查器，在规则冲突、过大的常驻规则文件或重复 Spec 名称导致漂移之前提前捕获问题（[规则与冲突检查器手册](../../docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md)）：

```sh
# 审计仓库规则与 Epic/Spec 命名（CI 中添加 --strict，检查个人 IDE 规则添加 --include-global）
python3 cns/epic.py check-rules
~/.cns/bin/cns check-rules --repo /path/to/repo --include-global --strict
```

### 仪表盘对话与滚动记忆

- **开箱即用 `$0` 离线运行：** 本地模式直接基于实时 SwarmCNS 状态回答问题并起草 `[Approve & Apply]` 变更提案，无需任何 API 密钥。
- **自带模型（`cns models`）：** 保持 `$0` 本地模式，或在 `0o600` `.cns-local/models.json` 中仅使用环境变量名称跨 Ollama、LM Studio、OpenRouter、OpenAI、Anthropic、Gemini、DeepSeek、xAI / Grok、Groq、Mistral 或自定义 OpenAI 兼容端点（`12` 个预设）配置具名配置文件，支持回退链与每日美元上限（[模型路由手册](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md)）。
- **滚动阶段式历史：** 通过将已完成阶段封装为紧凑的本地交接摘要，让长对话始终保持快速且可检索（[用户指南](../../docs/USER_GUIDE.md)）。

[↑ 返回顶部](#目录)

---

## 可组合可选模块与纯 YAML 蓝图

在常规软件项目中，SwarmCNS 无需启用任何可选模块即可开箱即用。当你需要特定领域工作流时，可以随时接入八个零依赖可选模块中的任意一个（全部**默认关闭**且经过 SHA-256 校验）：

- **`autopilot`** — 在隔离同级 Git 工作树中围绕就绪卡片运行本地有界的 `cns dispatch` Autopilot 自动派发，配备 `<= 5s` 看门狗终止与预算节流（[Autopilot、反应树、技能与 ACP 手册](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)）。

- **`theory`** — 在理论研究仓库中跟踪假设、证明、反驳以及陈旧前提（[研究与理论手册](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)）。
- **`lean`** — 协调 5–100+ 智能体证明 Lean 4 定理，配备锁定定义、互不相交的叶级证明文件以及自动公理审计（[Lean 4 证明集群手册](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)）。
- **`experiments`** — 运行 Karpathy 风格的 AutoResearch 优化循环，配备锁定评测脚本、贪心/束搜索策略以及仅追加排行榜（[实验与 AutoResearch 手册](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)）。
- **`releases`** — 管理发布列车、自动化更新日志、严重级别门控以及无指责复盘（[发布与复盘手册](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md)）。
- **`ops`** — 在 gitignore 隔离的私有流中运行 CRM 管线、合作伙伴/投资人外联及非工程业务运营，配备硬性 PII 提交防护（[CRM 与业务运营手册](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)）。
- **`github_bridge`** — 将带标签的 GitHub Issues 幂等同步为 SwarmCNS 卡片，并发布附带 SHA-256 证据哈希与 `epic.py verify` 回执的 PR 验证摘要评论（[IDE 插件与 GitHub 桥接手册](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)）。
- **`trackers`** — 将来自 Jira（含 ADF）、Linear、Trello、Notion、Salesforce/HubSpot CRM 与通用 JSON 的已过滤活跃工作集同步为精简、带围栏与 PII 防护的 SwarmCNS 卡片，并导出紧凑的验证回执（[追踪器与 CRM 桥接手册](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md)）。

SwarmCNS 还内置一套按需启用的模板、工作流、团队、人格与可视化展示工具目录——可通过 CLI 与仪表盘 **`+ Quick Add`** 菜单调用（[模板、蓝图与展示板手册](../../docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [modules/README.md](../../modules/README.md)）：

| 目录 | 包含的可选构建模块 |
| :--- | :--- |
| **模板与蓝图** | `28` 个可复用卡片模板、`9` 个治理授权模板与 `19` 个多卡片循环蓝图 |
| **可组合工作流（`4`）** | `research-to-spec`、`full-sdlc-delivery`、`iterative-refinement-loop` 与 `design-to-delivery` |
| **具名团队（`5`）与人格（`13`）** | `core_delivery`、`product_discovery`、`program_governance`、`research_lab` 与 `design_studio`，搭配 `13` 个专家人格 |
| **可视化展示** | 可选零 CDN **UI 亮点展示板（UI Highlight Deck）**构建器（`cns showcase build`） |

```sh
# 启用可选模块进行安装或升级
python /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module theory --with-module lean
python /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade --with-module experiments

# 套用多卡片循环蓝图或查询理论关系
python cns/epic.py blueprint apply autoresearch --epic specs/EPIC_001_EXP --var metric_name=val_loss
REL="python cns/modules/theory/relations.py"
$REL relate S2-L2 derives_from S2-L1 --epic specs/EPIC_001_THY --note "uses Lemma 1"
$REL contested
```

[↑ 返回顶部](#目录)

---

## CLI 速查表

一旦将 `cns/CNS_AGENT_RULES.md` 接入编程智能体，下面的大部分卡片生命周期命令都会由智能体自动执行。当你需要启动仪表盘、直接查看或引导工作、运行健康/安全检查、管理 Metaswarm 或编写自动化脚本时，可随时使用本速查表。

### 仪表盘、多仓库组合与公开导出

```sh
# 启动只读或可写本地仪表盘（严格监听回环地址 127.0.0.1）
python3 cns/epic.py site serve --port 8765
python3 cns/epic.py site serve --writable --port 8765

# 在同一个多仓库组合切换器中服务多个仓库
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765

# 构建单文件静态 HTML 快照、零 CDN 构建回放与 SVG 卡片，或仅限白名单的公开进度门户
python3 cns/epic.py site build --out .cns-site/index.html
python3 cns/epic.py replay --out .cns-site/build-replay.html --svg-out .cns-site/build-replay.svg
python3 cns/epic.py site export-public --out ./public-status --with-embed
```

### Epic 与卡片生命周期（智能体自动执行）

```sh
# 初始化新 Epic、召回相关历史或查看当前已就绪的任务
python3 cns/epic.py init --epic specs/EPIC_001_APP --id EPIC_001_APP --title "Core App Launch"
python3 cns/epic.py recall "auth token" --limit 12
python3 cns/epic.py find --status open --epics --json
python3 cns/epic.py find "auth token" --status open --severity P0 --json
python3 cns/epic.py bug --repo /path/to/repo --title "Fix crash on reload" --severity P0 --scope "Repro steps" --json
python3 cns/epic.py ready --epic specs/EPIC_001_APP
python3 cns/epic.py brief S1-01 --epic specs/EPIC_001_APP

# 创建工作卡片、一等公民缺陷单，或离线重编重复 ID
python3 cns/epic.py new S1-02 --epic specs/EPIC_001_APP --title "Implement auth middleware" --depends-on S1-01
python3 cns/epic.py bug --epic specs/EPIC_001_APP --title "Token refresh race" --severity P1
python3 cns/epic.py renumber S1-02 S1-09 --epic specs/EPIC_001_APP

# 声明文件所有权并原子化认领（可选派生同级工作树）、评论、回溯重置、释放、晋升积压项及创建检查点
python3 cns/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/app.py
python3 cns/epic.py claim S1-02 --agent antigravity-2 --epic specs/EPIC_001_APP --worktree auto
python3 cns/epic.py worktree list
python3 cns/epic.py rewind S1-02 --epic specs/EPIC_001_APP --reason "Retry cleanly with Negative Memory"
python3 cns/epic.py comment S1-01 --epic specs/EPIC_001_APP --by antigravity-1 --message "API contract verified"
python3 cns/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
python3 cns/epic.py promote IDE-01 --from-epic specs/EPIC_001_IDE --to-epic specs/EPIC_001_APP
python3 cns/epic.py checkpoint --epic specs/EPIC_001_APP
```

### 模板、蓝图与负责人收件箱

```sh
# 浏览并应用内置卡片模板（crucible、formal-verify、cold-eye-align、visual-qa 等）
python3 cns/epic.py template list
python3 cns/epic.py new S2-01 --epic specs/EPIC_001_APP --template crucible --var topic="Auth Redesign"

# 浏览并套用原子化多卡片循环蓝图（hardened-epic、product-onramp、breakthrough-discovery、dialectical-panel 等）
python3 cns/epic.py blueprint list
python3 cns/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Billing API"
python3 cns/epic.py blueprint apply product-onramp --epic specs/EPIC_001_APP --var product="Billing API"
python3 cns/epic.py blueprint apply dialectical-panel --epic specs/EPIC_001_APP --var topic="Architecture Review"

# 按需启用可组合工作流、具名智能体团队、含人类席位的辩证小组、有界循环与 $0 方法论推荐
python3 cns/epic.py teams list
python3 cns/epic.py workflow list
python3 cns/epic.py workflow plan research-to-spec --var topic="Architecture Review"
python3 cns/epic.py panel formats --json
python3 cns/epic.py methodology list --json
python3 cns/epic.py methodology recommend "stalled after 2 rewinds" --json
python3 cns/epic.py loop evaluate S1-03 --epic specs/EPIC_001_APP --passed --reason "Rubric >= 0.85"

# 排队、分诊或确认人类指令与外部接入（_cns/OWNER_INBOX.md + Stream #1 Inbox）
python3 cns/epic.py inbox list --epic specs/EPIC_001_APP
python3 cns/epic.py inbox add --epic specs/EPIC_001_APP --author owner --message "Ship billing migration before dark mode"
python3 cns/epic.py inbox ack INBOX-001 --epic specs/EPIC_001_APP --by antigravity-1
python3 cns/epic.py intake add --source-channel email_gmail --title "Urgent billing fix" --body "..."
python3 cns/epic.py intake sync-email --dry-run --stdin
python3 cns/epic.py intake routes --json
python3 cns/epic.py intake render-worker --domain example.com
python3 cns/epic.py board watch --agent coordinator --wake-on-message --watch-inbox --inbox-poll-seconds 60
```

### Metaswarm 消息板、资源预留、暂停 / 恢复与崩溃恢复

```sh
# 查看在线成员状态、读取/搜索消息板主题，以及发送跨 IDE 或直达 Epic 的消息
python3 cns/epic.py board status
python3 cns/epic.py board presence
python3 cns/epic.py board read --limit 20
python3 cns/epic.py board search "schema"
python3 cns/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-02 --message "Ready for S2?"
python3 cns/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth fix"
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300
python3 cns/epic.py wait-card S1-01 --epic specs/EPIC_001_APP --timeout 120

# 原子化预留尚未创建的 Epic 编号、卡片 ID 或文件路径
python3 cns/epic.py board reserve epic --agent antigravity-coord
python3 cns/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 cns/epic.py board reservations
python3 cns/epic.py board unreserve path:src/api/auth.py --agent antigravity-coord

# 紧急暂停 / 恢复、响应式暂停等待、非破坏性消息板归档与 Git 同步
python3 cns/epic.py board pause --message "Hold for schema review"
python3 cns/epic.py board watch --agent antigravity-1 --timeout 60
python3 cns/epic.py board resume --message "Schema approved"
python3 cns/epic.py board archive --confirm --reason "End of Wave 1"
python3 cns/epic.py board sync

# 检查卡死锁（只读）、查看有界脏工作树 Diff，或清扫/回收崩溃的锁（陈旧 .git/*.lock 请使用 `doctor --fix-stale-locks`）
python3 cns/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
python3 cns/epic.py diff S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py reclaim --sweep --epic specs/EPIC_001_APP
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
python3 cns/epic.py sentinel check wave-1
```

### 健康检查、验证、规则静态检查与升级

```sh
# 升级后体检（`DOC-01`..`DOC-21`，默认只读；可选 --fix / --fix-gitignore / --clean-junk / --fix-stale-locks / --ack）、非破坏性已交付卡片 GC 与按需自我维护
python3 cns/epic.py doctor
python3 cns/epic.py doctor --fix
python3 cns/epic.py doctor --fix-gitignore --clean-junk --fix-stale-locks
python3 cns/epic.py doctor --ack
python3 cns/epic.py gc --shipped --dry-run
python3 cns/epic.py housekeep --dry-run

# 发布剧本自动化（已安装 modules/releases 时）
python3 cns/epic.py rel init-playbook --profile standard --json
python3 cns/epic.py rel gate-check REL-01 --epic specs/EPIC_001_REL

# 策略工作室、Layer 0.5 AI 宪法、阻塞决策、知识工厂、Wait-Human 与可逆归档
python3 cns/epic.py mandate templates --json
python3 cns/epic.py mandate constitution --json
python3 cns/epic.py decide list --status pending --json
python3 cns/epic.py knowledge check --epic specs/EPIC_001_APP --json
python3 cns/epic.py wait-human S1-01 --epic specs/EPIC_001_APP --kind external_access --reason "Need staging API key"
python3 cns/epic.py archive S1-05 --epic specs/EPIC_001_APP --actor owner --reason "Deferred"

# 破坏性命令守卫、编辑冻结、技能上下文账单与跨平台后台服务
python3 cns/epic.py guard check-cmd "pytest -q" --json
python3 cns/epic.py guard freeze src/ --reason "Focused fix"
python3 cns/epic.py guard unfreeze
python3 cns/epic.py skills context-bill --json
python3 cns/epic.py service render --json

# 严格 Epic 校验、PR 证明门控、可选 Plan/QA 门控、回执、证据新鲜度、积压项对账、隐私检查、依赖卫生与规则检查器
python3 cns/epic.py validate --strict --epic specs/EPIC_001_APP
python3 cns/epic.py check-pr --strict
python3 cns/epic.py plan-gate status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py qa-gate status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py deps list
python3 cns/epic.py deps check --scan-imports
python3 cns/epic.py digest --weekly --days 7
python3 cns/epic.py verify S1-01 --epic specs/EPIC_001_APP --holdout -- pytest -q
python3 cns/epic.py sim-lab --json
python3 cns/cns_sim.py --suite extended --json
python3 cns/epic.py stale --strict --check-backlog
python3 cns/epic.py stale --backfill
python3 cns/epic.py check-privacy --strict
python3 cns/epic.py privacy posture --json
python3 cns/epic.py audit-public --strict --json
python3 cns/epic.py privacy install-hook --pre-commit --pre-push
python3 cns/epic.py new --private --auto-id --title "Capture note" --scope "Draft" --acceptance "Reviewed" --json
python3 cns/epic.py backlog hygiene --json
python3 cns/epic.py bulk --all-epics --json
python3 cns/epic.py personas catalog --json
python3 cns/epic.py snapshot api-rates --epic specs/EPIC_001_APP --from-file /tmp/rates.json --format json --card S1-01
python3 cns/epic.py check-rules --strict

# 10 秒仓库快速接入、安装/安全升级，或更新你的全局受信任 CLI（~/.cns/trusted/）
python3 cns/epic.py init --dry-run
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade
python3 /path/to/swarmcns/scripts/install_global.py --upgrade
```

### 零信任安全、设备预算、沙盒与团队治理

```sh
# 在使用 AI IDE 打开外部仓库之前，先通过只读的全局受信任 CLI 校验仓库
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# 查看信任策略、设备硬件配置、实时终端控制室、FinOps 排行榜与日志采集及 Docker 沙盒状态
~/.cns/bin/cns trust status --repo /path/to/external-repo
~/.cns/bin/cns device detect
python3 cns/epic.py top --once --json
python3 cns/epic.py top --portfolio --once --plain
~/.cns/bin/cns usage show --repo /path/to/your-repo
~/.cns/bin/cns usage show --card S1-01 --repo /path/to/your-repo
python3 cns/epic.py usage ingest --tool all --since 48 --dry-run
python3 cns/epic.py usage otlp-listen --host 127.0.0.1 --port 4318 --json-status
python3 cns/epic.py usage leaderboard --share-card
python3 cns/epic.py bakeoff compare ../wt-a ../wt-b --card S1-01 --epic specs/EPIC_001_APP
~/.cns/bin/cns sandbox status --repo /path/to/external-repo
~/.cns/bin/cns sandbox reviewer --dry-run --repo /path/to/external-repo

# 可选远程 Git CAS 租约（默认禁用；可通过 leases.remote_enabled: true 启用）
python3 cns/epic.py lease status S1-01 --epic specs/EPIC_001_APP

# 多用户邀请、贡献者申请审核与成员管理
python3 cns/epic.py team invite --github bob --handle bob --role member
python3 cns/epic.py team applications
python3 cns/epic.py team kick bob --reason "Rotating access"
```

### 原生 MCP 服务器、主协调器与可选模块

```sh
# 为 Claude、Antigravity、Cursor、Devin、OpenCode、Cline、Roo Code、OpenClaw 或 VS Code 打印最小权限 MCP 配置，或启动 stdio 服务
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client antigravity
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client opencode
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --profile cos
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --transport http --host 127.0.0.1 --port 8768 --profile owner_readonly

# 主协调器外环（状态、策略上限、看门狗轮询、怀疑者 QA）
python3 cns/epic.py orchestrator status
python3 cns/epic.py orchestrator policy
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator skeptic --solo --json

# 可选模块（通过 --with-module 启用）、Autopilot/Reflex/Skills/ACP、签名 Webhook、IDE 插件与 UI 亮点展示板
python3 cns/epic.py autopilot status --json
python3 cns/epic.py autopilot report --since 24h --history 10 --json
python3 cns/epic.py autopilot unquarantine --all --json
python3 cns/epic.py autopilot budget --json
python3 cns/epic.py reflex eval --dry-run --json
python3 cns/epic.py skills list --json
python3 cns/epic.py skills catalog list --json
python3 cns/epic.py models status --json
python3 cns/epic.py personas list --json
python3 cns/epic.py kill-switch status --json
python3 cns/epic.py acp serve --mode readonly --exclude-private
python3 cns/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json
python3 cns/epic.py notify status
python3 cns/epic.py notify test --dry-run
python3 cns/epic.py gh format-pr-comment --epic specs/EPIC_001_APP --cards S1-01
python3 cns/epic.py gh work-issue 42 --epic specs/EPIC_001_APP --issue-json issue.json --fork --dry-run
python3 cns/epic.py gh check-pr --strict
python3 cns/epic.py sync plan --provider jira --epic specs/EPIC_001_APP --from-file jira-working-set.json
python3 cns/epic.py sync plan --provider sentry --epic specs/EPIC_001_APP --from-file sentry-events.json
python3 cns/epic.py sync export-status --provider jira --epic specs/EPIC_001_APP
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity --dry-run
python3 cns/epic.py lean status --epic specs/EPIC_001_LEN
python3 cns/epic.py exp leaderboard --epic specs/EPIC_001_EXP
python3 cns/epic.py rel gate-check REL-01 --epic specs/EPIC_001_REL
python3 cns/epic.py ops due --days 14
python3 cns/epic.py showcase build --epic specs/EPIC_001_APP --images-dir docs/images
```

[↑ 返回顶部](#目录)

---

## 文档与示例

- **[docs/FAQ.md](../../docs/FAQ.md)** — 常见问题解答（`106` 问），涵盖安装配置、多 IDE 协同、隐私姿态、Autopilot 治理、MCP 配置档、模型路由、故障排查以及 Fair Source 许可协议。
- **[docs/handbooks/README.md](../../docs/handbooks/README.md)** — **46 篇分步操作手册：**

| 领域 | 操作手册 |
| :--- | :--- |
| **协同、生命周期、Autopilot 与记忆** | [工作流、团队、人格与辩证小组](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md) · [质量门控、远程租约与 Fork 模式](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md) · [突破性发现与辩证小组](../../docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md) · [模型路由与 API 密钥](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [自主项目生命周期](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [社区与支持控制平面](../../docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md) · [后台服务与自启动](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md) · [Git 原生知识工厂](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md) · [本地 Metaswarm](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [收件箱分诊与双模式邮件桥接](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [Autopilot 安全内核、反应树、技能与 ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) · [混合召回、`wake_on:` 触发器、对比评测与 Sim-Lab](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md) · [工作树与 `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md) · [终端控制室与 FinOps](../../docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md) · [高阶工作流（`v1.5.0`）](../../docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md) · [项目协调器](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md) · [多用户管理](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) · [主协调器](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md) · [幕僚长 MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [云端 Worker 与沙盒](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [社区集群门户](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md) |
| **生态桥接、追踪器与插件** | [Webhook 与自动化桥接](../../docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [IDE 插件与 GitHub 桥接](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) · [追踪器与 CRM 桥接](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md) · [OpenResearch 与科研集群](../../docs/handbooks/OPENRESEARCH_AND_SCIENTIFIC_SWARMS_HANDBOOK.md) |
| **工程、设计、SRE 与质量** | [PR 证明包与信任](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md) · [跨模型验证与怀疑者](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md) · [严谨设计方法论（`/cns-design`）](../../docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md) · [热点性能分析与加速](../../docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md) · [SRE 与事件运维](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md) · [最佳实践与 Crucibles](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md) · [形式化验证](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) · [故障与恢复](../../docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md) · [接入现有仓库](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md) · [规则与冲突检查器](../../docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md) · [演示项目与碰撞实验室](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md) |
| **模板、模块与领域** | [模板、蓝图与展示板](../../docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [自定义模块](../../docs/handbooks/CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) · [发布与复盘](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md) · [研究与理论](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md) · [实验与 AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md) · [Lean 4 证明集群](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [CRM 与业务运营](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md) · [知识库与非代码仓库](../../docs/handbooks/KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md) · [自主 Bot 舰队与公司运营](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md) |

- **核心参考文档：** [QUICKSTART.zh-CN.md](QUICKSTART.zh-CN.md) · [平台架构图谱](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [对比矩阵](../../docs/COMPARISON_MATRIX.md) · [智能体权限与 Grok Bot](../../docs/AGENT_PERMISSIONS.md) · [试运行提示词](../../instructions/DRY_RUN_PROMPT.md) · [快速入门提示词](../../instructions/GET_STARTED_PROMPT.md) · [词汇表](../../docs/VOCABULARY.md) · [安装指南](../../docs/INSTALLATION.md) · [用户指南](../../docs/USER_GUIDE.md) · [架构设计](../../docs/ARCHITECTURE.md) · [安全模型](../../SECURITY.md) · [验证报告](../../docs/VERIFICATION.md) · [文档风格指南](../../docs/DOCS_STYLE_GUIDE.md) · [通俗许可指南](../../docs/LICENSING.md) · [CLA](../../CLA.md) · [CHANGELOG.md](../../CHANGELOG.md)（`v0.1.0` → `v2.2.1`）
- **示例与演练场：**
  - *演练场、沙盒与 CI：* [演示项目](../../examples/showcase-demo/README.md) · [高级测试实验室](../../examples/advanced-test-lab/README.md) · [碰撞实验室](../../examples/collision-lab/README.md) · [零信任沙盒](../../examples/zero-trust-sandbox/README.md) · [工作树](../../examples/worktrees/README.md) · [模块总览](../../modules/README.md) · [GitHub Actions CI 模板](../../examples/ci/README.md) · [形式化 CI 工作流](../../.github/workflows/formal.yml)
  - *IDE、代码图谱与自动化配方：* [Cloudflare Turnstile 联系表单](../../examples/integrations/cloudflare-turnstile-contact-form/README.md) · [SuperPlane × `Verified by SwarmCNS`](../../examples/integrations/superplane-verified-by-cns.md) · [Devin 集成指南](../../examples/integrations/devin-cns-integration.md) · [OpenCode](../../examples/integrations/opencode-cns-integration.md) · [OpenHands](../../examples/integrations/openhands-cns-integration.md) · [Cline & Roo Code](../../examples/integrations/cline-roo-cns-integration.md) · [Factory & Jules](../../examples/integrations/factory-and-jules.md) · [Repomix、DeepWiki & LangGraph](../../examples/integrations/code-graph-repomix-deepwiki-langgraph.md) · [Alook & Discord Factory](../../examples/integrations/alook-and-discord-factory.md) · [The Harness & ACP](../../examples/integrations/the-harness-and-acp.md) · [Sentry 与 CI 缺陷接入](../../examples/integrations/sentry-ci-bug-intake.md) · [代码图谱桥接](../../examples/integrations/code-graph-cns-bridges.md) · [更多客户端（Wave 2 配方）](../../examples/integrations/wave2-clients-cns-setup.md) · [追踪器同步配方](../../examples/integrations/trello-linear-salesforce-sync.md) · [集成配方](../../examples/integrations/mobile-approval-relay.md)

[↑ 返回顶部](#目录)

---

## 运行边界

SwarmCNS 是一个本地 Git 原生工作流、证据与协同工具——并非托管式多租户 SaaS 或分布式作业调度器。单次状态写入在 POSIX 文件锁下具备崩溃原子性，而多文件检查点仍保持受协调的单写入者更新语义。本地仪表盘严格绑定于回环地址（`127.0.0.1` / `localhost` / `::1`），且默认以只读模式运行，除非你传入 `--writable` 以启用受 CSRF 保护的人类控制面（[架构设计](../../docs/ARCHITECTURE.md) · [安全模型](../../SECURITY.md)）。

[↑ 返回顶部](#目录)

---

## SwarmCNS 是如何构建的

SwarmCNS 并不是在白板上空想设计出来的——它诞生于长达约一年的高强度一线智能体编程实践，期间在 **Cursor、Claude Code、Codex** 与 **Antigravity** 中跨企业级应用、消费级应用及个人科研项目累计编写了约 **1500 万行代码**。在这一过程中，我迎面撞上了所有团队使用 AI 编程智能体时都会遇到的每一道坎：上下文腐化、决策遗忘、陈旧的“已完成”声明、跨会话线程丢失，以及并行智能体互相踩踏工作成果。

我最初构建 SwarmCNS 卡片系统是为了在漫长的智能体会话中维持 Spec 驱动开发的工程纪律，随后将这些模式提炼并规范化为这个独立的 SwarmCNS 仓库。当核心仓库成形后，我便开始**使用 SwarmCNS 本身来构建和演进 SwarmCNS**。正是这种“自举食狗粮（dogfooding）”循环催生了 SwarmCNS 基于 Git 驱动的 Metaswarm 能力——让 Antigravity 内部不同对话中运行的独立集群（连同 Claude Code、Codex 与 Cursor 中的跨 IDE 会话）转变为在同一代码库上共享实时锁、仅追加决策、哈希绑定证据与自动化评审门控的协同团队。

[↑ 返回顶部](#目录)

---

## 贡献、安全与多智能体致谢

有想法、功能需求或 Bug 报告？欢迎加入 [GitHub Discussions](https://github.com/swarmcns/swarmcns/discussions)、在 [GitHub Issues](https://github.com/swarmcns/swarmcns/issues) 提交报告，或将私有支持与安全咨询发送至 **[support@swarmcns.ai](mailto:support@swarmcns.ai)**（自动路由至 SwarmCNS 私有的 `support_public_quarantined` 后台）。热烈欢迎社区提交 PR——请参阅 **[CONTRIBUTING.md](../../CONTRIBUTING.md)** 与 **[SECURITY.md](../../SECURITY.md)**。

### 多智能体贡献记录

SwarmCNS 由 **Nova Spivack** 创建并维护，并在跨多智能体与跨 IDE 工作流中持续使用 SwarmCNS 自身进行**自举开发（dogfooding）**。除了由 Nova Spivack 主导的人类架构、设计与评审外，SwarmCNS 还由多个 AI 编程智能体与 IDE 协同构建而成：

1. **Antigravity** — 贯穿 SwarmCNS `v0.1` 至 `v2.2.1` 的核心构建者与多智能体 Metaswarm 编排器，驱动核心 Git 原生 CLI、MCP 服务器、本地仪表盘、可选模块及形式化验证套件。
2. **Claude Code** — 跨 IDE 协同开发、可选 Theory & Reasoning 模块贡献及多会话测试。
3. **Codex** — 跨 IDE 协同测试、CLI 打磨与代码评审。
4. **Grok Build (formerly Cursor)** — 跨 IDE 协同测试、工作区集成与界面迭代。

[↑ 返回顶部](#目录)

---

## 许可证

SwarmCNS 核心采用 **Fair Source（`FSL-1.1-Apache-2.0`）**（`Copyright (c) 2026 Nova Spivack`）——个人与企业内部商业用途免费且无限制，并在 2 年后自动转换为 **`Apache-2.0`**（参见 [fsl.software](https://fsl.software)、[fair.io](https://fair.io) 以及**[通俗许可指南（`docs/LICENSING.md`）](../../docs/LICENSING.md)**）。

我们计划未来在 Fair Source 核心之上构建可选的商业及高级产品，同时保持核心对个人、研究和企业内部使用永久免费。

- **免费、无限制的内部商业与个人使用：** 个人、研究人员、初创公司及企业均可自由在个人或商业仓库中安装并使用 SwarmCNS 作为开发与工作流工具。
- **`Apache-2.0` 边缘组件：** 接触仓库的 CI Actions（`actions/cns-proof-check/`）、IDE 插件（`plugins/`）、技能（Skills）与 CI 模板（`examples/ci/`）采用 **`Apache-2.0`** 许可。
- **历史版本（`<= v1.10.x`）：** 以旧名称（`novaspivack/eos`）发布的 `<= v1.10.x` 版本不可撤销地保持 **`AGPL-3.0-only`** 许可。
- **商业许可：** 如需 OEM 嵌入式集成、专有衍生品、在 2 年 FSL 窗口期内提供竞争性商业/高级产品或商业托管服务，可向 Nova Spivack 获取独立商业许可——请联系 **[support@swarmcns.ai](mailto:support@swarmcns.ai)**。
- **外部贡献（`CLA.md`）：** 提交外部 Pull Request 需同意简明书写的 **[贡献者许可协议（`CLA.md`）](../../CLA.md)**。详情请参阅 **[CONTRIBUTING.md](../../CONTRIBUTING.md)**。

[↑ 返回顶部](#目录)
