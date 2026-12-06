# EOS Optional Modules

Optional modules add capabilities that only some repositories need. They are
**off by default**: a plain install or upgrade never copies them, the default
agent rules do not mention their content, and with a module off the core never
imports it, so validation, rendering and the dashboard behave exactly as without
it.

| Module | Install it when | Not for | Provides |
| :--- | :--- | :--- | :--- |
| [`theory`](theory/THEORY_RULES.md) | the repo does theoretical reasoning, alone or alongside code (research, mathematics, physics, model building, proofs), or a user asks for that kind of work and agrees to install it | code-only repositories | homes for hypotheses, open questions, notes, proofs, refutations and findings; relations `supersedes`, `supports`, `derives_from`, `refutes`, `contradicts` with validation; `relations.py latest / chain / heads / contested / show / relate / validate` |
| [`experiments`](experiments/EXPERIMENTS_RULES.md) | the repo runs deterministic benchmark or Karpathy-style AutoResearch loops (ML validation loss, Lean 4 `sorry` burndown, extremal math/counterexamples, SymPy/physics residuals, constructive bounds) | open-ended conceptual theorizing without a deterministic oracle, or subjective LLM-as-judge scores | `EXP-*` stage and typed `CARD_SCHEMA`, append-only `_eos/experiments/ledger.jsonl`, `epic.py exp evaluate \| compare \| leaderboard`, locked `eval_script_sha256` verification, `greedy` and `beam` (`beam_keep`) strategies, non-destructive `editable_paths` discard restoration, anti-Goodhart warnings |
| [`releases`](releases/RELEASES_RULES.md) | the repo cuts versioned releases, enforces pre-release gates, generates changelogs from completed cards, or tracks incidents and blameless postmortems | early prototypes without versioned releases or incident records | `REL-*` and `INC-*` stages, typed `CARD_SCHEMA`, `epic.py rel draft \| gate-check \| postmortem` (preserving core `epic.py release`), mandatory release gates blocking `REL-*` `done` on unresolved `depends_on`, open `P0`/`P1` `BUG-*`, open `SEV0`/`SEV1` `INC-*`, or missing `rollback_plan` |
| [`lean`](lean/LEAN_RULES.md) | the repo runs a 5–100+ agent Lean 4 formalization or proof swarm | code-only repos without Lean 4 theorems | `LN-*` stage and typed `CARD_SCHEMA`, comment/raw-string-safe lexical import & declaration DAG, 2-stage `lean-sorry-fill` → `lean-audit` card sync, `epic.py lean sync \| audit \| status \| prune`, frozen `*Defs.lean`/`*Stmt.lean`/`lean.locked_paths` `D-*` locks, guillemet/csimp/cheat/vacuity & `#print axioms` auditor, non-destructive dead-branch pruning, Lakefile RCE trap scanner |
| [`ops`](ops/OPS_RULES.md) | the repo runs founder/team CRM, partner/investor/press outreach cadences, Chief of Staff overdue radar, or strict PII-commit protection on public/shared repos | repositories with no outreach or CRM workflows | typed `cadence_days` and `pii_redacted` schema fields on `CRM-*` cards, `epic.py ops due \| touch \| pii-scan`, read-tier MCP `eos_ops_due` (private-excluding & PII-redacted in `readonly`), and a hard PII/secret commit guard enforced by `validate` and `check_eos_invariants.py` |

*(All five official `KNOWN_MODULES` — `theory`, `lean`, `experiments`, `releases`, and `ops` — are shipped and off by default unless enabled with `--with-module <name>`.)*

## Install, enable and sync

```sh
# fresh install with one or more modules
python scripts/install.py --destination /path/to/repo --with-module theory --with-module experiments

# add modules to an existing installation
python scripts/install.py --destination /path/to/repo --upgrade --with-module releases --with-module ops

# later: refresh every module already installed (adds none)
python scripts/install.py --destination /path/to/repo --upgrade
```

`--with-module` does three things together: copies `modules/<name>/` (rules and
tools) to `<repo>/eos/modules/<name>/`, adds `<name>` to the `modules:` list of
`<repo>/eos/eos_repo_config.yaml` (no other line changes), and prints the one
line to add to the repo's agent instructions. On a fresh install that line is
also appended to `AGENTS.eos.example.md`. The installer never edits `AGENTS.md`.

Global trusted installation (`scripts/install_global.py`) also installs all
official `modules/*` into read-only `0444` `~/.eos/trusted/modules/` and pins
every file SHA-256 in `~/.eos/trusted/OFFICIAL_MANIFEST.json`.

## How the core calls a module

`eos_config.module_hooks_by_name()` imports `<eos>/modules/<name>/hooks.py` for each
module listed in the config (cached by `(resolved_dir, name)` for multi-repo isolation;
under `EOS_TRUSTED_RUNTIME=1`, loads exclusively from `~/.eos/trusted/modules/<name>/`
after verifying SHA-256 hashes). A module may define:

- `CARD_SCHEMA` (typed front-matter fields: `str`, `int`, `float`, `bool`, `list[str]`, `date`, `enum:...`) or legacy `CARD_KEYS`
- `EXTRA_STAGES` / `EXTRA_LEDGER_STAGES` (dynamic stage prefixes added to `card_id_re()`, `moved_to_re()`, and `CARD_ID_REF_RE`)
- `validate(epic, cards, report)` (called at the end of `epic.py validate` / `checkpoint`)
- `register_cli(subparsers, common_parent)` (registers `epic.py <cmd> ...` subcommands)
- `card_kg_edges` / `claim_kg_edges` (knowledge-graph edges for the dashboard)
- `site_snapshot(repo_root)` (JSON-primitive projection stored under `snapshot["modules"][name]`, plus legacy `snapshot["reasoning"]` for `theory`)

A module listed in the config but not installed is a validation error that names the install command.

## Adding a module to EOS

1. Create `modules/<name>/` with `hooks.py`, its tools, and a `<NAME>_RULES.md` file that
   states when to install it and when not to.
2. Register it in `KNOWN_MODULES` (`framework/eos_config.py`) and `MODULE_POINTERS`
   (`scripts/install.py`), and in the table above.
3. Keep `modules/<name>/` strictly stdlib + PyYAML + core `framework/` (never import sibling modules),
   and run `python scripts/check_eos_invariants.py`.
4. Add tests that show a repo without it is unchanged and a repo with it works;
   run `python -m pytest -q` and record the result in `docs/VERIFICATION.md`.
