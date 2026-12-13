# Adopting SwarmCNS™ in an Existing Repository (Migration & Maintenance Handbook)

Adopt SwarmCNS alongside your active codebase without renaming, rewriting, or deleting any existing PRDs, RFCs, ADRs, `ROADMAP.md`, or GitHub Issues. This handbook is written for engineering leads and developers installing SwarmCNS into an existing repository, preventing agent rule context eviction, configuring shared and private streams, keeping `.gitignore` clean, and running safe upgrades.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

You do not need a greenfield repository to adopt EOS. SwarmCNS slots cleanly beside your existing engineering documents and workflows so active work gets durable card locks, append-only decision records, and a visual Dashboard without disrupting shipped history.

- **Zero document churn:** SwarmCNS never moves or renames your existing `docs/`, `rfcs/`, `adr/`, `ROADMAP.md`, or issue trackers. Cards point straight at existing document paths via `spec:` and external URLs via `external_refs:`.
- **Non-destructive installation & upgrades:** Running `scripts/install.py` installs only the lightweight `cns/` runtime and a starter `AGENTS.cns.example.md` file — never overwriting `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/`, `README.md`, or `docs/`, and verifying every upgrade against `cns/CNS_MANIFEST.json`.
- **Anti-bloat adoption:** Rather than backfilling hundreds of closed historical tickets into cards, SwarmCNS scaffolds **1–3 focused initial epics** covering only in-flight work, upcoming milestones, and open bugs.
- **Minimal prerequisites:** Git plus Python 3.10+ and `PyYAML` (with zero other runtime dependencies; see [Installation Guide](../INSTALLATION.md)).

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Team or Repository | Trigger Event | How SwarmCNS Adoption Helps | Practical Outcome |
| :--- | :--- | :--- | :--- |
| **Active Monorepo with Existing RFCs/ADRs** | Agents keep losing track of multi-file tasks across chat restarts | Installs `cns/` alongside `docs/adr/` and configures `markdown_dir` + `epics_dir` streams in `cns_repo_config.yaml` | Cards cite `docs/rfcs/014-billing-ledger.md` in place; Dashboard graphs connect RFCs to active code |
| **Public Open-Source Repository** | Maintainers want private sprint planning and agent rules without polluting public Git history | Adds `specs/`, `AGENTS.md`, `.cns-board/`, and `cns_local_streams.yaml` to `.gitignore` from commit 1 | Public `git ls-files` stays clean while CI verifies `--exclude-private --tracked-only` |
| **Multi-IDE Engineering Team** | Long `AGENTS.md` / `.cursor/rules/` files get silently truncated by IDE context limits | Applies the 3-Layer Rule Architecture (lean always-on index + on-demand `cns/CNS_AGENT_RULES.md`) | Zero rule eviction across Antigravity, Claude Code, Codex, and Grok Build |
| **Growing Project Upgrading SwarmCNS** | New SwarmCNS release adds Dashboard or Doctor checks | Runs `scripts/install.py --upgrade` during a quiet window (`0` `in_progress` cards) | Framework files update atomically via SHA-256 manifest while `cns_repo_config.yaml` and `AGENTS.md` remain untouched |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

### Story: Onboarding `my-existing-app` Without Moving a Single RFC

