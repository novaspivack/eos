# Practical Formal Verification for Every Epic (TLA+, Lean 4, Fuzzing & AST Ratchets)

Modern AI coding agents can ship multi-file features in minutes—and introduce subtle concurrency races, state-machine deadlocks, permission mismatches, or drifting architectural assumptions just as fast. This handbook gives engineers and coordinators a practical guide to the **4-layer SwarmCNS™ Verification Pyramid**, when to formalize (and when to skip), and a copy-paste SwarmCNS card template for adding machine-checked proof to any high-stakes epic.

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

SwarmCNS Formal Verification is a pragmatic, **4-layer Verification Pyramid**—combining sub-second static syntax ratchets, stateful chaos and property fuzzing, auto-exported Lean 4 finite decision matrices, and bounded TLA+ concurrency models—applied selectively to the highest-risk 5–15% of a codebase.

### What Problem It Solves

Think of unit tests versus formal verification like inspecting a bridge. Tests drive a few known trucks across the span, whereas formal verification checks **every reachable scenario** (within your finite bounds or algebraic domain) against explicit mathematical invariants—catching multi-actor lock deadlocks, authorization table blind spots, and silent policy drift *before* production.

### Who It Is For

- **Engineers and coordinators** hardening concurrent locks, leases, state machines, or permission gates before Beta or production launch.
- **Security and platform owners** enforcing zero-dependency import boundaries, CSRF/host gates, and non-bypassable policy invariants on every commit.
- **Teams running autonomous swarms** who need machine-checked proof that models never silently drift away from live source files.

### Key Mental Model & Non-Goals

Cheap fast layers block obvious regressions immediately on every commit, reserving slower solvers for subtle policy gaps and multi-actor interleavings:

1. **Layer 1 (<1s Static AST Ratchets):** Pure-stdlib syntax and hygiene checks blocking banned APIs, lock-order cycles, secret leaks, and model-to-code drift.
2. **Layer 2 (Stateful Chaos & Property Fuzzing):** Randomized operation sequences and crash interleavings exercising live disk locks and UI reducers.
3. **Layer 3 (Lean 4 Finite Decision Matrices):** Pure Python gates auto-exported into Lean 4 and proved exhaustively with `decide` (`0 sorry`, `0 axiom`).
4. **Layer 4 (Surgical TLA+ / TLC Concurrency Models):** Bounded interleaving checks paired with mandatory failing `*_Buggy*.cfg` counterexamples.

**What formal verification is not:** It is **not a silver bullet** (a model proves properties only about the abstraction you wrote), **not a replacement for real integration tests** (you still need subprocess, API, and visual UI checks), and **not an all-or-nothing rewrite** (skip trivial CRUD, layout CSS, and disconnected toy models).

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Subsystem / Trigger | Recommended Layer(s) | Practical Outcome |
| :--- | :--- | :--- |
| **Multi-Actor Locks, Leases & Retries** | **Layer 4 (TLA+ / TLC)** + **Layer 2 (Chaos Sim)** | Catches 2-microsecond lock-order deadlocks, stale-epoch zombies, and Pause-vs-Resume races before merge. |
| **Finite Authorization, RBAC & Tool-Tier Gates** | **Layer 3 (Lean 4 `decide`)** | Proves every input combination in a permission or routing table with zero missing arms and fails CI on Python drift. |
| **Async UI Reducers, Codecs & Planners** | **Layer 2 (`fast-check` / `Hypothesis` / `proptest`)** | Exercises thousands of out-of-order responses, aborts, and XSS payloads to guarantee zero stuck UI states. |
| **Repo-Wide Import, Lock & Secret Hygiene** | **Layer 1 (Static AST Ratchets)** | Enforces zero-dependency boundaries, banned APIs (`eval`, `shell=True`), and CSRF gates in under 1 second with stdlib only. |
| **Trivial CRUD Endpoints or Pure UI Layout** | **Skip Formalization** | Covered faster and more honestly by standard integration tests and live visual Dashboard QA (`epic.py site serve`). |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose an epic adds a new card-claiming and Kanban reorder flow across two competing agents (`S6-01`):

