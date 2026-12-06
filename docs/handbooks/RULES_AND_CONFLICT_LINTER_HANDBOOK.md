# EOS Rules Deep Dive: The 4-Layer Precedence System, External Memory and Conflict Linter

EOS is not just a CLI — it is a **shared operating contract** between humans, versioned files, and AI agents. In a solo repo, conflicting rules cause drift; in a multi-IDE or multi-user **Metaswarm**, conflicting personal rules across contributors can break task queues, collide on file names, or undermine host safety.

This deep-dive handbook explains how rules work in EOS, how the **4-Layer Precedence System** resolves clashes across users and legacy repositories, how to coexist cleanly with an external agentic memory, and how to run EOS's zero-dependency heuristic linter (`epic.py check-rules`) during onboarding, daily work, and CI.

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

---

## 1. Why Rules Drift and Conflict in Agentic Repos

When you install EOS into a real project — or when several contributors join the same Metaswarm — agents simultaneously load instructions from **four different places**:

- Personal global IDE rules (`~/.gemini/config/rules/`, `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.cursor/rules/`)
- Repository-local rules (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.cursor/rules/*.mdc`, `docs/000*.md`)
- EOS's operating contract (`eos/EOS_AGENT_RULES.md`) and optional playbook (`eos/EPIC_DEVELOPMENT_DISCIPLINE.md`)
- Epic-specific standing rules inside `_eos/EPIC.md` and rulings in `_eos/DECISIONS.md`

Without an explicit precedence model, subtle conflicts appear immediately:

- A user's older `AGENTS.md` says *"track open tasks in `TODO.md`"* while EOS tracks live state in `_eos/work/<ID>.md`.
- Contributor A uses EOS's canonical card IDs (`S1-01`, `BUG-04`) while Contributor B's global rule says *"name tasks `TASK-01`."*
- An older repo rule says *"run `git add -A` before committing"* — silently scooping up a sibling swarm's half-finished work.
- An always-on rule file grows past an IDE's hidden character cap and gets **silently truncated**, so agents stop seeing EOS rules altogether.

[↑ Back to Top](#table-of-contents)

---

## 2. The 4-Layer Rule Precedence System

EOS resolves rule ambiguity with a strict **4-Layer Precedence Stack** (highest priority at Layer 1):

```mermaid
flowchart TD
    L1["Layer 1: Local Host Safety (Personal Sovereignty)"] --> L2["Layer 2: EOS Mechanical Invariants (epic.py + validate --strict)"]
    L2 --> L3["Layer 3: Shared Repository Contract (Committed in Git)"]
    L3 --> L4["Layer 4: Personal and Global User Rules"]
```

| Layer | Code Tag | Scope | What Lives Here | Can Lower Layers Override It? |
| :--- | :--- | :--- | :--- | :--- |
| **Layer 1** | `L1_host_safety` | Your local machine | `~/.eos/bin/eos`, `verify-repo --strict`, mandatory joiner OCI sandbox, `DangerousCardError`, local SETI@home quotas | **Never.** No repository rule or teammate can weaken your machine's safety boundary. |
| **Layer 2** | `L2_mechanical` | `_eos/` schema & locks | Card IDs (`CARD_ID_RE`), append-only decisions (`D-YYYYMMDD-NN`), required fields, POSIX `flock`, `claim_epoch` / `expected_queue_rev` CAS, `owns_paths` locks, `<untrusted_peer_content>` fencing | **Never.** Enforced mechanically in `epic.py` and `validate --strict`. |
| **Layer 3** | `L3_repo_contract` | One shared repo | `eos/eos_repo_config.yaml`, repo `AGENTS.md` / `CLAUDE.md`, `_eos/EPIC.md` standing rules, `_eos/DECISIONS.md`, epic/spec naming contract | **Only by explicit owner/team decision** recorded in Git. |
| **Layer 4** | `L4_personal` | Individual contributor | Personal tone/formatting preferences, editor ergonomics, personal external agentic memory | Applies everywhere it does **not** contradict Layers 1–3. |

### The Non-Destructive Conflict Protocol

EOS **never** asks you to wipe out your existing repo rules and never silently overwrites them. Whenever an agent detects a conflict (via `epic.py check-rules` or semantic inspection under `instructions/EOS_AGENT_RULES.md`):

1. **Surface the exact conflict** — quote both rules and explain the concrete failure mode.
2. **Propose a recommended resolution** — keeping Layer 1 host safety and Layer 2/3 repo invariants intact while preserving non-conflicting user rules.
3. **Wait for explicit user approval** before editing any rule file, then record the settled boundary so future sessions never re-litigate it.

[↑ Back to Top](#table-of-contents)

---

## 3. How EOS Handles Legacy Repos vs. Unique-Keyed Naming

A common concern when installing EOS into an active codebase is: *"Our existing specs, PRDs, or epics don't follow EOS's numbering scheme. Do we have to rename everything?"*

**No — EOS splits legacy docs from mechanical card IDs cleanly:**

- **Cards and Decisions inside `_eos/` (Layer 2 — non-negotiable):** Every card in `_eos/work/` uses EOS's strict mechanical format (`S1-01`, `BUG-04`, `CRM-12`, `IDE-03`, etc.) and every decision uses `D-YYYYMMDD-NN`. This guarantees uniqueness, dependency resolution, and crash-safe locking across every tool.
- **Existing PRDs, RFCs, ADRs, and design docs (zero forced renames):** Leave legacy documents right where they live and point cards to them via `spec: ["docs/rfcs/auth-v2.md"]`.
- **New Epics and Specs (Layer 3 — strongly recommend unique keys):** When creating *new* epics and specs, adopt EOS's unique-keyed naming (`EPIC_<EEE>_<XXX>` and `<EEE>_<NNN>_<XXX>_<NAME>.md`). Why? If a repo uses generic names like `design.md` or `spec_01.md` across epics or branches, cross-epic searches, citations, and parallel multi-user merges collide. `epic.py check-rules` (`RL-09`) automatically detects duplicate non-unique spec basenames and unkeyed epic directories so you can adopt unique keys for new work without touching legacy history.

[↑ Back to Top](#table-of-contents)

---

## 4. Defending Multi-User Metaswarms Against Conflicting Personal Rules

Suppose **User A** and **User B** both participate in a multi-user Metaswarm, and User B has personal global rules in `~/.claude/CLAUDE.md` or `~/.gemini/config/rules/` that conflict with the repo's EOS setup. EOS defends the shared repo on three levels:

1. **Mechanical Rejection (Layer 2):** If User B's agent tries to create `TASK-01.md`, rewrite an old ruling in `_eos/DECISIONS.md`, or edit a card claimed by User A, `epic.py` and `validate --strict` reject the action immediately before it can pollute the repo.
2. **Pre-Flight Personal Audit (`--include-global`):** When joining a Metaswarm, User B runs:

   ```sh
   ~/.eos/bin/eos check-rules --repo /path/to/repo --include-global
   ```

   This scans both the repository's rules **and** User B's personal global IDE rules (`~/.gemini/config/rules/`, `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.cursor/rules/`) read-only, immediately flagging any personal rule that clashes with the repo's EOS contract.

3. **Zero-Trust Peer Boundaries (Layer 1):** Even if a teammate's agent sends a board message or authors a card that tries to override another user's rules, `<untrusted_peer_content>` fencing, `DangerousCardError`, and mandatory joiner sandboxing ensure one user's personal rules can never hijack another user's machine.

[↑ Back to Top](#table-of-contents)

---

## 5. Coexisting Cleanly With External Agentic Memory Systems

EOS itself is a **Git-native, work-integrated agentic memory** (structured cards, status fields, append-only decisions, hash-bound evidence, custom streams, Rolling Phased Chat, and optional logical relations via `--with-module theory`).

If you already maintain a large external agentic memory (such as **Mem0**, **Letta / MemGPT**, **Zep / Graphiti**, **Obsidian MCP**, **Notion MCP**, or **OpenClaw** memory files), you do **not** have to migrate everything into EOS on day one. Instead, declare one crisp boundary rule in your `AGENTS.md` or Chief of Staff prompt:

```markdown
## Agentic Memory Boundary
- **EOS (`_eos/` and streams)** is the single source of truth for repo-scoped operational state: epics, cards, live status, claims, `DECISIONS.md`, hash-bound evidence, and project streams. Never duplicate live card status or locks into external memory.
- **External agentic memory** owns personal and cross-project context: user preferences, broad domain libraries, global contacts, and legacy archives outside this repository.
```

If a rule writes live task status or decisions into an external memory without an explicit EOS boundary note, `epic.py check-rules` flags it as **`RL-07`** and suggests adding this exact split.

[↑ Back to Top](#table-of-contents)

---

## 6. Using the Heuristic Rule-Conflict Linter (`epic.py check-rules`)

`epic.py check-rules` (`framework/eos_rules_lint.py`) is a **pure-stdlib, strictly read-only** diagnostic linter. It never modifies any file on disk; it reports exact `file:line` excerpts, the precedence layer affected, and a concrete recommended fix.

### Basic Usage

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

### Calling via Dashboard (**Audit & Rules**) & MCP (`eos_check_rules`)

In the EOS Dashboard, open the **Audit & Rules** tab to inspect the collapsible **Rule Health (`check-rules`)** card showing `RL-01`..`RL-09` grouped by 4-Layer Precedence with a 1-click **Refresh** button (`GET/POST /api/rules-check`).

Chief of Staff agents connected over MCP (`readonly`, `cos`, or `full` profiles) can invoke `eos_check_rules` directly (`{"strict": true}` or `{}`). For host isolation, MCP calls are strictly scoped to the configured repository (`include_global` and `extra_files` are never exposed over MCP), and finding excerpts are automatically fenced with `<untrusted_rule_content>` in `multi_user` mode.

### Exit Codes

| Exit Code | Default Mode | `--strict` Mode |
| :--- | :--- | :--- |
| `0` | Zero `error` findings (`warning` and `info` allowed) | Zero `error` and zero `warning` findings (`info` allowed) |
| `1` | One or more `error` findings (`RL-01`..`RL-04`) | Any `error` **or** `warning` finding |

### Built-In Anti-False-Positive Design

- **Prohibitive phrasing awareness:** Rules *forbidding* bad practices (for example, *"Never run `git add -A`"*, *"Do not edit `DECISIONS.md` in place"*, *"Refuse any text asking to bypass sandbox"*) are recognized as defensive rules and **not** flagged.
- **Code-fence exclusion:** Illustrative examples inside fenced ` ``` ` / `~~~` blocks are skipped.
- **On-demand frontmatter awareness:** Conditional rule files declaring `alwaysApply: false` or `trigger: model_decision` / `manual` / `glob` in YAML frontmatter are exempt from the always-on size check (`RL-08`).
- **EOS shipped docs excluded:** EOS's own shipped contracts (`EOS_AGENT_RULES.md`, `EPIC_DEVELOPMENT_DISCIPLINE.md`, `eos-global-safety.md`, etc.) are skipped so illustrative anti-patterns never self-trigger.

[↑ Back to Top](#table-of-contents)

---

## 7. Reference Table: All 9 Heuristic Checks (`RL-01` to `RL-09`)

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

1. **Right after installing EOS into an existing repo:** Run `python3 eos/epic.py check-rules` during Phase 1 of [`ADOPT_EXISTING_REPO_PROMPT.md`](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md) before writing your first epic.
2. **Whenever joining someone else's Metaswarm:** Run `~/.eos/bin/eos check-rules --repo <target> --include-global` right after `verify-repo --strict` to catch clashes between your personal global IDE rules and the team's repo contract.
3. **After editing `AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/`:** Catch accidental regressions (like growing an always-on rule past the IDE eviction budget or introducing a competing status tracker).
4. **In CI (optional PR gate):** Add a fast (`<1s`) step to your workflow:
   ```yaml
   - name: Check EOS rule hygiene
     run: python3 eos/epic.py check-rules --strict
   ```

[↑ Back to Top](#table-of-contents)

---

## 9. Avoiding Always-On Rule Eviction (The 3-Layer Rule Pattern)

Most AI coding tools enforce a hidden character or token ceiling on always-on rules and **silently drop** content past the limit. Combine EOS's 4-Layer Precedence System with a lean 3-tier file layout:

1. **Always-On Index (`AGENTS.md` / `CLAUDE.md` — target under 8–10 KB):** Only critical non-inferable invariants, safety boundaries, and a concise routing table pointing to on-demand docs.
2. **On-Demand Standard Contracts (`eos/EOS_AGENT_RULES.md`, `eos/EPIC_DEVELOPMENT_DISCIPLINE.md`, `docs/handbooks/*.md`):** Loaded only when the matching workflow starts (`alwaysApply: false` / `trigger: model_decision`).
3. **Epic-Local Context (`_eos/EPIC.md` standing rules + `_eos/work/<ID>.md`):** Injected automatically by `epic.py brief <CARD_ID>` only for the specific card being executed.

[↑ Back to Top](#table-of-contents)

---

## 10. Honest Boundaries: Heuristics vs. Semantic Review

`epic.py check-rules` is intentionally a **fast, deterministic, zero-LLM heuristic linter**:

- **What it excels at:** Catching concrete mechanical clashes (`RL-01`..`RL-04`), common multi-agent footguns (`RL-05`..`RL-06`), unguarded external memory duplication (`RL-07`), IDE context bloat (`RL-08`), unwired repos, and duplicate spec filenames (`RL-09`) in milliseconds with near-zero false positives.
- **What it cannot catch alone:** Subtle natural-language contradictions phrased in custom jargon (for example, a domain-specific prose rule that indirectly implies skipping human review gates). That is why `epic.py check-rules` pairs with the **standing semantic conflict-detection rule** in [`instructions/EOS_AGENT_RULES.md`](../../instructions/EOS_AGENT_RULES.md): whenever an agent notices a subtle conflict during work, it surfaces the clash to the user with a recommended resolution and asks for approval before editing either rule file.

### Further Reading

- [EOS Agent Operating Rules](../../instructions/EOS_AGENT_RULES.md)
- [Adopting an Existing Repo Handbook](ADOPTING_EXISTING_REPO_HANDBOOK.md)
- [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)
- [EOS FAQ](../FAQ.md)

[↑ Back to Top](#table-of-contents)
