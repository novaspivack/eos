#!/usr/bin/env python3
"""Thin CLI wrapper delegating to ``framework/cns_sim.py::main``."""

from __future__ import annotations

from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_DIR = str(REPO_ROOT / "framework")
if FRAMEWORK_DIR not in sys.path:
    sys.path.insert(0, FRAMEWORK_DIR)

import cns_sim  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    """Delegate execution to ``cns_sim.main``."""
    return int(cns_sim.main(argv))


if __name__ == "__main__":
    raise SystemExit(main())