1. **Non-Destructive Install:** An engineering lead clones `eos` next to `my-existing-app` and runs `python3 /path/to/swarmcns/scripts/install.py --destination /path/to/my-existing-app`. Because the team already has `docs/rfcs/` and `ROADMAP.md`, she omits `--with-starter` so the adoption prompt builds epics tailored to their live roadmap.
2. **3-Phase Human-Gated Discovery:** She pastes [`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md) into her coding agent. In **Phase 1**, the agent inventories `docs/rfcs/014-billing-ledger.md`, `docs/adr/0007-idempotency-keys.md`, and open GitHub Issues without editing any files. In **Phase 2**, it proposes 2 focused epics (`EPIC_001_BIL`, `EPIC_002_REL`) plus a `markdown_dir` stream pointing at `docs/adr` and stops for approval.
3. **Approval & Verbatim Linking:** After she approves, **Phase 3** creates `specs/CNS_HOME.md`, generates `S1-01` citing `spec: ["docs/rfcs/014-billing-ledger.md §3"]`, records existing architecture rulings in `_cns/DECISIONS.md`, and wires a lean 20-line index into `AGENTS.md` pointing at `cns/CNS_AGENT_RULES.md`.
4. **Verification & Visual Inspection:** She runs `epic.py checkpoint`, `epic.py check-rules`, and `epic.py site serve --writable --port 8765`, confirming all streams, **Knowledge Graph** links to `docs/adr/`, and **Audit & Rules** pass cleanly.

```text
[Phase 1] Read-only scan: found 4 RFCs in docs/rfcs/, 7 ADRs in docs/adr/, 1 ROADMAP.md (0 files modified)
[Phase 2] Proposal approved: 2 focused epics + markdown_dir stream for docs/adr + gitignored .eos-*/ paths
[Phase 3] Checkpoint PASS on EPIC_001_BIL & EPIC_002_REL; Dashboard live on 127.0.0.1:8765
```

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Install SwarmCNS Into Your Repository

Keep a clean checkout of `eos` alongside your projects, then run [`scripts/install.py`](../../scripts/install.py) targeting your repository:

```sh
# 1. Standard install for an existing codebase (best when adopting active PRDs/roadmaps)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo

# 2. Optional: also scaffold a 4-card onboarding epic (specs/EPIC_000_CNS + specs/CNS_HOME.md)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# 3. Optional: enable domain modules (theory, lean, experiments, releases, ops) as needed
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module theory

# 4. Verify the installed CLI works immediately
python3 /path/to/your-repo/cns/epic.py --version
```

*(Tip: If you plan to run the 3-phase `ADOPT_EXISTING_REPO_PROMPT.md` right away, omit `--with-starter` so the agent scaffolds epics shaped around your real roadmap rather than a generic onboarding epic — or keep `--with-starter` if you want the 4-card setup checklist first.)*

### Step 2: Wire Agent Operating Rules Without Context Eviction

Open `cns/CNS_AGENT_RULES.md` (and `AGENTS.cns.example.md`), localize the 7 Section 1 placeholders (`<PYTHON_BIN>`, `<CNS_DIR>`, `<SPECS_ROOT>`, `<APPROVAL_AUTHORITY>`, `<PRIVATE_DIR>`, `<PUSH_POLICY>`, `<SITE_OUT_DIR>`), and wire a lean always-on summary into your coding tool (`AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/cns.mdc`) pointing to the full on-demand rulebooks in `cns/`.

### Step 3: Run the 3-Phase Adoption Prompt

Paste [`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md) into your AI coding agent inside `/path/to/your-repo`. Once you approve the Phase 2 map and the agent scaffolds your initial epics in Phase 3, verify everything locally:

```sh
# 1. Checkpoint each created epic and confirm validate --strict passes
python3 cns/epic.py checkpoint --epic <EPIC_DIR>

# 2. Build a static verification snapshot
python3 cns/epic.py site build --out .cns-site

# 3. Launch the local writable Dashboard on loopback 127.0.0.1
python3 cns/epic.py site serve --writable --port 8765
```

### Step 4: Configure Streams & Point Cards at Existing Docs

Pin exact lanes in `cns/cns_repo_config.yaml` (or leave `streams:` omitted for automatic discovery) and reference existing RFCs, ADRs, and issues verbatim via `spec:` and `external_refs:`:

```yaml
repo_id: my-existing-app
approval_authority: Engineering Lead
push_policy: no_push
tool_path: cns/epic.py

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
    path: .cns-knowledge
```

### Step 5: Lock Down `.gitignore` & Privacy Hygiene

Add SwarmCNS's local runtime, lock, and private-stream paths to `.gitignore` from commit 1:

```gitignore
.cns-site/
.cns-chat/
.cns-board/
.cns-local/
**/.cns.lock
cns/cns_local_streams.yaml
```

When excluding private local streams (`cns/cns_local_streams.yaml`) in shared builds or public-repo CI:

```sh
# 1. Build a shared Dashboard snapshot omitting private local streams
python3 cns/epic.py site build --out .cns-site-shared --exclude-private

# 2. Run stale evidence verification in public-repo CI
python3 cns/epic.py stale --strict --exclude-private --tracked-only
```

### Step 6: Run Safe Framework Upgrades During Quiet Windows

Confirm no non-ledger work cards are `in_progress`, then run `--upgrade` cleanly:

