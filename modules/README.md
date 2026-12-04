# EOS Optional Modules

Optional modules add capabilities that only some repositories need. They are
**off by default**: a plain install or upgrade never copies them, the default
agent rules do not mention their content, and with a module off the core never
imports it, so validation, rendering and the dashboard behave exactly as without
it.

| Module | Install it when | Not for | Provides |
| :--- | :--- | :--- | :--- |
| [`theory`](theory/THEORY_RULES.md) | the repo does theoretical reasoning, alone or alongside code (research, mathematics, physics, model building, proofs), or a user asks for that kind of work and agrees to install it | code-only repositories | homes for hypotheses, open questions, notes, proofs, refutations and findings; relations `supersedes`, `supports`, `derives_from`, `refutes`, `contradicts` with validation; `relations.py latest / chain / heads / contested / show / relate / validate` |

## Install, enable and sync

```sh
# fresh install with a module
python scripts/install.py --destination /path/to/repo --with-module theory

# add a module to an existing installation
python scripts/install.py --destination /path/to/repo --upgrade --with-module theory

# later: refresh every module already installed (adds none)
python scripts/install.py --destination /path/to/repo --upgrade
```

`--with-module` does three things together: copies `modules/<name>/` (rules and
tools) to `<repo>/eos/modules/<name>/`, adds `<name>` to the `modules:` line of
`<repo>/eos/eos_repo_config.yaml` (no other line changes), and prints the one
line to add to the repo's agent instructions. On a fresh install that line is
also appended to `AGENTS.eos.example.md`. The installer never edits `AGENTS.md`.

## How the core calls a module

`eos_config.module_hooks()` imports `<eos>/modules/<name>/hooks.py` for each
module listed in the config. A module may define `CARD_KEYS` (extra card
front-matter list keys it allows), `validate(epic, cards, report)` (called at the
end of `epic.py validate`/`checkpoint`), and `card_kg_edges` / `claim_kg_edges`
(knowledge-graph edges for the dashboard), and `site_snapshot(repo_root)` (a
`reasoning` section in the site snapshot; the dashboard shows a Reasoning tab only
when that section is present). A module listed in the config but not
installed is a validation error that names the install command.

## Adding a module to EOS

1. Create `modules/<name>/` with `hooks.py`, its tools, and a rules file that
   states when to install it and when not to.
2. Register it in `KNOWN_MODULES` (`framework/eos_config.py`) and `MODULES` /
   `MODULE_POINTERS` (`scripts/install.py`), and in the table above.
3. Add tests that show a repo without it is unchanged and a repo with it works;
   run `python -m pytest -q` and record the result in `docs/VERIFICATION.md`.
