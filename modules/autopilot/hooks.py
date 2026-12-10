"""Hooks the EOS core calls only when the repo config enables this module (``modules: [autopilot]``).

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
    from . import autopilot  # noqa: E402
except ImportError:
    import autopilot  # type: ignore[no-redef]

MODULE_NAME = autopilot.MODULE_NAME
EXTRA_STAGES = autopilot.EXTRA_STAGES
CARD_SCHEMA = autopilot.CARD_SCHEMA


def module_metadata() -> dict[str, Any]:
    """Return metadata for the opt-in ``autopilot`` module."""
    return autopilot.module_metadata()


def validate(epic: Any, cards: dict, rep: Any) -> None:
    """Validate optional ``autopilot:`` configuration when the module is enabled."""
    autopilot.validate(epic, cards, rep)


def register_cli(subparsers: Any, common_parent: Any) -> None:
    """Register ``epic.py dispatch ...`` subcommands."""
    autopilot.register_cli(subparsers, common_parent)


def site_snapshot(repo_root: Any, *, exclude_private: bool = False) -> dict[str, Any]:
    """Return JSON-primitive Dashboard projection under ``snapshot['modules']['autopilot']``."""
    return autopilot.site_snapshot(repo_root, exclude_private=exclude_private)


dispatch_epic = autopilot.dispatch_epic
dispatch_multi_wave = autopilot.dispatch_multi_wave
dispatch_from_reflex = autopilot.dispatch_from_reflex
reconcile_autopilot_crash_journal = autopilot.reconcile_autopilot_crash_journal
open_guarded_autopilot_pr = autopilot.open_guarded_autopilot_pr
tombstone_results_ledger = autopilot.tombstone_results_ledger

__all__ = [
    "CARD_SCHEMA",
    "EXTRA_STAGES",
    "MODULE_NAME",
    "dispatch_epic",
    "dispatch_from_reflex",
    "dispatch_multi_wave",
    "module_metadata",
    "open_guarded_autopilot_pr",
    "reconcile_autopilot_crash_journal",
    "register_cli",
    "site_snapshot",
    "tombstone_results_ledger",
    "validate",
]
