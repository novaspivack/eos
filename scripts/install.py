#!/usr/bin/env python3
"""Install or safely upgrade a standalone EOS framework copy.

Fresh install (default) refuses to overwrite any existing file.
``--upgrade`` updates EOS framework code, templates, and site assets atomically
while strictly preserving project-owned config (``cns_repo_config.yaml``,
``cns_local_streams.yaml``, ``ENV_PREFIX``), custom footers, and ``AGENTS.md``.

Optional modules (``modules/``) are opt-in: ``--with-module <name>`` installs the
module's rules and tools into ``eos/modules/<name>/`` and enables it in
``eos/cns_repo_config.yaml`` (``modules: [<name>]``); a plain ``--upgrade``
refreshes modules already installed and enables none.
"""
import argparse
import ast
from datetime import datetime, timezone
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
_FRAMEWORK_DIR = str(ROOT / "framework")
if _FRAMEWORK_DIR not in sys.path:
    sys.path.insert(0, _FRAMEWORK_DIR)
from cns_version import CNS_VERSION  # noqa: E402


def _ast_load_str_tuple(rel_path: str, var_name: str) -> tuple[str, ...]:
    """Pure-stdlib AST fallback for reading single-source tuples without PyYAML."""
    tree = ast.parse((ROOT / rel_path).read_text(encoding="utf-8"))
    for node in tree.body:
        val = None
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == var_name for t in node.targets):
            val = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == var_name:
            val = node.value
        if val is None:
            continue
        if isinstance(val, ast.Call) and isinstance(val.func, ast.Name) and val.func.id in ("frozenset", "set", "tuple", "list") and val.args:
            val = val.args[0]
        if isinstance(val, (ast.Tuple, ast.List, ast.Set)):
            return tuple(e.value for e in val.elts if isinstance(e, ast.Constant) and isinstance(e.value, str))
    raise RuntimeError(f"Could not extract {var_name} from {rel_path}")


try:
    from cns_config import KNOWN_MODULES  # noqa: E402
except ImportError:
    KNOWN_MODULES = _ast_load_str_tuple("framework/cns_config.py", "KNOWN_MODULES")

try:
    from cns_trust import PRESERVED_UNHASHED_EOS_FILES, is_legacy_v1_shipped_rel  # noqa: E402
except ImportError:
    PRESERVED_UNHASHED_EOS_FILES = frozenset(_ast_load_str_tuple("framework/cns_trust.py", "PRESERVED_UNHASHED_EOS_FILES"))
    is_legacy_v1_shipped_rel = None  # type: ignore[assignment]

MANIFEST_FILENAME = "CNS_MANIFEST.json"
DEFAULT_UPSTREAM_REPO = "swarmcns/swarmcns"
LEDGER_STAGES = frozenset({"PAP", "CRM", "IDE", "WCH", "NOT"})
_SCAN_SKIP_DIRS = frozenset({
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".cns-site",
    ".cns-board",
    ".cns-chat",
    ".cns-local",
    ".eos-site",
    ".eos-board",
    ".eos-chat",
    ".eos-local",
    "examples",
    "cns",
    "eos",
})

# Optional modules: name -> folder under modules/ (installed to cns/modules/<name>/). Opt-in only.
# Derived directly from cns_config.KNOWN_MODULES so registry stays single-source-of-truth.
MODULES = {name: f"modules/{name}" for name in KNOWN_MODULES}
MODULE_POINTERS = {
    "theory": "Theory and reasoning work (hypotheses, open questions, notes, proofs, refutations, supersession and "
              "support/refutation chains) follows `cns/modules/theory/THEORY_RULES.md` (SwarmCNS optional module `theory`).",
    "lean": "Large-scale Lean 4 proof swarm work follows `cns/modules/lean/LEAN_RULES.md` (SwarmCNS optional module `lean`).",
    "experiments": "Benchmark & AutoResearch experiment ratchets follow `cns/modules/experiments/EXPERIMENTS_RULES.md` (SwarmCNS optional module `experiments`).",
    "releases": "Release engineering & incident postmortems follow `cns/modules/releases/RELEASES_RULES.md` (SwarmCNS optional module `releases`).",
    "ops": "Structured CRM & outreach operations follow `cns/modules/ops/OPS_RULES.md` (SwarmCNS optional module `ops`).",
    "github_bridge": "GitHub Issues & PR Bridge workflows follow `cns/modules/github_bridge/GITHUB_BRIDGE_RULES.md` (SwarmCNS optional module `github_bridge`).",
    "trackers": "Selective Working-Set Tracker & CRM Bridge workflows follow `cns/modules/trackers/TRACKERS_RULES.md` (SwarmCNS optional module `trackers`).",
    "autopilot": "Opt-in local Autopilot dispatch, declarative runners & <= 5s watchdog follow `cns/modules/autopilot/AUTOPILOT_RULES.md` (SwarmCNS optional module `autopilot`).",
}

PRESERVED_ON_UPGRADE = PRESERVED_UNHASHED_EOS_FILES

_IGNORED_SOURCE_NAMES = frozenset({
    ".DS_Store",
    "Thumbs.db",
    "desktop.ini",
})