```sh
# 1. Standard safe upgrade during a quiet window
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade

# 2. Upgrade while also enabling an optional domain module (theory, lean, experiments, releases, ops)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade --with-module experiments

# 3. Check manually whether a newer SwarmCNS release is available (opt-in; zero unsolicited network calls)
python3 cns/epic.py upgrade-check --force-check
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Prerequisites and Non-Destructive Promise

SwarmCNS slots directly beside your existing engineering artifacts without requiring a migration of historical issues or documentation:

- **Git is required:** SwarmCNS relies on Git for append-only `_cns/DECISIONS.md` checks (`validate --strict`), `.gitignore` privacy isolation, rollback safety, and `git rev-parse --git-common-dir` worktree resolution.
- **Python 3.10+ and `PyYAML`:** Core SwarmCNS has **zero** other runtime dependencies (see [Installation Guide](../INSTALLATION.md)).
- **Files SwarmCNS adds on a fresh install:** Copies the lightweight runtime into `<repo>/cns/` and a starter reference into `<repo>/AGENTS.cns.example.md`.
- **Existing files SwarmCNS never touches:** Never overwrites an existing `cns/` directory, `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/`, `docs/`, `README.md`, or PRDs—and never copies SwarmCNS's own `specs/` or `examples/` into your project.

### Agent Rules Placeholders, Per-Tool Wiring & Context Budget

Without SwarmCNS rules active in your AI tool's instructions, agents fall back to chat memory, duplicate status checkboxes into specs, and skip `claim` and `checkpoint`.

#### Section 1 Placeholders (`cns/CNS_AGENT_RULES.md`)

| Placeholder | What to Set | Example |
| :--- | :--- | :--- |
| `<PYTHON_BIN>` | Exact Python 3.10+ binary with `PyYAML` (never `-O`) | `.venv/bin/python` or `python3` |
| `<CNS_DIR>` | Installed SwarmCNS folder inside the repo | `eos` |
| `<SPECS_ROOT>` | Root holding `CNS_HOME.md` and epics | `specs` or `internal/specs` |
| `<APPROVAL_AUTHORITY>` | Human owner or decision authority (matches `cns_repo_config.yaml`) | `Project Owner` |
| `<PRIVATE_DIR>` | Optional gitignored folder for private CRM or ops | `internal/private` or `none` |
| `<PUSH_POLICY>` | Git push rule in `cns/cns_repo_config.yaml` | `push_on_complete` or `no_push` |
| `<SITE_OUT_DIR>` | Gitignored output directory for static Dashboard builds | `.cns-site` |

#### Where to Wire Per Coding Tool

- **Antigravity / Codex:** Merge the concise summary from `AGENTS.cns.example.md` into `<repo>/AGENTS.md` and point to `cns/CNS_AGENT_RULES.md` (plus optional `cns/EPIC_DEVELOPMENT_DISCIPLINE.md`).
- **Claude Code:** Import or summarize the localized contract in `<repo>/CLAUDE.md`.
- **Grok Build (formerly Cursor):** Create `.cursor/rules/eos.mdc` with `alwaysApply: true` containing the lean summary and pointer to `eos/CNS_AGENT_RULES.md`.

#### Watch Your Always-On Rule Context Budget

Many AI IDEs and CLIs silently truncate or evict always-on rules (`AGENTS.md`, `CLAUDE.md`, `.cursor/rules/`) past a hidden character or token cap. Follow the **3-Layer Rule Architecture** in [`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](../../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md) and the [Rules & Conflict Linter Handbook](RULES_AND_CONFLICT_LINTER_HANDBOOK.md):

1. **Always-on index (`AGENTS.md` / `CLAUDE.md`):** Keep it short and dense—runtime commands, rehydration order, `claim` / `release` / `checkpoint`, and 1-line pointers.
2. **On-demand contracts (`cns/CNS_AGENT_RULES.md`, `cns/EPIC_DEVELOPMENT_DISCIPLINE.md`, `cns/CNS_ASSISTANT_KNOWLEDGE.md`):** Leave full rulebooks on disk so agents read them when starting epics, running Crucibles, or coordinating Metaswarms.

### The 3-Phase Adoption Prompt (`ADOPT_EXISTING_REPO_PROMPT.md`)

