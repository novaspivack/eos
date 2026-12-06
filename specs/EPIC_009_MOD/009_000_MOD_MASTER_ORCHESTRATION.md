# 009_000_MOD — Composable Optional Modules: `experiments`, `releases`, and `ops`

**Epic:** `specs/EPIC_009_MOD`  
**Depends On:** `specs/EPIC_008_BPL` (`S1-01` Module Core Foundation)  
**Target Release:** EOS `v1.0.0`

---

## 1. Goal & Composability Contract

Expand EOS's opt-in `modules/` ecosystem with three zero-dependency domain modules that compose cleanly alongside `modules/theory/` (and `modules/lean/`):

- **`modules/experiments/`** — Git-native Eval/Benchmark ledger & Karpathy-style **AutoResearch** swarm optimization ratchet.
- **`modules/releases/`** — Release engineering, auto-changelogs from `done` cards, mandatory pre-release gates, and blameless incident postmortems.
- **`modules/ops/`** — Structured CRM & outreach cadence with Chief of Staff MCP overdue radar and a **hard PII-commit guard**.

Every module remains **100% invisible** unless installed via `scripts/install.py --with-module <name>` and enabled in `eos_repo_config.yaml` (`modules: [...]`), contains zero non-stdlib/PyYAML imports, never imports core internals improperly or sibling modules (`modules/A` -> `modules/B` banned by `check_eos_invariants.py`), and returns strictly JSON-primitive data-only Dashboard projections under `snapshot["modules"][name]`.

---

## 2. Module Designs

### A. `modules/experiments/` (`S1-01`)
- **Generalized Mechanical-Oracle Scope (ML + Theoretical Research):** Not limited to LLM/ML training! Supports **any problem with a fast, deterministic, hard-to-game mechanical oracle** (`eval.py` or shell command) evaluating declared `editable_paths` (default single `target.*`): ML validation loss, **Lean 4 proof `sorry`-burndown** (`target.lean` + `lake build` kernel oracle), **extremal math / combinatorics / counterexample hunting** (admissibility + bound/violation score), **mathematical physics / variational ansatzes / symbolic discovery** (`SymPy`, exact conservation laws, PDE residuals, held-out test regimes), and **constructive bound / circuit depth minimization**.
- **Stage & Schema:** `EXTRA_STAGES = ("EXP",)`. Typed `CARD_SCHEMA`: `metric_name: str`, `metric_direction: enum:min,max`, `strategy: enum:greedy,beam`, `beam_width: int`, `oracle_type: enum:mechanical,benchmark,proof_kernel`, `eval_cmd: str`, `eval_script_sha256: str`, `timeout_sec: int`, `editable_paths: list[str]`, `baseline_sha: str`, `baseline_value: float`, `candidate_value: float`, `keep_decision: enum:pending,keep,discard,beam_keep`, `parent_exp: str`, `wave: int`.
- **Append-Only Ledger:** `_eos/experiments/ledger.jsonl` records every evaluated run's commit/snapshot SHA, params, strategy, metric value, delta, wall-time, oracle SHA-256, and keep/beam_keep/discard verdict so negative results are preserved and swarms never repeat dead ends.
- **Karpathy AutoResearch Swarm Ratchet + Top-$k$ Beam/Archive (`epic.py exp ...`):**
  - `exp evaluate --wave <N> --epic <DIR> [--strategy greedy|beam] [--beam-width 3]`:
    - Verifies locked oracle integrity (`eval_script_sha256` unchanged before scoring — zero oracle tampering).
    - In **`greedy`** mode: marks the single best strictly improving candidate `keep` (advancing the frontier) and marks non-improving runs `discard` + `done`.
    - In **`beam`** mode (for rugged theoretical landscapes where paradigm leaps look temporarily worse before clicking): preserves the top-$k$ distinct candidates (`beam_keep`) in the frontier archive rather than discarding every non-monotonic step immediately.
  - **Safe Discard Isolation (NO destructive `git reset --hard` on `main` or shared checkouts):** Never runs `git reset --hard HEAD~1` on `main` or shared trees; discard/restore operates strictly on a dedicated disposable experiment branch/worktree (`exp/<slug>`) or via non-destructive snapshot restore of only the declared `editable_paths` while preserving every candidate diff in `ledger.jsonl`.
  - **Anti-Goodhart & Split-Discovery Design:** Warns loudly against using subjective LLM-as-judge scalar scores inside `eval.py` (which Goodhart-hack over 50 rounds); composes cleanly with `modules/theory/` and `modules/lean/` via **Split Discovery → Ratchet** (divergent conceptual/architectural exploration first, then hand concrete candidates to `modules/experiments/` for mechanical ratcheting).
  - `exp compare <EXP-A> <EXP-B>` & `exp leaderboard [--epic <DIR>]`.
