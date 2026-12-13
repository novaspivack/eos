#!/usr/bin/env python3
"""Portable $0 Real-Process EOS Sim-Lab runner for consuming repository CI."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def _find_eos_sim_module():
    here = Path(__file__).resolve()
    candidates = [
        Path.cwd() / "eos" / "cns_sim.py",
        Path.cwd() / "framework" / "cns_sim.py",
    ]
    if len(here.parents) > 2:
        candidates = [
            here.parents[2] / "eos" / "cns_sim.py",
            here.parents[2] / "framework" / "cns_sim.py",
            *candidates,
        ]
    for cand in candidates:
        if cand.is_file() and not cand.is_symlink():
            fw_dir = str(cand.parent)
            if fw_dir not in sys.path:
                sys.path.insert(0, fw_dir)
            import cns_sim  # type: ignore[import-not-found]
            return cns_sim
    try:
        import swarmcns_pkg  # type: ignore[import-not-found]

        fw_dir = str(swarmcns_pkg.resolve_framework_dir())
        if fw_dir not in sys.path:
            sys.path.insert(0, fw_dir)
        import cns_sim  # type: ignore[import-not-found]
        return cns_sim
    except ImportError:
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the portable $0 EOS real-process Digital-Twin Sim-Lab."
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON summary.")
    parser.add_argument(
        "--keep-temp",
        action="store_true",
        help="Preserve the temporary simulation repository for inspection.",
    )
    args = parser.parse_args(argv)

    cns_sim = _find_eos_sim_module()
    if cns_sim is not None:
        cli_args: list[str] = []
        if args.json:
            cli_args.append("--json")
        if args.keep_temp:
            cli_args.append("--keep-temp")
        return int(cns_sim.main(cli_args))

    cns_bin = shutil.which("eos")
    if cns_bin:
        cmd = [cns_bin, "sim-lab"]
        if args.json:
            cmd.append("--json")
        if args.keep_temp:
            cmd.append("--keep-temp")
        proc = subprocess.run(cmd, check=False)
        return int(proc.returncode)

    print(
        "ERROR: Unable to locate cns_sim (eos/cns_sim.py, framework/cns_sim.py, or swarmcns_pkg).",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
