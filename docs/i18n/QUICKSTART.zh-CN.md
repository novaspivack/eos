<!-- cns-i18n-source: QUICKSTART.md -->
<!-- cns-i18n-source-sha256: 40841380aa1fdc360a3f1b18f8272b27ee4391c794f9f9356a1aeab866fedc54 -->
# SwarmCNS™ 快速开始（2 分钟上手 — `v2.5.1`）

> [!TIP]
> **🌐 入口语言（8 种）：** 🇺🇸 [English](../../QUICKSTART.md) · 🇨🇳 **简体中文** · 🇯🇵 [日本語](QUICKSTART.ja.md) · 🇰🇷 [한국어](QUICKSTART.ko.md) · 🇪🇸 [Español](QUICKSTART.es.md) · 🇧🇷 [Português](QUICKSTART.pt-BR.md) · 🇩🇪 [Deutsch](QUICKSTART.de.md) · 🇫🇷 [Français](QUICKSTART.fr.md)
>
> *这 8 个页面是用于快速上手的多语言入口——交互式 **SwarmCNS 仪表盘界面**本身通过**设置 → 语言（Settings → Language）**支持 **14 种语言**（含阿拉伯语与希伯来语 RTL）。*

> **SwarmCNS（CNS）是 AI 智能体集群的中枢神经系统 —— 就像面向智能体的 CMS。**
> **在任意 IDE 或对话中说一句 *“card this in your CNS”*，或运行 `cns` / `scns` / `swarmcns`（`cns ui` 启动实时仪表盘）。**

