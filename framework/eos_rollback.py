"""Causal Decision Rollback Saga Facade for EOS (v1.9.1).

Pure Python 3.9+ stdlib + sibling core EOS modules only. Provides a clean
standalone import surface (``eos_rollback``) decoupling rollback saga
execution, planning, gate evaluation, and saga inspection from ``epic.py``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

try:
    import eos_mandates
    import eos_v19_gates
except ImportError:  # pragma: no cover - package-relative fallback
    from . import eos_mandates, eos_v19_gates


def evaluate_decision_rollback_gate(
    decision_known: bool,
    preview_sha_matches: bool,
    human_commit_guard_clear: bool,
    diamond_dependency_clear: bool,
    all_external_effects_reversible: bool,
    has_unmerged_in_progress_cards: bool,
) -> str:
    """Delegate to the 64-state Causal Decision Rollback finite gate."""
    return eos_v19_gates.evaluate_decision_rollback_gate(
        decision_known=decision_known,
        preview_sha_matches=preview_sha_matches,
        human_commit_guard_clear=human_commit_guard_clear,
        diamond_dependency_clear=diamond_dependency_clear,
        all_external_effects_reversible=all_external_effects_reversible,
        has_unmerged_in_progress_cards=has_unmerged_in_progress_cards,
    )


def plan_decision_rollback(
    repo_root: Path | str,
    decision_id: str,
    *,
    cards_by_id: Mapping[str, Any] | None = None,
    merged_commits: Mapping[str, Sequence[str]] | None = None,
    human_commits_by_card: Mapping[str, Sequence[str]] | None = None,
    kept_decisions: Sequence[str] = (),
    external_effects: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """Build a causal rollback blast-radius plan via ``eos_mandates``."""
    return eos_mandates.plan_decision_rollback(
        repo_root,
        decision_id,
        cards_by_id=cards_by_id,
        merged_commits=merged_commits,
        human_commits_by_card=human_commits_by_card,
        kept_decisions=kept_decisions,
        external_effects=external_effects,
    )


def execute_decision_rollback(
    repo_root: Path | str,
    decision_id: str,
    *,
    dry_run: bool = False,
    reason: str = "",
    confirm_sha: str = "",
    narrow_rule: bool = False,
    resume: bool = False,
    actor: str = "human",
    kept_decisions: tuple[str, ...] | list[str] = (),
    saga_id: str | None = None,
    transport_fn: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Execute the 6-step idempotent Causal Decision Rollback Saga (or Step 0 ``--dry-run`` preview)."""
    try:
        import epic as _epic_mod
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import epic as _epic_mod
    return _epic_mod.execute_decision_rollback(
        repo_root,
        decision_id,
        dry_run=dry_run,
        reason=reason,
        confirm_sha=confirm_sha,
        narrow_rule=narrow_rule,
        resume=resume,
        actor=actor,
        kept_decisions=kept_decisions,
        saga_id=saga_id,
        transport_fn=transport_fn,
    )


def load_rollback_saga(repo_root: Path | str, saga_id: str) -> dict[str, Any] | None:
    """Load an existing rollback saga record from ``.eos-local/rollback_sagas/``."""
    return eos_mandates.load_rollback_saga(repo_root, saga_id)


def list_rollback_sagas(repo_root: Path | str) -> list[dict[str, Any]]:
    """List rollback saga records in ``.eos-local/rollback_sagas/``."""
    return eos_mandates.list_rollback_sagas(repo_root)


__all__ = [
    "evaluate_decision_rollback_gate",
    "execute_decision_rollback",
    "list_rollback_sagas",
    "load_rollback_saga",
    "plan_decision_rollback",
]
