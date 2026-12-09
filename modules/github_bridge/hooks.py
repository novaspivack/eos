"""Hooks the EOS core calls only when the repo config enables this module (``modules: [github_bridge]``).

With the module off, the core never imports this file and its behaviour is unchanged.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

try:
    from . import bridge  # noqa: E402
except ImportError:
    import bridge  # noqa: E402

MODULE_NAME = bridge.MODULE_NAME
CARD_SCHEMA = bridge.CARD_SCHEMA


def validate(epic: Any, cards: dict, rep: Any) -> None:
    """Validate GitHub-linked cards for duplicate ``external_refs`` and external origin metadata."""
    bridge.validate(epic, cards, rep)


def register_cli(subparsers: Any, common_parent: Any) -> None:
    """Register ``epic.py gh ...`` subcommands (including ``check-pr``)."""
    bridge.register_cli(subparsers, common_parent)


def site_snapshot(repo_root: Any) -> dict[str, Any]:
    """Return JSON-primitive Dashboard projection under ``snapshot['modules']['github_bridge']``."""
    return bridge.site_snapshot(repo_root)