REQUIRED_PACKAGED_RUNTIME_ASSETS: tuple[str, ...] = (
    "epic.py",
    "cns_security.py",
    "cns_trust.py",
    "cns_board.py",
    "cns_config.py",
    "cns_device.py",
    "cns_sandbox.py",
    "cns_privacy.py",
    "cns_secret_patterns.py",
    "cns_publish_audit.py",
    "cns_diff.py",
    "cns_backlog.py",
    "cns_proof.py",
    "cns_clients.py",
    "cns_init.py",
    "cns_replay.py",
    "cns_worktree.py",
    "cns_rewind.py",
    "cns_finops.py",
    "cns_finops_parsers.py",
    "cns_top.py",
    "cns_recall.py",
    "cns_triggers.py",
    "cns_bakeoff.py",
    "cns_sim.py",
    "cns_autopilot_kernel.py",
    "cns_reflex.py",
    "cns_acp.py",
    "cns_skills.py",
    "cns_intake.py",
    "cns_factory.py",
    "cns_remote_transport.py",
    "cns_remote_leases.py",
    "cns_plan_gate.py",
    "cns_digest.py",
    "cns_deps.py",
    "cns_hygiene.py",
    "cns_bulk.py",
    "cns_gc.py",
    "cns_housekeep.py",
    "cns_routing.py",
    "cns_extensions.py",
    "cns_ambient.py",
    "cns_openapi.py",
    "cns_preflight.py",
    "cns_upstream.py",
    "cns_v19_gates.py",
    "cns_cross_repo.py",
    "cns_mandates.py",
    "cns_control_loops.py",
    "cns_methodologies.py",
    "cns_human_wait.py",
    "cns_mcp_http.py",
    "cns_card_lifecycle.py",
    "cns_email_cos.py",
    "cns_guard.py",
    "cns_rollback.py",
    "cns_service.py",
    "cns_chain.py",
    "cns_followon.py",
    "cns_review.py",
    "cns_webhooks.py",
    "cns_control.py",
    "cns_chat_store.py",
    "cns_llm_router.py",
    "cns_mcp.py",
    "cns_version.py",
    "cns_site.py",
    "cns_blueprints.py",
    "cns_community.py",
    "cns_orchestrator.py",
    "cns_rules_lint.py",
    "cns_sentinel.py",
    "cns_showcase.py",
    "cns_doctor.py",
    "cns_yaml_fallback.py",
    "audit_state.py",
    "claim_store.py",
    "knowledge.py",
    "paper_trail.py",
    "streams.py",
    "_atomic.py",
    "site_assets/index.html",
    "site_assets/app.js",
    "site_assets/styles.css",
    "site_assets/replay.html",
    "site_assets/i18n/",
    "cns_templates/blueprints/",
    "cns_templates/cards/",
    "cns_templates/personas/",
    "cns_templates/teams/",
    "cns_templates/workflows/",
    "cns_templates/mandates/",
    "cns_templates/constitution/",
)


def _is_ignored_source_file(source: Path) -> bool:
    return (
        "__pycache__" in source.parts
        or source.is_symlink()
        or source.suffix in (".pyc", ".pyo")
        or source.name in _IGNORED_SOURCE_NAMES
        or source.name.startswith("._")
    )


def _atomic_copy_bytes(dest: Path, data: bytes) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_raw = tempfile.mkstemp(prefix=".eos-install.", suffix=".tmp", dir=str(dest.parent))
    tmp = Path(tmp_raw)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        os.replace(tmp, dest)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def _resolve_modules(modules) -> list[str]:
    names = []
    for name in modules or ():
        if name not in MODULES:
            raise ValueError(f"Unknown module {name!r}; available: {', '.join(sorted(MODULES))}")
        if not (ROOT / "modules" / name / "hooks.py").is_file():
            raise ValueError(f"Module {name!r} is registered in KNOWN_MODULES but not present in {ROOT / 'modules' / name}")
        if name not in names:
            names.append(name)
    return names


def _module_files(name: str):
    src = ROOT / 'modules' / name
    if not src.is_dir():
        return
    for source in sorted(src.rglob('*')):
        if _is_ignored_source_file(source) or not source.is_file():
            continue
        yield source.relative_to(src), source.read_bytes()


def _sync_modules(target: Path, modules) -> list[str]:
    """Install requested modules and refresh modules already in ``target/modules``; return changed paths."""
    names = _resolve_modules(modules)
    for name in MODULES:
        if name not in names and (target / 'modules' / name).is_dir():
            names.append(name)
    changed = []
    for name in names:
        for rel, data in _module_files(name):
            dest = target / 'modules' / name / rel
            if dest.is_symlink():
                raise FileExistsError(f'Refusing to write module file through symlink {dest}.')
            if dest.exists() and dest.read_bytes() == data:
                continue
            _atomic_copy_bytes(dest, data)
            changed.append(f'modules/{name}/{rel.as_posix()}')
    return changed


def _import_yaml_safe():
    try:
        import yaml
        return yaml
    except ModuleNotFoundError:
        import cns_yaml_fallback as yaml  # type: ignore[no-redef]

        sys.modules.setdefault("yaml", yaml)
        return yaml


def enable_module_in_config(config: Path, name: str) -> bool:
    """Add ``name`` to the top-level ``modules:`` list of a repo config; True if the file changed.

    Only the ``modules`` line is added or rewritten; every other line is kept byte for byte.
    """
    yaml = _import_yaml_safe()
    text = config.read_text(encoding='utf-8')
    data = yaml.safe_load(text) or {}
    current = data.get('modules')
    if isinstance(current, dict):
        current = [k for k, v in current.items() if v]
    current = list(current or [])
    if name in current:
        return False
    lines = text.split('\n')
    idx = next((i for i, l in enumerate(lines) if re.match(r'^modules\s*:', l)), None)
    new_line = 'modules: [' + ', '.join(current + [name]) + ']'
    if idx is None:
        if lines and lines[-1] == '':
            lines.insert(len(lines) - 1, new_line)
        else:
            lines.append(new_line)
    else:
        end = idx + 1
        while end < len(lines) and re.match(r'^(\s+|-\s)', lines[end]):
            end += 1
        lines[idx:end] = [new_line]
    _atomic_copy_bytes(config, '\n'.join(lines).encode('utf-8'))
    return True


