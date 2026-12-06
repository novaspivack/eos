"""Hooks the EOS core calls only when the repo config enables this module (``modules: [ops]``).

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
    from . import ops  # noqa: E402
except ImportError:
    import ops  # noqa: E402

MODULE_NAME = ops.MODULE_NAME
CARD_SCHEMA = ops.CARD_SCHEMA


def ops_due(repo_root: Any, days: int = 7, *, include_closed: bool = False, exclude_private: bool = False) -> dict[str, Any]:
    """Return overdue & upcoming CRM follow-ups within ``days`` (exported for Chief of Staff MCP)."""
    return ops.ops_due(repo_root, days=days, include_closed=include_closed, exclude_private=exclude_private)


def validate(epic: Any, cards: dict, rep: Any) -> None:
    """Enforce ``cadence_days`` and the hard PII-commit guard on non-gitignored ``CRM-*`` cards."""
    ops.validate(epic, cards, rep)


def register_cli(subparsers: Any, common_parent: Any) -> None:
    """Register ``epic.py ops ...`` subcommands."""
    ops.register_cli(subparsers, common_parent)


def site_snapshot(repo_root: Any) -> dict[str, Any]:
    """Return JSON-primitive Dashboard projection under ``snapshot['modules']['ops']``."""
    return ops.site_snapshot(repo_root)
