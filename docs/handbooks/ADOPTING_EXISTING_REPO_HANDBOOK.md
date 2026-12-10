# Adopting EOS in an Existing Repository (Migration & Maintenance Handbook)

You do not need a greenfield repository to adopt EOS—and you **never** have to rename, rewrite, or delete your existing PRDs, RFCs, ADRs, `ROADMAP.md`, or GitHub Issues. This handbook walks engineering leads and developers step by step through installing EOS into an active codebase, wiring concise agent rules, running the 3-phase onboarding prompt, configuring shared and private streams, keeping `.gitignore` clean, and performing safe upgrades.

## Table of Contents

1. [Prerequisites and Non-Destructive Promise](#prerequisites-and-non-destructive-promise)
2. [Step 1: Install EOS Into Your Repository](#step-1-install-eos-into-your-repository)
3. [Step 2: Wire Agent Operating Rules Without Context Eviction](#step-2-wire-agent-operating-rules-without-context-eviction)
4. [Step 3: Run the 3-Phase Adoption Prompt](#step-3-run-the-3-phase-adoption-prompt)
5. [Step 4: Organize Streams and Point Cards at Existing Docs](#step-4-organize-streams-and-point-cards-at-existing-docs)
6. [Step 5: Public Repository Gitignore and Privacy Hygiene](#step-5-public-repository-gitignore-and-privacy-hygiene)
7. [Ongoing Maintenance: Safe Framework Upgrades and Manifest Drift](#ongoing-maintenance-safe-framework-upgrades-and-manifest-drift)
8. [Adoption Readiness Checklist](#adoption-readiness-checklist)
9. [Related Documentation](#related-documentation)

---

## Prerequisites and Non-Destructive Promise

EOS slots directly beside your existing engineering artifacts without requiring a migration of historical issues or documentation.

- **Git is required:** EOS relies on Git for append-only `_eos/DECISIONS.md` checks (`validate --strict`), `.gitignore` privacy isolation, rollback safety, and `git rev-parse --git-common-dir` worktree resolution.
- **Python 3.10+ and `PyYAML`:** Core EOS has **zero** other runtime dependencies (see [Installation Guide](../INSTALLATION.md)).
- **Files EOS adds on a fresh install:** Copies the lightweight runtime into `<repo>/eos/` and a starter reference into `<repo>/AGENTS.eos.example.md`.
- **Existing files EOS never touches:** Never overwrites an existing `eos/` directory, `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/`, `docs/`, `README.md`, or PRDs—and never copies EOS's own `specs/` or `examples/` into your project.

[↑ Back to Top](#table-of-contents)

---

## Step 1: Install EOS Into Your Repository

Keep a clean checkout of `eos` alongside your projects, then run [`scripts/install.py`](../../scripts/install.py) targeting your repository:

```sh
# 1. Standard install for an existing codebase (best when adopting active PRDs/roadmaps)
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo

# 2. Optional: also scaffold a 4-card onboarding epic (specs/EPIC_000_EOS + specs/EOS_HOME.md)
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-starter

# 3. Optional: enable domain modules (theory, lean, experiments, releases, ops) as needed
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-module theory

# 4. Verify the installed CLI works immediately
python3 /path/to/your-repo/eos/epic.py --version
```

**Tip for adopting an existing repo:** If you plan to run the 3-phase `ADOPT_EXISTING_REPO_PROMPT.md` right away, omit `--with-starter` so the agent scaffolds epics shaped around your real roadmap rather than a generic onboarding epic (or keep `--with-starter` if you want the 4-card setup checklist first).

[↑ Back to Top](#table-of-contents)

---

## Step 2: Wire Agent Operating Rules Without Context Eviction

Without EOS rules active in your AI tool's instructions, agents fall back to chat memory, duplicate status checkboxes into specs, and skip `claim` and `checkpoint`.

### Configure Section 1 Placeholders

Open `eos/EOS_AGENT_RULES.md` (and `AGENTS.eos.example.md`) and localize these 7 placeholders for your project:

| Placeholder | What to Set | Example |
| :--- | :--- | :--- |
| `<PYTHON_BIN>` | Exact Python 3.10+ binary with `PyYAML` (never `-O`) | `.venv/bin/python` or `python3` |
| `<EOS_DIR>` | Installed EOS folder inside the repo | `eos` |
| `<SPECS_ROOT>` | Root holding `EOS_HOME.md` and epics | `specs` or `internal/specs` |
| `<APPROVAL_AUTHORITY>` | Human owner or decision authority (matches `eos_repo_config.yaml`) | `Project Owner` |
| `<PRIVATE_DIR>` | Optional gitignored folder for private CRM or ops | `internal/private` or `none` |
| `<PUSH_POLICY>` | Git push rule in `eos/eos_repo_config.yaml` | `push_on_complete` or `no_push` |
| `<SITE_OUT_DIR>` | Gitignored output directory for static Dashboard builds | `.eos-site` |

### Where to Wire Per Coding Tool

- **Antigravity / Codex:** Merge the concise summary from `AGENTS.eos.example.md` into `<repo>/AGENTS.md` and point to `eos/EOS_AGENT_RULES.md` (plus optional `eos/EPIC_DEVELOPMENT_DISCIPLINE.md`).
- **Claude Code:** Import or summarize the localized contract in `<repo>/CLAUDE.md`.
- **Grok Build (formerly Cursor):** Create `.cursor/rules/eos.mdc` with `alwaysApply: true` containing the lean summary and pointer to `eos/EOS_AGENT_RULES.md`.

### Watch Your Always-On Rule Context Budget

Many AI IDEs and CLIs silently truncate or evict always-on rules (`AGENTS.md`, `CLAUDE.md`, `.cursor/rules/`) past a hidden character or token cap. Follow the **3-Layer Rule Architecture** in [`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](../../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md) and the [Rules & Conflict Linter Handbook](RULES_AND_CONFLICT_LINTER_HANDBOOK.md):

1. **Always-on index (`AGENTS.md` / `CLAUDE.md`):** Keep it short and dense—runtime commands, rehydration order, `claim` / `release` / `checkpoint`, and 1-line pointers.
2. **On-demand contracts (`eos/EOS_AGENT_RULES.md`, `eos/EPIC_DEVELOPMENT_DISCIPLINE.md`, `eos/EOS_ASSISTANT_KNOWLEDGE.md`):** Leave full rulebooks on disk so agents read them when starting epics, running Crucibles, or coordinating Metaswarms.

[↑ Back to Top](#table-of-contents)

---

## Step 3: Run the 3-Phase Adoption Prompt

**What it is:** [`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md) is a human-gated onboarding prompt you paste into your AI coding agent inside `/path/to/your-repo` so it maps EOS onto your existing codebase safely without moving documents or rewriting history.

### Phase 1 — Read-Only Discovery and Inventory (Zero Edits)

The agent scans the repository without modifying or moving any file:

- **EOS runtime check:** Confirms Git status and verifies `eos/epic.py` and `eos/EOS_AGENT_RULES.md` are present.
- **Design docs inventory:** Catalogs existing PRDs, RFCs, ADRs, and notes across `docs/`, `design/`, `rfcs/`, `specs/`, `adr/`, and `notes/`.
- **Planning files inventory:** Checks `ROADMAP.md`, `TODO.md`, `BACKLOG.md`, `PLAN.md`, and `CHANGELOG.md`.
- **Issue tracker & agent rules:** Inspects open GitHub Issues, Milestones, and PRs (if `gh` is authenticated; skips gracefully otherwise) plus existing `AGENTS.md`, `CLAUDE.md`, and `.cursor/rules/` files.

### Phase 2 — Proposed EOS Adoption Map (Stops for Your Approval)

The agent presents a concise proposal and **waits for your confirmation** before writing any EOS files:

1. **Proposed `eos/eos_repo_config.yaml`:** Sets `repo_id`, `approval_authority`, `push_policy`, and `streams:` mapping your existing RFC, ADR, and notes folders right where they live (and asks whether private CRM or notes belong in gitignored `eos/eos_local_streams.yaml`).
2. **Initial Epics & Cards (Anti-Bloat Rule):** Never retroactively creates cards for hundreds of already-shipped historical tickets—instead, summarizes shipped foundation work in one baseline context note (or links `README.md` and `docs/`), scopes **1–3 focused initial epics** (`EPIC_001_<XXX>`, etc.) covering only **in-flight work**, **upcoming milestones**, **open bugs**, and an optional `DEFERRED/EPIC_099_IDE` backlog, and maps each card's `spec:` directly to existing PRD/RFC/ADR paths.
3. **Agent Rules Wiring Diff:** Shows the exact concise section to merge into `AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/eos.mdc` and asks whether to adopt `NNN_XXX_NAME.md` numbering for new specs or keep your existing naming.

### Phase 3 — Scaffold, Configure and Verify (After Approval Only)

Once you approve or adjust the proposal, the agent updates `eos/eos_repo_config.yaml` and `.gitignore`, initializes the approved epics and cards (`epic.py init`, `epic.py new`, `epic.py bug`), records standing rulings in `_eos/DECISIONS.md`, creates `specs/EOS_HOME.md`, wires the localized rules summary, and runs end-to-end verification:

```sh
# 1. Checkpoint each created epic and confirm validate --strict passes
python3 eos/epic.py checkpoint --epic <EPIC_DIR>

# 2. Build a static verification snapshot
python3 eos/epic.py site build --out .eos-site

# 3. Launch the local writable Dashboard on loopback 127.0.0.1
python3 eos/epic.py site serve --writable --port 8765
```

[↑ Back to Top](#table-of-contents)

---

## Step 4: Organize Streams and Point Cards at Existing Docs

With zero `streams:` configuration, EOS auto-discovers epics (`_eos/EPIC.md`), ideas, CRM, advisory, marketing, notes, and watchlists. To pin exact lanes, titles, and paths for an existing repository, configure `streams:` in `eos/eos_repo_config.yaml` (see [User Guide](../USER_GUIDE.md) and [`framework/eos_config.py`](../../framework/eos_config.py)):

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
| **`epics_dir`** | Parent folder containing multiple `EPIC_*` directories | Active or completed engineering and research epics |
| **`epic_stream`** | One specific `EPIC_*` folder | Standing backlogs (`IDE`, `CRM`, `WCH`, `NOT`, marketing, or advisory tracks) |
| **`markdown_table`** | Existing Markdown file with a structured table | Watchlists, vendor trackers, and release checklists kept in place |
| **`markdown_dir`** | Existing directory of Markdown files | Existing `docs/adr/`, `rfcs/`, `notes/`, or design folders (see [Knowledge Base Handbook](KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md)) |
| **`knowledge_index`** | `knowledge.py` inventory folder containing `CURRENT.json` | Indexed source declarations and federated symbol inventories |

### Pointing Cards at Existing PRDs, RFCs, or GitHub Issues

Link existing documents verbatim in `spec:` and external issue or PR URLs in `external_refs:` (`resolve_doc()` resolves `spec:` paths relative to the epic folder, `specs/`, or the repository root, so `docs/rfcs/014-billing-ledger.md` works directly without moving the file):

```yaml
spec:
  - "docs/rfcs/014-billing-ledger.md §3"
  - "docs/adr/0007-idempotency-keys.md"
external_refs:
  - "https://github.com/org/repo/issues/412"
```

### Private Local Streams Configuration

Keep confidential streams (founder CRM, private outreach, local-only notes) in a separate **gitignored** `eos/eos_local_streams.yaml` beside `eos/eos_repo_config.yaml` (see [CRM, Outreach & Ops Handbook](CRM_OUTREACH_AND_OPS_HANDBOOK.md)). Entries loaded from `eos_local_streams.yaml` automatically default to `private: true` and are excluded when building shared snapshots or running public CI checks:

```sh
# Build a shared Dashboard snapshot omitting private local streams
python3 eos/epic.py site build --out .eos-site-shared --exclude-private

# Check stale evidence while excluding private local streams
python3 eos/epic.py stale --strict --exclude-private
```

[↑ Back to Top](#table-of-contents)

---

## Step 5: Public Repository Gitignore and Privacy Hygiene

### Mandatory Local Runtime `.gitignore` (All EOS Repositories)

Always add EOS's local runtime, lock, and private-stream paths to `.gitignore` from commit 1:

```gitignore
.eos-site/
.eos-chat/
.eos-board/
.eos-local/
**/.eos.lock
eos/eos_local_streams.yaml
```

### Extra Hygiene for Public or Potentially Public Repositories

Decide upfront whether internal planning artifacts (`specs/`, `AGENTS.md`, `CLAUDE.md`, `.cursor/`, internal notes) should be tracked in Git or kept local/private (see [Security Model](../../SECURITY.md)):

- **Private or open-governance repos:** Commit `specs/`, `eos/`, and `AGENTS.md` normally while keeping `.eos-board/`, `.eos-local/`, `.eos-site/`, `.eos-chat/`, and `eos/eos_local_streams.yaml` gitignored.
- **Public repos keeping internal specs/configs out of Git:** Add internal paths (`specs/`, `AGENTS.md`, `CLAUDE.md`, `.cursor/`, `internal/`) to `.gitignore` from the first commit and verify tracked files with `git ls-files` before pushing.
- **Public-repo CI evidence check:** Pass `--exclude-private --tracked-only` in GitHub Actions so CI skips gitignored private streams and machine-local paths cleanly:

```sh
# Run stale evidence verification in public-repo CI
python3 eos/epic.py stale --strict --exclude-private --tracked-only
```

[↑ Back to Top](#table-of-contents)

---

## Ongoing Maintenance: Safe Framework Upgrades and Manifest Drift

EOS records every shipped file's SHA-256 hash inside `eos/EOS_MANIFEST.json` so upgrades never silently overwrite local customizations or active agent work.

### Running an Upgrade During a Quiet Window

Confirm no non-ledger work cards are `in_progress` (wait for active agents to `release`, or `reclaim` abandoned locks first), then run [`scripts/install.py`](../../scripts/install.py) with `--upgrade`:

```sh
# Standard safe upgrade during a quiet window
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade

# Upgrade while also enabling an optional domain module (theory, lean, experiments, releases, ops)
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade --with-module experiments

# Check manually whether a newer EOS release is available (opt-in; zero unsolicited network calls)
python3 eos/epic.py upgrade-check --force-check
```

### What `--upgrade` Updates vs. Preserves

| Category | Exact Files & Directories | Behavior |
| :--- | :--- | :--- |
| **Atomically updated** | `eos/*.py`, `eos/site_assets/`, `eos/eos_templates/`, `eos/EOS_AGENT_RULES.md`, `eos/EPIC_DEVELOPMENT_DISCIPLINE.md`, `eos/EOS_ASSISTANT_KNOWLEDGE.md`, `eos/EOS_MANIFEST.json`, and already-installed `eos/modules/` | Replaced cleanly to match the upstream EOS release and verified via SHA-256 digests |
| **Strictly preserved (`PRESERVED_ON_UPGRADE`)** | `eos/eos_repo_config.yaml`, `eos/eos_local_streams.yaml`, `eos/ENV_PREFIX`, `eos/allowed_signers`, custom files in `eos/footers/`, and your `AGENTS.md` / `CLAUDE.md` | Never overwritten during `--upgrade` |

### Optional Upgrade Flags

| Flag | Effect |
| :--- | :--- |
| **`--skip-discipline`** | Omits `eos/EPIC_DEVELOPMENT_DISCIPLINE.md` from the installed/upgraded files |
| **`--refresh-guide`** | Refreshes `AGENTS.eos.example.md` alongside the upgrade (still never touches `AGENTS.md`) |
| **`--with-module <name>`** | Installs and enables an optional module (`theory`, `lean`, `experiments`, `releases`, or `ops`) in `eos_repo_config.yaml` |
| **`--force`** | Overrides manifest drift or `in_progress` card checks and regenerates `eos/EOS_MANIFEST.json` |

### Why `--upgrade` May Refuse (and How to Resolve)

- **Active `in_progress` non-ledger cards found:** Wait for active agents to `release` (or run `reclaim` on stalled locks) rather than upgrading `eos/` underneath running writers.
- **Local customizations detected vs. `eos/EOS_MANIFEST.json` (or pre-manifest Git history):** If someone edited `eos/epic.py` directly, `--upgrade` lists the drifted files and stops. Move project-specific extensions into custom stream/plugin modules, or inspect the diff and pass `--force` to adopt the clean upstream framework and regenerate `EOS_MANIFEST.json`.

*(Note: Automatic update checks are disabled by default—`updates.check_enabled: false`—so EOS makes zero unsolicited network calls.)*

[↑ Back to Top](#table-of-contents)

---

## Adoption Readiness Checklist

Run these final verification commands from your repository root before wrapping up adoption:

```sh
# 1. Validate epic schemas, dependencies, and append-only decisions
python3 eos/epic.py checkpoint --epic <EPIC_DIR>

# 2. Audit rules and naming hygiene across the repo
python3 eos/epic.py check-rules

# 3. Launch the local Dashboard to inspect streams, Graphs, and Audit & Rules
python3 eos/epic.py site serve --writable --port 8765
```

Confirm each readiness item:

- [ ] `eos/` installed via `scripts/install.py` targeting `<REPO_ROOT>`.
- [ ] `.gitignore` includes `.eos-site/`, `.eos-chat/`, `.eos-board/`, `.eos-local/`, `**/.eos.lock`, and `eos/eos_local_streams.yaml`.
- [ ] `eos/eos_repo_config.yaml` configured with `repo_id`, `approval_authority`, `push_policy`, and `streams:` pointing to existing docs, RFCs, and notes in place.
- [ ] Lean localized summary wired into `AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/eos.mdc` pointing to `eos/EOS_AGENT_RULES.md`.
- [ ] 1–3 focused initial epics initialized (`specs/EOS_HOME.md` created), with zero bloated historical ticket backfills.
- [ ] `epic.py checkpoint` passes `validate --strict` cleanly on every active epic.
- [ ] `epic.py site serve` renders all streams, **Graphs** (`Dependency DAG` and `Knowledge Graph`), and **Audit & Rules** cleanly on `127.0.0.1`.

## Related Documentation

- [EOS Installation Guide](../INSTALLATION.md)
- [EOS User Guide](../USER_GUIDE.md)
- [EOS Vocabulary](../VOCABULARY.md)
- [Rules & Conflict Linter Handbook](RULES_AND_CONFLICT_LINTER_HANDBOOK.md)
- [EOS FAQ](../FAQ.md)

[↑ Back to Top](#table-of-contents)
