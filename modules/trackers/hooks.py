"""Hooks the EOS core calls only when the repo config enables this module (``modules: [trackers]``).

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
    """Validate tracker-linked cards for duplicate links, external origin metadata, and PII safety."""
    bridge.validate(epic, cards, rep)


def register_cli(subparsers: Any, common_parent: Any) -> None:
    """Register ``epic.py sync ...`` subcommands."""
    bridge.register_cli(subparsers, common_parent)


def site_snapshot(repo_root: Any) -> dict[str, Any]:
    """Return JSON-primitive Dashboard projection under ``snapshot['modules']['trackers']``."""
    return bridge.site_snapshot(repo_root)
