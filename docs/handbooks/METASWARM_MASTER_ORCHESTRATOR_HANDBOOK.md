# Metaswarm Master Orchestrator Handbook: Policy Inheritance, Recursive Swarms & Watchdog Automation

Configure SwarmCNS™'s outer-loop **Metaswarm Master Orchestrator** (`framework/cns_orchestrator.py`) to supervise multi-session, multi-worktree, and multi-user Metaswarms across any coding tool or MCP client — with monotonic safety ceilings, deterministic worktree conflict adjudication, and Skeptic QA. This guide is for coordinators, Team Leaders, and Chief of Staff operators running complex or unattended multi-agent programs.

> **Automated Policy/Tick/Skeptic Engine vs. Interactive Program Orchestrator:** This handbook covers the automated `epic.py orchestrator` control plane (monotonic `~/.cns/master_policy.yaml` ceilings, `tick` watchdogs, conflict adjudication, and Skeptic QA). If you want an interactive human-facing supervisory chat session (`--role program-lead`) to steer multiple concurrent or Sentinel-chained swarms, mirror chat and Dashboard updates, and run zero-token `board watch --wake-on-message` loops, see the [Program Orchestrator Handbook](PROGRAM_ORCHESTRATOR_HANDBOOK.md).

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

### What It Is

The **Metaswarm Master Orchestrator** is SwarmCNS's pure-stdlib outer-loop control plane—available via `epic.py orchestrator` and Chief of Staff MCP tools (`cns_orchestrator_tick`, `cns_adjudicate_conflict`, `cns_skeptic_audit`)—that enforces personal safety ceilings, monitors parallel worktrees, resolves merge order, and audits `done` cards across coding tools.

### What Problem It Solves

In **solo single-session mode**, your local IDE or CLI already supervises its own subagents. Once you scale to **multiple parallel chats, linked `git worktree` checkouts, overnight unattended waves, or a `multi_user` team**, each individual session sees only its own context window—leaving repos vulnerable to unapproved autonomous actions, overlapping merge fights, premature `done` claims, and runaway CI failures.

### Who It Is For

- **Coordinators and Team Leaders** supervising multi-worktree or hierarchical Metaswarm programs across Antigravity, Claude Code, Codex, Grok Build, OpenClaw, Windsurf, or Cline.
- **Chief of Staff operators** running scheduled health watchdogs over MCP and the SwarmCNS Dashboard.
- **Solo builders** opting into automatic Skeptic QA on `done` transitions without full multi-user overhead.

### Key Mental Model & Non-Destructive Defaults

Three structural rules govern the Master Orchestrator:

- **Monotonic Safety Ceilings:** Effective authority is computed as `min_authority(Master, Parent, Project)`. A child repository can tighten rules, **never** widen autonomous power beyond your workstation's `~/.cns/master_policy.yaml`.
- **Recursive Termination at Root Human:** Sub-Metaswarms can escalate upward through parent orchestrator agents with cycle detection and `max_escalation_depth` (default `3`), while **Non-Delegable Root Human Escapes** (`_HUMAN_ONLY_ESCAPE_NAMES`) bypass all agents straight to the Root Human Owner Inbox.
- **Zero Overhead in Default `solo` Mode:** In `team.mode: solo`, `orchestrator.enabled` defaults to `false` (immediate no-op unless you opt in), whereas `team.mode: multi_user` enables conservative defaults automatically.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Scenario | Trigger / Mode | Practical Outcome |
| :--- | :--- | :--- |
| **Solo Opt-In Quality Gate** | `skeptic: { auto_on_done: true }` in a `solo` repo | Keeps `orchestrator.enabled: false` while automatically verifying SHA-256 receipts and acceptance criteria on every `done` transition. |
| **Overlapping Parallel Git Worktrees** | Two feature branches edit shared paths | `orchestrator adjudicate` deterministically ranks merge order using 4 ordered tie-breakers and posts a signed rebase directive—escalating genuine semantic ties. |
| **Hierarchical Sub-Metaswarm Program** | API and UI sub-swarms report to a Program Master repo | Each sub-swarm resolves actions within its ceiling and bubbles higher-risk decisions upward with cycle-safe termination at Root Human. |
| **Unattended / Overnight Chief of Staff Watchdog** | Scheduled `orchestrator tick --apply` or MCP `cns_orchestrator_tick` | Reclaims stale locks, spots defective `done` cards, and auto-pauses the board via circuit breakers on CI failures or tamper alerts. |
| **Strict Workstation / Enterprise Compliance** | `~/.cns/master_policy.yaml` locks down remote repos | Clamps any repo-level widening attempt and refuses `--skip-skeptic` fail-closed (`skip_skeptic_denied`). |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Imagine a Team Leader supervising a hierarchical program with two sub-Metaswarms (`api-sub-orch` and `ui-sub-orch`) under a strict workstation `~/.cns/master_policy.yaml`:

1. **Clamping repo widening automatically:** A child repository sets `scope_change: auto_decide` in `cns/cns_repo_config.yaml`. Running `epic.py orchestrator policy --json` shows the Master Policy clamping `scope_change` right back down to `escalate_and_wait`, logging the clamped override transparently.
2. **Adjudicating two competing worktrees:** Workers on `S2-01` (40 lines changed, earlier claim) and `S2-02` (180 lines changed) both touch `src/shared/types.ts`. Calling `epic.py orchestrator adjudicate --apply --json` applies the four deterministic tie-breakers, awards first merge to `S2-01`, and posts a signed rebase directive to `S2-02` on `.cns-board/`.
3. **Catching a corner-cut `done` card with Skeptic QA:** An agent marks `S2-03` complete without running tests or attaching a real evidence file. `epic.py orchestrator skeptic --apply --by independent-verifier` detects `missing_evidence_files`, reopens `S2-03` to `todo`, and logs a linked `BUG` card.
4. **Tripping the circuit breaker on repeated CI failures:** Overnight, three consecutive CI failures hit `main`. The next `orchestrator tick --apply` triggers `circuit_breaker_pause` (`cns_board.pause_board`), freezes new claims across all sub-Metaswarms, and raises a desktop alert in Dashboard `Board & Swarms` (`🔔 Alerts`) so the human owner wakes up to a safe, paused board rather than compounding broken merges.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Create Your Workstation Master Policy (`~/.cns/master_policy.yaml`)

Create `~/.cns/master_policy.yaml` once on your workstation to cap what *any* repository's orchestrator may do autonomously (override the path in tests or CI via `CNS_MASTER_POLICY_PATH`):

```yaml
# ~/.cns/master_policy.yaml
enabled: true
max_escalation_depth: 3
root_human_handle: alice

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

### Step 2: Configure Repository Policy (or Opt Into Solo Skeptic QA)

Configure repository-level orchestrator roles and action tiers in `cns/cns_repo_config.yaml` (or set `enabled: false` as a 1-switch kill-switch):

```yaml
# cns/cns_repo_config.yaml
orchestrator:
  enabled: true
  leader_type: human                  # human | agent
  leader_id: alice
  escalation_target: human            # human | parent_orchestrator
  max_escalation_depth: 3
  authority_matrix:
    stale_claim_reclaim: decide_and_notify
    worktree_merge_order: auto_decide

# Optional solo or multi-user Skeptic QA configuration
skeptic:
  enabled: true
  auto_on_done: true
  require_evidence_files: true
  require_different_agent: true
  preferred_model: claude-opus
  reopen_on_defect: true
```

### Step 3: Inspect Effective Monotonic Policy & Health

Verify how Master, Parent, and Project policies merge—including any clamped widening attempts:

```sh
# 1. Print effective monotonic policy and any clamped overrides
python3 cns/epic.py orchestrator policy --json

# 2. Quick orchestrator health & defaults check
python3 cns/epic.py orchestrator status --json
```

### Step 4: Run Watchdog Ticks, Conflict Adjudication & Skeptic QA

Run read-only previews first, then apply permitted actions (`--apply`) locally or on a recurring schedule:

```sh
# 1. Emit deterministic Watchdog Action Plan JSON (read-only) vs. apply permitted actions
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator tick --apply --json

# 2. Dry-run worktree conflict adjudication vs. posting a signed rebase directive
python3 cns/epic.py orchestrator adjudicate --json
python3 cns/epic.py orchestrator adjudicate --apply --json