def install_starter_epic(destination):
    """Scaffold a lightweight 4-card onboarding epic (``specs/EPIC_000_CNS``) and ``specs/CNS_HOME.md``."""
    destination = Path(destination).expanduser().resolve()
    specs_dir = destination / 'specs'
    starter_dir = specs_dir / 'EPIC_000_CNS'
    if starter_dir.exists() or starter_dir.is_symlink():
        raise FileExistsError(f'Refusing to overwrite existing starter epic {starter_dir}.')

    framework_dir = str(ROOT / 'framework')
    if framework_dir not in sys.path:
        sys.path.insert(0, framework_dir)
    import epic as epic_mod

    specs_dir.mkdir(parents=True, exist_ok=True)
    epic_mod.init_epic(
        starter_dir,
        'EPIC_000_CNS',
        'SwarmCNS Setup & Onboarding',
        light=False,
        scope='Four lightweight setup cards to configure SwarmCNS, wire agent rules, launch the dashboard, and start your first epic.',
    )
    ep = epic_mod.load_epic(starter_dir)
    epic_mod.new_card(
        ep,
        'S1-01',
        'Configure cns/cns_repo_config.yaml',
        'S1',
        depends_on=[],
        decisions=[],
        spec=[],
        evidence=['cns/cns_repo_config.yaml'],
        scope='Set repo_id, approval_authority, push_policy, and optional streams (plus gitignored cns/cns_local_streams.yaml for private streams).',
        status='todo',
        tags=['cns', 'onboarding', 'setup'],
    )
    epic_mod.set_card_priority(ep, 'S1-01', 1, note='Start here')
    epic_mod.new_card(
        ep,
        'S1-02',
        'Wire cns/CNS_AGENT_RULES.md into project agent instructions',
        'S1',
        depends_on=['S1-01'],
        decisions=[],
        spec=[],
        evidence=['cns/CNS_AGENT_RULES.md', 'AGENTS.cns.example.md'],
        scope='Localize Section 1 placeholders into AGENTS.md, CLAUDE.md, or .cursor/rules/cns.mdc so agents rehydrate from SwarmCNS files instead of chat memory.',
        status='todo',
        tags=['cns', 'onboarding', 'rules'],
    )
    epic_mod.set_card_priority(ep, 'S1-02', 2, note='Second step')
    epic_mod.new_card(
        ep,
        'S2-01',
        'Launch the local SwarmCNS Dashboard & optional chat model settings',
        'S2',
        depends_on=['S1-02'],
        decisions=[],
        spec=[],
        evidence=['cns/epic.py'],
        scope='Run `python3 cns/epic.py site serve --writable --port 8765`, inspect Kanban/DAG/Knowledge Graph, and optionally pick a local (Ollama/LM Studio) or cloud (OpenRouter/OpenAI/Anthropic/Gemini) chat model in Settings.',
        status='todo',
        tags=['cns', 'onboarding', 'dashboard'],
    )
    epic_mod.new_card(
        ep,
        'S2-02',
        'Initialize your first project epic & close onboarding',
        'S2',
        depends_on=['S2-01'],
        decisions=[],
        spec=[],
        evidence=['specs/CNS_HOME.md'],
        scope='Create specs/EPIC_001_<XXX> via `cns/epic.py init`, link it in specs/CNS_HOME.md, and run `cns/epic.py checkpoint`.',
        status='todo',
        tags=['cns', 'onboarding'],
    )
    epic_mod.render_epic(ep)

    home_path = specs_dir / 'CNS_HOME.md'
    if not home_path.exists():
        home_path.write_text(
            '# SwarmCNS Home\n\n'
            'Short entrypoint for humans and AI agents. Rehydrate from here and the active epic\'s `_cns/STATE.md`.\n\n'
            '## Active Epic\n\n'
            '- **Epic:** `specs/EPIC_000_CNS` — SwarmCNS Setup & Onboarding\n'
            '- **Next authorized action:** Complete `S1-01` → `S2-02`, then create your first real project epic.\n'
            '- **Dashboard:** `python3 cns/epic.py site serve --writable --port 8765`\n'
            '- **Gitignore reminder:** Keep `.cns-site/`, `.cns-chat/`, `.cns-board/`, `.cns-local/`, and `cns/cns_local_streams.yaml` in `.gitignore`.\n',
            encoding='utf-8',
        )
    return starter_dir


def _is_excluded_from_manifest(rel_posix: str) -> bool:
    parts = Path(rel_posix).parts
    if "__pycache__" in parts:
        return True
    if rel_posix == MANIFEST_FILENAME or rel_posix in PRESERVED_ON_UPGRADE:
        return True
    if parts and parts[0] == "footers":
        return True
    return False


def _shipped_rel_paths(target: Path) -> list[str]:
    """Return sorted relative POSIX paths of shipped EOS files present in ``target``."""
    candidates: set[str] = set()
    for source in (ROOT / "framework").rglob("*"):
        if _is_ignored_source_file(source) or not source.is_file():
            continue
        rel_posix = source.relative_to(ROOT / "framework").as_posix()
        if not _is_excluded_from_manifest(rel_posix):
            candidates.add(rel_posix)
    for extra in ("CNS_AGENT_RULES.md", "EPIC_DEVELOPMENT_DISCIPLINE.md"):
        if not _is_excluded_from_manifest(extra):
            candidates.add(extra)
    for name in MODULES:
        if (target / "modules" / name).is_dir():
            for rel, _data in _module_files(name):
                rel_posix = f"modules/{name}/{rel.as_posix()}"
                if not _is_excluded_from_manifest(rel_posix):
                    candidates.add(rel_posix)
    out: list[str] = []
    for rel_posix in sorted(candidates):
        dest = target / rel_posix
        if dest.is_file() and not dest.is_symlink():
            out.append(rel_posix)
    return out


def _write_manifest(target: Path) -> Path:
    """Atomically write ``<target>/CNS_MANIFEST.json`` recording SHA-256 digests of shipped files."""
    file_sha256: dict[str, str] = {}
    for rel_posix in _shipped_rel_paths(target):
        data = (target / rel_posix).read_bytes()
        file_sha256[rel_posix] = hashlib.sha256(data).hexdigest()
    payload = {
        "schema_version": 1,
        "cns_version": CNS_VERSION,
        "installed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "upstream_repo": DEFAULT_UPSTREAM_REPO,
        "file_sha256": file_sha256,
    }
    manifest_path = target / MANIFEST_FILENAME
    _atomic_copy_bytes(manifest_path, (json.dumps(payload, indent=2) + "\n").encode("utf-8"))
    return manifest_path


