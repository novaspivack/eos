# Changelog

## 0.5.2 — 2026-12-04

Theory module: removes a contradiction in `THEORY_RULES.md` about the verdict of a
refutation. §1 and §2 told users to give the claim that carries a counterexample or
disproof the verdict `refuted`, while §4 (and `relations.py`) ignore any refuter
whose own verdict is `refuted`, so a refutation recorded as instructed did not
count. The rules now say: the refuting claim is `established` (or `conditional`)
with a `refutes` link; `refuted` is the verdict of the item that was disproved. The
§2 example, the verdict definitions and the hypothesis lifecycle (§3) are updated
to match. `relations.py validate` now warns when a claim marked `refuted` itself
refutes something. The test `test_claims_relations_verdict_dominance_and_knowledge_graph`
covers the warning.

## 0.5.1 — 2026-12-04

Fixes nondeterministic row order in the spec-coverage table of `generated/LEDGER.md`.
`spec_coverage` sorted spec documents by file name alone, so specs that share a name
in different folders (for example several rounds' `PREREGISTRATION.md`) came out in
an order set by Python's hash seed; a `render` and a `validate --strict` in
different processes could then disagree ("LEDGER.md is stale"). Ties now break on
the full path. New test: `test_spec_coverage_order_is_deterministic_for_shared_file_names`
(renders under eight hash seeds and requires identical output).

## 0.5.0 — 2026-12-03

Adds the optional `theory` module (`modules/theory/`), off by default. Installed
with `scripts/install.py --with-module theory` (fresh or `--upgrade`), which copies
its rules and tools to `eos/modules/theory/` and adds `modules: [theory]` to the repo
config together; a plain `--upgrade` refreshes installed modules and enables none.
The module gives theory items (hypotheses, open questions, notes, proofs,
refutations, findings) their homes, adds the relations `supersedes`, `supports`,
`derives_from`, `refutes` and `contradicts` on cards and claims (decisions keep
their `supersedes` field), validates them (dangling links, cycles, forks with no
single live head, circular support, support-and-refute conflicts, verdict
coherence warnings), emits them as knowledge-graph edges, and provides
`relations.py latest | chain | heads | contested | show | relate | validate`. With
the module off the core never imports it and behaves as before; the core gains
only a generic module hook (`eos_config.module_hooks`) and one neutral line in
`EOS_AGENT_RULES.md`.

With the module on, the dashboard adds a Reasoning tab (supersession chains, chain
explorer, needs-review list, relation errors) and colours relation edges in the
Knowledge Graph; the tab is injected only when the snapshot has a `reasoning`
section, so code-only dashboards are unchanged.

## 0.4.1 — 2026-12-02

Adds atomic cross-IDE card coordination (`epic.py claim` / `epic.py release` using
POSIX `flock` compare-and-swap) and wraps `set_status` + `run_checkpoint` in
`epic_lock` so concurrent sessions across Antigravity, Claude Code, Codex, and
Cursor can safely claim, work, and release cards on the same repository without
double-claiming. Refuses claiming held/closed/already-claimed cards, enforces
ownership checks on `release --agent`, and documents the Cross-IDE Multi-Agent
Coordination workflow in `README.md` and `instructions/EOS_AGENT_RULES.md`.

## 0.4.0 — 2026-12-02

Adds model-agnostic multi-provider Dashboard Chat Settings (`framework/eos_chat_store.py`,
`GET/POST /api/settings`, `GET /api/settings/detect-models`, and the Dashboard Settings
modal), supporting Local Deterministic (`$0`, default — never assumes Gemini), Ollama,
LM Studio (with 1-click loopback model auto-detection), OpenRouter, OpenAI, Anthropic,
Google Gemini, and custom OpenAI-compatible endpoints while persisting only environment
variable names outside Git (`~/.eos/settings.json` + optional per-repo override in
gitignored `.eos-chat/settings.json`). Adds the Rolling Phased Chat Archive
(`<repo>/.eos-chat/sessions/phase-NNN.jsonl` + `phase-NNN.summary.md`) with persistent
reloadable history, live token budget meter, automatic and manual phase rollover
(`POST /api/chat/new-phase`), cross-phase full-text search (`GET /api/chat/search`),
archived-phase RAG retrieval, and relevance-ranked EOS snapshot context for 300+ card
repositories. Also adds `scripts/install.py --with-starter` (4-card onboarding epic
`specs/EPIC_000_EOS`), dogfooded EOS roadmap specs under `specs/` (excluded from
installs), auto-fit DAG initial zoom, GNU Affero General Public License v3.0 (`LICENSE`),
and a polished `README.md` with public-safe dashboard screenshots.

## 0.3.1 — 2026-12-02

Adds automatic agent session capture (`session_tool`, `session_id`, `chat_title`) on
`epic.py status <ID> in_progress --agent ...` across Antigravity, Cursor, Claude Code,
and Codex, plus a read-only secret-redacted live transcript peek endpoint
(`GET /api/transcript?uid=...`) and tool-aware jump/copy buttons (`conversation://`,
`cursor://file/...`, `claude --resume`, `codex resume`) inside the EOS Dashboard
card inspector.

## 0.3.0 — 2026-12-02

Adds the opt-in Human Control Plane (`epic.py site serve --writable`), Claimed-Card
Immutability Guard, `_eos/OWNER_INBOX.md` (`epic.py inbox list|add|ack`), `priority`
and `hold` card controls wired directly into `epic.py ready`/`brief`/`state`/`checkpoint`,
distinct visual treatment for agent-claimed cards across Overview/Kanban/DAG,
drag-to-prioritize for unclaimed cards, Quick-Add modal, and a guardrailed EOS
Assistant chat drawer (offline grounded engine + optional Paid-Tier Gemini REST
with `[Approve & Apply]` proposals and server-side claimed-card enforcement).

## 0.2.0 — 2026-12-02

Adds crash-safe single-file atomic writes (`framework/_atomic.py`), extensible
multi-stream repository discovery (`framework/streams.py`), a zero-dependency
read-only HTML EOS Dashboard & Site (`epic.py site build` and strict-loopback
`epic.py site serve` across Overview, Kanban By-Stream/By-Status, Epics & Specs,
Interactive Dependency Graph, Knowledge Graph & Universal Search, and Decisions &
Evidence Audit), gitignored local private-stream config (`eos_local_streams.yaml`)
with `--exclude-private` export isolation, non-destructive `scripts/install.py --upgrade`,
starter `EOS_HOME.md` and `WATCHLIST.md` templates, and the complete repo-independent
EOS Agent Operating Rules (`instructions/EOS_AGENT_RULES.md`) with localization
checklist. Verified with 179 passing pytest tests, strict reference-example validation,
and headless Chrome visual QA.

## 0.1.1 — 2026-11-24

Adds optional generic worktree examples for previewed creation at a pinned commit,
repository inspection and conservative Git-only handoff checks. Repeated matching
creation is a no-op; collisions and changed bases fail. Includes synthetic real-Git
tests and target-project agent guidance. No cleanup, merge, commit, fetch, push or
card-status automation. Core worktree integration remains disabled.

## 0.1.0 — 2026-11-24

Initial private standalone distribution of EOS. Preserves the reusable workflow,
evidence, claim-store and federation capabilities from inspected source snapshots;
adds a generic installation, synthetic example and tested operating instructions.
Ships the stronger optional namespaced artifact lifecycle and a separate legacy
compatibility module. Generalizes project identity and owner labels. Keeps project
state and private provenance out of the distribution. No public license selected.
