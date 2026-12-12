"""PyPI distribution launcher for EOS (Epic Operating System).

Provides the ``eos`` and ``eos-mcp`` console entrypoints using pure Python
stdlib, preserving the zero-trust import boundary used by the Global Trusted
CLI (never importing untrusted ``.py`` code from ``cwd`` or ``--repo``).
"""

from __future__ import annotations

import os
import runpy
import sys
from pathlib import Path
from typing import Sequence

__version__ = "1.10.3"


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
        f"EOS framework directory not found under {bundled} or {checkout}"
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
        f"EOS instructions directory not found under {bundled} or {checkout}"
    )


def _blocked_import_paths(argv: Sequence[str], cwd: str | None = None) -> set[str]:
    """Compute repository paths that must be excluded from ``sys.path`` before execution."""
    resolved_cwd = os.path.abspath(cwd if cwd is not None else os.getcwd())
    blocked: set[str] = {resolved_cwd, os.path.join(resolved_cwd, "eos")}
    tokens = list(argv)
    for idx, tok in enumerate(tokens):
        if tok == "--repo" and idx + 1 < len(tokens):
            rp = os.path.abspath(tokens[idx + 1])
            blocked.add(rp)
            blocked.add(os.path.join(rp, "eos"))
        elif tok.startswith("--repo="):
            rp = os.path.abspath(tok.split("=", 1)[1])
            blocked.add(rp)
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
    """Run the EOS CLI (``epic.py``) with zero-trust import isolation."""
    args = list(sys.argv[1:] if argv is None else argv)
    framework_dir = resolve_framework_dir()
    epic_py = framework_dir / "epic.py"

    old_sys_path = sys.path[:]
    old_argv = sys.argv[:]
    had_trusted_rt = "EOS_TRUSTED_RUNTIME" in os.environ
    old_trusted_rt = os.environ.get("EOS_TRUSTED_RUNTIME")
    had_pkg_install = "EOS_PACKAGE_INSTALL" in os.environ
    old_pkg_install = os.environ.get("EOS_PACKAGE_INSTALL")

    sys.path[:] = _prepare_isolated_sys_path(framework_dir, args)
    os.environ.setdefault("EOS_TRUSTED_RUNTIME", "1")
    os.environ.setdefault("EOS_PACKAGE_INSTALL", "1")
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
        if had_trusted_rt:
            os.environ["EOS_TRUSTED_RUNTIME"] = old_trusted_rt or ""
        else:
            os.environ.pop("EOS_TRUSTED_RUNTIME", None)
        if had_pkg_install:
            os.environ["EOS_PACKAGE_INSTALL"] = old_pkg_install or ""
        else:
            os.environ.pop("EOS_PACKAGE_INSTALL", None)


def main_mcp(argv: Sequence[str] | None = None) -> int:
    """Run the EOS stdio MCP server (defaults to ``--profile cos`` when omitted)."""
    args = list(sys.argv[1:] if argv is None else argv)
    has_profile = any(
        tok == "--profile" or tok.startswith("--profile=") for tok in args
    )
    has_help = any(tok in ("-h", "--help") for tok in args)
    if not has_profile and not has_help:
        args = ["--profile", "cos", *args]
    return main(["mcp", "serve", *args])