def _detect_installed_version(target: Path) -> str:
    """Detect the currently installed SwarmCNS/EOS version in ``target`` before upgrading."""
    for manifest_name in (MANIFEST_FILENAME, "EOS_MANIFEST.json"):
        manifest_path = target / manifest_name
        if manifest_path.is_file():
            try:
                data = json.loads(manifest_path.read_text(encoding="utf-8"))
                ver = str(data.get("cns_version") or data.get("eos_version") or "").strip()
                if ver:
                    return ver
            except (OSError, json.JSONDecodeError):
                pass
    for ver_name in ("cns_version.py", "eos_version.py"):
        ver_py = target / ver_name
        if ver_py.is_file():
            try:
                m = re.search(
                    r'(?:CNS_VERSION|EOS_VERSION)\s*=\s*["\']([^"\']+)["\']',
                    ver_py.read_text(encoding="utf-8", errors="replace"),
                )
                if m:
                    return m.group(1).strip()
            except OSError:
                pass
    for kb_name in ("CNS_ASSISTANT_KNOWLEDGE.md", "EOS_ASSISTANT_KNOWLEDGE.md"):
        kb = target / kb_name
        if kb.is_file():
            try:
                m = re.search(
                    r"\*\*(?:SwarmCNS|EOS) Version:\*\*\s*`([^`]+)`",
                    kb.read_text(encoding="utf-8", errors="replace"),
                )
                if m:
                    return m.group(1).strip()
            except OSError:
                pass
    return "pre-manifest"


