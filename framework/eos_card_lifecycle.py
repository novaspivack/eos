"""Reversible Card Archive & Trash Bin with Human-Only Permanent Purge for EOS (v1.9.0).

Pure Python 3.9+ stdlib + PyYAML (via ``eos_config`` / ``epic``) + sibling EOS
safety modules (``_atomic``, ``eos_privacy``, ``eos_security``). Zero direct
network imports, zero ``shell=True``, zero ``framework -> modules`` imports,
and zero nested cross-locks (acquires only ``epic_lock``).

Provides:
  1. Pure formalizable 160-state finite gate ``evaluate_card_archive_trash_gate()``
     (Lean 4 ``decide`` ready):
       - Reversible ``archive`` / ``unarchive`` / ``trash`` / ``restore``
       - Refuses claimed cards (``card_is_claimed=True``) on ``archive`` / ``trash`` / ``purge``
       - Unconditionally refuses any private-boundary violation
       - Unconditionally restricts permanent ``purge`` to human actors with
         ``card_in_trash=True`` and explicit ``confirm_purge=True``.
  2. Atomic lifecycle transitions preserving full front matter and ``## History``:
       - ``archive_card``, ``unarchive_card``
       - ``trash_card``, ``restore_card``
       - ``list_archived_cards``, ``list_trashed_cards``
       - ``purge_trashed_cards`` (supports ``select_all=True``, strictly human-only).
"""

from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import re
from typing import Any, Iterable, Sequence

try:
    from _atomic import atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_text

try:
    import eos_privacy
    import eos_security
except ImportError:  # pragma: no cover - package-relative fallback
    from . import eos_privacy, eos_security


VALID_CARD_LIFECYCLE_ACTIONS: tuple[str, ...] = (
    "archive",
    "unarchive",
    "trash",
    "restore",
    "purge",
)

CARD_ARCHIVE_TRASH_GATE_DECISIONS: tuple[str, ...] = (
    "allow_archive",
    "allow_unarchive",
    "allow_trash",
    "allow_restore",
    "allow_human_permanent_purge",
    "deny_invalid_action",
    "deny_private_boundary_violation",
    "deny_card_claimed",
    "deny_restore_not_in_trash",
    "deny_purge_human_only",
    "deny_purge_not_in_trash",
    "deny_purge_requires_confirm",
)

HUMAN_LIFECYCLE_ACTORS: frozenset[str] = frozenset({"human", "owner", "human_triage"})

_SAFE_CARD_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_LIFECYCLE_ARCHIVE_KEYS: tuple[str, ...] = (
    "archived",
    "archived_at",
    "archived_by",
    "archived_reason",
)
_LIFECYCLE_TRASH_KEYS: tuple[str, ...] = (
    "trashed",
    "trashed_at",
    "trashed_by",
    "trashed_reason",
    "trashed_from",
)


