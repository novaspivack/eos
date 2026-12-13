"""Reversible Card Archive & Trash Bin with Human-Only Permanent Purge for EOS (v1.9.0).

Pure Python 3.9+ stdlib + PyYAML (via ``cns_config`` / ``epic``) + sibling EOS
safety modules (``_atomic``, ``cns_privacy``, ``cns_security``). Zero direct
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
    import cns_privacy
    import cns_security
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_privacy, cns_security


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

EXPANDED_CARD_ARCHIVE_TRASH_GATE_DECISIONS: tuple[str, ...] = (
    *CARD_ARCHIVE_TRASH_GATE_DECISIONS,
    "deny_agent_trash_protected_card",
    "deny_verified_delete_requires_confirm",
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
    *,
    card_protected_from_agent_trash: bool = False,
    card_is_done_verified: bool = False,
    confirm_verified_delete: bool = True,
) -> str:
    """Evaluate the finite gate for reversible card archive, trash, and human-only purge.

    Backward-compatible with the 160-state Lean 4 table when called with only the
    6 positional booleans; when ``card_protected_from_agent_trash``,
    ``card_is_done_verified``, or ``confirm_verified_delete`` are provided, enforces:
      - Non-human actors CANNOT trash ``done``/verified/``BUG``/audit cards
        (``"deny_agent_trash_protected_card"``).
      - Humans trashing verified ``done`` cards must explicitly acknowledge
        ``confirm_verified_delete=True`` (``"deny_verified_delete_requires_confirm"``).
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
        if not bool(actor_is_human) and bool(card_protected_from_agent_trash):
            return "deny_agent_trash_protected_card"
        if bool(actor_is_human) and bool(card_is_done_verified) and not bool(confirm_verified_delete):
            return "deny_verified_delete_requires_confirm"
        return "allow_trash"

    if action == "unarchive":
        return "allow_unarchive"

    # action == "restore"
    if not bool(card_in_trash):
        return "deny_restore_not_in_trash"
    return "allow_restore"


def _is_done_verified_card(card: Any) -> bool:
    """Return True when ``card`` is ``status: done`` with verification/audit provenance."""
    if getattr(card, "status", "") != "done":
        return False
    if getattr(card, "evidence_hashes", None):
        return True
    if callable(getattr(card, "lst", None)) and card.lst("evidence"):
        return True
    if callable(getattr(card, "opt", None)):
        for key in ("skeptic_by", "auditor_model_family", "auditor_model", "skeptic_override_by"):
            if card.opt(key):
                return True
    return False


def _is_protected_from_agent_trash(card: Any) -> bool:
    """Return True for ``done``, verified, ``BUG``, or audit cards restricted from non-human trash."""
    if getattr(card, "status", "") == "done" or _is_done_verified_card(card):
        return True
    cid = str(getattr(card, "id", "") or "").strip().upper()
    stage = str(getattr(card, "stage", "") or "").strip().upper()
    if stage == "BUG" or cid.startswith("BUG-"):
        return True
    if callable(getattr(card, "opt", None)):
        kind = str(card.opt("kind") or "").strip().lower()
        if kind in ("bug", "audit"):
            return True
    if callable(getattr(card, "lst", None)):
        tags = {str(t).strip().lower() for t in card.lst("tags")}
        if tags & {"audit", "skeptic-qa", "security", "milestone"}:
            return True
        if card.lst("evidence"):
            return True
    if getattr(card, "evidence_hashes", None):
        return True
    return False


