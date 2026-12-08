# 019_001_TRK — EOS v1.3.0 Selective Tracker/CRM Bridge & Conversation Forking Safety Specification

## 1. Selective Working-Set Tracker & CRM Bridge (`S1-01`, `S2-01`)

### 1.1 Architecture — System of Record vs. Agent Working Set
- Third-party trackers and CRMs (**Jira, Linear, Trello, Notion, Salesforce, HubSpot**) remain the System of Record.
- `modules/trackers/` (7th official optional module, registered in `framework/eos_config.py` `KNOWN_MODULES`, opt-in via `--with-module trackers`, packaged by `install.py` + `install_global.py`) stays **100% pure Python 3.10+ stdlib + `PyYAML` with zero network imports** (enforced by AST ratchet in `scripts/check_eos_invariants.py`).
- Consumes filtered working-set JSON via `--from-file <PATH>` or `--stdin` (exported by a GitHub Action, Zapier/n8n/Make, `curl`, or a provider MCP tool) and emits status/receipt updates without EOS ever holding third-party API keys.

### 1.2 Supported Providers & Normalizers (`modules/trackers/bridge.py`)
1. `jira`: Jira Cloud/Server REST search JSON (`issues[]` or single issue; `key`, `fields.summary`, `fields.description` plain text or ADF extracted cleanly, `fields.status.name`, `fields.priority.name`, `fields.labels`, `self`/`browse` URL).
2. `linear`: Linear GraphQL JSON (`nodes[]` / `issues[]` / single issue; `identifier`, `title`, `description`, `state.name`, `priority`, `labels`, `url`).
3. `trello`: Trello list/cards JSON array or board subset (`id`, `name`, `desc`, `closed`, `labels`, `shortUrl`/`url`, `idList`).
4. `notion`: Notion database query JSON (`results[]`; `id`, title property extraction, status/priority select properties, concise text summary, `url`).
5. `salesforce`: Sanitized Salesforce SOQL/report JSON (`records[]`; `Id`, `Name`/`Subject`, `StageName`/`Status`, `Priority`, concise `Description`, `attributes.url` or configured instance URL — strictly subjected to fail-closed PII guard!).
6. `generic`: Normalized array/object JSON (`items[]` or list: `id`, `title`, `summary`/`description`, `status`, `priority`, `url`, `tags`).

### 1.3 Four Mandatory Anti-Bloat & Zero-Trust Guardrails
- **Pure Formalizable Gate Function (`evaluate_tracker_import_gate`):**
  - Inputs: `provider_valid: bool`, `batch_over_limit: bool`, `has_pii_or_secret: bool`, `is_private_stream: bool`, `allow_pii_in_private: bool`, `is_multi_user_unapproved: bool`.
  - Rules (fail-closed):
    - Invalid provider → `deny_invalid_provider`.
    - `batch_over_limit` (`len(items) > effective_limit`, where default `limit = 25` and hard ceiling `MAX_TRACKER_IMPORT_LIMIT = 100`) → `deny_over_limit`.
    - `has_pii_or_secret` and NOT (`is_private_stream` and `allow_pii_in_private`) → `deny_pii_or_secret` (never allow raw emails, phone numbers, SSNs, street addresses, or API keys/tokens into tracked public streams!).
    - Otherwise → `allow_quarantined` (always stamped `created_by: external-sync` and `<untrusted_external>` fenced; never auto-approved in `multi_user` mode!).
- **Thin-card projection:** Truncate `scope` / `acceptance` strictly to `<= 4096` chars (`MAX_THIN_CARD_CHARS = 4096`), strip/ignore comment threads and binary attachments, neutralise EOS reserved Markdown headings (`## History`, `## Acceptance`, `## Decisions`) inside untrusted text, and preserve clickable provenance in `external_refs: [<canonical_url>]`.
- **Idempotent dedup:** Match incoming items against existing epic cards by canonical `external_refs` URL (or `<provider>:<external_id>` tag) so re-importing never creates duplicate cards.

### 1.4 CLI Commands (`epic.py sync ...`)
- `epic.py sync plan --provider jira|linear|trello|notion|salesforce|generic --epic <DIR> (--from-file <JSON> | --stdin) [--limit 25] [--allow-pii-private] [--json]` — read-only preview (`to_create`, `already_linked`, `status_drift`, `blocked_pii`, `over_limit`).
- `epic.py sync import --provider <...> --epic <DIR> (--from-file <JSON> | --stdin) [--stage S1|BUG|CRM] [--limit 25] [--allow-pii-private] [--dry-run] [--json]` — enforces hard cap + PII guard + `<untrusted_external>` fencing + idempotent card creation.
- `epic.py sync export-status --provider <...> --epic <DIR> [--cards <ID1,ID2,...>] [--json]` — emits compact JSON + Markdown status summary citing `external_refs`, card `status`, SHA-256 `evidence_hashes`, and `epic.py verify` exit-code receipts (`PASS`/`FAIL`).

