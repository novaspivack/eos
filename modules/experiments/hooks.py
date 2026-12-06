"""Hooks the EOS core calls only when the repo config enables this module (``modules: [experiments]``).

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
    from . import experiments  # noqa: E402
except ImportError:
    import experiments  # noqa: E402

MODULE_NAME = experiments.MODULE_NAME
EXTRA_STAGES = experiments.EXTRA_STAGES
CARD_SCHEMA = experiments.CARD_SCHEMA


def validate(epic: Any, cards: dict, rep: Any) -> None:
    """Validate experiment cards, locked eval SHA-256, keep/beam rules, and ledger JSONL."""
    experiments.validate(epic, cards, rep)


def register_cli(subparsers: Any, common_parent: Any) -> None:
    """Register ``epic.py exp ...`` subcommands."""
    experiments.register_cli(subparsers, common_parent)


def site_snapshot(repo_root: Any) -> dict[str, Any]:
    """Return JSON-primitive Dashboard projection under ``snapshot['modules']['experiments']``."""
    return experiments.site_snapshot(repo_root)
