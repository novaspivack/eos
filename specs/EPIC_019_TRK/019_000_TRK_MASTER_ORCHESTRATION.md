# 019_000_TRK — Master Orchestration: EOS v1.3.0 (Selective Tracker/CRM Bridge & Conversation Forking Safety)

> **Live State:** Live card status, active claims, and dependency DAG live exclusively in `_eos/STATE.md`, `_eos/work/<ID>.md`, and `_eos/generated/DAG.md` (never duplicate checkboxes here).

## Goal

Ship **EOS `v1.3.0`** delivering two high-leverage enterprise & multi-agent safety upgrades — backed by **2 new zero-`sorry` Lean 4 formal proof modules** (`13` total), seeded chaos fuzzing, AST CI ratchets, a 26th handbook, and 8-language front-door doc synchronization:

1. **Selective Working-Set Tracker & CRM Bridge (`modules/trackers/`, promoted from `IDE-10`):** Zero-dependency, offline-first 7th official optional module (`--with-module trackers`, `epic.py sync plan | import | export-status`) normalizing filtered working sets from **Jira, Linear, Trello, Notion, Salesforce, and Generic JSON** into thin, prompt-injection-fenced, PII-guarded EOS cards — enforcing hard ingestion caps (`--limit 25`, max `100`), `<= 4 KB` scope/acceptance truncation (zero discussion/attachment dumps), idempotent `external_refs:` dedup, and compact status/SHA-256 receipt export.
2. **Conversation Forking Safety (`Antigravity v2.39.0` `/fork`, promoted from `IDE-11`):** Mechanical **`session_id` fencing** (`ForkedSessionError`, exit code `2`) on `epic.py claim` (re-claim/expand) and `epic.py release` preventing a forked conversation reusing the parent's `--agent` handle from colliding with or releasing the parent chat's active card, paired with explicit Forked-Chat & Forked-Worktree operating rules across `EOS_AGENT_RULES.md`, `AGENTS.example.md`, and `plugins/antigravity-eos/skills/eos-workflow/SKILL.md`.

## Authoritative Spec

- [019_001_TRK_TRACKERS_AND_FORK_SAFETY_SPEC.md](019_001_TRK_TRACKERS_AND_FORK_SAFETY_SPEC.md) — Exact module CLI/schema, 6 provider normalizers, 4 anti-bloat & PII guardrails, `session_id` fencing decision matrix, 2 new Lean 4 formal proof tables, AST ratchets, handbook & recipes, 7-language `docs/i18n/` sync, and `v1.3.0` ship gate.

## Wave & Parallelism Plan

| Wave | Cards | Parallelism | Disjoint File Ownership | Gate |
| :--- | :--- | :--- | :--- | :--- |
| **Wave 1 (Core Features)** | `S1-01`, `S1-02` | 2 parallel workers | `S1-01`: `modules/trackers/`, test · `S1-02`: `framework/{epic,eos_board}.py`, `instructions/`, `plugins/antigravity-eos/skills/`, test | `G1` |
| **Wave 2 (Formal Proofs, Ratchets & Handbook)** | `S2-01`, `S2-02` | 2 parallel workers | `S2-01`: `framework/eos_config.py`, `scripts/{check_eos_invariants,export_eos_tables_to_lean}.py`, `formal/lean/`, chaos test · `S2-02`: `docs/handbooks/{TRACKER_AND_CRM_BRIDGE,LOCAL_METASWARM}_HANDBOOK.md`, `examples/integrations/` | `G2` |
| **Wave 3 (Canonical Docs -> 7-Lang i18n Sync -> Release)** | `S3-01` -> `S3-02` | Sequential (`S3-02` fans out 2 parallel translation workers) | `S3-01`: canonical `v1.3.0` version/docs/README/QUICKSTART/26-handbook index · `S3-02`: 14 `docs/i18n/` files + cold `@verifier` + full verification + green CI + `v1.3.0` tag/Release/Discussion `#5` | `G3` |

## Standing Invariants

- **Zero external dependencies & zero network calls in `modules/trackers/`:** Strictly Python 3.10+ stdlib + `PyYAML`; enforced by AST ratchet in `scripts/check_eos_invariants.py`.
- **Anti-bloat & zero-PII guarantees:** Never mirror full enterprise databases or comment threads into Git; hard `--limit` cap (`<= 100`), `<= 4 KB` thin-card projection, `<untrusted_external>` fencing, and fail-closed PII blocking on tracked public streams.
- **Formal verification parity (`AGENTS.md` Checklist A):** Both new security gates (`evaluate_tracker_import_gate` and `evaluate_forked_session_gate`) are auto-exported into Lean 4 (`0 sorry`, `0 axiom`, verified via `lake --dir formal/lean build`) and chaos-fuzzed.
- **Front-door i18n zero-drift (`AGENTS.md` Checklist B):** All 14 `docs/i18n/{README,QUICKSTART}.<lang>.md` files match the exact canonical SHA-256 of `v1.3.0` `README.md` / `QUICKSTART.md`.
