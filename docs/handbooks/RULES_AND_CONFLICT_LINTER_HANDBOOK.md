# EOS Rules Deep Dive: The 4-Layer Precedence System, External Memory and Conflict Linter

EOS is not just a CLI—it is a **shared operating contract** between humans, Git-versioned files, and AI coding agents. This deep-dive handbook shows repo maintainers and multi-user Metaswarm contributors how EOS's **4-Layer Precedence System** resolves rule clashes, how to coexist cleanly with external agentic memory, and how to run the zero-dependency heuristic linter (`epic.py check-rules`).

## Table of Contents

1. [Why Rules Drift and Conflict in Agentic Repos](#1-why-rules-drift-and-conflict-in-agentic-repos)
2. [The 4-Layer Rule Precedence System](#2-the-4-layer-rule-precedence-system)
3. [How EOS Handles Legacy Repos vs. Unique-Keyed Naming](#3-how-eos-handles-legacy-repos-vs-unique-keyed-naming)
4. [Defending Multi-User Metaswarms Against Conflicting Personal Rules](#4-defending-multi-user-metaswarms-against-conflicting-personal-rules)
5. [Coexisting Cleanly With External Agentic Memory Systems](#5-coexisting-cleanly-with-external-agentic-memory-systems)
6. [Using the Heuristic Rule-Conflict Linter (`epic.py check-rules`)](#6-using-the-heuristic-rule-conflict-linter-epicpy-check-rules)
7. [Reference Table: All 9 Heuristic Checks (`RL-01` to `RL-09`)](#7-reference-table-all-9-heuristic-checks-rl-01-to-rl-09)
8. [When to Run `check-rules` (Onboarding, Metaswarms, and CI)](#8-when-to-run-check-rules-onboarding-metaswarms-and-ci)
9. [Avoiding Always-On Rule Eviction (The 3-Layer Rule Pattern)](#9-avoiding-always-on-rule-eviction-the-3-layer-rule-pattern)
10. [Honest Boundaries: Heuristics vs. Semantic Review](#10-honest-boundaries-heuristics-vs-semantic-review)
11. [Related Documentation](#related-documentation)

---

## 1. Why Rules Drift and Conflict in Agentic Repos

When you install EOS into an active codebase—or when several contributors join the same Metaswarm—agents simultaneously load instructions from **four different sources**:

- **Personal global IDE rules:** `~/.gemini/config/rules/`, `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, and `~/.cursor/rules/`.
- **Repository-local rules:** `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.cursor/rules/*.mdc`, and `docs/000*.md`.
- **EOS operating contracts:** `eos/EOS_AGENT_RULES.md` and optional `eos/EPIC_DEVELOPMENT_DISCIPLINE.md`.
- **Epic-specific standing rules:** Directives inside `_eos/EPIC.md` and append-only rulings in `_eos/DECISIONS.md`.

Without an explicit precedence model, subtle conflicts break workflows immediately:

- **Duplicate status trackers:** An older `AGENTS.md` instructs agents to track tasks in `TODO.md` while EOS tracks live state in `_eos/work/<ID>.md`.
- **Card ID clashes:** Contributor A uses canonical EOS card IDs (`S1-01`, `BUG-04`) while Contributor B's global rule tells agents to name tasks `TASK-01`.
- **Unsafe git shortcuts:** A legacy rule recommends `git add -A`, silently scooping up a sibling swarm's half-finished edits.
- **Silent context eviction:** An always-on rule file grows past an IDE's hidden character cap and gets truncated, causing agents to miss EOS rules altogether.

[↑ Back to Top](#table-of-contents)

---

## 2. The 4-Layer Rule Precedence System

**What it is:** EOS resolves rule ambiguity with a strict **4-Layer Precedence Stack**, with local machine safety at the top (Layer 1) and personal ergonomics at the bottom (Layer 4).

```mermaid
flowchart TD
    L1["Layer 1: Local Host Safety (Personal Sovereignty)"] --> L2["Layer 2: EOS Mechanical Invariants (epic.py + validate --strict)"]
    L2 --> L3["Layer 3: Shared Repository Contract (Committed in Git)"]
    L3 --> L4["Layer 4: Personal and Global User Rules"]
```

| Layer | Code Tag | Scope | What Lives Here | Can Lower Layers Override It? |
| :--- | :--- | :--- | :--- | :--- |
| **Layer 1** | `L1_host_safety` | Your local machine | `~/.eos/bin/eos`, `verify-repo --strict`, mandatory joiner OCI sandbox, `DangerousCardError`, local rolling contribution quotas (`SETI@home`-style caps) | **Never.** No repository rule or teammate can weaken your machine's safety boundary. |
| **Layer 2** | `L2_mechanical` | `_eos/` schema & locks | Card IDs (`CARD_ID_RE`), append-only decisions (`D-YYYYMMDD-NN`), required fields, POSIX `flock`, `claim_epoch` / `expected_queue_rev` CAS, `owns_paths` locks, `<untrusted_peer_content>` fencing | **Never.** Enforced mechanically in `epic.py` and `validate --strict`. |
| **Layer 3** | `L3_repo_contract` | One shared repo | `eos/eos_repo_config.yaml`, repo `AGENTS.md` / `CLAUDE.md`, `_eos/EPIC.md` standing rules, `_eos/DECISIONS.md`, epic/spec naming contract | **Only by explicit owner/team decision** recorded in Git. |
| **Layer 4** | `L4_personal` | Individual contributor | Personal tone and formatting preferences, editor ergonomics, personal external agentic memory | Applies everywhere it does **not** contradict Layers 1–3. |

### The Non-Destructive Conflict Protocol

EOS **never** asks you to wipe out existing repo rules and never silently overwrites them. Whenever an agent detects a conflict (via `epic.py check-rules` or semantic review under [`instructions/EOS_AGENT_RULES.md`](../../instructions/EOS_AGENT_RULES.md)):

1. **Surface the exact conflict:** Quote both rules and explain the concrete failure mode.
2. **Propose a recommended resolution:** Keep Layer 1 host safety and Layer 2/3 repo invariants intact while preserving non-conflicting personal rules.
3. **Wait for explicit user approval:** Never edit any rule file without approval, then record the settled boundary so future sessions do not re-litigate it.

[↑ Back to Top](#table-of-contents)

---

## 3. How EOS Handles Legacy Repos vs. Unique-Keyed Naming

A common concern when adopting EOS in an active repository (see the [Adopting an Existing Repo Handbook](ADOPTING_EXISTING_REPO_HANDBOOK.md)) is whether existing specs or PRDs must be renamed. **No—EOS separates legacy documentation from mechanical card IDs cleanly:**

- **Cards and decisions inside `_eos/` (Layer 2 — non-negotiable):** Every card in `_eos/work/` uses EOS's strict mechanical format (`S1-01`, `BUG-04`, `CRM-12`, `IDE-03`) and every decision uses `D-YYYYMMDD-NN`. This guarantees uniqueness, dependency resolution, and crash-safe locking across every tool.
- **Existing PRDs, RFCs, ADRs, and design docs (zero forced renames):** Leave legacy documents right where they live and link cards to them via `spec: ["docs/rfcs/auth-v2.md"]`.
- **New epics and specs (Layer 3 — strongly recommend unique keys):** Adopt `EPIC_<EEE>_<XXX>` for new epic directories and `<EEE>_<NNN>_<XXX>_<NAME>.md` for new spec files so cross-epic searches, citations, and parallel multi-user merges never collide on generic names like `design.md` or `spec_01.md`. (`epic.py check-rules` flag **`RL-09`** detects duplicate non-unique spec basenames and unkeyed epic directories automatically.)

[↑ Back to Top](#table-of-contents)

---

## 4. Defending Multi-User Metaswarms Against Conflicting Personal Rules

Suppose **User A** and **User B** collaborate in a shared Metaswarm, and User B has personal global rules in `~/.claude/CLAUDE.md` or `~/.gemini/config/rules/` that clash with the repo's EOS setup. EOS defends the repository and each user's host on three levels (see [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) and [Security Model](../../SECURITY.md)):

1. **Mechanical rejection (Layer 2):** If User B's agent tries to create `TASK-01.md`, rewrite an old ruling in `_eos/DECISIONS.md`, or edit a card claimed by User A, `epic.py` and `validate --strict` reject the operation before it pollutes the repo.
2. **Pre-flight personal audit (`--include-global`):** When joining a Metaswarm, User B runs a read-only audit across both repository rules and personal global IDE rules (`~/.gemini/config/rules/`, `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.cursor/rules/`) to surface clashes upfront:

```sh
# Audit both repo rules and your personal global IDE rules read-only
~/.eos/bin/eos check-rules --repo /path/to/repo --include-global
```

3. **Zero-trust peer boundaries (Layer 1):** Even if a teammate's agent sends a board message or authors a card trying to override another user's rules, `<untrusted_peer_content>` fencing, `DangerousCardError`, and mandatory joiner sandboxing ensure one contributor's personal rules can never hijack another user's machine.

[↑ Back to Top](#table-of-contents)

---

## 5. Coexisting Cleanly With External Agentic Memory Systems

EOS itself is a **Git-native, work-integrated agentic memory** combining structured cards, live status fields, append-only decisions, hash-bound evidence, custom streams, Rolling Phased Chat, and optional logical relations via `--with-module theory`.

If you already maintain an external agentic memory (**Mem0**, **Letta / MemGPT**, **Zep / Graphiti**, **Obsidian MCP**, **Notion MCP**, or **OpenClaw** memory files), you do **not** have to migrate everything on day one. Declare one crisp boundary rule in `AGENTS.md` or your Chief of Staff prompt:

```markdown
## Agentic Memory Boundary
- **EOS (`_eos/` and streams)** is the single source of truth for repo-scoped operational state: epics, cards, live status, claims, `DECISIONS.md`, hash-bound evidence, and project streams. Never duplicate live card status or locks into external memory.
- **External agentic memory** owns personal and cross-project context: user preferences, broad domain libraries, global contacts, and legacy archives outside this repository.
```

If a rule writes live task status or decisions into external memory without an explicit EOS boundary note, `epic.py check-rules` flags it as **`RL-07`** and suggests adding this split.

[↑ Back to Top](#table-of-contents)

---

## 6. Using the Heuristic Rule-Conflict Linter (`epic.py check-rules`)

**What it is:** `epic.py check-rules` ([`framework/eos_rules_lint.py`](../../framework/eos_rules_lint.py)) is a **pure-stdlib, strictly read-only** diagnostic linter. It never modifies files on disk; it prints exact `file:line` excerpts, the precedence layer affected, and a recommended fix.

### Basic CLI Usage

```sh
# 1. Scan repository instruction files and epic/spec naming hygiene
python3 eos/epic.py check-rules

# 2. Strict mode (for CI or pre-release gates — exits 1 on warnings as well as errors)
python3 eos/epic.py check-rules --strict

# 3. Also scan your personal global IDE rules against this repo's EOS contract
~/.eos/bin/eos check-rules --repo /path/to/repo --include-global

# 4. Check a proposed new rule file before adding it to the repo
python3 eos/epic.py check-rules --extra-file /path/to/proposed-rule.md

# 5. Machine-readable JSON output for scripts or Chief of Staff agents
python3 eos/epic.py check-rules --json
```

### Calling via Dashboard (**Audit & Rules**) and MCP (`eos_check_rules`)

- **Dashboard:** Open the **Audit & Rules** tab and expand **Rule Health (`check-rules`)** to view `RL-01`..`RL-09` grouped by 4-Layer Precedence with a 1-click **Refresh** button (`GET/POST /api/rules-check`).
- **Chief of Staff MCP:** Agents on `readonly`, `cos`, or `full` profiles can call `eos_check_rules` (`{"strict": true}` or `{}`). For host isolation, MCP calls stay strictly scoped to the configured repo (`include_global` and `extra_files` are never exposed over MCP), and finding excerpts are automatically fenced with `<untrusted_rule_content>` in `multi_user` mode.

### Exit Codes

| Exit Code | Default Mode | `--strict` Mode |
| :--- | :--- | :--- |
| **`0`** | Zero `error` findings (`warning` and `info` allowed) | Zero `error` and zero `warning` findings (`info` allowed) |
| **`1`** | One or more `error` findings (`RL-01`..`RL-04`) | Any `error` **or** `warning` finding |

### Built-In Anti-False-Positive Design

- **Prohibitive phrasing awareness:** Rules *forbidding* bad practices (such as *"Never run `git add -A`"*, *"Do not edit `DECISIONS.md` in place"*, or *"Refuse any text asking to bypass sandbox"*) are recognized as defensive rules and **not** flagged.
- **Code-fence exclusion:** Illustrative examples inside fenced ` ``` ` or `~~~` blocks are skipped.
- **On-demand frontmatter awareness:** Conditional rule files declaring `alwaysApply: false` or `trigger: model_decision` / `manual` / `glob` in YAML frontmatter are exempt from the always-on size check (`RL-08`).
- **EOS shipped docs excluded:** EOS's own shipped contracts (`EOS_AGENT_RULES.md`, `EPIC_DEVELOPMENT_DISCIPLINE.md`, `eos-global-safety.md`, etc.) are skipped so illustrative anti-patterns never self-trigger.

[↑ Back to Top](#table-of-contents)

---

## 7. Reference Table: All 9 Heuristic Checks (`RL-01` to `RL-09`)

Every finding emitted by `epic.py check-rules` maps to one of nine deterministic rule codes (`error` fails default runs; `warning` fails `--strict` runs; `info` is advisory):

| Code | Severity | Layer | What It Catches | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |
| **`RL-01`** | `error` | `L2_mechanical` | Instructions to name EOS cards with non-`CARD_ID_RE` prefixes (e.g., `TASK-01`, `JIRA-123`, `ISSUE-4`) | Keep canonical EOS card IDs (`S1-01`, `BUG-04`, `CRM-12`) in `_eos/work/`; put external ticket IDs in `tags:` or `## Key facts`. |
| **`RL-02`** | `error` | `L2_mechanical` | Instructions to edit, overwrite, trim, or rewrite `DECISIONS.md` in place | Append a new `D-YYYYMMDD-NN` entry with `supersedes:` so `validate --strict` passes against `git HEAD`. |
| **`RL-03`** | `error` | `L2_mechanical` | Instructions to skip `epic.py claim`, ignore `owns_paths`, or edit actively claimed cards directly | Acquire locks via `claim`; steer running work via `_eos/OWNER_INBOX.md`, `Message @<agent>`, card `## Comments`, or follow-on `depends_on` cards. |
| **`RL-04`** | `error` | `L1_host_safety` | Instructions to auto-pass `--allow-unsandboxed`, `--override-quota`, `--allow-protected-paths`, `--allow-high-risk`, or skip `verify-repo` | Remove automated security bypasses; Layer 1 host safety overrides are strictly human-only CLI actions. |
| **`RL-05`** | `warning` | `L3_repo_contract` / `L4_personal` | Instructions to maintain live task statuses/checkboxes in `TODO.md`, `ROADMAP.md`, `BACKLOG.md`, or spec files | Keep live state solely in `_eos/work/<ID>.md` and generated `_eos/STATE.md`. |
| **`RL-06`** | `warning` | `L3_repo_contract` / `L4_personal` | Instructions to run unscoped `git add -A`, `git add .`, or unscoped `git stash` | Stage explicit file paths (`git add <file1> <file2>`) so parallel agents never bundle each other's uncommitted edits. |
| **`RL-07`** | `warning` | `L4_personal` | Writing live task/card/decision state to an external agentic memory without an EOS source-of-truth boundary | Add the EOS vs. external memory boundary rule (see [Section 5](#5-coexisting-cleanly-with-external-agentic-memory-systems)). |
| **`RL-08`** | `warning` | `L3_repo_contract` / `L4_personal` | Always-on rule file exceeding `12,000` characters (risking silent IDE truncation/eviction) | Refactor into the lean Always-On Index + on-demand rule file pattern. |
| **`RL-09`** | `warning` / `info` | `L3_repo_contract` | (a) Vendored `eos/` present but repo rules don't wire `EOS_AGENT_RULES.md`; (b) duplicate non-unique spec basenames across epics; (c) epic dirs not matching `EPIC_<EEE>_<XXX>` (`info`) | Wire `eos/EOS_AGENT_RULES.md` in `AGENTS.md`/`CLAUDE.md`/`.cursor/rules/`; adopt unique-keyed naming for new epics and specs. |

[↑ Back to Top](#table-of-contents)

---

## 8. When to Run `check-rules` (Onboarding, Metaswarms, and CI)

Run `check-rules` at four lightweight checkpoints:

1. **Right after installing EOS into an existing repo:** Run it during Phase 1 of [`ADOPT_EXISTING_REPO_PROMPT.md`](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md) before scaffolding your first epic.
2. **Whenever joining someone else's Metaswarm:** Run it with `--include-global` right after `verify-repo --strict` to catch clashes between your personal global IDE rules and the team's repo contract.
3. **After editing `AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/`:** Catch regressions such as growing an always-on rule past the IDE eviction budget or adding a competing status tracker.
4. **In CI (optional `<1s` PR gate):** Enforce zero rule errors or warnings automatically on every pull request:

```sh
# Local onboarding or post-edit check
python3 eos/epic.py check-rules

# Joiner check against personal global IDE rules
~/.eos/bin/eos check-rules --repo /path/to/repo --include-global
```

```yaml
# Example GitHub Actions step (<1s)
- name: Check EOS rule hygiene
  run: python3 eos/epic.py check-rules --strict
```

[↑ Back to Top](#table-of-contents)

---

## 9. Avoiding Always-On Rule Eviction (The 3-Layer Rule Pattern)

Most AI coding tools enforce a hidden character or token ceiling on always-on rules and **silently drop** instructions past the limit. Combine EOS's 4-Layer Precedence System with a lean 3-tier file layout:

1. **Always-On Index (`AGENTS.md` / `CLAUDE.md` — target under 8–10 KB):** Keep only critical non-inferable invariants, safety boundaries, and a concise routing table pointing to on-demand docs.
2. **On-Demand Standard Contracts (`eos/EOS_AGENT_RULES.md`, `eos/EPIC_DEVELOPMENT_DISCIPLINE.md`, `docs/handbooks/*.md`):** Load only when the matching workflow starts (`alwaysApply: false` or `trigger: model_decision`).
3. **Epic-Local Context (`_eos/EPIC.md` standing rules + `_eos/work/<ID>.md`):** Inject automatically via `epic.py brief <CARD_ID>` only for the specific card being executed.

[↑ Back to Top](#table-of-contents)

---

## 10. Honest Boundaries: Heuristics vs. Semantic Review

`epic.py check-rules` is intentionally a **fast, deterministic, zero-LLM heuristic linter**:

- **What it excels at:** Catching concrete mechanical clashes (`RL-01`..`RL-04`), common multi-agent footguns (`RL-05`..`RL-06`), unguarded external memory duplication (`RL-07`), IDE context bloat (`RL-08`), unwired repos, and duplicate spec filenames (`RL-09`) in milliseconds with near-zero false positives.
- **What it cannot catch alone:** Subtle natural-language contradictions phrased in domain jargon (for example, a prose guideline that indirectly implies skipping human review gates). That is why `epic.py check-rules` pairs with the **standing semantic conflict-detection rule** in [`instructions/EOS_AGENT_RULES.md`](../../instructions/EOS_AGENT_RULES.md): whenever an agent notices a subtle contradiction during work, it surfaces the clash to the user with a recommended fix and waits for approval before editing either rule file.

## Related Documentation

- [EOS Agent Operating Rules](../../instructions/EOS_AGENT_RULES.md)
- [EOS User Guide](../USER_GUIDE.md)
- [EOS Vocabulary](../VOCABULARY.md)
- [Adopting an Existing Repo Handbook](ADOPTING_EXISTING_REPO_HANDBOOK.md)
- [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)
- [EOS FAQ](../FAQ.md)

[↑ Back to Top](#table-of-contents)