1. **Refactor into a pure decision core:** The engineer isolates the zero-trust claim rules into a zero-I/O function over bounded enums and booleans (`evaluate_zero_trust_claim_gate`) and exposes explicit monotonic compare-and-swap fields (`claim_epoch`, `expected_queue_rev`) on disk writes.
2. **Lock Layer 1 AST ratchets first:** `scripts/check_cns_invariants.py` runs in under one second, verifying that `epic_lock(...)` and `board_lock(...)` are never nested inside each other in `framework/` or `modules/` and that every `.tla` file declares a valid `Models:` header.
3. **Hammer the live disk and UI code in Layer 2:** `pytest -q tests/test_chaos_and_sim.py` runs a 256-operation seeded backend fuzzer plus a 6-process OS collision simulator alongside 120 XSS/URL payloads against the frontend reducer—exposing zero stuck states or lost epochs.
4. **Auto-export to Lean 4 and prove with `decide` in Layer 3:** `scripts/export_cns_tables_to_lean.py --write` generates `ZeroTrustClaimMatrix.lean` directly from the live Python function, and `lake -d formal/lean build` exhaustively proves all 384 finite states across 9 theorems with zero `sorry` and zero custom `axiom`.
5. **Prove two-phase lock concurrency in Layer 4:** `CnsClaimReorder.tla` splits actions at the real lock release boundary (`epic_lock` before `board_lock`). Running `scripts/run_tlc.py` passes `11,448` distinct states on `EOSClaimReorder_Fixed.cfg` and confirms `EOSClaimReorder_Buggy.cfg` violates `NoNestedLockDeadlock` in `22` states—proving the invariant has real teeth before `S6-01` closes with SHA-256 verified evidence.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

Follow this five-step sequence whenever an epic introduces concurrent state transitions, authorization matrices, or critical invariants:

### Step 1: Decide Scope Before Writing Specs

- **Identify 1–3 high-risk invariants:** Never formalize trivial CRUD handlers or static styling.
- **Wire a dedicated card:** Add a **Formal Verification & Hardening** card (`stage: S6` or `S5`) inside the epic with `depends_on:` pointing to the core implementation cards and blocking the Gate Close / Release card.

### Step 2: Refactor State Owners Into Pure Cores

- **Single authoritative owner:** Keep each persisted status or policy gate inside one authoritative owner module.
- **Pure decision functions:** Extract policy tables into zero-I/O functions over small finite types so Lean 4 and `Hypothesis` / `fast-check` can test them directly without mocks or database fixtures.
- **Explicit CAS fields:** Put explicit monotonic compare-and-swap fields (`expected_queue_rev`, `claim_epoch`, `pause_epoch`) on shared writes.

### Step 3: Add `.gitignore` Entries for Formal Caches

Keep local TLC state dumps and Lean build caches out of Git (verify `tla2tools.jar` via a committed SHA-256 checksum file in CI rather than committing the binary jar):

```gitignore
formal/tla/.cache/
formal/tla/states/
formal/tla/*_TTrace_*
formal/lean/.lake/
formal/lean/lake-manifest.json
```

### Step 4: Implement the Pyramid Bottom-Up

1. **Add or update AST ratchets:** Enforce banned APIs, lock ordering, and single-writer boundaries in `scripts/check_cns_invariants.py` (or your project's equivalent).
2. **Add property and chaos fuzz tests:** Use `Hypothesis`, `fast-check`, or `proptest` to assert algebraic laws and zero stuck states under out-of-order and failure sequences.
3. **Export finite decision tables to Lean 4:** If the epic changes or adds an authorization or routing matrix, auto-export it and prove invariants with `decide` (`0 sorry`, `0 axiom`):

```sh
# 1. Regenerate Lean files after an intentional policy change
python3 scripts/export_cns_tables_to_lean.py --write

# 2. Verify Lean files match live Python code (0 drift)
python3 scripts/export_cns_tables_to_lean.py --check

# 3. Compile all proofs with Lean 4 (0 sorry, 0 axiom)
lake -d formal/lean build
```

4. **Write a bounded TLA+ spec:** If the epic introduces concurrent locks, multi-actor protocols, or crash/recovery races, add a model with `\* Models:`, `*_Fixed.cfg`, and a failing `*_Buggy*.cfg`.

### Step 5: Verify and Bind Evidence

Run the full verification loop across all four layers and record exact command outputs in the card's `evidence:` before releasing:

```sh
# Run all 4 layers of the SwarmCNS Verification Pyramid
python3 scripts/check_cns_invariants.py
python3 scripts/run_tlc.py --require-tlc --jar /path/to/tla2tools.jar --workers auto
python3 scripts/export_cns_tables_to_lean.py --check
lake -d formal/lean build
python3 -m pytest -q tests/test_chaos_and_sim.py tests/test_formal_lean.py tests/test_formal_tla.py
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### High-ROI vs. Low-ROI Verification Targets

Apply formal verification **surgically** during stabilization waves, before Beta, production, or real-money launches, or whenever a subsystem exhibits recurring state or concurrency bugs (see [`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](../../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md) and [SwarmCNS Best Practices Handbook](CNS_BEST_PRACTICES_HANDBOOK.md)).

