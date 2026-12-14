# SwarmCNS™ Autonomous Project Lifecycle Handbook (Autopilot v2, Policy Studio, AI Constitution & Causal Rollback)

Govern autonomous software and knowledge factories safely with **Constitutional Autopilot v2**: an agent-immutable **Default SwarmCNS AI Constitution (`Layer 0.5`)**, the **3-Choice Policy Studio (`cns/mandates.yaml`)**, **8 monotonic safety dials**, **Causal Decision Rollback (`DEC-*`)**, **`wait-human` gates**, and **reversible card archive/trash**. Designed for both team leads adopting bounded autonomous execution and engineers configuring formal `L0..L4` governance boundaries, SwarmCNS preserves a **strict Non-Autopilot Zero-Tax default** when governance is not enabled.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

Most autonomous agent setups force an awkward tradeoff: either leave agents unconstrained with brittle prompt instructions, or bury developers under custom approval scripts before they can ship a single line of code. **Constitutional Autopilot v2** replaces ad-hoc prompts with four plain-English building blocks that stay **completely silent until you opt in**:

- **Non-Autopilot Zero-Tax Default:** If you never configure `cns/mandates.yaml`, `governance:` in `cns/cns_repo_config.yaml`, or `--with-module autopilot`, SwarmCNS runs with zero governance modals, zero `DOC-19` warnings, and zero extra prompts.
- **Default SwarmCNS AI Constitution (`Layer 0.5`):** Five permanent baseline principles — covering beneficial impact (with an explicit Legal & Ethical Fair-Competition Clause), privacy/dignity, epistemic honesty, human agency in dilemmas, and bounded self-improvement — that **agents can never edit or weaken**.
- **3-Choice Policy Studio (`cns/mandates.yaml`):** Instead of writing complex policy code from scratch, you (1) pick one of **9 built-in mandate templates**, (2) tune **8 monotonic operational dials** (daily/hourly USD caps, max workers/waves, retry/rate fuses, and Draft PR gates) using a regex-free predicate AST, and (3) test safely in **Shadow Mode** before activating live enforcement.
- **Causal Decision Rollback (`DEC-*`):** When an earlier architectural or product choice turns out to be wrong, SwarmCNS traces the exact downstream card lineage, guards against overwriting human-authored commits, preserves unrelated kept branches, and unwinds affected work cleanly via non-destructive `git revert`.

