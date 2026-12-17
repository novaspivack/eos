#!/usr/bin/env python3
"""Install the out-of-repo Global Trusted SwarmCNS runtime (`~/.cns/trusted` + `~/.cns/bin/cns`).

Running `~/.cns/bin/cns --repo /path/to/untrusted-repo ...` executes ONLY the
verified framework files inside `~/.cns/trusted/` (never importing `.py` code from
the target repository) and stores `~/.cns/trusted/OFFICIAL_MANIFEST.json` so
`cns verify-repo` can detect tampered forks even if `<repo>/cns/CNS_MANIFEST.json`
or `<repo>/eos/CNS_MANIFEST.json` was rewritten by an attacker.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
_FRAMEWORK_DIR = str(ROOT / "framework")
if _FRAMEWORK_DIR not in sys.path:
    sys.path.insert(0, _FRAMEWORK_DIR)
_SCRIPTS_DIR = str(ROOT / "scripts")
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from cns_version import CNS_VERSION  # noqa: E402
from cns_trust import CORE_REQUIRED_EOS_FILES, PRESERVED_UNHASHED_EOS_FILES, is_legacy_v1_shipped_rel  # noqa: E402
import cns_service  # noqa: E402
import install_plugin  # noqa: E402

OFFICIAL_UPSTREAM_REPO = "swarmcns/swarmcns"
OFFICIAL_SOURCE_URL = "https://github.com/swarmcns/swarmcns"
PRESERVED_IN_REPO = PRESERVED_UNHASHED_EOS_FILES


def _atomic_write_bytes(dest: Path, data: bytes, *, mode: int = 0o644) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and not dest.is_symlink():
        try:
            os.chmod(dest, stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            pass
    fd, tmp_raw = tempfile.mkstemp(prefix=".cns-global.", suffix=".tmp", dir=str(dest.parent))
    tmp = Path(tmp_raw)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        os.chmod(tmp, mode)
        os.replace(tmp, dest)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def _is_ignored_global_source(path: Path) -> bool:
    return (
        "__pycache__" in path.parts
        or path.is_symlink()
        or path.suffix in (".pyc", ".pyo")
        or path.name in (".DS_Store", "Thumbs.db", "desktop.ini")
        or path.name.startswith("._")
    )


def _build_official_manifest(trusted_dir: Path) -> dict[str, object]:
    file_sha256: dict[str, str] = {}
    for p in sorted(trusted_dir.rglob("*")):
        if _is_ignored_global_source(p) or not p.is_file():
            continue
        rel = p.relative_to(trusted_dir).as_posix()
        if rel in PRESERVED_IN_REPO or rel == "OFFICIAL_MANIFEST.json" or rel == "CNS_GLOBAL_SAFETY_RULE.md":
            continue
        if rel.startswith(("footers/", "instructions/")):
            continue
        file_sha256[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return {
        "schema_version": 1,
        "cns_version": CNS_VERSION,
        "installed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "upstream_repo": OFFICIAL_UPSTREAM_REPO,
        "official_source_url": OFFICIAL_SOURCE_URL,
        "file_sha256": file_sha256,
    }


def _launcher_script(python_exe: str, trusted_dir: Path) -> str:
    py_code = (
        "import os, runpy, sys\n"
        f"TRUSTED_DIR = {str(trusted_dir)!r}\n"
        "blocked = {os.path.abspath(os.getcwd())}\n"
        "for idx, tok in enumerate(sys.argv[1:]):\n"
        "    if tok == '--repo' and idx + 2 < len(sys.argv):\n"
        "        rp = os.path.abspath(sys.argv[idx + 2])\n"
        "        blocked.add(rp)\n"
        "        blocked.add(os.path.join(rp, 'cns'))\n"
        "        blocked.add(os.path.join(rp, 'eos'))\n"
        "    elif tok.startswith('--repo='):\n"
        "        rp = os.path.abspath(tok.split('=', 1)[1])\n"
        "        blocked.add(rp)\n"
        "        blocked.add(os.path.join(rp, 'cns'))\n"
        "        blocked.add(os.path.join(rp, 'eos'))\n"
        "clean_path = [p for p in sys.path if p not in ('', '.') and os.path.abspath(p) not in blocked]\n"
        "sys.path[:] = [TRUSTED_DIR, *clean_path]\n"
        "os.environ.setdefault('CNS_TRUSTED_RUNTIME', '1')\n"
        "os.environ.setdefault('EOS_TRUSTED_RUNTIME', '1')\n"
        "sys.argv[0] = os.path.join(TRUSTED_DIR, 'epic.py')\n"
        "runpy.run_path(sys.argv[0], run_name='__main__')\n"
    )
    return (
        "#!/bin/sh\n"
        "# Trusted out-of-repo SwarmCNS CLI launcher (strips PYTHONPATH/PYTHONSTARTUP before Python starts).\n"
        "unset PYTHONPATH\n"
        "unset PYTHONSTARTUP\n"
        f"exec {shlex.quote(python_exe)} -c {shlex.quote(py_code)} \"$@\"\n"
    )


def _cns_alias_wrapper_script() -> str:
    return (
        "#!/bin/sh\n"
        "# Convenience SwarmCNS CLI alias delegating cleanly to 'cns'.\n"
        "SCRIPT_DIR=$(CDPATH= cd -- \"$(dirname -- \"$0\")\" && pwd)\n"
        "exec \"$SCRIPT_DIR/cns\" \"$@\"\n"
    )


def _legacy_eos_wrapper_script() -> str:
    return (
        "#!/bin/sh\n"
        "# Deprecated EOS compatibility alias delegating to SwarmCNS CLI.\n"
        "if [ -t 2 ] && [ -z \"${CNS_SUPPRESS_DEPRECATION_WARNING:-}\" ]; then\n"
        "  echo \"[cns] WARNING: 'eos' command is deprecated in v2.0.0; use 'cns' instead (set CNS_SUPPRESS_DEPRECATION_WARNING=1 to silence).\" >&2\n"
        "fi\n"
        "SCRIPT_DIR=$(CDPATH= cd -- \"$(dirname -- \"$0\")\" && pwd)\n"
        "exec \"$SCRIPT_DIR/cns\" \"$@\"\n"
    )


def _select_global_python(python_exe: str | None = None) -> str:
    """Select a Python interpreter for ``~/.cns/bin/cns``, preferring one with ``yaml`` installed."""
    if python_exe:
        return python_exe
    candidates: list[str] = []
    for cand in (
        sys.executable,
        shutil.which("python3"),
        "/usr/bin/python3",
        "/opt/homebrew/bin/python3",
        "/usr/local/bin/python3",
    ):
        if cand and cand not in candidates and Path(cand).is_file():
            candidates.append(cand)
    for cand in candidates:
        try:
            proc = subprocess.run(
                [cand, "-c", "import yaml"],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            if proc.returncode == 0:
                return cand
        except (OSError, subprocess.SubprocessError):
            continue
    return candidates[0] if candidates else (sys.executable or "/usr/bin/env python3")


def _resolve_global_prefix(prefix: Path | str | None = None) -> Path:
    if prefix is not None:
        return Path(prefix).expanduser().resolve()
    for env_key in ("CNS_GLOBAL_HOME", "EOS_GLOBAL_HOME"):
        env_home = os.environ.get(env_key, "").strip()
        if env_home:
            return Path(env_home).expanduser().resolve()
    return (Path.home() / ".cns").resolve()


def _sync_trusted_dir(trusted_dir: Path) -> tuple[dict[str, object], Path]:
    """Populate/refresh a read-only ``trusted/`` runtime directory and write ``OFFICIAL_MANIFEST.json``."""
    trusted_dir.mkdir(parents=True, exist_ok=True)
    trusted_res = trusted_dir.resolve()
    current_rel_files: set[str] = set()

    for src in sorted((ROOT / "framework").rglob("*")):
        if _is_ignored_global_source(src):
            continue
        rel = src.relative_to(ROOT / "framework")
        dest = trusted_dir / rel
        if src.is_dir():
            dest.mkdir(parents=True, exist_ok=True)
        elif src.is_file():
            rel_posix = rel.as_posix()
            current_rel_files.add(rel_posix)
            data = src.read_bytes()
            if rel_posix == "cns_repo_config.yaml":
                data = data.replace(b"tool_path: framework/epic.py", b"tool_path: eos/epic.py")
            _atomic_write_bytes(dest, data, mode=0o444)

    for extra_name in ("CNS_AGENT_RULES.md", "EPIC_DEVELOPMENT_DISCIPLINE.md", "CNS_GLOBAL_SAFETY_RULE.md"):
        extra_src = ROOT / "instructions" / extra_name
        if extra_src.is_file():
            current_rel_files.add(extra_name)
            _atomic_write_bytes(trusted_dir / extra_name, extra_src.read_bytes(), mode=0o444)

    for instr_name in ("AGENTS.example.md", "CNS_AGENT_RULES.md", "EPIC_DEVELOPMENT_DISCIPLINE.md"):
        instr_src = ROOT / "instructions" / instr_name
        if instr_src.is_file():
            _atomic_write_bytes(trusted_dir / "instructions" / instr_name, instr_src.read_bytes(), mode=0o444)

    opencode_src = ROOT / "plugins" / "opencode-swarmcns" / "cns.ts"
    if opencode_src.is_file() and not opencode_src.is_symlink():
        current_rel_files.add("_opencode_plugin/cns.ts")
        _atomic_write_bytes(trusted_dir / "_opencode_plugin" / "cns.ts", opencode_src.read_bytes(), mode=0o444)

    modules_root = ROOT / "modules"
    if modules_root.is_dir():
        for mod_src in sorted(modules_root.rglob("*")):
            if _is_ignored_global_source(mod_src):
                continue
            rel = mod_src.relative_to(modules_root)
            dest = trusted_dir / "modules" / rel
            if mod_src.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
            elif mod_src.is_file():
                current_rel_files.add(f"modules/{rel.as_posix()}")
                _atomic_write_bytes(dest, mod_src.read_bytes(), mode=0o444)

    # Prune obsolete legacy v1.x framework files from trusted_dir so OFFICIAL_MANIFEST.json stays synced with v2.x
    for existing in sorted(trusted_dir.rglob("*")):
        if existing.is_symlink() or not existing.is_file():
            continue
        try:
            if not existing.resolve().is_relative_to(trusted_res):
                continue
        except OSError:
            continue
        rel_posix = existing.relative_to(trusted_dir).as_posix()
        if rel_posix in current_rel_files or rel_posix == "OFFICIAL_MANIFEST.json":
            continue
        if is_legacy_v1_shipped_rel(rel_posix, include_manifest=True):
            try:
                os.chmod(existing, stat.S_IRUSR | stat.S_IWUSR)
            except OSError:
                pass
            try:
                existing.unlink()
            except OSError:
                pass

    manifest = _build_official_manifest(trusted_dir)
    _staged_v19_core = frozenset(
        {
            "cns_remote_transport.py",
            "cns_v19_gates.py",
            "cns_cross_repo.py",
            "cns_mandates.py",
        }
    )
    missing_core = [
        f
        for f in CORE_REQUIRED_EOS_FILES
        if f not in manifest["file_sha256"]
        and (f not in _staged_v19_core or (ROOT / "framework" / f).is_file())
    ]
    if missing_core:
        raise RuntimeError(
            f"Refusing global SwarmCNS install: missing required core runtime file(s) in {trusted_dir}: {', '.join(missing_core)}"
        )
    manifest_path = trusted_dir / "OFFICIAL_MANIFEST.json"
    _atomic_write_bytes(manifest_path, (json.dumps(manifest, indent=2) + "\n").encode("utf-8"), mode=0o444)
    return manifest, manifest_path


def _legacy_eos_trusted_candidates(base: Path, home_dir: Path | str | None = None) -> list[Path]:
    """Return existing non-symlink legacy ``.eos/trusted`` directories that should stay synced on ``--upgrade``."""
    candidates: list[Path] = []
    if base.name == ".cns":
        candidates.append(base.parent / ".eos" / "trusted")
    if home_dir is not None:
        candidates.append(Path(home_dir).expanduser().resolve() / ".eos" / "trusted")
    out: list[Path] = []
    seen: set[Path] = set()
    primary_trusted = (base / "trusted").resolve() if (base / "trusted").exists() else (base / "trusted")
    for cand in candidates:
        eos_parent = cand.parent
        if eos_parent.is_symlink() or cand.is_symlink() or not cand.is_dir():
            continue
        try:
            res_cand = cand.resolve()
        except OSError:
            continue
        if res_cand == primary_trusted or res_cand in seen:
            continue
        seen.add(res_cand)
        out.append(cand)
    return out


def install_global_cns(
    prefix: Path | str | None = None,
    *,
    python_exe: str | None = None,
    install_global_rule_to: Path | str | None = None,
    upgrade: bool = False,
    force: bool = False,
    home_dir: Path | str | None = None,
) -> dict[str, Path]:
    """Install read-only official SwarmCNS runtime to ``<prefix>/trusted`` and launcher to ``<prefix>/bin/cns``."""
    base = _resolve_global_prefix(prefix)
    trusted_dir = base / "trusted"
    bin_dir = base / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)

    _manifest, manifest_path = _sync_trusted_dir(trusted_dir)

    legacy_manifest_paths: list[Path] = []
    if upgrade:
        for legacy_trusted in _legacy_eos_trusted_candidates(base, home_dir=home_dir):
            _l_manifest, l_manifest_path = _sync_trusted_dir(legacy_trusted)
            legacy_manifest_paths.append(l_manifest_path)

    launcher_path = bin_dir / "cns"
    scns_launcher_path = bin_dir / "scns"
    swarmcns_launcher_path = bin_dir / "swarmcns"
    legacy_launcher_path = bin_dir / "eos"
    py = _select_global_python(python_exe)
    _atomic_write_bytes(launcher_path, _launcher_script(py, trusted_dir).encode("utf-8"), mode=0o755)
    _atomic_write_bytes(scns_launcher_path, _cns_alias_wrapper_script().encode("utf-8"), mode=0o755)
    _atomic_write_bytes(swarmcns_launcher_path, _cns_alias_wrapper_script().encode("utf-8"), mode=0o755)
    _atomic_write_bytes(legacy_launcher_path, _legacy_eos_wrapper_script().encode("utf-8"), mode=0o755)

    out: dict[str, Path] = {
        "prefix": base,
        "trusted_dir": trusted_dir,
        "manifest_path": manifest_path,
        "launcher_path": launcher_path,
        "scns_launcher_path": scns_launcher_path,
        "swarmcns_launcher_path": swarmcns_launcher_path,
        "legacy_launcher_path": legacy_launcher_path,
    }
    if legacy_manifest_paths:
        out["legacy_manifest_path"] = legacy_manifest_paths[0]
    if install_global_rule_to is not None:
        rule_dest_dir = Path(install_global_rule_to).expanduser().resolve()
        rule_dest_dir.mkdir(parents=True, exist_ok=True)
        rule_dest = rule_dest_dir / "cns-global-safety.md"
        legacy_rule_dest = rule_dest_dir / "eos-global-safety.md"
        rule_src = ROOT / "instructions" / "CNS_GLOBAL_SAFETY_RULE.md"
        existing_rule = rule_dest if rule_dest.exists() else (legacy_rule_dest if legacy_rule_dest.exists() else None)
        if existing_rule is not None and not (upgrade or force):
            out["global_rule_preserved"] = existing_rule
        else:
            rule_bytes = rule_src.read_bytes()
            _atomic_write_bytes(rule_dest, rule_bytes, mode=0o644)
            if legacy_rule_dest.exists() and not legacy_rule_dest.is_symlink():
                _atomic_write_bytes(legacy_rule_dest, rule_bytes, mode=0o644)
            out["global_rule_path"] = rule_dest
    return out


install_global_eos = install_global_cns


def _audit_global_rules_and_plugins(current_version: str, *, home_dir: Path | None = None) -> dict[str, Any]:
    """Read-only hygiene scan after global install/upgrade: detect stale global IDE rules or IDE plugins."""
    stale_rules: list[dict[str, Any]] = []
    stale_plugins: list[dict[str, Any]] = []
    plugin_upgrade_hint: str | None = None
    raw_home = home_dir if home_dir is not None else Path.home()
    eff_home = Path(raw_home).expanduser()
    try:
        eff_home = eff_home.resolve()
    except OSError:
        pass
    try:
        import cns_doctor
        import cns_rules_lint

        for gf in cns_rules_lint._discover_global_rule_files(eff_home):
            try:
                gtext = gf.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if "eos" not in gtext.lower():
                continue
            for lineno, stale_v, _excerpt in cns_doctor._find_stale_eos_version_refs(gf, current_version):
                stale_rules.append({"path": str(gf), "line": lineno, "stale_version": stale_v})
    except Exception:  # noqa: BLE001
        pass

    def _parse_sv(ver: str | None) -> tuple[int, int, int] | None:
        if not ver:
            return None
        parts = ver.strip().lstrip("v").split("-")[0].split(".")
        if len(parts) < 2 or not all(pt.isdigit() for pt in parts[:3]):
            return None
        nums = [int(pt) for pt in parts[:3]]
        while len(nums) < 3:
            nums.append(0)
        return (nums[0], nums[1], nums[2])

    cur_sv = _parse_sv(current_version)
    for p in install_plugin.detect_installed_plugins(home_dir=eff_home):
        pver = p.get("version")
        p_sv = _parse_sv(str(pver) if pver else None)
        is_stale = p_sv is None or (cur_sv is not None and p_sv < cur_sv)
        if is_stale:
            stale_plugins.append(
                {
                    "target": p["target"],
                    "install_dir": p["install_dir"],
                    "manifest_path": p["manifest_path"],
                    "installed_version": pver,
                    "expected_version": current_version,
                    "legacy_unstamped": bool(p.get("legacy_unstamped")),
                }
            )

    if len(stale_plugins) == 1:
        sp = stale_plugins[0]
        ver_label = f"on v{sp['installed_version']}" if sp["installed_version"] else "un-stamped (legacy)"
        target_label = "Antigravity" if sp["target"] == "antigravity" else sp["target"].capitalize()
        plugin_upgrade_hint = (
            f"{target_label} SwarmCNS plugin at {sp['install_dir']} is {ver_label} "
            f"(expected v{current_version}); run: python3 scripts/install_plugin.py --target {sp['target']} --upgrade "
            "(or --target all --upgrade)"
        )
    elif len(stale_plugins) > 1:
        summary = ", ".join(
            f"{sp['target']} ({'v' + sp['installed_version'] if sp['installed_version'] else 'un-stamped'})"
            for sp in stale_plugins
        )
        plugin_upgrade_hint = (
            f"{len(stale_plugins)} SwarmCNS IDE plugins differ from v{current_version} ({summary}); "
            "run: python3 scripts/install_plugin.py --target all --upgrade"
        )

    return {
        "stale_global_rules": stale_rules,
        "stale_plugins": stale_plugins,
        "plugin_upgrade_hint": plugin_upgrade_hint,
    }


def _maybe_restart_dashboard_service(
    *,
    upgrade: bool,
    no_restart_service: bool,
    dry_run: bool,
    home_dir: Path | None = None,
    target_dir: Path | None = None,
    os_name: str | None = None,
    subprocess_runner: Any | None = None,
) -> dict[str, Any]:
    """On ``--upgrade``, gracefully restart an already-installed opt-in Dashboard service (never installs new daemons)."""
    if not upgrade or no_restart_service:
        return {
            "checked": False,
            "installed": False,
            "dashboard_service_restarted": False,
            "message": None,
            "warning": None,
        }
    raw_home = home_dir if home_dir is not None else Path.home()
    eff_home = Path(raw_home).expanduser()
    try:
        eff_home = eff_home.resolve()
    except OSError:
        pass

    try:
        installed = cns_service.is_service_installed(
            "dashboard",
            os_name=os_name,
            target_dir=target_dir,
            home_dir=home_dir,
        )
    except Exception as exc:  # noqa: BLE001
        return {
            "checked": True,
            "installed": False,
            "dashboard_service_restarted": False,
            "message": None,
            "warning": f"Skipped dashboard service restart check: {exc}",
        }

    if not installed:
        return {
            "checked": True,
            "installed": False,
            "dashboard_service_restarted": False,
            "message": None,
            "warning": None,
        }

    try:
        rst = cns_service.restart_services(
            None,
            services=("dashboard",),
            os_name=os_name,
            target_dir=target_dir,
            home_dir=home_dir,
            dry_run=dry_run,
            subprocess_runner=subprocess_runner,
        )
    except Exception as exc:  # noqa: BLE001
        return {
            "checked": True,
            "installed": True,
            "dashboard_service_restarted": False,
            "message": None,
            "warning": f"Dashboard service restart failed (upgrade succeeded): {exc}",
        }

    if dry_run:
        return {
            "checked": True,
            "installed": True,
            "dashboard_service_restarted": False,
            "dry_run_would_restart": bool(rst.get("planned")),
            "message": "Dry run: installed SwarmCNS Dashboard service would be restarted.",
            "warning": None,
            "detail": rst,
        }
    if rst.get("restarted"):
        method = rst["restarted"][0].get("method", "restart")
        return {
            "checked": True,
            "installed": True,
            "dashboard_service_restarted": True,
            "message": f"Restarted installed SwarmCNS Dashboard service ({method}).",
            "warning": None,
            "detail": rst,
        }
    if rst.get("failed"):
        err = rst["failed"][0].get("error", "unknown error")
        return {
            "checked": True,
            "installed": True,
            "dashboard_service_restarted": False,
            "message": None,
            "warning": f"Dashboard service restart failed (upgrade succeeded): {err}",
            "detail": rst,
        }
    reason = (rst.get("skipped") or [{}])[0].get("reason", "skipped")
    return {
        "checked": True,
        "installed": True,
        "dashboard_service_restarted": False,
        "message": f"Installed SwarmCNS Dashboard service detected (restart skipped: {reason}).",
        "warning": None,
        "detail": rst,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--prefix", type=Path, default=None, help="target global SwarmCNS prefix (default: ~/.cns)")
    ap.add_argument(
        "--install-rule-dir",
        type=Path,
        default=None,
        help="optional global agent rules directory (e.g. ~/.gemini/config/rules) to write cns-global-safety.md",
    )
    ap.add_argument("--upgrade", action="store_true", help="update an existing cns-global-safety.md / eos-global-safety.md rule file")
    ap.add_argument("--force", action="store_true", help="overwrite an existing cns-global-safety.md / eos-global-safety.md rule file")
    ap.add_argument(
        "--upgrade-plugins",
        action="store_true",
        help="after installing/upgrading ~/.cns/trusted, also upgrade every already-installed IDE plugin",
    )
    ap.add_argument("--dry-run", action="store_true", help="preview planned plugin upgrades without modifying disk")
    ap.add_argument(
        "--home-dir",
        type=Path,
        default=None,
        help="optional user home override when auditing or upgrading IDE plugins (default: ~)",
    )
    ap.add_argument("--no-global-audit", action="store_true", help="skip read-only stale global IDE rule / plugin check")
    ap.add_argument(
        "--no-restart-service",
        dest="no_restart_service",
        action="store_true",
        help="skip restarting an already-installed SwarmCNS Dashboard background service on --upgrade",
    )
    ap.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    args = ap.parse_args(argv)
    if args.dry_run:
        eff_prefix = _resolve_global_prefix(args.prefix)
        res: dict[str, Any] = {
            "prefix": eff_prefix,
            "trusted_dir": eff_prefix / "trusted",
            "manifest_path": eff_prefix / "trusted" / "OFFICIAL_MANIFEST.json",
            "launcher_path": eff_prefix / "bin" / "cns",
            "legacy_launcher_path": eff_prefix / "bin" / "eos",
            "dry_run": True,
        }
        if args.upgrade:
            legacy_cands = _legacy_eos_trusted_candidates(eff_prefix, home_dir=args.home_dir)
            if legacy_cands:
                res["legacy_manifest_path"] = legacy_cands[0] / "OFFICIAL_MANIFEST.json"
    else:
        res = install_global_cns(
            args.prefix,
            install_global_rule_to=args.install_rule_dir,
            upgrade=args.upgrade,
            force=args.force,
            home_dir=args.home_dir,
        )
    upgraded_plugins: dict[str, Any] | None = None
    if args.upgrade_plugins:
        upgraded_plugins = install_plugin.upgrade_installed_plugins(
            home_dir=args.home_dir,
            dry_run=args.dry_run,
            cns_home=res["prefix"],
        )
    audit = (
        {"stale_global_rules": [], "stale_plugins": [], "plugin_upgrade_hint": None}
        if args.no_global_audit
        else _audit_global_rules_and_plugins(CNS_VERSION, home_dir=args.home_dir)
    )
    svc_restart = _maybe_restart_dashboard_service(
        upgrade=args.upgrade,
        no_restart_service=args.no_restart_service,
        dry_run=args.dry_run,
        home_dir=args.home_dir,
    )
    if args.as_json:
        payload: dict[str, Any] = {k: (str(v) if isinstance(v, Path) else v) for k, v in res.items()}
        payload["stale_global_rules"] = audit["stale_global_rules"]
        payload["stale_plugins"] = audit["stale_plugins"]
        payload["dashboard_service_restarted"] = bool(svc_restart["dashboard_service_restarted"])
        if svc_restart.get("message"):
            payload["dashboard_service_message"] = svc_restart["message"]
        if svc_restart.get("warning"):
            payload["dashboard_service_warning"] = svc_restart["warning"]
        if audit["plugin_upgrade_hint"]:
            payload["plugin_upgrade_hint"] = audit["plugin_upgrade_hint"]
        if upgraded_plugins is not None:
            payload["upgraded_plugins"] = upgraded_plugins
        print(json.dumps(payload, indent=2))
    else:
        if args.dry_run:
            print(f"Dry run: official SwarmCNS v{CNS_VERSION} trusted runtime target:")
        else:
            print(f"Installed official SwarmCNS v{CNS_VERSION} trusted runtime:")
        print(f"  Launcher:          {res['launcher_path']} (legacy alias: {res['legacy_launcher_path']})")
        print(f"  Trusted runtime:   {res['trusted_dir']} (read-only 0444)")
        print(f"  Official manifest: {res['manifest_path']}")
        if "legacy_manifest_path" in res:
            print(f"  Legacy manifest:   {res['legacy_manifest_path']}")
        if "global_rule_path" in res:
            print(f"  Global agent rule: {res['global_rule_path']}")
        if upgraded_plugins is not None:
            print(f"\nIDE plugins: {upgraded_plugins['message']}")
            for item in upgraded_plugins["results"]:
                print(f"  - {item['target']}: {item['status']} ({item['install_dir']})")
        if audit["stale_global_rules"]:
            print("\n⚠️  Stale SwarmCNS/EOS version references detected in global IDE rules:")
            for hit in audit["stale_global_rules"]:
                print(
                    f"  - {hit['path']}:{hit['line']} references older v{hit['stale_version']} "
                    f"(consider removing hardcoded upper version numbers so global rules stay version-agnostic)"
                )
        if audit["plugin_upgrade_hint"]:
            print(f"\n⚠️  {audit['plugin_upgrade_hint']}")
        if svc_restart.get("message"):
            print(f"\n{svc_restart['message']}")
        if svc_restart.get("warning"):
            print(f"\n⚠️  {svc_restart['warning']}")
        print(f'\nAdd `{res["launcher_path"].parent}` to your PATH, then verify external repos safely with:')
        print("  cns verify-repo --strict --repo /path/to/repo")
    return 0 if (upgraded_plugins is None or upgraded_plugins.get("ok")) else 1


if __name__ == "__main__":
    raise SystemExit(main())
