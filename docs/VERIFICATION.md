# Verification

Verified 2026-11-24 in a newly created Python 3.10.8 virtual environment on macOS,
with PyYAML 6.0.2 and pytest 8.4.2 installed from requirements files.

**Version 0.1.1: 169 tests passed; 1 test skipped.** The skipped test concerns disabled core worktree
integration. No live project tests were run against original source state. All runtime
fixtures use invented data and temporary directories. The committed example also
passes strict validation and its brief shows the expected open dependency and
source-bound synthetic finding.

Covered behaviors include card/schema/reference/cycle checks, deterministic views,
ready queues, moved-card resolution, append-only decisions, source drift, exact
section binding, dependency warnings, federated context changes, lifecycle approval
separation and subject binding, history and receiver preservation, competing writers,
missing/orphan journal revisions, installation collision protection and example reuse.

Additional subprocess tests terminate claim-store migration immediately before and
after its authority switch: both states remain readable, dead-owner recovery is
explicit, and a subsequent migration succeeds. Overlapping claim writers are refused
without deleting the first writer's marker. Preimage failures, rollback, tampered
immutable records, competing legacy authority, duplicate keys and unsafe paths fail.
These tests do not establish distributed filesystem, pod-runtime or production-service
resilience. See ARCHITECTURE.md for the remaining boundaries.

Reproduce with `python -m pytest -q` from the package root. Upstream tests requiring
excluded live project state or worktree helpers are listed with reasons in provenance.

## Optional worktree example verification

The 0.1.1 suite adds 22 tests using temporary local Git repositories. Tested with
Git 2.39.5 (Apple Git-154), Python 3.10.8, PyYAML 6.0.2 and pytest 8.4.2 on macOS.
The required Git minimum is 2.36 for NUL-delimited worktree porcelain output.

Tests cover nonmutating previews, exact-base confirmation and moving refs, unchanged
original checkouts, repeat creation without changes, occupied paths and branches,
repository identity through linked trees, symlink aliases and unsafe nesting,
staged changes and rename parsing, unusual filenames, ignored files, submodule dirt,
explicit integration ancestry, missing upstream configuration, active Git operations,
and detached/bare/unborn states. Two additional boundary regressions verify a trailing
newline in a repository name cannot select a similarly named sibling and inherited
Git repository-selection variables cannot redirect an explicit repository argument.

An independent review found the newline-path bug; it was fixed before release and
the complete suite passed afterward. Strict validation of the reference EOS example
also passed. Original personal source files remained unchanged. No worktree was
created in a user's live project by these tests, and no cleanup, merge, fetch or push
operation is exposed by the example CLI. Fixture setup uses local Git repositories
only, with hooks and signing disabled.

This evidence supports the example's stated local behavior, not a distributed or
atomic handoff guarantee. The core's separate worktree adapter remains disabled.
The 0.1.0 baseline had 147 passes and the same one skipped core-integration test.

## Atomic writes, multi-stream EOS Dashboard, safe `--upgrade` & Agent Rules verification

Verified 2026-12-02 on macOS with Python 3.12.16, PyYAML, and pytest 9.2.0:

- **Full test suite:** `179 passed, 1 skipped` (`17.09s`), including 8 new tests in
  `tests/test_atomic_and_site.py` covering crash-safe atomic file writes
  (`framework/_atomic.py`, mid-write exception preservation & mode retention),
  multi-stream discovery (`epics_dir`, `epic_stream` specificity over broader
  `epics_dir`, `markdown_table` with escaped pipes, `markdown_dir`, `knowledge_index`,
  zero-config auto-discovery), private-stream exclusion (`--exclude-private` zero
  leakage), static HTML build & XSS script-breakout escaping (`epic.py site build`),
  strict-loopback read-only live server (`epic.py site serve`: refuses `0.0.0.0`,
  returns `405` on `POST`), and non-destructive `scripts/install.py --upgrade`
  (preserving `eos_repo_config.yaml`, `eos_local_streams.yaml`, `ENV_PREFIX`, custom
  footers, and `AGENTS.md`, while installing/updating `eos/EOS_AGENT_RULES.md`,
  `EOS_HOME.md`, and `WATCHLIST.md`).
