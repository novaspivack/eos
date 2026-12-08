# EOS OpenResearch & Scientific Swarms Handbook

Pair **EOS (Epic Operating System)** cleanly with [alphaXiv/OpenResearch](https://github.com/alphaXiv/OpenResearch) (`orx`), literature pipelines, and scientific compute loops so experiment results, paper claims, formal proofs, and multi-researcher decisions stay reproducible in Git. This handbook is written for computational scientists, ML researchers, and formal-methods leads running multi-agent research campaigns.

## Table of Contents

1. [Clean Layer Boundary: `orx` vs. EOS](#1-clean-layer-boundary-orx-vs-eos)
2. [Wiring EOS MCP (`cos` & `readonly`) Alongside `orx` Across IDEs](#2-wiring-eos-mcp-cos--readonly-alongside-orx-across-ides)
3. [Pinning Winning `orx` Run Outputs With `epic.py snapshot`](#3-pinning-winning-orx-run-outputs-with-epicpy-snapshot)
4. [Automatic Stale-Claim Detection for Papers & Figures (`stale --strict`)](#4-automatic-stale-claim-detection-for-papers--figures-stale---strict)
5. [Composing Optional Scientific Modules (`experiments`, `theory`, `lean`)](#5-composing-optional-scientific-modules-experiments-theory-lean)
6. [End-to-End Scientific Swarm Workflow](#6-end-to-end-scientific-swarm-workflow)
7. [Honest Operational Boundaries](#7-honest-operational-boundaries)
8. [Related Documentation](#8-related-documentation)

---

## 1. Clean Layer Boundary: `orx` vs. EOS

Research stacks break down when two orchestration tools fight over the same job. **OpenResearch (`orx`)** and **EOS** operate at complementary layers with zero overlap:

- **`orx` owns inner-loop experimentation and literature search:** `orx` excels at querying alphaXiv, bioRxiv, and PubMed, managing local SQL experiment trees, dispatching GPU jobs across Slurm, Kubernetes, Modal, Ray, or Hugging Face Jobs, and running per-run `orx-swarm` worktrees.
- **EOS owns outer-loop Git memory, evidence provenance, and multi-human governance:** EOS tracks Git-versioned project specs, append-only scientific and architectural rulings (`_eos/DECISIONS.md`), SHA-256 hash-bound evidence snapshots (`epic.py snapshot` + `epic.py stale --strict`), claim registries (`_eos/audit/claims.yaml`), optional AutoResearch/Lean/theory modules, and signed multi-human coordination.

| Responsibility | Owned by `orx` (`orx-swarm`) | Owned by EOS |
| :--- | :---: | :---: |
| **Literature search (alphaXiv / bioRxiv / PubMed)** | Yes | — *(links DOIs/URLs in `NOT-*` & `external_refs`)* |
| **Local SQL experiment tree & GPU cluster dispatch** | Yes | — |
| **Per-run `orx-swarm` exploration & hyperparameter sweeps** | Yes | — |
| **Git-versioned specs, hypotheses & append-only `DECISIONS.md`** | — | Yes |
| **SHA-256 snapshot pinning & stale paper-claim detection** | — | Yes |
| **Deterministic AutoResearch ratchets, Lean 4 proof swarms & theory graphs** | — | Yes *(opt-in `experiments`, `lean`, `theory`)* |
| **Multi-human signed Git refs, budgets & Emergency Pause** | — | Yes |

Because `orx`'s Director manages its own local experiment tree and agent delegation internally, EOS integrates cleanly alongside it over **MCP (`cos` or `readonly`)** and **`epic.py snapshot`** without competing against `orx-swarm`.

[↑ Back to Top](#table-of-contents)

---

## 2. Wiring EOS MCP (`cos` & `readonly`) Alongside `orx` Across IDEs

Because `orx` drives the same coding agents developers already run — **Antigravity**, **Claude Code**, **OpenAI Codex**, **Grok Build (Cursor)**, and **OpenCode** — wiring EOS takes one Global Trusted CLI install plus a single user-level MCP registration per repository.

### Step 1: Install the Global Trusted CLI (`~/.eos/bin/eos`)

```sh
# Install ~/.eos/trusted/ (0444) and ~/.eos/bin/eos once per workstation
python3 /path/to/eos/scripts/install_global.py
```

### Step 2: Register EOS MCP (`--profile cos` or `--profile readonly`)

Use `--profile cos` when your research assistant should record cards, log `OWNER_INBOX` questions, post board updates, and trigger checkpoints. Use `--profile readonly` when an exploratory `orx` agent should only inspect decisions, ready queues, and evidence freshness without mutating EOS state.

```sh
# Antigravity, Claude Code, or Cursor (Grok Build) — generate user-level mcpServers JSON
~/.eos/bin/eos mcp config --repo /path/to/research-repo --profile cos --client antigravity
~/.eos/bin/eos mcp config --repo /path/to/research-repo --profile cos --client claude
~/.eos/bin/eos mcp config --repo /path/to/research-repo --profile cos --client cursor

# OpenCode or custom stdio MCP clients — generate generic mcpServers JSON
~/.eos/bin/eos mcp config --repo /path/to/research-repo --profile readonly --client generic
```

| Client | Recommended Installation / Config Surface |
| :--- | :--- |
| **Antigravity** | Run `python3 scripts/install_plugin.py --target antigravity` or paste `--client antigravity` JSON into your user MCP config. |
| **Claude Code** | Run `python3 scripts/install_plugin.py --target claude` and merge `eos-mcp.snippet.json` into `~/.claude.json`. |
| **Grok Build (Cursor)** | Run `python3 scripts/install_plugin.py --target cursor` and merge `eos-mcp.snippet.json` into `~/.cursor/mcp.json`. |
| **OpenAI Codex** | Run `python3 scripts/install_plugin.py --target codex` and append `eos-mcp.snippet.toml` (`[mcp_servers.eos]`) to `~/.codex/config.toml`. |
| **OpenCode** | Register the `--client generic` `stdio` server block (`command: ~/.eos/bin/eos`, `args: ["--repo", "/path/to/research-repo", "mcp", "serve", "--profile", "cos"]`) in your OpenCode user config. |

> [!TIP]
> **Keep MCP config user-global:** Never commit `.mcp.json` or `.cursor/mcp.json` inside a shared research repository — `eos verify-repo --strict` flags repo-local MCP files as untrusted execution surfaces.

[↑ Back to Top](#table-of-contents)

---

## 3. Pinning Winning `orx` Run Outputs With `epic.py snapshot`

GPU runs produce large checkpoints and ephemeral SQL trees that do not belong in Git. Instead, once an `orx` campaign identifies a winning run, pin its summary artifacts (`metrics.json`, evaluation tables, CSV extracts, or generated figures) into `<epic>/evidence/snapshots/` using `epic.py snapshot`.

`epic.py snapshot` computes the SHA-256 digest of the pinned artifact, writes a deterministic provenance sidecar (`<name>.snapshot.json`), and optionally attaches the snapshot path to a work card's `evidence:` and `evidence_hashes:` fields:

```sh
# 1. Pin a winning orx JSON metrics summary onto card S2-01
python3 eos/epic.py snapshot orx-run-best-metrics \
  --epic specs/EPIC_001_EXP \
  --from-file /path/to/orx-outputs/run_042/artifacts/metrics.json \
  --format json \
  --source "orx-run-042" \
  --card S2-01

# 2. Pin a raw CSV table or PNG figure with zero reformatting (--format raw)
python3 eos/epic.py snapshot orx-ablation-table \
  --epic specs/EPIC_001_EXP \
  --from-file /path/to/orx-outputs/run_042/artifacts/ablation.csv \
  --format raw \
  --source "orx-run-042" \
  --card S2-01

# 3. Commit the pinned evidence snapshots and checkpoint the epic
python3 eos/epic.py checkpoint --epic specs/EPIC_001_EXP
git add specs/EPIC_001_EXP
git commit -m "snapshot(research): pin winning orx-run-042 metrics and ablation table"
git push origin main
```

### `epic.py snapshot` Options Reference

| Flag | Required | Description |
| :--- | :---: | :--- |
| `<name>` | Yes | Snapshot identifier (`1`–`96` characters matching `[A-Za-z0-9._-]`). |
| `--epic <DIR>` | Yes | Target epic directory where `evidence/snapshots/` lives. |
| `--from-file <PATH>` / `--stdin` | Yes *(one)* | Read bytes from a local file (outside or inside the repo) or standard input. |
| `--format raw\|json\|text\|md` | No | Normalization format (`raw` default for CSVs/plots; `json` pretty-prints with sorted keys). |
| `--source <URI_OR_LABEL>` | No | Provenance label or URI recorded in `<name>.snapshot.json` (for example `orx-run-042`). |
| `--card <ID>` | No | Attach the pinned snapshot path and SHA-256 hash directly to a work card. |
| `--json` | No | Emit machine-readable JSON containing `artifact_path`, `meta_path`, and `sha256`. |

[↑ Back to Top](#table-of-contents)

---

## 4. Automatic Stale-Claim Detection for Papers & Figures (`stale --strict`)

In active research groups, a training script changes or a newer `orx` run replaces an earlier baseline — yet old numbers and plots linger silently inside a paper draft. EOS closes that gap by combining `epic.py snapshot`, `epic.py stale --strict`, and `_eos/audit/claims.yaml`.

### How Drift Detection Works

1. **Snapshot overwrite detection:** Whenever you re-run `epic.py snapshot orx-run-best-metrics ...` with outputs from a newer `orx` run, the pinned file's SHA-256 hash changes. Running `epic.py stale --strict` immediately flags every `done` card referencing that snapshot so downstream paper tables and figures cannot stay silently green.
2. **Claim-to-section SHA-256 binding (`_eos/audit/claims.yaml` + `audit_state.py`):** Bind quantitative manuscript claims (`established`, `conditional`, `open`, `refuted`, `superseded`) to exact Markdown sections and pinned snapshot files. When code, derivations, or pinned `orx` metrics change, `audit_state.py` detects the hash mismatch before publication.
3. **Hardened manuscript receipt chains (`paper_trail.py`):** For preprints and high-rigor submissions, pair snapshot pinning with `paper_trail.py` to separate technical, manuscript, and publication gates cleanly (see the [User Guide](../USER_GUIDE.md#3-optional-hardened-artifact-lifecycle)).

```sh
# Verify all pinned evidence hashes and claim freshness before drafting or publishing
python3 eos/epic.py stale --strict
python3 eos/epic.py validate --strict --epic specs/EPIC_001_EXP
python3 eos/audit_state.py lookup --epic specs/EPIC_001_EXP --query "ablation"
```

[↑ Back to Top](#table-of-contents)

---

## 5. Composing Optional Scientific Modules (`experiments`, `theory`, `lean`)

Depending on your research programme, combine EOS's core evidence engine with one or more optional, zero-dependency domain modules:

```sh
# Install only the scientific modules your repository actually uses
python3 /path/to/eos/scripts/install.py \
  --destination /path/to/research-repo \
  --upgrade \
  --with-module theory \
  --with-module experiments \
  --with-module lean
```

| Optional Module | What It Adds to a Scientific Swarm | Key Commands | Full Handbook |
| :--- | :--- | :--- | :--- |
| **`theory`** | Typed reasoning edges (`supersedes`, `supports`, `derives_from`, `refutes`, `contradicts`), `IDE-*`/`NOT-*` stages, and derived review signals (`contested`, `undermined`, `stale_premise`). | `modules/theory/relations.py relate \| contested \| chain` | [Research & Theory Handbook](RESEARCH_AND_THEORY_HANDBOOK.md) |
| **`experiments`** | Deterministic AutoResearch ratchets (`EXP-*`), locked `eval_script_sha256`, `greedy` or `beam` frontier archive, automatic discard rollback, and append-only `_eos/experiments/ledger.jsonl`. | `epic.py exp evaluate \| compare \| leaderboard` | [Experiments & AutoResearch Handbook](EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md) |
| **`lean`** | 5–100+ agent Lean 4 proof swarms (`LN-*`), frozen `*Defs.lean`/`*Stmt.lean` locks, axiom/anti-vacuity audits, dead-branch pruning, and Lakefile RCE protection. | `epic.py lean sync \| status \| prune \| audit` | [Lean 4 Proof Swarms Handbook](LEAN_PROOF_SWARMS_HANDBOOK.md) |

### Recommended Split: Discovery → `orx` Sweep → Ratchet / Formal Proof

1. **Frame hypotheses in EOS (`theory`):** Record conjectures (`IDE-*`), literature notes (`NOT-*` linking arXiv/Zenodo DOIs), and fixed problem assumptions in `_eos/DECISIONS.md`.
2. **Explore at GPU scale in `orx`:** Run literature loops and cluster training sweeps with `orx` / `orx-swarm`, keeping raw checkpoints and local SQL trees outside Git.
3. **Pin & verify in EOS (`snapshot` + `experiments` + `lean`):** Pin winning metrics and figures via `epic.py snapshot`, lock deterministic benchmarks with `modules/experiments`, formalize mathematical claims with `modules/lean`, and verify claim freshness with `epic.py stale --strict`.

[↑ Back to Top](#table-of-contents)

---

## 6. End-to-End Scientific Swarm Workflow

Use this concise sequence when running `orx` alongside EOS in a multi-researcher or multi-agent repository:

```sh
# 1. Start from live EOS state (decisions, ready cards, and strict repo integrity)
~/.eos/bin/eos verify-repo --strict --repo /path/to/research-repo
python3 eos/epic.py ready --epic specs/EPIC_001_EXP

# 2. Claim the research card and record fixed experimental assumptions in DECISIONS.md
python3 eos/epic.py claim S2-01 --agent lead-researcher --epic specs/EPIC_001_EXP --owns-paths paper/results.md

# 3. Run GPU sweeps in OpenResearch (orx) and export the winning summary artifacts
orx up

# 4. Pin winning orx artifacts into EOS, verify, release, and check for stale paper claims
python3 eos/epic.py snapshot orx-eval-summary --epic specs/EPIC_001_EXP --from-file /path/to/orx-outputs/metrics.json --format json --source "orx-best" --card S2-01
python3 eos/epic.py verify S2-01 --epic specs/EPIC_001_EXP -- python3 -m pytest -q
python3 eos/epic.py release S2-01 --agent lead-researcher --status done --note "Pinned orx-best metrics" --epic specs/EPIC_001_EXP
python3 eos/epic.py checkpoint --epic specs/EPIC_001_EXP
python3 eos/epic.py stale --strict
```

[↑ Back to Top](#table-of-contents)

---

## 7. Honest Operational Boundaries

- **Workflow completion (`status: done`) is never scientific truth:** A card marked `done` means the experiment ran and its artifact hash was pinned — never that a hypothesis was proven or ready for external publication. Scientific verdicts belong strictly in `_eos/audit/claims.yaml` or verified Lean 4 kernels (`epic.py lean audit --lake --strict`).
- **Keep large datasets and model weights out of Git:** Pin only compact summary JSONs, evaluation CSVs, and publication plots via `epic.py snapshot`. Store multi-gigabyte checkpoints and training corpora in object storage or your `orx` cluster workspace.
- **Zero-trust external code:** When reviewing another lab's repository or `lakefile.lean`, always inspect with `~/.eos/bin/eos verify-repo --strict --repo <path>` before opening an interactive IDE session.

[↑ Back to Top](#table-of-contents)

---

## 8. Related Documentation

- **[Research & Theory Handbook](RESEARCH_AND_THEORY_HANDBOOK.md)** — `theory` module relations, `_eos/audit/claims.yaml`, and SHA-256 argument bindings.
- **[Experiments & AutoResearch Handbook](EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)** — `modules/experiments/`, locked eval scripts, and beam-archive ratchets.
- **[Large-Scale Lean 4 Proof Swarms Handbook](LEAN_PROOF_SWARMS_HANDBOOK.md)** — Interface-first proof DAGs, axiom audits, and Lakefile RCE checks.
- **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** — Setting up `--profile cos` and `--profile readonly` across IDEs and agent frameworks.
- **[IDE Plugins & GitHub Bridge Handbook](IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)** — Installing official EOS bundles for Antigravity, Claude Code, Cursor, and Codex.
- **[Security Policy](../../SECURITY.md)** — Zero-trust verification, supply-chain checks, and prompt-injection boundaries.

[↑ Back to Top](#table-of-contents)
