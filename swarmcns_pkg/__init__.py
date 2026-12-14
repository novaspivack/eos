"""PyPI distribution launcher for SwarmCNS.

Provides the ``cns`` and ``cns-mcp`` console entrypoints (plus
deprecated ``eos`` / ``eos-mcp`` aliases with a 12-month / v3.0 sunset) using
pure Python stdlib, preserving the zero-trust import boundary used by the
Global Trusted CLI (never importing untrusted ``.py`` code from ``cwd`` or
``--repo``).
"""

from __future__ import annotations

import os
import runpy
import sys
from pathlib import Path
from typing import Sequence

__version__ = "2.2.2"


def resolve_framework_dir() -> Path:
    """Locate the packaged ``_framework`` directory (or repo ``framework/`` in a checkout)."""
    pkg_dir = Path(__file__).resolve().parent
    bundled = pkg_dir / "_framework"
    if (bundled / "epic.py").is_file():
        return bundled
    checkout = pkg_dir.parent / "framework"
    if (checkout / "epic.py").is_file():
        return checkout
    raise FileNotFoundError(
        f"SwarmCNS framework directory not found under {bundled} or {checkout}"
    )


def resolve_instructions_dir() -> Path:
    """Locate the packaged ``_instructions`` directory (or repo ``instructions/`` in a checkout)."""
    pkg_dir = Path(__file__).resolve().parent
    bundled = pkg_dir / "_instructions"
    if bundled.is_dir() and not bundled.is_symlink():
        return bundled
    checkout = pkg_dir.parent / "instructions"
    if checkout.is_dir() and not checkout.is_symlink():
        return checkout
    raise FileNotFoundError(
        f"SwarmCNS instructions directory not found under {bundled} or {checkout}"
    )


def _blocked_import_paths(argv: Sequence[str], cwd: str | None = None) -> set[str]:
    """Compute repository paths that must be excluded from ``sys.path`` before execution."""
    resolved_cwd = os.path.abspath(cwd if cwd is not None else os.getcwd())
    blocked: set[str] = {
        resolved_cwd,
        os.path.join(resolved_cwd, "cns"),
        os.path.join(resolved_cwd, "eos"),
    }
    tokens = list(argv)
    for idx, tok in enumerate(tokens):
        if tok == "--repo" and idx + 1 < len(tokens):
            rp = os.path.abspath(tokens[idx + 1])
            blocked.add(rp)
            blocked.add(os.path.join(rp, "cns"))
            blocked.add(os.path.join(rp, "eos"))
        elif tok.startswith("--repo="):
            rp = os.path.abspath(tok.split("=", 1)[1])
            blocked.add(rp)
            blocked.add(os.path.join(rp, "cns"))
            blocked.add(os.path.join(rp, "eos"))
    return blocked


def _prepare_isolated_sys_path(
    framework_dir: Path,
    argv: Sequence[str],
    *,
    current_sys_path: Sequence[str] | None = None,
    cwd: str | None = None,
) -> list[str]:
    """Return a clean ``sys.path`` starting with ``framework_dir`` and excluding untrusted repo paths."""
    blocked = _blocked_import_paths(argv, cwd=cwd)
    base = list(sys.path if current_sys_path is None else current_sys_path)
    fw_str = str(framework_dir.resolve())
    clean: list[str] = []
    for entry in base:
        if entry in ("", "."):
            continue
        abs_entry = os.path.abspath(entry)
        if abs_entry in blocked or abs_entry == fw_str:
            continue
        clean.append(entry)
    return [fw_str, *clean]


def main(argv: Sequence[str] | None = None) -> int:
    """Run the SwarmCNS CLI (``epic.py``) with zero-trust import isolation."""
    args = list(sys.argv[1:] if argv is None else argv)
    framework_dir = resolve_framework_dir()
    epic_py = framework_dir / "epic.py"

    old_sys_path = sys.path[:]
    old_argv = sys.argv[:]
    env_keys = (
        "CNS_TRUSTED_RUNTIME",
        "EOS_TRUSTED_RUNTIME",
        "CNS_PACKAGE_INSTALL",
        "EOS_PACKAGE_INSTALL",
    )
    saved_env = {k: (k in os.environ, os.environ.get(k)) for k in env_keys}

    sys.path[:] = _prepare_isolated_sys_path(framework_dir, args)
    for k in env_keys:
        os.environ.setdefault(k, "1")
    sys.argv = [str(epic_py), *args]
    try:
        runpy.run_path(str(epic_py), run_name="__main__")
        return 0
    except SystemExit as exc:
        if exc.code is None:
            return 0
        if isinstance(exc.code, int):
            return exc.code
        print(str(exc.code), file=sys.stderr)
        return 1
    finally:
        sys.argv = old_argv
        sys.path[:] = old_sys_path
        for k, (existed, val) in saved_env.items():
            if existed:
                os.environ[k] = val or ""
            else:
                os.environ.pop(k, None)


def main_mcp(argv: Sequence[str] | None = None) -> int:
    """Run the SwarmCNS stdio MCP server (defaults to ``--profile core`` when omitted)."""
    args = list(sys.argv[1:] if argv is None else argv)
    has_profile = any(
        tok == "--profile" or tok.startswith("--profile=") for tok in args
    )
    has_help = any(tok in ("-h", "--help") for tok in args)
    if not has_profile and not has_help:
        args = ["--profile", "core", *args]
    return main(["mcp", "serve", *args])


def _emit_legacy_cli_deprecation(old_cmd: str, new_cmd: str) -> None:
    if os.environ.get("CNS_SUPPRESS_DEPRECATION_WARNING"):
        return
    if not sys.stderr.isatty():
        return
    print(
        f"Warning: `{old_cmd}` is deprecated (12-month / v3.0 sunset); use `{new_cmd}` instead. "
        "Set CNS_SUPPRESS_DEPRECATION_WARNING=1 to silence.",
        file=sys.stderr,
    )


def main_legacy_eos(argv: Sequence[str] | None = None) -> int:
    """Deprecated ``eos`` CLI alias forwarding to ``cns`` (sunset v3.0)."""
    _emit_legacy_cli_deprecation("eos", "cns")
    return main(argv)


def main_legacy_eos_mcp(argv: Sequence[str] | None = None) -> int:
    """Deprecated ``eos-mcp`` CLI alias forwarding to ``cns-mcp`` (sunset v3.0)."""
    _emit_legacy_cli_deprecation("eos-mcp", "cns-mcp")
    return main_mcp(argv)