#### High-ROI Targets (DO Formalize)

- **Multi-actor concurrency, locks, leases, and retries:** Card claiming, Kanban reorder CAS, emergency Pause/Resume across peers, webhook deduplication, payment/ledger settlement, and background job leasing.
- **Finite authorization, policy, and routing matrices:** RBAC role-permission tables, zero-trust claim gates, MCP tool-tier gating, moderation/escalation decision trees, and finite state-transition tables.
- **Pure-core parsers, planners, and UI reducers:** Complex async client state machines (`requestGen` / abort / unmount handling), YAML/Markdown front-matter codecs, and dependency-graph topological checks.
- **Repo-wide architectural invariants:** Zero external runtime dependencies, banned unsafe APIs, lock-ordering rules, and secret/path hygiene.

#### Low-ROI Targets (DO NOT Formalize)

- **Trivial CRUD endpoints and simple forms:** Standard create/read/update/delete handlers with a single database constraint are clearer and cheaper to cover with integration tests.
- **Pure styling, layout, and copy:** Visual QA (`epic.py site serve`, screenshots, contrast checks) outperforms formal models here.
- **Disconnected toy models:** Never write a hand-copied TLA+ or Lean file that isn't tied to real source paths via a `Models:` header or auto-generated table export—silent drift creates false confidence.

### The 4-Layer SwarmCNS Verification Pyramid

```text
                    /\
                   /  \    Layer 4: Surgical TLA+ / TLC Models
                  /    \   (Concurrent races, lock order, _Fixed vs _Buggy*)
                 /------\
                /        \  Layer 3: Lean 4 Finite Decision Matrices
               /          \ (Auto-exported Python -> `decide`, 0 sorry/axiom)
              /------------\
             /              \ Layer 2: Stateful Chaos & Property Fuzzing
            /                \ (Hypothesis / fast-check / proptest / OS simulator)
           /------------------\
          /                    \ Layer 1: <1s Static AST & Hygiene CI Ratchets
         /______________________\ (Zero-dep imports, banned APIs, lock nesting, sync)
```

| Layer | Speed | What It Catches | SwarmCNS Reference Implementation |
| :--- | :--- | :--- | :--- |
| **1. Static AST Ratchets** | `<1s` | Disallowed imports, unsafe APIs, nested locks, XSS/CDN leaks, Unicode tags, formal drift | [`scripts/check_cns_invariants.py`](../../scripts/check_cns_invariants.py) |
| **2. Chaos & Property Fuzzing** | `1s–25s` | Crash/interleave bugs, UI stuck states, monotonic epoch leaks, multi-process lock contention | [`tests/test_chaos_and_sim.py`](../../tests/test_chaos_and_sim.py), `examples/collision-lab/metaswarm_sim.py` |
| **3. Lean 4 Decision Matrices** | `2s–15s` | Missing match arms, policy precedence holes, privilege escalations in finite gates | [`scripts/export_cns_tables_to_lean.py`](../../scripts/export_cns_tables_to_lean.py), `formal/lean/` |
| **4. TLA+ / TLC Concurrency** | `0.5s–30s` | Interleaving races, lock-order deadlocks, stale-epoch zombies, Pause-vs-Resume races | [`scripts/run_tlc.py`](../../scripts/run_tlc.py), `formal/tla/` |

### Layer 1: Static AST and Hygiene CI Ratchets

Static AST ratchets inspect your repository's syntax trees and files in under one second using **only the Python standard library**, giving contributors and CI instant guardrails with zero extra packages:

```sh
# Run all 10 static AST, security-gate, and formal-sync checks (<1s)
python3 scripts/check_cns_invariants.py
```

#### The 10 Invariants Enforced in SwarmCNS