# 3. Inspect or reopen corner-cut done cards (add --solo in solo repos without orchestrator.enabled)
python3 cns/epic.py orchestrator skeptic --solo --json
python3 cns/epic.py orchestrator skeptic --solo --apply --by independent-verifier --json
```

### Step 5: Connect Chief of Staff MCP & Dashboard Alerts

- **Chief of Staff MCP:** Use `cns_orchestrator_tick` (`read` tier, safe across `readonly`, `cos`, and `full` profiles), `cns_adjudicate_conflict`, and `cns_skeptic_audit` (`cos` and `full` profiles; pass `"allow_solo": true` in solo mode), plus prompts `cos_metaswarm_watchdog` and `cos_adjudicate_conflict`.
- **Dashboard (`Board & Swarms`):** Inspect the collapsible **Metaswarm Master Orchestrator** card (`GET /api/orchestrator`) and enable **`🔔 Alerts`** in the header for instant desktop notifications on `PAUSED` or `BLOCKED` Sentinel trips.

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Tool-Agnostic Defaults & 1-Switch Kill-Switch

The Master Orchestrator adds zero overhead when you do not need it and activates safely out of the box when teams collaborate across machines:

| Team Mode (`team.mode`) | Default `orchestrator.enabled` | Behavior |
| :--- | :---: | :--- |
| **`solo`** *(default)* | **`false`** | **Zero overhead.** `orchestrator status` and `orchestrator tick` return immediately without scanning epics or mutating state. Opt in anytime with `orchestrator: {enabled: true}`. |
| **`multi_user`** | **`true`** | Active automatically with conservative defaults (`leader_type: human`, `escalation_target: human`, `max_escalation_depth: 3`, circuit breakers enabled). |

To disable the Master Orchestrator immediately in any repository (1-switch kill-switch), set `enabled: false` in `cns/cns_repo_config.yaml`:

```yaml
# cns/cns_repo_config.yaml
orchestrator:
  enabled: false
```

### Monotonic Master + Parent + Project Policy Inheritance

No remote repository should ever be able to grant itself more autonomous power on your workstation than you personally allow. SwarmCNS computes effective policy using a **strict monotonic meet (`min_authority`)** across three layers, so child configs can only tighten — never widen — authority:

```text
User Master Policy (~/.cns/master_policy.yaml)   [Highest Ceiling]
        │  (child can tighten, NEVER widen)
        ▼
Parent Repo Policy (parent_repo/cns/cns_repo_config.yaml)
        │  (child can tighten, NEVER widen)
        ▼
Project Policy (cns/cns_repo_config.yaml -> orchestrator:)
        │  (unconditional Root Human Escape clamp)
        ▼
