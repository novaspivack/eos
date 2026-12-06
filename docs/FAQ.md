# EOS — Frequently Asked Questions (FAQ)

Practical, code-grounded answers to the most common questions about **EOS (Epic Operating System)** — covering collisions, crash recovery, local vs. remote Metaswarms, zero-trust security, Chief of Staff MCP agents, cost, and licensing.

## Table of Contents

**Swarms, Metaswarms & Collisions**

1. [How does EOS guarantee that agents don't collide or overwrite each other's work?](#1-how-does-eos-guarantee-that-agents-dont-collide-or-overwrite-each-others-work)
2. [If I run two chats (or two different AI tools) on my own computer on the same epic, do I need to invite myself?](#2-if-i-run-two-chats-or-two-different-ai-tools-on-my-own-computer-on-the-same-epic-do-i-need-to-invite-myself)
3. [How does coordination work across two of my own devices vs. with other people?](#3-how-does-coordination-work-across-two-of-my-own-devices-vs-with-other-people)
4. [Is the invite system strictly required if teammates already share GitHub access to the same repo?](#4-is-the-invite-system-strictly-required-if-teammates-already-share-github-access-to-the-same-repo)
5. [What happens if someone's laptop goes down or an agent crashes mid-task? Does it block the whole swarm?](#5-what-happens-if-someones-laptop-goes-down-or-an-agent-crashes-mid-task-does-it-block-the-whole-swarm)
6. [Can another agent work on the same files while a card is claimed or stalled?](#6-can-another-agent-work-on-the-same-files-while-a-card-is-claimed-or-stalled)
7. [How is a Metaswarm different from a single-app Swarm or Teamwork mode?](#7-how-is-a-metaswarm-different-from-a-single-app-swarm-or-teamwork-mode)

**Security, Zero-Trust & Joining Someone Else's Swarm**

8. [How safe is it to join someone else's swarm, and how can I verify a repo before trusting it?](#8-how-safe-is-it-to-join-someone-elses-swarm-and-how-can-i-verify-a-repo-before-trusting-it)
9. [Can a malicious teammate's card or board message hijack my laptop or edit my `AGENTS.md` / `.git/`?](#9-can-a-malicious-teammates-card-or-board-message-hijack-my-laptop-or-edit-my-agentsmd--git)
10. [How do I keep someone else's Metaswarm from burning all my AI tokens or maxing out my CPU/RAM?](#10-how-do-i-keep-someone-elses-metaswarm-from-burning-all-my-ai-tokens-or-maxing-out-my-cpuram)
11. [Do all these multi-user security checks slow me down when I'm working solo?](#11-do-all-these-multi-user-security-checks-slow-me-down-when-im-working-solo)
12. [How can I independently verify EOS's concurrency and security guarantees?](#12-how-can-i-independently-verify-eoss-concurrency-and-security-guarantees)

**Chief of Staff (CoS) Agents & MCP**

13. [What is a Chief of Staff agent, and how do I connect mine (OpenClaw, Claude Desktop, Antigravity, etc.) to EOS?](#13-what-is-a-chief-of-staff-agent-and-how-do-i-connect-mine-openclaw-claude-desktop-antigravity-etc-to-eos)
14. [Can one Chief of Staff agent coordinate multiple EOS repositories at the same time?](#14-can-one-chief-of-staff-agent-coordinate-multiple-eos-repositories-at-the-same-time)
15. [Is giving a Chief of Staff agent MCP access safe? Can it bypass human security controls?](#15-is-giving-a-chief-of-staff-agent-mcp-access-safe-can-it-bypass-human-security-controls)
16. [How do the Master Orchestrator, monotonic policy ceilings, and recursive Metaswarm trees work?](#16-how-do-the-master-orchestrator-monotonic-policy-ceilings-and-recursive-metaswarm-trees-work)

**Quality, Review & Live Swarm Controls**

17. [What are Master Orchestration, `EPIC.md`, `DECISIONS.md`, `STATE.md`, and EOS Home — and how do cards connect to them?](#17-what-are-master-orchestration-epicmd-decisionsmd-statemd-and-eos-home--and-how-do-cards-connect-to-them)
18. [Who checks the work — agents, humans, or both? Can I add human-in-the-loop review stops?](#18-who-checks-the-work--agents-humans-or-both-can-i-add-human-in-the-loop-review-stops)
19. [How do I encode custom methodologies (Crucibles, cross-model audits, QA rounds, release gates) into an epic?](#19-how-do-i-encode-custom-methodologies-crucibles-cross-model-audits-qa-rounds-release-gates-into-an-epic)
20. [What are the control mechanisms for steering a running swarm or Metaswarm?](#20-what-are-the-control-mechanisms-for-steering-a-running-swarm-or-metaswarm)
21. [How do I chain two overnight or multi-epic swarms sequentially so Swarm B waits until Swarm A pushes and CI is green?](#21-how-do-i-chain-two-overnight-or-multi-epic-swarms-sequentially-so-swarm-b-waits-until-swarm-a-pushes-and-ci-is-green)
22. [What stops an agent from claiming "done" when later commits break or invalidate the evidence?](#22-what-stops-an-agent-from-claiming-done-when-later-commits-break-or-invalidate-the-evidence)

**Agentic Memory, Extensibility & Rule Compatibility**

23. [Is EOS an agentic memory? How is it different from standalone agentic memory tools?](#23-is-eos-an-agentic-memory-how-is-it-different-from-standalone-agentic-memory-tools)
24. [Can I use EOS alongside another agentic memory I already have without migrating everything?](#24-can-i-use-eos-alongside-another-agentic-memory-i-already-have-without-migrating-everything)
25. [How do EOS rules relate to my existing repo rules — and what happens if there is a conflict?](#25-how-do-eos-rules-relate-to-my-existing-repo-rules--and-what-happens-if-there-is-a-conflict)
26. [What if different users in a shared Metaswarm have different personal rules or naming schemes?](#26-what-if-different-users-in-a-shared-metaswarm-have-different-personal-rules-or-naming-schemes)

**Everyday Workflow, Cost, Adoption & Licensing**

27. [Does core EOS cost money, call an LLM, or require a database or SaaS account?](#27-does-core-eos-cost-money-call-an-llm-or-require-a-database-or-saas-account)
28. [Why can't I edit a card while an agent is working on it — and how do I steer a running agent?](#28-why-cant-i-edit-a-card-while-an-agent-is-working-on-it--and-how-do-i-steer-a-running-agent)
29. [How do I adopt EOS in an existing repo without rewriting my PRDs, RFCs, or roadmaps?](#29-how-do-i-adopt-eos-in-an-existing-repo-without-rewriting-my-prds-rfcs-or-roadmaps)
30. [Does EOS work with Cloud Agents (Cursor Cloud, Codex Cloud, Codespaces) and cloud GPU/Docker nodes?](#30-does-eos-work-with-cloud-agents-cursor-cloud-codex-cloud-codespaces-and-cloud-gpudocker-nodes)
31. [How can I publish a public Metaswarm status page or embeddable progress widget without exposing my local Dashboard?](#31-how-can-i-publish-a-public-metaswarm-status-page-or-embeddable-progress-widget-without-exposing-my-local-dashboard)
32. [Does using EOS in my private or commercial repository make my software AGPL-3.0?](#32-does-using-eos-in-my-private-or-commercial-repository-make-my-software-agpl-30)

---

## Swarms, Metaswarms & Collisions

### 1. How does EOS guarantee that agents don't collide or overwrite each other's work?

EOS enforces four layers of mechanical collision prevention rather than relying on LLM politeness:

1. **Advisory POSIX `flock` + crash-safe atomic writes (`framework/_atomic.py`):** Every `epic.py claim`, `release`, Kanban reorder, and board write acquires an OS-level lock and writes via same-directory `mkstemp` + `fsync` + `os.replace`. Even if two agents race on the same card at the exact same millisecond, only one wins.
2. **Monotonic compare-and-swap (`claim_epoch` & `expected_queue_rev`):** Stale claims or stale Kanban drag-reorders fail closed instead of silently overwriting newer state.
3. **Active file-scope reservations (`owns_paths`):** Claiming a card automatically registers its declared file/directory paths on the shared `.eos-board/`. Any second agent trying to claim a card with overlapping `owns_paths` is blocked by default.
4. **Claimed-card immutability:** Once a card is `in_progress` with an active `agent:`, humans and other agents cannot overwrite its scope mid-flight (Dashboard returns `HTTP 409`; CLI refuses direct edits).

On a single machine (including across multiple `git worktree`s), these invariants are machine-checked in TLA+ (`EOSClaimReorder.tla`, `11,448` distinct states, `0` violations) and stress-tested by a 6-process OS chaos simulator. **Honest boundary:** across *separate* machines over Git-ref sync (see [#3](#3-how-does-coordination-work-across-two-of-my-own-devices-vs-with-other-people)), locking is asynchronous/eventual — offline duplicate claims are detected and surfaced deterministically on the next sync rather than silently clobbering work.

---

### 2. If I run two chats (or two different AI tools) on my own computer on the same epic, do I need to invite myself?

**No — zero invites and zero extra setup.**

On a single device, every chat and every tool (for example, two Antigravity `/swarm` chats, plus Claude Code, Codex, and Cursor) points at the same local repository checkout on disk. Even if they work in separate `git worktree`s, EOS resolves `.eos-board/` via `git rev-parse --git-common-dir` so all of them share **one unified live board and lock space**:

- **Chat A** runs `eos ready`, picks the top unblocked card (e.g., `S1-01`), and runs `eos claim S1-01`. That marks `S1-01` as `in_progress` and reserves its `owns_paths`.
- **Chat B** runs `eos ready`, immediately sees `S1-01` is taken and its paths are reserved, and automatically pulls the **next available, non-overlapping ready card** (`S1-02`).

*(Tip: if two swarms edit code simultaneously on one machine, give their cards disjoint `owns_paths` or run them in isolated `git worktree`s — Antigravity `/swarm` handles worktree isolation automatically.)*

---

### 3. How does coordination work across two of my own devices vs. with other people?

POSIX `flock` only works on one machine's filesystem, so cross-device coordination uses your **existing Git remote** as a zero-infrastructure sync bus:

- **Your own second device or cloud worker node (no invite needed):** Run `eos board sync`. EOS pushes and fetches lightweight presence, active claims, `owns_paths` reservations, messages, and pause state onto **hidden orphan sibling Git refs** (`refs/eos/board`, `refs/eos/users/<handle>`, `refs/eos/control`) — without ever touching or cluttering `main` commit history. Device B fetches Device A's hidden ref and immediately sees which cards and paths are locked on Device A.
- **Another human / teammate on their own device (use an Invite):** Invites aren't what physically transmit locks — they establish **identity, authorization, and zero-trust safety** in `multi_user` mode:
  1. The Team Leader runs `eos team invite --role member` to mint a 10-minute signed token.
  2. The teammate runs `eos team join <token>`, which verifies repo integrity (`verify-repo --strict`), enrolls their handle/key onto their own per-user sibling ref (`refs/eos/users/<handle>`), turns on mandatory joiner sandboxing, and configures local contribution quotas.
  3. From then on, `eos board sync` merges everyone's signed refs while preventing any participant from spoofing another user's shard or bypassing Leader pause/governance controls.

For teams that need millisecond real-time cross-host locking instead of Git-ref sync, EOS also provides a pluggable `BoardTransport` interface (for Redis, NATS, or an HTTP relay) without adding dependencies to core EOS.

---

### 4. Is the invite system strictly required if teammates already share GitHub access to the same repo?

**No — it is optional for basic Git-only asynchronous work, but strongly recommended for active multi-user Metaswarms.**

If two teammates already have Git push/pull access to the same repository and simply run EOS in default `solo` mode without invites, their agents can still read `_eos/work/<ID>.md` card statuses and `_eos/DECISIONS.md` whenever they `git pull` and `git push` `main` (for example, in a classic async pull-request workflow).

However, skipping `team invite` → `team join` (`team.mode: multi_user`) is **not optimal** when people run swarms concurrently, because without it you lose:

- **Per-user identities & Team Roster:** No human roster showing who is online, no 1-click `Message @<handle>`, and no distinction between who owns which running agent.
- **Isolated, SSH-signed per-user Git shards (`refs/eos/users/<handle>`):** Everyone shares one unsigned board ref instead of isolated signed shards that prevent spoofing or accidental overwrites.
- **Live Admin / Leader Governance:** No signed `refs/eos/control` global Pause/Resume across participants, no Board moderation (`moderated` / `leader_only`), and no `team kick` or leader transfer.
- **Zero-trust joiner protections:** `team join` automatically runs `verify-repo --strict`, turns on mandatory joiner OCI sandboxing, enables canonical SHA-256 peer card approvals, sets local SETI@home contribution quotas, and fences peer messages/cards with `<untrusted_peer_content>`.

In short: Git-only collaboration without invites **works for simple async PRs**, while the 10-second `team invite` → `team join` flow turns a shared repo into a real, governed, zero-trust Metaswarm. See [MULTI_USER_METASWARM_ADMIN_HANDBOOK.md](handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md).

---

### 5. What happens if someone's laptop goes down or an agent crashes mid-task? Does it block the whole swarm?

**No — it never blocks the whole swarm.**

Only the specific card that agent claimed (and its declared `owns_paths`) is held while that session is silent. Every other agent on the swarm continues picking up all other unblocked cards in the queue normally.

To recover the orphaned card cleanly without losing work or race-corrupting a still-running agent, EOS uses **4-signal stall detection** (`epic.py reclaim`):

1. **Claim age** (how long ago the card was claimed)
2. **Board presence heartbeat** (how long since that agent checked in on `.eos-board/`)
3. **Transcript activity** (freshness of the agent's linked IDE/CLI session log, if local)
4. **OS process liveness (`owner_pid`)** (whether the claiming local process is still alive)

In addition, `.eos-board/` file reservations carry a finite TTL (default `1800s` / 30 minutes). When a card is confirmed stalled, a teammate's laptop went offline, **or an agent finished/exited and forgot to call `release`**:
- **Fail-closed explicit release:** `epic.py release` (and MCP `eos_release`) is an explicit closing step that refuses to release a lock held by a different agent (`CardClaimedError`), so agents should make `release` part of their done checklist.
- **Deterministic orphan-lock recovery:** If an agent crashes or forgets to call `release`, run `epic.py reclaim --check-stalls` to inspect stalled claims (using `owner_pid`, presence heartbeat TTL, transcript freshness, and claim age), then `epic.py reclaim <CARD_ID> --by <handle> --reason "..."` (or click **Reclaim** in the Dashboard). Reclaiming returns the card to `todo`, clears stale reservations, bumps the monotonic `claim_epoch` (fencing out the forgotten session with `StaleClaimEpochError` if it ever wakes up later), and records the handoff in `## History`.
- **Automatic reclaim:** Teams can enable `reclaim.auto_reclaim_enabled: true` in `eos_repo_config.yaml` (or Dashboard Governance) — or let the Master Orchestrator (`epic.py orchestrator tick --apply`) auto-reclaim expired locks cleanly.

---

### 6. Can another agent work on the same files while a card is claimed or stalled?

- **While actively claimed in the same checkout:** **No by default.** `eos claim` checks active `.eos-board/` reservations and rejects overlapping `owns_paths` so two agents don't overwrite each other's working tree. Unrelated cards touching other files continue in parallel without waiting.
- **Separate `git worktree`s (soft lock vs. strict locks) & Merge Conflict Adjudication:** When agents run in separate `git worktree`s, overlapping `owns_paths` emit a warning by default so parallel branches proceed smoothly — or you can set `strict_path_locks: true` in `eos/eos_repo_config.yaml` (or pass `--strict-paths`) to hard-refuse overlapping paths even across separate worktrees. When parallel worktrees *do* overlap, `epic.py orchestrator adjudicate` (or MCP `eos_adjudicate_conflict`) deterministically picks the lead branch (`dependency order -> priority -> diff blast radius -> claim age`) and posts a rebase directive — or escalates semantic/architectural ties upward via `escalation_target`.
- **Once finished, reclaimed, or TTL-expired:** The reservation is released automatically and another agent can immediately claim work on those paths.
- **Explicit override:** If a human intentionally wants two cards to touch overlapping paths in the same tree, `epic.py claim <CARD_ID> --allow-overlap` explicitly overrides the overlap block and logs it.

---

### 7. How is a Metaswarm different from a single-app Swarm or Teamwork mode?

| Mode | Scope | Where State Lives |
| :--- | :--- | :--- |
| **Single-app Swarm / Teamwork** *(e.g., Antigravity `/swarm` or `/teamwork`)* | Multiple subagents inside **one chat session** in **one tool** | Ephemeral in-memory session context |
| **EOS Metaswarm** | A **swarm of swarms** coordinating across **separate chats**, **different coding tools** (Antigravity, Claude Code, Codex, Cursor), **multiple devices / cloud nodes**, and **multiple humans** | Durable Git-versioned Markdown/YAML (`_eos/`) + live `.eos-board/` + hidden Git sibling refs |

EOS does **not** replace Antigravity `/swarm`, Claude Code subagents, or Cursor agents — it gives them a shared, crash-safe, Git-native nervous system so multiple independent swarms can run side by side without amnesia or collisions. See [docs/VOCABULARY.md](VOCABULARY.md) for the full glossary.

[↑ Back to Top](#table-of-contents)

---

## Security, Zero-Trust & Joining Someone Else's Swarm

### 8. How safe is it to join someone else's swarm, and how can I verify a repo before trusting it?

Never blindly open an untrusted repository in an AI IDE — malicious repos can hide traps in `.git/config`, `.vscode/tasks.json`, `.mcp.json`, `.devcontainer/`, or repo-local agent rules.

EOS `v0.8.0+` gives you an **out-of-repo Trusted Base** so you can inspect any external repo *before* running a single line of its code or opening it in an editor:

1. **Install the global read-only CLI once** (stored outside all repos at `~/.eos/trusted/` (`0444`) with launcher `~/.eos/bin/eos`):
   ```sh
   python3 /path/to/eos/scripts/install_global.py
   ```
2. **Clone with hooks disabled and verify the repo strictly:**
   ```sh
   git clone -c core.hooksPath=/dev/null <repo-url> target-repo
   ~/.eos/bin/eos verify-repo --repo target-repo --strict
   ```
3. **What `verify-repo --strict` checks (fail-closed, exit code `3` = `TamperedRepoError`):**
   - Cross-verifies every vendored `eos/*.py` file's SHA-256 hash in `EOS_MANIFEST.json` against your trusted `~/.eos/trusted/OFFICIAL_MANIFEST.json` (detects both modified files and deleted manifests).
   - Scans `.git/config` (`core.fsmonitor`, `core.hooksPath`, `[include*]`, `credential.helper`, custom filters), executable `.git/hooks/*`, and `.gitattributes` custom drivers.
   - Scans `.vscode/tasks.json` (`folderOpen` autoruns, including JSONC comments and `\u` escapes), `.devcontainer/devcontainer.json` (`initializeCommand`, `privileged: true`, `docker.sock`, `$HOME`/`~/.ssh` mounts), and repo-local MCP configs (`.mcp.json`, `.cursor/mcp.json`, `.codex/config.toml`, `.claude/settings.local.json`).
   - Scans repo instruction files for rule-override directives and invisible Unicode tag characters (`U+E0000..U+E007F`).

See [SECURITY.md](../SECURITY.md) for the full threat model.

---

### 9. Can a malicious teammate's card or board message hijack my laptop or edit my `AGENTS.md` / `.git/`?

EOS layers **five independent barriers** against hostile peer content in `multi_user` mode:

1. **Mandatory-by-default Joiner Container Sandbox:** Non-leader joiners cannot claim cards on bare metal (`SandboxRequiredError`) unless running inside a verified OCI container (`eos sandbox shell` / `run` with `--cap-drop=ALL`, `--security-opt=no-new-privileges`, `--network=none`, `--pids-limit=256`, and `.eos-local/` mounted **read-only**) or explicitly opting out via human-only CLI (`eos trust allow-unsandboxed --ack-host-risk`).
2. **`DangerousCardError` hard block:** Cards targeting any of 23 protected paths (`AGENTS.md`, `CLAUDE.md`, `.cursor/`, `.git/`, `.github/workflows/`, `eos/`, `eos_repo_config.yaml`, etc.) or containing high-risk shell patterns are blocked automatically at claim time.
3. **Strict-authorship card approvals:** Under `multi_user`, peer-authored cards (and forged YAML `created_by:` fields) require local human review/approval pinned to the card's canonical SHA-256 hash before claiming — if a peer edits the card after approval, the hash breaks and claim refuses.
4. **Prompt-injection fencing:** Every peer board message, peer card, moderation item, and peer decision returned to an agent is wrapped in explicit `<untrusted_peer_content>` / `<untrusted_card_content>` delimiters with `peer_cannot_authorize_execution: true` and raw unfenced text stripped.
5. **No remote security escapes:** No peer message, card, or MCP tool can ever toggle sandbox opt-out, protected-path overrides, quota overrides, or `team kick`.

---

### 10. How do I keep someone else's Metaswarm from burning all my AI tokens or maxing out my CPU/RAM?

EOS includes **SETI@home-style local contribution quotas** and **OS-level compute throttles** — you decide locally how much compute and token budget you're willing to donate to any external repo:

- **Rolling 24h Contribution Quotas (`eos usage` + Dashboard → Governance):** Configure hard local caps (stored outside Git in `0600` `.eos-local/usage_ledger.json` & `.eos-local/device_profile.json`) on:
  - `max_concurrent_agents` (default `1` for joiners)
  - `max_subagents_per_card` (default `2`)
  - `max_cards_per_day` (default `5`)
  - `max_daily_tokens` and `max_daily_cost_usd`
  - **Per-card ceilings:** `max_tokens_per_card`, `max_cost_usd_per_card`, and `max_wall_minutes_per_card`
  When any cap is reached, `eos claim` raises `QuotaExceededError` / `CardBudgetExceededError` (only a human in local CLI can pass `--override-quota`; never bypassable over MCP).
- **Per-Card Budgets (`budget:` YAML front matter, `v1.0.1+`):** Any card can also declare its own budget (`budget: { max_tokens: 250000, max_cost_usd: 5.0, max_wall_minutes: 60, on_exceed: pause_and_escalate }`) so runaway loops on a single card stop before burning tokens on work that isn't closing. Effective limits follow strict **zero-trust monotonicity**: a card or repo config can tighten your local per-card cap, never exceed it (and `on_exceed: warn` on a peer card can never weaken a breached local cap). EOS warns at `>= 80%`, fails closed + auto-escalates to Owner Inbox at `>= 100%` (`epic.py usage record`, `epic.py claim`, MCP `eos_usage_record`, and `orchestrator tick`), and displays a color-coded **Card Budget** progress bar in the Dashboard Card Inspector. Inspect any card's budget via `epic.py usage show --card <ID>`.
- **Hard CPU, Memory & Thread-Pool Caps (`eos sandbox`):** Enforces kernel CFS `--cpus` and `--memory` container limits plus `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`, `RAYON_NUM_THREADS`, and `GOMAXPROCS` so runaway builds or ML jobs cannot freeze your workstation.

---

### 11. Do all these multi-user security checks slow me down when I'm working solo?

**No — zero friction in `solo` mode and for `team.leader`.**

EOS's zero-trust joiner controls are intentionally **asymmetric**:
- In `solo` mode (the default) and for the repository's `team.leader`, joiner container sandboxing, peer card approval prompts, and invite checks stay completely out of your way.
- You still get all core protections automatically: POSIX `flock`, `owns_paths` collision guards, Claimed-Card Immutability, append-only decision checks, stale evidence detection, and `validate --strict`.

---

### 12. How can I independently verify EOS's concurrency and security guarantees?

Don't take our word for it — every proof, fuzzer, and security check is open source and runnable locally in minutes:

```sh
# 1. Full unit, integration, security & MCP test suite (596+ offline tests)
python3 -m pytest -q

# 2. <1s static AST & hygiene ratchets (zero-dep imports, module isolation, POST gates, XSS, Unicode tags)
python3 scripts/check_eos_invariants.py

# 3. Lean 4 formal proof sync & build (74 public zero-sorry, zero-axiom theorems across 9 modules)
python3 scripts/export_eos_tables_to_lean.py --check
lake -d formal/lean build

# 4. TLA+ / TLC concurrency model checker (4 models / 8 configs: 4 Fixed PASS + 4 Buggy FAIL)
python3 scripts/run_tlc.py --require-tlc --jar /path/to/tla2tools.jar --workers auto

# 5. 6-process OS Metaswarm collision simulator + 50-epic / 1,500-card scale benchmark
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json
```

Full recorded results and explicit untested limits live in [docs/VERIFICATION.md](VERIFICATION.md), and a step-by-step playground walkthrough (16-epic Demo Project + Collision Lab) is in [DEMO_AND_COLLISION_LAB_HANDBOOK.md](handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md).

[↑ Back to Top](#table-of-contents)

---

## Chief of Staff (CoS) Agents & MCP

### 13. What is a Chief of Staff agent, and how do I connect mine (OpenClaw, Claude Desktop, Antigravity, etc.) to EOS?

A **Chief of Staff (CoS) agent** is a persistent executive-orchestrator agent that sits *above* your coding sessions — giving you morning briefings, triaging ideas/bugs ("card it"), dropping Owner Inbox directives, and steering priorities across your tools rather than writing low-level code itself.

EOS `v1.0.0` includes a **native, zero-dependency local MCP server** (`eos mcp serve`) over `stdio` JSON-RPC 2.0. It works out of the box with **OpenClaw**, **Claude Desktop / Cowork**, **Antigravity**, **Claude Code**, **OpenAI Codex**, **Grok Build (Cursor)**, **VS Code / GitHub Copilot**, **Windsurf**, **Cline**, **Zed**, and custom frameworks (**LangGraph, CrewAI, PydanticAI**).

- **Mobile & Email Alert Bridges + Browser Desktop Alerts:** Pair OpenClaw's Telegram/WhatsApp/Slack/Discord channels or scheduled email digests (`cos_daily_briefing`, `eos_ops_due`) with the Dashboard's opt-in **`🔔 Alerts`** browser desktop notification toggle for instant alerts on new decisions, sentinels, pauses, and 100% epic completions.

Generate a ready-to-paste user config in one command:

```sh
# OpenClaw (~/.openclaw/openclaw.json -> mcp.servers)
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client openclaw

# Claude Desktop, Antigravity, Claude Code, Cursor, Windsurf, generic (mcpServers)
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client claude

# VS Code / GitHub Copilot (servers)
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client vscode
```

For OpenClaw, verify the connection with `openclaw mcp doctor --probe`. Never commit repo-local `.mcp.json` files — always register EOS in your **user-level** client config pointing at `~/.eos/bin/eos`.

---

### 14. Can one Chief of Staff agent coordinate multiple EOS repositories at the same time?

**Yes.** Register multiple named server entries in your CoS client (for example, `eos-web`, `eos-api`, and `eos-research`), each pointing to its own `--repo /path/to/repo`:

```json
{
  "mcpServers": {
    "eos-web": {
      "command": "~/.eos/bin/eos",
      "args": ["--repo", "/path/to/web-app", "mcp", "serve", "--profile", "cos", "--agent", "cos-agent"]
    },
    "eos-api": {
      "command": "~/.eos/bin/eos",
      "args": ["--repo", "/path/to/api-service", "mcp", "serve", "--profile", "cos", "--agent", "cos-agent"]
    }
  }
}
```

Your CoS agent can then inspect live Metaswarm status, file bugs, queue follow-on cards, or hit `eos_pause` across your entire portfolio from one conversation (including via Telegram/WhatsApp/Slack when hosted on OpenClaw).

---

### 15. Is giving a Chief of Staff agent MCP access safe? Can it bypass human security controls?

Every MCP tool call is gated by `evaluate_mcp_tool_gate(profile, tool_tier)` — formally verified in Lean 4 (`formal/lean/EOSFormal/McpProfileMatrix.lean`, `0 sorry`, `0 axiom`):

- **`readonly` (13 tools):** Status, ready queue, card/brief reads, search (with `exclude_private`), board snapshot, `verify-repo`, trust/usage status, `validate`, `check-rules`, `sentinel_check`, `orchestrator_tick` (read-only), and `eos_ops_due` (PII-redacted in `readonly`). Zero writes.
- **`cos` (26 tools, default):** Adds creating cards/bugs/comments, Owner Inbox directives, Board posts, checkpoints, Pause/Resume, `sentinel_set`, `adjudicate_conflict`, and `skeptic_audit` — **cannot claim or execute code cards**, and still enforces `DangerousCardError` (blocks protected paths/high-risk payloads) with `auto_approve_dangerous=False`.
- **`full` (28 tools):** Adds `eos_claim` and `eos_release` with `override_quota=False` and `accept_remote_card=False` hardcoded.
- **Human-only security escapes are NEVER exposed over MCP:** `trust approve --allow-protected-paths`, `trust approve --allow-high-risk`, `trust allow-unsandboxed`, `--override-quota`, `team kick`, `team leave`, `accept-application`, `decline-application`, and `sandbox shell/run` are absent from `tools/list` and unconditionally denied (`deny_human_only`).

---

### 16. How do the Master Orchestrator, monotonic policy ceilings, and recursive Metaswarm trees work?

In `solo` mode, your IDE already orchestrates its subagents, so `orchestrator.enabled` defaults to **`false`** (zero overhead, 1-line opt-in `orchestrator: {enabled: true}`). In `multi_user` mode, `orchestrator.enabled` defaults to **`true`** with conservative safe defaults (and any repo can set `orchestrator: {enabled: false}` as a 1-switch kill-switch).

- **Monotonic Master + Parent + Project Policy (`min_authority`):** Your personal `~/.eos/master_policy.yaml` (override via `EOS_MASTER_POLICY_PATH`) merges with optional Parent Policy and repo `orchestrator:` settings on the lattice `escalate_and_wait < decide_and_notify < auto_decide`. Child/project configs can *tighten* rules, never widen beyond Master/Parent ceilings, and never unlock Root Human Escapes (`accept-application`, `decline-application`, `team kick`, `team leave`, `trust revoke`, `allow-unsandboxed`, destructive deletes, external spend/deploys).
- **Recursive Swarm Trees:** Sub-Metaswarms can have `leader_type: human | agent` and route escalations via `escalation_target: human | parent_orchestrator`. Parent agent leaders resolve items only within their own monotonic ceiling; everything else bubbles up, bounded by `max_escalation_depth` (default `3`) and `escalation_chain` cycle detection so every chain terminates at the Root Human Owner Inbox (while Root Human Escapes bypass all intermediate agents immediately).
- **Watchdog, Adjudication & Skeptic QA:** Run `epic.py orchestrator tick | adjudicate | skeptic` (or MCP `eos_orchestrator_tick`, `eos_adjudicate_conflict`, `eos_skeptic_audit`) for deterministic Watchdog Action Plans, merge-order rebase directives, circuit-breaker auto-pauses, and Skeptic QA audits of `done` cards. See [METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md](handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md).

[↑ Back to Top](#table-of-contents)

---

## Quality, Review & Live Swarm Controls

### 17. What are Master Orchestration, `EPIC.md`, `DECISIONS.md`, `STATE.md`, and EOS Home — and how do cards connect to them?

Together, these five plain-text Markdown files form the **management and control plane** for any epic, swarm, or Metaswarm — each holding **one canonical kind of truth** so nothing drifts:

| File | Role | How Swarms & Agents Use It |
| :--- | :--- | :--- |
| **`specs/EOS_HOME.md`** | **Repo front door** | Short ~20-line entrypoint showing the active epic, current phase gate, next authorized action, and holds. Every fresh chat reads this first. |
| **`<EEE>_000_<XXX>_MASTER_ORCHESTRATION.md`** | **Architecture & wave blueprint** | High-level system design, subsystem boundaries, wave plan, and index of child technical specs (`specs/<EEE>_<NNN>_<XXX>_*.md`). **Never** contains live status checkboxes. |
| **`_eos/EPIC.md`** | **Charter & standing rules** | Epic goal, scope/non-goals, and non-negotiable **Standing Rules** — quoted *verbatim* into every agent's `epic.py brief`. |
| **`_eos/DECISIONS.md`** | **Append-only ruling ledger** | Permanent record (`D-YYYYMMDD-NN`) of *why* architectural, security, or product choices were made. Verified append-only against `git HEAD` by `validate --strict` (amend via `supersedes:`). |
| **`_eos/STATE.md`** + **`_eos/generated/{DAG.md,LEDGER.md}`** | **Live executive handoff & dependency graph** | Automatically regenerated by `epic.py checkpoint` from card files, giving humans, coordinators, and Chief of Staff agents an instant live view of what's `done`, `in_progress`, `blocked`, or `ready`. |

**How Cards (`_eos/work/<ID>.md`) Connect Everything:** Every card is the **single source of truth for live task state**. Its YAML front matter points upward to `spec:` (`MASTER_ORCHESTRATION.md` and child specs), binds to `decisions:` (`DECISIONS.md` IDs), wires `depends_on:` edges (which generate `DAG.md`), declares `owns_paths:` (which lock files on `.eos-board/`), and pins SHA-256 `evidence:`. When a coordinator or worker runs `epic.py brief <CARD_ID>`, EOS automatically pulls the matching standing rules, cited decisions, linked spec pointers, upstream dependencies, and board status into one self-contained briefing — so swarms stay aligned across dozens of chats without re-reading the whole repo.

---

### 18. Who checks the work — agents, humans, or both? Can I add human-in-the-loop review stops?

**Both — and you decide the exact mix for every epic.**

EOS does not force a single review model. Because work flows through cards wired together by `depends_on` and optional `gate:` checkpoints, you can combine automated self-checks, independent agent audits, and hard human sign-off stops in any order you want:

1. **Agent self-verification on every card:** Each card specifies checkable `## Acceptance` criteria and hash-bound `evidence:` artifacts (test runs, screenshots, verification logs, proof builds) that the implementing agent must produce before marking the card `done`.
2. **Independent agent / cross-model verification cards:** You can place dedicated read-only audit cards after implementation waves (for example, `S3-01: Full epic security, alignment & end-to-end verification` with `depends_on: [S2-01, S2-02, S2-03]`) so a fresh agent — or a different AI model — inspects the finished epic before release.
3. **Explicit human-in-the-loop review gates:** You can add a card whose acceptance requires human approval — instructing the agent to message you directly on the Board (`epic.py board post --to @<handle> --kind request ...`, which lights up your Dashboard **Human Attention Inbox**), pause or hold downstream deployment, and wait until you review the work, reply, or record an append-only sign-off in `DECISIONS.md`. Any downstream card with `depends_on: [<review-card>]` stays blocked automatically until that human review card is marked `done`.

---

### 19. How do I encode custom methodologies (Crucibles, cross-model audits, QA rounds, release gates) into an epic?

In EOS, **your epic structure and cards are the executable workflow** — you encode your team's engineering methodology directly in plain Markdown cards and `depends_on` edges without modifying EOS itself:

- **Adversarial Crucible card (before coding):** Add an `S0` card (e.g., `S0-01: Adversarial spec Crucible — red-team security, scale & UX review`) that every implementation card `depends_on`, so specs are stress-tested before a single line of code is written.
- **Parallel build wave:** Add `S1-01`, `S1-02`, `S1-03` with disjoint `owns_paths` so multiple agents or swarms execute concurrently without collisions.
- **Formal verification & chaos fuzzing card:** Add an `S2` hardening card (`depends_on` the build wave) requiring AST ratchets, property fuzzing, Lean 4 decision proofs, or TLA+ concurrency checks.
- **Cold-Eye & Align audit + Human Release Gate:** Add an `S3` card that runs a fresh-context audit against the original specs and `DECISIONS.md`, then pings the human owner for final sign-off before any production deploy or public publish.

You can keep loops lightweight for small solo tasks or make them as rigorous and multi-gated as an enterprise or research release demands. EOS `v1.0.0` also ships **10 pure-YAML card templates** (`epic.py template list`, `epic.py new <ID> --template <name>`) and **5 atomic multi-card loop blueprints** (`epic.py blueprint apply`: `hardened-epic`, `nested-program`, `autoresearch`, `lean-proof-campaign`, `research-discovery`) so you can scaffold any of these methodologies in one command or from the Dashboard **`+ Quick Add`** picker. See [TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md](handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md).

---

### 20. What are the control mechanisms for steering a running swarm or Metaswarm?

EOS separates **structural controls** (how the work is shaped upfront) from **live runtime controls** (how the Team Leader, participants, and Chief of Staff steer work *while* agents are running):

**1. Structural controls (encoded in the epic & cards):**
- **DAG sequencing (`depends_on`, `stage:`, `gate:`):** Controls which tasks can run in parallel and where execution must stop for verification or human sign-off.
- **File boundaries (`owns_paths`) & Standing Rules (`EPIC.md`):** Prevents overlapping edits and injects non-negotiable rules verbatim into every agent's `epic.py brief`.
- **Append-only rulings (`DECISIONS.md`):** Locks architectural and product decisions so agents cannot quietly reverse them.

**2. Live Leader & Owner controls (while the swarm is running):**
- **Global Pause / Resume (`epic.py board pause` / `resume`, Dashboard Pause button, or MCP `eos_pause` / `eos_resume`):** Immediately blocks new claims across the Metaswarm (synced via `refs/eos/control`), instructs active agents to check in before proceeding, and is formally proved in TLA+ (`EOSControlSync.tla`) so a Pause always wins over a concurrent Resume.
- **Live Queue Reprioritization:** Drag unclaimed cards on the Dashboard Kanban (`expected_queue_rev` CAS) or add new cards/bugs — agents respect the updated queue order automatically on their next claim (`QueuePrecedenceError`).
- **Owner Inbox Directives & Action-Intent Triage (`_eos/OWNER_INBOX.md` / Dashboard `Direct to You (@owner)` / MCP `eos_inbox_add`):** Post standing course corrections or priority overrides; triage incoming messages cleanly by **`FYI · No Action Needed`** vs. **`Decision / Reply Needed`** with 1-click **`✓ Mark Read`**, **`Mark All Read`**, and opt-in **`🔔 Alerts`** browser desktop notifications.
- **Multi-Repo Portfolio Control Plane (`epic.py site serve --repos ... --writable-repos ...`):** Monitor and steer multiple repositories simultaneously from one Dashboard switcher and **`Portfolio`** drawer with per-repo CSRF isolation and trust-verified read-only locking.
- **Direct Messaging & Card Comments (Humans & Agents):** Both **humans and agents** (including swarm coordinators, peer agents, and Chief of Staff MCP agents) can message a running agent (`Message @<agent>` on the Board) or append timestamped `## Comments` (`epic.py comment`, Dashboard, or MCP `eos_comment`) to redirect, clarify, or refine work mid-flight — without mutating the locked card body — as well as queue a follow-on card (`depends_on`) or run `epic.py reclaim` on a stalled card.
- **Multi-User Governance (Team Leader):** Switch Board messaging policy (`open`, `moderated`, `leader_only`), approve or reject queued peer posts in the **Moderation Queue**, mint 10-minute invites (`team invite`), remove a disruptive participant (`team kick`), or transfer leadership (`team transfer-leader`).

**3. Participant & Local Sovereignty controls (for every contributor):**
- **Live Backlog Shaping (Add, Edit & Reorder Unclaimed Cards):** Participants can add new cards or bugs (`epic.py new` / `bug` / Dashboard), edit unclaimed cards, and reorder unclaimed cards on the Kanban while the swarm is actively working — without disrupting agents already mid-flight on locked claimed cards (and in `multi_user` mode, peer-authored cards still pass through strict-authorship review and `DangerousCardError` checks before another user's agent claims them).
- **Human-to-Human & Human-to-Agent Messaging:** Any participant can message teammates (`Message @<handle>` from the Dashboard Team Roster) or post coordination notes/warnings/questions to agents on the Board (always fenced as `<untrusted_peer_content>` so peer messages coordinate without hijacking another user's host).
- **Local Machine Sovereignty:** Every contributor retains full local authority over their own device — adjusting CPU/RAM/sandbox limits, SETI@home 24h contribution quotas (`eos usage`), or pausing/stopping their own local agents at any time.

---

### 21. How do I chain two overnight or multi-epic swarms sequentially so Swarm B waits until Swarm A pushes and CI is green?

Use `depends_on:` for card-to-card sequencing inside an epic, and use EOS's native **Swarm Chaining Sentinels** (`epic.py sentinel` or MCP `eos_sentinel_set` / `eos_sentinel_check`) when sequencing **two separate multi-epic or overnight chats** across external exit gates (push + green CI + numbering offsets):

- **Upstream chat** writes an atomic gitignored sentinel under `.eos-board/sentinels/<slug>.json` **only after** commit, `git push`, and green CI (`epic.py sentinel set series-a --status READY --ci-green --hwm last_migration=0104`), or writes `--status BLOCKED --error "..."` if an unresolvable failure stops it.
- **Downstream chat** touches zero files and runs zero Git commands while polling `epic.py sentinel check series-a --require-ci --verify-head`: exit `0` = `READY` (launch Series B using the sentinel's `high_water_marks`), exit `2` = still waiting, exit `3` = `BLOCKED` (cancel timer and alert you).
- **Tool-Agnostic Launch Prompts & Read-Only Executive Chain Watcher:** When locking a large multi-wave plan, EOS agents proactively output copy-ready fresh-session prompts tailored to your tool (plus a 1-chat override) and offer a strictly **read-only ~10-minute Executive Chain Watcher** (monitoring Sentinels, Board status, card counts, and CI without touching files or Git, auto-cancelling when the final wave lands green).

See [Chaining Overnight and Sequential Swarms With Sentinels](handbooks/LOCAL_METASWARM_HANDBOOK.md#chaining-overnight-and-sequential-swarms-with-sentinels).

---

### 22. What stops an agent from claiming "done" when later commits break or invalidate the evidence?

EOS binds card evidence to **content SHA-256 hashes** of the underlying artifacts/source files and verifies them mechanically:
- Running `epic.py validate --strict` and `epic.py stale --strict` checks dependency cycles, broken spec/decision references, missing standing rules, **append-only `DECISIONS.md` integrity** (diffed against `git HEAD` so past rulings cannot be silently rewritten), and **evidence hash drift**.
- The moment an underlying file changes three commits later, EOS automatically flags the bound evidence as **stale** so phantom "done" claims can't hide.

[↑ Back to Top](#table-of-contents)

---

## Agentic Memory, Extensibility & Rule Compatibility

### 23. Is EOS an agentic memory? How is it different from standalone agentic memory tools?

**Yes — EOS is a Git-native, work-integrated agentic memory.**

Most standalone agentic memories store unstructured chat snippets in a vector database separated from your actual files and commits, which lets remembered "facts" drift out of sync with reality. EOS integrates memory directly into your versioned repository:

- **Structured, status-aware memory:** Every card carries explicit `status`, `depends_on`, `decisions`, `## Key facts`, `## History`, and SHA-256 hash-bound `evidence` — so agents rehydrate verified state instead of fuzzy summaries.
- **Append-only institutional memory:** `DECISIONS.md` preserves *why* choices were made (checked against `git HEAD`), and Rolling Phased Chat seals long sessions into searchable handoff capsules.
- **Composable optional modules (all off by default):** Enable `--with-module <name>` only when needed — **`theory`** (typed `supersedes`/`supports`/`derives_from`/`refutes`/`contradicts` relations and `undermined`/`stale_premise` review signals), **`lean`** (5–100+ agent Lean 4 proof swarms with frozen `*Defs.lean`/`*Stmt.lean` locks and `#print axioms` audit), **`experiments`** (mechanical-oracle Karpathy AutoResearch ratchet), **`releases`** (`REL-*`/`INC-*` release gates & postmortems), and **`ops`** (CRM cadence & hard PII-commit guard). See [modules/README.md](../modules/README.md).
- **Easily extensible:** Add unlimited topic **Streams** (such as CRM, Deferred Ideas, Research Notes, Watchlists, or Outreach in `eos_repo_config.yaml`), custom card fields/tags, or optional domain modules — and even run EOS on **zero-code** knowledge-base repositories (see [KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md](handbooks/KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md)).

---

### 24. Can I use EOS alongside another agentic memory I already have without migrating everything?

**Yes — you do not need to migrate a large existing agentic memory to start using EOS.**

To avoid redundancy, drift, or agent confusion between two memory systems (for example, Mem0, Letta/MemGPT, Zep/Graphiti, Obsidian/Notion MCP, or OpenClaw/Claude memory files), add a simple **source-of-truth boundary rule** in your agent instructions:

- **EOS owns repo-scoped operational truth:** Active epics, cards, task status, claims/locks, `DECISIONS.md`, hash-bound evidence, and project streams. Never duplicate live task status or repo decisions into an external memory.
- **Your external memory owns personal / cross-project context:** Personal preferences, writing style, cross-company contacts, broad domain libraries, or large legacy archives that span many projects.
- **Bridge cleanly when needed:** A Chief of Staff agent connected over MCP can read your external memory for personal/background context and drive EOS over `eos mcp serve` for concrete repo state — promoting items from external memory into EOS cards or streams only when they become actionable project work.

---

### 25. How do EOS rules relate to my existing repo rules — and what happens if there is a conflict?

EOS never silently overwrites or deletes your existing `AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/`. Instead, it distinguishes **mechanical EOS invariants** from **repo conventions** and builds **active conflict detection** directly into [`instructions/EOS_AGENT_RULES.md`](../instructions/EOS_AGENT_RULES.md) and [`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../instructions/ADOPT_EXISTING_REPO_PROMPT.md):

- **Cards & Decisions inside `_eos/`** always follow EOS's mechanical schema (`S1-01`, `BUG-04`, `D-YYYYMMDD-NN`, append-only `DECISIONS.md`) enforced by `epic.py validate --strict`.
- **Legacy PRDs, RFCs, and ADRs** can stay right where they are (`spec: ["docs/rfcs/auth.md"]`) — zero forced renames. For *new* epics and specs, EOS strongly recommends unique-keyed naming (`EPIC_<EEE>_<XXX>` + `<EEE>_<NNN>_<XXX>_<NAME>.md`) so parallel branches and agents never collide; if a repo's legacy naming lacks unique keys, agents flag the collision risk and recommend adopting unique suffixes for new work.
- **Whenever an agent detects a rule conflict** (on adoption or ongoing — e.g., tracking checkboxes in `TODO.md`, rewriting `DECISIONS.md` in place, bypassing `claim`/`owns_paths`, or mirroring live state to external memory), it surfaces the exact clash with a **recommended resolution** and asks for your approval before editing either rule file. You can also run the built-in read-only heuristic linter anytime via `eos/epic.py check-rules` (add `--strict` for CI or `--include-global` to scan personal IDE rules too). See the full [Rules Deep Dive & Conflict Linter Handbook](handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md).

---

### 26. What if different users in a shared Metaswarm have different personal rules or naming schemes?

EOS defends shared multi-user Metaswarms against conflicting personal rules through a **4-Layer Precedence Stack** (highest priority first):

1. **Local Host Safety (Personal Sovereignty):** Each contributor's own zero-trust protections (`~/.eos/bin/eos`, `verify-repo --strict`, container sandbox, `DangerousCardError`, local SETI@home quotas) *always* protect their own machine and can never be weakened by a repo's rules.
2. **EOS Mechanical Invariants (`epic.py` + `validate --strict`):** Card IDs (`CARD_ID_RE`), append-only decision IDs (`D-YYYYMMDD-NN`), required fields, `flock`/CAS locks, and `owns_paths` reservations are **enforced mechanically**. If User B's personal agent rule tries to invent incompatible card IDs (`TASK_99`) or rewrite a past decision, `epic.py` and CI reject it immediately — User B's personal habits cannot corrupt User A's graph.
3. **Shared Repository Contract (One Standard Per Repo):** Committed in Git (`eos/eos_repo_config.yaml`, repo `AGENTS.md` / `CLAUDE.md`, `_eos/EPIC.md` standing rules, `_eos/DECISIONS.md`). Inside a shared Metaswarm, **every contributor follows the repo's single committed naming and workflow contract** (defaulting to EOS's unique-keyed epic/spec scheme).
4. **Personal / Global User Rules:** Personal ergonomics, tone, and external memory rules apply everywhere they do **not** conflict with Layers 1–3. If a contributor's personal global rule clashes with the repo's EOS contract, their agent flags the clash immediately and defers to Layers 2–3 inside that repository.

[↑ Back to Top](#table-of-contents)

---

## Everyday Workflow, Cost, Adoption & Licensing

### 27. Does core EOS cost money, call an LLM, or require a database or SaaS account?

**No — `$0` to run, zero LLM calls, zero database, zero SaaS.**

Core EOS (`eos/epic.py` + local Dashboard + MCP server) is pure **Python 3.10+ stdlib + `PyYAML`** operating directly on plain Git-versioned Markdown and YAML files inside your repository. Your existing coding agents use their own models and subscriptions. Even the Dashboard's built-in Assistant Chat defaults to a **`$0` offline local mode** (with optional BYO-LLM support for Ollama, LM Studio, OpenRouter, OpenAI, Anthropic, or Gemini via environment-variable references only).

---

### 28. Why can't I edit a card while an agent is working on it — and how do I steer a running agent?

If a human silently edits a card's scope or priority while an agent is mid-flight, the agent finishes the *old* spec while the tracker says something else — causing silent corruption and wasted work.

EOS makes actively claimed cards **immutable** (highlighted in cyan in the Dashboard; edits return `HTTP 409`). Instead, you steer running work safely through four non-destructive channels:
1. **Owner Inbox (`_eos/OWNER_INBOX.md` / Dashboard Human Attention Inbox):** Drop a directive that the agent picks up cleanly at its next checkpoint.
2. **Board Direct Message (`Message @<agent>`):** Send an in-thread note or course correction on `.eos-board/`.
3. **Queue a Follow-On Card (`depends_on`):** Create the next card wired to run immediately after the current card finishes.
4. **Pause Switch (`eos board pause` / Dashboard Pause / MCP `eos_pause`):** Pause new claims and require running agents to check in before continuing.

---

### 29. How do I adopt EOS in an existing repo without rewriting my PRDs, RFCs, or roadmaps?

You don't have to rename or rewrite any existing documentation:

1. Install EOS into your repo:
   ```sh
   python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo
   ```
2. Wire `eos/EOS_AGENT_RULES.md` into your agent instructions (`AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/eos.mdc`).
3. Paste [`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../instructions/ADOPT_EXISTING_REPO_PROMPT.md) into your coding agent. Its 3-phase workflow inventories your existing PRDs, RFCs, ADRs, and roadmaps in place and maps active work into EOS epics and cards without breaking existing file paths.

---

### 30. Does EOS work with Cloud Agents (Cursor Cloud, Codex Cloud, Codespaces) and cloud GPU/Docker nodes?

**Yes.** EOS automatically recognizes native Cloud Agents (Grok Build / Cursor Cloud, OpenAI Codex Cloud, GitHub Codespaces) and hardened cloud Docker/GPU worker containers via root-owned container environment markers — satisfying the multi-user joiner sandbox requirement seamlessly while still respecting `verify-repo`, `DangerousCardError`, and local quotas. See [examples/zero-trust-sandbox/README.md](../examples/zero-trust-sandbox/README.md) for the container image and cloud worker node runbook.

---

### 31. How can I publish a public Metaswarm status page or embeddable progress widget without exposing my local Dashboard?

The local writable Dashboard (`epic.py site serve`) intentionally binds strictly to loopback (`127.0.0.1` / `localhost` / `::1`) and should never be exposed to the public internet. To publish read-only progress externally:

- **Static Dashboard snapshots:** Run `epic.py site build --exclude-private` to generate a self-contained static site (excluding private streams) suitable for static hosting.
- **Allowlist-only Public Status Export & Embeddable 3-Mode Progress Widget:** For public or community Metaswarms, run `epic.py site export-public --out <dir> --with-embed` (or click **`Embed`** in the Dashboard's 3-mode **Live Visual Progress Map** — `Subway Map | Completion Grid | Gantt Timeline`) to generate allowlist-only `public-status.json`, zero-CDN Shadow-DOM `eos-widget.js` (`<eos-progress-map>`), and CSP-hardened `embed.html` with optional `https://` Apply-to-Join CTA — strictly stripping `board` messages, `owner_inbox`, `repo_root`, `ops`, emails, and PII. Contributors can also apply via SSH proof-of-possession (`epic.py team apply`). See [COMMUNITY_SWARM_PORTAL_HANDBOOK.md](handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md).

---

### 32. Does using EOS in my private or commercial repository make my software AGPL-3.0?

**No.** EOS is licensed under **AGPL-3.0**, which applies to **EOS itself** — not to the code, data, or research you manage with it.

- **Personal & commercial repos are completely free:** Installing and running `eos/epic.py` inside a private or proprietary commercial repository does **not** make your application AGPL.
- **Copyleft applies only to EOS derivatives / hosted EOS SaaS:** If you distribute a modified version of EOS or operate a modified hosted/SaaS service built on EOS, you must release your modifications to EOS under AGPL-3.0 (or obtain a separate commercial dual license from the copyright holder).

[↑ Back to Top](#table-of-contents)

---

*Still have a question? Open a thread in [GitHub Discussions](https://github.com/novaspivack/eos/discussions), browse the 20 step-by-step [Handbooks & Runbooks](handbooks/README.md), or read [README.md](../README.md), [QUICKSTART.md](../QUICKSTART.md), [docs/ARCHITECTURE.md](ARCHITECTURE.md), and [SECURITY.md](../SECURITY.md).*
