# SwarmCNS™ OpenResearch & Scientific Swarms Handbook

Pair **SwarmCNS** cleanly with [alphaXiv/OpenResearch](https://github.com/alphaXiv/OpenResearch) (`orx`), literature pipelines, and scientific compute loops so experiment results, paper claims, formal proofs, and multi-researcher decisions stay reproducible in Git. This handbook is written for computational scientists, ML researchers, and formal-methods leads running multi-agent research campaigns.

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

**OpenResearch (`orx`) + SwarmCNS** is a two-layer scientific workflow: `orx` runs high-throughput literature search and GPU/cluster experiment sweeps in the inner loop, while **SwarmCNS** provides Git-versioned project memory, hash-bound evidence snapshots, append-only scientific rulings, and multi-human governance in the outer loop. Instead of choosing one orchestration layer or committing gigabytes of training checkpoints into Git, each system handles what it does best and connects cleanly over MCP (`cos` or `readonly`) and `epic.py snapshot`.

### What Problem It Solves

Scientific AI campaigns frequently lose reproducibility at the seam between fast cluster runs and paper writing. Parameter sweeps mutate local databases, newer baselines invalidate older figures without warning, and manuscripts cite stale numbers long after training scripts changed. Meanwhile, multi-researcher labs risk prompt injection or unreviewed edits when sharing external experiment repositories. SwarmCNS solves this by pinning compact summary outputs with SHA-256 provenance, binding manuscript claims to artifact digests, and flagging drift automatically via `epic.py stale --strict`.

### Who It Is For

- **ML and computational researchers** using `orx` across Slurm, Kubernetes, Modal, Ray, or Hugging Face Jobs who want Git-tracked experiment provenance.
- **Paper authors and PIs** preventing stale baselines, mismatched ablation tables, or unverified claims from reaching preprints.
- **Formal-methods and theory teams** combining empirical sweeps with `theory` claim graphs, `experiments` AutoResearch ratchets, and `lean` 4 proof swarms.

### Key Mental Model: Clean Layer Boundary (`orx` vs. SwarmCNS)

Research stacks break down when two orchestration tools fight over the same job. **`orx`** and **SwarmCNS** operate at complementary layers with zero overlap:

- **`orx` owns inner-loop experimentation and literature search:** `orx` excels at querying alphaXiv, bioRxiv, and PubMed, managing local SQL experiment trees, dispatching GPU jobs across Slurm, Kubernetes, Modal, Ray, or Hugging Face Jobs, and running per-run `orx-swarm` worktrees.
- **SwarmCNS owns outer-loop Git memory, evidence provenance, and multi-human governance:** SwarmCNS tracks Git-versioned project specs, append-only scientific and architectural rulings (`_cns/DECISIONS.md`), SHA-256 hash-bound evidence snapshots (`epic.py snapshot` + `epic.py stale --strict`), claim registries (`_cns/audit/claims.yaml`), optional AutoResearch/Lean/theory modules, and signed multi-human coordination.

Because `orx`'s Director manages its own local experiment tree and agent delegation internally, SwarmCNS integrates cleanly alongside it over **MCP (`cos` or `readonly`)** and **`epic.py snapshot`** without competing against `orx-swarm`.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Team / Role | Trigger | Practical Outcome with `orx` + SwarmCNS |
| :--- | :--- | :--- |
| **ML Research Engineer** | `orx-swarm` completes a 40-run ablation sweep on Modal or Slurm | Pins only `metrics.json` and `ablation.csv` via `epic.py snapshot` into Git while leaving multi-GB weights in cluster storage |
| **Paper Lead / Co-Authors** | Training script or baseline evaluation updates a week before submission | `epic.py stale --strict` detects the changed SHA-256 snapshot and flags every `done` card and bound claim in `_cns/audit/claims.yaml` |
| **Multi-IDE Research Lab** | Researchers alternate between Antigravity, Claude Code, Codex, Grok Build (Cursor), and OpenCode | User-global SwarmCNS MCP (`cos` or `readonly`) gives every agent shared access to `_cns/DECISIONS.md` and `ready` queues without repo-local `.mcp.json` traps |
| **Hybrid Theory & Proof Team** | Conjecture originates in literature, passes an `orx` numerical test, and needs a Lean 4 theorem | Composes `--with-module theory`, `experiments`, and `lean` in one repository with `D-*` decision locks |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose a research team is running an ablation study in `specs/EPIC_001_EXP` comparing a new attention kernel against their published baseline:

1. **Verify workspace & lock assumptions:** Before opening an external lab's fork, the lead runs `~/.cns/bin/cns verify-repo --strict --repo /path/to/research-repo`, records fixed dataset splits and hyperparameters in `_cns/DECISIONS.md`, and claims card `S2-01` (`epic.py claim S2-01 --agent lead-researcher --owns-paths paper/results.md`).
2. **Run inner-loop sweeps in `orx`:** The researcher launches `orx up`, letting `orx-swarm` search alphaXiv literature and evaluate candidate runs across GPU workers in its local SQL tree. An exploratory `orx` assistant connected via SwarmCNS MCP `--profile readonly` checks existing decisions without risk of mutating cards.
3. **Pin winning outputs into Git-tracked SwarmCNS evidence:** Once `orx-run-042` beats the baseline, the agent posts the run summary to the SwarmCNS board and pins both `metrics.json` (`--format json`) and `ablation.csv` (`--format raw`) onto `S2-01` using `epic.py snapshot`. Each artifact receives a deterministic `.snapshot.json` provenance sidecar and SHA-256 hash.
4. **Verify, release, and guard the paper against drift:** The agent runs `epic.py verify S2-01 --epic specs/EPIC_001_EXP -- python3 -m pytest -q`, releases `S2-01`, checkpoints, and inspects the **Audit** and **Epics** views in the SwarmCNS Dashboard (`epic.py site serve`). Two days later, when a teammate pins a newer `orx` run under the same snapshot name, `epic.py stale --strict` immediately flags `S2-01` and bound manuscript claims in `_cns/audit/claims.yaml` so stale figures never slip into the preprint.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

Follow these steps to wire SwarmCNS MCP alongside `orx`, install optional scientific modules, pin winning artifacts, and run the end-to-end research loop.

### Step 1: Install the Global Trusted CLI (`~/.cns/bin/cns`)

Install the read-only global trusted runtime once per workstation:

```sh
# Install ~/.cns/trusted/ (0444) and ~/.cns/bin/cns once per workstation
python3 /path/to/swarmcns/scripts/install_global.py
```

### Step 2: Register SwarmCNS MCP (`--profile cos` or `--profile readonly`)

Use `--profile cos` when your research assistant should record cards, log `OWNER_INBOX` questions, post board updates, and trigger checkpoints. Use `--profile readonly` when an exploratory `orx` agent should only inspect decisions, ready queues, and evidence freshness without mutating SwarmCNS state:

```sh
# Antigravity, Claude Code, or Cursor (Grok Build) — generate user-level mcpServers JSON
~/.cns/bin/cns mcp config --repo /path/to/research-repo --profile cos --client antigravity
~/.cns/bin/cns mcp config --repo /path/to/research-repo --profile cos --client claude
~/.cns/bin/cns mcp config --repo /path/to/research-repo --profile cos --client cursor

# OpenCode or custom stdio MCP clients — generate generic mcpServers JSON
~/.cns/bin/cns mcp config --repo /path/to/research-repo --profile readonly --client generic
```

> [!TIP]
> **Keep MCP config user-global:** Never commit `.mcp.json` or `.cursor/mcp.json` inside a shared research repository — `cns verify-repo --strict` flags repo-local MCP files as untrusted execution surfaces.

### Step 3: Install Optional Scientific Modules (When Needed)

Depending on your research programme, combine SwarmCNS's core evidence engine with one or more optional, zero-dependency domain modules:

```sh
# Install only the scientific modules your repository actually uses
python3 /path/to/swarmcns/scripts/install.py \
  --destination /path/to/research-repo \
  --upgrade \
  --with-module theory \
  --with-module experiments \
  --with-module lean
```

### Step 4: Run the End-to-End Scientific Swarm Loop & Pin `orx` Outputs

Run `orx` for inner-loop sweeps, pin winning compact artifacts with `epic.py snapshot`, verify, checkpoint, and check claim freshness:

```sh
# 1. Start from live SwarmCNS state (decisions, ready cards, and strict repo integrity)
~/.cns/bin/cns verify-repo --strict --repo /path/to/research-repo
python3 cns/epic.py ready --epic specs/EPIC_001_EXP

# 2. Claim the research card and record fixed experimental assumptions in DECISIONS.md
python3 cns/epic.py claim S2-01 --agent lead-researcher --epic specs/EPIC_001_EXP --owns-paths paper/results.md

# 3. Run GPU sweeps in OpenResearch (orx) and export the winning summary artifacts
orx up

# 4. Pin winning orx JSON metrics and raw CSV/figure artifacts onto S2-01
python3 cns/epic.py snapshot orx-run-best-metrics \
  --epic specs/EPIC_001_EXP \
  --from-file /path/to/orx-outputs/run_042/artifacts/metrics.json \
  --format json \
  --source "orx-run-042" \
  --card S2-01

python3 cns/epic.py snapshot orx-ablation-table \
  --epic specs/EPIC_001_EXP \
  --from-file /path/to/orx-outputs/run_042/artifacts/ablation.csv \
  --format raw \
  --source "orx-run-042" \
  --card S2-01

# 5. Verify tests, release, checkpoint, and check for stale paper claims
python3 cns/epic.py verify S2-01 --epic specs/EPIC_001_EXP -- python3 -m pytest -q
python3 cns/epic.py release S2-01 --agent lead-researcher --status done --note "Pinned orx-run-042 metrics" --epic specs/EPIC_001_EXP
python3 cns/epic.py checkpoint --epic specs/EPIC_001_EXP
python3 cns/epic.py stale --strict
```

Commit the pinned evidence snapshots and epic checkpoint cleanly when ready:

```sh
git add specs/EPIC_001_EXP
git commit -m "snapshot(research): pin winning orx-run-042 metrics and ablation table"
git push origin main
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Responsibility Matrix (`orx` vs. SwarmCNS)

| Responsibility | Owned by `orx` (`orx-swarm`) | Owned by SwarmCNS |
| :--- | :---: | :---: |
| **Literature search (alphaXiv / bioRxiv / PubMed)** | Yes | — *(links DOIs/URLs in `NOT-*` & `external_refs`)* |
| **Local SQL experiment tree & GPU cluster dispatch** | Yes | — |
| **Per-run `orx-swarm` exploration & hyperparameter sweeps** | Yes | — |
| **Git-versioned specs, hypotheses & append-only `DECISIONS.md`** | — | Yes |
| **SHA-256 snapshot pinning & stale paper-claim detection** | — | Yes |
| **Deterministic AutoResearch ratchets, Lean 4 proof swarms & theory graphs** | — | Yes *(opt-in `experiments`, `lean`, `theory`)* |
| **Multi-human signed Git refs, budgets & Emergency Pause** | — | Yes |

### IDE & Agent MCP Registration Reference

Because `orx` drives the same coding agents developers already run — **Antigravity**, **Claude Code**, **OpenAI Codex**, **Grok Build (Cursor)**, and **OpenCode** — configure SwarmCNS once per user environment:

| Client | Recommended Installation / Config Surface |
| :--- | :--- |
| **Antigravity** | Run `python3 scripts/install_plugin.py --target antigravity` or paste `--client antigravity` JSON into your user MCP config. |
| **Claude Code** | Run `python3 scripts/install_plugin.py --target claude` and merge `cns-mcp.snippet.json` into `~/.claude.json`. |
| **Grok Build (Cursor)** | Run `python3 scripts/install_plugin.py --target cursor` and merge `cns-mcp.snippet.json` into `~/.cursor/mcp.json`. |
| **OpenAI Codex** | Run `python3 scripts/install_plugin.py --target codex` and append `cns-mcp.snippet.toml` (`[mcp_servers.cns]`) to `~/.codex/config.toml`. |
| **OpenCode** | Register the `--client generic` `stdio` server block (`command: ~/.cns/bin/cns`, `args: ["--repo", "/path/to/research-repo", "mcp", "serve", "--profile", "cos"]`) in your OpenCode user config. |

### `epic.py snapshot` Provenance & Options Reference

GPU runs produce large checkpoints and ephemeral SQL trees that do not belong in Git. Instead, once an `orx` campaign identifies a winning run, pin its summary artifacts (`metrics.json`, evaluation tables, CSV extracts, or generated figures) into `<epic>/evidence/snapshots/` using `epic.py snapshot`.

`epic.py snapshot` computes the SHA-256 digest of the pinned artifact, writes a deterministic provenance sidecar (`<name>.snapshot.json`), and optionally attaches the snapshot path to a work card's `evidence:` and `evidence_hashes:` fields:

| Flag | Required | Description |
| :--- | :---: | :--- |
| `<name>` | Yes | Snapshot identifier (`1`–`96` characters matching `[A-Za-z0-9._-]`). |
| `--epic <DIR>` | Yes | Target epic directory where `evidence/snapshots/` lives. |
| `--from-file <PATH>` / `--stdin` | Yes *(one)* | Read bytes from a local file (outside or inside the repo) or standard input. |
| `--format raw\|json\|text\|md` | No | Normalization format (`raw` default for CSVs/plots; `json` pretty-prints with sorted keys). |
| `--source <URI_OR_LABEL>` | No | Provenance label or URI recorded in `<name>.snapshot.json` (for example `orx-run-042`). |
| `--card <ID>` | No | Attach the pinned snapshot path and SHA-256 hash directly to a work card. |
| `--json` | No | Emit machine-readable JSON containing `artifact_path`, `meta_path`, and `sha256`. |

### Automatic Stale-Claim Detection for Papers & Figures (`stale --strict`)

In active research groups, a training script changes or a newer `orx` run replaces an earlier baseline — yet old numbers and plots linger silently inside a paper draft. SwarmCNS closes that gap by combining `epic.py snapshot`, `epic.py stale --strict`, and `_cns/audit/claims.yaml`.

#### How Drift Detection Works

1. **Snapshot overwrite detection:** Whenever you re-run `epic.py snapshot orx-run-best-metrics ...` with outputs from a newer `orx` run, the pinned file's SHA-256 hash changes. Running `epic.py stale --strict` immediately flags every `done` card referencing that snapshot so downstream paper tables and figures cannot stay silently green.
2. **Claim-to-section SHA-256 binding (`_cns/audit/claims.yaml` + `audit_state.py`):** Bind quantitative manuscript claims (`established`, `conditional`, `open`, `refuted`, `superseded`) to exact Markdown sections and pinned snapshot files. When code, derivations, or pinned `orx` metrics change, `audit_state.py` detects the hash mismatch before publication.
3. **Hardened manuscript receipt chains (`paper_trail.py`):** For preprints and high-rigor submissions, pair snapshot pinning with `paper_trail.py` to separate technical, manuscript, and publication gates cleanly (see the [User Guide](../USER_GUIDE.md#3-optional-hardened-artifact-lifecycle)).

```sh
# Verify all pinned evidence hashes and claim freshness before drafting or publishing
python3 cns/epic.py stale --strict
python3 cns/epic.py validate --strict --epic specs/EPIC_001_EXP
python3 cns/audit_state.py lookup --epic specs/EPIC_001_EXP --query "ablation"
```

### Composing Optional Scientific Modules (`experiments`, `theory`, `lean`)

| Optional Module | What It Adds to a Scientific Swarm | Key Commands | Full Handbook |
| :--- | :--- | :--- | :--- |
| **`theory`** | Typed reasoning edges (`supersedes`, `supports`, `derives_from`, `refutes`, `contradicts`), `IDE-*`/`NOT-*` stages, and derived review signals (`contested`, `undermined`, `stale_premise`). | `modules/theory/relations.py relate \| contested \| chain` | [Research & Theory Handbook](RESEARCH_AND_THEORY_HANDBOOK.md) |
| **`experiments`** | Deterministic AutoResearch ratchets (`EXP-*`), locked `eval_script_sha256`, `greedy` or `beam` frontier archive, automatic discard rollback, and append-only `_cns/experiments/ledger.jsonl`. | `epic.py exp evaluate \| compare \| leaderboard` | [Experiments & AutoResearch Handbook](EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md) |
| **`lean`** | 5–100+ agent Lean 4 proof swarms (`LN-*`), frozen `*Defs.lean`/`*Stmt.lean` locks, axiom/anti-vacuity audits, dead-branch pruning, and Lakefile RCE protection. | `epic.py lean sync \| status \| prune \| audit` | [Lean 4 Proof Swarms Handbook](LEAN_PROOF_SWARMS_HANDBOOK.md) |

#### Recommended Split: Discovery → `orx` Sweep → Ratchet / Formal Proof

1. **Frame hypotheses in SwarmCNS (`theory`):** Record conjectures (`IDE-*`), literature notes (`NOT-*` linking arXiv/Zenodo DOIs), and fixed problem assumptions in `_cns/DECISIONS.md`.
2. **Explore at GPU scale in `orx`:** Run literature loops and cluster training sweeps with `orx` / `orx-swarm`, keeping raw checkpoints and local SQL trees outside Git.
3. **Pin & verify in SwarmCNS (`snapshot` + `experiments` + `lean`):** Pin winning metrics and figures via `epic.py snapshot`, lock deterministic benchmarks with `modules/experiments`, formalize mathematical claims with `modules/lean`, and verify claim freshness with `epic.py stale --strict`.

### Honest Operational Boundaries

- **Workflow completion (`status: done`) is never scientific truth:** A card marked `done` means the experiment ran and its artifact hash was pinned — never that a hypothesis was proven or ready for external publication. Scientific verdicts belong strictly in `_cns/audit/claims.yaml` or verified Lean 4 kernels (`epic.py lean audit --lake --strict`).
- **Keep large datasets and model weights out of Git:** Pin only compact summary JSONs, evaluation CSVs, and publication plots via `epic.py snapshot`. Store multi-gigabyte checkpoints and training corpora in object storage or your `orx` cluster workspace.
- **Zero-trust external code:** When reviewing another lab's repository or `lakefile.lean`, always inspect with `~/.cns/bin/cns verify-repo --strict --repo <path>` before opening an interactive IDE session.

### Troubleshooting

| Issue | Likely Cause | Fix |
| :--- | :--- | :--- |
| `cns verify-repo --strict` flags repo MCP config | `.mcp.json` or `.cursor/mcp.json` committed inside the research repository | Remove repo-local MCP config and register SwarmCNS in your user-global IDE config via `cns mcp config` |
| `stale --strict` fails after re-running `orx` | Newer `epic.py snapshot` updated the pinned metrics hash while downstream cards or claims stayed `done` | Re-verify affected figures, update `## History` and `_cns/audit/claims.yaml` bindings, and re-checkpoint |
| `orx` agent mutated SwarmCNS cards unexpectedly | Agent was configured with `--profile cos` instead of `--profile readonly` | Switch exploratory `orx` subagents to `--profile readonly` so only designated coordinator/researcher sessions write SwarmCNS state |

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Research & Theory Handbook](RESEARCH_AND_THEORY_HANDBOOK.md)** — `theory` module relations, `_cns/audit/claims.yaml`, and SHA-256 argument bindings.
- **[Experiments & AutoResearch Handbook](EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)** — `modules/experiments/`, locked eval scripts, and beam-archive ratchets.
- **[Large-Scale Lean 4 Proof Swarms Handbook](LEAN_PROOF_SWARMS_HANDBOOK.md)** — Interface-first proof DAGs, axiom audits, and Lakefile RCE checks.
- **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** — Setting up `--profile cos` and `--profile readonly` across IDEs and agent frameworks.
- **[IDE Plugins & GitHub Bridge Handbook](IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)** — Installing official SwarmCNS bundles for Antigravity, Claude Code, Cursor, and Codex.
- **[Security Policy](../../SECURITY.md)** — Zero-trust verification, supply-chain checks, and prompt-injection boundaries.

[↑ Back to Top](#table-of-contents)