**在两分钟内为你在用的 AI 编程智能体全面赋能——零云服务器、零数据库、无需强制 API 密钥。** 你的编程模型与 IDE 是**大脑**；**SwarmCNS（CNS）**（`pip install swarmcns`，CLI：`cns` / `scns` / `swarmcns`）则在你的仓库内部通过纯 Git 文件将它们连接起来，为跨对话、跨 IDE、跨机器的孤立智能体赋予共享记忆、`$0` 本地反射机制、防碰撞协同以及安全稳态。**默认采用轻量核心——从 `cns init --profile light` 或 `full` 起步，仅在需要时按需开启跨模型验证（`Writer != Auditor`）、专家人格（Personas）、团队、可组合工作流、辩证小组（Panels）、门控与模型路由。** 本指南同时适用于先体验内置演示项目的首次评估者，以及准备配置 SwarmCNS 任意工作流的工程师（`v2.5.1` 发布说明见 [CHANGELOG.md](../../CHANGELOG.md#251--2026-12-17)）。

> **前置条件：** 你的项目必须是一个运行在 macOS 或 Linux 上、配备 **Python 3.10+** 与 `PyYAML` 的 **Git 仓库**（`git init`）。
>
> **获取更新（自愿、零遥测）：** [登记您的安装并加入邮件列表](https://updates.swarmcns.ai)（或订阅[公告 Atom 订阅源](https://updates.swarmcns.ai/feed.atom)）。您也可以随时在控制台的 **设置 → 常规** 中登记。

## 目录

1. [方案 A：使用你的编程智能体自动配置（推荐）](#1-方案-a使用你的编程智能体自动配置推荐)
2. [方案 B：手动安装与配置选项](#2-方案-b手动安装与配置选项)
3. [第 1 天核心工作流](#3-第-1-天核心工作流)
4. [试用内置演示项目与安全升级](#4-试用内置演示项目与安全升级)
5. [快速上手指南（全部 8 大核心工作流）](#5-快速上手指南全部-8-大核心工作流)
6. [CLI 速查表](#6-cli-速查表)

---

## 1. 方案 A：使用你的编程智能体自动配置（推荐）

按你的需求选择合适的方式——从在独立仓库副本上进行 **100% 可逆的试运行（Dry Run）**，到在**新仓库**或**现有仓库**中完成完整安装。在你的 Git 仓库中打开**任意** AI 编程智能体（**Antigravity、Claude Code、Codex、Grok Build（原 Cursor）、Windsurf 或 Gemini CLI**），粘贴下面任意一行提示词即可：

### 在你自己的仓库上进行零风险试运行 *(100% 可逆)*

将你的仓库克隆到独立的同级目录（`../<repo>-eos-trial`），在该试运行副本中接入完整的 `cns/` 运行时与仓库本地智能体规则，并在*你的*真实代码库上启动实时仪表盘——**绝不会修改你的原始仓库、`main` 分支或全局 IDE 配置**（完整操作手册：**[instructions/DRY_RUN_PROMPT.md](../../instructions/DRY_RUN_PROMPT.md)**）：

```markdown
Do a zero-risk, reversible SwarmCNS dry run on this repo by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/DRY_RUN_PROMPT.md (or `instructions/DRY_RUN_PROMPT.md` in my local SwarmCNS checkout).
```

体验结束后，你可以一步将试运行环境升级写入真实仓库，也可以直接删除 `../<repo>-eos-trial` 不留任何痕迹。

### 安装到你的仓库中 *(新仓库、现有仓库或升级)*

读取 **[instructions/GET_STARTED_PROMPT.md](../../instructions/GET_STARTED_PROMPT.md)**，在修改任何文件之前先审计规则冲突（`check-rules` / `doctor`），就定制化配置方案征求你的批准，使用可逆的 `<!-- cns:start --> ... <!-- cns:end -->` 标记包裹追加的规则（实现干净的单次提交安装），验证全部状态，提醒你启动或重启仪表盘服务器，并最终呈现一个包含 5 个选项的交互式下一步菜单：

```markdown
Set up this repo to use SwarmCNS by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/GET_STARTED_PROMPT.md (or `instructions/GET_STARTED_PROMPT.md` in my local SwarmCNS checkout).
```

[↑ 返回顶部](#目录)

---

## 2. 方案 B：手动安装与配置选项

每次安装都会复制**完整的 SwarmCNS 运行时**（`cns/`）、智能体规则（`CNS_AGENT_RULES.md`、`EPIC_DEVELOPMENT_DISCIPLINE.md`）、模板、蓝图以及仪表盘静态资源，绝不会覆盖你现有的 `AGENTS.md`，也不会复制 SwarmCNS 自身的 `specs/` 或 `examples/`：

| 安装命令 | 安装内容 | 适用场景 |
| :--- | :--- | :--- |
| 标准安装（`--destination <repo>`） | 完整 SwarmCNS 运行时、规则、模板、蓝图与仪表盘（不含示例卡片） | 已有仓库或准备搭建真实 Epic 的团队 |
| 10 秒 `cns init`（`uvx swarmcns init [--profile light\|full]`） | 安全的只读仓库 X-Ray（可选开启 `--scan-todos`、多语言性能分析器提示）、`--profile light`（最小核心；可逆 `cns upgrade-profile`）或 `--profile full`、跨 13 种原生客户端（含 Gemini CLI）的可逆 `<!-- cns:start -->` 标记、后台服务严格的 `[y/N]` 确认授权、`--trial`、`--uninstall` | 通过 PyPI / `uvx` 最快实现零配置上手 |
| 入门安装（`--with-starter`） | 完整 SwarmCNS 运行时 + 包含 4 张卡片的新手示例 Epic（`specs/EPIC_000_CNS`）与起始 `specs/CNS_HOME.md` | 首次探索或全新的沙盒仓库 |
| 领域模块（`--with-module <name>`） | 可重复指定的可选模块：`autopilot`、`experiments`、`github_bridge`、`lean`、`ops`、`releases`、`theory`、`trackers` | 专项 Autopilot 派发、科研实验、GitHub Issues/PR 同步、Jira/Linear/Trello/Notion/CRM/Sentry/CI 工作集、形式化证明、发布或运维工作流 |
| 全局受信任 CLI（`scripts/install_global.py`） | 只读的 `~/.cns/trusted/` + `~/.cns/bin/cns` 启动器 | 多仓库组合（Portfolio）模式与外部仓库的零信任校验 |
| PyPI CLI 安装包（`pip install swarmcns`） | PATH 上的独立 `cns` 与 `cns-mcp`（默认采用紧凑型 `core` 20 工具配置文件；可传入 `--profile cos` 或 `full`）命令，配备零信任导入隔离 | 即用型 CLI、MCP 服务器（`uvx` / `cns-mcp`）、`$0` `cns sim-lab` 以及 Hermes / MCP Registry 客户端 |
| IDE 插件包（`scripts/install_plugin.py`） | Antigravity 插件（`~/.gemini/config/plugins/cns/`）或 Claude/Cursor/Codex/OpenCode/Cline/Roo/Zed/Goose/Amp 配置片段（`--target all --upgrade` 更新已安装的 IDE） | 一键配置 MCP（`cos` `83` 个工具 / `core` `20` 个工具）、`17` 条原生 `/cns*` 斜杠命令（新增 `/cns-autopilot`、`/cns-panel`、`/cns-flow`、`/cns-govern`）+ `18` 个按需技能与精简指引规则 |

```sh
# 通过 uvx 10 秒快速接入（先使用 --dry-run 预览只读 X-Ray 分析；--profile light 启用最小核心）
uvx swarmcns init --dry-run
uvx swarmcns init --profile light

# 稍后将轻量档案升级为完整版（默认试运行；--apply 会先保存 0o600 备份）
cns upgrade-profile full --apply

# 标准安装 —— 完整 SwarmCNS 运行时，不含示例 Epic（推荐用于现有仓库）
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo

# 入门安装 —— 完整 SwarmCNS 运行时 + 4 张卡片的新手示例 Epic（specs/EPIC_000_CNS）
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# 可选领域模块（可重复传入多个）
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module experiments --with-module releases

# 可选的全局受信任 CLI（~/.cns/bin/cns），用于多仓库组合模式与外部仓库校验
python3 /path/to/swarmcns/scripts/install_global.py
```

将 SwarmCNS 本地生成的目录和锁文件添加到你仓库的 `.gitignore` 中（或运行 `python3 cns/epic.py doctor --fix-gitignore`），以免临时消息板状态污染提交记录：

```gitignore
.cns-site/
.cns-chat/
.cns-board/
.cns-local/
**/.cns.lock
cns/cns_local_streams.yaml
```

接下来，按照 `cns/CNS_AGENT_RULES.md` 中的 **第 1 节（本地化检查清单）** 将 `AGENTS.cns.example.md` 合并到你所用工具的指令文件（`AGENTS.md`、`CLAUDE.md` 或 `.cursor/rules/cns.mdc`）中，然后运行 `python3 cns/epic.py check-rules --strict` 验证无任何规则冲突。可通过[智能体权限指南](../../docs/AGENT_PERMISSIONS.md)配置顺畅的终端允许/拒绝预设（以及可选的本地 Grok Bot 访问），完整配置说明请参阅[安装指南](../../docs/INSTALLATION.md)。

[↑ 返回顶部](#目录)

---

## 3. 第 1 天核心工作流

一旦将 `CNS_AGENT_RULES.md` 接入你的工具，你无需手动输入底层的 `claim`、`comment` 或 `release` 命令——你的编程智能体会自动执行它们。人类开发者在第 1 天的实际循环只需四步：

1. **安装 SwarmCNS 并接入智能体规则：** 使用上方的**方案 A（1 条提示词）**，或运行第 2 节中的手动安装程序、添加 `.gitignore` 规则行、将你工具的指令文件（`AGENTS.md`、`CLAUDE.md` 或 `.cursor/rules/cns.mdc`）指向 `cns/CNS_AGENT_RULES.md`，并按需通过[智能体权限指南](../../docs/AGENT_PERMISSIONS.md)配置终端白名单。*（重叠路径锁：同一工作树内重叠的 `owns_paths` **默认硬拒绝**；跨独立 `git worktree` 时会在 CLI `stderr`/`--json` 和 MCP `cns_claim` JSON 中发出提醒告警——在 `cns/cns_repo_config.yaml` 中设置 `strict_path_locks: true` 或传入 `--strict-paths` 即可在跨独立 worktree 时同样硬拒绝重叠。）*
2. **接入现有仓库——或与智能体一起规划新项目：**
   - **现有仓库：** 将 [instructions/ADOPT_EXISTING_REPO_PROMPT.md](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md) 粘贴给你的编程智能体，使其读取现有的 PRD、路线图和代码库，并在不重命名现有文档的前提下将当前活跃工作整理进 SwarmCNS Epic（[接入现有仓库手册](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)）。
   - **新项目：** 描述你要构建的内容，让编程智能体撰写首个 Epic、规范文档（Spec）和工作卡片——在设计涉及高风险或关键架构时，调用 **Crucible**（并行专家架构/安全评审）或 SwarmCNS 内置的 `hardened-epic` 蓝图（[最佳实践与 Crucibles 手册](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)）。
3. **打开实时仪表盘：** 启动本地可写仪表盘（或在运行 `scripts/install_global.py` 后通过 `~/.cns/bin/cns` 启动多仓库组合模式），审阅规划、拖拽调整看板队列优先级、在**设置**中切换 **14 种语言（含阿拉伯语与希伯来语完整 RTL 支持）**、使用 **`↗ Pop Out`** 将任意标签页弹出到多显示器独立窗口，并审批待定决策：

```sh
# 单仓库仪表盘（仅监听本地回环地址 127.0.0.1）
python3 cns/epic.py site serve --writable --port 8765

# 多仓库组合仪表盘（需先运行 scripts/install_global.py）
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765
```

4. **启动编程智能体或并行多智能体：** 指示你的编程智能体——或启动并行多智能体任务（例如 Claude Code / Codex / Cursor 子智能体、Antigravity `/swarm` 或跨 IDE Metaswarm）——从 `specs/CNS_HOME.md` 中领取就绪任务。你的智能体会在后台自动认领卡片、声明文件作用域、发布消息板动态、为证据生成哈希并执行严格校验——你还可以随时使用 `cns recall` 检索过往经验，或用 `$0` 的 `cns sim-lab` 对引擎进行冒烟测试。

想查看智能体在底层执行的确切 CLI 命令，或直接调用高阶控制功能？请跳转到下方的 **[6. CLI 速查表](#6-cli-速查表)**，或阅读[用户指南](../../docs/USER_GUIDE.md)与 [SwarmCNS 词汇表](../../docs/VOCABULARY.md)。

[↑ 返回顶部](#目录)

---

## 4. 试用内置演示项目与安全升级

在修改你自己的仓库之前，你可以直接在 SwarmCNS 检出目录中运行测试套件，并探索包含 16 个 Epic 的合成**演示项目（Demo Project）**。本地仪表盘严格绑定于回环地址（`127.0.0.1`），且默认保持只读状态：

```sh
# 1. 创建虚拟环境并运行离线测试套件
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q

# 2. 验证演示项目（Demo Project）证据新鲜度并启动只读仪表盘
python3 framework/epic.py stale --strict --repo examples/showcase-demo
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766

# 可选：启用可写的人类控制面（Human Control Plane）启动
python3 framework/epic.py site serve --writable --repo examples/showcase-demo --port 8766
```

添加 `--writable` 参数可解锁看板拖拽排序、通用卡片操作以及已认领卡片不可变锁（`HTTP 409`）。如需逐步界面导览及 30 秒多 IDE 碰撞实验室教程，请参阅[演示项目与碰撞实验室手册](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)。

在静默窗口期（即没有任何智能体正在修改 `_cns/` 时）升级现有安装，请拉取最新的 SwarmCNS 并运行快速的单命令升级程序：

```sh
# 1. 拉取最新的 SwarmCNS 版本（若通过 PyPI 安装，则运行 `pip install -U swarmcns`）
git -C /path/to/swarmcns pull

# 2. 升级框架代码、静态资源、规则、快速体检与仓库范围的 7 天 FinOps 遥测数据
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade

# 3. 刷新全局受信任 CLI 与已安装的 IDE 插件
python3 /path/to/swarmcns/scripts/install_global.py --upgrade --upgrade-plugins

# 4. 重启本地仪表盘以加载升级后的界面与一键“导入 IDE 成本”按钮
cd /path/to/your-repo && python3 cns/epic.py site serve --writable
```

升级程序会比对 `cns/CNS_MANIFEST.json` 与本地修改及活跃的 `in_progress` 认领状态（除非显式传入 `--force`，否则会阻止不安全的覆盖），运行快速的 `--no-epics` **升级后体检（Post-Upgrade Doctor）**，并自动刷新仓库范围的 FinOps 使用遥测数据（传入 `--no-ingest` 可跳过；随时运行 `python3 cns/epic.py doctor` 可进行逐个 Epic 的完整校验）。

| `--upgrade` 会更新的内容 | `--upgrade` 严格保留的内容 |
| :--- | :--- |
| 框架运行时（`cns/*.py`）与模板 | `cns/cns_repo_config.yaml` 与 `cns/cns_local_streams.yaml` |
| 仪表盘静态资源（`cns/site_assets/`） | `cns/ENV_PREFIX` 与自定义 `cns/footers/` |
| `cns/CNS_AGENT_RULES.md` 与 `cns/EPIC_DEVELOPMENT_DISCIPLINE.md` | 现有的 `AGENTS.md`、`CLAUDE.md` 以及全部 `_cns/` 卡片和决策 |

[↑ 返回顶部](#目录)

---

## 5. 快速上手指南（全部 8 大核心工作流）

选择最契合你当前工作方式的复制即用指南。每种工作流均基于 Git 版本控制的 Markdown 与 YAML 离线运行，仅依赖 Python 3.10+ 标准库和 `PyYAML`。

### 选择你的自主等级（Levels 0–5）

| 等级 | 模式 | 主要命令 / 入口 | 安全护栏 |
| :--- | :--- | :--- | :--- |
| **0** | **单人 Git 记忆** | `cns new` -> `claim` -> `verify` -> `release` (`/cns-card`) | 零仪式感、POSIX `flock`、SHA-256 验证凭证 |
| **1** | **引导式下一卡循环** | `/cns-next` | 前置依赖检查、`owns_paths` 冲突锁、严格 `verify` |
| **2** | **集群、团队、辩证小组与工作流** | `/swarm` + `/cns-flow`、`/cns-panel`、`cns teams enable` | 互斥 `owns_paths` 锁、`can_edit_code: false` 人格、`awaiting: human` 护盾 |
| **3** | **Autopilot 金丝雀** | `/cns-autopilot dry-run <epic>` -> `/cns-autopilot start <epic> --once` | 隔离 Git 工作树、金丝雀第 1 波次锁、`basic` 配置、`<= 5s` 急停开关 |
| **4** | **有界多波次 Autopilot** | `/cns-autopilot start <epic> --profile engineer --max-waves 2 --budget-cap-usd 5` | Green/Amber/Orange/Red 预算上限、单调 `3A` 自愈、跨模型 `@verifier` |
| **5** | **反应树持续 Autopilot** | `cns reflex eval` + `cns service install` + `/cns-govern` | Layer `0.5` 宪法、三选一策略工作室、`DEC-*` 阻塞决策、因果回滚 |

### 指南 1 — 单人编程（1 个仓库，零仪式感）

单人模式零安全繁文缛节、零邀请流程、零容器开销，同时依然强制执行 POSIX `flock` 文件锁、仅追加决策日志以及绑定哈希的证据新鲜度校验。

```sh
# 1. 一次性安装 SwarmCNS 与入门示例 Epic
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# 2. 启动本地可写仪表盘（仅限回环地址 127.0.0.1）
python3 cns/epic.py site serve --writable --port 8765

# 3. 选取下一张就绪卡片、认领、完成后释放、创建检查点并校验新鲜度
python3 cns/epic.py ready --epic specs/EPIC_000_CNS
python3 cns/epic.py claim S1-01 --agent solo --epic specs/EPIC_000_CNS
python3 cns/epic.py release S1-01 --agent solo --status done --note "Tests green" --epic specs/EPIC_000_CNS
python3 cns/epic.py checkpoint --epic specs/EPIC_000_CNS
python3 cns/epic.py stale --strict
```

### 指南 2 — 本地多 IDE 集群 / Metaswarm（同一台机器，无需邀请）

在同一台机器上针对同一仓库同时运行 Antigravity `/swarm`、Claude Code、Codex 与 Grok Build（Cursor），无需邀请流程。协调者在派发隔离的 Worker 分支或工作树（worktree）*之前*，先在主检出目录运行 `epic.py claim`，以便实时锁与仪表盘地铁图（Subway Map）同步更新；可选的交互式项目协调器（`--role program-lead`）还能按 Epic 直接引导运行中的集群，并支持零 Token 消耗的响应式唤醒（[本地 Metaswarm 手册](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [项目协调器手册](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md)）。

```sh
# 1. 原子化预留尚未创建的路径，并在派发 Worker 前认领卡片
python3 cns/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 cns/epic.py claim S1-01 --agent antigravity-coord --epic specs/EPIC_001_APP --owns-paths src/api/auth.py --branch feat/s1-01
python3 cns/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/ui/login.tsx --branch feat/s1-02

# 2. 跨 IDE/会话协同、直接向运行中的 Epic 发送指令、响应式监听或设置哨兵信号
python3 cns/epic.py board post --from antigravity-coord --to @claude-code-1 --kind question --card S1-01 --message "Freeze auth schema?"
python3 cns/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth schema freeze"
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300
python3 cns/epic.py check-rules --strict
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
```

### 指南 3 — 分布式 / 社区团队集群 + 可嵌入进度门户

单人仓库与团队负责人（`team.leader`）保持零阻力体验。当加入外部 `multi_user` Metaswarm 或接纳外部社区贡献者时，SwarmCNS 会通过仓库外的只读 CLI（`~/.cns/bin/cns`）校验仓库完整性、强制容器沙盒隔离、限制每日花费上限，并导出仅包含白名单数据的公开状态微件（[安全模型](../../SECURITY.md) · [社区集群门户手册](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)）。

```sh
# 1. 从官方 swarmcns/swarmcns 安装一次全局受信任 CLI（~/.cns/bin/cns）
python3 /path/to/swarmcns/scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. 在任何 AI IDE 中打开外部检出目录之前，先严格校验该仓库
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# 3. 通过负责人邀请加入（自动启用 require_sandbox: true 与保守配额）并在沙盒中工作
~/.cns/bin/cns team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.cns/bin/cns sandbox init-devcontainer --repo /path/to/external-repo
~/.cns/bin/cns sandbox shell --repo /path/to/external-repo
~/.cns/bin/cns usage show --repo /path/to/external-repo

# 4. 社区贡献者申请（可选开启）以及仅限白名单、零 PII 的嵌入门户导出
python3 cns/epic.py team apply --request-challenge --github octocat --ssh-pub ~/.ssh/id_ed25519.pub
python3 cns/epic.py team apply --github octocat --ssh-pub ~/.ssh/id_ed25519.pub --challenge CHG-1 --sig challenge.sig --statement "Proof worker"
python3 cns/epic.py team applications --status pending
python3 cns/epic.py site export-public --out .cns-public --with-embed
```

原生的**云端智能体（Cloud Agents）**（Cognition Devin、OpenHands、Grok Build / Cursor Cloud、OpenAI Codex Cloud、GitHub Codespaces）以及**弹性云端 Docker / GPU Metaswarm Worker 节点**会通过 root 所有的容器标记自动识别（[云端 Worker 与沙盒手册](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [沙盒示例](../../examples/zero-trust-sandbox/README.md)）。

### 指南 4 — Lean 4 证明集群（`--with-module lean`）

在 Lean 4 形式化证明战役中协调 5–100+ 智能体，配合冻结的 `*Defs.lean` 与 `*Stmt.lean` 接口、两阶段证明/审计卡片以及自动化的 `#print axioms` 健全性检查（[Lean 4 证明集群手册](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [模块总览](../../modules/README.md)）。

```sh
# 安装可选的 lean 模块，套用战役蓝图并同步证明卡片
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/lean-repo --upgrade --with-module lean
python3 cns/epic.py blueprint apply lean-proof-campaign --epic specs/EPIC_001_PRV --var goal_theorem=TheoremA
python3 cns/epic.py lean sync --epic specs/EPIC_001_PRV --lean-root src --goals TheoremA
python3 cns/epic.py lean status --epic specs/EPIC_001_PRV
python3 cns/epic.py lean audit --epic specs/EPIC_001_PRV --strict
```

### 指南 5 — 通用 AutoResearch / 评测棘轮（`--with-module experiments`）

运行 Karpathy 风格的机械预言机优化循环（`greedy` 贪心或 top-$k$ `beam` 束搜索），配合 SHA-256 锁定的评测脚本、非破坏性的丢弃回滚，以及保存在 `_cns/experiments/ledger.jsonl` 中的仅追加排行榜（[实验与 AutoResearch 手册](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)）。

```sh
# 安装可选的 experiments 模块，应用 autoresearch 蓝图并运行评测波次
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/repo --upgrade --with-module experiments
python3 cns/epic.py blueprint apply autoresearch --epic specs/EPIC_002_EXP --var metric_name=val_loss
python3 cns/epic.py exp evaluate --epic specs/EPIC_002_EXP --wave 1 --strategy beam --beam-width 3
python3 cns/epic.py exp leaderboard --epic specs/EPIC_002_EXP
```

### 指南 6 — Metaswarm 主协调器 / 幕僚长（Chief of Staff）与告警桥接

通过本地 `stdio` JSON-RPC 2.0 连接 **OpenClaw**、**Claude Desktop / Cowork**、**Antigravity**、**Claude Code**、**Codex**、**Gemini CLI**、**Grok Build（Cursor）**、**OpenCode**、**Cline**、**Roo Code**、**VS Code / GitHub Copilot**、**Windsurf**、**Zed**、**Block Goose**、**Sourcegraph Amp** 或自定义 MCP 智能体（**Factory**、**Jules**、**LangGraph**、**CrewAI**、**Google ADK**、**OpenAI Agents SDK**、**PydanticAI** —— 见[智能体框架配方](../../examples/integrations/agent-frameworks/README.md)）（共 `16` 个 `--client` 预设）。在组合模式下监控多个仓库，并通过单调策略上限与实时告警引导集群运行（[幕僚长 MCP 手册](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [主协调器手册](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)）。

```sh
# 1. 生成用户级 MCP 配置（切勿将 .mcp.json 提交到仓库本地）
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile inbox_only --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client openclaw
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client vscode

# 2. 外环主协调器（看门狗轮询、工作树冲突裁决、怀疑者 QA）
python3 cns/epic.py orchestrator status
python3 cns/epic.py orchestrator policy
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator adjudicate --epic specs/EPIC_001_APP --json
python3 cns/epic.py orchestrator skeptic --epic specs/EPIC_001_APP --json

# 3. 多仓库组合仪表盘 + 可选的浏览器桌面通知（🔔 告警）
python3 cns/epic.py site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos /path/to/repo-a --port 8765
```

| MCP 配置文件 | 工具数量 | 能力范围与安全边界 |
| :--- | :--- | :--- |
| **`core`** *(cns-mcp 默认)* | `20` 个工具 | 紧凑型默认 `cns-mcp` 配置文件（`8` 个只读 + `2` 个投递/结单 [`cns_intake_add`, `cns_intake_resolve`] + `8` 个 CoS 写入 [`cns_card_status`, `cns_card_archive`] + `2` 个认领/释放）；传入 `--profile cos` 或 `--profile full` 可启用完整工具集。 |
| **`readonly`** | `43` 个工具 | 状态查看、跨史诗一致性预检（`cns_preflight_check`）、下一批分诊（`cns_next_batch`）、后台集群链状态（`cns_chain_status`）、后续任务台账（`cns_followon_list`）、本地策略简报（`cns_strategy_digest`）、环境同伴状态（`cns_ambient_status`）、OpenAPI 规范列表（`cns_openapi_list`）、上游漂移雷达（`cns_upstream_status`）、一键 Autopilot 摘要（`cns_autopilot_report`）、就绪队列、卡片读取、`O(N)` GraphRAG 记忆召回（`cns_recall_related`）、积压项卫生、批量操作预览与自管家只读预演（`cns_backlog_hygiene`、`cns_bulk_preview`、`cns_housekeep_plan`）、人格/团队/工作流检查（`cns_personas_catalog`、`cns_teams_list`、`cns_workflows_list`、`cns_workflow_plan`）、模型路由与技能目录状态（`cns_models_status`、`cns_skills_catalog_search`）、跨仓库依赖状态（`cns_cross_repo_status`）、`L0..L4` 策略检查（`cns_mandate_check_change`）、Autopilot/反应树/技能只读状态、PR 证明门控（`cns_check_pr_proof`）、关联工作树检查、FinOps 排行榜、脏工作树 Diff、搜索、消息板快照、信任/用量检查、规则/哨兵/协调器轮询、Webhook 状态、已脱敏 PII 的 `cns_ops_due`，以及 `8` 个经隐私过滤的 `cns://` 资源。 |
| **`owner_readonly`** | `43` 个工具 | 同样的 `43` 个只读工具，外加仓库所有者授权的私有流只读权限，供远程个人助理通过环回 HTTP MCP（`cns mcp serve --transport http`）访问。 |
| **`inbox_only`** | `2` 个工具 | 盲投递工具 `cns_intake_add` 与仅限创建者本人结单的 `cns_intake_resolve`（`inbox_intake` 层级），用于外部邮件桥接、`support@swarmcns.ai` 私有后台、Google Workspace Gemini 与社交/Slack/Discord 机器人；拒绝一切 `read`、`cos_write`、`execution_claim` 与 `resources/list` 访问。 |
| **`cos`** *(插件预设)* | `84` 个工具 | 在只读基础上增加隔离投递与结单（`cns_intake_add`、`cns_intake_resolve`）、后续任务创建与分诊（`cns_followon_add`、`cns_followon_resolve`）、卡片状态变更（`cns_card_status`）、环境冲突随处解答（`cns_ambient_conflict_resolve`）、受治理 OpenAPI 调用（`cns_openapi_call`）、隔离外部技能提案（`cns_skills_propose_external`）、卡片/缺陷/评论、原子化积压项晋升（`cns_promote_card`）、可选 `$0` 自我管家清理（`cns_housekeep_run`）、工作树 GC（`cns_worktree_gc`）、重置前归档回溯（`cns_rewind_card`）、可逆归档与回收站（`cns_card_archive`/`unarchive`/`trash`/`restore`）、`<= 5s` 全局急停开关（`cns_kill_switch_trigger`）、策略提案、`DEC-*` 决议、`wait-human`、`$0` 回复草稿与邮件操作、负责人收件箱指示、消息板发帖、暂停/恢复、哨兵设置、冲突裁决、怀疑者 QA 与检查点。 |
| **`full`** | `86` 个工具 | 增加 `cns_claim` 与 `cns_release`；提供类型化 `effect_class` 与 `outcome_state` 元数据，强制执行所有安全、宪法与配额门控，并在全部 `6` 个配置文件中严格禁止 `HUMAN_ONLY_ESCAPE_TOOLS`。 |

- **严格非 Autopilot 零税默认 + 可选治理模式：** 在使用 `/cns-govern` 或配置 `cns/mandates.yaml` 主动开启前，SwarmCNS 不增加任何治理开销或 `DOC-19` 告警提示（开启后由智能体不可变的 `Layer 0.5` 默认 SwarmCNS AI 宪法、9 个授权模板、8 个单调调节旋钮与因果决策回滚提供保障）。参见[自主项目生命周期手册](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)。

> [!TIP]
> **智能三层模型路由（在开启持续 Autopilot 前）：** 始终由你自主选择——为了在持续无人值守运行中兼顾速度与经济性，同时不牺牲架构或评审严谨度，可以搭配以下三层：
> 1. **`$0` 确定性层：** 使用 `cns reflex` 与 `wake_on:` 触发器处理轮询、分诊和事件过滤（`$0` LLM Token 消耗）。
> 2. **持续循环采用本地或高性价比托管模型：** 建议将长时间无人值守的 `cns dispatch` Autopilot 循环路由至本地托管模型（**Ollama**、**LM Studio**、**vLLM**）或低成本托管模型（**DeepSeek**、**OpenRouter** Flash/mini），而非昂贵的前沿旗舰模型。
> 3. **前沿模型用于高杠杆决策：** 将前沿模型保留给架构设计（`/cns-design`）、复杂多文件调试，以及独立的跨模型 `@verifier` 审计（`Writer != Auditor`）。参见 [Autopilot、反应树、技能与 ACP 手册](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)。

- **实时告警：** 点击仪表盘顶部的 **`🔔 Alerts`** 即可在出现新决策、哨兵状态变更、全局暂停及 100% Epic 完成时接收浏览器桌面通知。将 OpenClaw 聊天中继（Telegram、WhatsApp、Slack、Discord）或定时邮件摘要与 `cos_daily_briefing` 及 `cns_ops_due` 配合使用。

### 指南 7 — 演示项目、高级测试实验室与 30 秒碰撞实验室

探索包含 16 个 Epic 的**演示项目（Demo Project）**，查看内置卡片模板与循环蓝图，运行 `$0` 8 套件**高级测试实验室（Advanced Test Lab）**及 20–50 智能体规模基准测试（[examples/advanced-test-lab/](../../examples/advanced-test-lab/README.md)），在 30 秒**碰撞实验室（Collision Lab）**中压测跨 IDE 协同，或在本地运行 SwarmCNS 的静态 AST 与形式化验证检查（[验证报告](../../docs/VERIFICATION.md) · [形式化验证手册](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md)）。

```sh
# 1. 游览包含 16 个 Epic 的演示项目（Demo Project），并查看 28 个卡片模板 / 9 个治理授权模板 / 24 个循环蓝图（19 个工程 + 5 个垂直领域）/ 4 个起始工作流 / 5 个团队 / 13 个可选人格
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
python3 framework/epic.py template list
python3 framework/epic.py mandate templates --json
python3 framework/epic.py blueprint list
python3 framework/epic.py blueprint list --category vertical
python3 framework/epic.py workflow list
python3 framework/epic.py teams list
python3 framework/epic.py personas catalog
python3 framework/epic.py methodology list --json

# 2. 启动一次性多 IDE 碰撞实验室（Collision Lab）、6 进程 Metaswarm 模拟器，或 $0 高级测试实验室 + 50 智能体规模测试套件
python3 examples/collision-lab/create_lab.py --output /tmp/eos-collision-lab
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
python3 examples/advanced-test-lab/scale_sim.py --agents 50 --chaos --json

# 3. 在 SwarmCNS 仓库中运行耗时 <1s 的静态 AST 棘轮与 Lean/TLA+ 形式化同步检查
python3 scripts/check_cns_invariants.py
python3 scripts/export_cns_tables_to_lean.py --check
```

### 指南 8 — 安全试用 Autopilot（`/cns-autopilot`、状态摘要与 `$0` 测试实验室）

先以 `$0` 安全试用 **Levels 3–5**，通过 `cns autopilot report` 查看状态摘要，或启动带强制运行前确认的 `/cns-autopilot`（[Autopilot 与 ACP 手册](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) · [自主项目生命周期手册](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)）：

```sh
# 1. 以 $0 安全运行全部确定性 Autopilot、熔断器、辩证小组、团队与工作流套件
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json

# 2. 在你的仓库中以 $0 预览 Autopilot 调度资格、能力边界与状态摘要
python3 framework/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json
python3 framework/epic.py autopilot report --since 24h --history 10 --json

# 3. 按需开启四层编排栈（13 个专家人格、5 个具名团队、辩证小组、可组合工作流）
python3 framework/epic.py personas catalog
python3 framework/epic.py teams list
python3 framework/epic.py panel formats --json
python3 framework/epic.py workflow list
```

**下一步：** 浏览[常见问题（FAQ）](../../docs/FAQ.md)（`112` 问），探索 [47 本操作手册](../../docs/handbooks/README.md)（包括[上游漂移雷达与自动维护](../../docs/handbooks/UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md)、[外部 Bot 与自动化流](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md)、[工作流、团队、人格与辩证小组](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)、[质量门控、远程租约与 Fork 模式](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md)、[突破性发现与辩证小组](../../docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md)、[模型路由与 API 密钥](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md)、[自主项目生命周期](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)、[社区与支持控制平面](../../docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md)、[后台服务与自动启动](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md)、[Git 原生知识工厂](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)、[收件箱分诊与双模式邮件桥接](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md)、[热点性能分析与加速](../../docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md)、[严谨设计（`/cns-design`）](../../docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md)、[SRE 与事件运维](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md)、[Autopilot、反应树、技能与 ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)、[混合召回、`wake_on:` 触发器、对比评测与 Sim-Lab](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md)、[PR 证明包与信任](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)、[跨模型验证与怀疑者](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md)、[工作树与 `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)、[终端控制室与 FinOps](../../docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md)、[高阶工作流（`v1.5.0`）](../../docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md)、[追踪器与 CRM 桥接](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md)、[CRM 与业务运营](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)以及[自主 Bot 舰队与公司运营](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)），或查阅[智能体终端权限](../../docs/AGENT_PERMISSIONS.md)、[安全模型](../../SECURITY.md)（私有支持邮箱：`support@swarmcns.ai`）与[架构指南](../../docs/ARCHITECTURE.md)。亦可按需启用 `cns upstream init`（默认关闭），零噪音监测外部 CLI、MCP 规范与 SDK 适配器。

[↑ 返回顶部](#目录)

---

## 6. CLI 速查表

一旦将 `cns/CNS_AGENT_RULES.md` 接入编程智能体，下面的大部分卡片生命周期命令都会由智能体自动执行。当你需要亲自启动仪表盘、直接引导工作、运行健康与安全检查、协调 Metaswarm 或编写自动化脚本时，可随时查阅本节。

### 仪表盘、多仓库组合与公开导出

```sh
# 启动只读或可写本地仪表盘（严格监听回环地址 127.0.0.1）
python3 cns/epic.py site serve --port 8765
python3 cns/epic.py site serve --writable --port 8765

# 在同一个多仓库组合切换器中同时服务多个仓库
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
python3 cns/epic.py ready --epic specs/EPIC_001_APP --score
python3 cns/epic.py brief S1-01 --epic specs/EPIC_001_APP

# 创建工作卡片、`< 3s` 快速路径私有卡片、一等公民缺陷单，或离线重编重复 ID
python3 cns/epic.py new S1-02 --epic specs/EPIC_001_APP --title "Implement auth middleware" --depends-on S1-01
python3 cns/epic.py new --private --auto-id --title "Capture partner idea" --scope "Draft notes" --acceptance "Reviewed" --json
python3 cns/epic.py backlog hygiene
python3 cns/epic.py bulk --all-epics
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

# 浏览并套用原子化多卡片循环蓝图（hardened-epic、product-onramp、breakthrough-discovery、dialectical-panel、solo-founder、research-desk 等）
python3 cns/epic.py blueprint list
python3 cns/epic.py blueprint list --category vertical
python3 cns/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Billing API"
python3 cns/epic.py blueprint apply solo-founder --epic specs/EPIC_001_OPS --apply-streams --enable-personas --dry-run
python3 cns/epic.py blueprint apply product-onramp --epic specs/EPIC_001_APP --var product="Billing API"
python3 cns/epic.py blueprint apply dialectical-panel --epic specs/EPIC_001_APP --var topic="Architecture Review"

# 在 _cns/OWNER_INBOX.md 中排队或确认人类指令
python3 cns/epic.py inbox list --epic specs/EPIC_001_APP
python3 cns/epic.py inbox add --epic specs/EPIC_001_APP --author owner --message "Ship billing migration before dark mode"
python3 cns/epic.py inbox ack INBOX-001 --epic specs/EPIC_001_APP --by antigravity-1

# 在 Stream #1 收件箱中投递、邮件同步或分诊隔离的 INB-* 事项
python3 cns/epic.py intake add --title "Investigate retry spike" --body "Observed 502s on edge relay"
python3 cns/epic.py intake triage INB-20261209-001 --action promote --to-epic specs/EPIC_001_APP --confirm

# 导出、规划或应用声明式 cns_factory.yaml 配置
python3 cns/epic.py factory export --output cns_factory.yaml
python3 cns/epic.py factory plan --file cns_factory.yaml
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

# 单编排器后台集群链与持久后续任务台账
python3 cns/epic.py chain plan --file examples/chains/two-wave-demo.json --json
python3 cns/epic.py chain status
python3 cns/epic.py chain setup --dry-run
python3 cns/epic.py followon list
python3 cns/epic.py followon summary --json

# 检查卡死锁（只读）、查看有界脏工作树 Diff，或清扫/回收崩溃的锁
python3 cns/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
python3 cns/epic.py diff S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py reclaim --sweep --epic specs/EPIC_001_APP
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
python3 cns/epic.py sentinel check wave-1
```

### 健康检查、验证、规则静态检查与升级

```sh
# 升级后体检（`DOC-01`..`DOC-21`，默认只读；可选 --fix / --fix-gitignore / --clean-junk / --fix-stale-locks / --ack）与非破坏性已发布垃圾回收（Shipped GC）
python3 cns/epic.py doctor
python3 cns/epic.py doctor --fix
python3 cns/epic.py doctor --fix-gitignore --clean-junk --fix-stale-locks
python3 cns/epic.py doctor --ack
python3 cns/epic.py gc --shipped --dry-run
python3 cns/epic.py housekeep --dry-run

# 严格 Epic 校验、PR 证明门控、可选 Plan/QA 门控、回执、证据新鲜度、积压项对账、隐私检查、依赖卫生与规则检查器
python3 cns/epic.py validate --strict --epic specs/EPIC_001_APP
python3 cns/epic.py check-pr --strict
python3 cns/epic.py plan-gate status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py plan-gate check S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py preflight --epic specs/EPIC_001_APP --json
python3 cns/epic.py today --json
python3 cns/epic.py find --since 24h
python3 cns/epic.py qa-gate status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py qa-gate check S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py qa-gate devcontainer S1-01 --epic specs/EPIC_001_APP --image python:3.12-slim -- pytest -q
python3 cns/epic.py knowledge coverage --json
python3 cns/epic.py deps list
python3 cns/epic.py deps check --scan-imports
python3 cns/epic.py digest --weekly --days 7
python3 cns/epic.py digest --strategy --days 7 --max-lines 120 --max-tokens 1500
python3 cns/epic.py verify S1-01 --epic specs/EPIC_001_APP --holdout -- pytest -q
python3 cns/epic.py sim-lab --json
python3 cns/cns_sim.py --suite extended --json
python3 cns/epic.py stale --strict --check-backlog
python3 cns/epic.py stale --backfill
python3 cns/epic.py check-privacy --strict
python3 cns/epic.py privacy posture --json
python3 cns/epic.py audit-public --strict --json
python3 cns/epic.py privacy install-hook --pre-commit --pre-push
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
python3 cns/epic.py lease status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py lease acquire S1-01 --epic specs/EPIC_001_APP --holder agent-1

# 多用户邀请、贡献者申请审核与成员管理
python3 cns/epic.py team invite --github bob --handle bob --role member
python3 cns/epic.py team applications
python3 cns/epic.py team kick bob --reason "Rotating access"
```

### 原生 MCP 服务器、主协调器与可选模块

```sh
# 为 Claude、Antigravity、Cursor、Codex、Devin、OpenCode、Cline、Roo Code、Zed、Goose、Amp、OpenClaw 或 VS Code 打印最小权限 MCP 配置，或启动 stdio 服务
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client antigravity
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client codex
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client amp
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
python3 cns/epic.py rel init-playbook --profile standard --json
python3 cns/epic.py rel gate-check REL-01 --epic specs/EPIC_001_REL
python3 cns/epic.py mandate templates --json
python3 cns/epic.py mandate constitution --json
python3 cns/epic.py decide list --status pending --json
python3 cns/epic.py knowledge check --epic specs/EPIC_001_APP --json
python3 cns/epic.py wait-human S1-01 --epic specs/EPIC_001_APP --kind external_access --reason "Need staging API key"
python3 cns/epic.py archive S1-05 --epic specs/EPIC_001_APP --actor owner --reason "Deferred"
python3 cns/epic.py guard check-cmd "pytest -q" --json
python3 cns/epic.py guard freeze src/ --reason "Focused debugging"
python3 cns/epic.py skills context-bill --json
python3 cns/epic.py skills catalog list
python3 cns/epic.py models status --json
python3 cns/epic.py personas list
python3 cns/epic.py personas catalog
python3 cns/epic.py teams list
python3 cns/epic.py workflow list
python3 cns/epic.py workflow plan research-to-spec --var topic="Architecture Review"
python3 cns/epic.py panel formats --json
python3 cns/epic.py methodology recommend "stalled after 2 rewinds" --json
python3 cns/epic.py loop evaluate S1-03 --epic specs/EPIC_001_APP --passed --reason "Rubric >= 0.85"
python3 cns/epic.py service render --json
python3 cns/epic.py ops due --days 14
python3 cns/epic.py showcase build --epic specs/EPIC_001_APP --images-dir docs/images
python3 cns/epic.py upstream init --dry-run
python3 cns/epic.py upstream status --json
python3 cns/epic.py upstream check --dry-run --json
```

[↑ 返回顶部](#目录)