Effective Policy (escalate_and_wait < decide_and_notify < auto_decide)
```

### 3-Tier Configurable Authority Matrix

Every orchestrator action falls into one of three ordered authority tiers, letting you choose exactly which routine decisions happen automatically versus which require notification or explicit human approval:

| Tier | Rank | Default Actions | Execution Rule |
| :--- | :---: | :--- | :--- |
| **`auto_decide`** | `2` | `priority_tiebreak`, `stale_claim_reclaim`, `worktree_merge_order`, `skeptic_spot_check`, `resequence_unblocked`, `emit_sentinel` | Executed autonomously by the orchestrator when `--apply` is enabled. |
| **`decide_and_notify`** | `1` | `circuit_breaker_pause`, `regression_bug_card`, `draft_decision_amendment` | Executed cleanly and immediately reported to the Leader / Owner Inbox. |
| **`escalate_and_wait`** | `0` | `semantic_merge_tie`, `scope_change`, `locked_lean_stmt`, `membership_security`, `spend_quota_breach` | Never auto-executed; routed upward via `escalation_target`. |

### Non-Delegable Root Human Escapes

Certain high-stakes security, membership, and destructive actions can **never** be delegated to an agent — even if a Master, Parent, or Project YAML file explicitly sets them to `auto_decide`.

All Root Human Escapes are unconditionally pinned to `escalate_and_wait`, **bypass all intermediate agent sub-leaders** straight to the Root Human Owner Inbox, and remain blocked from MCP in `_HUMAN_ONLY_ESCAPE_NAMES`:

| Escape Category | Non-Delegable Actions |
| :--- | :--- |
| **Community Membership** | `accept-application`, `decline-application`, `team kick`, `team leave` |
| **Trust & Sandbox Overrides** | `trust revoke`, `trust approve`, `allow-unsandboxed`, `--override-quota` |
| **Container & Host Shells** | `sandbox_shell`, `sandbox_run` |
| **Destructive & External Side Effects** | `destructive_delete`, `external_spend`, `external_deploy` |

### Recursive Hierarchical Tree of Swarms & Metaswarms

Large programs can compose multiple sub-Metaswarms into a hierarchy where sub-swarms are led by either humans (`leader_type: human`) or parent orchestrator agents (`leader_type: agent`). Every upward escalation follows a bounded path with cycle detection so nothing loops infinitely:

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

Example sub-Metaswarm configuration routing upward to a parent orchestrator repository:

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

#### Formal Verification & Termination Guarantees

The escalation and delegation rules in `OrchestratorAuthorityMatrix.lean` are machine-checked across `1,296` gate states with `10` public `decide` theorems (`0 sorry`, `0 axiom`):

1. **Kill-switch respected:** `EnabledFlag = false` yields `disabled` (while human-only escapes remain unconditionally denied).
2. **Human-only escapes never delegated:** `IsHumanOnlyEscape = true` is **always** denied (`deny_human_only`) at every depth, policy, and ceiling.
3. **Ceiling-bounded parent resolution:** A parent agent may resolve a child escalation **only** if the action is within the parent's own monotonic effective ceiling (`min_authority(master, parent, project)`).
4. **Automatic upward bubbling:** Any action above the parent's ceiling bubbles upward to the parent's `escalation_target`.
5. **Cycle prevention:** `escalation_chain` visited IDs catch cycles (`A -> B -> A`) immediately and route straight to `root_human`.
6. **Depth termination:** `max_escalation_depth` (default `3`, monotonically bounded) guarantees every chain terminates at `root_human` (`DepthExceeded = true` → `escalate_root_human`).

### Watchdog Tick, Cron, MCP & Dashboard Integration

Run a read-only Watchdog Tick locally or wire it into a recurring scheduler (`cron`, Antigravity `/schedule`, or OpenClaw) to monitor parallel worktrees and catch problems early:

- **MCP Tool (`cns_orchestrator_tick`):** In the `read` tier (safe for `readonly`, `cos`, and `full` profiles; always read-only), returns the Watchdog Action Plan JSON with `<untrusted_peer_content>` fencing in `multi_user` mode.
- **MCP Prompt (`cos_metaswarm_watchdog`):** Bundles the live Watchdog Action Plan and board control state for an executive Chief of Staff check-in.
- **Dashboard (`Board & Swarms`):** Inspect the collapsible **Metaswarm Master Orchestrator** card (`GET /api/orchestrator`: effective policy ceiling, circuit-breaker status, recent adjudications/skeptic checks, and pending `escalate_and_wait` items), and turn on **`🔔 Alerts`** in the header for instant desktop notifications on `PAUSED` or `BLOCKED` Sentinel trips.
- **Executive Chain Watcher:** When chaining 2–3+ Sentinel-linked chats, pair them with an approved read-only **Executive Chain Watcher** (`~10-min` cadence, auto-cancels on final green completion, recorded in `_cns/AUTOMATIONS.md`). See the [Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md#tool-agnostic-launch-prompts-program-orchestrator--chain-watcher).

### Deterministic Worktree Conflict Adjudication

When two parallel worktrees or branches hold overlapping `owns_paths`, `adjudicate_conflict` ranks candidates deterministically using four ordered tie-breakers so merge order is predictable rather than arbitrary:

1. **Dependency order:** If Card B `depends_on` Card A, Card A lands first.
2. **Priority / Severity:** Lower priority integer (`0 < 1 < 2`) or higher severity (`P0 < P1 < P2`) lands first.
3. **Diff blast radius:** Smaller modified line/file diff lands first.
4. **Claim age:** Earlier `claimed_at` timestamp lands first.

If candidates flag `semantic_conflict: true` or tie identically across all four keys, SwarmCNS refuses to guess and escalates `semantic_merge_tie` upward via `escalation_target`.

Via MCP (`cos` and `full` profiles): call `cns_adjudicate_conflict` or fetch the `cos_adjudicate_conflict` prompt.

### Skeptic QA Audit & Circuit-Breaker Auto-Pause

#### Skeptic QA Audit (`epic.py orchestrator skeptic`)

Long swarm runs can suffer from premature `done` claims when an agent forgets to check off acceptance criteria or leaves stale evidence behind. `orchestrator skeptic` audits `done` work cards across the repo for seven quality gates:

- **Fresh SHA-256 evidence:** Non-stale `evidence:` artifacts cross-checked with `scan_repo_stale_evidence` (verifying both presence on disk and `evidence_hashes:` SHA-256 content digests).
- **Completed acceptance:** Non-empty `## Acceptance` criteria with zero unchecked `- [ ]` boxes.
- **Zero open remaining work:** Closed `## Remaining` sections with zero open items or `- [ ]` boxes.
- **Verification record:** Test or verification run signals in `## History`, `## Key facts`, `## Verification`, or `## Evidence` (or verified fresh `evidence:` files).
- **Zero unresolved dependencies:** No open `depends_on` blockers.
- **Real verification receipts & evidence files *(opt-in)*:** Any attached `SwarmCNS Verification Receipt` (written by `epic.py verify <ID> --epic <DIR> -- <CMD...>`) recording a non-zero exit code is flagged (`failed_verification_receipt`). When `skeptic.require_evidence_files: true` is configured (monotonically lockable via Master Policy), prose-only summaries without at least one fresh hashed local `evidence:` artifact are rejected (`missing_evidence_files`).
- **Independent auditor separation *(opt-in)*:** When `skeptic.require_different_agent: true` is configured, flags `self_audit_not_allowed` whenever the skeptic auditor (`--by` / `--skeptic-by`) matches the worker agent that implemented or completed the card (`completed_by` / `agent` / `## History`). Set `skeptic.preferred_model` (or `reviewer_model:` on audit cards) to guide cross-model dispatch.

