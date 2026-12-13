# SwarmCNS™ Optional Modules

Optional modules add specialized domain capabilities—such as theoretical research tracking, Lean 4 proof swarms, AutoResearch loops, release gates, or CRM outreach—without adding bloat to ordinary software repositories. Every module is **off by default**, zero-dependency (Python 3.10+ stdlib and `PyYAML` only), and strictly isolated from core SwarmCNS unless explicitly installed.

## Table of Contents

1. [Available Optional Modules](#available-optional-modules)
2. [Module Capabilities & Reference](#module-capabilities--reference)
3. [Install, Enable & Sync Modules](#install-enable--sync-modules)
4. [How Core SwarmCNS Calls a Module](#how-core-swarmcns-calls-a-module)
5. [Adding a New Module to SwarmCNS](#adding-a-new-module-to-swarmcns)

---

## Available Optional Modules

A plain SwarmCNS install or upgrade never copies optional modules, and default agent rules never mention them. When a module is off, core SwarmCNS never imports it, so validation, rendering, and the Dashboard behave identically to a core-only setup.

| Module | Install When | Not For | Rulebook & Handbook |
| :--- | :--- | :--- | :--- |
| **`theory`** | Your repo does theoretical reasoning alone or alongside code (math, physics, model building, proofs). | Code-only repositories | [THEORY_RULES.md](theory/THEORY_RULES.md) · [Handbook](../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md) |
| **`experiments`** | Your repo runs deterministic benchmark or Karpathy-style AutoResearch loops (ML loss, `sorry` burndown, SymPy residuals, constructive bounds). | Open-ended theorizing without a deterministic oracle, or subjective LLM-as-judge scores | [EXPERIMENTS_RULES.md](experiments/EXPERIMENTS_RULES.md) · [Handbook](../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md) |
| **`releases`** | Your repo cuts versioned releases, enforces pre-release gates, generates changelogs, or tracks incidents and postmortems. | Early prototypes without versioned releases or incident records | [RELEASES_RULES.md](releases/RELEASES_RULES.md) · [Handbook](../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md) |
| **`lean`** | Your repo runs a 5–100+ agent Lean 4 formalization or proof swarm. | Code-only repositories without Lean 4 theorems | [LEAN_RULES.md](lean/LEAN_RULES.md) · [Handbook](../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) |
| **`ops`** | Your repo runs founder/team CRM, outreach cadences, Chief of Staff overdue radar, or strict PII-commit guards. | Repositories with no outreach or CRM workflows | [OPS_RULES.md](ops/OPS_RULES.md) · [Handbook](../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md) |
| **`github_bridge`** | Your repo syncs labeled GitHub Issues into SwarmCNS cards and posts PR verification receipt summaries. | Repositories not using GitHub Issues or PR summaries | [GITHUB_BRIDGE_RULES.md](github_bridge/GITHUB_BRIDGE_RULES.md) · [Handbook](../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) |
| **`trackers`** | Your repo syncs filtered active working sets from Jira, Linear, Trello, Notion, Salesforce/HubSpot CRM, or custom JSON and exports verification receipts. | Repositories without external issue trackers/CRMs, or full database mirroring | [TRACKERS_RULES.md](trackers/TRACKERS_RULES.md) · [Handbook](../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md) |
| **`autopilot`** | Your repo enables local, bounded `eos dispatch` Autopilot execution over ready cards in isolated sibling Git worktrees with `<= 5s` watchdog termination and budget pacing. | Repositories using only interactive IDE chats or manual card execution | [AUTOPILOT_RULES.md](autopilot/AUTOPILOT_RULES.md) · [Handbook](../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) |

All eight official `KNOWN_MODULES` (`theory`, `lean`, `experiments`, `releases`, `ops`, `github_bridge`, `trackers`, and `autopilot`) ship in `modules/` and stay dormant until enabled with `--with-module`.

### `autopilot` — Opt-In Local Dispatcher, Declarative Runners & `<= 5s` Watchdog

- **Opt-in & dormant by default:** Enables `epic.py dispatch` without changing core SwarmCNS behavior when disabled (`framework/` never imports `modules/autopilot/`).
- **Layer-1 clamped execution:** Every dispatch passes `evaluate_autopilot_dispatch_gate()`, monotonic `basic`/`engineer` capability clamping from `master_policy.yaml`, Green/Amber/Orange/Red budget pacing, isolated `cns_worktree` lifecycles, scrubbed `FORBIDDEN_CREDENTIAL_ENVS` (`validate_runner_argv` blocking `git push`/`--no-verify`/`rm -rf`), `<= 5s` `os.killpg` watchdog cleanup, `eos rewind` archive-before-reset on failures, and symmetric `ResultsLedger` logging.

```sh
# Preview dispatch gates and run one bounded engineer-profile pass
python3 eos/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json
python3 eos/epic.py dispatch --epic specs/EPIC_001_APP --once --profile engineer --runner mock --json
```

[↑ Back to Top](#table-of-contents)

---

## Module Capabilities & Reference

Each module registers its own stages, typed card fields, validation checks, and CLI subcommands cleanly without modifying core `framework/` files.

### `theory` — Theoretical Reasoning & Claim Graphs

- **Purpose & stages:** Adds structured homes for hypotheses, open questions, notes, proofs, refutations, and findings.
- **Validated relations:** Supports five typed graph edges (`supersedes`, `supports`, `derives_from`, `refutes`, `contradicts`) with automated validation and derived review signals (`contested`, `undermined`, `stale_premise`).
- **CLI tool (`relations.py`):** Exposes `latest`, `chain`, `heads`, `contested`, `show`, `relate`, and `validate`.

```sh
# Record a derivation link and check for contested claims
python3 eos/modules/theory/relations.py relate S2-L2 derives_from S2-L1 --epic specs/EPIC_001_THY --note "uses Lemma 1"
python3 eos/modules/theory/relations.py contested
```

### `experiments` — Deterministic AutoResearch & Eval Ratchets

- **Stages & ledger:** Adds the `EXP-*` stage, typed `CARD_SCHEMA`, and an append-only `_eos/experiments/ledger.jsonl`.
- **CLI subcommands:** Registers `epic.py exp evaluate`, `epic.py exp compare`, and `epic.py exp leaderboard`.
- **Anti-Goodhart & recovery guards:** Verifies locked `eval_script_sha256` hashes, supports `greedy` and `beam` (`beam_keep`) selection strategies, restores `editable_paths` non-destructively when discarding regressions, and emits anti-Goodhart warnings.

```sh
# Evaluate Wave 1 candidates with beam search and inspect the leaderboard
python3 eos/epic.py exp evaluate --epic specs/EPIC_002_EXP --wave 1 --strategy beam --beam-width 3
python3 eos/epic.py exp leaderboard --epic specs/EPIC_002_EXP
```

### `releases` — Release Trains & Blameless Postmortems

- **Stages & schema:** Adds `REL-*` and `INC-*` stages alongside typed `CARD_SCHEMA` fields.
- **CLI subcommands:** Registers `epic.py rel draft`, `epic.py rel gate-check`, and `epic.py rel postmortem` (preserving core `epic.py release` for card completion).
- **Mandatory release gates:** Blocks `REL-*` cards from moving to `done` if any `depends_on` predecessor is unresolved, any `P0`/`P1` `BUG-*` card is open, any `SEV0`/`SEV1` `INC-*` incident is open, or `rollback_plan` is missing.

```sh
# Check release readiness gates and draft release notes
python3 eos/epic.py rel gate-check REL-01 --epic specs/EPIC_001_REL
python3 eos/epic.py rel draft --tag v1.2.0 --epic specs/EPIC_001_REL
```

### `lean` — Parallel Lean 4 Proof Swarms

- **Stages & 2-stage workflow:** Adds the `LN-*` stage, typed `CARD_SCHEMA`, comment/raw-string-safe lexical import and declaration DAG extraction, and 2-stage `lean-sorry-fill` → `lean-audit` card sync.
- **CLI subcommands:** Registers `epic.py lean sync`, `epic.py lean audit`, `epic.py lean status`, and `epic.py lean prune`.
- **Soundness & supply-chain guards:** Enforces frozen `*Defs.lean`, `*Stmt.lean`, and `lean.locked_paths` human `D-*` decision locks, checks for guillemet/csimp/cheat/vacuity shortcuts and forbidden `#print axioms`, prunes dead branches non-destructively, and scans Lakefiles for RCE traps ([SECURITY.md](../SECURITY.md)).

```sh
# Sync Lean 4 goals into LN-* cards and run strict soundness auditing
python3 eos/epic.py lean sync --epic specs/EPIC_001_PRV --lean-root src --goals TheoremA
python3 eos/epic.py lean status --epic specs/EPIC_001_PRV
python3 eos/epic.py lean audit --epic specs/EPIC_001_PRV --strict
```

### `ops` — CRM, Outreach Cadences & PII Protection

- **Stages & schema:** Adds typed `cadence_days` and `pii_redacted` schema fields on `CRM-*` cards.
- **CLI & MCP integration:** Registers `epic.py ops due`, `epic.py ops touch`, and `epic.py ops pii-scan`, plus read-tier MCP tool `cns_ops_due` (excluding private streams and redacting PII in `readonly` profile).
- **Hard PII/secret guard:** Both `epic.py validate` and `scripts/check_cns_invariants.py` block unredacted PII or secrets from being committed in Git-tracked `CRM-*` cards.

```sh
# List overdue outreach items and scan CRM cards for unredacted PII
python3 eos/epic.py ops due
python3 eos/epic.py ops pii-scan --strict
```

### `github_bridge` — GitHub Issues & PR Two-Way Bridge

- **Offline-deterministic CLI (`epic.py gh`):** Registers `epic.py gh import-issue`, `epic.py gh format-pr-comment`, `epic.py gh check-pr`, and `epic.py gh sync-plan` operating strictly on local/stdin JSON payloads (zero network module imports in core). Note that core SwarmCNS also includes standalone `epic.py check-pr` so repositories without `github_bridge` enabled can enforce PR Proof Packets.
- **Idempotency & prompt-injection fencing:** Deduplicates imported GitHub Issues by canonical `html_url` in `external_refs`, marks cards `created_by: external-github-issue` (never auto-approved in `multi_user` mode), and fences untrusted issue text inside `<untrusted_external>`.
- **GitHub Actions pairing:** Pairs with [examples/ci/cns-github-bridge.yml](../examples/ci/cns-github-bridge.yml) for least-privilege, branch-serialized issue imports and idempotent PR verification comments (`<!-- eos-pr-summary -->`).

```sh
# Import a GitHub Issue JSON payload idempotently and format a PR verification comment
python3 eos/epic.py gh import-issue --epic specs/EPIC_001_APP --from-file issue.json --dry-run
python3 eos/epic.py gh format-pr-comment --epic specs/EPIC_001_APP --cards S1-01,S1-02
```

### `trackers` — Selective Tracker & CRM Working-Set Bridge

- **Zero-network offline CLI (`epic.py sync`):** Registers `epic.py sync plan`, `epic.py sync import`, and `epic.py sync export-status` across **6 tracker/CRM providers** (`jira` including ADF, `linear`, `trello`, `notion`, `salesforce`, and `generic`) plus **3 observability intake providers** (`sentry`, `datadog`, and `ci-log` via `modules/trackers/observability.py`), reading strictly from `--from-file` or `--stdin` with zero network module imports (AST-enforced).
- **Anti-bloat, secret scrubbing & zero-trust guardrails (`evaluate_tracker_import_gate`):** Enforces hard batch caps (`--limit 25` default, `100` max), `<= 4096`-character thin-card projection (ignoring comments and attachments), `<untrusted_external>` prompt-injection fencing with reserved-heading neutralization + `created_by: external-sync`, idempotent `external_refs` / `<provider>:<external_id>` dedup, DSN/cookie/auth-header/stack-trace scrubbing + scrubbed `eos snapshot` pinning on observability bug cards (`BUG-*`), and fail-closed PII/secret blocking (public tracked streams deny raw PII/secrets; private gitignored streams require explicit `--allow-pii-private`).
- **Compact receipt export:** `epic.py sync export-status` emits a compact Markdown table and JSON report citing `external_refs`, card `status`, SHA-256 `evidence_hashes`, and `epic.py verify` PASS/FAIL exit-code receipts.

```sh
# Preview, import, and export receipts for a filtered Jira working set
python3 eos/epic.py sync plan --provider jira --epic specs/EPIC_001_APP --from-file jira-working-set.json --limit 25
python3 eos/epic.py sync import --provider jira --epic specs/EPIC_001_APP --from-file jira-working-set.json --limit 25
python3 eos/epic.py sync export-status --provider jira --epic specs/EPIC_001_APP --json
```

### `autopilot` — Opt-In Local Dispatcher, Declarative Runners & `<= 5s` Watchdog

- **Opt-in & dormant by default:** Enables `epic.py dispatch` without changing core SwarmCNS behavior when disabled (`framework/` never imports `modules/autopilot/`).
- **Layer-1 clamped execution:** Every dispatch passes `evaluate_autopilot_dispatch_gate()`, monotonic `basic`/`engineer` capability clamping from `master_policy.yaml`, Green/Amber/Orange/Red budget pacing, isolated `cns_worktree` lifecycles, scrubbed `FORBIDDEN_CREDENTIAL_ENVS` (`validate_runner_argv` blocking `git push`/`--no-verify`/`rm -rf`), `<= 5s` `os.killpg` watchdog cleanup, `eos rewind` archive-before-reset on failures, and symmetric `ResultsLedger` logging.

```sh
# Preview dispatch gates and run one bounded engineer-profile pass
python3 eos/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json
python3 eos/epic.py dispatch --epic specs/EPIC_001_APP --once --profile engineer --runner mock --json
```

[↑ Back to Top](#table-of-contents)

---

## Install, Enable & Sync Modules

Use `--with-module <name>` during a fresh install or an `--upgrade` to enable one or more modules. Once installed, plain `--upgrade` runs automatically keep already-installed modules updated without adding new ones.

```sh
# 1. Fresh install with one or more optional modules
python3 scripts/install.py --destination /path/to/repo --with-module theory --with-module experiments

# 2. Add optional modules to an existing SwarmCNS installation
python3 scripts/install.py --destination /path/to/repo --upgrade --with-module releases --with-module ops

# 3. Refresh all already-installed modules later (adds no new modules)
python3 scripts/install.py --destination /path/to/repo --upgrade
```

Passing `--with-module` performs three actions atomically:

- **Copies module files:** Installs `modules/<name>/` (rules and tools) into `<repo>/eos/modules/<name>/`.
- **Updates config cleanly:** Adds `<name>` to the `modules:` list in `<repo>/eos/cns_repo_config.yaml` without changing any other lines.
- **Prints rule pointers:** Prints the one-line rule pointer to add to your repository's agent instructions (and appends it to `AGENTS.eos.example.md` on fresh installs, never modifying `AGENTS.md`).

For untrusted or multi-user workflows, running `scripts/install_global.py` also installs all official `modules/*` into read-only (`0444`) `~/.eos/trusted/modules/` and pins every file's SHA-256 digest inside `~/.eos/trusted/OFFICIAL_MANIFEST.json`. See the [Installation Guide](../docs/INSTALLATION.md) for full setup instructions.

[↑ Back to Top](#table-of-contents)

---

## How Core SwarmCNS Calls a Module

At runtime, `cns_config.module_hooks_by_name()` imports `<eos>/modules/<name>/hooks.py` for each module listed in `cns_repo_config.yaml`. Loaded hook modules are cached by `(resolved_dir, name)` to preserve multi-repo isolation; when `CNS_TRUSTED_RUNTIME=1` is active, modules load exclusively from `~/.eos/trusted/modules/<name>/` after SHA-256 verification.

If a module is listed in `cns_repo_config.yaml` but missing from disk, validation fails immediately with an error naming the exact install command.

| Hook Attribute / Function | Purpose |
| :--- | :--- |
| `CARD_SCHEMA` / `CARD_KEYS` | Declares typed card front-matter fields (`str`, `int`, `float`, `bool`, `list[str]`, `date`, `enum:...`) or legacy `CARD_KEYS`. |
| `EXTRA_STAGES` / `EXTRA_LEDGER_STAGES` | Registers dynamic stage prefixes added to `card_id_re()`, `moved_to_re()`, and `CARD_ID_REF_RE`. |
| `validate(epic, cards, report)` | Runs module-specific validation checks at the end of `epic.py validate` and `epic.py checkpoint`. |
| `register_cli(subparsers, common_parent)` | Registers `epic.py <cmd> ...` subcommands onto the core CLI parser. |
| `card_kg_edges` / `claim_kg_edges` | Contributes domain-specific Knowledge Graph edges for Dashboard visualization. |
| `site_snapshot(repo_root)` | Returns a JSON-primitive projection stored under `snapshot["modules"][name]` (plus legacy `snapshot["reasoning"]` for `theory`). |

[↑ Back to Top](#table-of-contents)

---

## Adding a New Module to SwarmCNS

Follow the [Custom Modules Development Handbook](../docs/handbooks/CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) when building a new domain module for SwarmCNS:

1. **Create the module directory:** Add `modules/<name>/` containing `hooks.py`, supporting CLI/validation tools, and a `<NAME>_RULES.md` file explaining when to install it and when not to.
2. **Register the module:** Add it to `KNOWN_MODULES` in `framework/cns_config.py`, `MODULE_POINTERS` in `scripts/install.py`, and the overview table at the top of this file.
3. **Preserve stdlib & isolation invariants:** Keep `modules/<name>/` strictly Python stdlib, `PyYAML`, and core `framework/` only (never import sibling modules).
4. **Add tests and verify:** Add tests proving repositories without the module behave identically and repositories with it pass all checks, then record results in [docs/VERIFICATION.md](../docs/VERIFICATION.md).

```sh
# Verify AST isolation invariants and run the full test suite
python3 scripts/check_cns_invariants.py
python3 -m pytest -q
```

[↑ Back to Top](#table-of-contents)
