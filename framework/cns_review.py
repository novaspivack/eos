"""Explicit review_status lifecycle & provenance guardrails (SwarmCNS v2.3.2).

Pure Python 3.9+ stdlib + PyYAML (via ``cns_config``) + ``_atomic`` only.
Zero network imports, zero subprocesses, zero ``shell=True``, zero locks.

Provides:
  - ``REVIEW_STATUSES`` and ``PROVENANCE_RANKING_MULTIPLIERS``
  - ``normalize_review_status(meta)`` with legacy done+evidence migration rules
  - ``evaluate_review_transition(...)`` fail-closed state/actor transition gate
  - ``demote_reviewed_on_edit(meta)`` automatic post-edit drift demotion
  - ``mark_card_review_status(...)`` atomic frontmatter + ``## History`` updater
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from typing import Any

try:
    from _atomic import atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_text  # type: ignore[no-redef]

try:
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config  # type: ignore[no-redef]


REVIEW_STATUSES: tuple[str, ...] = ("draft", "reviewed", "unreviewed")
VALID_REVIEW_STATUSES: frozenset[str] = frozenset(REVIEW_STATUSES)
REVIEW_ACTIONS: tuple[str, ...] = ("mark_reviewed", "edit_content", "mark_draft")

PROVENANCE_RANKING_MULTIPLIERS: dict[str, float] = {
    "reviewed": 1.15,
    "unreviewed": 1.0,
    "draft": 0.75,
}

_YAML_RESERVED = frozenset({"true", "false", "yes", "no", "on", "off", "null", "none", "~"})
_PREFERRED_INSERT_AFTER: tuple[str, ...] = (
    "reviewed_at",
    "reviewed_by",
    "review_status",
    "updated",
    "status",
)
_AUTHOR_META_KEYS: tuple[str, ...] = (
    "author",
    "created_by",
    "owner",
    "agent",
    "completed_by",
)


class ReviewError(RuntimeError):
    """Base error for review_status validation and persistence."""


class ReviewTransitionError(ValueError, ReviewError):
    """Raised when a review_status transition is denied fail-closed."""

    def __init__(
        self,
        message: str,
        *,
        reason: str = "transition_denied",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.reason = reason
        self.details: dict[str, Any] = dict(details or {})


def _has_nonempty_value(val: Any) -> bool:
    if val is None:
        return False
    if isinstance(val, (list, tuple, set)):
        return any(item is not None and str(item).strip() != "" for item in val)
    if isinstance(val, dict):
        return len(val) > 0
    if isinstance(val, str):
        clean = val.strip()
        return bool(clean) and clean.lower() not in ("null", "none", "[]", "{}")
    return bool(val)


def provenance_ranking_multiplier(review_status: Any) -> float:
    """Return deterministic recall ranking multiplier for ``review_status``."""
    clean = str(review_status or "").strip().lower()
    return float(PROVENANCE_RANKING_MULTIPLIERS.get(clean, 1.0))


def normalize_review_status(meta: dict[str, Any] | None) -> str:
    """Normalize explicit or legacy card/note metadata into ``draft``, ``reviewed``, or ``unreviewed``.

    Rules:
    - Explicit ``"draft"``, ``"reviewed"``, or ``"unreviewed"`` returns that canonical value.
    - Explicit unrecognized values fail closed to ``"unreviewed"``.
    - Legacy entries without ``review_status``: ``status == "done"`` with non-empty
      ``evidence`` or ``evidence_hashes`` normalize to ``"reviewed"``; all others
      normalize to ``"unreviewed"``.
    """
    if not isinstance(meta, dict):
        return "unreviewed"

    raw = meta.get("review_status")
    if raw is not None:
        clean = str(raw).strip().lower()
        if clean:
            return clean if clean in VALID_REVIEW_STATUSES else "unreviewed"

    status = str(meta.get("status") or "").strip().lower()
    has_evidence = _has_nonempty_value(meta.get("evidence")) or _has_nonempty_value(
        meta.get("evidence_hashes")
    )
    if status == "done" and has_evidence:
        return "reviewed"
    return "unreviewed"


def evaluate_review_transition(
    *,
    current_status: str,
    action: str,
    actor: str = "",
    author: str = "",
    actor_is_owner: bool = False,
    has_content_edit: bool = False,
) -> dict[str, Any]:
    """Pure fail-closed state transition gate for ``review_status``.

    Mirrors ``CnsFormal.ReviewStatusGateMatrix``:
    - ``mark_reviewed`` requires non-empty ``actor`` and denies same-actor
      self-review unless ``actor_is_owner=True``.
    - ``edit_content`` on a ``reviewed`` card with ``has_content_edit=True``
      always demotes ``reviewed -> draft`` (``drift_demoted=True``).
    - ``mark_draft`` sets ``next_status="draft"``.
    - Any unknown ``action`` or invalid ``current_status`` fails closed.
    """
    cur_norm = str(current_status or "").strip().lower()
    if cur_norm not in VALID_REVIEW_STATUSES:
        return {
            "allowed": False,
            "current_status": cur_norm or "unreviewed",
            "next_status": cur_norm or "unreviewed",
            "drift_demoted": False,
            "reason": "invalid_current_status",
        }

    act_norm = str(action or "").strip().lower()
    actor_clean = str(actor or "").strip()
    author_clean = str(author or "").strip()

    if act_norm == "mark_reviewed":
        if not actor_clean:
            return {
                "allowed": False,
                "current_status": cur_norm,
                "next_status": cur_norm,
                "drift_demoted": False,
                "reason": "empty_reviewer",
            }
        if not bool(actor_is_owner) and author_clean and actor_clean.lower() == author_clean.lower():
            return {
                "allowed": False,
                "current_status": cur_norm,
                "next_status": cur_norm,
                "drift_demoted": False,
                "reason": "self_review_denied",
            }
        return {
            "allowed": True,
            "current_status": cur_norm,
            "next_status": "reviewed",
            "drift_demoted": False,
            "reason": "reviewed_ok",
        }

    if act_norm == "edit_content":
        if cur_norm == "reviewed" and bool(has_content_edit):
            return {
                "allowed": True,
                "current_status": cur_norm,
                "next_status": "draft",
                "drift_demoted": True,
                "reason": "post_edit_drift_demoted",
            }
        return {
            "allowed": True,
            "current_status": cur_norm,
            "next_status": cur_norm,
            "drift_demoted": False,
            "reason": "no_drift_demotion",
        }

    if act_norm == "mark_draft":
        return {
            "allowed": True,
            "current_status": cur_norm,
            "next_status": "draft",
            "drift_demoted": False,
            "reason": "marked_draft",
        }

    return {
        "allowed": False,
        "current_status": cur_norm,
        "next_status": cur_norm,
        "drift_demoted": False,
        "reason": "unknown_action",
    }


def demote_reviewed_on_edit(meta: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Demote a ``reviewed`` card/note metadata copy to ``draft`` on content edit.

    If ``meta.get("review_status") == "reviewed"``, returns ``(updated_copy, True)``
    with ``review_status: "draft"``, ``reviewed_by``/``reviewed_at`` cleared, and
    ``demoted_from_reviewed: True``. Otherwise returns ``(copy, False)``.
    """
    updated = dict(meta) if isinstance(meta, dict) else {}
    cur = str(updated.get("review_status") or "").strip().lower()
    if cur == "reviewed":
        updated["review_status"] = "draft"
        updated.pop("reviewed_by", None)
        updated.pop("reviewed_at", None)
        updated["demoted_from_reviewed"] = True
        return updated, True
    return updated, False