---

## 2. Conversation Forking Safety — `session_id` Fencing & Fork Rules (`S1-02`, `S2-01`)

### 2.1 Root Cause & Mechanical `session_id` Fencing (`framework/epic.py`, `framework/eos_board.py`)
- When a developer forks a conversation (Antigravity `v2.39.0` *"Fork in Current Folder"* / *"Fork in New Git Worktree"*, or CLI `/fork`), the forked chat receives a new conversation/session ID while inheriting the parent chat's transcript memory of previously claimed cards and `--agent` handles.
- **Pure Formalizable Gate Function (`evaluate_forked_session_gate`):**
  - Inputs: `card_has_agent: bool`, `agent_matches: bool`, `card_has_session: bool`, `caller_has_session: bool`, `session_matches: bool`, `explicit_reclaim: bool`.
  - Rules:
    - If `card_has_agent` and `not agent_matches` → `deny_other_agent` (existing fail-closed ownership guard).
    - If `card_has_agent` and `agent_matches` and `card_has_session` and `caller_has_session` and `not session_matches` and `not explicit_reclaim` → `deny_forked_session_collision` (raises `ForkedSessionError`, subclass of `EosError`, exit code `2`!).
    - Otherwise → `allow` (fully backward-compatible when legacy cards or callers omit `session_id`, and clean recovery via `epic.py reclaim` or distinct `--agent`).
- Wire `evaluate_forked_session_gate()` into `claim_card()` (re-claim / `--owns-paths` expansion on an already-claimed card) and `release_card()`, resolving caller session ID from explicit `--session-id` or auto-detected IDE session env (`_detect_session_context()`).
- Record `session_id` cleanly in `.eos-board/presence.json` when available so `board presence` surfaces distinct forked sessions.

### 2.2 Fork-Aware Operating Rules (`instructions/EOS_AGENT_RULES.md`, `instructions/AGENTS.example.md`, `plugins/antigravity-eos/skills/eos-workflow/SKILL.md`)
- Add an explicit **Conversation Forking Discipline** rule covering both *"Fork in Current Folder"* and *"Fork in New Git Worktree"*:
  1. Immediately check `epic.py board presence`, `git status`, and `git worktree list` before editing code or `_eos/`.
  2. Never assume inherited ownership of cards claimed before the fork; never `release` or edit a card still owned by the parent conversation (`ForkedSessionError` enforces this mechanically when `session_id` differs).
  3. Always adopt a fresh `--agent` handle (e.g., `<tool>-fork-<short>`) and never launch a duplicate `/swarm` against an epic that already has an active coordinator on `.eos-board/presence.json`.
  4. When using *"Fork in New Git Worktree"*, follow §8.4 Git Worktree Discipline (register `--worktree`/`--branch`, keep `_eos/` checkpoints on primary checkout, merge & verify ancestry before `done`, and check `DOC-08` so zero unmerged forked worktrees sit abandoned).

### 2.3 Transcript Retry-Loop Stall Detection (`S1-03`, `S2-01`, per `D-20261208-01`)
- **Blind spot closed:** mtime-only transcript liveness (`_local_transcript_age_seconds`) treats an agent stuck retrying the exact same failing tool/command call as alive until optional token/cost/wall-time caps fire.
- **Bounded JSONL tail detector (`detect_transcript_retry_loop` in `framework/epic.py`):** Reads at most the last `64 KB` of the active local JSONL transcript (Antigravity `transcript.jsonl`, Claude Code `~/.claude/projects/*/<sid>.jsonl`, Codex `~/.codex/sessions/<sid>.jsonl`; skips binary `.pb`), extracts consecutive failing tool/command calls, normalizes `(tool, target/cmd, error_head)` stripping timestamps/UUIDs/request IDs, resets on any successful tool result or different signature, and trips when `consecutive_failures >= reclaim.retry_loop_threshold` (default `5`; `0` disables).
- **Pure Formalizable Gate Function (`evaluate_retry_loop_stall_gate`):**
  - Inputs: `threshold_enabled: bool`, `retry_loop_detected: bool`, `is_dirty: bool`, `dirty_blocks: bool`.
  - Rules:
    - If `threshold_enabled and retry_loop_detected`: return `"stalled_retry_loop_block"` when `is_dirty and dirty_blocks`, else `"stalled_retry_loop_todo"`.
    - Otherwise: return `"no_retry_loop"`.
