# EOS Research and Theory Handbook

This handbook explains how to use EOS and the optional `theory` module for scientific research, mathematics, formal proofs, simulations, and long-horizon theory programmes. It is written for principal investigators, computational scientists, and multi-agent research teams tracking hypotheses, derivations, refutations, and evidence hashes in Git.

## Table of Contents

1. [Core Principle: Workflow Receipts Are Not Scientific Truth](#1-core-principle-workflow-receipts-are-not-scientific-truth)
2. [Installing and Enabling the Optional Theory Module](#2-installing-and-enabling-the-optional-theory-module)
3. [Where Every Research Item Lives](#3-where-every-research-item-lives)
4. [The Five Typed Reasoning Relations and Derived States](#4-the-five-typed-reasoning-relations-and-derived-states)
5. [SHA-256 Evidence Binding for Proofs, Simulations, and Lean 4 Artifacts](#5-sha-256-evidence-binding-for-proofs-simulations-and-lean-4-artifacts)
6. [Querying Supersession Heads, Reasoning Chains, and Contested Premises](#6-querying-supersession-heads-reasoning-chains-and-contested-premises)
7. [Using the Knowledge Graph and Theory Module View](#7-using-the-knowledge-graph-and-theory-module-view)
8. [Coordinating Multi-Agent Research Epics Safely](#8-coordinating-multi-agent-research-epics-safely)
9. [Copy-Paste Templates and Stream Configuration](#9-copy-paste-templates-and-stream-configuration)
10. [Honest Operational Boundaries](#10-honest-operational-boundaries)
11. [Related Documentation](#11-related-documentation)

---

## 1. Core Principle: Workflow Receipts Are Not Scientific Truth

Research programmes fail in ways that regular software projects do not. A promising hypothesis turns out to rest on an edge case, a counterexample refutes an earlier lemma three weeks later, or an AI agent confuses *"I finished running the notebook"* (`status: done`) with *"the theorem is true."*

With the opt-in **`theory` module**, EOS stores hypotheses, open questions, notes, derivations, proofs, refutations, and findings in plain Git-tracked files — zero databases and zero vendor lock-in. It validates five typed reasoning relations across epics, binds argument sections by SHA-256 hash, and surfaces review signals in both the CLI and Dashboard.

> **New to EOS?** Start with the [Quick Start](../../QUICKSTART.md), [Vocabulary](../VOCABULARY.md), and [User Guide](../USER_GUIDE.md). For general non-code knowledge bases, see the [Knowledge Base and Non-Code Handbook](KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md).

Before creating a single hypothesis or claim, internalize the non-negotiable boundary enforced across [`modules/theory/THEORY_RULES.md`](../../modules/theory/THEORY_RULES.md) and [`framework/audit_state.py`](../../framework/audit_state.py):

- **A card's `status: done` means the work item finished** — not that a conjecture was proved.
- **A card's `status: dropped` means the task was abandoned** — not that the claim was refuted.
- **Scientific verdicts (`established`, `conditional`, `open`, `refuted`, `superseded`) live only in `_eos/audit/claims.yaml`**, bound by SHA-256 hash to the exact Markdown section carrying the argument.
- **Derived relation states (`refuted`, `superseded`, `contested`, `undermined`, `stale_premise`, `live`) are review signals**, never automated proofs or refutations. When an upstream premise changes or falls, EOS flags downstream items for explicit inspection.

[↑ Back to Top](#table-of-contents)

---

## 2. Installing and Enabling the Optional Theory Module

The `theory` module is **opt-in and off by default** ([Optional Modules Overview](../../modules/README.md)). Do **not** install it in code-only repositories — without `modules: [theory]` in `eos/eos_repo_config.yaml`, core EOS never imports it and behaves identically to a standard engineering install.

```sh
# 1. Fresh EOS install with the theory module enabled
python3 scripts/install.py --destination /path/to/research-repo --with-module theory

# 2. Add theory to an existing EOS repository
python3 scripts/install.py --destination /path/to/research-repo --upgrade --with-module theory

# 3. Refresh an existing installation later (updates installed modules without adding new ones)
python3 scripts/install.py --destination /path/to/research-repo --upgrade
```

### What `--with-module theory` Installs

1. **Module files:** Copies `modules/theory/` (`THEORY_RULES.md`, `relations.py`, `hooks.py`) into `<repo>/eos/modules/theory/`.
2. **Config registration:** Adds `theory` to the `modules:` list in `<repo>/eos/eos_repo_config.yaml` without altering your other settings.
3. **Rule pointer:** Prints the one-line pointer to add to `AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/eos.mdc` (and appends it to `AGENTS.eos.example.md` on fresh installs without overwriting `AGENTS.md`):

> Theory and reasoning work (hypotheses, open questions, notes, proofs, refutations, supersession and support/refutation chains) follows `eos/modules/theory/THEORY_RULES.md` (EOS optional module `theory`).

> [!IMPORTANT]
> **Off means off.** Removing `theory` from `modules:` in `eos/eos_repo_config.yaml` stops importing `modules/theory/hooks.py` immediately and rejects relation keys (`supersedes`, `supports`, `derives_from`, `refutes`, `contradicts`) on cards as unknown front-matter keys. Conversely, listing `theory` without `eos/modules/theory/hooks.py` installed raises an `EosConfigError` prompting you to re-run the installer with `theory` enabled.

[↑ Back to Top](#table-of-contents)

---

## 3. Where Every Research Item Lives

Giving every research artifact one canonical home prevents derivations, open questions, and negative results from scattering across notebooks and chat threads. Each artifact maps cleanly to an EOS stage, card, claim, or decision inside an epic (`EPIC_<EEE>_<XXX>`), as defined in [`modules/theory/THEORY_RULES.md`](../../modules/theory/THEORY_RULES.md).

| Research Item | Canonical Home | Stage & Tags | Primary Tooling |
| :--- | :--- | :--- | :--- |
| **Round of work** *(experiment, derivation, calculation, search)* | Work card in `EPIC/_eos/work/`; `spec:` points to round plan or pre-registration | `S1`–`S7`; topic tags | `epic.py new` with `--stage S3 --spec ...` |
| **Untested hypothesis or idea** | Standing card with `status: deferred` and revisit trigger under `## Remaining` | `IDE` (or `D`); `hypothesis` or `idea` + topic tags | `epic.py new` with `--stage IDE --status deferred` |
| **Open question inside a task** | Numbered `Q1`, `Q2`, ... in the card's `## Open questions` section | — | Edit card; keep line and record answer + source |
| **Open question needing a human ruling** | Same `## Open questions` section + card set to `blocked` | — | `epic.py status` (`blocked` awaiting owner) |
| **Note** *(literature digest, sketch, reading note)* | Standing card; long prose in a round folder or `knowledge/` file linked by card | `NOT`; `note` + topic tags | `epic.py new` with `--stage NOT --tags note` |
| **Derivation or proof** | Markdown section in an evidence file (e.g., `evidence/round1.md`), bound by a claim | `S1`–`S7`; `proof` or `derivation` | Section SHA-256 + `_eos/audit/claims.yaml` |
| **Refutation or counterexample** | Bound section + claim with verdict `established` (or `conditional`) + `refutes` link | `refutation` | `relations.py relate <CARD> refutes <TARGET>` |
| **New version of a result, card, or decision** | A **new** item carrying `supersedes` pointing to the old item (never overwrite in place) | — | `relations.py relate <NEW> supersedes <OLD>` |
| **Decision** *(accepted assumption, ruling, method choice)* | `EPIC/_eos/DECISIONS.md` (`D-YYYYMMDD-NN`, append-only) | — | Append entry + cite via `--decisions` |
| **Finding** *(result, dead end, lead, prediction, method, datum)* | Claim in `EPIC/_eos/audit/claims.yaml` bound to exact source section | — | `audit_state.py validate` |
| **Separate major line of research** | New epic linked in `EOS_HOME.md`; cross-linked via `--related EPIC_ID/<card>` | — | `epic.py init` |

### Lifecycle of a Hypothesis

1. **Record it:** Create `IDE-H1` (`stage: IDE`, `status: deferred`, `tags: [hypothesis, ...]`) and write a concrete revisit trigger under `## Remaining`.
2. **Test it:** Within the same epic, open a work card (`S2-T1`) with `--related IDE-H1` and leave `IDE-H1` open (`moved` is refused inside one epic). When promoting from a repo-wide ideas backlog epic into an active epic, create the active test card first and then move `IDE-H1`:

```sh
# Promote a hypothesis card from a backlog epic into an active research epic
python3 eos/epic.py status IDE-H1 moved --epic specs/deferred/EPIC_099_IDE --moved-to EPIC_001_THY/S2-T1 --note "Promoted to active test"
```

3. **Settle it:** Add a claim in `_eos/audit/claims.yaml` owned by the test card. If confirmed, set `verdict: established` (or `conditional`); if disproved, record the disproof claim (`verdict: established` or `conditional`) with a `refutes` link to the hypothesis card or claim (whose verdict becomes `refuted`).
4. **Close the card:** Mark `done` once settled (recording the claim ID in `## Remaining` or `## History`). Use `dropped` only if abandoned without a verdict — **never delete a hypothesis card, because refutations are valuable research results.**

### Recommended Theory Card Sections

Alongside standard EOS sections (`## Scope`, `## Acceptance`, `## Key facts`, `## History`, `## Remaining`), theory cards may include:

- **`## Hypotheses retained`:** Explicit assumptions the result relies on so later readers do not reuse it outside those conditions.
- **`## Open questions`:** Numbered `Q1`, `Q2`, ...; answered questions remain inline with their resolution and source.
- **`## Result`:** One concise summary paragraph naming the resulting claim IDs.

[↑ Back to Top](#table-of-contents)

---

## 4. The Five Typed Reasoning Relations and Derived States

The `theory` module defines five validated relations in [`modules/theory/relations.py`](../../modules/theory/relations.py), stored as plain YAML lists in card front matter or claim entries in `_eos/audit/claims.yaml` (decisions continue using `supersedes`). EOS rebuilds the reasoning graph directly from your Git-tracked files on every call with zero external graph database.

### The 5 Relations (`A rel B`)

| Relation | Meaning (`A rel B`) | Validation Rules (Hard Errors if Violated) | Effect on Verdicts |
| :--- | :--- | :--- | :--- |
| `supersedes` | `A` is the newer version of `B` | Same kind on both sides (`card`↔`card`, `claim`↔`claim`, `decision`↔`decision`); no cycles; **one live head per chain** (a fork where two items supersede `B` is an error). New versions do **not** inherit old links — restate links that still hold on `A`. | `A` keeps its own verdict (`established`, `conditional`, or `open`); `B` gets `verdict: superseded` (a `refuted` target stays `refuted`). |
| `supports` | `A` is evidence or an argument for `B` | No circular `supports` / `derives_from` cycles; `A` cannot both support and refute/contradict `B`. | Neither verdict changes directly. If `A` is refuted later, `B` is flagged `undermined`. |
| `derives_from` | `A` was derived from premise `B` | Same cycle and conflict rules as `supports`. | `A` is at most as strong as its premises: `conditional` while any `derives_from` premise is `open` or `conditional`. |
| `refutes` | `A` is a counterexample or disproof of `B` | `A` cannot also support `B`. | `A` carries `established` (or `conditional`); `B` gets `verdict: refuted`. **Never mark `A` as `refuted`** (tools ignore refuters whose own verdict is `refuted`). |
| `contradicts` | `A` and `B` cannot both hold | Symmetric (write once); `A` cannot also support `B`. | Both keep their own verdicts and show `contested` until one is refuted or superseded. |

### Reference Syntax

References use the form `[EPIC_ID/][card:|claim:|decision:]ID`:

- **Default kind:** Without a kind prefix, a reference targets the **same kind** as the item holding the field (except `D-YYYYMMDD-NN`, which always resolves as `decision`).
- **Default epic:** Without an epic prefix, a reference targets an item in the **same epic**.
- **Card field examples:** `supersedes: [S2-V1]`, `derives_from: [claim:LEMMA-2]`, `refutes: [EPIC_002_ALT/claim:H7]`.
- **Claim field examples:** `supersedes: [B-OLD]`, `derives_from: [card:S2-L1]`.

### Dead-End and Negative-Result Naming Rule

Because CLI lookups and briefs print the claim title beside its verdict, align each claim title with what it asserts:

- **Title states the killed idea** (*"X follows from Y"*): Set verdict to **`refuted`** and point to the disproof with a `refutes` link via `relations.py relate` on the work card or on a separate disproof claim.
- **Title states the negative result** (*"X does not follow from Y"*): Set verdict to **`established`** (or `conditional`) with a `refutes` link pointing to the killed hypothesis item if one exists.

### Derived Review States (Computed, Never Stored)

`relations.py` computes a derived state for every node in strict precedence order:

1. **`refuted`:** Claim verdict is `refuted`, or at least one counted item holds a `refutes` link to it (a refuter whose own verdict is `refuted` is ignored).
2. **`superseded`:** A newer version points to it via `supersedes`; `latest` resolves the chain head.
3. **`contested`:** Neither refuted nor superseded, and linked via `contradicts` to an item that is also neither refuted nor superseded.
4. **`undermined`:** An upstream premise (`supports` or `derives_from`) is `refuted`.
5. **`stale_premise`:** An upstream premise has a newer version (`superseded`).
6. **`live`:** None of the above apply.

> [!NOTE]
> `epic.py validate` and `checkpoint` surface both **hard errors** (dangling/malformed refs, self-links, cross-kind `supersedes`, supersession forks/cycles, circular support/derivation, simultaneous support + refute/contradict) and **coherence warnings** (an `established` claim deriving from an `open` or `conditional` claim, a superseded card still open, two live items contradicting each other, or mismatched `supersedes`/`superseded_by` on `EPIC.md`).

[↑ Back to Top](#table-of-contents)

---

## 5. SHA-256 Evidence Binding for Proofs, Simulations, and Lean 4 Artifacts

Scientific claims in `EPIC/_eos/audit/claims.yaml` (`schema_version: 1`) bind the exact Markdown section carrying an argument using UTF-8 SHA-256 digests verified by [`framework/audit_state.py`](../../framework/audit_state.py). Whenever a bound section changes, validation immediately flags affected claims for human re-review instead of silently trusting stale proof summaries.

### How SHA-256 Section Binding Works

`audit_state.extract_section()` reads the epic-relative Markdown file (`path`), locates the single exact ATX heading (`heading`, without `#` prefixes), and hashes the exact UTF-8 bytes from that heading up to (but excluding) the next heading of equal or higher level (ignoring headings inside fenced code blocks).

```sh
# Compute the exact UTF-8 SHA-256 digest for a bound argument section (use 'framework' if running inside the EOS repo)
python3 -c "import sys; sys.path.insert(0, 'eos'); import audit_state; print(audit_state.section_hash('specs/EPIC_001_THY', {'path': 'evidence/round1.md', 'heading': 'Refutation of H1'}))"
```

### Binding Computational, Simulation, and Lean 4 Proof Artifacts

1. **Keep derivations, simulation writeups, and proof interpretations in `evidence/*.md` (or `rounds/*/`)** with unambiguous, unique section headings.
2. **Declare exact gaps honestly:** Per [`modules/theory/THEORY_RULES.md`](../../modules/theory/THEORY_RULES.md), a Lean 4 theorem, numerical simulation, or green test suite supports a claim **only for what it formally proves or tests**. Record any gap between the formalized or simulated statement and the broader claim in `remaining`.
3. **Never refresh a hash blindly:** Whenever a bound section is edited, `audit_state.py validate` flips the claim's `binding_status` to `NEEDS_REVIEW` and clears `current_verdict` to `None`. Re-read the modified argument and re-evaluate the verdict before updating `sha256`.
4. **Build an optional lexical source inventory (`framework/knowledge.py`):** For multi-file LaTeX, Python, and Lean 4 repos, build a sharded SHA-256 file and declaration inventory:

```sh
# Index .tex, .md, .lean, .py, .bib, and .mdc declarations into .eos-knowledge (lexical-not-kernel-checked)
python3 eos/knowledge.py inventory --root . --out .eos-knowledge --include docs src formal
```

`knowledge.py inventory` extracts Lean declarations (`theorem`, `lemma`, `def`, `axiom`, `structure`, `class`, `inductive`) and LaTeX citations, labels, and cross-references (`\cite`, `\ref`, `\label`). Every entry is explicitly tagged `lexical-not-kernel-checked` so teams treat it as a complement to — never a replacement for — `lake build` or test suites.

### Strict Validation Across All Epics

```sh
# 1. Validate claim SHA-256 bindings and render AUDIT_STATE.md + AUDIT_DEPENDENCIES.mmd
python3 eos/audit_state.py validate --epic specs/EPIC_001_THY
python3 eos/audit_state.py render --epic specs/EPIC_001_THY

# 2. Checkpoint the epic (renders views, validates schemas & theory relations, stamps STATE.md)
python3 eos/epic.py checkpoint --epic specs/EPIC_001_THY

# 3. Scan ALL epics for missing evidence files or drifted claim hashes (add --tracked-only --exclude-private in CI)
python3 eos/epic.py stale --strict
```

[↑ Back to Top](#table-of-contents)

---

## 6. Querying Supersession Heads, Reasoning Chains, and Contested Premises

Use [`modules/theory/relations.py`](../../modules/theory/relations.py), [`framework/audit_state.py`](../../framework/audit_state.py), and [`framework/epic.py`](../../framework/epic.py) to trace derivations, check whether an item has been superseded, or find contested claims from the terminal. Every `relations.py` query accepts `--format json` for automated agent pipelines.

```sh
# 1. Follow supersedes forward from any older version to its single live head (flags fork/cycle errors)
python3 eos/modules/theory/relations.py latest S2-V1 --epic specs/EPIC_001_THY

# 2. List every supersession chain head across the repository or one epic (badged LIVE or DEAD)
python3 eos/modules/theory/relations.py heads
python3 eos/modules/theory/relations.py heads --epic specs/EPIC_001_THY

# 3. Inspect one item's derived state, incoming links, and outgoing links
python3 eos/modules/theory/relations.py show claim:LEMMA-2 --epic specs/EPIC_001_THY

# 4. Walk upstream premises and downstream conclusions (default --direction both, --depth 64)
python3 eos/modules/theory/relations.py chain S2-T1 --epic specs/EPIC_001_THY
python3 eos/modules/theory/relations.py chain claim:THM-1 --epic specs/EPIC_001_THY --direction upstream

# 5. List all refuted, contested, undermined, and stale_premise items
python3 eos/modules/theory/relations.py contested
python3 eos/modules/theory/relations.py contested --epic specs/EPIC_001_THY

# 6. Run full cross-epic relation validation (exits 1 on errors)
python3 eos/modules/theory/relations.py validate

# 7. Search claims by text, verdict, or card ID, and query standing ledger items
python3 eos/audit_state.py lookup --epic specs/EPIC_001_THY --query "boundary" --format text
python3 eos/audit_state.py lookup --epic specs/EPIC_001_THY --verdict NEEDS_REVIEW --format text
python3 eos/audit_state.py lookup --epic specs/EPIC_001_THY --card S2-T1 --format text
python3 eos/epic.py ledger --epic specs/EPIC_001_THY --tag hypothesis --include-closed
python3 eos/epic.py ledger --epic specs/EPIC_001_THY --stage NOT
python3 eos/epic.py ledger --epic specs/EPIC_001_THY --awaiting-only
```

If `latest` reports `fork`, `cycle`, or `depth_exceeded`, resolve the ambiguity explicitly (make one version supersede the other, or mark them `contradicts`) rather than guessing which version is authoritative.

[↑ Back to Top](#table-of-contents)

---

## 7. Using the Knowledge Graph and Theory Module View

Build or serve the zero-CDN local Dashboard to inspect your reasoning graph, supersession chains, and review flags visually:

```sh
# 1. Build a static offline Dashboard into gitignored .eos-site/
python3 eos/epic.py site build --out .eos-site

# 2. Launch the local loopback server (127.0.0.1 only; add --writable for Quick Add and Inbox controls)
python3 eos/epic.py site serve --port 8765
```

When `modules: [theory]` is active in `eos/eos_repo_config.yaml`, `hooks.site_snapshot()` populates `snapshot["modules"]["theory"]` (retaining `snapshot["reasoning"]` for compatibility) and mounts **`Modules ▾ → Theory & Reasoning`** in the Dashboard tab bar (`#reasoning` redirects cleanly; hidden when disabled).

| Dashboard Panel | What It Shows |
| :--- | :--- |
| **KPI Strip** | Live counts for `Links`, `Live heads`, `Dead heads`, `Refuted`, `Contested`, `Undermined`, `Stale premise`, and `Errors` |
| **Relation Errors & Warnings** | Broken references, supersession forks or cycles, and verdict-vs-link mismatches |
| **Chain Explorer** | Select any card, claim, or decision to inspect its `Latest version`, upstream **`Rests on (premises, upstream)`** tree, downstream **`Leads to (conclusions, downstream)`** tree, and `refutes` / `contradicts` / `supersedes` links with one-click jumps to **Graphs → Knowledge Graph** |
| **Latest Versions Panel** | Every supersession chain ordered oldest → head, badged `LIVE` or `DEAD` |
| **Needs Review Panel** | Groups `Refuted`, `Contested`, `Undermined`, and `Stale premise` items under *"Derived states are review signals, not verdicts."* |
| **Graphs → Knowledge Graph** | Unifies epics, specs, cards, decisions, claims, notes, watchlists, and `knowledge.py` inventories — coloring reasoning edges alongside dependency, spec, decision, and ownership links |

[↑ Back to Top](#table-of-contents)

---

## 8. Coordinating Multi-Agent Research Epics Safely

Whether running multiple parallel subagents in one tool (such as Antigravity `/swarm`, Claude Code subagents, Codex parallel agents, or Cursor subagents) or coordinating across separate AI tools (**Antigravity + Claude Code + Codex + Cursor**), apply EOS's concurrency discipline so parallel researchers never corrupt derivations or reuse invalidated claims:

1. **Check board pause and read claims before reusing prior results:** Inspect the board, read the card brief, and verify `audit_state.py lookup` plus the bound Markdown section. A missing claim means a result's status is **unknown**, not cleared.
2. **Claim cards atomically with explicit file scopes:** Declare `owns_paths` before editing derivation or simulation files so two agents cannot overwrite the same file simultaneously.
3. **Keep a single checkpoint coordinator:** Inside a swarm, only `@coordinator` runs `epic.py checkpoint` and updates cross-epic links; worker agents never edit `_eos/**` files outside their declared scope unless explicitly assigned.
4. **Use an independent read-only `@verifier`:** Have a read-only verifier (ideally on a separate model) re-run numerical checks or `lake build`, verify `audit_state.py validate` and `relations.py validate`, and check that `remaining` honestly documents any gap between verified checks and stated claims.
5. **Link cross-epic programmes explicitly:** When a programme spans multiple epics (such as `EPIC_001_THY` for theory and `EPIC_002_SIM` for numerical verification), link cards with `--related EPIC_002_SIM/S1-01` and run `relations.py validate` repo-wide.

```sh
# 1. Check board pause status and read a card's brief + claim state before reusing a result
python3 eos/epic.py board status
python3 eos/epic.py brief S2-T1 --epic specs/EPIC_001_THY

# 2. Atomically claim a research card with exclusive file ownership
python3 eos/epic.py claim S2-T1 --agent worker-1 --epic specs/EPIC_001_THY --owns-paths rounds/r1/ evidence/round1.md
```

[↑ Back to Top](#table-of-contents)

---

## 9. Copy-Paste Templates and Stream Configuration

Use these templates as starting points for configuring a theory repository, recording deferred hypotheses, registering bound claims, and running an end-to-end relation workflow.

### Repository Stream Configuration (`eos/eos_repo_config.yaml`)

```yaml
repo_id: research-programme
approval_authority: Principal Investigator
epic_id:
  pattern: ^EPIC_(?P<num>\d+)_(?P<suffix>[A-Z0-9]{3})$
  allow_lowercase_folder: false
  logical_id_map: {}
push_policy: no_push
worktree:
  enabled: false
validate:
  worktree_check: false
  plugins: [optional_audit]
render:
  plugins: [optional_audit]
brief:
  footer_template: portable
tool_path: eos/epic.py
modules: [theory]
site:
  title: Research Programme EOS
  auto_discover: false
streams:
  - id: epics
    title: Research Epics
    kind: epics_dir
    category: epics
    path: specs/epics
    description: Active derivations, simulations, proofs, and verification rounds.
  - id: hypotheses
    title: Hypotheses & Deferred Ideas
    kind: epic_stream
    category: ideas
    path: specs/deferred/EPIC_099_IDE
    description: Untested conjectures and deferred explorations with revisit triggers.
  - id: notes
    title: Literature & Working Notes
    kind: markdown_dir
    category: notes
    path: knowledge
    description: Reading digests, theorem sketches, and technical memos.
  - id: index
    title: Source & Lean Lexical Inventory
    kind: knowledge_index
    category: knowledge
    path: .eos-knowledge
    max_nodes: 400
    description: SHA-256 indexed .tex, .lean, .py, and .md files (lexical only).
```

### Theory Hypothesis Card Template (`_eos/work/IDE-H1.md`)

```markdown
---
id: IDE-H1
title: "Hypothesis: Spectral gap bounds mixing time under condition C"
stage: IDE
lane: theory
gate: G1
status: deferred
owner: research-lead
depends_on: []
decisions: [D-20261101-01]
spec: ["rounds/r1/PREREGISTRATION.md"]
evidence: []
tags: [hypothesis, spectral-bounds]
related: ["S2-T1"]
created: "2026-11-01"
updated: "2026-11-01"
---

# IDE-H1 — Hypothesis: Spectral gap bounds mixing time under condition C

## Scope

Test whether the spectral gap implies the O(n log n) mixing bound when condition C holds without symmetry.

## Acceptance

Either establish the claim with a bound proof/counterexample in `_eos/audit/claims.yaml` or record a `refutes` link from the disproof card.

## Key facts

Proposed after reviewing Lemma 2 (`S1-L2`).

## History

- 2026-11-01 10:00 ET — recorded hypothesis card.

## Remaining

Revisit trigger: once `S1-L2` stabilizes and benchmark script `rounds/r1/check_c.py` is ready.
```

### Claim Registry Entry Template (`_eos/audit/claims.yaml`)

```yaml
schema_version: 1
updated: "2026-11-05"
claims:
  - id: H1-REF
    title: "Spectral gap alone does not bound mixing time under condition C"
    aliases: [counterexample-h1]
    verdict: established
    resolution: answered
    summary: "Explicit n=4 non-reversible chain satisfies condition C with spectral gap >= 1/4 yet exhibits exponential mixing time."
    refutes: ["card:IDE-H1"]
    reuse: "Do not assume spectral-gap mixing without reversibility or condition D."
    remaining: "Whether adding weak reversibility D restores O(n log n) mixing remains open."
    owners: [S2-T1]
    papers: []
    depends_on: []
    refs:
      - path: evidence/round1.md
        heading: "Refutation of H1"
        sha256: "0000000000000000000000000000000000000000000000000000000000000000"
```

*(Replace the placeholder 64-hex `sha256` with the output of `audit_state.section_hash(...)` after writing `evidence/round1.md`.)*

### End-to-End CLI Workflow

```sh
E=specs/epics/EPIC_001_THY
REL=eos/modules/theory/relations.py

# 1. Create hypothesis, note, and active test cards
python3 eos/epic.py new IDE-H1 --epic "$E" --title "Hypothesis: X follows from Y" \
  --stage IDE --status deferred --tags hypothesis topic-a
python3 eos/epic.py new NOT-lit1 --epic "$E" --title "Reading note on Z" \
  --stage NOT --tags note topic-a --related IDE-H1
python3 eos/epic.py new S2-T1 --epic "$E" --title "Test H1" --stage S2 \
  --tags test topic-a --related IDE-H1

# 2. Ask owner for a ruling if needed, then resume after appending D-YYYYMMDD-01 to DECISIONS.md
python3 eos/epic.py status S2-T1 blocked --epic "$E" --awaiting owner \
  --question "Accept assumption A for the test?" --note "needs a ruling"
python3 eos/epic.py status S2-T1 in_progress --epic "$E" --clear-awaiting --note "A accepted (D-YYYYMMDD-01)"

# 3. Record reasoning relations
python3 "$REL" relate S2-L2 derives_from S2-L1 --epic "$E" --note "L2 uses L1 in step 3"
python3 "$REL" relate S2-L2 supports S2-T1 --epic "$E" --note "T1 follows from L2"
python3 "$REL" relate S2-CX refutes S2-L1 --epic "$E" --note "n=3 counterexample"
python3 "$REL" relate S2-V2 supersedes S2-V1 --epic "$E" --note "fixes boundary term"

# 4. Validate and inspect chains, live heads, and contested premises
python3 eos/audit_state.py validate --epic "$E"
python3 eos/epic.py checkpoint --epic "$E"
python3 eos/epic.py stale --strict
python3 "$REL" chain S2-T1 --epic "$E"
python3 "$REL" latest S2-V1 --epic "$E"
python3 "$REL" contested --epic "$E"
```

[↑ Back to Top](#table-of-contents)

---

## 10. Honest Operational Boundaries

- **Git is required:** EOS relies on Git history (`git HEAD`) to verify append-only `DECISIONS.md` and track card and claim evolution. Do not run EOS outside a Git repository.
- **Structural checks, not theorem proving:** `audit_state.py` and `relations.py` verify YAML schema, SHA-256 byte matches, graph acyclicity, and verdict-vs-link consistency. They do **not** run Lean 4 type-checking, verify mathematical soundness, or execute Python/Julia/R simulations.
- **No automatic verdict propagation:** `depends_on` edges on claims and `supports`/`derives_from` edges produce review signals (`undermined`, `stale_premise`, `dependency_warnings`), never automatic verdict flips. Humans and reviewers must inspect affected derivations manually.
- **Heading uniqueness rule:** `audit_state.section_hash()` requires each bound `heading` to appear **exactly once** in the target Markdown file (outside fenced code blocks). Duplicate headings in the same file fail validation until disambiguated.
- **POSIX filesystem requirement:** Advisory `flock` and atomic writes assume macOS or Linux on a local POSIX filesystem.
- **External publication is separate:** Passing `validate`, `checkpoint`, and `stale --strict` never authorizes publishing a preprint, depositing a DOI, or posting external claims.

[↑ Back to Top](#table-of-contents)

---

## 11. Related Documentation

- **[Optional Modules Overview](../../modules/README.md)** · **[Theory Rules Reference](../../modules/theory/THEORY_RULES.md)**
- **[Experiments & AutoResearch Handbook](EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)** — Handing settled hypotheses to mechanical-oracle AutoResearch ratchets.
- **[Lean 4 Proof Swarms Handbook](LEAN_PROOF_SWARMS_HANDBOOK.md)** — Coordinating parallel Lean 4 formalization campaigns with axiom and anti-vacuity checks.
- **[Templates, Blueprints & Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md)** — Using the `research-discovery` loop blueprint.
- **[Knowledge Base & Non-Code Handbook](KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md)** — Running non-code wikis, reading lists, and deferred idea vaults.
- **[User Guide](../USER_GUIDE.md)** · **[FAQ](../FAQ.md)** · **[Vocabulary](../VOCABULARY.md)** · **[Verification Ledger](../VERIFICATION.md)**

[↑ Back to Top](#table-of-contents)
