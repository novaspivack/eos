#!/usr/bin/env python3
"""Create a clean-room disposable Git repository for the SwarmCNS Advanced Test Lab.

Supports ``--bench autopilot`` (Suites 1-5), ``--bench orchestration`` (Suites 6-7),
or ``--bench all`` (all 7 suites), with optional ``--with-bare-remote`` for
multi-user Remote Git CAS Lease and board-ref synchronization testing.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

LAB_DIR = Path(__file__).resolve().parent
CNS_ROOT = LAB_DIR.parents[1]
for _p in (LAB_DIR, CNS_ROOT / "framework", CNS_ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import install as install_mod  # noqa: E402
from suites import apply_isolated_cns_env, reset_cns_caches, run_git, write_0600_json  # noqa: E402

VALID_BENCHES = ("autopilot", "orchestration", "all")

GITIGNORE = """.cns-site/
.cns-chat/
.cns-board/
.cns-local/
**/.cns.lock
cns/cns_local_streams.yaml
__pycache__/
*.py[cod]
.pytest_cache/
.DS_Store
"""

CONFTEST_PY = '''"""Ensure the lab repository root is importable inside linked Git worktrees."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
'''


def load_bench_suites(bench: str) -> list[Any]:
    """Load suite specs conditionally so Bench A and Bench B have zero cross-coupling."""
    clean_bench = str(bench or "all").strip().lower()
    if clean_bench not in VALID_BENCHES:
        raise ValueError(f"Unsupported bench {bench!r}; expected one of {', '.join(VALID_BENCHES)}")

    selected: list[Any] = []
    if clean_bench in ("autopilot", "all"):
        from suites.autopilot import AUTOPILOT_SUITES  # noqa: PLC0415

        selected.extend(AUTOPILOT_SUITES)
    if clean_bench in ("orchestration", "all"):
        from suites.orchestration import ORCHESTRATION_SUITES  # noqa: PLC0415

        selected.extend(ORCHESTRATION_SUITES)
    return selected


def _write_repo_config(dest: Path, *, python_bin: str, with_bare_remote: bool) -> None:
    lines = [
        "repo_id: cns-advanced-test-lab",
        "approval_authority: Project Owner",
        "epic_id:",
        "  pattern: ^EPIC_(?P<num>\\d+)_(?P<suffix>[A-Z0-9]{3})$",
        "  allow_lowercase_folder: false",
        "  logical_id_map: {}",
        "push_policy: no_push",
        "strict_path_locks: false",
        "modules:",
        "  - autopilot",
        "autopilot:",
        "  enabled: true",
        "  strict_v2: true",
        "  self_heal_enabled: true",
        "  max_workers: 2",
        "  profile: engineer",
        "leases:",
        f"  remote_enabled: {'true' if with_bare_remote else 'false'}",
        "  remote: origin",
        "  ttl_seconds: 1800",
        "worktree:",
        "  enabled: false",
        "validate:",
        "  worktree_check: false",
        "  plugins: []",
        "render:",
        "  plugins: []",
        "brief:",
        "  footer_template: portable",
        "tool_path: cns/epic.py",
        "streams:",
        "  - id: epics",
        "    title: Advanced Test Lab Epics",
        "    kind: epics_dir",
        "    path: specs",
        "    category: epics",
        "",
    ]
    (dest / "cns" / "cns_repo_config.yaml").write_text("\n".join(lines), encoding="utf-8")


def create_lab(
    destination: Path,
    *,
    bench: str = "all",
    with_bare_remote: bool = False,
    bare_remote_dir: Path | None = None,
    python_bin: str = sys.executable,
) -> dict[str, Any]:
    """Create a disposable Git repository provisioned for the requested lab bench."""
    suites = load_bench_suites(bench)
    dest = destination.expanduser().resolve()
    if dest.exists() and any(dest.iterdir()):
        raise FileExistsError(f"Destination {dest} already exists and is not empty")

    (dest / "app").mkdir(parents=True, exist_ok=True)
    (dest / "tests").mkdir(parents=True, exist_ok=True)
    (dest / "scripts").mkdir(parents=True, exist_ok=True)
    (dest / "specs").mkdir(parents=True, exist_ok=True)

    run_git(dest, "init", "-b", "main")
    run_git(dest, "config", "user.email", "lab@example.com")
    run_git(dest, "config", "user.name", "SwarmCNS Advanced Test Lab")

    bare_path: Path | None = None
    if with_bare_remote:
        bare_path = (bare_remote_dir or (dest.parent / f"{dest.name}-remote.git")).expanduser().resolve()
        if bare_path.exists() and any(bare_path.iterdir()):
            raise FileExistsError(f"Bare remote destination {bare_path} already exists and is not empty")
        bare_path.mkdir(parents=True, exist_ok=True)
        run_git(bare_path, "init", "--bare", "-b", "main")
        run_git(dest, "remote", "add", "origin", str(bare_path))

    install_mod.install(dest, modules=("autopilot",))
    (dest / ".gitignore").write_text(GITIGNORE, encoding="utf-8")
    (dest / "app" / "__init__.py").write_text('"""SwarmCNS advanced test lab package."""\n', encoding="utf-8")
    (dest / "tests" / "conftest.py").write_text(CONFTEST_PY, encoding="utf-8")

    _write_repo_config(dest, python_bin=python_bin, with_bare_remote=with_bare_remote)

    example_agents = (dest / "AGENTS.cns.example.md").read_text(encoding="utf-8")
    header = (
        "# Repository Configuration\n\n"
        f"- **Python:** `{python_bin}`\n"
        "- **SwarmCNS directory:** `cns/` (follow `cns/CNS_AGENT_RULES.md`)\n"
        "- **Specs root:** `specs/` (start at `specs/CNS_HOME.md`)\n\n"
        "---\n\n"
    )
    (dest / "AGENTS.md").write_text(header + example_agents, encoding="utf-8")
    (dest / "CLAUDE.md").write_text("@AGENTS.md\n", encoding="utf-8")

    # Initial commit before suite provisioning so git HEAD exists cleanly
    epics_created: list[dict[str, str]] = []
    runners_registry: dict[str, dict[str, Any]] = {}

    # Write CNS_HOME.md before provisioning
    home_lines = [
        "# CNS_HOME — SwarmCNS Advanced Test Lab",
        "",
        f"- **Bench:** `{bench}`",
        f"- **Python:** `{python_bin}`",
        "- **Epics:**",
    ]
    for sp in suites:
        home_lines.append(f"  - `specs/{sp.epic_id}` — {sp.title}")
    (dest / "specs" / "CNS_HOME.md").write_text("\n".join(home_lines) + "\n", encoding="utf-8")

    reset_cns_caches()
    apply_isolated_cns_env(dest)
    for sp in suites:
        prov = sp.provision(dest, python_bin, bare_remote=bare_path, cns_root=CNS_ROOT)
        epics_created.append({"suite_id": sp.suite_id, "bench": sp.bench, "epic_id": sp.epic_id, "epic_dir": prov["epic_dir"]})
        for rname, rspec in (prov.get("runners") or {}).items():
            runners_registry[rname] = rspec

    runners_file = dest / ".cns-local" / "autopilot_runners.json"
    write_0600_json(runners_file, {"runners": runners_registry})

    manifest = {
        "schema_version": 1,
        "bench": bench,
        "repo_root": str(dest),
        "bare_remote": str(bare_path) if bare_path else None,
        "suites": [sp.suite_id for sp in suites],
        "epics": epics_created,
    }
    write_0600_json(dest / ".cns-local" / "lab_manifest.json", manifest)

    run_git(dest, "add", ".")
    run_git(dest, "commit", "-m", f"chore: initialize SwarmCNS advanced test lab ({bench})")
    if bare_path is not None:
        run_git(dest, "push", "-u", "origin", "main")

    # Ensure canary starts unlocked in fresh lab unless a suite activates it
    write_0600_json(dest / ".cns-local" / "canary_state.json", {"schema_version": 1, "canary_active": False})
    reset_cns_caches()
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create a disposable SwarmCNS Advanced Test Lab repository.")
    parser.add_argument("--output", required=True, type=Path, help="Target directory for the new disposable Git repository")
    parser.add_argument("--bench", default="all", choices=VALID_BENCHES, help="Bench to provision (autopilot, orchestration, all)")
    parser.add_argument("--with-bare-remote", dest="with_bare_remote", action="store_true", help="Also create a sibling bare Git remote and push main")
    parser.add_argument("--bare-remote-dir", dest="bare_remote_dir", type=Path, default=None, help="Optional explicit bare remote directory path")
    parser.add_argument("--json", dest="as_json", action="store_true", help="Emit structured JSON manifest")
    args = parser.parse_args(argv)

    manifest = create_lab(
        args.output,
        bench=args.bench,
        with_bare_remote=args.with_bare_remote,
        bare_remote_dir=args.bare_remote_dir,
    )
    if args.as_json:
        print(json.dumps(manifest, indent=2))
    else:
        print(f"Created SwarmCNS Advanced Test Lab ({manifest['bench']}) at {manifest['repo_root']}")
        if manifest.get("bare_remote"):
            print(f"Bare Git remote: {manifest['bare_remote']}")
        print(f"Epics ({len(manifest['epics'])}): {', '.join(e['epic_id'] for e in manifest['epics'])}")
        print(f"Run deterministic suite: {sys.executable} {LAB_DIR / 'run_lab.py'} --repo {manifest['repo_root']} --bench {manifest['bench']} --mode deterministic --json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