- **Integration (`assess_card_liveness()`):** Overrides `transcript_fresh` even while `pid_alive is True`, surfacing `retry_loop_detected: True`, `retry_loop_count`, `retry_loop_signature`, and an actionable reason so `sweep_stale_claims()` / `reclaim_card()` immediately reclaim (to `blocked` if dirty, `todo` if clean).

---

## 3. Formal Verification, AST Ratchets & Chaos Fuzzing (`S2-01`)

- Auto-export ALL THREE new live Python gates in `scripts/export_eos_tables_to_lean.py`:
  1. `formal/lean/EOSFormal/TrackerImportGateMatrix.lean` (over `modules/trackers/bridge.py::evaluate_tracker_import_gate`, proving over-limit denial, public-stream PII denial, invalid-provider denial, and quarantined external-sync allow with `decide`, `0 sorry`, `0 axiom`).
  2. `formal/lean/EOSFormal/ForkedSessionGateMatrix.lean` (over `framework/epic.py::evaluate_forked_session_gate`, proving mismatched-agent denial, forked-session collision denial, and matching-session / legacy compatibility with `decide`, `0 sorry`, `0 axiom`).
  3. `formal/lean/EOSFormal/RetryLoopStallGateMatrix.lean` (over `framework/epic.py::evaluate_retry_loop_stall_gate`, proving disabled-threshold safety, retry-loop detection stall override, dirty-tree block preservation, and clean-tree todo reclaim with `decide`, `0 sorry`, `0 axiom`).
- Verify `lake --dir formal/lean build` builds all **14 Lean 4 modules** with `0 sorry`, `0 axiom`.
- Add AST ratchet in `scripts/check_eos_invariants.py` banning network module imports (`urllib`, `http.client`, `socket`, `requests`, `httpx`) inside `modules/trackers/`.
- Add seeded chaos/property fuzz suite `tests/test_v130_formal_and_chaos.py` exercising randomized tracker payloads, PII injections, oversized batches, and forked-session `claim`/`release` collision sequences.

---

## 4. Handbooks, Recipes, Canonical Docs & 7-Language `docs/i18n/` Sync (`S2-02`, `S3-01`, `S3-02`)

- **26th Handbook (`docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md`):** Practical setup for Jira JQL, Linear, Trello, Notion, Salesforce/HubSpot working sets, anti-bloat caps, PII boundaries, copy-ready recipes in `examples/integrations/` (`jira-jql-eos-sync.yml`, `trello-linear-salesforce-sync.md`), and Open-Core vs. hosted OAuth split.
- **Update `docs/handbooks/LOCAL_METASWARM_HANDBOOK.md`:** Add Conversation Forking safety (`Antigravity v2.39.0` `/fork` + `ForkedSessionError`).
- **Canonical `v1.3.0` Sync (`S3-01`):** Synchronize `EOS_VERSION = "1.3.0"` across `framework/eos_version.py`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `framework/eos_control.py`, `plugins/antigravity-eos/plugin.json`, `CHANGELOG.md`, `README.md`, `QUICKSTART.md`, `docs/FAQ.md`, `docs/INSTALLATION.md`, `docs/handbooks/README.md` (`26` handbooks), `modules/README.md` (`7` modules), `docs/VERIFICATION.md`, and `specs/EOS_HOME.md`.
- **7-Language Front-Door Sync (`S3-02`):** Refresh all 14 `docs/i18n/{README,QUICKSTART}.<lang>.md` files (`zh-CN`, `ja`, `ko`, `es`, `pt-BR`, `de`, `fr`) to exact canonical `v1.3.0` SHA-256 parity (`check_i18n_frontdoor_sync` & `test_readme_and_quickstart.py` green).
- **Ship Gate (`S3-02`):** Cold cross-model `@verifier` (`0 P0`, `0 P1`, `0 P2`), full local suite (`pytest -q`, `check_eos_invariants.py`, `export_eos_tables_to_lean.py --check`, `lake --dir formal/lean build`, `run_tlc.py`, `check-rules --strict`, `stale --strict`, `validate --strict`, `doctor --strict`), Pre-Push Last-Minute Directives Check, push to `origin/main`, 5/5 green CI, immutable tag `v1.3.0`, GitHub Release `v1.3.0` (Latest), Discussion `#5`, and `install_global.py --upgrade --upgrade-plugins`.
