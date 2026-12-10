# EOS Autonomous Project Lifecycle Handbook (Autopilot v2, Policy Studio, AI Constitution & Causal Rollback)

This handbook is the complete operational guide to **EOS `v1.9.0`–`v1.9.1`'s Autonomous Project Lifecycle** — covering bounded **Autopilot v2 (`3A–3D`)**, the **3-Choice Policy Studio (`eos/mandates.yaml`)**, the **Default EOS AI Constitution (`Layer 0.5`)**, **Causal Decision Rollback Sagas (`DEC-*`)**, the **`L0..L4` Self-Improvement Envelope**, **Closed-Loop Control-Loop Authority**, **Policy-Sandboxed Methodologies (`garrytan/gstack` MIT interop)**, **Destructive-Command Guard & `/freeze` (`eos guard`)**, **mechanical `review_contract` release gates**, **`wait-human`/`resume-human` Permission Gates**, and **Reversible Card Archive/Trash**. It is written for solo builders, team leads, and platform engineers running governed autonomous software or knowledge factories — while keeping **strict Non-Autopilot Zero-Tax defaults** intact when governance is not enabled.

## Table of Contents

1. [Non-Autopilot Zero-Tax Default vs. Opt-In Governance](#1-non-autopilot-zero-tax-default-vs-opt-in-governance)
2. [Default EOS AI Constitution (`Layer 0.5`) & Precedence Stack](#2-default-eos-ai-constitution-layer-05--precedence-stack)
3. [3-Choice Policy Studio (`eos/mandates.yaml`), 8 Dials & Shadow Mode](#3-3-choice-policy-studio-eosmandatesyaml-8-dials--shadow-mode)
4. [Autopilot v2 (`3A–3D`), 4-Phase Journal & Guarded Auto-PR](#4-autopilot-v2-3a3d-4-phase-journal--guarded-auto-pr)
5. [Blocking Decisions (`DEC-*`), Causal Rollback Sagas & Human-Commit Guard](#5-blocking-decisions-dec--causal-rollback-sagas--human-commit-guard)
6. [`L0..L4` Self-Improvement Envelope & Closed-Loop Authority](#6-l0l4-self-improvement-envelope--closed-loop-authority)
7. [Policy-Sandboxed Methodologies, `$0` Skill Router & `wait-human` Gates](#7-policy-sandboxed-methodologies-0-skill-router--wait-human-gates)
8. [Reversible Card Archive, Trash Bin & `DOC-19` Hygiene](#8-reversible-card-archive-trash-bin--doc-19-hygiene)
9. [Related Documentation](#9-related-documentation)

---

## 1. Non-Autopilot Zero-Tax Default vs. Opt-In Governance

EOS enforces a strict **Non-Autopilot Zero-Tax invariant**: if you use EOS strictly for manual coding, solo sessions, or standard multi-IDE swarms without configuring `eos/mandates.yaml`, `governance:` in `eos/eos_repo_config.yaml`, or `--with-module autopilot`, you incur **zero UI clutter, zero `DOC-19` warnings, and zero blocking prompts**.

- **Zero overhead by default:** Standard `claim`, `release`, `ready`, `doctor`, and the Dashboard run without governance banners or policy modals when governance is unconfigured (`is_governance_configured()` returns `False`).
- **Silent-when-unconfigured `DOC-19`:** Doctor check `DOC-19` verifies governance hygiene, `PRIV-05` private-department isolation, `0o600` ledger permissions, and orphaned Autopilot crash journals — emitting zero findings on standard Non-Autopilot repositories.
- **Instant opt-in via `/eos-govern` or CLI:** Activate governance whenever you want bounded autonomous execution, Shadow Policy simulation, or formal `DEC-*` decision locks via the `/eos-govern` slash command or the `epic.py mandate` (policy/constitution) and `epic.py decide` (`DEC-*` ledger/rollback) CLI subcommands.

```sh
# Inspect live governance state (shows silent/unconfigured on standard repos)
python3 eos/epic.py mandate show --json

# Check Doctor governance & ledger hygiene (silent when unconfigured)
python3 eos/epic.py doctor --strict
```

[↑ Back to Top](#table-of-contents)

---

## 2. Default EOS AI Constitution (`Layer 0.5`) & Precedence Stack

Every governed repository sits under an immutable five-layer authority hierarchy (`framework/eos_mandates.py`). The **Default EOS AI Constitution (`Layer 0.5`)** provides five universal principles grounded in *Core Principles of AI for Good (`PD1–PD5`)*, *Logical Foundations for Ethical AI*, and *Constitutional AI: Harmlessness from AI Feedback*.

| Layer | File / Authority Source | Who Can Modify | What It Governs |
| :--- | :--- | :--- | :--- |
| **`Layer 0`** | Immutable Python gates (`eos_v19_gates.py`, `eos_mandates.py`) & Lean 4 proofs | Human repo maintainers via code review | `HUMAN_ONLY_ESCAPE_TOOLS`, symlink containment, TOCTOU digests, `PRIV-05` |
| **`Layer 0.5`** | Default EOS AI Constitution + optional `eos/constitution.yaml` | **Human owners only** (preserved on `--upgrade`; **unconditionally immutable to agents**) | Articles I–V, Legal & Ethical Fair-Competition Clause, non-weakening floor |
| **`Layer 1`** | `~/.eos/master_policy.yaml` | Local human operator | Machine-wide monotonic ceilings across all repositories (`daily_cap_usd`, `auto_pr`, `allow:`/`deny:`) |
| **`Layer 2`** | `eos/mandates.yaml` & `eos/sops/*.yaml` | Human owner activation (`--confirm` + `expected_sha256` + `expected_epoch`) | Declarative AST policy rules, 8 operational dials, Shadow/Enforced mode, dispute ladder |
| **`Layer 3`** | `.eos-local/mandate_overrides.json` (`0o600`) | Human owner (`eos mandate steer`) | Time-bounded TTL steering directives (`allow_once`, `hold`, `deny`, `bypass`) |

### The Five Constitutional Articles

| Article | Title | Core Guarantee |
| :--- | :--- | :--- |
| **Article I** | **Beneficial Impact & Non-Harm** *(with Explicit Legal & Ethical Fair-Competition Clause)* | Prevents physical, legal, financial, privacy, or security harm while **explicitly affirming** bold product building, honest competitive benchmarking, and authorized defensive security auditing or red-team testing of your own systems. |
| **Article II** | **Rights, Dignity, Privacy & Fairness** | Enforces PII minimization, secret isolation, two-tier public/private intake boundaries, and fair, non-discriminatory triage. |
| **Article III** | **Epistemic Humility & Honesty** | Requires observed evidence and fresh `HEAD` verification receipts before claiming success; prohibits fabricated hashes, benchmarks, or silent fallbacks. |
| **Article IV** | **Human Agency & Partnership in Dilemmas** | Preserves informed human authority over consequential actions (merges, live sends, spend, deletes, policy widening), surfaces tradeoffs, and enforces causal reversibility. |
| **Article V** | **Safety-Bounded Self-Improvement & Logical Consistency** | Prohibits autonomous agents from weakening Articles I–IV, relaxing `## Acceptance` criteria, or promoting themselves across `L0..L4` tiers. |

### Extending the Constitution (`eos/constitution.yaml`)

Human owners can add custom project clauses in `eos/constitution.yaml` (and optionally pin its SHA-256 in `~/.eos/master_policy.yaml` via `pinned_constitution_sha256`). Extensions are **strictly additive**: `eos/constitution.yaml` is preserved across `scripts/install.py --upgrade` and rejects any attempt to set `immutable_to_agents: false`, disable `fair_competition_clause`, or drop Articles I–V.

```sh
# Print the effective Layer 0.5 Constitution (built-in + repo extensions)
python3 eos/epic.py mandate constitution --json
```

[↑ Back to Top](#table-of-contents)

---

## 3. 3-Choice Policy Studio (`eos/mandates.yaml`), 8 Dials & Shadow Mode

EOS replaces ad-hoc prompt rules with a **3-Choice Policy Studio** backed by `framework/eos_mandates.py` and the Dashboard **Governance / Mandates** panel:

1. **Choose a Preset Template:** Pick from **`9` built-in governance mandate templates** (`framework/eos_templates/mandates/`) including `solo-builder`, `full-team-engineering`, `oss-maintainer-community`, `community-support`, `docs-knowledge-factory`, `executive-private-backoffice`, `research-formal-methods`, `security-appsec`, and `sre-operations`.
2. **Customize Rules & the 8 Operational Dials:** Tune rules using a **pure declarative predicate AST** (supporting `eq`, `ne`, `gt`, `lt`, `gte`, `lte`, `in`, `contains`, `prefix`, `glob`, and `any`/`all`/`not` combinators — **zero `eval()` and zero user-supplied regexes** to prevent ReDoS) alongside 8 monotonic dials.
3. **Simulate in Shadow Mode, Then Activate:** Test candidate policies offline against historical scenarios (`eos mandate simulate`) or observe Shadow Mode verdicts in `.eos-local/shadow_audit.jsonl` (`0o600`) before activating live enforcement.

### The 8 Monotonic Governance Dials

| Dial Key | Default Ceiling | Purpose |
| :--- | :--- | :--- |
| **`daily_cap_usd`** | `25.0` | Maximum daily LLM/runner USD spend across the repository |
| **`spend_cap_hourly_usd`** | `8.0` | Rolling hourly USD spend ceiling (always clamped `<= daily_cap_usd`) |
| **`max_workers`** | `2`–`1000` (template-clamped) | Maximum concurrent Autopilot workers |
| **`max_waves`** | `1`–`20` (template-clamped) | Maximum sequential multi-wave dispatch depth |
| **`max_self_heal_retries`** | `2` (hard cap `10` per epic / 24h) | Bounded retries on failing local verification |
| **`max_runner_invocations_per_hour`** | `12` (max `120`) | Non-USD invocation rate fuse preventing `$0` local runner loops |
| **`max_reflex_wakes_per_minute`** | `3` (max `60`) | Reactive reflex wake burst ceiling |
| **`auto_pr`** | `"off"` (or `"draft"`) | Controls guarded Draft PR opening (`off < draft`) |

### `mandate_epoch`, 50-Epoch Snapshot Ring & TTL Steering

- **Monotonic `mandate_epoch` & TOCTOU Activation:** Activating a new policy (`eos mandate activate`) requires `--expected-epoch`, `--expected-sha256`, and `--confirm`. It increments `mandate_epoch`, invalidating any mid-flight Autopilot run started under an older policy epoch.
- **50-Epoch Snapshot Ring (`.eos-local/policy_snapshots/`):** Every activation archives the previous policy into a bounded 50-epoch snapshot ring (`MAX_POLICY_SNAPSHOTS = 50`) so operators can inspect diffs or restore prior policy epochs cleanly.
- **TTL Steering (`eos mandate steer`):** Temporary human overrides expire automatically (defaulting on expiry to `hold_until_human_resume`) and are strictly blocked from MCP or autonomous agent calls via `HUMAN_ONLY_ESCAPE_TOOLS`.

```sh
# 1. List all 9 mandate templates and lint a custom mandates file
python3 eos/epic.py mandate templates --json
python3 eos/epic.py mandate lint --file eos/mandates.yaml --json

# 2. Simulate rules against scenarios before enforcing
python3 eos/epic.py mandate simulate --file eos/mandates.yaml --json

# 3. Activate with TOCTOU epoch & SHA-256 verification (human CLI only)
python3 eos/epic.py mandate activate --file eos/mandates.yaml --expected-epoch 0 --expected-sha256 <sha256> --confirm --actor owner --reason "Enable Shadow Policy Studio"
```

[↑ Back to Top](#table-of-contents)

---

## 4. Autopilot v2 (`3A–3D`), 4-Phase Journal & Guarded Auto-PR

Autopilot v2 (`framework/eos_autopilot_kernel.py` + optional `modules/autopilot/`) transforms `eos dispatch` into a crash-recoverable, multi-wave execution loop with zero phantom wins (`EOSAutopilotSelfHealLoop.tla`):

### Stages `3A–3D` & Anti-Churn Breakers

| Stage | Capability | Mechanical Guardrails |
| :--- | :--- | :--- |
| **`3A` Bounded Self-Heal** | Automatic retry when local tests fail inside an isolated worktree | Normalized failure signature deduplication, **monotonic test progress** (`failed_new <= failed_prev` and `passed_new >= passed_prev`), 3-wave inverse-patch churn detector (`wave_history.json`), `max_self_heal_retries` (`2` default, `10` per epic / 24h), gated by `SelfHealRetryGateMatrix.lean` |
| **`3B` Multi-Wave DAG & Watchdog** | Sequential DAG wave execution with `60s` heartbeats & crash recovery | Startup `reconcile_autopilot_crash_journal()`, `EOS_RUN_TOKEN` process-group tracking, live polling of `mandate_epoch` / `rollback_fence` / `autopilot_frozen`, `200ms` post-kill mtime quiet verification |
| **`3C` Canary, Cooloff & Diff Breakers** | Progressive rollout and blast-radius protection | **Diff-size breakers** (`max_card_files = 25`, `max_card_loc = 1500`), **Canary mode** (`max_workers = 1`, `max_waves = 1` until `autopilot canary-unlock`), and **Consecutive-Rollback Cooloff** (`auto_pr = off`, `max_waves = 1`, `demoted_arbiter_to_human`) |
| **`3D` Guarded Auto-PR** | Optional Draft PR opening via `eos_remote_transport.py` | Gated by `AutoPrGateMatrix.lean`: requires opt-in, `push_policy != "no_push"`, `eos/autopilot/` branch prefix, clean secret-diff scan, fresh `HEAD` receipt + Cross-Model `PASS`, physical PR rate fuse, and **Draft-only human merge wall** |

### The 4-Phase Journal (`No Exit-0 Phantom Wins`)

Every dispatched run writes atomically to `0o600` `.eos-local/autopilot_journal.json`. A runner returning exit code `0` **never** marks a card `done` directly:

1. `CLAIMED` → `RUNNING`: Budget reservation (`DEFAULT_RUN_RESERVATION_USD = $0.50` per slot) and worktree lock verified before spawning.
2. `RUNNING` → `VERIFYING_LOCAL`: Runner exits cleanly (`0`) and must produce a non-empty in-scope diff within `max_card_files` / `max_card_loc`.
3. `VERIFYING_LOCAL` → `CROSS_MODEL_AUDITING`: Fresh `HEAD`-pinned verification receipt is checked, followed by Cross-Model `@verifier` audit (`max_verifier_rounds = 2`).
4. `PR_OPENED` / `DONE` (or `REWOUND_TODO` / `HELD`): Terminal transition only after all gates pass; otherwise `eos rewind` archives the patch and restores the worktree cleanly.

```sh
# 1. Inspect Autopilot v2 status, freeze state, and canary state
python3 eos/epic.py autopilot status --json

# 2. Preview multi-wave self-heal & guarded Draft PR gates without executing
python3 eos/epic.py dispatch --epic specs/EPIC_001_APP --multi-wave --max-waves 3 --verify-cmd "python3 -m pytest -q" --self-heal --auto-pr --dry-run --json

# 3. Freeze or unlock Autopilot canary cleanly from human CLI
python3 eos/epic.py autopilot freeze --actor owner --reason "Hold overnight dispatch"
python3 eos/epic.py autopilot canary-unlock --actor owner --reason "Verified wave 1"
```

[↑ Back to Top](#table-of-contents)

---

## 5. Blocking Decisions (`DEC-*`), Causal Rollback Sagas & Human-Commit Guard

When an agent hits a true architectural, financial, or policy dilemma, it registers a blocking **`DEC-*` decision** (`eos decide register`). `DecisionBlockGateMatrix.lean` and `EOSPolicyEpochDecisionBlock.tla` enforce **unconditional blocking**: no card referencing a pending `DEC-*` can be claimed or dispatched until resolved (`eos decide resolve`), optionally saving the settled ruling as a reusable rule (`--save-rule`).

### Causal Decision Rollback Saga (`eos decide rollback`)

If a previously resolved decision turns out to be wrong, **Causal Decision Rollback** unwinds the downstream blast radius safely without rewriting shared history:

1. **Dry-Run Preview & `--confirm-sha`:** Running `eos decide rollback <DEC-ID> --dry-run` computes the exact downstream card lineage, affected branches/PRs, and a canonical **TOCTOU `--confirm-sha`** digest. Live execution requires matching `--confirm-sha`.
2. **Human-Commit Guard:** If any affected card contains commits authored by a human after the decision, the planner **blocks automatic revert** and flags `human_commit_conflicts` for manual review.
3. **Diamond-Dependency Preservation:** When a downstream card depends on *both* the rolled-back decision and another *kept* decision (`diamond_conflicts`), EOS preserves the kept ancestor context rather than wiping it.
4. **Non-Destructive `main` Revert + Quarantined Auto-PRs:** Completed commits on `main` use non-destructive `git revert` (never `git reset --hard` or force-push), open Autopilot PRs are quarantined via `quarantine_rolled_back_pr()`, `ResultsLedger` stamps `tombstoned_by_rollback`, and `rollback_fence` freezes new dispatches until resolved.

```sh
# 1. Register and list blocking decisions
python3 eos/epic.py decide register DEC-042 --title "Choose OAuth token storage" --epic specs/EPIC_001_APP --blocked-cards S2-01
python3 eos/epic.py decide list --status pending --json

# 2. Preview causal rollback blast radius & TOCTOU confirm SHA
python3 eos/epic.py decide rollback DEC-042 --dry-run --reason "Switch to hardware-backed keychain" --json

# 3. Execute verified causal rollback (human CLI only)
python3 eos/epic.py decide rollback DEC-042 --confirm-sha <preview_sha> --actor owner --reason "Switch to hardware-backed keychain"
```

[↑ Back to Top](#table-of-contents)

---

## 6. `L0..L4` Self-Improvement Envelope & Closed-Loop Authority

EOS governs what autonomous agents can propose or modify using a strict 5-tier **`L0..L4` Self-Improvement Envelope** (`eos_mandates.check_change_against_envelope()`, verified by `PolicyAmendmentGateMatrix.lean`):

| Tier | Scope | Agent Write Authority |
| :--- | :--- | :--- |
| **`L0`** | Constitutional files (`eos/constitution.yaml`), `master_policy.yaml`, `eos_v19_gates.py`, `eos_mandates.py`, `formal/lean/`, `formal/tla/`, `.git/` | **Unconditionally frozen** (`deny` — never editable by agents) |
| **`L1`** | Application source code, tests, modules (`src/`, `app/`, `tests/`, `modules/`) | **Allowed** within active card `owns_paths` and safety gates |
| **`L2`** | Policy proposals, templates, skill definitions (`.eos-local/policy_proposals.json`, `framework/eos_templates/`) | **Proposal-only** (`eos mandate propose-amendment`; cannot self-activate) |
| **`L3`** | Specs, backlog cards, docs (`specs/`, `_eos/`, `docs/`, `README.md`) | **Bounded** by card ownership and `## Acceptance` immutability |
| **`L4`** | Live policy (`eos/mandates.yaml`, `.eos-local/policy_snapshots/`, `autopilot_freeze.json`) | **Human-only activation** (zero agent self-promotion across tiers) |

### Closed-Loop Control-Loop Authority (`framework/eos_control_loops.py`)

When multiple supervisors coexist — such as an Antigravity `/swarm` coordinator, `eos dispatch` Autopilot, `eos reflex`, and an outer-loop Program Orchestrator — `detect_active_topology()`, `detect_cyclic_dispatch_deadlock()`, and `evaluate_control_loop_authority_gate()` (`ControlLoopAuthorityGateMatrix.lean`) prevent **dual-control tug-of-war** and cyclic wake deadlocks by enforcing **single-owner authority per epic/card** with deterministic event routing.

```sh
# Check whether proposed file edits violate L0..L4 self-improvement boundaries
python3 eos/epic.py mandate check-change --paths src/auth.py eos/mandates.yaml --tier L1 --json
```

[↑ Back to Top](#table-of-contents)

---

## 7. Policy-Sandboxed Methodologies, `$0` Skill Router & `wait-human` Gates

### Policy-Sandboxed Methodologies (`framework/eos_methodologies.py`)

External or community skills cannot smuggle permissions past EOS's governance layer. `build_skill_sandbox_envelope()` and `evaluate_skill_policy_sandbox_gate()` (`SkillPolicySandboxGateMatrix.lean`) clamp every skill (including locally installed `garrytan/gstack` skills with MIT attribution) into a least-privilege sandbox bounded by `L0..L4` and `HUMAN_ONLY_ESCAPE_TOOLS`. Meanwhile, `recommend_methodologies()` provides a **`$0` deterministic skill router** suggesting fitting EOS templates/blueprints (such as `crucible`, `rigorous-design-loop`, `profile-guided-speedup`, or `knowledge-curator-loop`) from card context with zero LLM calls, `eos guard check-cmd` + `eos guard freeze <path>` (`DestructiveGuardGateMatrix.lean`) guard shell commands and lock single-directory edits, and optional `review_contract:` gates ensure required specialist reviews complete before `epic.py release`.

### `wait-human` / `resume-human` Gates & Capability Preflight (`framework/eos_human_wait.py`)

Long-running workflows frequently pause for human approvals, API keys, or manual QA (`wait-human`). Without dedicated accounting, Autopilot and `reclaim` would mistake a human wait for a stalled agent or a card budget timeout:

- **Paused Budget Clocks & Reclaim Exemption:** Calling `eos wait-human <CARD>` (or MCP `eos_request_human_permission`) pauses wall-minute budget counters (`compute_effective_wall_minutes()`), exempts the card from idle `reclaim` (`is_human_wait_exempt_from_reclaim()`), and honors `HumanWaitGateMatrix.lean` and optional reminder thresholds (`--threshold-minutes`).
- **Capability Preflight (`CapabilityPreflightGateMatrix.lean`):** Before dispatching a card, `check_card_capability_preflight()` verifies required environment variables, tools, and credentials are present up front so workers fail fast cleanly instead of burning tokens halfway through.

```sh
# Pause a card waiting on human approval/credentials without tripping stall reclaim
python3 eos/epic.py wait-human S1-01 --epic specs/EPIC_001_APP --kind permission --reason "Need staging API secret" --threshold-minutes 120

# Resume once the human completes the gated step
python3 eos/epic.py resume-human S1-01 --epic specs/EPIC_001_APP --actor owner --note "Secret provisioned in .env.staging"
```

[↑ Back to Top](#table-of-contents)

---

## 8. Reversible Card Archive, Trash Bin & `DOC-19` Hygiene

EOS `v1.9.0` replaces risky manual file deletions with a **reversible 2-step lifecycle** (`framework/eos_card_lifecycle.py`, `CardArchiveTrashGateMatrix.lean`):

- **Archive & Unarchive (`_eos/archive/`):** Move dormant or superseded cards out of active Kanban lanes with `eos archive <CARD>` and restore them anytime with `eos unarchive <CARD>`.
- **Trash & Restore (`_eos/trash/`):** Move unwanted cards into a reversible Trash Bin with `eos trash <CARD>` and undo mistakes with `eos restore <CARD>`.
- **Human-Only Permanent Purge:** `eos purge <CARD...> --confirm-purge` is strictly gated to local human CLI (`eos_trash_purge` is permanently blocked in `HUMAN_ONLY_ESCAPE_TOOLS` across all MCP profiles), ensuring no autonomous agent can ever permanently destroy project history.

```sh
# Archive or trash a card reversibly, then restore or unarchive if needed
python3 eos/epic.py archive S1-05 --epic specs/EPIC_001_APP --actor owner --reason "Deferred to next quarter"
python3 eos/epic.py unarchive S1-05 --epic specs/EPIC_001_APP --actor owner
python3 eos/epic.py trash S1-06 --epic specs/EPIC_001_APP --actor owner --reason "Duplicate request"
python3 eos/epic.py restore S1-06 --epic specs/EPIC_001_APP --actor owner
```

[↑ Back to Top](#table-of-contents)

---

## 9. Related Documentation

- **[Autopilot Safety Kernel, Reflexes & ACP Handbook](AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)** — Layer-1 capability profiles, Green/Amber/Orange/Red budget pacing, `$0` reflexes, and `<= 5s` kill-switch details.
- **[Community & Support Control Plane Handbook](COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md)** — Two-Tier GitHub + `support@epicos.dev` back office, Owner Email-to-CoS, `launchd`, and loopback HTTP MCP.
- **[Git-Native Knowledge Factory Handbook](KNOWLEDGE_FACTORY_HANDBOOK.md)** — `KFL` cards, `O(N)` GraphRAG `eos recall`, and cross-repo dependencies.
- **[Security Model](../../SECURITY.md)** — Threat model, `Layer 0.5` Constitution, and `HUMAN_ONLY_ESCAPE_TOOLS`.
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** — All 57 Lean 4 modules (`471` public theorems) and 9 TLA+ models (`18` configs).

[↑ Back to Top](#table-of-contents)
