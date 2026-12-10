"""Hooks the EOS core calls only when the repo config enables this module (``modules: [releases]``).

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
    from . import releases  # noqa: E402
except ImportError:
    import releases  # noqa: E402

MODULE_NAME = releases.MODULE_NAME
EXTRA_STAGES = releases.EXTRA_STAGES
CARD_SCHEMA = releases.CARD_SCHEMA
RELEASE_FORMAL_QA_GATE_DECISIONS = releases.RELEASE_FORMAL_QA_GATE_DECISIONS
RELEASE_PLAYBOOK_PROFILES = releases.RELEASE_PLAYBOOK_PROFILES
evaluate_release_formal_qa_gate = releases.evaluate_release_formal_qa_gate
init_release_playbook = releases.init_release_playbook
load_release_playbook_config = releases.load_release_playbook_config
run_release_gate_check = releases.run_release_gate_check


def validate(epic: Any, cards: dict, rep: Any) -> None:
    """Validate release gates on ``REL-*`` cards and postmortem links on ``INC-*`` cards."""
    releases.validate(epic, cards, rep)


def register_cli(subparsers: Any, common_parent: Any) -> None:
    """Register ``epic.py rel ...`` subcommands."""
    releases.register_cli(subparsers, common_parent)


def site_snapshot(repo_root: Any, exclude_private: bool = False) -> dict[str, Any]:
    """Return JSON-primitive Dashboard projection under ``snapshot['modules']['releases']``."""
    return releases.site_snapshot(repo_root, exclude_private=exclude_private)