| Mode / Trigger | Behavior | Configuration / Command |
| :--- | :--- | :--- |
| **Default `solo` mode** | Disabled by default (zero overhead); does **not** run automatically on `done` | Pass `--solo` for on-demand audits, or opt in via `skeptic:` config below |
| **Opt-in automatic on `done` (`solo` or `multi_user`)** | Runs automatically on every `release --status done` / `status done`; reopens defective cards (`SkepticQaError`) when `reopen_on_defect: true` | `skeptic: { auto_on_done: true }` in `cns/cns_repo_config.yaml` (`--skip-skeptic` logs `[SKEPTIC QA SKIPPED]` on repo opt-in, and is **refused fail-closed** with `skip_skeptic_denied` when locked in `~/.cns/master_policy.yaml`) |
| **Explicit CLI / Watchdog / MCP** | Runs on demand across one epic or the entire repo | `epic.py orchestrator skeptic [--solo] [--apply]`, `orchestrator tick [--apply]`, or MCP `cns_skeptic_audit` |

Via MCP (`cos` and `full` profiles): call `cns_skeptic_audit` (pass `"allow_solo": true` in solo mode when `orchestrator.enabled` is `false`).

#### Circuit-Breaker Auto-Pause

During `orchestrator tick --apply`, the orchestrator automatically trips `circuit_breaker_pause` (`cns_board.pause_board`) whenever any configured safety threshold fires:

| Tripwire | Trigger Condition / Default |
| :--- | :--- |
| **Consecutive CI Failures** | `consecutive_ci_failures >= max_consecutive_ci_failures` (default `3`) |
| **Protected-Path Edit** | `protected_path_edits` detected when `protected_path_edit_tripwire: true` |
| **Tamper Alerts** | `tamper_alerts >= max_tamper_alerts` (default `2`) |
| **Claim Stall Timeout** | `stall_timeout_minutes` exceeded on a claimed card (default `60m`) |
| **Blocked Chaining Sentinels** | Any `BLOCKED` Swarm Chaining Sentinel present under `.cns-board/sentinels/` |

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** — Connecting MCP clients (`cns_orchestrator_tick`, `cns_adjudicate_conflict`, `cns_skeptic_audit`)
- **[Program Orchestrator Handbook](PROGRAM_ORCHESTRATOR_HANDBOOK.md)** — Interactive human-facing supervisory chat (`--role program-lead`)
- **[Cross-Model Verification & Skeptic Handbook](CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md)** — Enforcing `Writer != Auditor` across model families
- **[Autonomous Project Lifecycle Handbook](AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)** — End-to-end autonomous execution loops and lifecycle policies
- **[Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md)** — Local worktree coordination, file locks, and Sentinel chains
- **[Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)** — Multi-user isolated Git refs and community admin gates
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** — `OrchestratorAuthorityMatrix.lean` and the 4-layer Verification Pyramid
- **[Security Model](../../SECURITY.md)** · **[SwarmCNS User Guide](../USER_GUIDE.md)** · **[SwarmCNS FAQ](../FAQ.md)** · **[SwarmCNS Vocabulary](../VOCABULARY.md)** · **[Verification Matrix](../VERIFICATION.md)**

[↑ Back to Top](#table-of-contents)
