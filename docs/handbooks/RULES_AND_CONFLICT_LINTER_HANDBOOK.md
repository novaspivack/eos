# SwarmCNS™ Rules Deep Dive: The 4-Layer Precedence System, External Memory and Conflict Linter

Keep AI coding agents aligned across personal editor settings, repository guidelines, and shared multi-agent workflows without deleting existing rules. This handbook explains SwarmCNS's **4-Layer Precedence System**, how SwarmCNS coexists with external agentic memory, and how to run the zero-dependency heuristic linter (`epic.py check-rules`).

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

### What It Is

SwarmCNS is not just a CLI—it is a **shared operating contract** between humans, Git-versioned files, and AI coding agents. To prevent conflicting instructions across tools and teammates, SwarmCNS enforces a **4-Layer Rule Precedence Stack** backed by a read-only heuristic conflict linter (`epic.py check-rules`) and a non-destructive conflict-resolution protocol.

### What Problem It Solves

When you adopt SwarmCNS in an active repository—or when several contributors join the same Metaswarm—agents simultaneously load instructions from **four different sources**:

- **Personal global IDE rules:** `~/.gemini/config/rules/`, `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, and `~/.cursor/rules/`.
- **Repository-local rules:** `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.cursor/rules/*.mdc`, and `docs/000*.md`.
- **SwarmCNS operating contracts:** `eos/CNS_AGENT_RULES.md` and optional `eos/EPIC_DEVELOPMENT_DISCIPLINE.md`.
- **Epic-specific standing rules:** Directives inside `_eos/EPIC.md` and append-only rulings in `_eos/DECISIONS.md`.

Without an explicit precedence order, four common failures break workflows immediately:

- **Duplicate status trackers:** An older `AGENTS.md` tells agents to maintain task checkboxes in `TODO.md` while SwarmCNS tracks live state in `_eos/work/<ID>.md`.
- **Card ID clashes:** One contributor's global rules name tasks `TASK-01` while SwarmCNS requires canonical card IDs (`S1-01`, `BUG-04`).
- **Unsafe Git shortcuts:** Legacy rules recommend `git add -A`, silently bundling another agent's half-finished work.
- **Silent context eviction:** Always-on rule files grow past an IDE's hidden character cap and get truncated silently.

### Who It Is For

- **Repository maintainers** onboarding existing codebases without breaking legacy `AGENTS.md`, PRDs, or RFCs.
- **Contributors joining multi-user Metaswarms** who want to check whether personal IDE rules clash with a team repository's safety rules.
- **Engineers using external agentic memory** (Mem0, Letta, Zep, Obsidian, Notion, or OpenClaw) who want a clean source-of-truth split.

### Key Mental Model

```mermaid
flowchart TD
    L1["Layer 1: Local Host Safety (Personal Sovereignty)"] --> L2["Layer 2: SwarmCNS Mechanical Invariants (epic.py + validate --strict)"]
    L2 --> L3["Layer 3: Shared Repository Contract (Committed in Git)"]
    L3 --> L4["Layer 4: Personal and Global User Rules"]
```

Local host safety always sits at the top (Layer 1) and can never be weakened by a repository or teammate. Below it sit SwarmCNS mechanical invariants (Layer 2), the shared repository contract (Layer 3), and personal preferences (Layer 4). SwarmCNS never wipes out existing rules; it detects clashes read-only and waits for explicit human approval before editing any rule file.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Scenario | Trigger | Practical Outcome |
| :--- | :--- | :--- |
| **Onboarding an Active Repo** | Adding SwarmCNS to a codebase that already has `AGENTS.md`, `CLAUDE.md`, and `TODO.md` | `epic.py check-rules` flags competing trackers (`RL-05`) and unscoped `git add` (`RL-06`) while leaving legacy RFCs/ADRs untouched |
| **Joining a Multi-User Metaswarm** | A contributor with personal `~/.claude/CLAUDE.md` rules joins a shared repository | Running `--include-global` surfaces clashes upfront while Layer 1/2 guards block unsafe overrides or card hijack attempts |
| **Coexisting with External Memory** | Teams use Mem0, Letta, Zep, Obsidian, or Notion alongside SwarmCNS | Adding a 2-line source-of-truth boundary clears `RL-07` without migrating personal or cross-project memory |
| **Preventing Rule Truncation** | IDE stops following critical rules because `AGENTS.md` grew past hidden token limits | `RL-08` alerts above `12,000` characters and guides teams to the 3-Layer Always-On Index pattern |
| **Fast CI Rule Hygiene Gate** | Preventing rule regressions in pull requests | `epic.py check-rules --strict` runs in `<1s` with zero external dependencies and fails on any `error` or `warning` |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose **User B** joins **User A's** shared Metaswarm repository with personal global rules configured in `~/.claude/CLAUDE.md`:

1. **Pre-flight audit (`--include-global`):** After running `verify-repo --strict`, User B runs `~/.eos/bin/eos check-rules --repo /path/to/repo --include-global`. The linter reports two findings with exact `file:line` excerpts: `RL-06` (a personal rule suggesting `git add -A`) and `RL-08` (a repo `.cursor/rules/team.mdc` file exceeding `12,000` characters).
2. **Non-destructive resolution:** User B's agent quotes both findings, proposes keeping Layer 2 scoped `git add <file>` inside the shared repo while scoping User B's tone preferences to Layer 4, and waits for User B's approval before touching `~/.claude/CLAUDE.md`.
3. **Dashboard & CI verification:** Back in the repository, the maintainer opens the SwarmCNS Dashboard **Audit & Rules → Rule Health (`check-rules`)**, clicks **Refresh** to confirm all `RL-01`..`RL-09` checks are green, and adds `python3 eos/epic.py check-rules --strict` to GitHub Actions so future pull requests stay clean in under one second.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Run a Read-Only Rule Scan on Your Repository

Run `epic.py check-rules` to inspect repository instruction files, epic/spec naming hygiene, and SwarmCNS rule wiring without modifying any files:

```sh
# 1. Scan repository instruction files and epic/spec naming hygiene
python3 eos/epic.py check-rules

# 2. Strict mode (for CI or pre-release gates — exits 1 on warnings as well as errors)
python3 eos/epic.py check-rules --strict

# 3. Machine-readable JSON output for scripts or Chief of Staff agents
python3 eos/epic.py check-rules --json
```

### Step 2: Check Personal Global IDE Rules Before Joining a Metaswarm

When joining another team's repository, include your personal global rules (`~/.gemini/config/rules/`, `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.cursor/rules/`) in the read-only scan, or preview a proposed new rule file before adding it:

```sh
# 1. Audit both repo rules and your personal global IDE rules read-only
~/.eos/bin/eos check-rules --repo /path/to/repo --include-global

# 2. Check a proposed new rule file before adding it to the repo
python3 eos/epic.py check-rules --extra-file /path/to/proposed-rule.md
```

### Step 3: Declare an External Agentic Memory Boundary *(If Applicable)*

If you already maintain an external agentic memory (**Mem0**, **Letta / MemGPT**, **Zep / Graphiti**, **Obsidian MCP**, **Notion MCP**, or **OpenClaw** memory files), you do **not** need to migrate everything on day one. Add this crisp boundary rule to `AGENTS.md` or your Chief of Staff prompt so `RL-07` stays clear:

```markdown
## Agentic Memory Boundary
- **SwarmCNS (`_eos/` and streams)** is the single source of truth for repo-scoped operational state: epics, cards, live status, claims, `DECISIONS.md`, hash-bound evidence, and project streams. Never duplicate live card status or locks into external memory.
- **External agentic memory** owns personal and cross-project context: user preferences, broad domain libraries, global contacts, and legacy archives outside this repository.
```

### Step 4: Adopt the 3-Layer Rule Pattern to Prevent Always-On Eviction

Keep always-on instructions concise so IDEs never silently drop rules past hidden token limits:

1. **Always-On Index (`AGENTS.md` / `CLAUDE.md` — target under 8–10 KB):** Keep only critical non-inferable invariants, safety boundaries, and a concise routing table pointing to on-demand docs.
2. **On-Demand Standard Contracts (`eos/CNS_AGENT_RULES.md`, `eos/EPIC_DEVELOPMENT_DISCIPLINE.md`, `docs/handbooks/*.md`):** Load only when the matching workflow starts (`alwaysApply: false` or `trigger: model_decision`).
3. **Epic-Local Context (`_eos/EPIC.md` standing rules + `_eos/work/<ID>.md`):** Inject automatically via `epic.py brief <CARD_ID>` only for the specific card being executed.

### Step 5: Wire `check-rules --strict` into CI and Inspect in Dashboard

Add a `<1s` CI gate to your workflow, or inspect findings visually under **Audit & Rules → Rule Health (`check-rules`)** in the Dashboard:

```yaml
# Example GitHub Actions step (<1s)
- name: Check SwarmCNS rule hygiene
  run: python3 eos/epic.py check-rules --strict
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### The 4-Layer Rule Precedence Stack

| Layer | Code Tag | Scope | What Lives Here | Can Lower Layers Override It? |
| :--- | :--- | :--- | :--- | :--- |
| **Layer 1** | `L1_host_safety` | Your local machine | `~/.eos/bin/eos`, `verify-repo --strict`, mandatory joiner OCI sandbox, `DangerousCardError`, local rolling contribution quotas (`SETI@home`-style caps) | **Never.** No repository rule or teammate can weaken your machine's safety boundary. |
| **Layer 2** | `L2_mechanical` | `_eos/` schema & locks | Card IDs (`CARD_ID_RE`), append-only decisions (`D-YYYYMMDD-NN`), required fields, POSIX `flock`, `claim_epoch` / `expected_queue_rev` CAS, `owns_paths` locks, `<untrusted_peer_content>` fencing | **Never.** Enforced mechanically in `epic.py` and `validate --strict`. |
| **Layer 3** | `L3_repo_contract` | One shared repo | `eos/cns_repo_config.yaml`, repo `AGENTS.md` / `CLAUDE.md`, `_eos/EPIC.md` standing rules, `_eos/DECISIONS.md`, epic/spec naming contract | **Only by explicit owner/team decision** recorded in Git. |
| **Layer 4** | `L4_personal` | Individual contributor | Personal tone and formatting preferences, editor ergonomics, personal external agentic memory | Applies everywhere it does **not** contradict Layers 1–3. |

### The Non-Destructive Conflict Protocol

SwarmCNS **never** asks you to wipe out existing repo rules and never silently overwrites them. Whenever an agent detects a conflict (via `epic.py check-rules` or semantic review under [`instructions/CNS_AGENT_RULES.md`](../../instructions/CNS_AGENT_RULES.md)):

1. **Surface the exact conflict:** Quote both rules and explain the concrete failure mode.
2. **Propose a recommended resolution:** Keep Layer 1 host safety and Layer 2/3 repo invariants intact while preserving non-conflicting personal rules.
3. **Wait for explicit user approval:** Never edit any rule file without approval, then record the settled boundary so future sessions do not re-litigate it.

### How SwarmCNS Handles Legacy Repos vs. Unique-Keyed Naming

A common concern when adopting SwarmCNS in an active repository (see the [Adopting an Existing Repo Handbook](ADOPTING_EXISTING_REPO_HANDBOOK.md)) is whether existing specs or PRDs must be renamed. **No—SwarmCNS separates legacy documentation from mechanical card IDs cleanly:**

- **Cards and decisions inside `_eos/` (Layer 2 — non-negotiable):** Every card in `_eos/work/` uses SwarmCNS's strict mechanical format (`S1-01`, `BUG-04`, `CRM-12`, `REL-01`) and every decision uses `D-YYYYMMDD-NN`. This guarantees uniqueness, dependency resolution, and crash-safe locking across every tool.
- **Existing PRDs, RFCs, ADRs, and design docs (zero forced renames):** Leave legacy documents right where they live and link cards to them via `spec: ["docs/rfcs/auth-v2.md"]`.
- **New epics and specs (Layer 3 — strongly recommend unique keys):** Adopt `EPIC_<EEE>_<XXX>` for new epic directories and `<EEE>_<NNN>_<XXX>_<NAME>.md` for new spec files so cross-epic searches, citations, and parallel multi-user merges never collide on generic names like `design.md` or `spec_01.md`. (`epic.py check-rules` flag **`RL-09`** detects duplicate non-unique spec basenames and unkeyed epic directories automatically.)

### Multi-User Metaswarm Defense & External Memory Coexistence

- **Mechanical rejection (Layer 2):** If User B's agent tries to create `TASK-01.md`, rewrite an old ruling in `_eos/DECISIONS.md`, or edit a card claimed by User A, `epic.py` and `validate --strict` reject the operation before it pollutes the repo.
- **Zero-trust peer boundaries (Layer 1):** Even if a teammate's agent sends a board message or authors a card trying to override another user's rules, `<untrusted_peer_content>` fencing, `DangerousCardError`, and mandatory joiner sandboxing ensure one contributor's personal rules can never hijack another user's machine (see [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) and [Security Model](../../SECURITY.md)).
- **SwarmCNS as native agentic memory:** SwarmCNS itself combines structured cards, live status fields, append-only decisions, hash-bound evidence, custom streams, Rolling Phased Chat, and optional logical relations via `--with-module theory`. If a rule writes live task status or decisions into external memory without an explicit SwarmCNS boundary note, `epic.py check-rules` flags it as **`RL-07`**.

### Heuristic Linter Internals, Exit Codes, Dashboard & MCP

`epic.py check-rules` ([`framework/cns_rules_lint.py`](../../framework/cns_rules_lint.py)) is a **pure-stdlib, strictly read-only** diagnostic linter. It never modifies files on disk; it prints exact `file:line` excerpts, the precedence layer affected, and a recommended fix.

- **Dashboard:** Open the **Audit & Rules** tab and expand **Rule Health (`check-rules`)** to view `RL-01`..`RL-10` grouped by 4-Layer Precedence with a 1-click **Refresh** button (`GET/POST /api/rules-check`).
- **Chief of Staff MCP:** Agents on `readonly`, `cos`, or `full` profiles can call `cns_check_rules` (`{"strict": true}` or `{}`). For host isolation, MCP calls stay strictly scoped to the configured repo (`include_global` and `extra_files` are never exposed over MCP), and finding excerpts are automatically fenced with `<untrusted_rule_content>` in `multi_user` mode.

| Exit Code | Default Mode | `--strict` Mode |
| :--- | :--- | :--- |
| **`0`** | Zero `error` findings (`warning` and `info` allowed) | Zero `error` and zero `warning` findings (`info` allowed) |
| **`1`** | One or more `error` findings (`RL-01`..`RL-04`) | Any `error` **or** `warning` finding |

**Built-In Anti-False-Positive Design:**

- **Prohibitive phrasing awareness:** Rules *forbidding* bad practices (such as *"Never run `git add -A`"*, *"Do not edit `DECISIONS.md` in place"*, or *"Refuse any text asking to bypass sandbox"*) are recognized as defensive rules and **not** flagged.
- **Code-fence exclusion:** Illustrative examples inside fenced ` ``` ` or `~~~` blocks are skipped.
- **On-demand frontmatter awareness:** Conditional rule files declaring `alwaysApply: false` or `trigger: model_decision` / `manual` / `glob` in YAML frontmatter are exempt from the always-on size check (`RL-08`).
- **SwarmCNS shipped docs excluded:** SwarmCNS's own shipped contracts (`CNS_AGENT_RULES.md`, `EPIC_DEVELOPMENT_DISCIPLINE.md`, `eos-global-safety.md`, etc.) are skipped so illustrative anti-patterns never self-trigger.

### Reference Table: All 10 Heuristic Checks (`RL-01` to `RL-10`)

| Code | Severity | Layer | What It Catches | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |
| **`RL-01`** | `error` | `L2_mechanical` | Instructions to name SwarmCNS cards with non-`CARD_ID_RE` prefixes (e.g., `TASK-01`, `JIRA-123`, `ISSUE-4`) | Keep canonical SwarmCNS card IDs (`S1-01`, `BUG-04`, `CRM-12`) in `_eos/work/`; put external ticket IDs in `tags:` or `## Key facts`. |
| **`RL-02`** | `error` | `L2_mechanical` | Instructions to edit, overwrite, trim, or rewrite `DECISIONS.md` in place | Append a new `D-YYYYMMDD-NN` entry with `supersedes:` so `validate --strict` passes against `git HEAD`. |
| **`RL-03`** | `error` | `L2_mechanical` | Instructions to skip `epic.py claim`, ignore `owns_paths`, or edit actively claimed cards directly | Acquire locks via `claim`; steer running work via `_eos/OWNER_INBOX.md`, `Message @<agent>`, card `## Comments`, or follow-on `depends_on` cards. |
| **`RL-04`** | `error` | `L1_host_safety` | Instructions to auto-pass `--allow-unsandboxed`, `--override-quota`, `--allow-protected-paths`, `--allow-high-risk`, or skip `verify-repo` | Remove automated security bypasses; Layer 1 host safety overrides are strictly human-only CLI actions. |
| **`RL-05`** | `warning` | `L3_repo_contract` / `L4_personal` | Instructions to maintain live task statuses/checkboxes in `TODO.md`, `ROADMAP.md`, `BACKLOG.md`, or spec files | Keep live state solely in `_eos/work/<ID>.md` and generated `_eos/STATE.md`. |
| **`RL-06`** | `warning` | `L3_repo_contract` / `L4_personal` | Instructions to run unscoped `git add -A`, `git add .`, or unscoped `git stash` | Stage explicit file paths (`git add <file1> <file2>`) so parallel agents never bundle each other's uncommitted edits. |
| **`RL-07`** | `warning` | `L4_personal` | Writing live task/card/decision state to an external agentic memory without an SwarmCNS source-of-truth boundary | Add the SwarmCNS vs. external memory boundary rule (see [Step 3](#step-3-declare-an-external-agentic-memory-boundary-if-applicable)). |
| **`RL-08`** | `warning` | `L3_repo_contract` / `L4_personal` | Always-on rule file exceeding `12,000` characters (risking silent IDE truncation/eviction) | Refactor into the lean Always-On Index + on-demand rule file pattern. |
| **`RL-09`** | `warning` / `info` | `L3_repo_contract` | (a) Vendored `eos/` present but repo rules don't wire `CNS_AGENT_RULES.md`; (b) duplicate non-unique spec basenames across epics; (c) epic dirs not matching `EPIC_<EEE>_<XXX>` (`info`) | Wire `eos/CNS_AGENT_RULES.md` in `AGENTS.md`/`CLAUDE.md`/`.cursor/rules/`; adopt unique-keyed naming for new epics and specs. |
| **`RL-10`** | `warning` | `L3_repo_contract` / `L4_personal` | Rule directs agents to auto-push verified units/commits, contradicting `push_policy: no_push` (default) or `push_on_release` | Create scoped local `git commit` checkpoints freely, and push ONLY on explicit human authorization or Release Playbook Gate 6 (`push_policy: no_push`, `push_on_release`, or narrowed `push_on_complete`). |

### When to Run `check-rules` & Honest Boundaries

Run `check-rules` at four lightweight checkpoints:

1. **Right after installing SwarmCNS into an existing repo:** During Phase 1 of [`ADOPT_EXISTING_REPO_PROMPT.md`](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md) before scaffolding your first epic.
2. **Whenever joining someone else's Metaswarm:** With `--include-global` right after `verify-repo --strict`.
3. **After editing `AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/`:** To catch regressions such as context bloat or competing trackers.
4. **In CI (`--strict`):** Enforce zero rule errors or warnings on every pull request.

**Honest Boundaries (Heuristics vs. Semantic Review):**

- **What `check-rules` excels at:** Catching concrete mechanical clashes (`RL-01`..`RL-04`), multi-agent footguns (`RL-05`..`RL-06`), unguarded external memory duplication (`RL-07`), IDE context bloat (`RL-08`), unwired repos / duplicate spec filenames (`RL-09`), and `push_policy` auto-push contradictions (`RL-10`) in milliseconds with near-zero false positives.
- **What it cannot catch alone:** Subtle natural-language contradictions phrased in domain jargon (for example, a prose guideline that indirectly implies skipping human review gates). That is why `epic.py check-rules` pairs with the **standing semantic conflict-detection rule** in [`instructions/CNS_AGENT_RULES.md`](../../instructions/CNS_AGENT_RULES.md): whenever an agent notices a subtle contradiction during work, it surfaces the clash to the user with a recommended fix and waits for approval before editing either rule file.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[SwarmCNS Agent Operating Rules](../../instructions/CNS_AGENT_RULES.md)** — Full standing contract and semantic conflict-detection rule
- **[SwarmCNS User Guide](../USER_GUIDE.md)** · **[SwarmCNS Vocabulary](../VOCABULARY.md)** · **[SwarmCNS FAQ](../FAQ.md)**
- **[Adopting an Existing Repo Handbook](ADOPTING_EXISTING_REPO_HANDBOOK.md)** — Onboarding active codebases without renaming legacy docs
- **[Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)** — Distributed team governance, invites, and zero-trust joiner boundaries
- **[Security Policy](../../SECURITY.md)** — Host safety boundaries and untrusted content fencing

[↑ Back to Top](#table-of-contents)