| # | Invariant | Plain-English Guarantee | Exact Scope & Enforced Checks |
| :--- | :--- | :--- | :--- |
| **1** | **Zero-dependency import boundary** | Installed `cns/` code needs only Python stdlib and `PyYAML` | Checks `framework/`, `scripts/`, and `modules/`; forbids `framework/ -> modules/` and cross-module `modules/A -> modules/B` imports; enforces relative/nested containment; permits only the targeted `scripts/export_cns_tables_to_lean.py -> lean_audit` allowlist. |
| **2** | **Dangerous API bans** | Blocks dynamic code execution, unsafe deserialization, and shell injection | Bans `eval()`, `exec()`, `__import__()`, `pickle`, `marshal`, `os.system()`, `os.popen()`, `subprocess(..., shell=True)`, runtime `os.umask()` outside `_atomic.py`, unallowlisted `importlib.import_module()`, unallowlisted `importlib.util.spec_from_file_location()`, and raw `yaml.load()` outside `cns_config.yaml_safe_load` and `claim_store.parse`. |
| **3** | **Lock-order discipline** | Prevents two-lock AB-BA deadlocks across card and board files | AST-walks every `with` block in `framework/` and `modules/` and fails if `epic_lock(...)` and `board_lock(...)` are nested inside one another in either order. |
| **4** | **Dashboard & embed asset hygiene** | Keeps the Dashboard 100% offline, zero-CDN, and XSS-safe | Scans `framework/site_assets/` to ban `openDialogSafe`, `window.open('file:...')`, and external CDN `<script>` / `<link>` / URL tags; enforces zero `innerHTML`, `outerHTML`, `insertAdjacentHTML`, and `document.write` in `cns-widget.js` and `embed.html`. |
| **5** | **HTTP POST security gates** | Every Dashboard mutation enforces host, writability, and CSRF checks | AST-checks `framework/cns_site.py` so `_RepoContext.writable` honors `forced_readonly`, `_handle_post` runs top-level `_check_host()`, every mutating `POST` route gates on `ctx.writable` and `_check_csrf(ctx)` before reading payloads or mutating state, and read-only `POST /api/rules-check` enforces `_check_csrf(ctx)` with zero mutations. |
| **6** | **`ops` PII & secret tracked-file gate** | Stops private CRM exports, keys, and runtime state from entering Git | Rejects Git-tracked `.cns-local`, `.cns-board`, `.cns-chat`, `.cns-site`, `founder-private`, `*.pem`/`*.key`/`*.p12`, non-example `.env*`, `ops-export*`/`crm-export*`/`pii-dump*`, and raw PII/secret leaks in tracked `CRM-*`/ops data files. |
| **7** | **Invisible Unicode tag ban** | Prevents hidden prompt-injection smuggling in text files | Scans tracked text files for invisible Unicode tag characters (`U+E0000..U+E007F`). |
| **8** | **Core instruction isolation** | Keeps base agent rules domain-neutral and free of local path leaks | Ensures `instructions/AGENTS.example.md` and `instructions/CNS_AGENT_RULES.md` stay free of optional `theory` module keywords, and peer templates forbid `file://` links. |
| **9** | **Public secret & local-path hygiene** | Keeps API keys, PEM headers, and personal home directories out of public files | Scans `specs/`, `docs/`, `framework/`, `modules/`, `scripts/`, `README.md`, and `QUICKSTART.md` for API keys, PEM headers, and local `/Users/<name>/` or `/home/<name>/` paths. |
| **10** | **Formal verification sync** | Prevents formal models from silently drifting away from Python code | Verifies every `formal/tla/*.tla` has a `Models: <path>` header pointing to an existing repo file, and runs `scripts/export_cns_tables_to_lean.py --check`. |

#### Applying AST Ratchets in Your Own Project

- **Track non-increasing ceilings:** Store baseline counts (for example, `state-writes`, `cross-layer-imports`, or `any-baseline`) in a committed JSON ratchet file so violations can only stay flat or decrease.
- **Require formal sync notes:** Add a `formal-model-sync` check so any PR modifying a file listed in a `.tla` `Models:` header must either update the model or record an explicit `Model-unchanged: <reason>` note.

### Layer 2: Stateful Chaos and Property Fuzzing

Stateful fuzzing and property-based testing exercise your real production functions, disk locks, and UI reducers under thousands of randomized operation sequences, crash interleavings, and hostile inputs.

