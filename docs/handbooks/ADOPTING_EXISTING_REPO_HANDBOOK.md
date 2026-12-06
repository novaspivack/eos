# Adopting EOS in an Existing Repository (Migration & Maintenance Handbook)

You do not need a greenfield repository to adopt EOS—and you **never** have to rename, rewrite, or delete your existing PRDs, RFCs, ADRs, `ROADMAP.md`, or GitHub Issues.

This handbook walks step by step through installing EOS into an active codebase via [`scripts/install.py`](../../scripts/install.py), wiring agent rules without blowing out context budgets, running the safe 3-phase onboarding prompt ([`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)), configuring Dashboard streams (`eos_repo_config.yaml` and private `eos_local_streams.yaml`), maintaining clean `.gitignore` boundaries for public repositories, and performing fork-safe upgrades with `EOS_MANIFEST.json`.

## Table of Contents

1. [Prerequisites and Non-Destructive Promise](#prerequisites-and-non-destructive-promise)
2. [Step 1: Install EOS Into Your Repository](#step-1-install-eos-into-your-repository)
3. [Step 2: Wire Agent Operating Rules Without Context Eviction](#step-2-wire-agent-operating-rules-without-context-eviction)
4. [Step 3: Run the 3-Phase Adoption Prompt](#step-3-run-the-3-phase-adoption-prompt)
5. [Step 4: Organize Streams and Point Cards at Existing Docs](#step-4-organize-streams-and-point-cards-at-existing-docs)
6. [Step 5: Public Repository Gitignore and Privacy Hygiene](#step-5-public-repository-gitignore-and-privacy-hygiene)
7. [Ongoing Maintenance: Safe Framework Upgrades and Manifest Drift](#ongoing-maintenance-safe-framework-upgrades-and-manifest-drift)
8. [Adoption Readiness Checklist](#adoption-readiness-checklist)

---

## Prerequisites and Non-Destructive Promise

- **Git is required:** EOS depends on Git for append-only `_eos/DECISIONS.md` checks (`validate --strict`), `.gitignore` privacy isolation, rollback safety, and `git rev-parse --git-common-dir` worktree resolution.
- **Python 3.10+ and `PyYAML`:** Core EOS has **zero** other dependencies.
- **What `install.py` touches (and what it refuses to overwrite):**
  - Fresh installs copy runtime code into `<repo>/eos/` and a starter guide into `<repo>/AGENTS.eos.example.md`.
  - It **never** overwrites an existing `eos/`, `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/`, `docs/`, `README.md`, or PRDs—and **never** copies EOS's own `specs/` or `examples/` into your repo.

[↑ Back to Top](#table-of-contents)

---

## Step 1: Install EOS Into Your Repository

Clone or keep a clean checkout of EOS alongside your projects, then run [`scripts/install.py`](../../scripts/install.py):

```sh
# Standard install for an existing codebase (recommended when adopting active PRDs/roadmaps)
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo

# Optional: also scaffold a 4-card onboarding epic (specs/EPIC_000_EOS + specs/EOS_HOME.md)
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-starter

# Optional: enable domain modules (`theory`, `lean`, `experiments`, `releases`, `ops`) as needed
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-module theory
```

**Tip for adopting an existing repo:** If you plan to run the 3-phase `ADOPT_EXISTING_REPO_PROMPT.md` right away, omit `--with-starter` so the agent scaffolds epics shaped around your real project roadmap rather than a generic onboarding epic (or keep `--with-starter` if you want the 4-card setup checklist first).

Verify the installed CLI works immediately:

```sh
python3 /path/to/your-repo/eos/epic.py --version
```

[↑ Back to Top](#table-of-contents)

---

## Step 2: Wire Agent Operating Rules Without Context Eviction

Without EOS rules active in your AI tool's instructions, agents fall back to chat memory, duplicate status checkboxes into specs, and skip `claim`/`checkpoint`.

### Localize Section 1 Placeholders

Open `eos/EOS_AGENT_RULES.md` (and `AGENTS.eos.example.md`) and configure the 7 localization placeholders in your project's instruction file:

| Placeholder | What to Set | Example |
| :--- | :--- | :--- |
| `<PYTHON_BIN>` | Exact Python 3.10+ binary with `PyYAML` (never `-O`) | `.venv/bin/python` or `python3` |
| `<EOS_DIR>` | Installed EOS folder inside the repo | `eos` |
| `<SPECS_ROOT>` | Root holding `EOS_HOME.md` and epics | `specs` or `internal/specs` |
| `<APPROVAL_AUTHORITY>` | Human owner / decision authority (matches `eos_repo_config.yaml`) | `Project Owner` |
| `<PRIVATE_DIR>` | Optional gitignored folder for private CRM/ops | `internal/private` or `none` |
| `<PUSH_POLICY>` | Git push rule in `eos/eos_repo_config.yaml` | `push_on_complete` or `no_push` |
| `<SITE_OUT_DIR>` | Gitignored output directory for static Dashboard builds | `.eos-site` |

### Where to Wire Per Coding Tool

- **Antigravity / Codex:** Merge the concise summary from `AGENTS.eos.example.md` into `<repo>/AGENTS.md` and point to `eos/EOS_AGENT_RULES.md` (plus optional `eos/EPIC_DEVELOPMENT_DISCIPLINE.md`).
- **Claude Code:** Import or summarize in `<repo>/CLAUDE.md`.
- **Grok Build (formerly Cursor):** Create `.cursor/rules/eos.mdc` with `alwaysApply: true` containing the lean summary and pointer to `eos/EOS_AGENT_RULES.md`.

### Watch Your Always-On Rule Context Budget

Many AI IDEs and CLIs silently truncate or evict always-on rules (`AGENTS.md`, `CLAUDE.md`, `.cursor/rules/`) past a fixed character/token cap. Follow the **3-Layer Rule Architecture** in [`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](../../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md):

1. Keep your always-on repo `AGENTS.md` / `CLAUDE.md` **short and dense** (runtime commands, rehydration order, `claim`/`release`/`checkpoint`, and 1-line pointers).
2. Leave the full rulebook (`eos/EOS_AGENT_RULES.md`), optional playbook (`eos/EPIC_DEVELOPMENT_DISCIPLINE.md`), and assistant reference (`eos/EOS_ASSISTANT_KNOWLEDGE.md`) as **on-demand files** read when starting epics, running Crucibles, or coordinating Metaswarms.

[↑ Back to Top](#table-of-contents)

---

## Step 3: Run the 3-Phase Adoption Prompt

Open your AI coding agent inside `/path/to/your-repo` and paste the copy-paste prompt from [`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md). It enforces three human-gated phases:

### Phase 1 — Read-Only Discovery and Inventory (Zero Edits)

The agent scans the repository without moving or rewriting anything:

- Confirms Git repo status and `eos/epic.py` + `eos/EOS_AGENT_RULES.md` presence.
- Inventories existing specs, PRDs, RFCs, ADRs, and notes (`docs/`, `design/`, `rfcs/`, `specs/`, `adr/`, `notes/`).
- Inventories `ROADMAP.md`, `TODO.md`, `BACKLOG.md`, `PLAN.md`, and `CHANGELOG.md`.
- Checks open GitHub Issues / Milestones / PRs (if `gh` is authenticated; skips gracefully otherwise).
- Notes existing agent instruction files (`AGENTS.md`, `CLAUDE.md`, `.cursor/rules/`).

### Phase 2 — Proposed EOS Adoption Map (Stops for Your Approval)

The agent presents a concise proposal and **waits for your confirmation** before writing any EOS files:

1. **Proposed `eos/eos_repo_config.yaml`:** `repo_id`, `approval_authority`, `push_policy`, and `streams:` mapping your existing RFC/ADR/notes folders right where they already live (plus asking whether private CRM/notes belong in gitignored `eos/eos_local_streams.yaml`).
2. **Initial Epics & Cards (Anti-Bloat Rule):**
   - **Never retroactively creates cards for hundreds of already-shipped historical tickets.** Summarizes shipped foundation work in one baseline context note (or links `README.md`/`docs/`).
   - Scopes **1–3 focused initial epics** (`EPIC_001_<XXX>`, etc.) covering only **in-flight work**, **upcoming roadmap milestones**, **open bugs/high-priority debt**, and optionally a `DEFERRED/EPIC_099_IDE` Ideas Backlog.
   - Maps each card's `spec: [...]` directly to existing PRD/RFC/ADR file paths—flagging any major active work lacking a spec so you can decide whether to add one.
3. **Agent Rules Wiring Diff:** Shows the exact concise section to merge into `AGENTS.md` / `CLAUDE.md` / `.cursor/rules/eos.mdc` and asks whether you want to adopt the optional `NNN_XXX_NAME.md` numbering from `eos/EPIC_DEVELOPMENT_DISCIPLINE.md` or retain your existing naming.

### Phase 3 — Scaffold, Configure and Verify (After Approval Only)

Once you approve or adjust the map, the agent:

1. Updates `eos/eos_repo_config.yaml` and `.gitignore`.
2. Runs `eos/epic.py init` and `eos/epic.py new` / `eos/epic.py bug` for the approved epics and cards (keeping existing docs in place), records standing architectural rulings in `_eos/DECISIONS.md`, and writes `specs/EOS_HOME.md`.
3. Wires the localized EOS rules summary into `AGENTS.md` / `CLAUDE.md` / `.cursor/rules/`.
4. Runs `eos/epic.py checkpoint --epic <EPIC_DIR>` on every created epic (verifying `validate --strict` passes with zero errors).
5. Builds a verification snapshot (`eos/epic.py site build --out .eos-site`) and gives you the command to launch the live Dashboard (`eos/epic.py site serve --writable --port 8765`).

[↑ Back to Top](#table-of-contents)

---

## Step 4: Organize Streams and Point Cards at Existing Docs

With zero `streams:` configuration, EOS auto-discovers epics (`_eos/EPIC.md`), ideas, CRM, advisory, marketing, notes, and watchlists. To pin exact lanes, titles, and paths for an existing repository, configure `streams:` in `eos/eos_repo_config.yaml` (see [`docs/USER_GUIDE.md`](../USER_GUIDE.md) and [`framework/eos_config.py`](../../framework/eos_config.py)):

```yaml
repo_id: my-existing-app
approval_authority: Engineering Lead
push_policy: no_push
tool_path: eos/epic.py

streams:
  - id: epics
    title: Active Epics
    kind: epics_dir
    category: epics
    path: specs/INCOMPLETE/IN-PROCESS

  - id: ideas
    title: Deferred Ideas
    kind: epic_stream
    category: ideas
    path: specs/INCOMPLETE/DEFERRED/EPIC_099_IDE

  - id: rfcs
    title: Architecture RFCs & ADRs
    kind: markdown_dir
    category: notes
    path: docs/adr

  - id: watchlist
    title: Tech & Dependency Watchlist
    kind: markdown_table
    category: watchlist
    path: docs/WATCHLIST.md

  - id: code_index
    title: Codebase Inventory
    kind: knowledge_index
    category: knowledge
    path: .eos-knowledge
```

### Supported Stream Kinds

| `kind` | What It Points To | Ideal For |
| :--- | :--- | :--- |
| `epics_dir` | Parent folder containing multiple `EPIC_*` directories | Active or completed engineering/research epics |
| `epic_stream` | One specific `EPIC_*` folder | Standing backlogs (`IDE`, `CRM`, `WCH`, `NOT`, marketing/advisory tracks) |
| `markdown_table` | Existing Markdown file with a structured table | Watchlists, vendor trackers, release checklists kept in place |
| `markdown_dir` | Existing directory of Markdown files | Existing `docs/adr/`, `rfcs/`, `notes/`, or design folders |
| `knowledge_index` | `knowledge.py` inventory folder containing `CURRENT.json` | Indexed source declarations and federated symbol inventories |

### Pointing Cards at Existing PRDs, RFCs, or GitHub Issues

In any card created with `epic.py new`, link existing files verbatim in `spec:` and external issue/PR URLs in `external_refs:` (and `tags:` / `related:`):

```yaml
spec:
  - "docs/rfcs/014-billing-ledger.md §3"
  - "docs/adr/0007-idempotency-keys.md"
external_refs:
  - "https://github.com/org/repo/issues/412"
```

*(Note: `resolve_doc()` resolves `spec:` paths relative to the epic folder, `specs/`, or the repository root—so `docs/rfcs/014-billing-ledger.md` works directly without moving the file.)*

### Private Local Streams Configuration

Keep confidential streams (founder CRM, private outreach, local-only notes) in a separate **gitignored** `eos/eos_local_streams.yaml` beside `eos/eos_repo_config.yaml`. Entries loaded from `eos_local_streams.yaml` automatically default to `private: true`, and are omitted whenever you run:

```sh
python3 eos/epic.py site build --out .eos-site-shared --exclude-private
python3 eos/epic.py stale --strict --exclude-private
```

[↑ Back to Top](#table-of-contents)

---

## Step 5: Public Repository Gitignore and Privacy Hygiene

### Mandatory Local Runtime `.gitignore` (All EOS Repositories)

Always add EOS's local runtime, lock, and private-stream files to `.gitignore` from commit 1:

```gitignore
.eos-site/
.eos-chat/
.eos-board/
.eos-local/
**/.eos.lock
eos/eos_local_streams.yaml
```

### Extra Hygiene for Public or Potentially Public Repositories

Decide upfront whether internal planning artifacts (`specs/`, `AGENTS.md`, `CLAUDE.md`, `.cursor/`, internal notes) should be tracked in Git or kept local/private:

- **Private / open-governance repos:** Commit `specs/`, `eos/`, and `AGENTS.md` normally (keeping `.eos-board/`, `.eos-local/`, `.eos-site/`, `.eos-chat/`, and `eos/eos_local_streams.yaml` ignored).
- **Public repos that must keep internal specs/agent configs out of Git:** Add your internal specs and agent config paths (e.g., `specs/`, `AGENTS.md`, `CLAUDE.md`, `.cursor/`, `internal/`) to `.gitignore` from the first commit, and verify with `git ls-files` before pushing.
- **CI flags for public repos with local-only private paths:** Pass `--exclude-private --tracked-only` to `epic.py stale --strict` in GitHub Actions so CI skips gitignored private streams and machine-local paths cleanly.

[↑ Back to Top](#table-of-contents)

---

## Ongoing Maintenance: Safe Framework Upgrades and Manifest Drift

EOS tracks every shipped file's SHA-256 hash inside `eos/EOS_MANIFEST.json` so upgrades never silently clobber local customizations or active agent work.

### Running an Upgrade During a Quiet Window

1. **Confirm no non-ledger work cards are `in_progress`** (or wait/reclaim first), then run [`scripts/install.py`](../../scripts/install.py) with `--upgrade`:

```sh
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade
```

2. **What `--upgrade` updates vs. preserves:**
   - **Atomically updates:** `eos/*.py`, `eos/site_assets/`, `eos/eos_templates/`, `eos/EOS_AGENT_RULES.md`, `eos/EPIC_DEVELOPMENT_DISCIPLINE.md` (pass `--skip-discipline` to omit), `eos/EOS_ASSISTANT_KNOWLEDGE.md`, `eos/EOS_MANIFEST.json`, and any modules already installed under `eos/modules/`.
   - **Strictly preserves (`PRESERVED_ON_UPGRADE`):** `eos/eos_repo_config.yaml`, `eos/eos_local_streams.yaml`, `eos/ENV_PREFIX`, `eos/allowed_signers`, custom files in `eos/footers/`, and your project's `AGENTS.md` / `CLAUDE.md`.
   - **Optional flags:**
     - `--refresh-guide`: Also refreshes `AGENTS.eos.example.md` (still never touches `AGENTS.md`).
     - `--with-module <name>`: Installs and enables an optional module (`theory`, `lean`, `experiments`, `releases`, or `ops`) in `eos_repo_config.yaml` (plain `--upgrade` refreshes already-installed modules without enabling new ones).
     - `--force`: Overrides drift or `in_progress` card checks and regenerates `EOS_MANIFEST.json`.

### Why `--upgrade` May Refuse (and How to Resolve)

- **Active `in_progress` non-ledger cards found:** Wait for active agents to `release` (or `reclaim` abandoned locks) before upgrading—never upgrade `eos/` underneath running writers.
- **Local customizations detected vs. `eos/EOS_MANIFEST.json` (or pre-manifest Git history):** If someone edited `eos/epic.py` directly, `--upgrade` lists the drifted files and stops. Keep project-specific extensions in separate plugin/stream modules, or inspect the diff and pass `--force` to adopt the clean upstream framework and regenerate `EOS_MANIFEST.json`.

### Checking for New EOS Releases (Strictly Opt-In)

By default, `updates.check_enabled` is `false` (zero unsolicited network calls). To check manually on demand:

```sh
python3 eos/epic.py upgrade-check --force-check
```

[↑ Back to Top](#table-of-contents)

---

## Adoption Readiness Checklist

- [ ] `eos/` installed via `scripts/install.py --destination <REPO_ROOT>`.
- [ ] `.gitignore` includes `.eos-site/`, `.eos-chat/`, `.eos-board/`, `.eos-local/`, `**/.eos.lock`, and `eos/eos_local_streams.yaml`.
- [ ] `eos/eos_repo_config.yaml` configured with `repo_id`, `approval_authority`, `push_policy`, and `streams:` pointing to existing docs/RFCs/notes in place.
- [ ] Lean localized summary wired into `AGENTS.md` / `CLAUDE.md` / `.cursor/rules/eos.mdc` pointing to `eos/EOS_AGENT_RULES.md`.
- [ ] 1–3 focused initial epics initialized (`specs/EOS_HOME.md` created), with zero bloated historical ticket backfills.
- [ ] `python3 eos/epic.py checkpoint --epic <EPIC_DIR>` passes `validate --strict` cleanly on every active epic.
- [ ] `python3 eos/epic.py site serve --writable --port 8765` renders all streams, the **Graphs** tab (`Dependency DAG` | `Knowledge Graph`), and **Audit & Rules** cleanly on `127.0.0.1`.

[↑ Back to Top](#table-of-contents)
