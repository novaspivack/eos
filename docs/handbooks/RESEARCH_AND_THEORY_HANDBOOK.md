# SwarmCNS™ Research and Theory Handbook

This handbook explains how to use SwarmCNS and the optional `theory` module for scientific research, mathematics, formal proofs, simulations, and long-horizon theory programmes. It is written for both researchers new to Git-native reasoning graphs and principal investigators or multi-agent teams tracking hypotheses, derivations, refutations, and SHA-256 bound evidence.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

Research programmes fail in ways regular software projects do not. A promising hypothesis turns out to rest on a subtle edge case, a counterexample refutes an earlier lemma three weeks later, or an AI agent confuses *"I finished running the notebook"* (`status: done`) with *"the theorem is true."*

The optional **`theory` module** (`modules/theory/`) gives teams **hypothesis, refutation, and stale-premise tracking** inside plain Git-tracked Markdown and YAML files — with zero external graph databases or vendor lock-in:

- **Hypothesis & negative-result memory:** Untested conjectures live as deferred `IDE-*` cards with revisit triggers, literature digests live as `NOT-*` notes, and disproved ideas are preserved permanently with `refutes` links rather than deleted.
- **Typed reasoning graph (`relations.py`):** Five validated relations (`supersedes`, `supports`, `derives_from`, `refutes`, `contradicts`) connect cards, claims, and decisions across epics. When an upstream assumption is refuted or superseded, SwarmCNS automatically surfaces **`undermined`** or **`stale_premise`** review flags on every downstream item that depended on it.
- **SHA-256 evidence binding (`audit_state.py`):** Scientific verdicts (`established`, `conditional`, `open`, `refuted`, `superseded`) live in `_eos/audit/claims.yaml`, cryptographically bound to the exact Markdown section carrying the derivation. Editing a bound section immediately flips the claim to `NEEDS_REVIEW` so stale proof summaries cannot pass silently.

> [!IMPORTANT]
> **Core Principle — Workflow Receipts Are Not Scientific Truth:**
>
> - **A card's `status: done` means the work item finished** — not that a conjecture was proved.
> - **A card's `status: dropped` means the task was abandoned** — not that the claim was refuted.
> - **Scientific verdicts live only in `_eos/audit/claims.yaml`**, bound by SHA-256 hash to the exact Markdown section carrying the argument.
> - **Derived relation states (`refuted`, `superseded`, `contested`, `undermined`, `stale_premise`, `live`) are review signals**, never automated proofs or refutations.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Team / Role | Trigger | Practical Outcome with `modules/theory/` |
| :--- | :--- | :--- |
| **Theoretical Math & Physics Principal Investigators** | Managing evolving lemma versions, assumptions, and partial derivations over months | `supersedes` maintains one unambiguous live chain head per idea while `stale_premise` flags downstream derivations whenever an earlier lemma is revised |
| **Computational & Simulation Scientists** | Keeping simulation writeups synchronized with stated claims across rounds | SHA-256 section binding flips claims to `NEEDS_REVIEW` whenever `evidence/*.md` changes, preventing unreviewed claim drift |
| **Multi-Agent Research Swarms** | Parallel agents testing competing hypotheses simultaneously | Atomic `claim --owns-paths` + `contradicts` / `refutes` links preserve negative results and stop agents from reusing disproved claims |
| **Theory-to-Empirical Pipelines** | Framing conceptual models before running optimization ratchets or Lean proofs | Composes `modules: [theory, experiments, lean]` so settled `IDE-*` hypotheses feed `EXP-*` ratchets or `LN-*` proof cards cleanly |
| **Literature & Technical Synthesis Leads** | Organizing reading digests, open questions, and cross-repo citations | `NOT-*` notes and `knowledge.py inventory` unify `.tex`, `.lean`, `.py`, and `.md` declarations inside the Dashboard Knowledge Graph |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Imagine a research team investigating whether a Markov-chain spectral gap bounds mixing time under an asymmetric condition `C` in `specs/epics/EPIC_001_THY`:

1. **Record the hypothesis & reading note:** The lead creates `IDE-H1` (`stage: IDE`, `status: deferred`, revisit trigger: *"once `S1-L2` stabilizes"*) and links literature digest `NOT-lit1` (`--related IDE-H1`).
2. **Claim & test with explicit human ruling:** A researcher opens `S2-T1` (`--related IDE-H1`), pauses on an assumption question (`epic.py status S2-T1 blocked --awaiting owner`), and resumes after recording `D-20261101-01` in `_eos/DECISIONS.md`.
3. **Discover a counterexample & bind the evidence:** Testing reveals an explicit $n=4$ non-reversible chain with spectral gap $\ge 1/4$ that mixes exponentially slowly. The researcher writes the derivation under `## Refutation of H1` in `evidence/round1.md`, computes its UTF-8 digest with `audit_state.section_hash(...)`, and adds claim `H1-REF` (`verdict: established`, `refutes: ["card:IDE-H1"]`) in `_eos/audit/claims.yaml`.
4. **Trace downstream impact automatically:** Running `relations.py chain S2-T1` and `relations.py contested` immediately flags `IDE-H1` as `refuted` and any downstream lemma that held `derives_from: [card:IDE-H1]` as **`undermined`** for explicit human inspection.
5. **Inspect visually & checkpoint:** Opening **Modules ▾ → Theory & Reasoning** in the local Dashboard (`epic.py site serve`) displays the KPI strip (`Refuted`, `Undermined`, `Stale premise`), the **Chain Explorer** (`Rests on` upstream / `Leads to` downstream), and **Graphs → Knowledge Graph** before `epic.py checkpoint` and `epic.py stale --strict` verify everything cleanly.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Install and Enable `--with-module theory`

The `theory` module is **opt-in and off by default** ([Optional Modules Overview](../../modules/README.md)). Do **not** install it in code-only repositories — without `modules: [theory]` in `eos/cns_repo_config.yaml`, core SwarmCNS never imports it:

```sh
# 1. Fresh SwarmCNS install with the theory module enabled
python3 scripts/install.py --destination /path/to/research-repo --with-module theory

# 2. Add theory to an existing SwarmCNS repository
python3 scripts/install.py --destination /path/to/research-repo --upgrade --with-module theory

# 3. Refresh an existing installation later (updates installed modules without adding new ones)
python3 scripts/install.py --destination /path/to/research-repo --upgrade
```

Add the one-line module rule pointer to your `AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/eos.mdc`:

> Theory and reasoning work (hypotheses, open questions, notes, proofs, refutations, supersession and support/refutation chains) follows `eos/modules/theory/THEORY_RULES.md` (SwarmCNS optional module `theory`).

### Step 2: Create Hypothesis, Note, and Active Test Cards

Start hypotheses as deferred `IDE` cards, link reading notes (`NOT`), and test them in `S1`–`S7` work cards (or promote cross-epic from a deferred ideas backlog via `moved`):

```sh
# 1. Create hypothesis, reading note, and active test cards
python3 eos/epic.py new IDE-H1 --epic specs/epics/EPIC_001_THY --title "Hypothesis: X follows from Y" \
  --stage IDE --status deferred --tags hypothesis topic-a
python3 eos/epic.py new NOT-lit1 --epic specs/epics/EPIC_001_THY --title "Reading note on Z" \
  --stage NOT --tags note topic-a --related IDE-H1
python3 eos/epic.py new S2-T1 --epic specs/epics/EPIC_001_THY --title "Test H1" --stage S2 \
  --tags test topic-a --related IDE-H1

# 2. Promote a hypothesis card from a deferred backlog epic into an active research epic
python3 eos/epic.py status IDE-H1 moved --epic specs/deferred/EPIC_099_IDE --moved-to EPIC_001_THY/S2-T1 --note "Promoted to active test"
```

### Step 3: Record Typed Reasoning Relations (`relations.py`)

Link derivations, supporting evidence, refutations, and new versions explicitly (never overwrite an existing card or decision in place):