| Stack | Tool | What to Fuzz |
| :--- | :--- | :--- |
| **Python** | `Hypothesis` | `@given(...)` algebraic properties over pure zero-I/O functions (idempotency, conservation, round-trip codecs, monotonic epochs) plus stateful `RuleBasedStateMachine` sequences |
| **TypeScript / JS** | `fast-check` | Framework-free discriminated-union reducers (zero React/DOM imports) under randomized latency, out-of-order responses, `AbortError`, `5xx`/HTML errors, rapid tab switches, and double-submits to prove **zero stuck UI states** |
| **Rust** | `proptest` | State-machine transition sequences and serialization codecs under `[dev-dependencies]` and `cargo test` |

```sh
# 1. Deterministic stateful chaos fuzzer + Node UI reducer/XSS chaos + simulator smoke
python3 -m pytest -q tests/test_chaos_and_sim.py

# 2. 6 real OS processes concurrently racing claims, reorders, reservations, pause & Git sync
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json

# 3. 50-epic / 1,500-card latency & invariant benchmark
python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json
```

As recorded in [Verification Record](../VERIFICATION.md), [`tests/test_chaos_and_sim.py`](../../tests/test_chaos_and_sim.py) verifies two complementary chaos harnesses (see also the [Demo Project & Collision Lab Handbook](DEMO_AND_COLLISION_LAB_HANDBOOK.md)):

- **Backend stateful chaos (`256`-op seeded fuzzer + `623`-op 6-process OS sim):** Exercises card lifecycle (`claim`, `release`, `reclaim` with `claim_epoch` fencing), queue/board operations (`reorder_cards` with `expected_queue_rev` CAS, `quick_capture_card`, `pause`, `checkin`, `resume`, `reserve`, `unreserve`), and archival/sync (`archive` with `archive_watermark_ts`, `sync_git_ref`).
- **Frontend Node reducer & XSS chaos:** Runs `120` XSS/URL payloads, monotonic `fetchSeq` guards, randomized chronology merges, and Kanban sort parity directly against `framework/site_assets/app.js`.

### Layer 3: Lean 4 Finite Decision Matrices

Hand-written authorization tables and multi-branch `if/elif` trees rot quickly when someone adds a new role or flag and misses one branch. Lean 4 finite decision matrix proofs exhaustively verify every combination of a policy gate at compile time with **zero `sorry`**, **zero custom `axiom`**, and **zero Mathlib**—pure Lean 4 core builds in seconds.

#### The Core Pattern: Auto-Export From Live Source + `decide`

Never transcribe a policy table into Lean by hand. Instead, follow a four-step pipeline:

1. **Extract a pure finite decision function:** Keep the gate zero-I/O with bounded enums/booleans as inputs and an enum/boolean decision as output (for example, `cns_trust.evaluate_zero_trust_claim_gate`, `cns_mcp.evaluate_mcp_tool_gate`, or `cns_orchestrator.evaluate_orchestrator_authority_gate`).
2. **Auto-export from Python:** [`scripts/export_cns_tables_to_lean.py`](../../scripts/export_cns_tables_to_lean.py) imports the live Python function, evaluates every input tuple, and generates `formal/lean/CnsFormal/<Matrix>.lean`.
3. **Prove invariants with `decide`:** Finite `inductive` enums (`deriving DecidableEq, Repr, BEq`) let Lean's kernel check every case exhaustively with zero hand-written proof scripts.
4. **Gate CI on `--check` + `lake build`:** Any edit to a Python policy gate without regenerating and recompiling Lean fails `--check` immediately.

#### Current Verification Scale (`63` Lean 4 Modules / `550` Public Theorems)