def _append_lifecycle_flight_recorder(
    repo_root: Path,
    *,
    event_type: str,
    actor: str,
    card_id: str,
    summary: str,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Best-effort append to ``.eos-local/flight_recorder.jsonl`` (MUST run outside ``epic_lock``)."""
    try:
        try:
            import cns_mandates as _eos_mandates  # type: ignore[import-not-found]
        except ImportError:  # pragma: no cover - package-relative fallback
            from . import cns_mandates as _eos_mandates  # type: ignore[no-redef]
        _eos_mandates.append_flight_recorder(
            repo_root,
            event_type=event_type,
            summary=summary,
            actor=actor,
            card_id=card_id,
            metadata=metadata or {},
        )
    except Exception as exc:  # noqa: BLE001
        import logging

        logging.getLogger(__name__).warning(
            "flight_recorder append failed for %s (%s): %s",
            card_id,
            event_type,
            exc,
        )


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


def _sanitize_actor(actor: str | None, *, default: str = "human") -> str:
    cleaned = cns_security.sanitize_untrusted_text(str(actor if actor is not None else "")).strip()
    cleaned = " ".join(cleaned.splitlines()).strip()
    return cleaned[:64] or default


def _sanitize_reason(reason: str | None) -> str:
    cleaned = cns_security.sanitize_untrusted_text(str(reason or "")).strip()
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
        cns_privacy._validate_no_symlink_components(root, rel_ep, label="epic_root")
    except cns_privacy.PrivacyPolicyError as exc:
        raise CardLifecycleValidationError(str(exc), decision="deny_private_boundary_violation") from exc
    ep_dir = (root / rel_ep).resolve()
    if ep_dir.name in ("_cns", "_eos"):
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
        cns_privacy._validate_no_symlink_components(root, rel, label=label)
    except cns_privacy.PrivacyPolicyError as exc:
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
    is_priv_epic = cns_privacy.is_epic_in_private_stream(root, ep_dir)
    matches_priv_policy = cns_privacy.card_matches_private_policy(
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
            f"Private card cannot be stored in non-private epic {cns_privacy._rel_posix(ep_dir, root)!r}",
        )

    rel_dest = cns_privacy._rel_posix(dest_path, root)
    is_git, tracked, staged = cns_privacy._git_tracked_and_staged_files(root)
    if is_git:
        combined = tracked | staged
        if rel_dest in combined or cns_privacy._path_has_tracked_or_staged_files(rel_dest, combined):
            return (
                False,
                True,
                f"Private destination {rel_dest!r} is tracked or staged in Git",
            )
        ignored = cns_privacy._git_check_ignored(root, [rel_dest])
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


def _find_repo_epic_dir(root: Path, epic_id: str) -> Path | None:
    specs_dir = root / "specs"
    if not specs_dir.is_dir() or specs_dir.is_symlink():
        return None
    for cand in sorted(specs_dir.iterdir()):
        if cand.is_dir() and not cand.is_symlink() and cand.name == epic_id and ((cand / "_cns").is_dir() or (cand / "_eos").is_dir()):
            return cand
    return None


def _card_work_path(ep_dir: Path, card_id: str) -> Path:
    for meta_name in ("_cns", "_eos"):
        cand = ep_dir / meta_name / "work" / f"{card_id}.md"
        if cand.is_file() or (ep_dir / meta_name).is_dir():
            return cand
    return ep_dir / "_cns" / "work" / f"{card_id}.md"


def _parse_cross_epic_ref(raw_ref: str | None) -> tuple[str, str] | None:
    s = str(raw_ref or "").strip()
    if not s or "/" not in s:
        return None
    ep_id, card_id = s.split("/", 1)
    ep_id = ep_id.strip()
    card_id = card_id.strip()
    if not ep_id or not card_id:
        return None
    return ep_id, card_id


def check_card_reference_integrity(
    root: Path,
    ep_obj: Any,
    card: Any,
    *,
    epic_mod: Any,
    src_bucket: str = "work",
) -> dict[str, Any]:
    """Check whether removing ``card`` from ``work/`` breaks ``depends_on``, ``moved_to``, or ``promoted_from``."""
    dependents: list[dict[str, Any]] = []
    conflicts: list[str] = []
    moved_to_backlink: dict[str, str] | None = None
    promoted_from_link: dict[str, str] | None = None

    if src_bucket == "work":
        work_cards, _errs = epic_mod.load_cards(ep_obj)
        for other_id, other in sorted(work_cards.items()):
            if other_id == card.id or getattr(other, "error", None):
                continue
            if card.id in (getattr(other, "deps", ()) or ()):
                is_open = bool(getattr(other, "is_open", False))
                dependents.append({"id": other_id, "status": str(other.status), "is_open": is_open})
                conflicts.append(
                    f"active work card {other_id} ({other.status}) depends_on {card.id}"
                )

        cur_uid = f"{ep_obj.name}/{card.id}"
        raw_mt = card.opt("moved_to") if callable(getattr(card, "opt", None)) else None
        parsed_mt = _parse_cross_epic_ref(raw_mt)
        if parsed_mt is not None:
            dest_ep_id, dest_cid = parsed_mt
            dest_ep_dir = _find_repo_epic_dir(root, dest_ep_id)
            if dest_ep_dir is not None:
                dest_card_path = _card_work_path(dest_ep_dir, dest_cid)
                if dest_card_path.is_file() and not dest_card_path.is_symlink():
                    dest_card = epic_mod.parse_card(dest_card_path)
                    if not dest_card.error and dest_card.opt("promoted_from") == cur_uid:
                        moved_to_backlink = {"target": f"{dest_ep_id}/{dest_cid}", "promoted_from": cur_uid}
                        conflicts.append(
                            f"target card {dest_ep_id}/{dest_cid} carries promoted_from: {cur_uid} (validate/stale --strict)"
                        )

        raw_pf = card.opt("promoted_from") if callable(getattr(card, "opt", None)) else None
        parsed_pf = _parse_cross_epic_ref(raw_pf)
        if parsed_pf is not None:
            src_ep_id, src_cid = parsed_pf
            src_ep_dir = _find_repo_epic_dir(root, src_ep_id)
            if src_ep_dir is not None:
                src_card_path = _card_work_path(src_ep_dir, src_cid)
                if src_card_path.is_file() and not src_card_path.is_symlink():
                    src_card = epic_mod.parse_card(src_card_path)
                    if not src_card.error and src_card.opt("moved_to") == cur_uid:
                        promoted_from_link = {"source": f"{src_ep_id}/{src_cid}", "moved_to": cur_uid}
                        conflicts.append(
                            f"source card {src_ep_id}/{src_cid} carries moved_to: {cur_uid} (validate/stale --strict)"
                        )

    return {
        "ok": not conflicts,
        "dependents": dependents,
        "moved_to_backlink": moved_to_backlink,
        "promoted_from_link": promoted_from_link,
        "conflicts": conflicts,
    }


def _check_restore_warnings(root: Path, ep_obj: Any, card: Any, *, epic_mod: Any) -> list[str]:
    """Compute non-blocking warnings when restoring/unarchiving a card back to ``work/``."""
    warnings: list[str] = []
    work_cards, _errs = epic_mod.load_cards(ep_obj)
    for dep in getattr(card, "deps", ()) or ():
        if dep not in work_cards:
            if (_archive_dir(ep_obj) / f"{dep}.md").is_file():
                warnings.append(f"{card.id}: depends_on {dep!r} is currently in _eos/archive/")
            elif (_trash_dir(ep_obj) / f"{dep}.md").is_file():
                warnings.append(f"{card.id}: depends_on {dep!r} is currently in _eos/trash/")
            else:
                warnings.append(f"{card.id}: depends_on {dep!r} does not exist in _eos/work/")

    raw_mt = card.opt("moved_to") if callable(getattr(card, "opt", None)) else None
    parsed_mt = _parse_cross_epic_ref(raw_mt)
    if parsed_mt is not None:
        dest_ep_id, dest_cid = parsed_mt
        dest_ep_dir = _find_repo_epic_dir(root, dest_ep_id)
        if dest_ep_dir is None or not _card_work_path(dest_ep_dir, dest_cid).is_file():
            warnings.append(f"{card.id}: moved_to target {raw_mt!r} is missing from target work/")

    raw_pf = card.opt("promoted_from") if callable(getattr(card, "opt", None)) else None
    parsed_pf = _parse_cross_epic_ref(raw_pf)
    if parsed_pf is not None:
        src_ep_id, src_cid = parsed_pf
        src_ep_dir = _find_repo_epic_dir(root, src_ep_id)
        if src_ep_dir is None or not _card_work_path(src_ep_dir, src_cid).is_file():
            warnings.append(f"{card.id}: promoted_from source {raw_pf!r} is missing from source work/")
    return warnings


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
    allow_broken_refs: bool = False,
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

        ref_info = check_card_reference_integrity(root, ep_obj, card, epic_mod=epic_mod, src_bucket="work")
        if not ref_info["ok"] and not allow_broken_refs:
            raise CardLifecycleError(
                f"Cannot archive {clean_id!r} without breaking references: {'; '.join(ref_info['conflicts'])}",
                decision="deny_reference_integrity",
                details={"card_id": clean_id, **ref_info},
            )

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
        "old_path": cns_privacy._rel_posix(src_path, root),
        "new_path": cns_privacy._rel_posix(dest_path, root),
        "archived_at": now_iso,
        "reference_warnings": ref_info["conflicts"],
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
        warnings = _check_restore_warnings(root, ep_obj, card, epic_mod=epic_mod)
        _maybe_render_epic(epic_mod, ep_obj)

    return {
        "ok": True,
        "action": "unarchive",
        "gate_decision": decision,
        "card_id": clean_id,
        "actor": clean_actor,
        "reason": clean_reason,
        "is_private": is_priv,
        "old_path": cns_privacy._rel_posix(src_path, root),
        "new_path": cns_privacy._rel_posix(dest_path, root),
        "warnings": warnings,
    }


def trash_card(
    repo_root: Path | str,
    epic_root: Path | str,
    card_id: str,
    *,
    actor: str = "human",
    reason: str = "",
    allow_broken_refs: bool = False,
    confirm_verified_delete: bool = False,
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
        is_protected = _is_protected_from_agent_trash(card)
        is_done_verified = _is_done_verified_card(card)
        preserves_priv, is_priv, priv_reason = _check_private_boundary(root, ep_dir, dict(card.meta), dest_path)
        decision = evaluate_card_archive_trash_gate(
            action="trash",
            actor_is_human=_is_human_actor(clean_actor),
            card_is_claimed=claimed,
            card_in_trash=False,
            confirm_purge=False,
            preserves_private_boundary=preserves_priv,
            card_protected_from_agent_trash=is_protected,
            card_is_done_verified=is_done_verified,
            confirm_verified_delete=bool(confirm_verified_delete),
        )
        if decision != "allow_trash":
            if decision == "deny_agent_trash_protected_card":
                msg = (
                    f"Non-human actor {clean_actor!r} cannot trash protected done/verified/BUG/audit card {clean_id!r}."
                )
            elif decision == "deny_verified_delete_requires_confirm":
                msg = (
                    f"Card {clean_id!r} is verified done; pass confirm_verified_delete=True "
                    f"(or --confirm-verified-delete) to confirm moving it to trash."
                )
            else:
                msg = priv_reason or (
                    f"Card {clean_id!r} is currently claimed and cannot be trashed"
                    if decision == "deny_card_claimed"
                    else f"Trash blocked by gate ({decision})"
                )
            raise CardLifecycleError(msg, decision=decision, details={"card_id": clean_id})

        ref_info = check_card_reference_integrity(root, ep_obj, card, epic_mod=epic_mod, src_bucket=src_bucket)
        if not ref_info["ok"] and not allow_broken_refs:
            raise CardLifecycleError(
                f"Cannot trash {clean_id!r} without breaking references: {'; '.join(ref_info['conflicts'])}",
                decision="deny_reference_integrity",
                details={"card_id": clean_id, **ref_info},
            )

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

    _append_lifecycle_flight_recorder(
        root,
        event_type="card_trash",
        actor=clean_actor,
        card_id=clean_id,
        summary=f"Trashed card {ep_obj.name}/{clean_id} from {src_bucket}{reason_suffix}",
        metadata={
            "epic": ep_obj.name,
            "trashed_from": src_bucket,
            "is_done_verified": is_done_verified,
            "confirm_verified_delete": bool(confirm_verified_delete),
            "reason": clean_reason,
        },
    )

    return {
        "ok": True,
        "action": "trash",
        "gate_decision": decision,
        "card_id": clean_id,
        "actor": clean_actor,
        "reason": clean_reason,
        "trashed_from": src_bucket,
        "is_private": is_priv,
        "is_done_verified": is_done_verified,
        "old_path": cns_privacy._rel_posix(src_path, root),
        "new_path": cns_privacy._rel_posix(dest_path, root),
        "trashed_at": now_iso,
        "reference_warnings": ref_info["conflicts"],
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
        warnings = _check_restore_warnings(root, ep_obj, card, epic_mod=epic_mod)
        _maybe_render_epic(epic_mod, ep_obj)

    return {
        "ok": True,
        "action": "restore",
        "gate_decision": decision,
        "card_id": clean_id,
        "actor": clean_actor,
        "reason": clean_reason,
        "is_private": is_priv,
        "old_path": cns_privacy._rel_posix(src_path, root),
        "new_path": cns_privacy._rel_posix(dest_path, root),
        "warnings": warnings,
    }


def restore_trashed_cards(
    repo_root: Path | str,
    epic_root: Path | str,
    card_ids: Sequence[str] | Iterable[str] | None = None,
    *,
    actor: str = "human",
    reason: str = "",
    select_all: bool = False,
) -> dict[str, Any]:
    """Atomically restore one or more trashed cards from ``_eos/trash/`` back to ``_eos/work/``."""
    clean_actor = _sanitize_actor(actor)
    clean_reason = _sanitize_reason(reason)
    root, ep_dir, ep_obj = _resolve_repo_and_epic(repo_root, epic_root)
    epic_mod = _import_epic()

    restored_ids: list[str] = []
    restored_paths: list[str] = []
    warnings: list[str] = []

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
                    decision="deny_restore_not_in_trash",
                )

        # Validate ALL selected targets before mutating any file
        verified: list[tuple[str, Path, Path, Any, bool]] = []
        for cid in target_ids:
            src_path = _validate_subpath_no_symlinks(root, trash_dir / f"{cid}.md", label="trashed card")
            dest_path = _validate_subpath_no_symlinks(root, ep_obj.work / f"{cid}.md", label="work card")
            if not src_path.is_file():
                raise CardLifecycleNotFoundError(
                    f"Trashed card {cid!r} not found in trash",
                    decision="deny_restore_not_in_trash",
                    details={"card_id": cid},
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
                    priv_reason or f"Restore blocked for {cid!r} ({decision})",
                    decision=decision,
                    details={"card_id": cid},
                )
            verified.append((cid, src_path, dest_path, card, is_priv))

        stamp = epic_mod.now_et()
        reason_suffix = f" ({clean_reason})" if clean_reason else ""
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
        hist_entry = f"- {stamp.strftime('%Y-%m-%d %H:%M ET')} — restored from trash by {clean_actor}{reason_suffix}."
        for cid, src_path, dest_path, _card, is_priv in verified:
            updated_text = _rewrite_card_for_transition(
                src_path,
                epic_mod=epic_mod,
                updates=updates,
                history_entry=hist_entry,
            )
            _atomic_move_card_text(src_path, dest_path, updated_text, is_private=is_priv)
            restored_ids.append(cid)
            restored_paths.append(cns_privacy._rel_posix(dest_path, root))

        if verified:
            _maybe_render_epic(epic_mod, ep_obj)
            for _cid, _sp, dp, _c, _priv in verified:
                restored_card = epic_mod.parse_card(dp)
                if not restored_card.error:
                    warnings.extend(_check_restore_warnings(root, ep_obj, restored_card, epic_mod=epic_mod))

    return {
        "ok": True,
        "action": "restore",
        "gate_decision": "allow_restore",
        "actor": clean_actor,
        "reason": clean_reason,
        "select_all": bool(select_all),
        "restored_ids": restored_ids,
        "restored_paths": restored_paths,
        "count": len(restored_ids),
        "warnings": warnings,
    }


def _list_bucket_cards(
    repo_root: Path | str,
    epic_root: Path | str,
    bucket: str,
) -> list[dict[str, Any]]:
    root, ep_dir, ep_obj = _resolve_repo_and_epic(repo_root, epic_root)
    epic_mod = _import_epic()
    bucket_dir = _archive_dir(ep_obj) if bucket == "archive" else _trash_dir(ep_obj)
    is_priv_epic = cns_privacy.is_epic_in_private_stream(root, ep_dir)

    items: list[dict[str, Any]] = []
    with epic_mod.epic_lock(ep_obj, shared=True):
        _validate_subpath_no_symlinks(root, bucket_dir, label=f"{bucket} dir")
        if not bucket_dir.is_dir():
            return []
        paths = sorted(bucket_dir.glob("*.md"), key=lambda p: epic_mod.natural_key(p.stem))
        for path in paths:
            _validate_subpath_no_symlinks(root, path, label=f"{bucket} card")
            card = epic_mod.parse_card(path)
            is_priv = is_priv_epic or cns_privacy.card_matches_private_policy(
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
                    "path": cns_privacy._rel_posix(path, root),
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
    clean_actor = _sanitize_actor(actor, default="")
    actor_is_human = bool(clean_actor) and _is_human_actor(clean_actor)
    eff_confirm = confirm_purge is True

    pre_decision = evaluate_card_archive_trash_gate(
        action="purge",
        actor_is_human=actor_is_human,
        card_is_claimed=False,
        card_in_trash=True,
        confirm_purge=eff_confirm,
        preserves_private_boundary=True,
    )
    if pre_decision != "allow_human_permanent_purge":
        raise CardLifecycleError(
            f"Permanent purge refused by gate ({pre_decision}): requires human actor and confirm_purge=True",
            decision=pre_decision,
            details={"actor": clean_actor, "confirm_purge": eff_confirm},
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
                    confirm_purge=eff_confirm,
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
                confirm_purge=eff_confirm,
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
                purged_paths.append(cns_privacy._rel_posix(resolved_target, root))

    if purged_ids:
        _append_lifecycle_flight_recorder(
            root,
            event_type="card_purge",
            actor=clean_actor,
            card_id=purged_ids[0] if len(purged_ids) == 1 else f"{len(purged_ids)}_cards",
            summary=f"Permanently purged {len(purged_ids)} trashed card(s) from {ep_obj.name}: {', '.join(purged_ids[:5])}",
            metadata={
                "epic": ep_obj.name,
                "purged_ids": list(purged_ids),
                "select_all": bool(select_all),
            },
        )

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


def get_lifecycle_summary(
    repo_root: Path | str,
    epic_root: Path | str,
) -> dict[str, Any]:
    """Return a summary of ``work/``, ``archive/``, and ``trash/`` cards for an epic."""
    root, _ep_dir, ep_obj = _resolve_repo_and_epic(repo_root, epic_root)
    epic_mod = _import_epic()
    with epic_mod.epic_lock(ep_obj, shared=True):
        work_cards, _errs = epic_mod.load_cards(ep_obj)
        work_ids = sorted(work_cards.keys(), key=epic_mod.natural_key)
    archived = list_archived_cards(root, ep_obj.root)
    trashed = list_trashed_cards(root, ep_obj.root)
    return {
        "ok": True,
        "epic": ep_obj.name,
        "work_count": len(work_ids),
        "work_ids": work_ids,
        "archive_count": len(archived),
        "archived_ids": [c["id"] for c in archived],
        "trash_count": len(trashed),
        "trashed_ids": [c["id"] for c in trashed],
    }


__all__ = [
    "CARD_ARCHIVE_TRASH_GATE_DECISIONS",
    "CardLifecycleError",
    "CardLifecycleNotFoundError",
    "CardLifecycleValidationError",
    "EXPANDED_CARD_ARCHIVE_TRASH_GATE_DECISIONS",
    "HUMAN_LIFECYCLE_ACTORS",
    "VALID_CARD_LIFECYCLE_ACTIONS",
    "archive_card",
    "check_card_reference_integrity",
    "evaluate_card_archive_trash_gate",
    "get_lifecycle_summary",
    "list_archived_cards",
    "list_trashed_cards",
    "purge_trashed_cards",
    "restore_card",
    "restore_trashed_cards",
    "trash_card",
    "unarchive_card",
]