def _split_frontmatter(text: str) -> tuple[str | None, str, int]:
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return None, text, 0
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            return "\n".join(lines[1:idx]), "\n".join(lines[idx + 1 :]), idx + 1
    return None, text, 0


def _format_yaml_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    s = str(value)
    if re.match(r"^[A-Za-z][A-Za-z0-9._-]*$", s) and s.lower() not in _YAML_RESERVED:
        return s
    return json.dumps(s, ensure_ascii=False)


def _apply_frontmatter_updates(
    lines: list[str],
    fm_lines: int,
    updates: dict[str, Any],
) -> tuple[list[str], int]:
    """Update or remove single-line frontmatter keys in ``lines`` cleanly."""
    if fm_lines < 2:
        fm_block = ["---"]
        for key, val in updates.items():
            if val is not None:
                fm_block.append(f"{key}: {_format_yaml_scalar(val)}")
        fm_block.append("---")
        if lines and lines[0].strip():
            new_lines = fm_block + [""] + list(lines)
        else:
            new_lines = fm_block + list(lines)
        return new_lines, len(fm_block)

    out = list(lines)
    cur_fm_lines = fm_lines
    for key, val in updates.items():
        end = cur_fm_lines - 1
        pat = re.compile(rf"^{re.escape(key)}\s*:")
        idx = next((i for i in range(1, end) if pat.match(out[i])), None)
        if idx is not None:
            ml_end = idx + 1
            while ml_end < end and re.match(r"^(\s+|-\s)", out[ml_end]):
                ml_end += 1
            if ml_end > idx + 1:
                del out[idx + 1 : ml_end]
                cur_fm_lines -= ml_end - (idx + 1)
                end = cur_fm_lines - 1
            if val is None:
                del out[idx]
                cur_fm_lines -= 1
            else:
                out[idx] = f"{key}: {_format_yaml_scalar(val)}"
            continue
        if val is None:
            continue
        insert_at = end
        for anchor_key in _PREFERRED_INSERT_AFTER:
            anchor_pat = re.compile(rf"^{re.escape(anchor_key)}\s*:")
            j = next((i for i in range(1, end) if anchor_pat.match(out[i])), None)
            if j is not None:
                insert_at = j + 1
                while insert_at < end and re.match(r"^(\s+|-\s)", out[insert_at]):
                    insert_at += 1
                break
        out.insert(insert_at, f"{key}: {_format_yaml_scalar(val)}")
        cur_fm_lines += 1
    return out, cur_fm_lines