SwarmCNS currently verifies **`550` public machine-checked theorems** (`462` `decide` uses, `164` private, `714` total theorems, `0 sorry`, `0 axiom`, zero Mathlib; `lake --dir formal/lean build` compiles cleanly) across **`63` Lean 4 modules** in `formal/lean/CnsFormal/`, including `RemoteCasLeaseGateMatrix.lean` (`cns_remote_leases.evaluate_remote_cas_lease_gate`, `256` states, `8` public theorems), `ForkContributorClaimGateMatrix.lean` (`github_bridge.evaluate_fork_contributor_claim_gate`, `128` states, `9` public theorems), `PlanAndQaGateMatrix.lean` (`cns_plan_gate.evaluate_plan_and_qa_gate`, `256` states, `9` public theorems), `ModelRoutingBudgetGateMatrix.lean` (`cns_llm_router.evaluate_model_routing_budget_gate`, `256` states), `ExternalSkillAdmissionGateMatrix.lean` (`cns_skills.evaluate_external_skill_admission_gate`, `192` states), `VisibilityExceptionGateMatrix.lean` (`cns_privacy.evaluate_visibility_exception_gate`, `384` states, `8` public theorems), `PublicExportFilterMatrix.lean` (`288` states, `9` public theorems proving `repo_private_streams_always_stripped`), `DestructiveGuardGateMatrix.lean` (`cns_guard.evaluate_destructive_guard_gate`, `48` states), `McpProfileMatrix.lean` (`25` states incl. `owner_readonly`), and `15` governance, autonomy, and add-on policy matrices (see [Verification Record](../VERIFICATION.md)). The nine foundational modules below illustrate the auto-export pattern:

| Module | Public Theorems | Finite Space | Python Source / Scope | Key Invariants Proven |
| :--- | :--- | :--- | :--- | :--- |
| **`GovernanceMatrix.lean`** | `10` | `45` + `15` arms | `evaluateMessaging` & role rank matrix | Leader/contributor/guest messaging rules and strict role-rank ordering |
| **`ControlLattice.lean`** | `14` | `201` arms | Causal Pause/Resume lattice & card lifecycle | Pause-epoch dominance and legal card status transitions |
| **`ZeroTrustClaimMatrix.lean`** | `9` | `384` states | `cns_trust.evaluate_zero_trust_claim_gate` | Sandboxing, consent, protected-path, capacity, and quota gating |
| **`McpProfileMatrix.lean`** | `6` | `12` states | `cns_mcp.evaluate_mcp_tool_gate` | `human_only_escape` always returns `deny_human_only` across `readonly`, `cos`, and `full` |
| **`CommunityMembershipMatrix.lean`** | `7` | `288` states | `cns_community.evaluate_community_membership_gate` | Non-leaders never accept/decline/kick; revoked or unsigned members cannot mutate membership |
| **`PublicExportFilterMatrix.lean`** | `9` | `288` states | `cns_site.evaluate_public_export_filter` | Private streams, `repo_private` tracked streams (`repo_private_streams_always_stripped`), `ops` PII, `repo_root`, `board`, and `owner_inbox` are unconditionally stripped |
| **`PortfolioHttpGateMatrix.lean`** | `5` | `144` states | `cns_site.evaluate_portfolio_http_gate` | Invalid Host/Origin fails closed; untrusted/read-only repos and cross-repo CSRF mismatches never mutate |
| **`LeanProofAuditMatrix.lean`** | `5` | `48` states | `lean_audit.evaluate_lean_proof_audit_gate` | `sorryAx`, `native_decide`, custom axioms, unallowlisted metaprogramming, protected spec edits, and unsandboxed runs never silently `accept` |
| **`OrchestratorAuthorityMatrix.lean`** | `10` *(+ `9` bridge lemmas)* | `1,296` states | `cns_orchestrator.evaluate_orchestrator_authority_gate` | Monotonic Master→Parent→Project policy inheritance, bounded-depth/cycle termination at Root Human, and unconditional denial of human-only escapes at every depth |

```sh
# 1. Verify Lean files match live Python code (0 drift)
python3 scripts/export_cns_tables_to_lean.py --check

# 2. Regenerate Lean files after an intentional policy change
python3 scripts/export_cns_tables_to_lean.py --write

# 3. Compile all proofs with Lean 4 (0 sorry, 0 axiom)
lake -d formal/lean build

# 4. Run the pytest suite covering Lean export consistency
python3 -m pytest -q tests/test_formal_lean.py
```

*(Planning a parallel Lean 4 theorem-proving swarm? See the [Lean 4 Proof Swarms Handbook](LEAN_PROOF_SWARMS_HANDBOOK.md).)*

### Layer 4: Surgical TLA+ and TLC Concurrency Models

Unit tests rarely hit the exact 2-microsecond interleaving where Thread A reads a lock, Thread B pauses the swarm, and Thread A writes stale state. TLA+ with the TLC model checker exhaustively explores every step interleaving within small bounded constants (such as 2 agents, 2–3 cards, epoch `0..2`).