[`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md) is a human-gated onboarding prompt you paste into your AI coding agent inside `/path/to/your-repo`:

- **Phase 1 — Read-Only Discovery and Inventory (Zero Edits):** Confirms Git status and `cns/epic.py` + `cns/CNS_AGENT_RULES.md`, catalogs existing PRDs/RFCs/ADRs/notes (`docs/`, `design/`, `rfcs/`, `specs/`, `adr/`, `notes/`), checks planning files (`ROADMAP.md`, `TODO.md`, `BACKLOG.md`, `PLAN.md`, `CHANGELOG.md`), and inspects open GitHub Issues/Milestones/PRs (if `gh` is authenticated; skips gracefully otherwise) plus existing rule files.
- **Phase 2 — Proposed SwarmCNS Adoption Map (Stops for Your Approval):** Proposes `eos/cns_repo_config.yaml` (plus optional `eos/cns_local_streams.yaml`), applies the **Anti-Bloat Rule** (never backfilling shipped historical tickets; summarizing shipped foundation work in one baseline note and scoping **1–3 focused initial epics** `EPIC_001_<XXX>` plus optional `DEFERRED/EPIC_099_IDE`), and shows the exact agent rules diff while asking whether to adopt `NNN_XXX_NAME.md` numbering for new specs.
- **Phase 3 — Scaffold, Configure and Verify (After Approval Only):** Updates `cns/cns_repo_config.yaml` and `.gitignore`, initializes approved epics and cards (`epic.py init`, `epic.py new`, `epic.py bug`), records standing rulings in `_cns/DECISIONS.md`, creates `specs/CNS_HOME.md`, wires the localized rules summary, and verifies with `checkpoint`, `site build`, and `site serve`.

### Organizing Streams, Document Pointers & Private Hygiene

With zero `streams:` configuration, SwarmCNS auto-discovers epics (`_cns/EPIC.md`), ideas, CRM, advisory, marketing, notes, and watchlists (see [User Guide](../USER_GUIDE.md) and [`framework/cns_config.py`](../../framework/cns_config.py)).

| `kind` | What It Points To | Ideal For |
| :--- | :--- | :--- |
| **`epics_dir`** | Parent folder containing multiple `EPIC_*` directories | Active or completed engineering and research epics |
| **`epic_stream`** | One specific `EPIC_*` folder | Standing backlogs (`IDE`, `CRM`, `WCH`, `NOT`, marketing, or advisory tracks) |
| **`markdown_table`** | Existing Markdown file with a structured table | Watchlists, vendor trackers, and release checklists kept in place |
| **`markdown_dir`** | Existing directory of Markdown files | Existing `docs/adr/`, `rfcs/`, `notes/`, or design folders (see [Knowledge Base Handbook](KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md)) |
| **`knowledge_index`** | `knowledge.py` inventory folder containing `CURRENT.json` | Indexed source declarations and federated symbol inventories |

Link existing documents verbatim in `spec:` and external issue or PR URLs in `external_refs:` (`resolve_doc()` resolves `spec:` paths relative to the epic folder, `specs/`, or the repository root, so `docs/rfcs/014-billing-ledger.md` works directly without moving the file):

```yaml
spec:
  - "docs/rfcs/014-billing-ledger.md §3"
  - "docs/adr/0007-idempotency-keys.md"
external_refs:
  - "https://github.com/org/repo/issues/412"
```

Keep confidential streams (founder CRM, private outreach, local-only notes) in a separate **gitignored** `cns/cns_local_streams.yaml` beside `cns/cns_repo_config.yaml` (see [CRM & Business Operations Handbook](CRM_OUTREACH_AND_OPS_HANDBOOK.md)). Entries loaded from `cns_local_streams.yaml` automatically default to `private: true`.

For **public or potentially public repositories** (see [Security Model](../../SECURITY.md)):

- **Private or open-governance repos:** Commit `specs/`, `cns/`, and `AGENTS.md` normally while keeping `.cns-board/`, `.cns-local/`, `.cns-site/`, `.cns-chat/`, and `cns/cns_local_streams.yaml` gitignored.
- **Public repos keeping internal specs/configs out of Git:** Add internal paths (`specs/`, `AGENTS.md`, `CLAUDE.md`, `.cursor/`, `internal/`) to `.gitignore` from the first commit and verify tracked files with `git ls-files` before pushing.
- **Public-repo CI evidence check:** Pass `--exclude-private --tracked-only` in GitHub Actions so CI skips gitignored private streams and machine-local paths cleanly.

### Safe Framework Upgrades & Manifest Drift

SwarmCNS records every shipped file's SHA-256 hash inside `cns/CNS_MANIFEST.json` so upgrades never silently overwrite local customizations or active agent work.

#### What `--upgrade` Updates vs. Preserves

| Category | Exact Files & Directories | Behavior |
| :--- | :--- | :--- |
| **Atomically updated** | `cns/*.py`, `cns/site_assets/`, `cns/cns_templates/`, `cns/CNS_AGENT_RULES.md`, `cns/EPIC_DEVELOPMENT_DISCIPLINE.md`, `cns/CNS_ASSISTANT_KNOWLEDGE.md`, `cns/CNS_MANIFEST.json`, and already-installed `cns/modules/` | Replaced cleanly to match the upstream SwarmCNS release and verified via SHA-256 digests |
| **Strictly preserved (`PRESERVED_ON_UPGRADE`)** | `cns/cns_repo_config.yaml`, `cns/cns_local_streams.yaml`, `cns/ENV_PREFIX`, `cns/allowed_signers`, custom files in `cns/footers/`, and your `AGENTS.md` / `CLAUDE.md` | Never overwritten during `--upgrade` |

#### Optional Upgrade Flags

| Flag | Effect |
| :--- | :--- |
| **`--skip-discipline`** | Omits `cns/EPIC_DEVELOPMENT_DISCIPLINE.md` from the installed/upgraded files |
| **`--refresh-guide`** | Refreshes `AGENTS.cns.example.md` alongside the upgrade (still never touches `AGENTS.md`) |
| **`--with-module <name>`** | Installs and enables an optional module (`theory`, `lean`, `experiments`, `releases`, or `ops`) in `cns_repo_config.yaml` |
| **`--force`** | Overrides manifest drift or `in_progress` card checks and regenerates `cns/CNS_MANIFEST.json` |

#### Why `--upgrade` May Refuse (and How to Resolve)

- **Active `in_progress` non-ledger cards found:** Wait for active agents to `release` (or run `reclaim` on stalled locks) rather than upgrading `cns/` underneath running writers.
- **Local customizations detected vs. `cns/CNS_MANIFEST.json` (or pre-manifest Git history):** If someone edited `cns/epic.py` directly, `--upgrade` lists the drifted files and stops. Move project-specific extensions into custom stream/plugin modules, or inspect the diff and pass `--force` to adopt the clean upstream framework and regenerate `CNS_MANIFEST.json`.

*(Note: Automatic update checks are disabled by default—`updates.check_enabled: false`—so SwarmCNS makes zero unsolicited network calls.)*

### Adoption Readiness Checklist

Run these final verification commands from your repository root before wrapping up adoption:

```sh
# 1. Validate epic schemas, dependencies, and append-only decisions
python3 cns/epic.py checkpoint --epic <EPIC_DIR>

# 2. Audit rules and naming hygiene across the repo
python3 cns/epic.py check-rules

# 3. Launch the local Dashboard to inspect streams, Graphs, and Audit & Rules
python3 cns/epic.py site serve --writable --port 8765
```

Confirm each readiness item:

- [ ] `cns/` installed via `scripts/install.py` targeting `<REPO_ROOT>`.
- [ ] `.gitignore` includes `.cns-site/`, `.cns-chat/`, `.cns-board/`, `.cns-local/`, `**/.cns.lock`, and `cns/cns_local_streams.yaml`.
- [ ] `cns/cns_repo_config.yaml` configured with `repo_id`, `approval_authority`, `push_policy`, and `streams:` pointing to existing docs, RFCs, and notes in place.
- [ ] Lean localized summary wired into `AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/cns.mdc` pointing to `cns/CNS_AGENT_RULES.md`.
- [ ] 1–3 focused initial epics initialized (`specs/CNS_HOME.md` created), with zero bloated historical ticket backfills.
- [ ] `epic.py checkpoint` passes `validate --strict` cleanly on every active epic.
- [ ] `epic.py site serve` renders all streams, **Graphs** (`Dependency DAG` and `Knowledge Graph`), and **Audit & Rules** cleanly on `127.0.0.1`.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[SwarmCNS Installation Guide](../INSTALLATION.md)**
- **[SwarmCNS User Guide](../USER_GUIDE.md)**
- **[SwarmCNS Vocabulary](../VOCABULARY.md)**
- **[Rules & Conflict Linter Handbook](RULES_AND_CONFLICT_LINTER_HANDBOOK.md)**
- **[CRM & Business Operations Handbook](CRM_OUTREACH_AND_OPS_HANDBOOK.md)** — Custom streams, private local streams, and business/outreach ledgers.
- **[SwarmCNS FAQ](../FAQ.md)**

[↑ Back to Top](#table-of-contents)
