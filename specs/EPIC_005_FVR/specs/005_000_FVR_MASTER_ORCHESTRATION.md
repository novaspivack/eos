# 005_000_FVR — Architectural Hardening, Formal Verification (TLA+ / Lean 4), Chaos Fuzzing & Multi-Swarm Simulation

> **Scope & Authority:** Governing design specification for `EPIC_005_FVR`. Dogfoods EOS's own formal-verification and architectural-hardening methodology inside `novaspivack/eos` **without adding any external runtime dependencies to installed consumer `eos/` copies** (`scripts/install.py` never copies `formal/`). Live status lives exclusively in `_eos/STATE.md`, `_eos/generated/DAG.md`, and `_eos/work/S*.md`.

---

## 1. Zero-Bloat Boundary (Optional for Contributors, Enforced in Formal CI)
- **Core runtime (`framework/`, installed to consumer `eos/`):** Remains strictly Python 3.10+ stdlib + `PyYAML` with zero Java, Lean, or Node runtime requirements.
- **Core local test suite (`python3 -m pytest -q`):** Remains fast, pure Python, and offline-runnable everywhere.
- **Formal & Simulation Suite (`formal/tla/`, `formal/lean/`, `scripts/run_tlc.py`, `scripts/export_eos_tables_to_lean.py`, `scripts/check_eos_invariants.py`, `examples/collision-lab/metaswarm_sim.py`):**
  - Lives strictly at repo root (never copied by `scripts/install.py`).
  - Runs automatically in `.github/workflows/formal.yml` (and locally whenever Java/TLC or Lean 4 `lake` are installed on the developer's machine; scripts report clear install instructions if absent rather than failing silently).

---

## 2. Wave 1 — Machine-Checked Concurrency & Governance Proofs (`S1-01`, `S1-02`)

### `S1-01` — TLA+ Concurrency Models (`formal/tla/` + `scripts/run_tlc.py`)
Model the two highest-risk concurrent protocols in EOS (every `.tla` file includes a `Models:` header listing the exact Python modules it models so `check_eos_invariants.py` catches drift):
1. **`EOSClaimReorder.tla` (`Models: framework/epic.py, framework/eos_control.py, framework/eos_board.py`):**
   - Models concurrent agents calling `claim_card` + humans calling `reorder_cards` / `quick_capture_card(top)` + `release_card`.
   - **Safety Invariants:**
     - `NoDoubleClaim`: at most one active agent holds any card at any state.
     - `NoOverlappingActivePaths`: on a shared checkout, no two active claims hold overlapping `owns_paths`.
     - `ClaimedCardImmutable`: human reorder/hold/priority never mutates an `in_progress` claimed card.
     - `PrecedenceRespected`: no agent claims a lower-priority card while a **locally eligible** (passing capacity + consent) unblocked higher-priority card is ready (unless explicitly `--ack-precedence`).
     - `NoNestedLockDeadlock`: `epic_lock` and `board_lock` are never held simultaneously (zero AB-BA cycles), with explicit post-claim rollback check modeled for `PausedBlocksNewClaims` & `NoOverlappingActivePaths` linearizability.
     - `ClaimEpochFencing`: stale zombie agents waking after `reclaim` never overwrite or release the new holder's claim.
   - Ship **`EOSClaimReorder_Fixed.cfg` (MUST PASS)** and **`EOSClaimReorder_Buggy.cfg` (MUST FAIL)** (demonstrating the pre-v0.7 non-atomic reorder or nested-lock race counterexample).
2. **`EOSControlSync.tla` (`Models: framework/eos_board.py`):**
   - Models multi-device sibling per-user orphan refs (`refs/eos/users/<handle>` + `refs/eos/control`), concurrent Pause/Resume/Check-In transitions, `archive_watermark_ts` non-resurrection, fail-closed corrupt `control.json`, and offline reservation merges.
   - **Safety Invariants:**
     - `PauseBeatsConcurrentResume`: concurrent offline Pause and Resume converge to `paused = TRUE`.
     - `PausedBlocksNewClaims`: while `paused = TRUE`, no new card claims or reservations are granted, while `checkin` replies and `unreserve` remain live.
     - `SingleWinnerReservation`: deterministic convergence on duplicate offline reservations across all clones.
     - `NoCrossUserMessageTamper`: User B's ref sync never alters User A's shard messages.
   - Ship **`EOSControlSync_Fixed.cfg` (MUST PASS)** and **`EOSControlSync_Buggy.cfg` (MUST FAIL)** (demonstrating naive LWW timestamp overwrite or pause-bypass).
3. **`scripts/run_tlc.py`:** Auto-discovers `formal/tla/*_Fixed.cfg` and `*_Buggy*.cfg`, runs TLC (`tla2tools.jar` via `java`), asserts **all `_Fixed` PASS and all `_Buggy*` FAIL** with clean summary output.

### `S1-02` — Lean 4 Finite Decision Matrix Proofs (`formal/lean/` + `scripts/export_eos_tables_to_lean.py`)
- **`scripts/export_eos_tables_to_lean.py` (`--write` / `--check`):** Auto-exports live finite tables directly from Python (`framework/eos_board.py`, `framework/epic.py`, `framework/eos_config.py`) into generated Lean 4 modules—zero hand-copied tables, `--check` fails CI on any drift!
- **`formal/lean/EOSFormal/GovernanceMatrix.lean`:** Proves via `decide` (`0 sorry`):
  - `observer` and unknown handles NEVER have write/broadcast/claim/pause authority under any messaging policy.
  - Under `leader_only`, non-leader roles NEVER broadcast to `@all`.
  - Under `moderated`, non-leader messages ALWAYS route to `pending_moderation` (never directly `approved`).
  - Only `leader` can approve/reject moderation items or override global pause.
- **`formal/lean/EOSFormal/ControlLattice.lean`:** Proves via `decide` (`0 sorry`) that the causal control-merge operator is commutative, idempotent, and strictly fail-safe (`merge(Paused, ConcurrentResumed) == Paused`), and that closed card states (`done`/`moved`/`dropped`) never silently revert to `in_progress` without explicit reopen.

---

## 3. Wave 2 — AST CI Ratchets, Chaos Fuzzing, Multi-Swarm Simulator & Formal CI (`S2-01`, `S2-02`)

### `S2-01` — AST Invariants Ratchet, Property Chaos Fuzzing & 6-Coordinator Metaswarm Simulator
1. **`scripts/check_eos_invariants.py` (stdlib AST — runs in `<1s` in standard CI too!):**
   - Enforces stdlib + `yaml` + sibling-EOS-only imports across `framework/**` and `scripts/**`.
   - Forbids `eval`, `exec`, `pickle`, `marshal`, `yaml.load` (explicitly allowlisting ONLY the single `eos_config.yaml_safe_load` `CSafeLoader` helper), `os.system`, `subprocess(..., shell=True)`, runtime `os.umask(...)`, and unallowlisted `importlib.import_module`.
   - Verifies zero nested `epic_lock` + `board_lock` calls inside any function in `framework/epic.py` or `framework/eos_board.py`.
   - Verifies zero `openDialogSafe` or unsafe `file:` links in `framework/site_assets/app.js` and zero external CDN URLs in `framework/site_assets/`.
   - Verifies `formal/tla/*.tla` `Models:` sync and Lean table drift (`--check` when Lean files exist).
   - Verifies public-repo `specs/` hygiene (per `D-20261205-03`): scans tracked `specs/**` for common API keys/tokens/PEM private keys, `.env` secrets, and local-machine home paths (`/Users/...` outside sanitized doc examples) so public roadmap cards never leak credentials or private paths.
2. **`tests/test_chaos_and_sim.py`:**
   - Pure-Python seeded stateful chaos fuzzer (uses `hypothesis` if installed, plus deterministic built-in `random.Random` trace fuzzer so it ALWAYS runs in zero-dep `pytest`!) firing 200+ randomized operation sequences (`claim`, `release`, `reclaim`, `reorder_cards` with `expected_queue_rev` CAS, `quick_capture_card(top)`, `pause`, `post_while_paused`, `checkin`, `resume`, `reserve`, `unreserve`, `archive`, `sync_git_ref`) and asserting all invariants after EVERY step (including `claim_epoch` zombie wakeup and `archive_watermark_ts`).
   - Node-based UI state/reducer chaos test (using `node` stdin script on `app.js` helpers/filters/escapers — zero npm install!) verifying XSS escaping, filter stability, `fetchSeq` monotonicity, and draft preservation under rapid live refreshes.
3. **`examples/collision-lab/metaswarm_sim.py`:**
   - Standalone runnable **6-coordinator multi-process Metaswarm simulator** (spawns 6 real OS processes across 2 cloned repos + bare remote) concurrently racing card claims, dynamic `owns_paths` expansions, Kanban reorders, emergency Pause + check-ins + Resume, reservations, rolling archive rollovers, and `refs/eos/users/*` syncs—PLUS a `--scale-bench` mode (50 epics / 1,500 cards) asserting p95 latency budgets (`claim < 100ms`, warm `collect_repo_snapshot < 100ms`, `board poll < 15ms`, `search_messages(20 archives) < 30ms`)!

### `S2-02` — Optional Formal CI Workflow & Verification Docs
- Add `.github/workflows/formal.yml` (`on: [pull_request, workflow_dispatch]`, `permissions: { contents: read }`, SHA-pinned actions) running:
  1. `python3 scripts/check_eos_invariants.py`
  2. `python3 scripts/run_tlc.py` (downloading pinned `tla2tools.jar` with SHA-256 verification)
  3. `python3 scripts/export_eos_tables_to_lean.py --check` + `(cd formal/lean && lake build)` (verifying `0 sorry`)
  4. `python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30`
- Document exact local & CI formal verification commands in `docs/VERIFICATION.md`, `README.md`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, and `CHANGELOG.md`.

### `S2-03` — Final `README.md` Information Architecture, Clickable TOC & `QUICKSTART.md` Sync Pass
- **Executed strictly LAST** after all v0.7 features, screenshots, and formal proofs are live and verified:
  1. **Clickable Top Table of Contents (`README.md`):** Add a crisp, scannable TOC right below the cover hero & *What's New* callout with verified GitHub-anchor links to every major section, plus subtle **`[↑ Back to Top](#table-of-contents)`** links at the end of every major section.
  2. **Readability & Narrative Flow Audit:** Review the exact section order and prose so a first-time visitor moves naturally from *What EOS Is & Why → 2-Minute Quick Start → Core Vocabulary → Metaswarms, Multi-IDE & Multi-User Security → Visual Dashboard Tour → Formal Verification & Guardrails → Optional Theory Module → Contributing & Credits → Operational Boundaries & Docs*, eliminating repetition and keeping `docs/images/eos-cover.png` untouched.
  3. **Modernized `QUICKSTART.md` + Single-Source Sync:** Rewrite the outdated 38-line `v0.1` `QUICKSTART.md` into a crisp, standalone 2-minute Quick Start (`install --with-starter`, Dashboard `--writable`, atomic `claim`/`release`, Metaswarms `board`, Pause/Resume) strictly synchronized with `README.md`'s Quick Start section, and add an automated link/anchor + Quickstart parity check in `tests/`.