#### Two Non-Negotiable Rules for TLA+ Specs

1. **Honest Lock Granularity (`Models:` header):** Declare `\* Models: <repo-relative source files>` at the top of every `.tla` module, and split actions at the *real* lock boundaries in your code. In [`formal/tla/CnsClaimReorder.tla`](../../formal/tla/CnsClaimReorder.tla), claiming a card releases `epic_lock` before acquiring `board_lock`—the model reflects that two-phase boundary explicitly instead of pretending the whole operation is atomic.
2. **Mandatory Negative `*_Buggy*.cfg` Counterexample:** Every passing `*_Fixed.cfg` spec **must** be paired with at least one `*_Buggy*.cfg` configuration that flips a race toggle (for example, `AllowBuggyRace = TRUE`) and **fails TLC by violating a real invariant**. If the buggy config passes, your invariant or model is vacuous.

#### Current SwarmCNS TLA+ Coverage (`10` Models / `20` Configs — `2,992,338` Fixed / `2,994,940` Total States)

Alongside the four foundational models below, SwarmCNS verifies `CnsWorktreeRewind.tla`, `CnsAutopilotKillSwitch.tla`, `CnsStaleLockRace.tla`, `CnsAutopilotSelfHealLoop.tla`, `CnsPolicyEpochDecisionBlock.tla`, and `CnsRemoteCasLease.tla` (`4,568` Fixed states PASS; `_Buggy` violates `InvSingleActiveFencedWriter` in `24` states) (`20/20` Fixed+Buggy configs PASS; see [Verification Record](../VERIFICATION.md)):

| Model | `Models:` Source Files | `*_Fixed.cfg` Result | `*_Buggy.cfg` Counterexample |
| :--- | :--- | :--- | :--- |
| **`CnsClaimReorder.tla`** | `framework/epic.py`, `framework/cns_board.py` | `11,448` distinct states **PASS** (`NoDoubleClaim`, `NoOverlappingActivePaths`, `ClaimedCardImmutable`, `PrecedenceRespected`, `NoNestedLockDeadlock`, `ClaimEpochFencing`) | Fails `NoNestedLockDeadlock` in `22` states |
| **`CnsControlSync.tla`** | `framework/cns_board.py`, `framework/cns_control.py` | `2,922,408` distinct states **PASS** (`PauseBeatsConcurrentResume`, `PausedBlocksNewClaims`, `SingleWinnerReservation`, `NoCrossUserMessageTamper`) | Fails `PauseBeatsConcurrentResume` in `1,822` states |
| **`CnsCommunityApplicationFlow.tla`** | `framework/cns_community.py` | `401` distinct states **PASS** | Fails `RevokedNeverReplaysInvite` in `200` states |
| **`CnsPortfolioCsrfIsolation.tla`** | `framework/cns_site.py` | `270` distinct states **PASS** | Fails `NoCrossRepoCsrfMutation` in `39` states |

```sh
# 1. List discovered configs and expected outcomes (PASS vs expected FAIL)
python3 scripts/run_tlc.py --list

# 2. Run TLC (gracefully skips if Java or tla2tools.jar is absent)
python3 scripts/run_tlc.py --jar /path/to/tla2tools.jar --workers auto

# 3. Strict CI mode (fails exit code 2 if Java or tla2tools.jar is missing)
python3 scripts/run_tlc.py --require-tlc --jar /path/to/tla2tools.jar --workers auto

# 4. Run the accompanying pytest wrapper
python3 -m pytest -q tests/test_formal_tla.py
```

### Copy-Paste SwarmCNS Formal Verification Card Template

Save a copy of this card into `<EPIC_DIR>/_cns/work/S6-01.md` (or create it with `cns/epic.py new`) to schedule a Formal Verification round in any epic:

```markdown
---
id: S6-01
title: "Formal verification & hardening pass for <SUBSYSTEM>"
stage: S6
lane: verification
gate: Beta
status: todo
kind: task
owner: null
depends_on:
  - S3-01
  - S3-02
decisions: []
spec:
  - "<EEE>_000_<XXX>_MASTER_ORCHESTRATION.md"
owns_paths:
  - "formal/"
  - "scripts/"
  - "tests/test_chaos_and_sim.py"
evidence:
  - "scripts/check_cns_invariants.py"
  - "formal/tla/<Flow>.tla"
  - "formal/lean/<Pkg>/<Matrix>.lean"
tags:
  - formal-verification
  - hardening
  - security
created: "YYYY-MM-DD"
updated: "YYYY-MM-DD"
---

# S6-01 — Formal verification & hardening pass for <SUBSYSTEM>

## Scope

Verify the concurrency, state-machine, and authorization invariants of `<SUBSYSTEM>` using the 4-layer Verification Pyramid without introducing toy models or weakening production behavior:

1. **AST CI Ratchets:** Enforce single-writer boundaries, lock ordering, and banned-API rules in `<ratchet_script>`.
2. **Chaos / Property Fuzzing:** Run `Hypothesis` / `fast-check` / `proptest` over `<pure_core_module>` for `>= 100` randomized seeds/sequences proving zero stuck or illegal states.
3. **Lean 4 Decision Matrix (if finite policy/gate exists):** Auto-export `<pure_gate_fn>` to `formal/lean/...`, verify `--check` drift gate passes, and compile with `0 sorry` and `0 axiom`.
4. **TLA+ / TLC Model (if concurrent locks/races exist):** Model `<source_files>` (`\* Models:` header), pass `<Flow>_Fixed.cfg` (`distinct states > 1`), and verify `<Flow>_Buggy.cfg` fails on the targeted race invariant.

Out of scope: trivial CRUD handlers, static layout/CSS, or models detached from live source files.

## Acceptance

- Static AST ratchet exits `0`.
- Chaos/property fuzzer passes with `0` invariant violations.
- Lean 4 `--check` reports `0` drift and `lake build` succeeds with `0 sorry` / `0 axiom`.
- TLC passes `*_Fixed.cfg` and fails `*_Buggy*.cfg` on the expected invariant.
- Fresh read-only reviewer confirms `Models:` accuracy and zero weakened assertions.

## Key facts

- Bounded TLC constants: `<Agents=..., Cards=..., MaxEpoch=...>`.
- Untested limits (e.g., network filesystems, unmodeled external services) recorded explicitly in `docs/VERIFICATION.md`.

## History

## Remaining

- Complete verification commands and attach exact outputs/hashes before releasing card.
```

### Honest Operational Boundaries

Even a green formal suite has explicit operational limits (see [Architecture](../ARCHITECTURE.md), [Security Model](../../SECURITY.md), and [Verification Record](../VERIFICATION.md)):

- **Bounded model checking vs. unbounded production:** TLC proves properties up to the finite constants in `.cfg` (for example, 2 agents and `MaxEpoch = 2`). Larger actor counts or unmodeled semantics (such as NFS/SMB locking vs. local POSIX `flock`) fall outside the model.
- **Model-to-code fidelity:** A TLA+ `.tla` file is only as honest as its `Models:` mapping. That is why SwarmCNS enforces `Models:` headers in `check_cns_invariants.py`, pairs every `_Fixed` spec with a failing `_Buggy*` counterexample, and auto-exports Lean 4 tables directly from Python instead of trusting hand-copied constants.
- **Workflow receipts are not proofs:** A card marked `done` in `_cns/work/` records workflow state—not mathematical truth or release approval. Always verify actual command output, `stale --strict`, and `docs/VERIFICATION.md` records.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[SwarmCNS Best Practices Handbook](CNS_BEST_PRACTICES_HANDBOOK.md)** — When to pair Crucibles and Cross-Seam Bug Hunts with `formal-verify`
- **[Large-Scale Lean 4 Proof Swarms Handbook](LEAN_PROOF_SWARMS_HANDBOOK.md)** — Running multi-agent Lean 4 theorem-proving campaigns (`--with-module lean`)
- **[Cross-Model Verification & Skeptic Handbook](CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md)** — Independent `Writer != Auditor` review paired with Lean 4 gate proofs
- **[Demo Project & Collision Lab Handbook](DEMO_AND_COLLISION_LAB_HANDBOOK.md)** — Running multi-process collision simulations and scale benchmarks
- **[Templates, Blueprints & Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md)** — Using the `formal-verify` template and `hardened-epic` blueprint
- **[Architecture](../ARCHITECTURE.md)** · **[Security Model](../../SECURITY.md)** · **[Verification Record](../VERIFICATION.md)**

[↑ Back to Top](#table-of-contents)