- **Validation (`validate --strict`):** Refuses `keep_decision: keep` unless `baseline_value` + `candidate_value` strictly improve in `metric_direction` (unless an explicit `D-*` override decision is cited); forbids `>1` `keep` per wave in `greedy` mode and `>beam_width` `beam_keep` in `beam` mode; verifies `eval_script_sha256` match when pinned.

### B. `modules/releases/` (`S1-02`)
- **Stages & Schema:** `EXTRA_STAGES = ("REL", "INC")`. Typed `CARD_SCHEMA`: `release_tag: str`, `previous_tag: str`, `release_gates: list[str]`, `rollback_plan: str`, `incident_severity: enum:SEV0,SEV1,SEV2,SEV3`, `root_cause_card: str`, `action_items: list[str]`.
- **CLI (`epic.py release ...`):**
  - `release draft --tag <vX.Y.Z> --since <prev_tag>`: collects `done` cards and decisions since `previous_tag` into a clean Markdown `CHANGELOG.md` draft.
  - `release gate-check <REL-ID>` & `release postmortem <INC-ID>`.
- **Validation (`validate --strict`):** Blocks marking `REL-*` `done` while any `depends_on`, open `P0`/`P1` `BUG-*`, or open `SEV0`/`SEV1` `INC-*` remains unresolved, or if `rollback_plan` is missing. Requires `INC-*` `done` to link `root_cause_card` or preventive `action_items`.

### C. `modules/ops/` (`S1-03`)
- **Stage & Schema:** Reuses core `CRM` ledger stage (`pipeline_stage:`, `contact:`, `org:`, `account:`, `last_touch:`, `next_due:` — strictly avoiding collision with core `stage:`) and adds `cadence_days: int`, `pii_redacted: bool`.
- **CLI & MCP (`epic.py ops ...`, MCP `eos_ops_due` in `read` tier):**
  - `ops due [--days 7] [--json]`: overdue & upcoming follow-ups radar for Chief of Staff morning briefings.
  - `ops touch <CRM-ID> --note "..."`: updates `last_touch` and recomputes `next_due = today + cadence_days`.
  - `ops pii-scan [--strict]`: scans Git-tracked (non-gitignored) `CRM-*` cards for raw emails, phone numbers, SSNs, postal addresses, and secret tokens.
- **Hard PII-Commit Guard:** `validate --strict` fails if any Git-tracked `CRM-*` card in a public/non-gitignored stream contains unredacted PII unless `pii_redacted: true` and clean; `ops` is unconditionally excluded from `site export-public`.

---

## 3. Trusted Packaging & AST Isolation (`S2-01`)

- Update `scripts/install.py` and `scripts/install_global.py` to install all official `modules/*` into `0444` `~/.eos/trusted/modules/` and pin every file SHA-256 in `OFFICIAL_MANIFEST.json` / `EOS_MANIFEST.json`.
- Extend `scripts/check_eos_invariants.py`: scan `modules/**/*.py` for stdlib+PyYAML purity, banned APIs, zero `framework/ -> modules/` imports, zero cross-module `modules/A -> modules/B` imports, and `importlib.util.spec_from_file_location` allowlist.
- Integration test `tests/test_optional_modules.py` verifies `theory + experiments + releases + ops` enabled simultaneously in one repo with zero snapshot or schema collisions.
