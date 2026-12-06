# 014_000_ORC — Metaswarm Master Orchestrator, Monotonic Policy Engine & Recursive Escalation Tree

**Epic:** `specs/EPIC_014_ORC`  
**Depends On:** `specs/EPIC_008_BPL` (`S1-01` Security & Module Foundation)  
**Target Release:** EOS `v1.0.0`

---

## 1. Goal: Tool-Agnostic Outer-Loop Control Plane for Multi-Session & Multi-User Metaswarms

In **solo single-session mode**, modern agentic IDEs and CLIs (Claude Code, Antigravity, Grok Build / Cursor, Codex, Windsurf, Cline, etc.) already run a local parent orchestrator over their subagents. In a **multi-session or multi-user Metaswarm**, however, each session only sees its own local context — leaving nobody watching the whole program when the human Leader steps away, sleeps, or runs parallel worktrees across machines.

`EPIC_014_ORC` elevates EOS's existing Chief of Staff MCP layer (`framework/eos_mcp.py`) into a configurable, formally bounded **Metaswarm Master Orchestrator** that works identically across any MCP-capable client (OpenClaw, Claude Desktop/Cowork/Code, Antigravity, Cursor, Codex, custom frameworks):

1. **Tool-Agnostic Defaults & Opt-Out:**
   - **`multi_user` mode:** `orchestrator.enabled: true` by default with conservative, safe policy defaults.
   - **`solo` mode:** `orchestrator.enabled: false` by default (zero overhead when a single IDE orchestrator is already running), with 1-line opt-in (`orchestrator.enabled: true`) for multi-IDE / multi-repo / overnight solo Metaswarms.
   - **1-switch kill-switch:** Any Leader can set `orchestrator.enabled: false` at any time.
2. **Monotonic Master + Project Policy Inheritance (Zero-Trust Ceiling):**
   - Optional user-level **Master Policy** (`~/.eos/master_policy.yaml`) merged with repo-level **Project Policy** (`orchestrator:` block in `eos_repo_config.yaml`).
   - **Strict monotonic ceiling (`min_authority`):** A repo's Project Policy can *tighten* rules (more conservative), but can **never widen** authority beyond the user's Master Policy ceiling and can **never** unlock non-delegable Root Human Escapes (`_HUMAN_ONLY_ESCAPE_NAMES`: `accept-application`, `team kick`, `trust revoke`, `allow-unsandboxed`, destructive deletes, external spend/deploys).
3. **3-Tier Configurable Authority Matrix:**
   - **`auto_decide`:** Break priority ties, reclaim stale/crashed claims, post deterministic merge-order & rebase directives on overlapping worktree/PR path collisions, kick off Skeptic spot-checks on newly `done` cards, re-sequence unblocked work, emit Sentinels.
   - **`decide_and_notify`:** Auto-pause a runaway/drifting sub-swarm on circuit-breaker tripwires (`>= N` consecutive CI failures, protected-path edits, repeated tamper/injection alerts, stall timeout), open `BUG` cards for CI/test regressions, draft `DECISIONS.md` amendments, and notify the Leader.
   - **`escalate_and_wait`:** Semantic/architectural merge ties where two valid approaches conflict, goal/scope changes, locked Lean statement modifications, membership/security actions, or spend/quota threshold breaches.
4. **Recursive Hierarchical Tree of Swarms & Metaswarms (Agent Sub-Leaders + Root Human Termination):**
   - A sub-metaswarm's leader may be either a **human** (`leader_type: human`) or an **agent** (`leader_type: agent`), allowing scalable trees of swarms of metaswarms (e.g., `Root Human` → `Program Master Orchestrator` → `Domain Sub-Metaswarm Orchestrators` → `Local Swarms`).
   - Any escalated item routes to `orchestrator.escalation_target` (`human` default, or `parent_orchestrator` with `parent_repo` / `parent_channel` + `parent_agent_id`).
   - **Agent sub-leader handling:** A parent Master Orchestrator agent may resolve a child escalation *only if* the action sits strictly within its own effective monotonic policy ceiling (`min_authority(root_master, parent_project)`).
   - **Automatic upward bubbling & termination:** Anything above a parent orchestrator's ceiling bubbles up another level. Strict **depth cap** (`max_escalation_depth`, default `3`) and **cycle detection** (`escalation_chain` visited IDs) guarantee every escalation terminates cleanly at the **Root Human Owner Inbox** — and non-delegable Root Human Escapes always bypass intermediate agents straight to the Root Human.
5. **Skeptical Outer Loop, Conflict Adjudication & Watchdog Tick (`framework/eos_orchestrator.py`):**
   - **`epic.py orchestrator status | policy | tick`:** Pure-stdlib evaluator inspecting active presence, worktree `owns_paths` collisions, stale claims, unverified `done` cards, CI status, Owner Inbox escalations, and circuit-breaker tripwires, emitting a deterministic **Watchdog Action Plan JSON** (consumable by Antigravity `/schedule`, OpenClaw mobile cron, Claude Cowork, or any MCP client).
   - **`epic.py orchestrator adjudicate`:** Deterministic worktree/branch conflict adjudication (dependency order → priority → diff blast radius → claim age), selecting the lead branch to land first and posting a signed rebase directive to the runner-up — or escalating semantic ties upward via `escalation_target`.
   - **`epic.py orchestrator skeptic`:** Skeptical QA audit checking that `done` cards have fresh non-stale evidence, satisfied acceptance criteria, and recorded test runs — flagging or reopening corner-cut cards with concrete defect notes / `BUG` cards.

---

## 2. Deliverables

- `S1-01`: Pure-stdlib `framework/eos_orchestrator.py` + `eos_config.py` (`orchestrator:` + `~/.eos/master_policy.yaml` monotonic meet + recursive escalation tree with cycle/depth termination) + CLI (`epic.py orchestrator status | policy | tick | adjudicate | skeptic`).
- `S1-02`: Wire MCP tools (`eos_orchestrator_tick`, `eos_adjudicate_conflict`, `eos_skeptic_audit`) and prompts (`cos_metaswarm_watchdog`, `cos_adjudicate_conflict`) into `framework/eos_mcp.py` under `cos` profile while preserving `_HUMAN_ONLY_ESCAPE_NAMES` exclusion and multi-user `<untrusted_peer_content>` fencing.
- `S2-01`: Comprehensive unit & adversarial security tests (`tests/test_eos_orchestrator.py`) proving monotonic Master→Parent→Child ceiling inheritance, cycle/depth escalation termination at Root Human, zero human-escape bypass, deterministic vs. semantic conflict adjudication, skeptic QA reopening, circuit-breaker auto-pause, and zero-overhead `enabled: false` solo mode.
- `S2-02`: Author `docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md` and sync `CHIEF_OF_STAFF_MCP_HANDBOOK.md`, `MULTI_USER_METASWARM_ADMIN_HANDBOOK.md`, `LOCAL_METASWARM_HANDBOOK.md`, `docs/handbooks/README.md`, `docs/FAQ.md` (worktree `owns_paths` vs. strict locks, merge conflict adjudication, Master Orchestrator & recursive swarm trees, embeddable public status widgets), `docs/ARCHITECTURE.md`, `README.md`, `QUICKSTART.md`, and `framework/EOS_ASSISTANT_KNOWLEDGE.md`.
