# Practical Formal Verification for Every Epic (TLA+, Lean 4, Fuzzing & AST Ratchets)

Modern AI coding agents can ship multi-file features in minutes—and introduce subtle concurrency races, state-machine deadlocks, permission mismatches, or drifting architectural assumptions just as fast. **Formal verification** is how you turn "the happy-path tests look green" into **machine-checked proof** that your hardest invariants actually hold.

This handbook explains in plain English what formal verification is (and is not), when to use it on an epic (and when to skip it), how the **4-layer EOS Verification Pyramid** works in practice, and how to wire a Formal Verification round into any project using a copy-paste EOS card template.

## Table of Contents

1. [What Formal Verification Is (and Is Not)](#what-formal-verification-is-and-is-not)
2. [When to Formalize and What to Skip](#when-to-formalize-and-what-to-skip)
3. [The 4-Layer EOS Verification Pyramid](#the-4-layer-eos-verification-pyramid)
4. [Layer 1: Static AST and Hygiene CI Ratchets](#layer-1-static-ast-and-hygiene-ci-ratchets)
5. [Layer 2: Stateful Chaos and Property Fuzzing](#layer-2-stateful-chaos-and-property-fuzzing)
6. [Layer 3: Lean 4 Finite Decision Matrices](#layer-3-lean-4-finite-decision-matrices)
7. [Layer 4: Surgical TLA+ and TLC Concurrency Models](#layer-4-surgical-tla-and-tlc-concurrency-models)
8. [Step-by-Step Guide: Adding Formal Verification to Your Epic](#step-by-step-guide-adding-formal-verification-to-your-epic)
9. [Copy-Paste EOS Formal Verification Card Template](#copy-paste-eos-formal-verification-card-template)
10. [Honest Operational Boundaries](#honest-operational-boundaries)

---

## What Formal Verification Is (and Is Not)

Think of testing versus formal verification like inspecting a bridge:

- **Unit and integration tests** drive a few specific trucks across the bridge. If they pass, you know those trucks made it across—not whether a weird combination of wind, two trucks passing mid-span, and a lane closure will collapse it.
- **Formal verification** checks **every possible reachable scenario** (up to your model's finite bounds or algebraic domain) against mathematical invariants you state explicitly—such as *"two agents can never hold the same card at once"* or *"an MCP `readonly` profile can never execute a write or human-only escape."*

What formal verification **is**:

- A **design and bug-finding accelerator** that catches corner-case races, authorization leaks, and state-machine deadlocks *before* users hit them in production.
- A **living drift detector** when connected directly to production source files (via AST checks, auto-exported decision tables, and `Models:` sync headers).

What formal verification **is not**:

- **Not a silver bullet:** A TLA+ spec only proves properties about the abstraction you wrote. If your model omits a lock or assumes atomic network delivery when production does two separate writes, the model can pass while production breaks.
- **Not a replacement for real tests:** You still need real subprocess/API/UI integration tests, chaos simulations, and visual QA against the actual runtime.
- **Not an all-or-nothing academic rewrite:** You do not need to prove an entire web app or kernel in Coq/Lean. Surgical verification targets **only the 5–15% of code where bugs are catastrophic or concurrent**.

[↑ Back to Top](#table-of-contents)

---

## When to Formalize and What to Skip

Apply formal verification **surgically** during stabilization waves, before Beta/production/real-money launches, or whenever a subsystem exhibits recurring state or concurrency bugs (see [EPIC_DEVELOPMENT_DISCIPLINE.md](../../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md)).

### High-ROI Targets (DO Formalize)

- **Multi-actor concurrency, locks, leases, and retries:** Card claiming, Kanban reorder CAS, emergency Pause/Resume across peers, webhook deduplication, payment/ledger settlement, background job leasing.
- **Finite authorization, policy, and routing matrices:** RBAC role-permission tables, zero-trust claim gates, MCP tool-tier gating, moderation/escalation decision trees, finite state-transition tables.
- **Pure-core parsers, planners, and UI reducers:** Complex async client state machines (`requestGen` / abort / unmount handling), YAML/Markdown front-matter codecs, dependency-graph topological checks.
- **Repo-wide architectural invariants:** Zero external runtime dependencies, banned unsafe APIs (`eval`, `shell=True`, unsafe `yaml.load`), lock-ordering rules, secret/path hygiene.

### Low-ROI Targets (DO NOT Formalize)

- **Trivial CRUD endpoints and simple forms:** Standard create/read/update/delete handlers with a single database constraint are cheaper and clearer to cover with integration tests.
- **Pure styling, layout, and copy:** Visual QA (`site serve`, screenshots, contrast checks) beats formal models here.
- **Disconnected toy models:** Never write a hand-copied TLA+ or Lean file that isn't tied to real source paths (`Models:` header or auto-generated table export). A formal model that silently drifts from the code creates false confidence.

[↑ Back to Top](#table-of-contents)

---

## The 4-Layer EOS Verification Pyramid

EOS organizes verification into four complementary layers—ordered from fastest feedback (`<1s` on every commit) to deepest concurrency proof:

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

Each layer catches a different defect class:

| Layer | Speed | What It Catches | EOS Reference Implementation |
| :--- | :--- | :--- | :--- |
| **1. Static AST Ratchets** | `<1s` | Disallowed imports, unsafe APIs, nested locks, XSS/CDN leaks, Unicode tags, formal drift | [`scripts/check_eos_invariants.py`](../../scripts/check_eos_invariants.py) |
| **2. Chaos & Property Fuzzing** | `1s–25s` | Crash/interleave bugs, UI stuck states, monotonic epoch leaks, multi-process lock contention | [`tests/test_chaos_and_sim.py`](../../tests/test_chaos_and_sim.py), `examples/collision-lab/metaswarm_sim.py` |
| **3. Lean 4 Decision Matrices** | `2s–15s` | Missing match arms, policy precedence holes, privilege escalations in finite gates | [`scripts/export_eos_tables_to_lean.py`](../../scripts/export_eos_tables_to_lean.py), `formal/lean/` |
| **4. TLA+ / TLC Concurrency** | `0.5s–30s` | Interleaving races, lock-order deadlocks, stale-epoch zombies, Pause-vs-Resume races | [`scripts/run_tlc.py`](../../scripts/run_tlc.py), `formal/tla/` |

[↑ Back to Top](#table-of-contents)

---

## Layer 1: Static AST and Hygiene CI Ratchets

Static AST ratchets inspect your repository's syntax trees and files in under one second using **only the Python standard library**—meaning contributors and CI get instant guardrails with zero extra packages.

### What EOS Enforces in the Static AST Ratchet

Run it locally anytime:

```sh
python3 scripts/check_eos_invariants.py
```

In the EOS repository, [`scripts/check_eos_invariants.py`](../../scripts/check_eos_invariants.py) checks ten concrete invariants:

1. **Zero-dependency import boundary:** Every module under `framework/`, `scripts/`, and `modules/` may import only Python stdlib modules, `yaml` (`PyYAML`), or sibling EOS modules. Strictly forbids `framework/ -> modules/` imports and cross-module `modules/A -> modules/B` imports, enforces tight relative/nested import containment, and permits only the targeted `scripts/export_eos_tables_to_lean.py -> lean_audit` allowlist.
2. **Dangerous API bans:** Forbids `eval()`, `exec()`, `__import__()`, `pickle`, `marshal`, `os.system()`, `os.popen()`, `subprocess(..., shell=True)`, runtime `os.umask()` outside `_atomic.py`, unallowlisted `importlib.import_module()`, unallowlisted `importlib.util.spec_from_file_location()`, and raw `yaml.load()` outside explicit safe loaders (`eos_config.yaml_safe_load`, `claim_store.parse`).
3. **Lock-order discipline:** AST-walks every `with` block in `framework/` and `modules/` and fails if `epic_lock(...)` and `board_lock(...)` are ever nested inside one another in either order.
4. **Dashboard & embed UI asset hygiene:** Scans `framework/site_assets/` to ban `openDialogSafe`, `window.open('file:...')`, and external CDN `<script>`/`<link>`/URL tags, and enforces zero `innerHTML`, `outerHTML`, `insertAdjacentHTML`, and `document.write` in `eos-widget.js` and `embed.html`.
5. **HTTP POST security gate enforcement:** AST-checks `framework/eos_site.py` to ensure `_RepoContext.writable` honors `forced_readonly`, `_handle_post` runs top-level `_check_host()`, and every mutating `POST` route gates on `ctx.writable` and `_check_csrf(ctx)` before reading payloads or mutating state (and read-only `POST /api/rules-check` enforces `_check_csrf(ctx)` with zero mutations).
6. **`ops` PII/secret tracked-file gate:** Rejects Git-tracked private/CRM/ops export paths (`.eos-local`, `.eos-board`, `.eos-chat`, `.eos-site`, `founder-private`, `*.pem`/`*.key`/`*.p12`, non-example `.env*`, `ops-export*`/`crm-export*`/`pii-dump*`) and raw PII/secret leaks in tracked `CRM-*`/ops data files.
7. **Invisible Unicode tag ban:** Scans tracked text files for hidden Unicode tag characters (`U+E0000..U+E007F`) used in prompt-injection smuggling.
8. **Core instruction isolation:** Ensures `instructions/AGENTS.example.md` and `instructions/EOS_AGENT_RULES.md` stay free of optional `theory` module keywords and peer templates forbid `file://` links.
9. **Public secret & local-path hygiene:** Scans `specs/`, `docs/`, `framework/`, `modules/`, `scripts/`, `README.md`, and `QUICKSTART.md` for API keys, PEM headers, and local `/Users/<name>/` or `/home/<name>/` paths.
10. **Formal verification sync:** Verifies every `formal/tla/*.tla` has a `Models: <path>` header pointing to an existing repo file, and runs `scripts/export_eos_tables_to_lean.py --check` to ensure zero drift between Python code and Lean proofs.

### Applying AST Ratchets in Your Own Project

When adopting AST ratchets in an application repo:

- Store non-increasing baseline ceilings (e.g., `state-writes`, `cross-layer-imports`, `any-baseline`) in a committed JSON ratchet file so violation counts can only stay flat or decrease.
- Add a `formal-model-sync` check so any PR touching a file listed in a `.tla` `Models:` header must either update the model or record an explicit `Model-unchanged: <reason>` note.

[↑ Back to Top](#table-of-contents)

---

## Layer 2: Stateful Chaos and Property Fuzzing

Before jumping to TLA+ or Lean, **stateful fuzzing and property-based testing** catch the majority of real implementation bugs directly against your live functions, disk locks, and UI reducers.

### Tooling by Language Stack

- **Python (`Hypothesis`):** Install `hypothesis` in dev dependencies and write `@given(...)` properties over pure zero-I/O functions (idempotency, conservation, round-trip parsing, monotonic epochs) plus stateful `RuleBasedStateMachine` sequences.
- **TypeScript / JavaScript (`fast-check`):** Lift complex frontend state into framework-free discriminated-union reducers (zero React/DOM imports) and run `fc.assert(fc.property(...))` across randomized latency, out-of-order responses, `AbortError`, `5xx`/HTML errors, rapid tab switches, and double-submits to prove **zero stuck UI states**.
- **Rust (`proptest`):** Add `proptest` under `[dev-dependencies]` and fuzz transition sequences and codecs with `cargo test`.

### How EOS Runs Layer 2 Fuzzing and Simulation

EOS pairs deterministic seeded chaos fuzzers with a real multi-process OS simulator:

```sh
# Deterministic stateful chaos fuzzer + Node UI reducer/XSS chaos + simulator smoke
python3 -m pytest -q tests/test_chaos_and_sim.py

# 6 real OS processes concurrently racing claims, reorders, reservations, pause & Git sync
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json

# 50-epic / 1,500-card latency & invariant benchmark
python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json
```

As recorded in [VERIFICATION.md](../VERIFICATION.md), [`tests/test_chaos_and_sim.py`](../../tests/test_chaos_and_sim.py) runs:

- Seeded randomized operation sequences (`claim`, `release`, `reclaim` with `claim_epoch` fencing, `reorder_cards` with `expected_queue_rev` CAS, `quick_capture_card`, `pause`, `checkin`, `resume`, `reserve`, `unreserve`, `archive` with `archive_watermark_ts`, and `sync_git_ref`).
- A Node-based UI reducer/XSS chaos pass against `framework/site_assets/app.js` (testing XSS/URL payloads, monotonic `fetchSeq` guards, randomized chronology merges, and Kanban sort parity).

[↑ Back to Top](#table-of-contents)

---

## Layer 3: Lean 4 Finite Decision Matrices

Hand-written authorization tables and multi-dimensional `if/elif` trees rot quickly: someone adds a fourth role or a new flag, misses one branch, and silently allows an unsafe action. **Lean 4 finite decision matrix proofs** eliminate that failure mode completely—without requiring PhD-level theorem proving.

### The Core Pattern: Auto-Export From Live Source + `decide`

Never transcribe a policy table into Lean by hand. Instead:

1. **Extract a pure, finite decision function** in your application code (zero I/O, bounded enums/booleans as inputs, enum/boolean decision as output).
   - Examples in EOS: `eos_trust.evaluate_zero_trust_claim_gate(...)` (`384` finite input states), `eos_mcp.evaluate_mcp_tool_gate(...)` (`12` finite states), and `eos_orchestrator.evaluate_orchestrator_authority_gate(...)` (`1,296` finite gate states).
2. **Write an auto-exporter script** (like [`scripts/export_eos_tables_to_lean.py`](../../scripts/export_eos_tables_to_lean.py)) that imports the live code, evaluates every combination in the finite space, and generates `formal/lean/<Pkg>/<Matrix>.lean`.
3. **Prove universal invariants via Lean's kernel `decide` tactic:** Because the input types are finite `inductive` enums (`deriving DecidableEq, Repr, BEq`), Lean exhaustively checks every case at compile time with **zero `sorry`**, **zero custom `axiom`**, and **zero Mathlib** (pure Lean 4 core builds in seconds).
4. **Gate CI on `--check` + `lake build`:** If someone changes the live Python function without regenerating and re-proving the Lean file, `--check` fails immediately.

### EOS Lean 4 Modules and Commands

EOS verifies **74 public machine-checked `decide` theorems** across **9 Lean 4 modules** in `formal/lean/EOSFormal/` (`0 sorry`, `0 axiom`, zero Mathlib, `lake -d formal/lean build` builds `22` jobs cleanly; see [VERIFICATION.md](../VERIFICATION.md)):

- `GovernanceMatrix.lean` — `10` theorems over the `45`-arm `evaluateMessaging` matrix and `15`-arm role rank matrix.
- `ControlLattice.lean` — `14` theorems over the causal Pause/Resume lattice (`201` arms) and card lifecycle transitions.
- `ZeroTrustClaimMatrix.lean` — `9` theorems over all `384` finite states of `eos_trust.evaluate_zero_trust_claim_gate`.
- `McpProfileMatrix.lean` — `6` theorems over all `12` finite states of `eos_mcp.evaluate_mcp_tool_gate` (proving `human_only_escape` always returns `deny_human_only` across `readonly`, `cos`, and `full`).
- `CommunityMembershipMatrix.lean` — `7` theorems over all `288` finite states of `eos_community.evaluate_community_membership_gate` (proving non-leaders never accept/decline/kick, revoked members cannot escalate, and unsigned identities cannot mutate membership).
- `PublicExportFilterMatrix.lean` — `8` theorems over all `216` finite states of `eos_site.evaluate_public_export_filter` (proving private streams, `ops` PII, `repo_root`, `board`, and `owner_inbox` are unconditionally stripped).
- `PortfolioHttpGateMatrix.lean` — `5` theorems over all `144` finite states of `eos_site.evaluate_portfolio_http_gate` (proving invalid Host/Origin fails closed, untrusted/read-only repos and cross-repo CSRF mismatches never mutate, and disallowed HTTP methods fail closed).
- `LeanProofAuditMatrix.lean` — `5` theorems over all `48` finite states of `lean_audit.evaluate_lean_proof_audit_gate` (proving `sorryAx`, `native_decide`, or custom axioms never yield `accept`, and unallowlisted metaprogramming, protected spec changes, or unsandboxed runs never silently `accept`).
- `OrchestratorAuthorityMatrix.lean` — `10` public theorems (+ `9` private bridge lemmas) over all `1,296` finite gate states of `eos_orchestrator.evaluate_orchestrator_authority_gate` (proving monotonic Master→Parent→Project policy inheritance, bounded-depth/cycle termination at Root Human, and unconditional denial of human-only escapes at every depth).

Run the sync check and Lean compiler locally:

```sh
# Verify Lean files match live Python code (0 drift)
python3 scripts/export_eos_tables_to_lean.py --check

# Regenerate Lean files after an intentional policy change
python3 scripts/export_eos_tables_to_lean.py --write

# Compile all proofs with Lean 4 (0 sorry, 0 axiom)
lake -d formal/lean build
```

You can also run the pytest suite covering Lean export consistency:

```sh
python3 -m pytest -q tests/test_formal_lean.py
```

[↑ Back to Top](#table-of-contents)

---

## Layer 4: Surgical TLA+ and TLC Concurrency Models

Unit tests rarely hit the exact 2-microsecond interleaving where Thread A reads a lock, Thread B pauses the swarm, and Thread A writes stale state. **TLA+ with the TLC model checker** explores every possible step interleaving within small bounded constants (for example, 2 agents, 2–3 cards, epoch `0..2`).

### Two Non-Negotiable Rules for TLA+ Specs

1. **Honest Lock Granularity (`Models:` header):** Declare `\* Models: <repo-relative source files>` at the top of every `.tla` module, and split actions at the *real* lock boundaries in your code. In [`formal/tla/EOSClaimReorder.tla`](../../formal/tla/EOSClaimReorder.tla), claiming a card releases `epic_lock` before checking `board_lock`—the model reflects that two-phase boundary explicitly instead of pretending the whole operation is one atomic step.
2. **Mandatory Negative `*_Buggy*.cfg` Counterexample:** Every passing `*_Fixed.cfg` specification **must** be paired with at least one `*_Buggy*.cfg` configuration that flips a race toggle (e.g., `AllowBuggyRace = TRUE` in `EOSClaimReorder_Buggy.cfg`) and **fails TLC by violating a real invariant**. If your buggy config doesn't fail, your invariant or model is vacuous!

### EOS TLA+ Models and Runner

EOS ships **4 TLA+ models** (**8 configs**: `4` Fixed PASS, `4` Buggy FAIL counterexamples) under `formal/tla/`:

- `EOSClaimReorder.tla` (`Models: framework/epic.py`, `framework/eos_board.py`): `EOSClaimReorder_Fixed.cfg` passes `11,448` distinct states; `EOSClaimReorder_Buggy.cfg` intentionally fails `NoNestedLockDeadlock` in `22` states.
- `EOSControlSync.tla` (`Models: framework/eos_board.py`, `framework/eos_control.py`): `EOSControlSync_Fixed.cfg` passes `2,922,408` distinct states; `EOSControlSync_Buggy.cfg` intentionally fails `PauseBeatsConcurrentResume` in `1,822` states.
- `EOSCommunityApplicationFlow.tla` (`Models: framework/eos_community.py`): `EOSCommunityApplicationFlow_Fixed.cfg` passes `401` distinct states; `EOSCommunityApplicationFlow_Buggy.cfg` intentionally fails `RevokedNeverReplaysInvite` in `200` states.
- `EOSPortfolioCsrfIsolation.tla` (`Models: framework/eos_site.py`): `EOSPortfolioCsrfIsolation_Fixed.cfg` passes `270` distinct states; `EOSPortfolioCsrfIsolation_Buggy.cfg` intentionally fails `NoCrossRepoCsrfMutation` in `39` states.

Run TLC locally using [`scripts/run_tlc.py`](../../scripts/run_tlc.py):

```sh
# List discovered configs and expected outcomes (PASS vs expected FAIL)
python3 scripts/run_tlc.py --list

# Run TLC (gracefully skips if Java or tla2tools.jar is absent)
python3 scripts/run_tlc.py --jar /path/to/tla2tools.jar --workers auto

# Strict CI mode (fails exit code 2 if Java or tla2tools.jar is missing)
python3 scripts/run_tlc.py --require-tlc --jar /path/to/tla2tools.jar --workers auto
```

Run the accompanying pytest wrapper:

```sh
python3 -m pytest -q tests/test_formal_tla.py
```

[↑ Back to Top](#table-of-contents)

---

## Step-by-Step Guide: Adding Formal Verification to Your Epic

Follow this sequence whenever an epic introduces concurrent state transitions, authorization matrices, or critical invariants:

### Step 1: Decide Scope Before Writing Specs

- Identify the **1–3 high-risk invariants** (never formalize simple CRUD).
- Add a dedicated **Formal Verification & Hardening** card (`stage: S6` or `S5`) inside the epic, wired with `depends_on:` after the core implementation wave stabilizes and before the Gate Close / Release card.

### Step 2: Refactor State Owners Into Pure Cores

- Ensure each persisted status or policy gate lives in **one authoritative owner module**.
- Extract decision tables into **pure, zero-I/O functions** over small finite types so both Lean 4 and `Hypothesis`/`fast-check` can test them directly without mocks or DB fixtures.
- Use explicit CAS fields (`expected_queue_rev`, `claim_epoch`, `pause_epoch`) on shared writes.

### Step 3: Add `.gitignore` Entries for Formal Caches

Keep local TLC state dumps and Lean build caches out of Git:

```gitignore
formal/tla/.cache/
formal/tla/states/
formal/tla/*_TTrace_*
formal/lean/.lake/
formal/lean/lake-manifest.json
```

*(Note: verify `tla2tools.jar` via a committed SHA-256 checksum file in CI rather than committing the binary jar.)*

### Step 4: Implement the Pyramid Bottom-Up

1. **Add/update AST ratchets** (`scripts/check_eos_invariants.py` or your project's equivalent) for banned APIs, lock ordering, and single-writer boundaries.
2. **Add property & chaos fuzz tests** (`Hypothesis`, `fast-check`, or `proptest`) asserting algebraic laws and zero stuck states under out-of-order/failure sequences.
3. **Export finite decision tables to Lean 4** (if the epic changes or adds an authorization/routing matrix) and prove the properties with `decide` (`0 sorry`, `0 axiom`).
4. **Write a bounded TLA+ spec** (if the epic introduces concurrent locks, multi-actor protocols, or crash/recovery races) with `\* Models:`, `*_Fixed.cfg`, and a failing `*_Buggy*.cfg`.

### Step 5: Verify and Bind Evidence

Run the full verification loop and record exact command outputs in the card's `evidence:` before releasing:

```sh
python3 scripts/check_eos_invariants.py
python3 scripts/run_tlc.py --require-tlc --jar /path/to/tla2tools.jar --workers auto
python3 scripts/export_eos_tables_to_lean.py --check
lake -d formal/lean build
python3 -m pytest -q tests/test_chaos_and_sim.py tests/test_formal_lean.py tests/test_formal_tla.py
```

[↑ Back to Top](#table-of-contents)

---

## Copy-Paste EOS Formal Verification Card Template

Save a copy of this card into `<EPIC_DIR>/_eos/work/S6-01.md` (or create it with `eos/epic.py new` and fill in the body) to schedule a Formal Verification round in any epic:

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
  - "scripts/check_eos_invariants.py"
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

[↑ Back to Top](#table-of-contents)

---

## Honest Operational Boundaries

Even a green formal suite has well-defined boundaries (see [ARCHITECTURE.md](../ARCHITECTURE.md) and [VERIFICATION.md](../VERIFICATION.md)):

- **Bounded model checking vs. unbounded production:** TLC proves properties up to the finite constants in `.cfg` (for example, 2 agents and `MaxEpoch = 2`). Larger N or unmodeled interactions (like NFS/SMB lock semantics vs. local POSIX `flock`) fall outside the model.
- **Model-to-code fidelity:** A TLA+ `.tla` file is only as honest as its `Models:` mapping. That is why EOS enforces `Models:` headers in `check_eos_invariants.py`, pairs every `_Fixed` spec with a failing `_Buggy*` spec, and auto-exports Lean 4 tables directly from Python instead of trusting hand-copied constants.
- **Workflow receipts are not proofs:** A card marked `done` in `_eos/work/` records workflow state—not mathematical truth or release approval. Always verify actual command output, `stale --strict`, and `VERIFICATION.md` records.

[↑ Back to Top](#table-of-contents)