```sh
# Record derivation, support, refutation, and supersession edges
python3 eos/modules/theory/relations.py relate S2-L2 derives_from S2-L1 --epic specs/epics/EPIC_001_THY --note "L2 uses L1 in step 3"
python3 eos/modules/theory/relations.py relate S2-L2 supports S2-T1 --epic specs/epics/EPIC_001_THY --note "T1 follows from L2"
python3 eos/modules/theory/relations.py relate S2-CX refutes S2-L1 --epic specs/epics/EPIC_001_THY --note "n=3 counterexample"
python3 eos/modules/theory/relations.py relate S2-V2 supersedes S2-V1 --epic specs/epics/EPIC_001_THY --note "fixes boundary term"
```

### Step 4: Bind Evidence Sections by SHA-256 & Validate

Compute the exact UTF-8 SHA-256 digest of each bound Markdown section for `_eos/audit/claims.yaml`, optionally build a lexical source inventory, and run strict validation:

```sh
# 1. Compute exact UTF-8 SHA-256 digest for a bound argument section (use 'framework' inside the SwarmCNS repo)
python3 -c "import sys; sys.path.insert(0, 'eos'); import audit_state; print(audit_state.section_hash('specs/EPIC_001_THY', {'path': 'evidence/round1.md', 'heading': 'Refutation of H1'}))"

# 2. Index .tex, .md, .lean, .py, .bib, and .mdc declarations into .eos-knowledge (lexical-not-kernel-checked)
python3 eos/knowledge.py inventory --root . --out .eos-knowledge --include docs src formal

# 3. Validate claims, render views, checkpoint, and scan all epics for drifted hashes
python3 eos/audit_state.py validate --epic specs/epics/EPIC_001_THY
python3 eos/audit_state.py render --epic specs/epics/EPIC_001_THY
python3 eos/epic.py checkpoint --epic specs/epics/EPIC_001_THY
python3 eos/epic.py stale --strict
```

### Step 5: Query Live Heads, Reasoning Chains & Contested Premises

Inspect live supersession heads, upstream/downstream chains, contested items, and claims (`--format json` works on every `relations.py` subcommand):

```sh
# 1. Follow supersedes to its single live head, or list all heads across an epic/repo
python3 eos/modules/theory/relations.py latest S2-V1 --epic specs/epics/EPIC_001_THY
python3 eos/modules/theory/relations.py heads --epic specs/epics/EPIC_001_THY

# 2. Inspect item links, walk upstream/downstream chains, list contested items, and validate repo-wide
python3 eos/modules/theory/relations.py show claim:LEMMA-2 --epic specs/epics/EPIC_001_THY
python3 eos/modules/theory/relations.py chain S2-T1 --epic specs/epics/EPIC_001_THY
python3 eos/modules/theory/relations.py chain claim:THM-1 --epic specs/epics/EPIC_001_THY --direction upstream
python3 eos/modules/theory/relations.py contested --epic specs/epics/EPIC_001_THY
python3 eos/modules/theory/relations.py validate

# 3. Query claims and standing ledger cards
python3 eos/audit_state.py lookup --epic specs/epics/EPIC_001_THY --verdict NEEDS_REVIEW --format text
python3 eos/epic.py ledger --epic specs/epics/EPIC_001_THY --tag hypothesis --include-closed
```

### Step 6: Launch the Local Dashboard & Coordinate Parallel Agents

Explore **Modules ▾ → Theory & Reasoning** and **Graphs → Knowledge Graph** in the local Dashboard, and coordinate multi-agent claims safely:

```sh
# 1. Build a static offline Dashboard or start the loopback server (127.0.0.1 only)
python3 eos/epic.py site build --out .eos-site
python3 eos/epic.py site serve --port 8765

# 2. Check board pause status, read brief, and claim a card atomically with exclusive file ownership
python3 eos/epic.py board status
python3 eos/epic.py brief S2-T1 --epic specs/epics/EPIC_001_THY
python3 eos/epic.py claim S2-T1 --agent worker-1 --epic specs/epics/EPIC_001_THY --owns-paths rounds/r1/ evidence/round1.md
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### What `--with-module theory` Installs & Off-Default Guarantees

1. **Module files:** Copies `modules/theory/` (`THEORY_RULES.md`, `relations.py`, `hooks.py`) into `<repo>/eos/modules/theory/`.
2. **Config registration:** Adds `theory` to `modules:` in `<repo>/eos/cns_repo_config.yaml` without altering other settings.
3. **Rule pointer:** Prints the one-line pointer to add to `AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/eos.mdc` (and appends it to `AGENTS.eos.example.md` on fresh installs without overwriting `AGENTS.md`).

> [!IMPORTANT]
> **Off means off.** Removing `theory` from `modules:` in `eos/cns_repo_config.yaml` stops importing `modules/theory/hooks.py` immediately and rejects relation keys (`supersedes`, `supports`, `derives_from`, `refutes`, `contradicts`) on cards as unknown front-matter keys. Conversely, listing `theory` without `eos/modules/theory/hooks.py` installed raises an `SwarmCNSConfigError` prompting you to re-run the installer with `theory` enabled.

### Where Every Research Item Lives

Giving every research artifact one canonical home prevents derivations, open questions, and negative results from scattering across notebooks and chat threads (`modules/theory/THEORY_RULES.md`):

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
| **Separate major line of research** | New epic linked in `CNS_HOME.md`; cross-linked via `--related EPIC_ID/<card>` | — | `epic.py init` |

**Hypothesis Lifecycle:** (1) Record `IDE-H1` (`status: deferred`, revisit trigger in `## Remaining`); (2) Test via `S2-T1` with `--related IDE-H1` inside one epic (leaving `IDE-H1` open, since `moved` is refused inside one epic) or promote cross-epic via `status ... moved`; (3) Settle in `_eos/audit/claims.yaml` (`verdict: established` or `conditional`, or `refutes` link to mark the target `refuted`); (4) Mark `done` once settled (**never delete a hypothesis card, because refutations are valuable research results**; use `dropped` only if abandoned without a verdict).

**Recommended Theory Card Sections:** Alongside standard SwarmCNS sections (`## Scope`, `## Acceptance`, `## Key facts`, `## History`, `## Remaining`), theory cards may include **`## Hypotheses retained`** (explicit assumptions), **`## Open questions`** (numbered `Q1`, `Q2`, ... with inline resolution + source), and **`## Result`** (concise summary naming resulting claim IDs).

### The Five Typed Reasoning Relations (`relations.py`)

SwarmCNS rebuilds the reasoning graph directly from Git-tracked card front matter, `_eos/audit/claims.yaml`, and `_eos/DECISIONS.md` (decisions continue using `supersedes`) with zero external database:

| Relation | Meaning (`A rel B`) | Validation Rules (Hard Errors if Violated) | Effect on Verdicts |
| :--- | :--- | :--- | :--- |
| `supersedes` | `A` is the newer version of `B` | Same kind on both sides (`card`↔`card`, `claim`↔`claim`, `decision`↔`decision`); no cycles; **one live head per chain** (a fork where two items supersede `B` is an error). New versions do **not** inherit old links — restate links that still hold on `A`. | `A` keeps its own verdict (`established`, `conditional`, or `open`); `B` gets `verdict: superseded` (a `refuted` target stays `refuted`). |
| `supports` | `A` is evidence or an argument for `B` | No circular `supports` / `derives_from` cycles; `A` cannot both support and refute/contradict `B`. | Neither verdict changes directly. If `A` is refuted later, `B` is flagged `undermined`. |
| `derives_from` | `A` was derived from premise `B` | Same cycle and conflict rules as `supports`. | `A` is at most as strong as its premises: `conditional` while any `derives_from` premise is `open` or `conditional`. |
| `refutes` | `A` is a counterexample or disproof of `B` | `A` cannot also support `B`. | `A` carries `established` (or `conditional`); `B` gets `verdict: refuted`. **Never mark `A` as `refuted`** (tools ignore refuters whose own verdict is `refuted`). |
| `contradicts` | `A` and `B` cannot both hold | Symmetric (write once); `A` cannot also support `B`. | Both keep their own verdicts and show `contested` until one is refuted or superseded. |