class CardLifecycleError(RuntimeError):
    """Base error for EOS reversible archive & trash bin operations."""

    def __init__(
        self,
        message: str,
        *,
        decision: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.decision = decision
        self.details: dict[str, Any] = dict(details or {})


class CardLifecycleValidationError(CardLifecycleError, ValueError):
    """Raised when card IDs, paths, or lifecycle arguments fail validation."""


class CardLifecycleNotFoundError(CardLifecycleError, FileNotFoundError):
    """Raised when a target card does not exist in the expected lifecycle bucket."""


def _import_epic() -> Any:
    try:
        import epic as _epic_mod  # type: ignore[import-not-found]
        return _epic_mod
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import epic as _epic_mod  # type: ignore[no-redef]
        return _epic_mod


def evaluate_card_archive_trash_gate(
    action: str,
    actor_is_human: bool,
    card_is_claimed: bool,
    card_in_trash: bool,
    confirm_purge: bool,
    preserves_private_boundary: bool,
) -> str:
    """Evaluate the 160-state finite gate for reversible card archive, trash, and human-only purge.

    Finite domain (160 states):
      - ``action`` in ``("archive", "unarchive", "trash", "restore", "purge")`` (5)
      - ``actor_is_human`` in ``{False, True}`` (2)
      - ``card_is_claimed`` in ``{False, True}`` (2)
      - ``card_in_trash`` in ``{False, True}`` (2)
      - ``confirm_purge`` in ``{False, True}`` (2)
      - ``preserves_private_boundary`` in ``{False, True}`` (2)

    Invariants enforced:
      - Unknown actions fail closed to ``"deny_invalid_action"``.
      - Any private-boundary violation fails closed to ``"deny_private_boundary_violation"``.
      - ``purge`` is UNCONDITIONALLY human-only (``actor_is_human=True``), requires
        ``card_in_trash=True``, requires ``confirm_purge=True``, and refuses claimed cards.
      - ``archive`` and ``trash`` refuse claimed cards (``"deny_card_claimed"``).
      - ``restore`` requires ``card_in_trash=True``.
    """
    if action not in VALID_CARD_LIFECYCLE_ACTIONS:
        return "deny_invalid_action"
    if not bool(preserves_private_boundary):
        return "deny_private_boundary_violation"

    if action == "purge":
        if not bool(actor_is_human):
            return "deny_purge_human_only"
        if bool(card_is_claimed):
            return "deny_card_claimed"
        if not bool(card_in_trash):
            return "deny_purge_not_in_trash"
        if not bool(confirm_purge):
            return "deny_purge_requires_confirm"
        return "allow_human_permanent_purge"

    if action == "archive":
        if bool(card_is_claimed):
            return "deny_card_claimed"
        return "allow_archive"

    if action == "trash":
        if bool(card_is_claimed):
            return "deny_card_claimed"
        return "allow_trash"

    if action == "unarchive":
        return "allow_unarchive"

    # action == "restore"
    if not bool(card_in_trash):
        return "deny_restore_not_in_trash"
    return "allow_restore"


def _utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _is_human_actor(actor: str | None) -> bool:
    norm = str(actor or "").strip().lower()
    return norm in HUMAN_LIFECYCLE_ACTORS


def _validate_card_id(card_id: str) -> str:
    clean = str(card_id or "").strip()
    if not clean or "/" in clean or "\\" in clean or ".." in clean or "\x00" in clean:
        raise CardLifecycleValidationError(
            f"Invalid card_id {card_id!r}",
            decision="deny_invalid_action",
        )
    if not _SAFE_CARD_ID_RE.fullmatch(clean):
        raise CardLifecycleValidationError(
            f"Malformed card_id {card_id!r}",
            decision="deny_invalid_action",
        )
    return clean


def _sanitize_actor(actor: str | None) -> str:
    cleaned = eos_security.sanitize_untrusted_text(str(actor or "human")).strip()
    cleaned = " ".join(cleaned.splitlines()).strip()
    return cleaned[:64] or "human"


def _sanitize_reason(reason: str | None) -> str:
    cleaned = eos_security.sanitize_untrusted_text(str(reason or "")).strip()
    cleaned = " ".join(cleaned.splitlines()).strip()
    return cleaned[:500]


def _resolve_repo_and_epic(
    repo_root: Path | str,
    epic_root: Path | str,
) -> tuple[Path, Path, Any]:
    raw_repo = Path(repo_root).expanduser()
    if raw_repo.is_symlink():
        raise CardLifecycleValidationError(f"Refusing symlinked repo_root: {raw_repo}")
    root = raw_repo.resolve()

    raw_ep = Path(epic_root).expanduser()
    if raw_ep.is_symlink():
        raise CardLifecycleValidationError(f"Refusing symlinked epic_root: {raw_ep}")

    if raw_ep.is_absolute():
        cand_ep = raw_ep
    else:
        cand_ep = root / raw_ep

    # Handle macOS /var -> /private/var by checking relative path once under root
    try:
        rel_ep = cand_ep.relative_to(root)
    except ValueError:
        try:
            rel_ep = cand_ep.relative_to(raw_repo.absolute())
        except ValueError:
            resolved_ep = cand_ep.resolve()
            try:
                rel_ep = resolved_ep.relative_to(root)
            except ValueError as exc:
                raise CardLifecycleValidationError(
                    f"epic_root {epic_root!r} resolves outside repo_root {root}"
                ) from exc

    try:
        eos_privacy._validate_no_symlink_components(root, rel_ep, label="epic_root")
    except eos_privacy.PrivacyPolicyError as exc:
        raise CardLifecycleValidationError(str(exc), decision="deny_private_boundary_violation") from exc
    ep_dir = (root / rel_ep).resolve()
    if ep_dir.name == "_eos":
        ep_dir = ep_dir.parent
        rel_ep = ep_dir.relative_to(root)
    if not ep_dir.is_relative_to(root):
        raise CardLifecycleValidationError(f"epic_root escapes repo_root: {ep_dir}")

    epic_mod = _import_epic()
    ep_obj = epic_mod.load_epic(ep_dir)
    return root, ep_dir, ep_obj


def _validate_subpath_no_symlinks(root: Path, target: Path, *, label: str) -> Path:
    try:
        rel = target.relative_to(root)
    except ValueError as exc:
        raise CardLifecycleValidationError(f"{label} escapes repo_root: {target}") from exc
    try:
        eos_privacy._validate_no_symlink_components(root, rel, label=label)
    except eos_privacy.PrivacyPolicyError as exc:
        raise CardLifecycleValidationError(str(exc), decision="deny_private_boundary_violation") from exc
    if target.is_symlink():
        raise CardLifecycleValidationError(f"Refusing symlinked {label}: {target}")
    resolved = target.resolve()
    if not resolved.is_relative_to(root):
        raise CardLifecycleValidationError(f"{label} escapes repo_root: {resolved}")
    return resolved


def _check_private_boundary(
    root: Path,
    ep_dir: Path,
    card_meta: dict[str, Any],
    dest_path: Path,
) -> tuple[bool, bool, str]:
    """Verify private cards remain exclusively in gitignored private storage.

    Returns ``(preserves_private_boundary, is_private_card, reason)``.
    """
    is_priv_epic = eos_privacy.is_epic_in_private_stream(root, ep_dir)
    matches_priv_policy = eos_privacy.card_matches_private_policy(
        card_meta=card_meta,
        repo_root=root,
    )
    is_private_card = is_priv_epic or matches_priv_policy
    if not is_private_card:
        return True, False, ""

    if not is_priv_epic:
        return (
            False,
            True,
            f"Private card cannot be stored in non-private epic {eos_privacy._rel_posix(ep_dir, root)!r}",
        )

    rel_dest = eos_privacy._rel_posix(dest_path, root)
    is_git, tracked, staged = eos_privacy._git_tracked_and_staged_files(root)
    if is_git:
        combined = tracked | staged
        if rel_dest in combined or eos_privacy._path_has_tracked_or_staged_files(rel_dest, combined):
            return (
                False,
                True,
                f"Private destination {rel_dest!r} is tracked or staged in Git",
            )
        ignored = eos_privacy._git_check_ignored(root, [rel_dest])
        if rel_dest not in ignored:
            return (
                False,
                True,
                f"Private destination {rel_dest!r} is not covered by .gitignore",
            )
    return True, True, ""


def _rewrite_card_for_transition(
    card_path: Path,
    *,
    epic_mod: Any,
    updates: dict[str, Any],
    history_entry: str,
) -> str:
    raw_text = card_path.read_text(encoding="utf-8")
    lines = raw_text.split("\n")
    fm, _body, fm_lines = epic_mod.split_front_matter(raw_text)
    if fm is None or fm_lines <= 0:
        raise CardLifecycleValidationError(f"{card_path.name}: missing YAML front matter")
    epic_mod.set_front_matter(lines, fm_lines, updates, card_path.name)
    _fm2, _b2, fm_lines2 = epic_mod.split_front_matter("\n".join(lines))
    return epic_mod._append_history_lines(lines, fm_lines2, history_entry)


def _atomic_move_card_text(
    src_path: Path,
    dest_path: Path,
    updated_text: str,
    *,
    is_private: bool,
) -> None:
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    if os.name != "nt" and is_private:
        try:
            os.chmod(dest_path.parent, 0o700)
        except OSError:
            pass
    if is_private:
        atomic_write_text(dest_path, updated_text, encoding="utf-8", mode=0o600)
        if os.name != "nt":
            try:
                os.chmod(dest_path, 0o600)
            except OSError:
                pass
    else:
        atomic_write_text(dest_path, updated_text, encoding="utf-8")
    try:
        src_path.unlink()
    except OSError:
        try:
            dest_path.unlink()
        except OSError:
            pass
        raise


def _maybe_render_epic(epic_mod: Any, ep_obj: Any) -> None:
    if (ep_obj.eos / "EPIC.md").is_file():
        epic_mod.render_epic(ep_obj)


def _archive_dir(ep_obj: Any) -> Path:
    return ep_obj.eos / "archive"


def _trash_dir(ep_obj: Any) -> Path:
    return ep_obj.eos / "trash"


def archive_card(
    repo_root: Path | str,
    epic_root: Path | str,
    card_id: str,
    *,
    actor: str = "human",
    reason: str = "",
) -> dict[str, Any]:
    """Atomically move an unclaimed card from ``_eos/work/`` to ``_eos/archive/`` preserving history."""
    clean_id = _validate_card_id(card_id)
    clean_actor = _sanitize_actor(actor)
    clean_reason = _sanitize_reason(reason)
    root, ep_dir, ep_obj = _resolve_repo_and_epic(repo_root, epic_root)
    epic_mod = _import_epic()

    with epic_mod.epic_lock(ep_obj):
        src_path = _validate_subpath_no_symlinks(root, ep_obj.work / f"{clean_id}.md", label="source card")
        arch_dir = _validate_subpath_no_symlinks(root, _archive_dir(ep_obj), label="archive dir")
        trash_path = _validate_subpath_no_symlinks(root, _trash_dir(ep_obj) / f"{clean_id}.md", label="trash card")
        dest_path = _validate_subpath_no_symlinks(root, arch_dir / f"{clean_id}.md", label="archive card")

        if not src_path.is_file():
            if dest_path.is_file():
                raise CardLifecycleValidationError(f"Card {clean_id!r} is already archived", decision="deny_invalid_action")
            if trash_path.is_file():
                raise CardLifecycleValidationError(
                    f"Card {clean_id!r} is currently in trash; restore it before archiving",
                    decision="deny_invalid_action",
                )
            raise CardLifecycleNotFoundError(f"Card {clean_id!r} not found in {ep_obj.display(ep_obj.work)}")

        if dest_path.exists():
            raise CardLifecycleValidationError(
                f"Archive destination already exists for {clean_id!r}",
                decision="deny_invalid_action",
            )

        card = epic_mod.parse_card(src_path)
        if card.error:
            raise CardLifecycleValidationError(f"{src_path.name}: {card.error}")

        claimed = epic_mod.is_card_claimed(card)
        preserves_priv, is_priv, priv_reason = _check_private_boundary(root, ep_dir, dict(card.meta), dest_path)
        decision = evaluate_card_archive_trash_gate(
            action="archive",
            actor_is_human=_is_human_actor(clean_actor),
            card_is_claimed=claimed,
            card_in_trash=False,
            confirm_purge=False,
            preserves_private_boundary=preserves_priv,
        )
        if decision != "allow_archive":
            msg = priv_reason or (
                f"Card {clean_id!r} is currently claimed and cannot be archived"
                if decision == "deny_card_claimed"
                else f"Archive blocked by gate ({decision})"
            )
            raise CardLifecycleError(msg, decision=decision, details={"card_id": clean_id})

        stamp = epic_mod.now_et()
        now_iso = _utc_iso()
        updates: dict[str, Any] = {
            "archived": True,
            "archived_at": now_iso,
            "archived_by": clean_actor,
            "archived_reason": clean_reason or None,
            "updated": stamp.strftime("%Y-%m-%d"),
        }
        reason_suffix = f" ({clean_reason})" if clean_reason else ""
        hist_entry = f"- {stamp.strftime('%Y-%m-%d %H:%M ET')} — archived by {clean_actor}{reason_suffix}."
        updated_text = _rewrite_card_for_transition(
            src_path,
            epic_mod=epic_mod,
            updates=updates,
            history_entry=hist_entry,
        )
        _atomic_move_card_text(src_path, dest_path, updated_text, is_private=is_priv)
        _maybe_render_epic(epic_mod, ep_obj)

    return {
        "ok": True,
        "action": "archive",
        "gate_decision": decision,
        "card_id": clean_id,
        "actor": clean_actor,
        "reason": clean_reason,
        "is_private": is_priv,
        "old_path": eos_privacy._rel_posix(src_path, root),
        "new_path": eos_privacy._rel_posix(dest_path, root),
        "archived_at": now_iso,
    }


def unarchive_card(
    repo_root: Path | str,
    epic_root: Path | str,
    card_id: str,
    *,
    actor: str = "human",
    reason: str = "",
) -> dict[str, Any]:
    """Atomically restore an archived card from ``_eos/archive/`` back to ``_eos/work/``."""
    clean_id = _validate_card_id(card_id)
    clean_actor = _sanitize_actor(actor)
    clean_reason = _sanitize_reason(reason)
    root, ep_dir, ep_obj = _resolve_repo_and_epic(repo_root, epic_root)
    epic_mod = _import_epic()

    with epic_mod.epic_lock(ep_obj):
        src_path = _validate_subpath_no_symlinks(root, _archive_dir(ep_obj) / f"{clean_id}.md", label="archived card")
        dest_path = _validate_subpath_no_symlinks(root, ep_obj.work / f"{clean_id}.md", label="work card")

        if not src_path.is_file():
            raise CardLifecycleNotFoundError(f"Archived card {clean_id!r} not found")
        if dest_path.exists():
            raise CardLifecycleValidationError(
                f"Active work card already exists at {ep_obj.display(dest_path)}",
                decision="deny_invalid_action",
            )

        card = epic_mod.parse_card(src_path)
        if card.error:
            raise CardLifecycleValidationError(f"{src_path.name}: {card.error}")

        claimed = epic_mod.is_card_claimed(card)
        preserves_priv, is_priv, priv_reason = _check_private_boundary(root, ep_dir, dict(card.meta), dest_path)
        decision = evaluate_card_archive_trash_gate(
            action="unarchive",
            actor_is_human=_is_human_actor(clean_actor),
            card_is_claimed=claimed,
            card_in_trash=False,
            confirm_purge=False,
            preserves_private_boundary=preserves_priv,
        )
        if decision != "allow_unarchive":
            raise CardLifecycleError(
                priv_reason or f"Unarchive blocked by gate ({decision})",
                decision=decision,
                details={"card_id": clean_id},
            )

        stamp = epic_mod.now_et()
        updates: dict[str, Any] = {
            "archived": None,
            "archived_at": None,
            "archived_by": None,
            "archived_reason": None,
            "updated": stamp.strftime("%Y-%m-%d"),
        }
        reason_suffix = f" ({clean_reason})" if clean_reason else ""
        hist_entry = f"- {stamp.strftime('%Y-%m-%d %H:%M ET')} — unarchived by {clean_actor}{reason_suffix}."
        updated_text = _rewrite_card_for_transition(
            src_path,
            epic_mod=epic_mod,
            updates=updates,
            history_entry=hist_entry,
        )
        _atomic_move_card_text(src_path, dest_path, updated_text, is_private=is_priv)
        _maybe_render_epic(epic_mod, ep_obj)

    return {
        "ok": True,
        "action": "unarchive",
        "gate_decision": decision,
        "card_id": clean_id,
        "actor": clean_actor,
        "reason": clean_reason,
        "is_private": is_priv,
        "old_path": eos_privacy._rel_posix(src_path, root),
        "new_path": eos_privacy._rel_posix(dest_path, root),
    }


def trash_card(
    repo_root: Path | str,
    epic_root: Path | str,
    card_id: str,
    *,
    actor: str = "human",
    reason: str = "",
) -> dict[str, Any]:
    """Soft-delete an unclaimed card into ``_eos/trash/`` preserving full metadata and history."""
    clean_id = _validate_card_id(card_id)
    clean_actor = _sanitize_actor(actor)
    clean_reason = _sanitize_reason(reason)
    root, ep_dir, ep_obj = _resolve_repo_and_epic(repo_root, epic_root)
    epic_mod = _import_epic()

    with epic_mod.epic_lock(ep_obj):
        work_path = _validate_subpath_no_symlinks(root, ep_obj.work / f"{clean_id}.md", label="work card")
        arch_path = _validate_subpath_no_symlinks(root, _archive_dir(ep_obj) / f"{clean_id}.md", label="archive card")
        trash_dir = _validate_subpath_no_symlinks(root, _trash_dir(ep_obj), label="trash dir")
        dest_path = _validate_subpath_no_symlinks(root, trash_dir / f"{clean_id}.md", label="trash card")

        if dest_path.is_file():
            raise CardLifecycleValidationError(f"Card {clean_id!r} is already in trash", decision="deny_invalid_action")

        if work_path.is_file():
            src_path = work_path
            src_bucket = "work"
        elif arch_path.is_file():
            src_path = arch_path
            src_bucket = "archive"
        else:
            raise CardLifecycleNotFoundError(f"Card {clean_id!r} not found in work or archive")

        card = epic_mod.parse_card(src_path)
        if card.error:
            raise CardLifecycleValidationError(f"{src_path.name}: {card.error}")

        claimed = epic_mod.is_card_claimed(card)
        preserves_priv, is_priv, priv_reason = _check_private_boundary(root, ep_dir, dict(card.meta), dest_path)
        decision = evaluate_card_archive_trash_gate(
            action="trash",
            actor_is_human=_is_human_actor(clean_actor),
            card_is_claimed=claimed,
            card_in_trash=False,
            confirm_purge=False,
            preserves_private_boundary=preserves_priv,
        )
        if decision != "allow_trash":
            msg = priv_reason or (
                f"Card {clean_id!r} is currently claimed and cannot be trashed"
                if decision == "deny_card_claimed"
                else f"Trash blocked by gate ({decision})"
            )
            raise CardLifecycleError(msg, decision=decision, details={"card_id": clean_id})

        stamp = epic_mod.now_et()
        now_iso = _utc_iso()
        updates: dict[str, Any] = {
            "trashed": True,
            "trashed_at": now_iso,
            "trashed_by": clean_actor,
            "trashed_reason": clean_reason or None,
            "trashed_from": src_bucket,
            "updated": stamp.strftime("%Y-%m-%d"),
        }
        reason_suffix = f" ({clean_reason})" if clean_reason else ""
        hist_entry = f"- {stamp.strftime('%Y-%m-%d %H:%M ET')} — trashed from {src_bucket} by {clean_actor}{reason_suffix}."
        updated_text = _rewrite_card_for_transition(
            src_path,
            epic_mod=epic_mod,
            updates=updates,
            history_entry=hist_entry,
        )
        _atomic_move_card_text(src_path, dest_path, updated_text, is_private=is_priv)
        _maybe_render_epic(epic_mod, ep_obj)

    return {
        "ok": True,
        "action": "trash",
        "gate_decision": decision,
        "card_id": clean_id,
        "actor": clean_actor,
        "reason": clean_reason,
        "trashed_from": src_bucket,
        "is_private": is_priv,
        "old_path": eos_privacy._rel_posix(src_path, root),
        "new_path": eos_privacy._rel_posix(dest_path, root),
        "trashed_at": now_iso,
    }


def restore_card(
    repo_root: Path | str,
    epic_root: Path | str,
    card_id: str,
    *,
    actor: str = "human",
    reason: str = "",
) -> dict[str, Any]:
    """Restore a soft-deleted card from ``_eos/trash/`` back to ``_eos/work/``."""
    clean_id = _validate_card_id(card_id)
    clean_actor = _sanitize_actor(actor)
    clean_reason = _sanitize_reason(reason)
    root, ep_dir, ep_obj = _resolve_repo_and_epic(repo_root, epic_root)
    epic_mod = _import_epic()

    with epic_mod.epic_lock(ep_obj):
        src_path = _validate_subpath_no_symlinks(root, _trash_dir(ep_obj) / f"{clean_id}.md", label="trashed card")
        dest_path = _validate_subpath_no_symlinks(root, ep_obj.work / f"{clean_id}.md", label="work card")

        in_trash = src_path.is_file()
        if not in_trash:
            decision = evaluate_card_archive_trash_gate(
                action="restore",
                actor_is_human=_is_human_actor(clean_actor),
                card_is_claimed=False,
                card_in_trash=False,
                confirm_purge=False,
                preserves_private_boundary=True,
            )
            raise CardLifecycleNotFoundError(
                f"Trashed card {clean_id!r} not found in trash",
                decision=decision,
                details={"card_id": clean_id},
            )

        if dest_path.exists():
            raise CardLifecycleValidationError(
                f"Active work card already exists at {ep_obj.display(dest_path)}",
                decision="deny_invalid_action",
            )

        card = epic_mod.parse_card(src_path)
        if card.error:
            raise CardLifecycleValidationError(f"{src_path.name}: {card.error}")

        claimed = epic_mod.is_card_claimed(card)
        preserves_priv, is_priv, priv_reason = _check_private_boundary(root, ep_dir, dict(card.meta), dest_path)
        decision = evaluate_card_archive_trash_gate(
            action="restore",
            actor_is_human=_is_human_actor(clean_actor),
            card_is_claimed=claimed,
            card_in_trash=True,
            confirm_purge=False,
            preserves_private_boundary=preserves_priv,
        )
        if decision != "allow_restore":
            raise CardLifecycleError(
                priv_reason or f"Restore blocked by gate ({decision})",
                decision=decision,
                details={"card_id": clean_id},
            )

        stamp = epic_mod.now_et()
        updates: dict[str, Any] = {
            "trashed": None,
            "trashed_at": None,
            "trashed_by": None,
            "trashed_reason": None,
            "trashed_from": None,
            "archived": None,
            "archived_at": None,
            "archived_by": None,
            "archived_reason": None,
            "updated": stamp.strftime("%Y-%m-%d"),
        }
        reason_suffix = f" ({clean_reason})" if clean_reason else ""
        hist_entry = f"- {stamp.strftime('%Y-%m-%d %H:%M ET')} — restored from trash by {clean_actor}{reason_suffix}."
        updated_text = _rewrite_card_for_transition(
            src_path,
            epic_mod=epic_mod,
            updates=updates,
            history_entry=hist_entry,
        )
        _atomic_move_card_text(src_path, dest_path, updated_text, is_private=is_priv)
        _maybe_render_epic(epic_mod, ep_obj)

    return {
        "ok": True,
        "action": "restore",
        "gate_decision": decision,
        "card_id": clean_id,
        "actor": clean_actor,
        "reason": clean_reason,
        "is_private": is_priv,
        "old_path": eos_privacy._rel_posix(src_path, root),
        "new_path": eos_privacy._rel_posix(dest_path, root),
    }


def _list_bucket_cards(
    repo_root: Path | str,
    epic_root: Path | str,
    bucket: str,
) -> list[dict[str, Any]]:
    root, ep_dir, ep_obj = _resolve_repo_and_epic(repo_root, epic_root)
    epic_mod = _import_epic()
    bucket_dir = _archive_dir(ep_obj) if bucket == "archive" else _trash_dir(ep_obj)
    is_priv_epic = eos_privacy.is_epic_in_private_stream(root, ep_dir)

    items: list[dict[str, Any]] = []
    with epic_mod.epic_lock(ep_obj, shared=True):
        _validate_subpath_no_symlinks(root, bucket_dir, label=f"{bucket} dir")
        if not bucket_dir.is_dir():
            return []
        paths = sorted(bucket_dir.glob("*.md"), key=lambda p: epic_mod.natural_key(p.stem))
        for path in paths:
            _validate_subpath_no_symlinks(root, path, label=f"{bucket} card")
            card = epic_mod.parse_card(path)
            is_priv = is_priv_epic or eos_privacy.card_matches_private_policy(
                card_meta=dict(card.meta),
                repo_root=root,
            )
            items.append(
                {
                    "id": card.id,
                    "title": card.title,
                    "status": card.status,
                    "stage": card.stage,
                    "lane": card.opt("lane"),
                    "bucket": bucket,
                    "is_private": is_priv,
                    "archived": bool(card.meta.get("archived", bucket == "archive")),
                    "archived_at": card.opt("archived_at"),
                    "archived_by": card.opt("archived_by"),
                    "archived_reason": card.opt("archived_reason"),
                    "trashed": bool(card.meta.get("trashed", bucket == "trash")),
                    "trashed_at": card.opt("trashed_at"),
                    "trashed_by": card.opt("trashed_by"),
                    "trashed_reason": card.opt("trashed_reason"),
                    "trashed_from": card.opt("trashed_from"),
                    "path": eos_privacy._rel_posix(path, root),
                    "error": card.error,
                    "meta": dict(card.meta),
                }
            )
    return items


def list_archived_cards(
    repo_root: Path | str,
    epic_root: Path | str,
) -> list[dict[str, Any]]:
    """Return metadata for all cards currently in ``_eos/archive/``."""
    return _list_bucket_cards(repo_root, epic_root, "archive")


def list_trashed_cards(
    repo_root: Path | str,
    epic_root: Path | str,
) -> list[dict[str, Any]]:
    """Return metadata for all cards currently in ``_eos/trash/``."""
    return _list_bucket_cards(repo_root, epic_root, "trash")


def purge_trashed_cards(
    repo_root: Path | str,
    epic_root: Path | str,
    card_ids: Sequence[str] | Iterable[str] | None = None,
    *,
    actor: str = "human",
    confirm_purge: bool = False,
    select_all: bool = False,
) -> dict[str, Any]:
    """Permanently delete trashed cards — UNCONDITIONALLY human-only with explicit confirmation.

    Autonomous agents (any ``actor`` not in ``HUMAN_LIFECYCLE_ACTORS``) and calls
    with ``confirm_purge=False`` fail closed via ``evaluate_card_archive_trash_gate()``
    before inspecting or deleting any files.
    """
    clean_actor = _sanitize_actor(actor)
    actor_is_human = _is_human_actor(clean_actor)

    pre_decision = evaluate_card_archive_trash_gate(
        action="purge",
        actor_is_human=actor_is_human,
        card_is_claimed=False,
        card_in_trash=True,
        confirm_purge=bool(confirm_purge),
        preserves_private_boundary=True,
    )
    if pre_decision != "allow_human_permanent_purge":
        raise CardLifecycleError(
            f"Permanent purge refused by gate ({pre_decision}): requires human actor and confirm_purge=True",
            decision=pre_decision,
            details={"actor": clean_actor, "confirm_purge": bool(confirm_purge)},
        )

    root, ep_dir, ep_obj = _resolve_repo_and_epic(repo_root, epic_root)
    epic_mod = _import_epic()

    purged_ids: list[str] = []
    purged_paths: list[str] = []
    with epic_mod.epic_lock(ep_obj):
        trash_dir = _validate_subpath_no_symlinks(root, _trash_dir(ep_obj), label="trash dir")
        if select_all:
            if not trash_dir.is_dir():
                target_ids: list[str] = []
            else:
                target_ids = [
                    _validate_card_id(p.stem)
                    for p in sorted(trash_dir.glob("*.md"), key=lambda p: epic_mod.natural_key(p.stem))
                ]
        else:
            seen: set[str] = set()
            target_ids = []
            for raw_id in (card_ids or ()):
                cid = _validate_card_id(raw_id)
                if cid not in seen:
                    seen.add(cid)
                    target_ids.append(cid)
            if not target_ids:
                raise CardLifecycleValidationError(
                    "card_ids must be non-empty unless select_all=True",
                    decision="deny_purge_not_in_trash",
                )

        # Validate every target card BEFORE deleting any file (atomic all-or-nothing gate check)
        verified_targets: list[tuple[str, Path]] = []
        for cid in target_ids:
            tpath = _validate_subpath_no_symlinks(root, trash_dir / f"{cid}.md", label="trashed card")
            if not tpath.is_file():
                d_not_in_trash = evaluate_card_archive_trash_gate(
                    action="purge",
                    actor_is_human=actor_is_human,
                    card_is_claimed=False,
                    card_in_trash=False,
                    confirm_purge=bool(confirm_purge),
                    preserves_private_boundary=True,
                )
                raise CardLifecycleNotFoundError(
                    f"Cannot purge {cid!r}: card is not in trash",
                    decision=d_not_in_trash,
                    details={"card_id": cid},
                )
            card = epic_mod.parse_card(tpath)
            claimed = False if card.error else epic_mod.is_card_claimed(card)
            preserves_priv, _is_priv, priv_reason = _check_private_boundary(
                root,
                ep_dir,
                dict(card.meta) if not card.error else {},
                tpath,
            )
            card_decision = evaluate_card_archive_trash_gate(
                action="purge",
                actor_is_human=actor_is_human,
                card_is_claimed=claimed,
                card_in_trash=True,
                confirm_purge=bool(confirm_purge),
                preserves_private_boundary=preserves_priv,
            )
            if card_decision != "allow_human_permanent_purge":
                raise CardLifecycleError(
                    priv_reason or f"Purge blocked for {cid!r} ({card_decision})",
                    decision=card_decision,
                    details={"card_id": cid},
                )
            verified_targets.append((cid, tpath))

        for cid, tpath in verified_targets:
            resolved_target = _validate_subpath_no_symlinks(root, tpath, label="purge target")
            if resolved_target.is_file() and not resolved_target.is_symlink():
                resolved_target.unlink()
                purged_ids.append(cid)
                purged_paths.append(eos_privacy._rel_posix(resolved_target, root))

    return {
        "ok": True,
        "action": "purge",
        "gate_decision": "allow_human_permanent_purge",
        "actor": clean_actor,
        "select_all": bool(select_all),
        "purged_ids": purged_ids,
        "purged_paths": purged_paths,
        "count": len(purged_ids),
    }


__all__ = [
    "CARD_ARCHIVE_TRASH_GATE_DECISIONS",
    "CardLifecycleError",
    "CardLifecycleNotFoundError",
    "CardLifecycleValidationError",
    "HUMAN_LIFECYCLE_ACTORS",
    "VALID_CARD_LIFECYCLE_ACTIONS",
    "archive_card",
    "evaluate_card_archive_trash_gate",
    "list_archived_cards",
    "list_trashed_cards",
    "purge_trashed_cards",
    "restore_card",
    "trash_card",
    "unarchive_card",
]