def _append_history_entry(lines: list[str], fm_lines: int, entry: str) -> str:
    hist_idx = next(
        (i for i in range(fm_lines, len(lines)) if re.match(r"^##\s+History\s*$", lines[i], re.IGNORECASE)),
        None,
    )
    out = list(lines)
    if hist_idx is None:
        while out and not out[-1].strip():
            out.pop()
        out.extend(["", "## History", "", entry, ""])
    else:
        sec_end = next(
            (i for i in range(hist_idx + 1, len(out)) if re.match(r"^#{1,2}\s", out[i])),
            len(out),
        )
        last = sec_end - 1
        while last > hist_idx and not out[last].strip():
            last -= 1
        insert_at = last + 1
        out[insert_at:insert_at] = [entry] if last > hist_idx else ["", entry]
    return "\n".join(out)


def _resolve_card_author(meta: dict[str, Any], reviewer: str) -> str:
    candidates = [
        str(meta.get(key) or "").strip()
        for key in _AUTHOR_META_KEYS
        if meta.get(key) is not None and str(meta.get(key)).strip()
    ]
    clean_reviewer = reviewer.strip().lower()
    if clean_reviewer:
        for cand in candidates:
            if cand.lower() == clean_reviewer:
                return cand
    return candidates[0] if candidates else ""