- **Reference syntax:** `[EPIC_ID/][card:|claim:|decision:]ID`. Without a kind prefix, a reference targets the **same kind** as the item holding the field (except `D-YYYYMMDD-NN`, which always resolves as `decision`). Without an epic prefix, it targets the **same epic**. Examples: `supersedes: [S2-V1]`, `derives_from: [claim:LEMMA-2]`, `refutes: [EPIC_002_ALT/claim:H7]`, `derives_from: [card:S2-L1]`.
- **Dead-End & Negative-Result Naming Rule:** If a claim title states the **killed idea** (*"X follows from Y"*), set verdict to **`refuted`** and point to the disproof with `refutes` via `relations.py relate`. If the title states the **negative result** (*"X does not follow from Y"*), set verdict to **`established`** (or `conditional`) with a `refutes` link pointing to the killed hypothesis item.

### Derived Review States & Validation Diagnostics

`relations.py` computes derived states in strict precedence order:

1. **`refuted`:** Claim verdict is `refuted`, or at least one counted item holds a `refutes` link to it (a refuter whose own verdict is `refuted` is ignored).
2. **`superseded`:** A newer version points to it via `supersedes`; `latest` resolves the chain head (if `latest` reports `fork`, `cycle`, or `depth_exceeded`, resolve explicitly rather than guessing).
3. **`contested`:** Neither refuted nor superseded, and linked via `contradicts` to an item that is also neither refuted nor superseded.
4. **`undermined`:** An upstream premise (`supports` or `derives_from`) is `refuted`.
5. **`stale_premise`:** An upstream premise has a newer version (`superseded`).
6. **`live`:** None of the above apply.

> [!NOTE]
> `epic.py validate` and `checkpoint` surface both **hard errors** (dangling/malformed refs, self-links, cross-kind `supersedes`, supersession forks/cycles, circular support/derivation, simultaneous support + refute/contradict) and **coherence warnings** (an `established` claim deriving from an `open` or `conditional` claim, a superseded card still open, two live items contradicting each other, or mismatched `supersedes`/`superseded_by` on `EPIC.md`).

### SHA-256 Evidence Binding & Lexical Inventory

- **Exact section hashing:** `audit_state.extract_section()` reads the epic-relative Markdown file (`path`), locates the single exact ATX heading (`heading`, without `#` prefixes), and hashes exact UTF-8 bytes from that heading up to (excluding) the next heading of equal or higher level (ignoring headings inside fenced code blocks).
- **Explicit gap declaration:** Per [`modules/theory/THEORY_RULES.md`](../../modules/theory/THEORY_RULES.md), a Lean 4 theorem, numerical simulation, or green test suite supports a claim **only for what it formally proves or tests**; record any gap in `remaining`.
- **No blind hash refreshes:** Editing a bound section flips `binding_status` to `NEEDS_REVIEW` and clears `current_verdict` to `None`. Re-read and re-evaluate before updating `sha256`.
- **Lexical source inventory (`framework/knowledge.py`):** Indexes `.tex`, `.md`, `.lean`, `.py`, `.bib`, and `.mdc` files into `.eos-knowledge`, extracting Lean declarations (`theorem`, `lemma`, `def`, `axiom`, `structure`, `class`, `inductive`) and LaTeX `\cite`/`\ref`/`\label`. Entries are tagged `lexical-not-kernel-checked` so teams never treat lexical indexing as a replacement for `lake build` or test suites.

### Dashboard Views & Multi-Agent Concurrency Discipline

When `modules: [theory]` is active, `hooks.site_snapshot()` populates `snapshot["modules"]["theory"]` (retaining `snapshot["reasoning"]` for compatibility) and mounts **Modules ▾ → Theory & Reasoning** (`#reasoning` redirects cleanly; hidden when disabled):

