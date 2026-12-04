# Installation

## Requirements

- **Git (required):** EOS is designed to run inside a Git repository and should **not** be used without Git. Git enforces append-only decision history (`epic.py validate --strict` verifies `_eos/DECISIONS.md` against `HEAD`), provides full rollback/audit history for card and spec changes, powers `.gitignore` isolation for private streams (`.eos-chat/`, `.eos-site/`, `eos_local_streams.yaml`), and enables branch/worktree coordination across concurrent IDEs and developers. Run `git init` before adopting EOS in a brand-new folder.
- **Python 3.10+ & `PyYAML`:** `PyYAML` (`requirements.txt`) is the only runtime package dependency (`pytest` in `requirements-dev.txt` for tests). Use a virtual environment or named Conda environment. Do not run with Python `-O` (schema checks include assertions).
- **Local macOS/Linux POSIX filesystem:** Locking and lifecycle storage rely on POSIX `flock`, hard links, and `fsync`; Windows and network filesystems have not been certified.

The verified path is a source checkout, not a published package. No global tool,
background service, credentials or database is installed.

## Use in place

Clone the authorized private repository, then follow README.md. All tools can be
run directly with Python from the checkout. Keep generated working state in your
own project or a disposable example, not in the shipped reference example.

## Copy into a project

`python scripts/install.py --destination /path/to/project` copies the complete
framework to `eos/`, installs the repo-independent agent operating rulebook at
`eos/EOS_AGENT_RULES.md`, and writes a starter `AGENTS.eos.example.md` template.
Add `--with-starter` on a fresh install to also scaffold a lightweight 4-card
onboarding epic (`specs/EPIC_000_EOS`: `S1-01` → `S2-02`) and `specs/EOS_HOME.md`
so your Dashboard, Kanban, and DAG work immediately on Day 1.
It checks destinations first and refuses if any target exists, including symlinks.
It never replaces the target project's `AGENTS.md` or existing EOS state, and never
copies EOS's own top-level `specs/` roadmap. If interrupted, inspect the partial
installation; do not rerun over it. Preserve existing work and compare files before
a deliberate repair or upgrade.

Add local generated artifacts to your project's `.gitignore`:

```gitignore
.eos-site/
.eos-chat/
**/.eos.lock
eos/eos_local_streams.yaml
```

### Wire the Agent Rules (Required for EOS to Work)

EOS only stays accurate when your AI coding agents follow its operating contract.
After copying into a project:

1. Open `eos/EOS_AGENT_RULES.md` and follow **Section 1 (Localization Checklist)**
   to set your repo's `<PYTHON_BIN>`, `<EOS_DIR>`, `<SPECS_ROOT>`,
   `<APPROVAL_AUTHORITY>`, `<PRIVATE_DIR>`, `<PUSH_POLICY>`, and `<SITE_OUT_DIR>`.
2. Merge the localized summary from `AGENTS.eos.example.md` (and a pointer to
   `eos/EOS_AGENT_RULES.md`) into your tool's instruction file:
   - **Antigravity / Codex:** `<project>/AGENTS.md`
   - **Claude Code:** `<project>/CLAUDE.md`
   - **Grok Build (formerly Cursor):** `<project>/.cursor/rules/eos.mdc` (`alwaysApply: true`)
3. Keep `eos/EOS_AGENT_RULES.md` in the repo so `--upgrade` keeps the standard
   rulebook current without overwriting your project's `AGENTS.md`.
4. *(Optional reference, installed by default)* Both fresh installs and
   `--upgrade` place `eos/EPIC_DEVELOPMENT_DISCIPLINE.md` alongside the
   rulebook—a recommended spec-first numbering, engineering rigor, resilience,
   and 3-layer global/sub-rule playbook (passive on disk with 0 always-on
   context cost; its header explicitly states that your repo's `AGENTS.md`,
   `docs/000.*`, and global rules always take precedence; pass
   `--skip-discipline` on `--upgrade` only if you prefer to omit it).
5. *(Existing repositories)* To onboard an existing codebase with PRDs, RFCs,
   ADRs, or `ROADMAP.md` cleanly into EOS without renaming existing docs, paste
   the 3-phase prompt from `instructions/ADOPT_EXISTING_REPO_PROMPT.md` into
   your AI coding tool.

Set `repo_id` and `approval_authority` in `eos/eos_repo_config.yaml` before creating
real data. These identify the project and expected approval label; they are not
an authentication system. The `PORTABLE_EOS_CONFIG` environment variable may point
to another config. Environment prefixes live in `ENV_PREFIX`; give independent
installations distinct prefixes when needed.

Create an epic with a matching directory and ID:

```sh
python eos/epic.py init --epic specs/EPIC_001_DEM --id EPIC_001_DEM --title "Example project"
python eos/epic.py new S1-01 --epic specs/EPIC_001_DEM --title "Define acceptance" --stage S1
```

Fill charter, acceptance and handoff prose. Add a short `specs/EOS_HOME.md` linking
to the active epic, owner, next authorized action, holds and source-owned records.
Do not copy the reference example's state into a real project's authority.

## Upgrade and uninstall

To upgrade an existing `<project>/eos` installation in a quiet window (when no agents
are actively mutating `_eos/`), run:

```sh
python scripts/install.py --destination /path/to/project --upgrade
```

`--upgrade` atomically updates EOS framework code, templates, `site_assets/`,
`eos/EOS_AGENT_RULES.md`, and `eos/EPIC_DEVELOPMENT_DISCIPLINE.md` (unless
`--skip-discipline` is passed) while **strictly preserving**
`eos/eos_repo_config.yaml`, `eos/eos_local_streams.yaml`, `eos/ENV_PREFIX`,
existing project footers under `eos/footers/`, and `AGENTS.md`.
Pass `--refresh-guide` only if you also want `AGENTS.eos.example.md` updated. Fresh
installs without `--upgrade` continue to refuse overwriting any existing path.

The installer deliberately offers no uninstall flag. Removing the tool must not remove
`_eos/` records or evidence. Public licensing and package-registry publication are
separate decisions.

## Optional modules

Optional modules are off by default and are not copied by a plain install or
upgrade. Install one only when the repository needs it; see
[modules/README.md](../modules/README.md).

- **`theory`:** for repositories that do theoretical reasoning, alone or with
  code. Not for code-only repositories.

```sh
python scripts/install.py --destination /path/to/project --with-module theory            # fresh
python scripts/install.py --destination /path/to/project --upgrade --with-module theory  # existing
```

`--with-module` copies the module's rules and tools to `eos/modules/<name>/`,
adds `<name>` to the `modules:` line of `eos/eos_repo_config.yaml` (the only
config line it touches), and prints the pointer line to add to the repo's agent
instructions. Later plain `--upgrade` runs refresh installed modules. With no
`modules:` entry the core never imports a module and validates exactly as before.

## Optional worktree examples

The [worktree walkthrough](../examples/worktrees/README.md) is a separate Git 2.36+
example, not part of the default framework installation. It can run directly from
the EOS checkout. Keep both worktree configuration flags false: the core's full
worktree adapter is still unavailable. The helper does not change those settings,
existing cards, or the source checkout's branch. Follow the preview and exact-base
confirmation steps before explicitly creating a new linked checkout.