def mark_card_review_status(
    card_path: Path,
    *,
    review_status: str,
    reviewer: str,
    owner_override: bool = False,
    note: str = "",
) -> dict[str, Any]:
    """Validate and atomically persist ``review_status`` on a card or markdown note.

    Updates ``review_status``, ``reviewed_by``, and ``reviewed_at`` (UTC ISO-8601) —
    or clears ``reviewed_by``/``reviewed_at`` when setting ``"draft"`` — appends a
    timestamped entry under ``## History``, and writes atomically via
    ``_atomic.atomic_write_text``.
    """
    path = Path(card_path)
    if os.path.islink(str(path)) or path.is_symlink():
        raise ReviewError(f"Refusing symlinked card path: {path}")
    if not path.is_file():
        raise FileNotFoundError(f"Card or note file does not exist: {path}")

    raw_text = path.read_text(encoding="utf-8")
    fm_text, _body, fm_lines = _split_frontmatter(raw_text)
    meta: dict[str, Any] = {}
    if fm_text is not None and fm_text.strip():
        loaded = cns_config.yaml_safe_load(fm_text)
        if not isinstance(loaded, dict):
            raise ReviewError(f"Frontmatter in {path} is not a YAML mapping")
        meta = {str(k): v for k, v in loaded.items()}

    current_status = normalize_review_status(meta)
    target_status = str(review_status or "").strip().lower()
    if target_status == "reviewed":
        action = "mark_reviewed"
    elif target_status == "draft":
        action = "mark_draft"
    else:
        action = f"mark_{target_status}" if target_status else "unknown"

    reviewer_clean = str(reviewer or "").strip()
    author = _resolve_card_author(meta, reviewer_clean)
    decision = evaluate_review_transition(
        current_status=current_status,
        action=action,
        actor=reviewer_clean,
        author=author,
        actor_is_owner=bool(owner_override),
        has_content_edit=False,
    )
    if not decision["allowed"]:
        raise ReviewTransitionError(
            f"Cannot transition review_status on {path.name} ({current_status} -> {target_status}): {decision['reason']}",
            reason=str(decision["reason"]),
            details=decision,
        )

    now_utc = datetime.now(timezone.utc)
    reviewed_at_iso: str | None
    reviewed_by_val: str | None
    if target_status == "reviewed":
        reviewed_by_val = reviewer_clean
        reviewed_at_iso = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
        fm_updates: dict[str, Any] = {
            "review_status": "reviewed",
            "reviewed_by": reviewed_by_val,
            "reviewed_at": reviewed_at_iso,
            "demoted_from_reviewed": None,
        }
    else:
        reviewed_by_val = None
        reviewed_at_iso = None
        fm_updates = {
            "review_status": "draft",
            "reviewed_by": None,
            "reviewed_at": None,
        }

    lines = raw_text.split("\n")
    updated_lines, updated_fm_lines = _apply_frontmatter_updates(lines, fm_lines, fm_updates)

    ts_hist = now_utc.strftime("%Y-%m-%d %H:%M UTC")
    actor_label = reviewer_clean or "unknown"
    note_clean = " ".join(str(note or "").split()).strip()
    note_suffix = f" — {note_clean}" if note_clean else ""
    history_entry = f"- {ts_hist} — review_status -> {target_status} by {actor_label}{note_suffix}."
    final_text = _append_history_entry(updated_lines, updated_fm_lines, history_entry)
    if raw_text.endswith("\n") and not final_text.endswith("\n"):
        final_text += "\n"

    atomic_write_text(path, final_text, encoding="utf-8")

    return {
        "ok": True,
        "path": str(path),
        "card_id": str(meta.get("id") or path.stem),
        "previous_status": current_status,
        "review_status": target_status,
        "reviewed_by": reviewed_by_val,
        "reviewed_at": reviewed_at_iso,
        "owner_override": bool(owner_override),
        "reason": str(decision["reason"]),
        "history_entry": history_entry,
    }


__all__ = [
    "PROVENANCE_RANKING_MULTIPLIERS",
    "REVIEW_ACTIONS",
    "REVIEW_STATUSES",
    "ReviewError",
    "ReviewTransitionError",
    "VALID_REVIEW_STATUSES",
    "demote_reviewed_on_edit",
    "evaluate_review_transition",
    "mark_card_review_status",
    "normalize_review_status",
    "provenance_ranking_multiplier",
]