| Dashboard Panel | What It Shows |
| :--- | :--- |
| **KPI Strip** | Live counts for `Links`, `Live heads`, `Dead heads`, `Refuted`, `Contested`, `Undermined`, `Stale premise`, and `Errors` |
| **Relation Errors & Warnings** | Broken references, supersession forks or cycles, and verdict-vs-link mismatches |
| **Chain Explorer** | Select any card, claim, or decision to inspect its `Latest version`, upstream **`Rests on (premises, upstream)`** tree, downstream **`Leads to (conclusions, downstream)`** tree, and `refutes` / `contradicts` / `supersedes` links with one-click jumps to **Graphs → Knowledge Graph** |
| **Latest Versions Panel** | Every supersession chain ordered oldest → head, badged `LIVE` or `DEAD` |
| **Needs Review Panel** | Groups `Refuted`, `Contested`, `Undermined`, and `Stale premise` items under *"Derived states are review signals, not verdicts."* |
| **Graphs → Knowledge Graph** | Unifies epics, specs, cards, decisions, claims, notes, watchlists, and `knowledge.py` inventories — coloring reasoning edges alongside dependency, spec, decision, and ownership links |

**Multi-Agent Concurrency Discipline** (across Antigravity `/swarm`, Claude Code, Codex, and Cursor):
1. Check `board status`, read the card brief, and verify `audit_state.py lookup` plus the bound section before reusing prior results (a missing claim means **unknown**, not cleared).
2. Claim cards atomically with explicit `owns_paths`.
3. Keep a single `@coordinator` running `epic.py checkpoint` and cross-epic links.
4. Use an independent read-only `@verifier` (ideally on a separate model) to re-run checks, validate claims/relations, and verify `remaining` honesty.
5. Link cross-epic programmes explicitly with `--related EPIC_002_SIM/S1-01` and run `relations.py validate` repo-wide.

### Copy-Paste Templates (`cns_repo_config.yaml`, `IDE-H1.md`, `claims.yaml`, End-to-End CLI)

#### Repository Stream Configuration (`eos/cns_repo_config.yaml`)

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
  title: Research Programme SwarmCNS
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

#### Theory Hypothesis Card Template (`_eos/work/IDE-H1.md`)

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

#### Claim Registry Entry Template (`_eos/audit/claims.yaml`)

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

#### End-to-End CLI Workflow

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

### Honest Operational Boundaries

- **Git is required:** SwarmCNS relies on Git history (`git HEAD`) to verify append-only `DECISIONS.md` and track card and claim evolution. Do not run SwarmCNS outside a Git repository.
- **Structural checks, not theorem proving:** `audit_state.py` and `relations.py` verify YAML schema, SHA-256 byte matches, graph acyclicity, and verdict-vs-link consistency. They do **not** run Lean 4 type-checking, verify mathematical soundness, or execute Python/Julia/R simulations.
- **No automatic verdict propagation:** `depends_on` edges on claims and `supports`/`derives_from` edges produce review signals (`undermined`, `stale_premise`, `dependency_warnings`), never automatic verdict flips. Humans and reviewers must inspect affected derivations manually.
- **Heading uniqueness rule:** `audit_state.section_hash()` requires each bound `heading` to appear **exactly once** in the target Markdown file (outside fenced code blocks). Duplicate headings in the same file fail validation until disambiguated.
- **POSIX filesystem requirement:** Advisory `flock` and atomic writes assume macOS or Linux on a local POSIX filesystem.
- **External publication is separate:** Passing `validate`, `checkpoint`, and `stale --strict` never authorizes publishing a preprint, depositing a DOI, or posting external claims.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Optional Modules Overview](../../modules/README.md)** · **[Theory Rules Reference](../../modules/theory/THEORY_RULES.md)**
- **[Experiments & AutoResearch Handbook](EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)** — Handing settled hypotheses to mechanical-oracle AutoResearch ratchets.
- **[Lean 4 Proof Swarms Handbook](LEAN_PROOF_SWARMS_HANDBOOK.md)** — Coordinating parallel Lean 4 formalization campaigns with axiom and anti-vacuity checks.
- **[Templates, Blueprints & Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md)** — Using the `research-discovery` loop blueprint.
- **[Knowledge Base & Non-Code Handbook](KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md)** — Running non-code wikis, reading lists, and deferred idea vaults.
- **[User Guide](../USER_GUIDE.md)** · **[FAQ](../FAQ.md)** · **[Vocabulary](../VOCABULARY.md)** · **[Verification Ledger](../VERIFICATION.md)**

[↑ Back to Top](#table-of-contents)