- **Reference example strict validation:** `framework/epic.py validate --strict --epic examples/EPIC_001_DEM` passed (`OK: EPIC_001_DEM: 2 cards, 0 decisions`).
- **Live Chrome headless visual QA (`1440×900`):** Rendered all 6 dashboard views
  (Overview, Kanban, Epics & Specs, Dependency Graph, Knowledge Graph, Decisions &
  Audit) against a 56-epic / 350-item / 771-KG-node repository snapshot and inspected
  screenshots directly. Fixed four defects found during inspection: auto-selecting an
  active epic with edges for legible initial DAG framing, preserving underscores inside
  alphanumeric IDs, hiding the live-only `Refresh` button in static builds, and
  parsing typed evidence label prefixes (`spec:`, `rule:`, `findings:`, `commit:`).

## v0.3.0 Human Control Plane, Claimed-Card Lock, Owner Inbox & Agentic Chat verification

Verified 2026-12-02 on macOS with Python 3.12.16, PyYAML, and pytest 9.2.0:

- **Full test suite:** `181 passed, 1 skipped`, including `tests/test_control_plane_and_chat.py`
  covering `priority` sorting and `hold: true` exclusion in `epic.py ready`/`brief`/`state`,
  hard `CardClaimedError` / HTTP `409 card_claimed_by_agent` refusal on actively claimed cards,
  non-blocking `add_follow_on` (`depends_on: [<claimed_id>]`) and `_eos/OWNER_INBOX.md`
  (`epic.py inbox list|add|ack`), `X-EOS-CSRF` and loopback origin enforcement on
  `epic.py site serve --writable`, guardrailed `POST /api/chat` Q&A and `[Approve & Apply]`
  proposals (including claimed-card refusal), and regression checks ensuring closed (`done`)
  cards with historical `agent` fields and human-owned `CRM` `in_progress` cards are never
  falsely locked.
- **Live Chrome headless visual QA (`1440×900`):** Verified cyan claimed-card glow, pulsing
  indicator, and `EOS Chat` topbar control on a live 67-epic / 380-item repository snapshot
  with active swarm workers (`w-s56-01`, `w-s56-06`).
- **v0.3.1 Session Auto-Capture & Live Transcript Peek:** Verified `182 passed, 1 skipped`
  including Antigravity session env auto-capture, `--clear-agent` releasing the claim
  while retaining `session_id` for post-run transcript inspection, secret-redacted
  `GET /api/transcript?uid=...`, and strict path-traversal rejection on malformed `session_id`.

## v0.5.0 optional `theory` module verification

Verified 2026-12-03 on macOS with Python 3.12 and pytest 9:

- **Full test suite:** `203 passed, 1 skipped`, including `tests/test_theory_module.py`
  (9 tests, each against a real `scripts/install.py` installation in a temporary Git repo):
  a code-only install has no `eos/modules/`, no `modules:` config key, agent instruction
  files byte-identical to the shipped core files and free of theory vocabulary, and
  rejects a relation key on a card as an unknown front-matter key exactly as before;
  enabling an uninstalled module is a validation error naming the install command;
  `--with-module theory` installs rules, tools and the config flag together (fresh and
  `--upgrade`), changes no other config line, and plain `--upgrade` refreshes but never
  enables; `latest` follows a three-version chain to its head; `chain` reports upstream
  and downstream end points and a refutation of the root premise (conclusions flagged
  `undermined`, not refuted); validation rejects supersession forks, supersession cycles,
  circular support, dangling and unknown-epic references; claim relations, the
  superseded-but-established verdict warning, and knowledge-graph edges for card and
  claim relations; a code-only site build has no `reasoning` snapshot section and no
  Reasoning tab, while a theory site build carries heads, counts and derived states
  (refuted, undermined, superseded) for the tab. The tab was also checked by screenshot
  in a throwaway install.
- **Reference example strict validation:** `framework/epic.py validate --strict --epic
  examples/EPIC_001_DEM` passed.
- **Not tested:** very large repositories (`relations.py` loads every epic under the repo
  root on each call); relations whose targets live in another repository.