def _check_manifest_or_git_drift(
    destination: Path,
    target: Path,
    *,
    migrate_legacy: bool = False,
) -> dict:
    """Refuse upgrade if shipped files under ``target`` were locally customized.

    Distinguishes valid pre-manifest installs (``eos/epic.py`` + ``eos/cns_repo_config.yaml``
    with no ``CNS_MANIFEST.json``) from tampered manifest installs: clean multi-version
    pre-manifest upgrades (where subsequent commits bumped ``cns_version.py`` /
    ``CNS_ASSISTANT_KNOWLEDGE.md`` / ``CNS_AGENT_RULES.md`` with no uncommitted edits) and
    explicit ``--migrate-legacy`` migrate cleanly while still blocking uncommitted edits and
    active ``in_progress`` work cards.
    """
    manifest_path = target / MANIFEST_FILENAME
    if not manifest_path.exists() and (target / "EOS_MANIFEST.json").exists():
        manifest_path = target / "EOS_MANIFEST.json"
    if manifest_path.exists():
        if manifest_path.is_symlink():
            raise ValueError(f"Refusing --upgrade: {manifest_path} is a symlink.")
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(
                f"Cannot read {manifest_path}: {exc}. Pass --force to overwrite and regenerate {MANIFEST_FILENAME}."
            ) from exc
        file_sha256 = manifest.get("file_sha256") if isinstance(manifest, dict) else None
        if not isinstance(file_sha256, dict):
            raise ValueError(
                f"Invalid {manifest_path} (missing 'file_sha256' mapping). Pass --force to overwrite and regenerate."
            )
        drifted: list[str] = []
        for rel_posix, expected_sha in sorted(file_sha256.items()):
            if not isinstance(rel_posix, str) or _is_excluded_from_manifest(rel_posix):
                continue
            cand = target / rel_posix
            if cand.is_symlink() or not cand.is_file():
                drifted.append(f"{rel_posix} (missing)")
                continue
            actual_sha = hashlib.sha256(cand.read_bytes()).hexdigest()
            if actual_sha != expected_sha:
                drifted.append(rel_posix)
        if drifted:
            raise ValueError(
                f"Refusing --upgrade: locally customized EOS file(s) differ from {manifest_path.name}:\n"
                + "\n".join(f"  - {target.name}/{p}" for p in drifted)
                + "\nKeep fork customizations in separate modules, or pass --force to overwrite."
            )
        return {"legacy_pre_manifest": False}

    is_valid_legacy_install = (target / "epic.py").is_file() and (
        (target / "cns_repo_config.yaml").is_file() or (target / "eos_repo_config.yaml").is_file()
    )

    # Pre-v0.7 install without CNS_MANIFEST.json: check git history for local edits to shipped eos/*.py files.
    try:
        top = subprocess.run(
            ["git", "-C", str(destination), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return {"legacy_pre_manifest": is_valid_legacy_install}
    if top.returncode != 0 or not top.stdout.strip():
        return {"legacy_pre_manifest": is_valid_legacy_install}
    git_root = Path(top.stdout.strip()).resolve()
    try:
        cns_rel = target.resolve().relative_to(git_root).as_posix()
    except ValueError:
        return {"legacy_pre_manifest": is_valid_legacy_install}

    try:
        head_check = subprocess.run(
            ["git", "-C", str(git_root), "log", "-n", "1", "--format=%H", "--", cns_rel],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return {"legacy_pre_manifest": is_valid_legacy_install}
    if head_check.returncode != 0 or not head_check.stdout.strip():
        return {"legacy_pre_manifest": is_valid_legacy_install}

    log_proc = subprocess.run(
        ["git", "-C", str(git_root), "log", "-n", "25", "--format=COMMIT:%H", "--name-only", "--", cns_rel],
        capture_output=True,
        text=True,
        check=False,
    )
    commits_touching_py: list[str] = []
    commit_files_in_eos: dict[str, set[str]] = {}
    touched_py_files: set[str] = set()
    cur_commit: str | None = None
    cur_has_py = False
    prefix = cns_rel.rstrip("/") + "/"
    for line in log_proc.stdout.splitlines():
        if line.startswith("COMMIT:"):
            if cur_commit and cur_has_py:
                commits_touching_py.append(cur_commit)
            cur_commit = line[len("COMMIT:"):].strip()
            cur_has_py = False
            commit_files_in_eos.setdefault(cur_commit, set())
            continue
        path_str = line.strip()
        if not path_str or not path_str.startswith(prefix):
            continue
        rel_in_eos = path_str[len(prefix):]
        if cur_commit:
            commit_files_in_eos.setdefault(cur_commit, set()).add(rel_in_eos)
        if _is_excluded_from_manifest(rel_in_eos) or not rel_in_eos.endswith(".py"):
            continue
        cur_has_py = True
        touched_py_files.add(path_str)
    if cur_commit and cur_has_py:
        commits_touching_py.append(cur_commit)

    diff_proc = subprocess.run(
        ["git", "-C", str(git_root), "diff", "--name-only", "HEAD", "--", cns_rel],
        capture_output=True,
        text=True,
        check=False,
    )
    dirty_py: list[str] = []
    if diff_proc.returncode == 0:
        for line in diff_proc.stdout.splitlines():
            path_str = line.strip()
            if not path_str.startswith(prefix):
                continue
            rel_in_eos = path_str[len(prefix):]
            if not _is_excluded_from_manifest(rel_in_eos) and rel_in_eos.endswith(".py"):
                dirty_py.append(path_str)

    if dirty_py:
        raise ValueError(
            "Refusing --upgrade: CNS_MANIFEST.json is absent and working tree has uncommitted edits to shipped eos/*.py files:\n"
            + "\n".join(f"  - {p}" for p in sorted(set(dirty_py)))
            + "\nCommit or revert those edits, or pass --force to overwrite and seed CNS_MANIFEST.json."
        )

    if len(commits_touching_py) > 1:
        subsequent_commits = commits_touching_py[:-1]
        looks_like_clean_upgrades = is_valid_legacy_install and all(
            bool(
                commit_files_in_eos.get(sha, set())
                & {
                    "cns_version.py",
                    "CNS_ASSISTANT_KNOWLEDGE.md",
                    "CNS_AGENT_RULES.md",
                    "eos_version.py",
                    "EOS_ASSISTANT_KNOWLEDGE.md",
                    "EOS_AGENT_RULES.md",
                }
            )
            for sha in subsequent_commits
        )
        if not looks_like_clean_upgrades and not migrate_legacy:
            modified_list = sorted(touched_py_files)
            raise ValueError(
                "Refusing --upgrade: legacy pre-manifest EOS install (no CNS_MANIFEST.json) has multiple commits touching shipped eos/*.py files:\n"
                + "\n".join(f"  - {p}" for p in modified_list)
                + "\nIf these were prior EOS upgrades (not custom fork patches), pass --migrate-legacy to upgrade cleanly and seed CNS_MANIFEST.json (still protects active in_progress cards), or pass --force to overwrite local fork customizations."
            )
    return {"legacy_pre_manifest": is_valid_legacy_install}


def _parse_front_matter_meta(card_path: Path) -> dict:
    try:
        text = card_path.read_text(encoding="utf-8")
    except OSError:
        return {}
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return {}
    end_idx = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end_idx is None:
        return {}
    fm_lines = lines[1:end_idx]
    try:
        yaml = _import_yaml_safe()
        loaded = yaml.safe_load("\n".join(fm_lines))
        return loaded if isinstance(loaded, dict) else {}
    except Exception:
        pass
    out: dict = {}
    for raw in fm_lines:
        if not raw or raw[0].isspace() or raw.lstrip().startswith("#") or ":" not in raw:
            continue
        k, v = raw.split(":", 1)
        out[k.strip()] = v.strip().strip("'\"")
    return out


def _find_active_in_progress_cards(destination: Path) -> list[tuple[str, str, str]]:
    """Return ``[(epic_name, card_id, agent), ...]`` for active non-ledger ``in_progress`` cards."""
    active: list[tuple[str, str, str]] = []
    root = destination.resolve()
    for dirpath, dirnames, _ in os.walk(root, followlinks=False):
        cur = Path(dirpath)
        found_meta = False
        for meta_name in ("_cns", "_eos"):
            if (cur / meta_name / "EPIC.md").is_file() and (cur / meta_name / "work").is_dir():
                found_meta = True
                for card_path in sorted((cur / meta_name / "work").glob("*.md")):
                    meta = _parse_front_matter_meta(card_path)
                    if not meta:
                        continue
                    status = str(meta.get("status") or "").strip().lower()
                    if status != "in_progress":
                        continue
                    card_id = str(meta.get("id") or card_path.stem).strip()
                    stage = str(meta.get("stage") or "").strip().upper()
                    if not stage and "-" in card_id:
                        stage = card_id.split("-", 1)[0].upper()
                    if stage in LEDGER_STAGES:
                        continue
                    agent = str(meta.get("agent") or "(unassigned)").strip()
                    active.append((cur.name, card_id, agent))
                break
        if found_meta:
            dirnames[:] = [d for d in dirnames if d not in _SCAN_SKIP_DIRS and d not in ("_cns", "_eos")]
            continue
        dirnames[:] = [d for d in dirnames if d not in _SCAN_SKIP_DIRS]
    return active


def install(destination, *, with_starter: bool = False, modules=()):
    modules = _resolve_modules(modules)
    destination = Path(destination).expanduser().resolve()
    target = destination / 'cns'
    guide = destination / 'AGENTS.cns.example.md'
    for p in (target, guide):
        if p.exists() or p.is_symlink():
            raise FileExistsError(f'Refusing to overwrite {p}; inspect and merge deliberately.')
    if with_starter:
        starter_dir = destination / 'specs' / 'EPIC_000_CNS'
        if starter_dir.exists() or starter_dir.is_symlink():
            raise FileExistsError(f'Refusing to overwrite {starter_dir}; inspect before installing starter epic.')
    destination.mkdir(parents=True, exist_ok=True)
    target.mkdir()  # exclusive ownership: fails if another installer created it
    for source in sorted((ROOT / 'framework').rglob('*')):
        if _is_ignored_source_file(source):
            continue
        relative = source.relative_to(ROOT / 'framework')
        dest = target / relative
        if source.is_dir():
            dest.mkdir(exist_ok=True)
        elif source.is_file():
            with dest.open('xb') as output:
                output.write(source.read_bytes())
    config = target / 'cns_repo_config.yaml'
    config.write_text(config.read_text().replace('tool_path: framework/epic.py', 'tool_path: cns/epic.py'))
    rules_dest = target / 'CNS_AGENT_RULES.md'
    with rules_dest.open('xb') as output:
        output.write((ROOT / 'instructions/CNS_AGENT_RULES.md').read_bytes())
    disc_src = ROOT / 'instructions/EPIC_DEVELOPMENT_DISCIPLINE.md'
    if disc_src.is_file():
        with (target / 'EPIC_DEVELOPMENT_DISCIPLINE.md').open('xb') as output:
            output.write(disc_src.read_bytes())
    guide_bytes = (ROOT / 'instructions/AGENTS.example.md').read_bytes().replace(b'framework/', b'cns/')
    for name in modules:
        guide_bytes = guide_bytes.rstrip(b'\n') + b'\n\n' + MODULE_POINTERS[name].encode('utf-8') + b'\n'
    with guide.open('xb') as output:
        output.write(guide_bytes)
    for name in modules:
        for rel, data in _module_files(name):
            dest = target / 'modules' / name / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open('xb') as output:
                output.write(data)
        enable_module_in_config(config, name)
    if with_starter:
        install_starter_epic(destination)
    _write_manifest(target)
    return target


def _collect_old_manifest_paths(target: Path) -> set[str]:
    """Read file paths listed in pre-existing ``EOS_MANIFEST.json`` / ``CNS_MANIFEST.json``."""
    paths: set[str] = set()
    for name in ("EOS_MANIFEST.json", MANIFEST_FILENAME):
        cand = target / name
        if not cand.is_file() or cand.is_symlink():
            continue
        try:
            data = json.loads(cand.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        fmap = data.get("file_sha256") if isinstance(data, dict) else None
        if isinstance(fmap, dict):
            for rel in fmap:
                if isinstance(rel, str) and rel.strip():
                    paths.add(rel.strip().replace("\\", "/").lstrip("./"))
    return paths


def _is_legacy_shipped_fallback(rel_posix: str, *, include_manifest: bool = False) -> bool:
    if is_legacy_v1_shipped_rel is not None:
        return is_legacy_v1_shipped_rel(rel_posix, include_manifest=include_manifest)
    norm = rel_posix.replace("\\", "/").lstrip("./")
    if include_manifest and norm in ("EOS_MANIFEST.json", "EOS_MANIFEST.json.sig"):
        return True
    if norm in ("EOS_AGENT_RULES.md", "EOS_ASSISTANT_KNOWLEDGE.md", "EOS_DEVELOPMENT_DISCIPLINE.md", "site_assets/eos-widget.js"):
        return True
    if norm.startswith("eos_templates/"):
        return True
    return bool(re.fullmatch(r"eos_[a-z0-9_]+\.py", norm))


def _prune_legacy_shipped_files(
    target: Path,
    old_manifest_paths: set[str],
    current_shipped: set[str],
) -> list[str]:
    """Safely prune obsolete v1.x shipped framework files inside ``target`` while preserving user configs."""
    target_res = target.resolve()
    preserved_configs = PRESERVED_ON_UPGRADE - {"EOS_MANIFEST.json", "EOS_MANIFEST.json.sig"}
    pruned: list[str] = []
    for cand in sorted(target.rglob("*")):
        if "__pycache__" in cand.parts or cand.is_symlink() or not cand.is_file():
            continue
        try:
            if not cand.resolve().is_relative_to(target_res):
                continue
        except OSError:
            continue
        rel_posix = cand.relative_to(target).as_posix()
        if rel_posix in current_shipped:
            continue
        if rel_posix == MANIFEST_FILENAME or rel_posix == "CNS_MANIFEST.json.sig":
            continue
        if rel_posix in preserved_configs or rel_posix.startswith("footers/"):
            continue
        is_legacy_manifest = rel_posix in ("EOS_MANIFEST.json", "EOS_MANIFEST.json.sig")
        is_known_legacy = _is_legacy_shipped_fallback(rel_posix, include_manifest=True)
        if not (is_legacy_manifest or is_known_legacy or rel_posix in old_manifest_paths):
            continue
        try:
            cand.unlink()
            pruned.append(rel_posix)
        except OSError:
            pass

    legacy_tpl_dir = target / "eos_templates"
    if legacy_tpl_dir.is_dir() and not legacy_tpl_dir.is_symlink():
        for dirpath, _dirnames, _filenames in os.walk(legacy_tpl_dir, topdown=False, followlinks=False):
            d = Path(dirpath)
            if d.is_symlink():
                continue
            try:
                if d.resolve().is_relative_to(target_res) and not any(d.iterdir()):
                    d.rmdir()
            except OSError:
                pass
    return sorted(pruned)


def upgrade(
    destination,
    *,
    refresh_guide: bool = False,
    include_discipline: bool = True,
    modules=(),
    force: bool = False,
    migrate_legacy: bool = False,
    prune_legacy: bool = True,
    refresh_rule_blocks: bool = True,
):
    """Upgrade an existing ``<destination>/eos`` copy without touching project config or AGENTS.md.

    Refuses loudly unless ``force=True`` if shipped files were locally customized (detected via
    ``CNS_MANIFEST.json`` or pre-manifest git history) or if any non-ledger work card is
    actively ``in_progress``. Valid pre-manifest installs without custom edits (or with
    ``migrate_legacy=True``) migrate cleanly and seed ``CNS_MANIFEST.json``.

    ``modules`` installs and enables optional modules (the only case in which the ``modules:`` line of
    ``cns_repo_config.yaml`` is added or rewritten); modules already in ``eos/modules/`` are refreshed either way.
    """
    modules = _resolve_modules(modules)
    destination = Path(destination).expanduser().resolve()
    target = destination / 'cns' if (destination / 'cns').is_dir() and not (destination / 'eos').is_dir() else destination / 'eos'
    if not target.is_dir() or target.is_symlink():
        raise FileNotFoundError(f'Cannot upgrade: {target} does not exist. Run without --upgrade for a fresh install.')

    from_version = _detect_installed_version(target)
    old_manifest_paths = _collect_old_manifest_paths(target)
    drift_info = {"legacy_pre_manifest": not ((target / MANIFEST_FILENAME).exists() or (target / "EOS_MANIFEST.json").exists())}
    if not force:
        drift_info = _check_manifest_or_git_drift(destination, target, migrate_legacy=migrate_legacy)
        active_cards = _find_active_in_progress_cards(destination)
        if active_cards:
            details = "\n".join(f"  - {epic_name}/{cid} (agent: {agent})" for epic_name, cid, agent in active_cards)
            raise ValueError(
                "Refusing --upgrade while non-ledger work card(s) are actively in_progress:\n"
                + details
                + "\nWait for active agents to release, run `python3 eos/epic.py reclaim` for abandoned locks, or pass --force."
            )

    updated: list[str] = []
    preserved: list[str] = []

    for source in sorted((ROOT / 'framework').rglob('*')):
        if _is_ignored_source_file(source):
            continue
        relative = source.relative_to(ROOT / 'framework')
        rel_posix = relative.as_posix()
        dest = target / relative
        if source.is_dir():
            dest.mkdir(parents=True, exist_ok=True)
            continue
        if rel_posix in PRESERVED_ON_UPGRADE and dest.exists():
            preserved.append(rel_posix)
            continue
        if rel_posix == 'cns_repo_config.yaml' and (target / 'eos_repo_config.yaml').exists():
            if 'eos_repo_config.yaml' not in preserved:
                preserved.append('eos_repo_config.yaml')
            continue
        if rel_posix == 'cns_local_streams.yaml' and (target / 'eos_local_streams.yaml').exists():
            if 'eos_local_streams.yaml' not in preserved:
                preserved.append('eos_local_streams.yaml')
            continue
        # Preserve custom footers; only seed missing footers or update portable.md if unchanged?
        # Keep existing project footers intact when present unless it's not there yet.
        if relative.parts and relative.parts[0] == 'footers' and dest.exists():
            preserved.append(rel_posix)
            continue
        data = source.read_bytes()
        if dest.exists() and dest.read_bytes() == data:
            continue
        _atomic_copy_bytes(dest, data)
        updated.append(rel_posix)

    rules_src = ROOT / 'instructions/CNS_AGENT_RULES.md'
    if rules_src.is_file():
        rules_dest = target / 'CNS_AGENT_RULES.md'
        rules_data = rules_src.read_bytes()
        if not rules_dest.exists() or rules_dest.read_bytes() != rules_data:
            _atomic_copy_bytes(rules_dest, rules_data)
            updated.append('CNS_AGENT_RULES.md')

    # Install/update optional passive EPIC_DEVELOPMENT_DISCIPLINE.md by default on --upgrade
    # (0 always-on context cost; explicit precedence header ensures repo/global rules always win).
    disc_src = ROOT / 'instructions/EPIC_DEVELOPMENT_DISCIPLINE.md'
    disc_dest = target / 'EPIC_DEVELOPMENT_DISCIPLINE.md'
    if disc_src.is_file() and include_discipline:
        disc_data = disc_src.read_bytes()
        if not disc_dest.exists() or disc_dest.read_bytes() != disc_data:
            _atomic_copy_bytes(disc_dest, disc_data)
            updated.append('EPIC_DEVELOPMENT_DISCIPLINE.md')

    updated.extend(_sync_modules(target, modules))
    for name in modules:
        cfg_file = target / 'cns_repo_config.yaml'
        if not cfg_file.is_file() and (target / 'eos_repo_config.yaml').is_file():
            cfg_file = target / 'eos_repo_config.yaml'
        if enable_module_in_config(cfg_file, name):
            updated.append(f'{cfg_file.name} (modules: +{name})')

    for rel_preserved in sorted(PRESERVED_ON_UPGRADE):
        if (target / rel_preserved).exists() and rel_preserved not in preserved:
            preserved.append(rel_preserved)

    if refresh_guide:
        target_name = target.name
        guide_name = 'AGENTS.eos.example.md' if (target_name == 'eos' and (destination / 'AGENTS.eos.example.md').exists()) else 'AGENTS.cns.example.md'
        guide = destination / guide_name
        guide_data = (ROOT / 'instructions/AGENTS.example.md').read_bytes().replace(b'framework/', f'{target_name}/'.encode('utf-8'))
        for name in MODULES:
            if (target / 'modules' / name).is_dir():
                guide_data = guide_data.rstrip(b'\n') + b'\n\n' + MODULE_POINTERS[name].encode('utf-8') + b'\n'
        _atomic_copy_bytes(guide, guide_data)
        updated.append(guide_name)

    pruned: list[str] = []
    if prune_legacy:
        current_shipped = set(_shipped_rel_paths(target))
        pruned = _prune_legacy_shipped_files(target, old_manifest_paths, current_shipped)

    manifest_path = _write_manifest(target)

    refreshed_rules: list[str] = []
    if refresh_rule_blocks:
        try:
            import cns_doctor  # noqa: PLC0415

            refreshed_rules = cns_doctor.refresh_managed_rule_blocks(destination)
        except Exception:
            refreshed_rules = []

    return {
        'target': target,
        'from_version': from_version,
        'to_version': CNS_VERSION,
        'legacy_migration': bool(drift_info.get('legacy_pre_manifest')),
        'updated': updated,
        'pruned': pruned,
        'refreshed_rules': refreshed_rules,
        'preserved': preserved,
        'manifest': manifest_path,
    }


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--destination', type=Path, required=True)
    p.add_argument('--with-starter', action='store_true', help='on fresh install, also scaffold a 4-card onboarding epic at specs/EPIC_000_CNS and specs/CNS_HOME.md')
    p.add_argument('--upgrade', action='store_true', help='atomically upgrade existing <destination>/cns (or legacy eos) while preserving project config and AGENTS.md')
    p.add_argument('--migrate-legacy', dest='migrate_legacy', action='store_true', help='with --upgrade, migrate a valid pre-manifest install cleanly while still protecting active in_progress cards and tampered manifests')
    p.add_argument('--fix-gitignore', dest='fix_gitignore', action='store_true', help='with --upgrade, append missing SwarmCNS local artifact patterns to <destination>/.gitignore')
    p.add_argument('--no-ingest', dest='no_ingest', action='store_true', help='with --upgrade, skip automatic repo-scoped FinOps usage telemetry ingestion')
    p.add_argument('--no-prune-legacy', dest='no_prune_legacy', action='store_true', help='with --upgrade, skip pruning obsolete v1.x shipped framework files inside cns/ (or legacy eos/)')
    p.add_argument('--force', action='store_true', help='with --upgrade, proceed even if shipped files were locally modified or non-ledger cards are in_progress')
    p.add_argument('--refresh-guide', action='store_true', help='with --upgrade, also update AGENTS.cns.example.md (never touches AGENTS.md)')
    p.add_argument('--with-discipline', action='store_true', help='deprecated no-op (EPIC_DEVELOPMENT_DISCIPLINE.md is now installed/updated by default on --upgrade)')
    p.add_argument('--skip-discipline', action='store_true', help='with --upgrade, do not install or update cns/EPIC_DEVELOPMENT_DISCIPLINE.md')
    p.add_argument('--with-module', action='append', default=[], metavar='NAME',
                   help=f"install and enable an optional module (repeatable; available: {', '.join(sorted(MODULES))}). "
                        "Only for repos that need it: `theory` is for repos doing theoretical reasoning, not code-only repos")
    args = p.parse_args()
    try:
        if args.upgrade:
            res = upgrade(
                args.destination,
                refresh_guide=args.refresh_guide,
                include_discipline=not args.skip_discipline,
                modules=args.with_module,
                force=args.force,
                migrate_legacy=args.migrate_legacy,
                prune_legacy=not args.no_prune_legacy,
            )
            for n in _resolve_modules(args.with_module):
                print(f"Module {n} installed and enabled. Add this line to the repo's agent instructions "
                      f"(AGENTS.md / CLAUDE.md / .cursor/rules):\n  {MODULE_POINTERS[n]}")
            leg_tag = " [legacy pre-manifest migration -> seeded CNS_MANIFEST.json]" if res.get('legacy_migration') else ""
            pruned_list = res.get('pruned') or []
            pruned_tag = f", {len(pruned_list)} legacy pruned" if pruned_list else ""
            refreshed_list = res.get('refreshed_rules') or []
            rules_tag = f", {len(refreshed_list)} managed rule block(s) refreshed" if refreshed_list else ""
            print(
                f"Upgraded {res['target']} ({res['from_version']} -> v{res['to_version']}){leg_tag}: "
                f"{len(res['updated'])} updated{pruned_tag}{rules_tag}, "
                f"{len(res['preserved'])} project files preserved ({', '.join(res['preserved']) or 'none'})."
            )
            print(
                f"Reminder: If your local SwarmCNS Dashboard server (`epic.py site serve`) is running, "
                f"restart it and reload your browser tab so the new v{res['to_version']} UI & backend take effect."
            )
            try:
                dest_resolved = Path(args.destination).expanduser().resolve()
                target_epic = Path(res['target']) / 'epic.py'
                print("Running quick post-upgrade check...", flush=True)
                doc_cmd = [sys.executable, str(target_epic), 'doctor', '--no-epics', '--repo', str(dest_resolved)]
                if args.fix_gitignore:
                    doc_cmd.append('--fix-gitignore')
                if res.get('from_version'):
                    doc_cmd.extend(['--from-version', str(res['from_version'])])
                doc_proc = subprocess.run(
                    doc_cmd,
                    cwd=str(dest_resolved),
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=45,
                )
                if doc_proc.stdout.strip():
                    print("")
                    print(doc_proc.stdout.rstrip())
                else:
                    import cns_doctor  # noqa: E402
                    doc_report = cns_doctor.run_doctor(
                        args.destination,
                        include_global=True,
                        check_epics=False,
                        fix_gitignore=args.fix_gitignore,
                        from_version=res['from_version'],
                    )
                    print("")
                    print(cns_doctor.format_doctor_report(doc_report))
                    err_tail = (doc_proc.stderr or '').strip().splitlines()
                    target_label = Path(res['target']).name
                    if err_tail:
                        print(f"Note: target epic validation skipped ({err_tail[-1]}); run `{target_label}/epic.py doctor` with your project's Python.")
                target_label = Path(res['target']).name
                print(f"Tip: Run `python3 {target_label}/epic.py doctor` anytime for full epic-by-epic validation.", flush=True)
            except Exception as exc:  # noqa: BLE001
                target_label = Path(res['target']).name
                print(f"Note: post-upgrade doctor check skipped ({exc}); run `{target_label}/epic.py doctor` manually.")
            if not args.no_ingest and os.environ.get('CNS_SKIP_UPGRADE_INGEST', os.environ.get('EOS_SKIP_UPGRADE_INGEST')) != '1':
                try:
                    dest_resolved = Path(args.destination).expanduser().resolve()
                    target_epic = Path(res['target']) / 'epic.py'
                    print("Refreshing repo-scoped FinOps usage telemetry...", flush=True)
                    ing_proc = subprocess.run(
                        [
                            sys.executable,
                            str(target_epic),
                            'usage',
                            'ingest',
                            '--tool',
                            'all',
                            '--since-hours',
                            '168',
                            '--repo',
                            str(dest_resolved),
                            '--json',
                        ],
                        cwd=str(dest_resolved),
                        capture_output=True,
                        text=True,
                        check=False,
                        timeout=45,
                    )
                    if ing_proc.returncode == 0 and ing_proc.stdout.strip():
                        ing_data = json.loads(ing_proc.stdout)
                        n_ev = int(ing_data.get('ingested_events') or 0)
                        n_files = int(ing_data.get('files_scanned') or 0)
                        tot_cost = sum(
                            float((t_st or {}).get('cost_usd') or 0.0)
                            for t_st in (ing_data.get('by_tool') or {}).values()
                            if isinstance(t_st, dict)
                        )
                        if n_ev > 0:
                            print(
                                f"FinOps telemetry: ingested {n_ev} new event(s) across {n_files} session(s) "
                                f"(${tot_cost:.2f} est., scoped to {dest_resolved.name}; pass --no-ingest to skip)."
                            )
                        else:
                            print(
                                f"FinOps telemetry: up to date ({n_files} session(s) checked, 0 new events; pass --no-ingest to skip)."
                            )
                except Exception as exc:  # noqa: BLE001
                    target_label = Path(res['target']).name
                    print(f"Note: FinOps telemetry refresh skipped ({exc}); run `python3 {target_label}/epic.py usage ingest --tool all` anytime.")
        else:
            result = install(args.destination, with_starter=args.with_starter, modules=args.with_module)
            extra = ' and starter onboarding epic specs/EPIC_000_CNS' if args.with_starter else ''
            if args.with_module:
                extra += ' and enabled modules ' + ', '.join(f'cns/modules/{n}/' for n in _resolve_modules(args.with_module))
            print(f'Installed {result}{extra}; review AGENTS.cns.example.md and cns/CNS_AGENT_RULES.md to wire into project instructions.')
            dest_resolved = Path(args.destination).expanduser().resolve()
            if not any((p / '.git').exists() for p in (dest_resolved, *dest_resolved.parents)):
                print('WARNING: Target directory is not inside a Git repository. SwarmCNS requires Git—run `git init` before using SwarmCNS in production.')
            try:
                import cns_doctor  # noqa: E402
                print(cns_doctor.OPTIONAL_AUTOMATION_TIP)
            except Exception:  # noqa: BLE001
                pass
    except (OSError, ValueError) as exc:
        p.exit(1, str(exc) + '\n')