> [!TIP]
> **Cost & Model Efficiency:** When running multi-wave Autopilot v2 loops, pair these governance boundaries with the **Smart 3-Tier Model Routing** strategy in the [Autopilot Safety Kernel, Reflexes & ACP Handbook](AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md#1-executive-summary) — `$0` `cns reflex` pre-filtering, local or cost-optimized models for continuous loops (your choice), and frontier models reserved for `/cns-design` and cross-model `@verifier` audits.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Role or Scenario | Trigger Event | How Autonomous Project Lifecycle Helps | Practical Outcome |
| :--- | :--- | :--- | :--- |
| **Solo Builder Running Overnight Waves** | Multi-card sprint queued in `_cns/` | Picks `solo-builder` mandate preset, sets `daily_cap_usd` and `auto_pr: draft`, runs `dispatch --multi-wave --self-heal` | Workers never self-merge PRs (`draft` wall), self-heal retries stay strictly monotonic, and dirty failures rewind cleanly |
| **Engineering Lead Governing Multi-IDE Swarms** | Parallel `/swarm`, Autopilot, and reflex loops risk colliding on the same epic | Enforces `cns_control_loops.py` single-owner authority and `L0..L4` self-improvement envelope | Zero dual-control tug-of-war; agents can propose amendments (`L2`) without ever self-activating `L4` rules |
| **Architect Reversing a Costly Decision** | A settled `DEC-*` design choice causes scaling or security issues downstream | Runs `cns decide rollback <DEC-ID> --dry-run` -> `--confirm-sha` | Non-destructive `git revert` unwinds downstream commits, blocks automatically if human commits collide, and tombstones the dead path in `ResultsLedger` |
| **Security & Compliance Teams** | Agents pausing for secrets/approvals or deleting stale backlog cards | Uses `wait-human` / `resume-human` plus reversible `_cns/archive/` and `_cns/trash/` | Budget clocks pause during human waits (`reclaim`-exempt), and only a local human CLI can run `--confirm-purge` |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

### Story: Policy Studio, Blocking `DEC-042` & Causal Rollback

1. **Zero-Tax Start & Preset Selection:** An engineering lead enables governance with `/cns-govern`, previews the `Layer 0.5` Constitution (`cns mandate constitution`), and starts from the `full-team-engineering` preset (`daily_cap_usd: 25.0`, `max_self_heal_retries: 2`, `auto_pr: "draft"`). She runs `cns mandate simulate` and lets Shadow Mode log verdicts to `.cns-local/shadow_audit.jsonl` before activating with TOCTOU `--expected-epoch 0 --expected-sha256 ... --confirm`.
2. **Autopilot v2 4-Phase Journal (`CLAIMED` -> `CROSS_MODEL_AUDITING`):** A multi-wave dispatch claims `S2-01` (`$0.50` reservation), passes local pytest verification (`VERIFYING_LOCAL`), and clears independent Cross-Model `@verifier` audit (`max_verifier_rounds = 2`) before opening a **Draft PR**.
3. **Blocking Decision & `wait-human`:** On `S2-02`, the worker encounters an unchosen token-storage strategy and registers `DEC-042` (*"Choose OAuth token storage"*). `DecisionBlockGateMatrix.lean` blocks downstream claims until the lead resolves `DEC-042` (`cns decide resolve`) and provisions a staging secret (`cns wait-human S2-02` -> `cns resume-human S2-02`).
4. **Causal Rollback Saga:** Two days later, load tests show the chosen store bottlenecks under concurrency. She runs `cns decide rollback DEC-042 --dry-run`, inspects the blast radius and `human_commit_conflicts` check, and executes `--confirm-sha <preview_sha>`. SwarmCNS non-destructively reverts affected commits on `main`, quarantines open Autopilot PRs, stamps `tombstoned_by_rollback` in `ResultsLedger`, and engages `rollback_fence` until the replacement decision lands.

```text
[Autopilot Journal] S2-01: CLAIMED -> RUNNING -> VERIFYING_LOCAL -> CROSS_MODEL_AUDITING -> PR_OPENED (Draft)
[DEC-042 Blocked] S2-02 paused via `wait-human` (budget clock frozen, reclaim-exempt)
[Causal Rollback] `cns decide rollback DEC-042 --dry-run` -> 2 cards affected, 0 human commit conflicts, diamond kept -> reverted safely via `git revert`
```

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Inspect Zero-Tax Status & `Layer 0.5` Constitution

Confirm baseline governance state and inspect the built-in Constitutional Articles:

```sh
# 1. Inspect live governance state (shows silent/unconfigured on standard repos)
python3 cns/epic.py mandate show --json

# 2. Check Doctor governance & ledger hygiene (silent when unconfigured)
python3 cns/epic.py doctor --strict

# 3. Print the effective Layer 0.5 Constitution (built-in + repo extensions)
python3 cns/epic.py mandate constitution --json
```

### Step 2: Choose, Lint & Simulate a Policy Preset (Shadow Mode)

Pick one of the 9 mandate templates, customize rules or dials, and test against historical scenarios before enforcing:

```sh
# 1. List all 9 mandate templates and lint a custom mandates file
python3 cns/epic.py mandate templates --json
python3 cns/epic.py mandate lint --file cns/mandates.yaml --json

# 2. Simulate rules against scenarios before enforcing
python3 cns/epic.py mandate simulate --file cns/mandates.yaml --scenarios scenarios.json --json
```

### Step 3: Activate Policy with TOCTOU Epoch & Digest Verification

Activate `cns/mandates.yaml` from the local human CLI (incrementing `mandate_epoch` and archiving the prior policy to the 50-epoch snapshot ring):

```sh
# Activate with TOCTOU epoch & SHA-256 verification (human CLI only)
python3 cns/epic.py mandate activate --file cns/mandates.yaml --expected-epoch 0 --expected-sha256 <sha256> --confirm --actor owner --reason "Enable Shadow Policy Studio"
```

### Step 4: Run Autopilot v2 (`3A–3D`) & Manage Canary / Freeze Controls

Preview multi-wave self-heal and Draft PR gates with `--dry-run`, and freeze or unlock Canary mode cleanly:

```sh
# 1. Inspect Autopilot v2 status, freeze state, and canary state
python3 cns/epic.py autopilot status --json

# 2. Preview multi-wave self-heal & guarded Draft PR gates without executing
python3 cns/epic.py dispatch --epic specs/EPIC_001_APP --multi-wave --max-waves 3 --verify-cmd "python3 -m pytest -q" --self-heal --auto-pr --dry-run --json

# 3. Freeze or unlock Autopilot canary cleanly from human CLI
python3 cns/epic.py autopilot freeze --actor owner --reason "Hold overnight dispatch"
python3 cns/epic.py autopilot canary-unlock --actor owner --reason "Verified wave 1"
```

### Step 5: Handle `DEC-*` Decisions, `wait-human` Gates & Causal Rollback

Register blocking decisions, pause wall clocks during human waits, and run dry-run verified Causal Rollbacks:

```sh
# 1. Register and list blocking decisions
python3 cns/epic.py decide register DEC-042 --title "Choose OAuth token storage" --epic specs/EPIC_001_APP --blocked-cards S2-01
python3 cns/epic.py decide list --status pending --json

# 2. Pause a card waiting on human approval/credentials without tripping stall reclaim
python3 cns/epic.py wait-human S1-01 --epic specs/EPIC_001_APP --kind permission --reason "Need staging API secret" --threshold-minutes 120
python3 cns/epic.py resume-human S1-01 --epic specs/EPIC_001_APP --actor owner --note "Secret provisioned in .env.staging"

# 3. Preview causal rollback blast radius & TOCTOU confirm SHA, then execute
python3 cns/epic.py decide rollback DEC-042 --dry-run --reason "Switch to hardware-backed keychain" --json
python3 cns/epic.py decide rollback DEC-042 --confirm-sha <preview_sha> --actor owner --reason "Switch to hardware-backed keychain"
```

### Step 6: Archive, Trash & Restore Cards Safely

Use SwarmCNS's reversible 2-step lifecycle instead of manual file deletions, and check `L0..L4` boundaries before agent proposals:

```sh
# 1. Check whether proposed file edits violate L0..L4 self-improvement boundaries
python3 cns/epic.py mandate check-change --paths src/auth.py cns/mandates.yaml --tier L1 --json

# 2. Archive or trash a card reversibly, then restore or unarchive if needed
python3 cns/epic.py archive S1-05 --epic specs/EPIC_001_APP --actor owner --reason "Deferred to next quarter"
python3 cns/epic.py unarchive S1-05 --epic specs/EPIC_001_APP --actor owner
python3 cns/epic.py trash S1-06 --epic specs/EPIC_001_APP --actor owner --reason "Duplicate request"
python3 cns/epic.py restore S1-06 --epic specs/EPIC_001_APP --actor owner
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Non-Autopilot Zero-Tax Default & `DOC-19` Hygiene

SwarmCNS enforces a strict **Non-Autopilot Zero-Tax invariant**: if you use SwarmCNS strictly for manual coding, solo sessions, or standard multi-IDE swarms without configuring `cns/mandates.yaml`, `governance:` in `cns/cns_repo_config.yaml`, or `--with-module autopilot`, you incur **zero UI clutter, zero `DOC-19` warnings, and zero blocking prompts**.

- **Zero overhead by default:** Standard `claim`, `release`, `ready`, `doctor`, and the Dashboard run without governance banners or policy modals when governance is unconfigured (`is_governance_configured()` returns `False`).
- **Silent-when-unconfigured `DOC-19`:** Doctor check `DOC-19` verifies governance hygiene, `PRIV-05` private-department isolation, `0o600` ledger permissions, and orphaned Autopilot crash journals — emitting zero findings on standard Non-Autopilot repositories.
- **Instant opt-in via `/cns-govern` or CLI:** Activate governance whenever you want bounded autonomous execution, Shadow Policy simulation, or formal `DEC-*` decision locks via the `/cns-govern` slash command or the `epic.py mandate` (policy/constitution) and `epic.py decide` (`DEC-*` ledger/rollback) CLI subcommands.

### Default SwarmCNS AI Constitution (`Layer 0.5`) & Precedence Stack

Every governed repository sits under an immutable five-layer authority hierarchy (`framework/cns_mandates.py`). The **Default SwarmCNS AI Constitution (`Layer 0.5`)** provides five universal principles grounded in *Core Principles of AI for Good (`PD1–PD5`)*, *Logical Foundations for Ethical AI*, and *Constitutional AI: Harmlessness from AI Feedback*.

| Layer | File / Authority Source | Who Can Modify | What It Governs |
| :--- | :--- | :--- | :--- |
| **`Layer 0`** | Immutable Python gates (`cns_v19_gates.py`, `cns_mandates.py`) & Lean 4 proofs | Human repo maintainers via code review | `HUMAN_ONLY_ESCAPE_TOOLS`, symlink containment, TOCTOU digests, `PRIV-05` |
| **`Layer 0.5`** | Default SwarmCNS AI Constitution + optional `cns/constitution.yaml` | **Human owners only** (preserved on `--upgrade`; **unconditionally immutable to agents**) | Articles I–V, Legal & Ethical Fair-Competition Clause, non-weakening floor |
| **`Layer 1`** | `~/.cns/master_policy.yaml` | Local human operator | Machine-wide monotonic ceilings across all repositories (`daily_cap_usd`, `auto_pr`, `allow:`/`deny:`) |
| **`Layer 2`** | `cns/mandates.yaml` & `cns/sops/*.yaml` | Human owner activation (`--confirm` + `expected_sha256` + `expected_epoch`) | Declarative AST policy rules, 8 operational dials, Shadow/Enforced mode, dispute ladder |
| **`Layer 3`** | `.cns-local/mandate_overrides.json` (`0o600`) | Human owner (`cns mandate steer`) | Time-bounded TTL steering directives (`allow_once`, `hold`, `deny`, `bypass`) |

#### The Five Constitutional Articles

| Article | Title | Core Guarantee |
| :--- | :--- | :--- |
| **Article I** | **Beneficial Impact & Non-Harm** *(with Explicit Legal & Ethical Fair-Competition Clause)* | Prevents physical, legal, financial, privacy, or security harm while **explicitly affirming** bold product building, honest competitive benchmarking, and authorized defensive security auditing or red-team testing of your own systems. |
| **Article II** | **Rights, Dignity, Privacy & Fairness** | Enforces PII minimization, secret isolation, two-tier public/private intake boundaries, and fair, non-discriminatory triage. |
| **Article III** | **Epistemic Humility & Honesty** | Requires observed evidence and fresh `HEAD` verification receipts before claiming success; prohibits fabricated hashes, benchmarks, or silent fallbacks. |
| **Article IV** | **Human Agency & Partnership in Dilemmas** | Preserves informed human authority over consequential actions (merges, live sends, spend, deletes, policy widening), surfaces tradeoffs, and enforces causal reversibility. |
| **Article V** | **Safety-Bounded Self-Improvement & Logical Consistency** | Prohibits autonomous agents from weakening Articles I–IV, relaxing `## Acceptance` criteria, or promoting themselves across `L0..L4` tiers. |

#### Extending the Constitution (`cns/constitution.yaml`)

Human owners can add custom project clauses in `cns/constitution.yaml` (and optionally pin its SHA-256 in `~/.cns/master_policy.yaml` via `pinned_constitution_sha256`). Extensions are **strictly additive**: `cns/constitution.yaml` is preserved across `scripts/install.py --upgrade` and rejects any attempt to set `immutable_to_agents: false`, disable `fair_competition_clause`, or drop Articles I–V.

### 3-Choice Policy Studio (`cns/mandates.yaml`), 8 Dials & Shadow Mode

SwarmCNS replaces ad-hoc prompt rules with a **3-Choice Policy Studio** backed by `framework/cns_mandates.py` and the Dashboard **Governance / Mandates** panel:

1. **Choose a Preset Template:** Pick from **`9` built-in governance mandate templates** (`framework/cns_templates/mandates/`) including `solo-builder`, `full-team-engineering`, `oss-maintainer-community`, `community-support`, `docs-knowledge-factory`, `executive-private-backoffice`, `research-formal-methods`, `security-appsec`, and `sre-operations`.
2. **Customize Rules & the 8 Operational Dials:** Tune rules using a **pure declarative predicate AST** (supporting `eq`, `ne`, `gt`, `lt`, `gte`, `lte`, `in`, `contains`, `prefix`, `glob`, and `any`/`all`/`not` combinators — **zero `eval()` and zero user-supplied regexes** to prevent ReDoS) alongside 8 monotonic dials.
3. **Simulate in Shadow Mode, Then Activate:** Test candidate policies offline against historical scenarios (`cns mandate simulate`) or observe Shadow Mode verdicts in `.cns-local/shadow_audit.jsonl` (`0o600`) before activating live enforcement.

#### The 8 Monotonic Governance Dials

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

#### `mandate_epoch`, 50-Epoch Snapshot Ring & TTL Steering

- **Monotonic `mandate_epoch` & TOCTOU Activation:** Activating a new policy (`cns mandate activate`) requires `--expected-epoch`, `--expected-sha256`, and `--confirm`. It increments `mandate_epoch`, invalidating any mid-flight Autopilot run started under an older policy epoch.
- **50-Epoch Snapshot Ring (`.cns-local/policy_snapshots/`):** Every activation archives the previous policy into a bounded 50-epoch snapshot ring (`MAX_POLICY_SNAPSHOTS = 50`) so operators can inspect diffs or restore prior policy epochs cleanly.
- **TTL Steering (`cns mandate steer`):** Temporary human overrides expire automatically (defaulting on expiry to `hold_until_human_resume`) and are strictly blocked from MCP or autonomous agent calls via `HUMAN_ONLY_ESCAPE_TOOLS`.

### Autopilot v2 (`3A–3D`), 4-Phase Journal & Guarded Auto-PR

Autopilot v2 (`framework/cns_autopilot_kernel.py` + optional `modules/autopilot/`) transforms `cns dispatch` into a crash-recoverable, multi-wave execution loop with zero phantom wins (`CnsAutopilotSelfHealLoop.tla`):

#### Stages `3A–3D` & Anti-Churn Breakers

| Stage | Capability | Mechanical Guardrails |
| :--- | :--- | :--- |
| **`3A` Bounded Self-Heal** | Automatic retry when local tests fail inside an isolated worktree | Normalized failure signature deduplication, **monotonic test progress** (`failed_new <= failed_prev` and `passed_new >= passed_prev`), 3-wave inverse-patch churn detector (`wave_history.json`), `max_self_heal_retries` (`2` default, `10` per epic / 24h), gated by `SelfHealRetryGateMatrix.lean` |
| **`3B` Multi-Wave DAG & Watchdog** | Sequential DAG wave execution with `60s` heartbeats & crash recovery | Startup `reconcile_autopilot_crash_journal()`, `CNS_RUN_TOKEN` process-group tracking, live polling of `mandate_epoch` / `rollback_fence` / `autopilot_frozen`, `200ms` post-kill mtime quiet verification |
| **`3C` Canary, Cooloff & Diff Breakers** | Progressive rollout and blast-radius protection | **Diff-size breakers** (`max_card_files = 25`, `max_card_loc = 1500`), **Canary mode** (`max_workers = 1`, `max_waves = 1` until `autopilot canary-unlock`), and **Consecutive-Rollback Cooloff** (`auto_pr = off`, `max_waves = 1`, `demoted_arbiter_to_human`) |
| **`3D` Guarded Auto-PR** | Optional Draft PR opening via `cns_remote_transport.py` | Gated by `AutoPrGateMatrix.lean`: requires opt-in, `push_policy != "no_push"`, `eos/autopilot/` branch prefix, clean secret-diff scan, fresh `HEAD` receipt + Cross-Model `PASS`, physical PR rate fuse, and **Draft-only human merge wall** |

#### The 4-Phase Journal (`No Exit-0 Phantom Wins`)

Every dispatched run writes atomically to `0o600` `.cns-local/autopilot_journal.json`. A runner returning exit code `0` **never** marks a card `done` directly:

1. `CLAIMED` → `RUNNING`: Budget reservation (`DEFAULT_RUN_RESERVATION_USD = $0.50` per slot) and worktree lock verified before spawning.
2. `RUNNING` → `VERIFYING_LOCAL`: Runner exits cleanly (`0`) and must produce a non-empty in-scope diff within `max_card_files` / `max_card_loc` — **except** for strictly read-only specialist personas (`can_edit_code: false`, such as `security_auditor`, `codebase_mapper`, or `researcher`), which support **zero-diff read-only audits** (`0` code mutations) with verified receipt logs.
3. `VERIFYING_LOCAL` → `CROSS_MODEL_AUDITING`: Fresh `HEAD`-pinned verification receipt is checked, followed by Cross-Model `@verifier` audit (`max_verifier_rounds = 2`) enforcing `writer_model_family` separation (`Writer != Auditor`).
4. `PR_OPENED` / `DONE` (or `REWOUND_TODO` / `HELD`): Terminal transition only after all gates pass; otherwise `cns rewind` archives the patch and restores the worktree cleanly.

#### Periodic Status Digests, Stop-and-Ask Handoffs & `/cns-autopilot`

When Autopilot runs in the background, `cns_autopilot_kernel.py` records durable `$0` status digests (`.cns-local/autopilot_status_log.jsonl`, `.cns-local/AUTOPILOT_STATUS.md`, and optional `autopilot_status_digest` webhooks) governed by `autopilot.reporting` (`on_blocker_or_question`, `on_goal_complete`, `on_task_complete`, `schedule: off|hourly|daily|custom_minutes`, monotonically clamped by `master_policy.yaml`). Query status digests anytime via `cns autopilot report --since 24h --json`, MCP `cns_autopilot_report`, the `/cns-autopilot` slash command (with mandatory Pre-Flight Confirmation on `start`), or Dashboard **Modules → Autopilot** — and test Levels 0–5 safely at `$0` in `examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json`.

#### Persona & Model Routing, Consult-Before-Reject & Gherkin / `docs_sync` Gates

- **Per-Card Persona & Model Routing (`resolve_headless_worker_model_route()`):** Autopilot resolves each card's specialist `persona:` and model tier into concrete runner environment variables (`CNS_MODEL_PROFILE`, `CNS_MODEL_PROVIDER`, `CNS_MODEL_ID`, `CNS_MODEL_FAMILY`) via `cns_llm_router.py` while stamping `writer_model_family` onto the claim so Cross-Model verification never uses the same vendor family as writer and auditor.
- **Loop-Safe Bounded Consult-Before-Reject (`--kind consult`):** When `consult_before_reject: true` is configured (bounded by `consult_wait_seconds` and `max_consult_rounds`), Autopilot posts a thread-scoped `--kind consult` message (`consult:<epic>:<card>:e<epoch>`) on `.cns-board/` to resolve ambiguity with peer sessions or coordinators before rejecting or rewinding — preventing infinite ping-pong loops.
- **Optional Gherkin AC & `docs_sync` Living-Docs QA:** Cards or specs can opt into structured `Given/When/Then` acceptance criteria (`epic.py new --ac-format gherkin` or monotonic `plan_gate.require_gherkin_ac` / `gherkin-ac-required`) and living-documentation verification (`qa_gate` `docs_sync` / `docs-required` tag) without adding overhead to repos that keep those gates off.

### Blocking Decisions (`DEC-*`), Causal Rollback Sagas & Human-Commit Guard

When an agent hits a true architectural, financial, or policy dilemma, it registers a blocking **`DEC-*` decision** (`cns decide register`). `DecisionBlockGateMatrix.lean` and `CnsPolicyEpochDecisionBlock.tla` enforce **unconditional blocking**: no card referencing a pending `DEC-*` can be claimed or dispatched until resolved (`cns decide resolve`), optionally saving the settled ruling as a reusable rule (`--save-rule`).

If a previously resolved decision turns out to be wrong, **Causal Decision Rollback** (`cns decide rollback`) unwinds the downstream blast radius safely without rewriting shared history:

1. **Dry-Run Preview & `--confirm-sha`:** Running `cns decide rollback <DEC-ID> --dry-run` computes the exact downstream card lineage, affected branches/PRs, and a canonical **TOCTOU `--confirm-sha`** digest. Live execution requires matching `--confirm-sha`.
2. **Human-Commit Guard:** If any affected card contains commits authored by a human after the decision, the planner **blocks automatic revert** and flags `human_commit_conflicts` for manual review.
3. **Diamond-Dependency Preservation:** When a downstream card depends on *both* the rolled-back decision and another *kept* decision (`diamond_conflicts`), SwarmCNS preserves the kept ancestor context rather than wiping it.
4. **Non-Destructive `main` Revert + Quarantined Auto-PRs:** Completed commits on `main` use non-destructive `git revert` (never `git reset --hard` or force-push), open Autopilot PRs are quarantined via `quarantine_rolled_back_pr()`, `ResultsLedger` stamps `tombstoned_by_rollback`, and `rollback_fence` freezes new dispatches until resolved.

### `L0..L4` Self-Improvement Envelope & Closed-Loop Authority

SwarmCNS governs what autonomous agents can propose or modify using a strict 5-tier **`L0..L4` Self-Improvement Envelope** (`cns_mandates.check_change_against_envelope()`, verified by `PolicyAmendmentGateMatrix.lean`):

| Tier | Scope | Agent Write Authority |
| :--- | :--- | :--- |
| **`L0`** | Constitutional files (`cns/constitution.yaml`), `master_policy.yaml`, `cns_v19_gates.py`, `cns_mandates.py`, `formal/lean/`, `formal/tla/`, `.git/` | **Unconditionally frozen** (`deny` — never editable by agents) |
| **`L1`** | Application source code, tests, modules (`src/`, `app/`, `tests/`, `modules/`) | **Allowed** within active card `owns_paths` and safety gates |
| **`L2`** | Policy proposals, templates, skill definitions (`.cns-local/policy_proposals.json`, `framework/cns_templates/`) | **Proposal-only** (`cns mandate propose-amendment`; cannot self-activate) |
| **`L3`** | Specs, backlog cards, docs (`specs/`, `_cns/`, `docs/`, `README.md`) | **Bounded** by card ownership and `## Acceptance` immutability (`D-20261213-04` allows `L1`/`L2` non-code persona deliverables with explicit `owns_paths` and matching `allowed_write_paths` such as `docs/**`, `specs/**/evidence/**`, `specs/**/reports/**`) |
| **`L4`** | Live policy (`cns/mandates.yaml`, `.cns-local/policy_snapshots/`, `autopilot_freeze.json`) | **Human-only activation** (zero agent self-promotion across tiers) |

When multiple supervisors coexist — such as an Antigravity `/swarm` coordinator, `cns dispatch` Autopilot, `cns reflex`, and an outer-loop Program Orchestrator — `detect_active_topology()`, `detect_cyclic_dispatch_deadlock()`, and `evaluate_control_loop_authority_gate()` (`framework/cns_control_loops.py`, `ControlLoopAuthorityGateMatrix.lean`) prevent **dual-control tug-of-war** and cyclic wake deadlocks by enforcing **single-owner authority per epic/card** with deterministic event routing.

### Policy-Sandboxed Methodologies, `$0` Skill Router & `wait-human` Gates

#### Policy-Sandboxed Methodologies (`framework/cns_methodologies.py`)

External or community skills cannot smuggle permissions past SwarmCNS's governance layer. `build_skill_sandbox_envelope()` and `evaluate_skill_policy_sandbox_gate()` (`SkillPolicySandboxGateMatrix.lean`) clamp every skill (including locally installed `garrytan/gstack` skills with MIT attribution) into a least-privilege sandbox bounded by `L0..L4` and `HUMAN_ONLY_ESCAPE_TOOLS`. Opt-in external skill catalogs (`skills.trusted_catalogs`, OFF by default, `L0` human-pinned 40-char commit SHAs, OSI license gate, Markdown-only default) quarantine fetched bundles as `EXTPROP-*` proposals surfaced in **Audit → Governance** for `[Approve Direct]` / `[Approve Constrained]` / `[Reject]` with TOCTOU SHA-256 verification (`ExternalSkillAdmissionGateMatrix.lean`). For agent personas, `cns personas import <path.md>` imports `.claude/agents/*.md` files with trap scanning, `bypassPermissions` rejection, `Bash`-on-readonly warnings, and `cns_llm_router` model binding. Meanwhile, `recommend_methodologies()` provides a **`$0` deterministic skill router** suggesting fitting SwarmCNS templates/blueprints (such as `crucible`, `rigorous-design-loop`, `profile-guided-speedup`, or `knowledge-curator-loop`) from card context with zero LLM calls, `cns guard check-cmd` + `cns guard freeze <path>` (`DestructiveGuardGateMatrix.lean`) guard shell commands and lock single-directory edits, and optional `review_contract:` gates ensure required specialist reviews complete before `epic.py release`.

#### `wait-human` / `resume-human` Gates & Capability Preflight (`framework/cns_human_wait.py`)

Long-running workflows frequently pause for human approvals, API keys, or manual QA (`wait-human`). Without dedicated accounting, Autopilot and `reclaim` would mistake a human wait for a stalled agent or a card budget timeout:

- **Paused Budget Clocks & Reclaim Exemption:** Calling `cns wait-human <CARD>` (or MCP `cns_request_human_permission`) pauses wall-minute budget counters (`compute_effective_wall_minutes()`), exempts the card from idle `reclaim` (`is_human_wait_exempt_from_reclaim()`), and honors `HumanWaitGateMatrix.lean` and optional reminder thresholds (`--threshold-minutes`).
- **Capability Preflight (`CapabilityPreflightGateMatrix.lean`):** Before dispatching a card, `check_card_capability_preflight()` verifies required environment variables, tools, and credentials are present up front so workers fail fast cleanly instead of burning tokens halfway through.

### Reversible Card Archive, Trash Bin & `DOC-19` Hygiene

SwarmCNS `v1.9.0` replaces risky manual file deletions with a **reversible 2-step lifecycle** (`framework/cns_card_lifecycle.py`, `CardArchiveTrashGateMatrix.lean`):

- **Archive & Unarchive (`_cns/archive/`):** Move dormant or superseded cards out of active Kanban lanes with `cns archive <CARD>` and restore them anytime with `cns unarchive <CARD>`.
- **Trash & Restore (`_cns/trash/`):** Move unwanted cards into a reversible Trash Bin with `cns trash <CARD>` (non-human agents are blocked from trashing `done`, verified, `BUG`, or audit cards via `CardArchiveTrashGateMatrix.lean`; Dashboard Trash/Archive toasts include a 10-second **Undo**, and every `trash`/`purge` appends to `.cns-local/flight_recorder.jsonl`), and undo mistakes with `cns restore <CARD>`.
- **3-Tier `push_policy` Standard (`no_push` default):** `cns_repo_config.yaml` standardizes `push_policy` across `no_push` (default — commit locally freely, push only on explicit authorization or release), `push_on_release` (fails closed on Autopilot Draft PRs via `AutoPrGateMatrix.lean`), and narrowed `push_on_complete`. `RL-10` catches auto-push contradictions in rules, and `cns guard` warns on unapproved `git push`.
- **Human-Only Permanent Purge:** `cns purge <CARD...> --confirm-purge` is strictly gated to local human CLI (`cns_trash_purge` is permanently blocked in `HUMAN_ONLY_ESCAPE_TOOLS` across all MCP profiles), ensuring no autonomous agent can ever permanently destroy project history.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Optional Per-Task Model Routing, OpenRouter & API Keys Handbook](MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md)** — `cns models` profiles, OpenRouter slugs, anti-escalation guards, and hard USD caps.
- **[Composable Workflows, Teams, Personas & Panels Handbook](WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)** — Opt-in specialist personas, named teams with `human` / `human:<handle>` seats (`awaiting: human`), `autopilot.cognitive_methodologies`, and composable workflows.
- **[Quality Gates, Remote Leases & Fork Mode Handbook](QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md)** — Symmetric `plan_gate` / `qa_gate` (`human_review`), Remote CAS Leases, `$0` backlog hygiene, and safe bulk ops.
- **[Autopilot Safety Kernel, Reflexes & ACP Handbook](AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)** — Layer-1 capability profiles, Smart 3-Tier Model Routing, Green/Amber/Orange/Red budget pacing, `$0` reflexes, `<= 5s` kill-switch, and [`examples/advanced-test-lab/`](../../examples/advanced-test-lab/README.md) safe `$0` testing.
- **[Community & Support Control Plane Handbook](COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md)** — Two-Tier GitHub + `support@swarmcns.ai` back office, Owner Email-to-CoS, `launchd`, and loopback HTTP MCP.
- **[Git-Native Knowledge Factory Handbook](KNOWLEDGE_FACTORY_HANDBOOK.md)** — `KFL` cards, `O(N)` GraphRAG `cns recall`, and cross-repo dependencies.
- **[Security Model](../../SECURITY.md)** — Threat model, `Layer 0.5` Constitution, and `HUMAN_ONLY_ESCAPE_TOOLS`.
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** — All 67 Lean 4 modules (`584` public theorems) and 12 TLA+ models (`24` configs).

[↑ Back to Top](#table-of-contents)
