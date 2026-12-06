# Metaswarm Master Orchestrator Handbook: Policy Inheritance, Recursive Swarms & Watchdog Automation

Configure EOS's outer-loop **Metaswarm Master Orchestrator** (`framework/eos_orchestrator.py`) to supervise multi-session, multi-worktree, and multi-user Metaswarms across **Antigravity, Claude Code / Cowork, OpenAI Codex, Grok Build (Cursor), OpenClaw, Windsurf, Cline**, or custom MCP clients — with zero extra dependencies, monotonic safety ceilings, deterministic worktree conflict adjudication, and Skeptical QA.

---

## Table of Contents

1. [Why an Outer-Loop Master Orchestrator?](#why-an-outer-loop-master-orchestrator)
2. [Tool-Agnostic Defaults & 1-Switch Kill-Switch](#tool-agnostic-defaults--1-switch-kill-switch)
3. [Monotonic Master + Parent + Project Policy Inheritance](#monotonic-master--parent--project-policy-inheritance)
4. [3-Tier Configurable Authority Matrix](#3-tier-configurable-authority-matrix)
5. [Non-Delegable Root Human Escapes](#non-delegable-root-human-escapes)
6. [Recursive Hierarchical Tree of Swarms & Metaswarms](#recursive-hierarchical-tree-of-swarms--metaswarms)
7. [Watchdog Tick, Cron & MCP Setup](#watchdog-tick-cron--mcp-setup)
8. [Deterministic Worktree Conflict Adjudication](#deterministic-worktree-conflict-adjudication)
9. [Skeptic QA Audit & Circuit-Breaker Auto-Pause](#skeptic-qa-audit--circuit-breaker-auto-pause)

---

## Why an Outer-Loop Master Orchestrator?

In **solo single-session mode**, your local coding IDE or CLI already acts as a parent orchestrator over its own subagents. Once you run **multiple parallel chats, linked `git worktree`s, overnight unattended waves, or a `multi_user` team**, each local session only sees its own context window.

EOS's **Master Orchestrator** provides a pure-stdlib outer-loop control plane (`epic.py orchestrator ...` and Chief of Staff MCP tools `eos_orchestrator_tick`, `eos_adjudicate_conflict`, `eos_skeptic_audit`) that:

- Evaluates live board presence, worktree `owns_paths` collisions, stale claims, unverified `done` cards, Owner Inbox items, and circuit-breaker tripwires.
- Enforces **strict monotonic policy ceilings** so no repository config can ever widen authority beyond your personal `~/.eos/master_policy.yaml`.
- Routes escalations through **recursive agent-leader trees** with cycle detection and depth caps that always terminate cleanly at the **Root Human Owner Inbox**.

[↑ Back to Top](#table-of-contents)

---

## Tool-Agnostic Defaults & 1-Switch Kill-Switch

| Team Mode (`team.mode`) | Default `orchestrator.enabled` | Behavior |
| :--- | :---: | :--- |
| **`solo`** *(default)* | **`false`** | **Zero overhead.** `orchestrator status` and `orchestrator tick` return immediately without scanning epics or mutating state. Opt in anytime with 1 line (`orchestrator: {enabled: true}`). |
| **`multi_user`** | **`true`** | Active automatically with conservative safe defaults (`leader_type: human`, `escalation_target: human`, `max_escalation_depth: 3`, circuit breakers enabled). |

To disable the Master Orchestrator immediately in any repository (1-switch kill-switch):

```yaml
# eos/eos_repo_config.yaml
orchestrator:
  enabled: false
```

[↑ Back to Top](#table-of-contents)

---

## Monotonic Master + Parent + Project Policy Inheritance

EOS computes effective policy using a **strict monotonic meet (`min_authority`)** across three layers:

```text
User Master Policy (~/.eos/master_policy.yaml)   [Highest Ceiling]
        │  (child can tighten, NEVER widen)
        ▼
Parent Repo Policy (parent_repo/eos/eos_repo_config.yaml)
        │  (child can tighten, NEVER widen)
        ▼
Project Policy (eos/eos_repo_config.yaml -> orchestrator:)
        │  (unconditional Root Human Escape clamp)
        ▼
Effective Policy (escalate_and_wait < decide_and_notify < auto_decide)
```

### Copy-Paste User Master Policy (`~/.eos/master_policy.yaml`)

Create `~/.eos/master_policy.yaml` once on your workstation to cap what *any* repository's orchestrator may do autonomously (override path in tests/CI via `EOS_MASTER_POLICY_PATH`):

```yaml
# ~/.eos/master_policy.yaml
enabled: true
max_escalation_depth: 3
root_human_handle: nova

authority_matrix:
  priority_tiebreak: auto_decide
  stale_claim_reclaim: decide_and_notify
  worktree_merge_order: auto_decide
  skeptic_spot_check: auto_decide
  resequence_unblocked: auto_decide
  emit_sentinel: auto_decide
  circuit_breaker_pause: decide_and_notify
  regression_bug_card: decide_and_notify
  draft_decision_amendment: decide_and_notify
  semantic_merge_tie: escalate_and_wait
  scope_change: escalate_and_wait
  locked_lean_stmt: escalate_and_wait
  membership_security: escalate_and_wait
  spend_quota_breach: escalate_and_wait

circuit_breaker:
  max_consecutive_ci_failures: 3
  protected_path_edit_tripwire: true
  max_tamper_alerts: 2
  stall_timeout_minutes: 60
  auto_pause_on_trip: true

skeptic:
  reopen_on_defect: true
  open_bug_on_defect: true
  require_acceptance_section: true
  require_test_run_record: true
  require_fresh_evidence: true
```

### Copy-Paste Project Policy (`eos/eos_repo_config.yaml`)

```yaml
orchestrator:
  enabled: true
  leader_type: human                  # human | agent
  leader_id: alice
  escalation_target: human            # human | parent_orchestrator
  max_escalation_depth: 3
  authority_matrix:
    stale_claim_reclaim: decide_and_notify
    worktree_merge_order: auto_decide
```

Inspect the resolved monotonic policy and any clamped widening attempts at any time:

```sh
python3 eos/epic.py orchestrator policy --json
```

[↑ Back to Top](#table-of-contents)

---

## 3-Tier Configurable Authority Matrix

| Tier | Rank | Default Actions | Execution Rule |
| :--- | :---: | :--- | :--- |
| **`auto_decide`** | `2` | `priority_tiebreak`, `stale_claim_reclaim`, `worktree_merge_order`, `skeptic_spot_check`, `resequence_unblocked`, `emit_sentinel` | Executed autonomously by the orchestrator when `--apply` is enabled. |
| **`decide_and_notify`** | `1` | `circuit_breaker_pause`, `regression_bug_card`, `draft_decision_amendment` | Executed cleanly and immediately reported to the Leader / Owner Inbox. |
| **`escalate_and_wait`** | `0` | `semantic_merge_tie`, `scope_change`, `locked_lean_stmt`, `membership_security`, `spend_quota_breach` | Never auto-executed; routed upward via `escalation_target`. |

[↑ Back to Top](#table-of-contents)

---

## Non-Delegable Root Human Escapes

Certain high-stakes security, membership, and destructive actions can **never** be delegated to an agent — even if a Master, Parent, or Project YAML file explicitly sets them to `auto_decide`:

- `accept-application` / `decline-application`
- `team kick` / `team leave`
- `trust revoke` / `trust approve`
- `allow-unsandboxed` / `--override-quota`
- `sandbox_shell` / `sandbox_run`
- `destructive_delete` / `external_spend` / `external_deploy`

All Root Human Escapes are unconditionally pinned to `escalate_and_wait` and **bypass all intermediate agent sub-leaders** straight to the Root Human Owner Inbox (and remain blocked from MCP in `_HUMAN_ONLY_ESCAPE_NAMES`).

[↑ Back to Top](#table-of-contents)

---

## Recursive Hierarchical Tree of Swarms & Metaswarms

Large programs can compose multiple Metaswarms into a hierarchy where sub-swarms are led by either humans (`leader_type: human`) or parent orchestrator agents (`leader_type: agent`):

```text
               ┌───────────────────────────┐
               │  Root Human Owner Inbox   │◄───────────────────────────┐
               └─────────────▲─────────────┘                            │
                             │ (bubbles up if above ceiling,            │
                             │  cycle detected, or depth >= max)        │ (Root Human Escapes
               ┌─────────────┴─────────────┐                            │  bypass ALL agents)
               │ Program Master Orchestrator│                            │
               │ leader_type: agent         │                            │
               └─────────────▲─────────────┘                            │
                             │ escalation_target: parent_orchestrator   │
             ┌───────────────┴───────────────┐                          │
┌────────────┴────────────┐     ┌────────────┴────────────┐             │
│  Sub-Metaswarm A (API)  │     │  Sub-Metaswarm B (UI)   │─────────────┘
│  leader_type: agent     │     │  leader_type: human     │
└─────────────────────────┘     └─────────────────────────┘
```

Example sub-Metaswarm configuration routing upward to a parent orchestrator repo:

```yaml
orchestrator:
  enabled: true
  leader_type: agent
  leader_id: api-sub-orch
  escalation_target: parent_orchestrator
  parent_repo: ../program-master-repo
  parent_channel: board
  parent_agent_id: program-orch
  max_escalation_depth: 3
```

**Formal verification & termination guarantees (`OrchestratorAuthorityMatrix.lean`, `1,296` gate states, `10` public `decide` theorems, `0 sorry`):**

1. `EnabledFlag = false` yields `disabled` (while human-only escapes remain unconditionally denied).
2. `IsHumanOnlyEscape = true` is **always** denied (`deny_human_only`) at every depth, policy, and ceiling.
3. A parent agent may resolve a child escalation **only** if the action is within the parent's own monotonic effective ceiling (`min_authority(master, parent, project)`).
4. Anything above that ceiling bubbles up to the parent's `escalation_target`.
5. `escalation_chain` visited IDs catch cycles (`A -> B -> A`) immediately and route to `root_human`.
6. `max_escalation_depth` (default `3`, monotonically bounded) guarantees every chain terminates cleanly at `root_human` (`DepthExceeded = true` → `escalate_root_human`).

[↑ Back to Top](#table-of-contents)

---

## Watchdog Tick, Cron & MCP Setup

Run a read-only Watchdog Tick locally or via cron / Antigravity `/schedule` / OpenClaw:

```sh
# 1. Quick orchestrator health & defaults check
python3 eos/epic.py orchestrator status --json

# 2. Emit deterministic Watchdog Action Plan JSON (read-only)
python3 eos/epic.py orchestrator tick --json

# 3. Execute auto_decide / decide_and_notify actions permitted by effective policy
python3 eos/epic.py orchestrator tick --apply --json
```

### Driving Watchdog via Chief of Staff MCP & Dashboard

Under `eos mcp serve`:

- **`eos_orchestrator_tick`** (`read` tier — safe for `readonly`, `cos`, and `full` profiles; always read-only) returns the Watchdog Action Plan JSON with `<untrusted_peer_content>` fencing in `multi_user` mode.
- **`cos_metaswarm_watchdog`** (MCP prompt) bundles the live Watchdog Action Plan and board control state for an executive CoS check-in.

In the Dashboard, open **Board & Swarms** to inspect the collapsible **Metaswarm Master Orchestrator** card (`GET /api/orchestrator`: effective policy ceiling, circuit-breaker status, recent adjudications/skeptic checks, and pending `escalate_and_wait` items), and turn on **`🔔 Alerts`** in the header for instant desktop notifications on `PAUSED` or `BLOCKED` Sentinel trips. When running 2–3+ Sentinel-chained chats, you can also enable an approved read-only **Executive Chain Watcher** (`~10-min` cadence, auto-cancels on final green completion, recorded in `_eos/AUTOMATIONS.md`).

[↑ Back to Top](#table-of-contents)

---

## Deterministic Worktree Conflict Adjudication

When two parallel worktrees or branches hold overlapping `owns_paths`, `adjudicate_conflict` ranks candidates deterministically:

1. **Dependency order:** If Card B `depends_on` Card A, Card A lands first.
2. **Priority / Severity:** Lower priority integer (`0 < 1 < 2`) or higher severity (`P0 < P1 < P2`) lands first.
3. **Diff blast radius:** Smaller modified line/file diff lands first.
4. **Claim age:** Earlier `claimed_at` timestamp lands first.

If candidates flag `semantic_conflict: true` or tie identically across all four keys, EOS refuses to guess and escalates `semantic_merge_tie` upward via `escalation_target`.

```sh
# Dry-run adjudication across active overlapping cards (or pass --card-a / --card-b)
python3 eos/epic.py orchestrator adjudicate --json

# Post signed rebase directive to the runner-up on .eos-board/
python3 eos/epic.py orchestrator adjudicate --apply --json
```

Via MCP (`cos` and `full` profiles): call **`eos_adjudicate_conflict`** or fetch the **`cos_adjudicate_conflict`** prompt.

[↑ Back to Top](#table-of-contents)

---

## Skeptic QA Audit & Circuit-Breaker Auto-Pause

### Skeptic QA Audit (`epic.py orchestrator skeptic`)

Audits every `done` work card across the repo for:

- Fresh non-stale `evidence:` artifacts (cross-checked with `scan_repo_stale_evidence` and on-disk existence).
- Non-empty `## Acceptance` criteria with zero unchecked `- [ ]` boxes.
- Closed `## Remaining` sections (zero open work items or `- [ ]` boxes).
- Recorded test/verification run signals in `## History` / `## Key facts` / `## Verification` / `## Evidence` (or verified fresh `evidence:` files).
- Zero open `depends_on` blockers.

```sh
# Inspect corner-cut done cards without mutating
python3 eos/epic.py orchestrator skeptic --json

# Reopen flagged cards to todo, add defect comments, and open linked BUG cards
python3 eos/epic.py orchestrator skeptic --apply --json
```

Via MCP (`cos` and `full` profiles): call **`eos_skeptic_audit`**.

### Circuit-Breaker Auto-Pause

During `orchestrator tick --apply`, the orchestrator automatically trips `circuit_breaker_pause` (`eos_board.pause_board`) when any threshold fires:

- `consecutive_ci_failures >= max_consecutive_ci_failures` (default `3`)
- `protected_path_edits` detected when `protected_path_edit_tripwire: true`
- `tamper_alerts >= max_tamper_alerts` (default `2`)
- `stall_timeout_minutes` exceeded on a claimed card (default `60m`)
- `BLOCKED` Swarm Chaining Sentinels present under `.eos-board/sentinels/`

### Further Reading

- [Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)
- [Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md)
- [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)
- [EOS FAQ](../FAQ.md)

[↑ Back to Top](#table-of-contents)
