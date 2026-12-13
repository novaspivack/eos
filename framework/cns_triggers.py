"""Local mechanical ``wake_on:`` and coalescing UTC ``schedule:`` trigger engine for EOS.

Pure Python 3.9+ stdlib + PyYAML + sibling EOS modules (``_atomic``,
``cns_config``, ``cns_privacy``, ``cns_sentinel``). Zero network imports, zero
``shell=True``, zero nested locks, and deterministic read-only/coalescing
evaluation: fired triggers surface to human operators or bounded reflex handlers
and NEVER auto-claim or auto-transition cards without explicit confirmation.
"""

from __future__ import annotations

import calendar
import contextlib
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import threading
from typing import Any, Iterable, Iterator
from zoneinfo import ZoneInfo

import yaml

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows fallback
    fcntl = None  # type: ignore[assignment]

try:
    from _atomic import atomic_write_json
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from ._atomic import atomic_write_json
    except ImportError:  # pragma: no cover
        atomic_write_json = None  # type: ignore[assignment]

try:
    import cns_config
    import cns_privacy
    import cns_sentinel
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config, cns_privacy, cns_sentinel


ET_ZONE = ZoneInfo("America/New_York")

WAKE_ON_ALLOWED_KEYS: frozenset[str] = frozenset({
    "mode",
    "snoozed_until",
    "date",
    "epic_complete",
    "card_done",
    "git_tag",
    "sentinel_ready",
})

WAKE_ON_CONDITION_KEYS: frozenset[str] = frozenset({
    "date",
    "epic_complete",
    "card_done",
    "git_tag",
    "sentinel_ready",
})

WAKE_ON_MODES: frozenset[str] = frozenset({"any", "all"})

WAKE_ON_GATE_DECISIONS: tuple[str, ...] = (
    "deny_invalid_schema",
    "noop_not_waiting",
    "snoozed_defer",
    "waiting_condition_unmet",
    "surface_ready_to_wake",
    "allow_human_wake",
)

CLOSED_CARD_STATUSES: frozenset[str] = frozenset({"done", "dropped", "moved"})
ACTIVE_UNHELD_WARN_STATUSES: frozenset[str] = frozenset({"todo", "in_progress", "blocked"})

_ISO_DATE_RE = re.compile(r"\A\d{4}-\d{2}-\d{2}\Z")
_EPIC_COMPLETE_RE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
_CARD_DONE_RE = re.compile(r"\A(?:[A-Za-z0-9][A-Za-z0-9._-]{0,63}/)?[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
_GIT_TAG_RE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9._/-]{0,127}\Z")
_EPIC_ID_PREFIX_RE = re.compile(r"^(EPIC_\d+_[A-Z0-9]{3})")


def _local_today() -> date:
    return datetime.now(ET_ZONE).date()


def _has_ws_or_control(val: str) -> bool:
    return any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in val)


def _parse_iso_date_value(val: Any) -> date | None:
    if isinstance(val, datetime):
        return None
    if isinstance(val, date):
        return val
    if not isinstance(val, str):
        return None
    if not _ISO_DATE_RE.fullmatch(val):
        return None
    try:
        return date.fromisoformat(val)
    except ValueError:
        return None


def _is_valid_epic_ref(val: Any) -> bool:
    return (
        isinstance(val, str)
        and bool(val)
        and not _has_ws_or_control(val)
        and ".." not in val
        and _EPIC_COMPLETE_RE.fullmatch(val) is not None
    )


def _is_valid_card_ref(val: Any) -> bool:
    return (
        isinstance(val, str)
        and bool(val)
        and not _has_ws_or_control(val)
        and ".." not in val
        and _CARD_DONE_RE.fullmatch(val) is not None
    )


def _is_valid_git_tag(val: Any) -> bool:
    if not isinstance(val, str) or not val:
        return False
    if _has_ws_or_control(val):
        return False
    if val.startswith("-") or val.endswith("/"):
        return False
    if ".." in val or "//" in val or "@{" in val or "\\" in val:
        return False
    return _GIT_TAG_RE.fullmatch(val) is not None


def _is_valid_sentinel_slug(val: Any) -> bool:
    if not isinstance(val, str) or not val:
        return False
    if val != val.strip() or _has_ws_or_control(val):
        return False
    try:
        cleaned = cns_sentinel.validate_slug(val)
    except cns_sentinel.SentinelError:
        return False
    return cleaned == val


def validate_wake_on_schema(
    wake_on: Any,
    *,
    card_status: str | None = None,
    hold: bool = False,
) -> tuple[list[str], list[str]]:
    """Validate ``wake_on:`` frontmatter mapping and status placement.

    Returns ``(errors, warnings)``. Fails closed on non-mappings, unknown keys,
    hostile or malformed literal grammars, missing condition keys, and closed
    card statuses (``done``, ``dropped``, ``moved``).
    """
    if wake_on is None:
        return [], []
    if not isinstance(wake_on, dict):
        return [f"wake_on must be a mapping (dict), got {type(wake_on).__name__}"], []
    if not wake_on:
        return [], []

    errors: list[str] = []
    warnings: list[str] = []

    for raw_key in wake_on:
        if not isinstance(raw_key, str) or raw_key not in WAKE_ON_ALLOWED_KEYS:
            errors.append(f"unknown wake_on key {raw_key!r}")

    if "mode" in wake_on:
        mode_val = wake_on["mode"]
        if not isinstance(mode_val, str) or mode_val not in WAKE_ON_MODES:
            errors.append(f"wake_on.mode must be 'any' or 'all', got {mode_val!r}")

    for date_key in ("date", "snoozed_until"):
        if date_key in wake_on and _parse_iso_date_value(wake_on[date_key]) is None:
            errors.append(
                f"wake_on.{date_key} must be a valid ISO date 'YYYY-MM-DD', got {wake_on[date_key]!r}"
            )

    if "epic_complete" in wake_on and not _is_valid_epic_ref(wake_on["epic_complete"]):
        errors.append(
            f"wake_on.epic_complete has invalid epic identifier {wake_on['epic_complete']!r}"
        )

    if "card_done" in wake_on and not _is_valid_card_ref(wake_on["card_done"]):
        errors.append(
            f"wake_on.card_done has invalid card reference {wake_on['card_done']!r}"
        )

    if "git_tag" in wake_on and not _is_valid_git_tag(wake_on["git_tag"]):
        errors.append(
            f"wake_on.git_tag has invalid or unsafe tag name {wake_on['git_tag']!r}"
        )

    if "sentinel_ready" in wake_on and not _is_valid_sentinel_slug(wake_on["sentinel_ready"]):
        errors.append(
            f"wake_on.sentinel_ready has invalid sentinel slug {wake_on['sentinel_ready']!r}"
        )

    if not any(k in wake_on for k in WAKE_ON_CONDITION_KEYS):
        errors.append(
            "wake_on must specify at least one condition key "
            "(date, epic_complete, card_done, git_tag, sentinel_ready)"
        )

    if card_status is not None:
        clean_status = str(card_status).strip().lower()
        if clean_status in CLOSED_CARD_STATUSES:
            errors.append(
                f"wake_on is not allowed on closed card with status {clean_status!r}"
            )
        elif clean_status in ACTIVE_UNHELD_WARN_STATUSES and not bool(hold):
            warnings.append(
                f"wake_on on {clean_status!r} card without hold: true has no effect until deferred or held"
            )

    return errors, warnings


def normalize_wake_on_for_hash(wake_on: Any) -> dict[str, Any] | None:
    """Return canonically sorted ``wake_on`` dict excluding ``snoozed_until``, or ``None``.

    Ensures cards without ``wake_on`` keep identical execution hashes, peer edits
    to ``wake_on`` invalidate prior approvals, and Owner ``Snooze`` changes to
    ``snoozed_until`` preserve existing approval hashes.
    """
    if wake_on is None or not isinstance(wake_on, dict) or not wake_on:
        return None

    filtered: dict[str, Any] = {}
    for k, v in wake_on.items():
        if not isinstance(k, str) or k not in WAKE_ON_ALLOWED_KEYS or k == "snoozed_until":
            continue
        if v is None:
            continue
        if k == "date" and isinstance(v, date) and not isinstance(v, datetime):
            filtered[k] = v.isoformat()
        elif isinstance(v, datetime):
            filtered[k] = v.isoformat()
        elif isinstance(v, date):
            filtered[k] = v.isoformat()
        else:
            filtered[k] = v

    if not filtered:
        return None
    return {k: filtered[k] for k in sorted(filtered)}


def evaluate_wake_on_gate(
    schema_valid: bool,
    card_is_waiting: bool,
    condition_met: bool,
    is_snoozed: bool,
    human_confirmed: bool,
) -> str:
    """Pure finite sovereignty gate for ``wake_on:`` triggers (Lean 4 decidable).

    Deterministic 32-state truth table proving invalid syntax fails closed,
    snoozed cards defer, and a trigger NEVER transitions a card without explicit
    ``human_confirmed=True``.
    """
    if not bool(schema_valid):
        return "deny_invalid_schema"
    if not bool(card_is_waiting):
        return "noop_not_waiting"
    if bool(is_snoozed):
        return "snoozed_defer"
    if not bool(condition_met):
        return "waiting_condition_unmet"
    if bool(human_confirmed):
        return "allow_human_wake"
    return "surface_ready_to_wake"


def compute_snooze_until(days: int = 7, *, today: date | None = None) -> str:
    """Compute an ISO ``YYYY-MM-DD`` snooze expiration ``days`` from ``today``."""
    if isinstance(days, bool) or not isinstance(days, int) or days < 1 or days > 3650:
        raise ValueError(f"snooze days must be an integer between 1 and 3650, got {days!r}")
    eff_today = today if today is not None else _local_today()
    return (eff_today + timedelta(days=days)).isoformat()


def _list_git_tags(repo_root: Path) -> set[str]:
    """Return exact set of git tags via ``git tag --list`` (no shell, no untrusted args)."""
    resolved = repo_root.expanduser().resolve()
    try:
        proc = subprocess.run(
            ["git", "-C", str(resolved), "tag", "--list"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return set()
    if proc.returncode != 0:
        return set()
    return {line.strip() for line in proc.stdout.splitlines() if line.strip()}


def _check_sentinel_ready(repo_root: Path, slug: str) -> tuple[bool, str, str]:
    """Read-only sentinel readiness check with symlink and containment guards."""
    try:
        clean_slug = cns_sentinel.validate_slug(slug)
        resolved_root = repo_root.expanduser().resolve()
        bdir = cns_sentinel.cns_board.board_dir(resolved_root)
        sdir = cns_sentinel.sentinels_dir(resolved_root)
        if bdir.is_symlink() or sdir.is_symlink():
            return False, "UNSAFE", f"sentinel_ready {clean_slug}: unsafe symlinked sentinels directory"
        bdir_res = bdir.resolve()
        sdir_res = sdir.resolve()
        if not sdir_res.is_relative_to(bdir_res):
            return False, "UNSAFE", f"sentinel_ready {clean_slug}: sentinels directory escapes board"
        cand = sdir / f"{clean_slug}.json"
        if cand.is_symlink():
            return False, "UNSAFE", f"sentinel_ready {clean_slug}: unsafe symlinked sentinel file"
        if not cand.resolve().is_relative_to(sdir_res):
            return False, "UNSAFE", f"sentinel_ready {clean_slug}: sentinel path escapes directory"
        res = cns_sentinel.check_sentinel(resolved_root, clean_slug, require_ci=False, verify_head=False)
    except (cns_sentinel.SentinelError, OSError, ValueError) as exc:
        return False, "ERROR", f"sentinel_ready {slug}: {exc}"

    st = str(res.get("status") or "MISSING").upper()
    ready = bool(res.get("ready", False))
    if ready:
        return True, st, f"sentinel_ready {clean_slug} (READY)"
    return False, st, f"sentinel_ready {clean_slug} ({st})"


def _split_front_matter(path: Path) -> dict[str, Any]:
    """Read YAML front matter mapping from ``path`` without mutating files or following symlinks."""
    if path.is_symlink() or not path.is_file():
        return {}
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return {}
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            raw_fm = "\n".join(lines[1:idx])
            try:
                loaded = cns_config.yaml_safe_load(raw_fm)
            except yaml.YAMLError:
                return {}
            if isinstance(loaded, dict):
                return {str(k): v for k, v in loaded.items()}
            return {}
    return {}


def _epic_id_for_dir(ep_dir: Path) -> str:
    ep_md = cns_config.resolve_epic_meta_dir(ep_dir) / "EPIC.md"
    if ep_md.is_file() and not ep_md.is_symlink():
        fm = _split_front_matter(ep_md)
        raw_id = fm.get("id")
        if isinstance(raw_id, str) and raw_id.strip():
            return raw_id.strip()
    try:
        disp = cns_config.epic_display_name(ep_dir)
        if disp:
            return disp
    except Exception:  # noqa: BLE001
        pass
    m = _EPIC_ID_PREFIX_RE.match(ep_dir.name)
    return m.group(1) if m else ep_dir.name


def _discover_epic_dirs(
    root: Path,
    configured_streams: list[dict[str, Any]],
    policy: dict[str, Any],
    *,
    epic_filter: str | None = None,
) -> list[Path]:
    """Discover all epic directories (containing ``_eos/work``) safely inside ``root``."""
    found: list[Path] = []
    seen: set[Path] = set()
    root_res = root.resolve()
    skip_dirs = set(cns_privacy._SCAN_SKIP_DIRS)

    def _register(cand: Path) -> None:
        if cand.is_symlink():
            return
        try:
            res = cand.resolve()
        except OSError:
            return
        if not res.is_relative_to(root_res):
            return
        if any((res / m / "work").is_dir() for m in ("_cns", "_eos")) and res not in seen:
            seen.add(res)
            found.append(res)

    def _walk(base: Path, *, allow_eos_local: bool = False) -> None:
        if base.is_symlink() or not base.is_dir():
            return
        try:
            if not base.resolve().is_relative_to(root_res):
                return
        except OSError:
            return
        for dirpath, dirnames, _filenames in os.walk(base, followlinks=False):
            cur = Path(dirpath)
            if cur != root_res and (cur / ".git").exists():
                dirnames[:] = []
                continue
            if any((cur / m / "work").is_dir() for m in ("_cns", "_eos")):
                _register(cur)
                dirnames[:] = [d for d in sorted(dirnames) if d not in skip_dirs and d not in ("_cns", "_eos")]
                continue
            kept: list[str] = []
            for d in sorted(dirnames):
                if d in skip_dirs:
                    continue
                if d in (".cns-local", ".eos-local") and not allow_eos_local:
                    continue
                if (cur / d).is_symlink():
                    continue
                kept.append(d)
            dirnames[:] = kept

    _walk(root_res, allow_eos_local=False)

    priv_root = str(policy.get("private_storage_root") or cns_privacy.DEFAULT_PRIVATE_STORAGE_ROOT)
    for rel_extra in (".cns-local/streams", ".eos-local/streams", priv_root):
        raw_extra = root_res / rel_extra
        if not raw_extra.is_symlink() and raw_extra.is_dir():
            _walk(raw_extra, allow_eos_local=True)

    for stream in configured_streams:
        for rel_p in cns_privacy._stream_paths(stream, root_res):
            raw_cand = root_res / rel_p
            if raw_cand.is_symlink():
                continue
            if any((raw_cand / m / "work").is_dir() for m in ("_cns", "_eos")):
                _register(raw_cand)
            elif raw_cand.is_dir():
                _walk(raw_cand, allow_eos_local=True)

    if epic_filter:
        raw_filt = str(epic_filter).strip().replace("\\", "/").rstrip("/")
        if raw_filt and not raw_filt.startswith("/") and ".." not in Path(raw_filt).parts:
            cand_p = root_res / raw_filt
            if cand_p.name in ("_cns", "_eos"):
                cand_p = cand_p.parent
            _register(cand_p)

    return sorted(found, key=lambda p: p.as_posix())


def _read_epic_cards(ep_dir: Path) -> list[dict[str, Any]]:
    """Read all card front matter dicts under ``<ep_dir>/_cns/work/*.md`` (or ``_eos/work/*.md``) safely."""
    work_dir = cns_config.resolve_epic_meta_dir(ep_dir) / "work"
    if work_dir.is_symlink() or not work_dir.is_dir():
        return []
    ep_res = ep_dir.resolve()
    cards: list[dict[str, Any]] = []
    for cf in sorted(work_dir.glob("*.md")):
        if cf.is_symlink() or not cf.is_file():
            continue
        try:
            cf_res = cf.resolve()
        except OSError:
            continue
        if not cf_res.is_relative_to(ep_res):
            continue
        fm = _split_front_matter(cf)
        if not fm:
            continue
        meta = dict(fm)
        if not meta.get("id"):
            meta["id"] = cf.stem
        meta["_card_path"] = cf_res
        cards.append(meta)
    return cards


def _extract_epic_card_statuses(epics_index: dict[str, Any], target_epic: str) -> dict[str, str] | None:
    """Normalize a caller-supplied or auto-built ``epics_index`` entry into ``{card_id: status}``."""
    if not epics_index or not target_epic:
        return None
    entry = epics_index.get(target_epic)
    if entry is None:
        for key, val in epics_index.items():
            if isinstance(key, str) and key.rstrip("/").endswith("/" + target_epic):
                entry = val
                break
    if entry is None or not isinstance(entry, dict):
        return None

    raw_cards = entry.get("cards") if isinstance(entry.get("cards"), dict) else entry
    if not isinstance(raw_cards, dict):
        return None

    statuses: dict[str, str] = {}
    for cid, cval in raw_cards.items():
        if not isinstance(cid, str):
            continue
        if isinstance(cval, str):
            statuses[cid] = cval.strip().lower()
        elif isinstance(cval, dict):
            statuses[cid] = str(cval.get("status") or "").strip().lower()
        elif hasattr(cval, "status"):
            statuses[cid] = str(getattr(cval, "status") or "").strip().lower()
    return statuses


def _build_epics_index(
    repo_root: Path,
    *,
    exclude_private: bool = False,
) -> dict[str, dict[str, str]]:
    """Build ``{epic_id: {card_id: status}}`` across discovered repo epics."""
    root_res = repo_root.expanduser().resolve()
    policy = cns_privacy.load_privacy_policy(root_res)
    configured_streams = cns_privacy._load_all_configured_streams(root_res)
    epic_dirs = _discover_epic_dirs(root_res, configured_streams, policy)

    index: dict[str, dict[str, str]] = {}
    for ep_dir in epic_dirs:
        if exclude_private and cns_privacy.is_epic_in_private_stream(root_res, ep_dir):
            continue
        eid = _epic_id_for_dir(ep_dir)
        statuses: dict[str, str] = {}
        for meta in _read_epic_cards(ep_dir):
            if exclude_private and cns_privacy.card_matches_private_policy(
                card_meta=meta,
                policy=policy,
                repo_root=root_res,
            ):
                continue
            cid = str(meta.get("id") or "").strip()
            if cid:
                statuses[cid] = str(meta.get("status") or "").strip().lower()
        index[eid] = statuses
        if ep_dir.name != eid:
            index.setdefault(ep_dir.name, statuses)
    return index


def _is_card_waiting(status: str, hold: bool) -> bool:
    clean = str(status or "").strip().lower()
    if clean in CLOSED_CARD_STATUSES:
        return False
    return clean == "deferred" or bool(hold)


def _evaluate_single_condition(
    key: str,
    target: Any,
    *,
    repo_root: Path,
    epic_id: str,
    epics_index: dict[str, Any],
    git_tags: set[str],
    eff_today: date,
) -> tuple[bool, str]:
    if key == "date":
        target_d = _parse_iso_date_value(target)
        assert target_d is not None
        met = eff_today >= target_d
        if met:
            return True, f"date {target_d.isoformat()} reached (today {eff_today.isoformat()})"
        return False, f"date {target_d.isoformat()} (today {eff_today.isoformat()})"

    if key == "epic_complete":
        target_epic = str(target)
        statuses = _extract_epic_card_statuses(epics_index, target_epic)
        if not statuses:
            return False, f"epic_complete {target_epic} (not found or empty)"
        closed_count = sum(1 for st in statuses.values() if st in CLOSED_CARD_STATUSES)
        total = len(statuses)
        met = total >= 1 and closed_count == total
        return met, f"epic_complete {target_epic} ({closed_count}/{total} closed)"

    if key == "card_done":
        ref = str(target)
        if "/" in ref:
            target_epic, target_card = ref.split("/", 1)
        else:
            target_epic, target_card = epic_id, ref
        statuses = _extract_epic_card_statuses(epics_index, target_epic)
        target_st = (statuses or {}).get(target_card, "")
        met = target_st == "done"
        return met, f"card_done {ref} ({target_st or 'missing'})"

    if key == "git_tag":
        tag = str(target)
        met = tag in git_tags
        return met, f"git_tag {tag} ({'present' if met else 'missing'})"

    if key == "sentinel_ready":
        met, _st, detail = _check_sentinel_ready(repo_root, str(target))
        return met, detail

    return False, f"unknown condition {key}"  # pragma: no cover - guarded by schema validation


def evaluate_wake_on(
    card_meta: dict[str, Any],
    *,
    repo_root: Path | str,
    epic_id: str,
    epics_index: dict[str, Any] | None = None,
    git_tags: set[str] | None = None,
    today: date | None = None,
) -> dict[str, Any]:
    """Read-only evaluation of a card's ``wake_on:`` conditional trigger.

    Never mutates cards or repository state and always invokes
    ``evaluate_wake_on_gate(..., human_confirmed=False)`` so a trigger never
    auto-transitions a card.
    """
    meta = card_meta if isinstance(card_meta, dict) else {}
    card_id = str(meta.get("id") or "").strip()
    status = str(meta.get("status") or "").strip().lower()
    hold = meta.get("hold") is True
    wake_on = meta.get("wake_on")
    eff_today = today if today is not None else _local_today()
    resolved_root = Path(repo_root).expanduser().resolve()

    if wake_on is None or (isinstance(wake_on, dict) and not wake_on):
        return {
            "card_id": card_id,
            "epic_id": epic_id,
            "decision": "noop_not_waiting",
            "condition_met": False,
            "is_snoozed": False,
            "snoozed_until": None,
            "mode": "any",
            "matched_conditions": [],
            "unmet_conditions": [],
            "condition_details": {},
            "errors": [],
            "warnings": [],
            "summary": "No wake_on trigger configured.",
        }

    errors, warnings = validate_wake_on_schema(wake_on, card_status=status or None, hold=hold)
    card_is_waiting = _is_card_waiting(status, hold)

    if errors:
        decision = evaluate_wake_on_gate(
            schema_valid=False,
            card_is_waiting=card_is_waiting,
            condition_met=False,
            is_snoozed=False,
            human_confirmed=False,
        )
        return {
            "card_id": card_id,
            "epic_id": epic_id,
            "decision": decision,
            "condition_met": False,
            "is_snoozed": False,
            "snoozed_until": None,
            "mode": str(wake_on.get("mode") or "any") if isinstance(wake_on, dict) else "any",
            "matched_conditions": [],
            "unmet_conditions": [],
            "condition_details": {},
            "errors": errors,
            "warnings": warnings,
            "summary": "; ".join(errors),
        }

    mode = str(wake_on.get("mode") or "any")
    snooze_date = _parse_iso_date_value(wake_on.get("snoozed_until")) if "snoozed_until" in wake_on else None
    snoozed_until = snooze_date.isoformat() if snooze_date is not None else None
    is_snoozed = bool(snooze_date is not None and eff_today < snooze_date)

    eff_epics_index = epics_index
    if eff_epics_index is None and any(k in wake_on for k in ("epic_complete", "card_done")):
        eff_epics_index = _build_epics_index(resolved_root, exclude_private=False)
    elif eff_epics_index is None:
        eff_epics_index = {}

    eff_git_tags = git_tags
    if eff_git_tags is None and "git_tag" in wake_on:
        eff_git_tags = _list_git_tags(resolved_root)
    elif eff_git_tags is None:
        eff_git_tags = set()

    matched_conditions: list[str] = []
    unmet_conditions: list[str] = []
    condition_details: dict[str, dict[str, Any]] = {}
    detail_strings: list[str] = []

    for cond_key in sorted(k for k in WAKE_ON_CONDITION_KEYS if k in wake_on):
        raw_target = wake_on[cond_key]
        target_disp = (
            raw_target.isoformat()
            if isinstance(raw_target, date) and not isinstance(raw_target, datetime)
            else str(raw_target)
        )
        met, detail = _evaluate_single_condition(
            cond_key,
            raw_target,
            repo_root=resolved_root,
            epic_id=epic_id,
            epics_index=eff_epics_index,
            git_tags=eff_git_tags,
            eff_today=eff_today,
        )
        if met:
            matched_conditions.append(cond_key)
        else:
            unmet_conditions.append(cond_key)
        condition_details[cond_key] = {
            "key": cond_key,
            "target": target_disp,
            "met": met,
            "detail": detail,
        }
        detail_strings.append(detail)

    if mode == "all":
        condition_met = bool(condition_details) and not unmet_conditions
    else:
        condition_met = bool(matched_conditions)

    decision = evaluate_wake_on_gate(
        schema_valid=True,
        card_is_waiting=card_is_waiting,
        condition_met=condition_met,
        is_snoozed=is_snoozed,
        human_confirmed=False,
    )

    if decision == "snoozed_defer":
        summary = f"snoozed until {snoozed_until} ({'; '.join(detail_strings)})"
    elif decision == "surface_ready_to_wake":
        matched_txt = ", ".join(condition_details[k]["detail"] for k in matched_conditions)
        summary = f"ready to wake ({mode}): {matched_txt}"
    elif decision == "waiting_condition_unmet":
        unmet_txt = ", ".join(condition_details[k]["detail"] for k in unmet_conditions)
        summary = f"waiting ({mode}): {unmet_txt}"
    else:
        summary = f"not waiting (status={status}, hold={hold}): {'; '.join(detail_strings)}"

    return {
        "card_id": card_id,
        "epic_id": epic_id,
        "decision": decision,
        "condition_met": condition_met,
        "is_snoozed": is_snoozed,
        "snoozed_until": snoozed_until,
        "mode": mode,
        "matched_conditions": matched_conditions,
        "unmet_conditions": unmet_conditions,
        "condition_details": condition_details,
        "errors": errors,
        "warnings": warnings,
        "summary": summary,
    }


def _epic_matches_filter(ep_dir: Path, epic_id: str, epic_filter: str, root: Path) -> bool:
    raw = str(epic_filter).strip().replace("\\", "/").rstrip("/")
    if not raw:
        return True
    parts = [p for p in raw.split("/") if p and p != "."]
    if parts and parts[-1] in ("_cns", "_eos"):
        parts = parts[:-1]
    token = parts[-1] if parts else raw
    if epic_id == token or ep_dir.name == token or ep_dir.name.startswith(f"{token}_"):
        return True
    cand_dir = (root / raw).resolve() if not Path(raw).is_absolute() else Path(raw).resolve()
    if cand_dir.name in ("_cns", "_eos"):
        cand_dir = cand_dir.parent
    return ep_dir.resolve() == cand_dir


def scan_repo_wake_triggers(
    repo_root: Path | str,
    *,
    epic_filter: str | None = None,
    exclude_private: bool = True,
    today: date | None = None,
) -> dict[str, Any]:
    """Scan repo epics and evaluate ``wake_on:`` triggers without mutating files.

    Respects ``exclude_private`` (``privacy_policy.yaml``, private streams,
    private epics, and ``visibility: private`` cards). Returns
    ``{woken_candidates, waiting_triggers, invalid_triggers, summary}``.
    """
    resolved_root = Path(repo_root).expanduser().resolve()
    eff_today = today if today is not None else _local_today()
    policy = cns_privacy.load_privacy_policy(resolved_root)
    configured_streams = cns_privacy._load_all_configured_streams(resolved_root)

    all_epic_dirs = _discover_epic_dirs(
        resolved_root,
        configured_streams,
        policy,
        epic_filter=epic_filter,
    )

    epics_index: dict[str, dict[str, str]] = {}
    scanned_epics: list[tuple[Path, str, list[dict[str, Any]]]] = []
    needs_git_tags = False

    for ep_dir in all_epic_dirs:
        if exclude_private and cns_privacy.is_epic_in_private_stream(resolved_root, ep_dir):
            continue
        eid = _epic_id_for_dir(ep_dir)
        cards = _read_epic_cards(ep_dir)
        visible_cards: list[dict[str, Any]] = []
        statuses: dict[str, str] = {}
        for meta in cards:
            if exclude_private and cns_privacy.card_matches_private_policy(
                card_meta=meta,
                policy=policy,
                repo_root=resolved_root,
            ):
                continue
            visible_cards.append(meta)
            cid = str(meta.get("id") or "").strip()
            if cid:
                statuses[cid] = str(meta.get("status") or "").strip().lower()

        epics_index[eid] = statuses
        if ep_dir.name != eid:
            epics_index.setdefault(ep_dir.name, statuses)

        if epic_filter and not _epic_matches_filter(ep_dir, eid, epic_filter, resolved_root):
            continue

        scanned_epics.append((ep_dir, eid, visible_cards))
        for meta in visible_cards:
            wo = meta.get("wake_on")
            if isinstance(wo, dict) and "git_tag" in wo:
                needs_git_tags = True

    git_tags = _list_git_tags(resolved_root) if needs_git_tags else set()

    woken_candidates: list[dict[str, Any]] = []
    waiting_triggers: list[dict[str, Any]] = []
    invalid_triggers: list[dict[str, Any]] = []
    scanned_cards = 0
    cards_with_wake_on = 0
    inactive_warnings_count = 0

    for ep_dir, eid, visible_cards in scanned_epics:
        for meta in visible_cards:
            scanned_cards += 1
            if "wake_on" not in meta or meta.get("wake_on") is None or meta.get("wake_on") == {}:
                continue
            cards_with_wake_on += 1
            res = evaluate_wake_on(
                meta,
                repo_root=resolved_root,
                epic_id=eid,
                epics_index=epics_index,
                git_tags=git_tags,
                today=eff_today,
            )
            card_path = meta.get("_card_path")
            try:
                rel_path = Path(card_path).relative_to(resolved_root).as_posix() if card_path else ""
            except ValueError:
                rel_path = str(card_path or "")
            res["title"] = str(meta.get("title") or "")
            res["status"] = str(meta.get("status") or "").strip().lower()
            res["hold"] = meta.get("hold") is True
            res["priority"] = meta.get("priority")
            res["card_path"] = rel_path

            dec = res["decision"]
            if dec == "surface_ready_to_wake":
                woken_candidates.append(res)
            elif dec in ("waiting_condition_unmet", "snoozed_defer"):
                waiting_triggers.append(res)
            elif dec == "deny_invalid_schema":
                invalid_triggers.append(res)
            elif res.get("warnings"):
                inactive_warnings_count += 1

    return {
        "woken_candidates": woken_candidates,
        "waiting_triggers": waiting_triggers,
        "invalid_triggers": invalid_triggers,
        "summary": {
            "today": eff_today.isoformat(),
            "scanned_epics": len(scanned_epics),
            "scanned_cards": scanned_cards,
            "cards_with_wake_on": cards_with_wake_on,
            "woken_count": len(woken_candidates),
            "waiting_count": len(waiting_triggers),
            "snoozed_count": sum(1 for item in waiting_triggers if item.get("is_snoozed")),
            "invalid_count": len(invalid_triggers),
            "inactive_warnings_count": inactive_warnings_count,
            "exclude_private": bool(exclude_private),
        },
    }


# ---------------------------------------------------------------------------
# Strict 5-Field UTC Cron Parser & Coalescing Schedule Evaluator (v1.9.0)
# ---------------------------------------------------------------------------

SCHEDULE_STATE_REL_PATH = ".eos-local/schedule_state.json"
SCHEDULE_LOCK_REL_PATH = ".eos-local/schedule_state.lock"
SCHEDULE_STATE_SCHEMA_VERSION = 1
MIN_SCHEDULE_CADENCE_SECONDS = 60

CRON_ALIASES: dict[str, str] = {
    "@hourly": "0 * * * *",
    "@daily": "0 0 * * *",
    "@weekly": "0 0 * * 0",
    "@monthly": "0 0 1 * *",
}

CRON_FIELD_SPECS: tuple[tuple[str, int, int, bool], ...] = (
    ("minute", 0, 59, False),
    ("hour", 0, 23, False),
    ("day_of_month", 1, 31, False),
    ("month", 1, 12, False),
    ("day_of_week", 0, 6, True),
)

_MONTH_MAX_DAYS: dict[int, int] = {
    1: 31,
    2: 29,
    3: 31,
    4: 30,
    5: 31,
    6: 30,
    7: 31,
    8: 31,
    9: 30,
    10: 31,
    11: 30,
    12: 31,
}

_SCHEDULE_ID_RE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9_.:/@-]{0,159}\Z")
_SUBMINUTE_UNIT_RE = re.compile(r"(?:^|[*/,-])\d+(?:ms|s)\Z", re.IGNORECASE)
_INPROC_SCHEDULE_LOCKS_GUARD = threading.Lock()
_INPROC_SCHEDULE_LOCKS: dict[str, threading.Lock] = {}


class ScheduleStateError(RuntimeError):
    """Raised when ``.eos-local/schedule_state.json`` is symlinked, unsafe, or corrupt."""


@dataclass(frozen=True)
class CronSchedule:
    """Parsed strict 5-field UTC cron schedule (minimum cadence ``>= 60s``)."""

    raw: str
    normalized: str
    alias: str | None
    minutes: tuple[int, ...]
    hours: tuple[int, ...]
    days_of_month: tuple[int, ...]
    months: tuple[int, ...]
    days_of_week: tuple[int, ...]
    dom_restricted: bool
    dow_restricted: bool
    min_interval_seconds: int = MIN_SCHEDULE_CADENCE_SECONDS
    _minute_set: frozenset[int] = field(init=False, repr=False, compare=False)
    _hour_set: frozenset[int] = field(init=False, repr=False, compare=False)
    _dom_set: frozenset[int] = field(init=False, repr=False, compare=False)
    _month_set: frozenset[int] = field(init=False, repr=False, compare=False)
    _dow_set: frozenset[int] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "_minute_set", frozenset(self.minutes))
        object.__setattr__(self, "_hour_set", frozenset(self.hours))
        object.__setattr__(self, "_dom_set", frozenset(self.days_of_month))
        object.__setattr__(self, "_month_set", frozenset(self.months))
        object.__setattr__(self, "_dow_set", frozenset(self.days_of_week))

    def matches(self, dt: datetime | str | int | float) -> bool:
        """Return ``True`` if ``dt`` (converted to UTC, minute resolution) matches."""
        utc_dt = _coerce_utc_datetime(dt)
        if utc_dt.minute not in self._minute_set or utc_dt.hour not in self._hour_set:
            return False
        if utc_dt.month not in self._month_set:
            return False
        return _day_matches_sets(
            utc_dt.year,
            utc_dt.month,
            utc_dt.day,
            dom_set=self._dom_set,
            dow_set=self._dow_set,
            dom_restricted=self.dom_restricted,
            dow_restricted=self.dow_restricted,
        )


def _day_matches_sets(
    year: int,
    month: int,
    day: int,
    *,
    dom_set: frozenset[int],
    dow_set: frozenset[int],
    dom_restricted: bool,
    dow_restricted: bool,
) -> bool:
    dow = (date(year, month, day).weekday() + 1) % 7
    dom_ok = day in dom_set
    dow_ok = dow in dow_set
    if dom_restricted and dow_restricted:
        return dom_ok or dow_ok
    return dom_ok and dow_ok


def _has_cron_control_chars(val: str) -> bool:
    return any(ord(ch) < 32 or ord(ch) == 127 for ch in val)


def _is_ascii_digits(token: str) -> bool:
    return bool(token) and token.isascii() and token.isdigit()


def _parse_cron_field(
    raw_field: str,
    *,
    field_name: str,
    min_val: int,
    max_val: int,
    allow_sunday_7: bool,
) -> tuple[tuple[int, ...], list[str]]:
    if not raw_field:
        return (), [f"{field_name} field must not be empty"]

    upper_bound = 7 if allow_sunday_7 else max_val
    values: set[int] = set()
    errors: list[str] = []

    parts = raw_field.split(",")
    for part in parts:
        if not part:
            errors.append(f"{field_name} has empty comma-separated token in {raw_field!r}")
            continue
        if _SUBMINUTE_UNIT_RE.search(part):
            errors.append(
                f"{field_name} token {part!r} uses sub-minute units (minimum cadence is {MIN_SCHEDULE_CADENCE_SECONDS}s)"
            )
            continue

        step = 1
        if "/" in part:
            if part.count("/") > 1:
                errors.append(f"{field_name} token {part!r} has multiple '/' step separators")
                continue
            base_str, step_str = part.split("/", 1)
            if not _is_ascii_digits(step_str):
                errors.append(f"{field_name} step in {part!r} must be a positive integer")
                continue
            step = int(step_str)
            if step <= 0:
                errors.append(f"{field_name} step in {part!r} must be >= 1 (got {step})")
                continue
            if base_str != "*" and "-" not in base_str:
                errors.append(
                    f"{field_name} step token {part!r} must use '*/n' or 'a-b/n' syntax"
                )
                continue
        else:
            base_str = part

        if base_str == "*":
            lo = min_val
            hi = max_val
            for v in range(lo, hi + 1, step):
                values.add(0 if (allow_sunday_7 and v == 7) else v)
            continue

        if "-" in base_str:
            if base_str.count("-") > 1:
                errors.append(f"{field_name} range {part!r} is malformed")
                continue
            lo_str, hi_str = base_str.split("-", 1)
            if not _is_ascii_digits(lo_str) or not _is_ascii_digits(hi_str):
                errors.append(f"{field_name} range {part!r} must use non-negative integer bounds")
                continue
            lo = int(lo_str)
            hi = int(hi_str)
            if lo < min_val or hi > upper_bound:
                errors.append(
                    f"{field_name} range {lo}-{hi} out of bounds ({min_val}..{upper_bound})"
                )
                continue
            if lo > hi:
                errors.append(f"{field_name} range {lo}-{hi} has start > end")
                continue
            for v in range(lo, hi + 1, step):
                values.add(0 if (allow_sunday_7 and v == 7) else v)
            continue

        if not _is_ascii_digits(base_str):
            errors.append(f"{field_name} token {part!r} is not a valid cron value")
            continue
        val = int(base_str)
        if val < min_val or val > upper_bound:
            errors.append(
                f"{field_name} value {val} out of bounds ({min_val}..{upper_bound})"
            )
            continue
        values.add(0 if (allow_sunday_7 and val == 7) else val)

    if errors:
        return (), errors
    return tuple(sorted(values)), []


def _compute_min_interval_seconds(minutes: tuple[int, ...], hours: tuple[int, ...]) -> int:
    min_gap_min: int | None = None
    if len(minutes) >= 2:
        min_gap_min = min(b - a for a, b in zip(minutes, minutes[1:]))
    has_adjacent_hour = (
        any((b - a) == 1 for a, b in zip(hours, hours[1:]))
        or (len(hours) >= 1 and hours[0] == 0 and hours[-1] == 23)
    )
    if has_adjacent_hour:
        wrap_gap_min = (60 - minutes[-1]) + minutes[0]
        min_gap_min = wrap_gap_min if min_gap_min is None else min(min_gap_min, wrap_gap_min)
    if min_gap_min is not None:
        return max(MIN_SCHEDULE_CADENCE_SECONDS, min_gap_min * 60)
    if len(hours) >= 2:
        min_hr_gap = min(b - a for a, b in zip(hours, hours[1:]))
        return max(MIN_SCHEDULE_CADENCE_SECONDS, min_hr_gap * 3600)
    return 86400


def _parse_cron_internal(expr: Any) -> tuple[CronSchedule | None, list[str]]:
    if not isinstance(expr, str):
        return None, [f"cron expression must be a string, got {type(expr).__name__}"]
    if _has_cron_control_chars(expr):
        return None, ["cron expression must not contain control characters, tabs, or newlines"]

    stripped = expr.strip()
    if not stripped:
        return None, ["cron expression must not be empty"]

    alias_used: str | None = None
    expanded = stripped
    if stripped.startswith("@"):
        lowered = stripped.lower()
        if lowered not in CRON_ALIASES:
            return None, [
                f"unknown or unsupported cron alias {stripped!r} "
                f"(allowed: {', '.join(sorted(CRON_ALIASES))})"
            ]
        alias_used = lowered
        expanded = CRON_ALIASES[lowered]

    fields = expanded.split(" ")
    if any(tok == "" for tok in fields):
        fields = [tok for tok in fields if tok]

    if len(fields) != 5:
        if len(fields) == 6:
            return None, [
                f"6-field/sub-minute cron expression {expr!r} is rejected; "
                f"strict 5-field UTC cron required (minimum cadence >= {MIN_SCHEDULE_CADENCE_SECONDS}s)"
            ]
        return None, [
            f"cron expression must have exactly 5 fields "
            f"(minute hour day_of_month month day_of_week), got {len(fields)}: {expr!r}"
        ]

    parsed_lists: list[tuple[int, ...]] = []
    all_errors: list[str] = []
    for raw_tok, (fname, lo, hi, allow_7) in zip(fields, CRON_FIELD_SPECS):
        vals, field_errs = _parse_cron_field(
            raw_tok,
            field_name=fname,
            min_val=lo,
            max_val=hi,
            allow_sunday_7=allow_7,
        )
        all_errors.extend(field_errs)
        parsed_lists.append(vals)

    if all_errors:
        return None, all_errors

    minutes, hours, doms, months, dows = parsed_lists
    dom_restricted = fields[2] != "*"
    dow_restricted = fields[4] != "*"

    if not dow_restricted:
        has_valid_cal_day = any(d <= _MONTH_MAX_DAYS[m] for m in months for d in doms)
        if not has_valid_cal_day:
            return None, [
                f"cron expression {expr!r} matches no valid calendar date "
                "(e.g., Feb 30/31 or Apr 31)"
            ]

    min_interval_sec = _compute_min_interval_seconds(minutes, hours)
    if min_interval_sec < MIN_SCHEDULE_CADENCE_SECONDS:  # pragma: no cover - defensive invariant
        return None, [
            f"cron minimum interval {min_interval_sec}s is below {MIN_SCHEDULE_CADENCE_SECONDS}s"
        ]

    sched = CronSchedule(
        raw=expr,
        normalized=" ".join(fields),
        alias=alias_used,
        minutes=minutes,
        hours=hours,
        days_of_month=doms,
        months=months,
        days_of_week=dows,
        dom_restricted=dom_restricted,
        dow_restricted=dow_restricted,
        min_interval_seconds=min_interval_sec,
    )
    return sched, []


def validate_cron_expression(expr: str) -> list[str]:
    """Validate a strict 5-field UTC cron expression and return a list of error strings."""
    _sched, errors = _parse_cron_internal(expr)
    return errors


def parse_cron_expression(expr: str) -> CronSchedule:
    """Parse a strict 5-field UTC cron expression or raise ``ValueError``."""
    sched, errors = _parse_cron_internal(expr)
    if errors or sched is None:
        raise ValueError("; ".join(errors) if errors else f"Invalid cron expression: {expr!r}")
    return sched


def _coerce_cron_schedule(expr: str | CronSchedule) -> CronSchedule:
    if isinstance(expr, CronSchedule):
        return expr
    return parse_cron_expression(expr)


def _coerce_utc_datetime(
    value: datetime | str | int | float | None,
    *,
    default_now: bool = False,
) -> datetime:
    if value is None:
        if default_now:
            return datetime.now(timezone.utc)
        raise ValueError("UTC datetime value must not be None")
    if isinstance(value, bool):
        raise ValueError(f"Expected datetime/ISO/epoch, got bool ({value!r})")
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(float(value), tz=timezone.utc)
    if isinstance(value, str):
        txt = value.strip()
        if not txt or _has_cron_control_chars(txt):
            raise ValueError(f"Invalid UTC timestamp string: {value!r}")
        if txt.endswith("Z") or txt.endswith("z"):
            txt = txt[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(txt)
        except ValueError as exc:
            raise ValueError(f"Invalid ISO UTC timestamp {value!r}: {exc}") from exc
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
    raise ValueError(f"Unsupported UTC timestamp type {type(value).__name__}: {value!r}")


def _format_utc_iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def next_cron_time(
    expr: str | CronSchedule,
    after_utc: datetime | str | int | float | None = None,
) -> datetime:
    """Return the earliest UTC ``datetime`` strictly after ``after_utc`` matching ``expr``."""
    sched = _coerce_cron_schedule(expr)
    after_dt = _coerce_utc_datetime(after_utc, default_now=True)
    cur = after_dt.replace(second=0, microsecond=0) + timedelta(minutes=1)
    max_year = min(9999, cur.year + 400)

    while cur.year <= max_year:
        if cur.month not in sched._month_set:
            next_m = next((m for m in sched.months if m > cur.month), None)
            if next_m is not None:
                cur = datetime(cur.year, next_m, 1, 0, 0, tzinfo=timezone.utc)
            else:
                if cur.year >= max_year:
                    break
                cur = datetime(cur.year + 1, sched.months[0], 1, 0, 0, tzinfo=timezone.utc)
            continue

        if not _day_matches_sets(
            cur.year,
            cur.month,
            cur.day,
            dom_set=sched._dom_set,
            dow_set=sched._dow_set,
            dom_restricted=sched.dom_restricted,
            dow_restricted=sched.dow_restricted,
        ):
            if cur.year == 9999 and cur.month == 12 and cur.day == 31:
                break
            cur = datetime(cur.year, cur.month, cur.day, 0, 0, tzinfo=timezone.utc) + timedelta(days=1)
            continue

        if cur.hour not in sched._hour_set:
            next_h = next((h for h in sched.hours if h > cur.hour), None)
            if next_h is not None:
                cur = cur.replace(hour=next_h, minute=sched.minutes[0])
            else:
                if cur.year == 9999 and cur.month == 12 and cur.day == 31:
                    break
                cur = datetime(cur.year, cur.month, cur.day, 0, 0, tzinfo=timezone.utc) + timedelta(days=1)
            continue

        if cur.minute not in sched._minute_set:
            next_min = next((mi for mi in sched.minutes if mi > cur.minute), None)
            if next_min is not None:
                cur = cur.replace(minute=next_min)
            else:
                next_h = next((h for h in sched.hours if h > cur.hour), None)
                if next_h is not None:
                    cur = cur.replace(hour=next_h, minute=sched.minutes[0])
                else:
                    if cur.year == 9999 and cur.month == 12 and cur.day == 31:
                        break
                    cur = datetime(cur.year, cur.month, cur.day, 0, 0, tzinfo=timezone.utc) + timedelta(days=1)
            continue

        return cur

    raise ValueError(f"No matching UTC cron occurrence found within 400 years for {sched.raw!r}")


def prev_cron_time(
    expr: str | CronSchedule,
    at_or_before_utc: datetime | str | int | float | None = None,
) -> datetime:
    """Return the most recent UTC ``datetime`` at or before ``at_or_before_utc`` matching ``expr``."""
    sched = _coerce_cron_schedule(expr)
    ref_dt = _coerce_utc_datetime(at_or_before_utc, default_now=True)
    cur = ref_dt.replace(second=0, microsecond=0)
    min_year = max(1, cur.year - 400)

    while cur.year >= min_year:
        if cur.month not in sched._month_set:
            prev_m = next((m for m in reversed(sched.months) if m < cur.month), None)
            if prev_m is not None:
                last_dom = calendar.monthrange(cur.year, prev_m)[1]
                cur = datetime(cur.year, prev_m, last_dom, 23, 59, tzinfo=timezone.utc)
            else:
                if cur.year <= min_year:
                    break
                prev_m = sched.months[-1]
                last_dom = calendar.monthrange(cur.year - 1, prev_m)[1]
                cur = datetime(cur.year - 1, prev_m, last_dom, 23, 59, tzinfo=timezone.utc)
            continue

        if not _day_matches_sets(
            cur.year,
            cur.month,
            cur.day,
            dom_set=sched._dom_set,
            dow_set=sched._dow_set,
            dom_restricted=sched.dom_restricted,
            dow_restricted=sched.dow_restricted,
        ):
            if cur.year == 1 and cur.month == 1 and cur.day == 1:
                break
            cur = datetime(cur.year, cur.month, cur.day, 23, 59, tzinfo=timezone.utc) - timedelta(days=1)
            continue

        if cur.hour not in sched._hour_set:
            prev_h = next((h for h in reversed(sched.hours) if h < cur.hour), None)
            if prev_h is not None:
                cur = cur.replace(hour=prev_h, minute=sched.minutes[-1])
            else:
                if cur.year == 1 and cur.month == 1 and cur.day == 1:
                    break
                cur = datetime(cur.year, cur.month, cur.day, 23, 59, tzinfo=timezone.utc) - timedelta(days=1)
            continue

        if cur.minute not in sched._minute_set:
            prev_min = next((mi for mi in reversed(sched.minutes) if mi < cur.minute), None)
            if prev_min is not None:
                cur = cur.replace(minute=prev_min)
            else:
                prev_h = next((h for h in reversed(sched.hours) if h < cur.hour), None)
                if prev_h is not None:
                    cur = cur.replace(hour=prev_h, minute=sched.minutes[-1])
                else:
                    if cur.year == 1 and cur.month == 1 and cur.day == 1:
                        break
                    cur = datetime(cur.year, cur.month, cur.day, 23, 59, tzinfo=timezone.utc) - timedelta(days=1)
            continue

        return cur

    raise ValueError(f"No prior UTC cron occurrence found within 400 years for {sched.raw!r}")


def _validate_schedule_id(schedule_id: Any) -> str:
    if not isinstance(schedule_id, str):
        raise ValueError(f"schedule_id must be a string, got {type(schedule_id).__name__}")
    clean = schedule_id.strip()
    if not clean or _has_cron_control_chars(clean) or ".." in clean or not _SCHEDULE_ID_RE.fullmatch(clean):
        raise ValueError(f"Invalid schedule_id {schedule_id!r}")
    return clean


def _resolve_safe_repo_root(repo_root: Path | str) -> Path:
    raw = Path(repo_root).expanduser()
    if os.path.islink(str(raw)) or raw.is_symlink():
        raise ScheduleStateError(f"Refusing symlinked repo_root for schedule state: {raw}")
    try:
        return raw.resolve()
    except OSError as exc:
        raise ScheduleStateError(f"Failed to resolve repo_root {raw}: {exc}") from exc


def _assert_safe_schedule_path(root: Path, rel_path: str, *, create_dir: bool) -> Path:
    parts = Path(rel_path).parts
    cur = root
    for idx, part in enumerate(parts):
        cur = cur / part
        is_leaf = idx == len(parts) - 1
        try:
            if os.path.islink(str(cur)) or cur.is_symlink():
                raise ScheduleStateError(f"Refusing symlinked schedule path: {cur}")
        except OSError as exc:
            raise ScheduleStateError(f"Failed to inspect schedule path {cur}: {exc}") from exc
        if not is_leaf:
            if cur.exists():
                if not cur.is_dir():
                    raise ScheduleStateError(f"Expected directory for schedule state ancestor: {cur}")
                try:
                    if not cur.resolve().is_relative_to(root):
                        raise ScheduleStateError(f"Schedule state directory escapes repo_root: {cur}")
                except OSError as exc:
                    raise ScheduleStateError(f"Failed to resolve {cur}: {exc}") from exc
            elif create_dir:
                cur.mkdir(parents=True, exist_ok=True)
                try:
                    os.chmod(cur, 0o700)
                except OSError:
                    pass
                if not cur.resolve().is_relative_to(root):
                    raise ScheduleStateError(f"Schedule state directory escapes repo_root: {cur}")
            else:
                return root / rel_path
    if cur.exists():
        if not cur.is_file():
            raise ScheduleStateError(f"Schedule state path is not a regular file: {cur}")
        try:
            if not cur.resolve().is_relative_to(root):
                raise ScheduleStateError(f"Schedule state file escapes repo_root: {cur}")
        except OSError as exc:
            raise ScheduleStateError(f"Failed to resolve schedule state file {cur}: {exc}") from exc
    return cur


def _inproc_schedule_lock_for(path: Path) -> threading.Lock:
    key = str(path)
    with _INPROC_SCHEDULE_LOCKS_GUARD:
        lock = _INPROC_SCHEDULE_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _INPROC_SCHEDULE_LOCKS[key] = lock
        return lock


@contextlib.contextmanager
def _schedule_state_lock(root: Path) -> Iterator[Path]:
    """Acquire dedicated ``.eos-local/schedule_state.lock`` (never nested with other locks)."""
    lock_path = _assert_safe_schedule_path(root, SCHEDULE_LOCK_REL_PATH, create_dir=True)
    inproc = _inproc_schedule_lock_for(lock_path)
    with inproc:
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(lock_path), flags, 0o600)
        try:
            if os.name != "nt":
                try:
                    os.fchmod(fd, 0o600)
                except OSError:
                    pass
            if fcntl is not None:
                fcntl.flock(fd, fcntl.LOCK_EX)
            yield lock_path
        finally:
            if fcntl is not None:
                try:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                except OSError:
                    pass
            os.close(fd)


def _default_schedule_state() -> dict[str, Any]:
    return {
        "schema_version": SCHEDULE_STATE_SCHEMA_VERSION,
        "updated_at_utc": None,
        "schedules": {},
    }


def _load_schedule_state(root: Path) -> dict[str, Any]:
    state_path = _assert_safe_schedule_path(root, SCHEDULE_STATE_REL_PATH, create_dir=False)
    if not state_path.exists():
        return _default_schedule_state()

    if os.name != "nt":
        try:
            st_mode = stat.S_IMODE(state_path.stat().st_mode)
        except OSError as exc:
            raise ScheduleStateError(f"Failed to stat {state_path}: {exc}") from exc
        if st_mode & 0o077:
            raise ScheduleStateError(
                f"Unsafe permissions 0o{st_mode:03o} on {state_path}; expected 0o600"
            )

    try:
        raw_text = state_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ScheduleStateError(f"Failed to read {state_path}: {exc}") from exc
    if not raw_text.strip():
        raise ScheduleStateError(f"Corrupt empty schedule state file: {state_path}")
    try:
        loaded = json.loads(raw_text)
    except ValueError as exc:
        raise ScheduleStateError(f"Corrupt JSON in schedule state file {state_path}: {exc}") from exc
    if not isinstance(loaded, dict):
        raise ScheduleStateError(
            f"Schedule state {state_path} must be a JSON object, got {type(loaded).__name__}"
        )

    raw_schedules = loaded.get("schedules")
    if raw_schedules is None:
        schedules: dict[str, dict[str, Any]] = {}
    elif isinstance(raw_schedules, dict):
        schedules = {
            str(k): dict(v)
            for k, v in raw_schedules.items()
            if isinstance(k, str) and isinstance(v, dict)
        }
    else:
        raise ScheduleStateError(
            f"Schedule state 'schedules' in {state_path} must be a JSON object"
        )

    return {
        "schema_version": SCHEDULE_STATE_SCHEMA_VERSION,
        "updated_at_utc": loaded.get("updated_at_utc"),
        "schedules": schedules,
    }


def _atomic_write_schedule_state(root: Path, state: dict[str, Any]) -> Path:
    state_path = _assert_safe_schedule_path(root, SCHEDULE_STATE_REL_PATH, create_dir=True)
    if atomic_write_json is not None:
        return atomic_write_json(state_path, state, indent=2, ensure_ascii=False, mode=0o600)
    fd, raw_temp = tempfile.mkstemp(prefix=".eos-sched.", suffix=".tmp", dir=str(state_path.parent))
    temp_path = Path(raw_temp)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(state, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            handle.flush()
            try:
                os.fsync(handle.fileno())
            except OSError:
                pass
        os.chmod(temp_path, 0o600)
        os.replace(temp_path, state_path)
        return state_path
    except BaseException:
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise


def _evaluate_schedule_with_state(
    clean_id: str,
    sched: CronSchedule,
    *,
    state_schedules: dict[str, dict[str, Any]],
    eff_now: datetime,
    explicit_last_fired: datetime | None,
) -> tuple[dict[str, Any], bool]:
    """Pure coalescing UTC evaluation against in-memory schedule state.

    Returns ``(result_dict, state_mutated)``. Emits at most 1 coalesced tick
    regardless of elapsed sleep duration, and 0 ticks within the same UTC
    minute or before the next scheduled occurrence.
    """
    persisted_entry = state_schedules.get(clean_id)
    eff_last_fired: datetime | None = explicit_last_fired
    if eff_last_fired is None and isinstance(persisted_entry, dict):
        raw_last = persisted_entry.get("last_fired_utc")
        if raw_last is not None:
            eff_last_fired = _coerce_utc_datetime(raw_last)

    latest_due = prev_cron_time(sched, eff_now)
    next_due = next_cron_time(sched, eff_now)

    if eff_last_fired is None:
        due = True
        coalesced = False
    else:
        due = latest_due > eff_last_fired
        if due:
            first_after_last = next_cron_time(sched, eff_last_fired)
            coalesced = first_after_last < latest_due
        else:
            coalesced = False

    ticks = 1 if due else 0
    new_last_fired = latest_due if due else eff_last_fired

    state_mutated = False
    if due:
        prev_count = 0
        if isinstance(persisted_entry, dict):
            raw_cnt = persisted_entry.get("fire_count", 0)
            if isinstance(raw_cnt, int) and not isinstance(raw_cnt, bool) and raw_cnt >= 0:
                prev_count = raw_cnt
        state_schedules[clean_id] = {
            "expr": sched.raw,
            "normalized_expr": sched.normalized,
            "last_fired_utc": _format_utc_iso(latest_due),
            "last_evaluated_utc": _format_utc_iso(eff_now),
            "fire_count": prev_count + 1,
        }
        state_mutated = True

    result = {
        "schedule_id": clean_id,
        "expr": sched.raw,
        "normalized_expr": sched.normalized,
        "due": due,
        "ticks": ticks,
        "emitted_ticks": ticks,
        "coalesced": coalesced,
        "now_utc": _format_utc_iso(eff_now),
        "last_fired_utc": _format_utc_iso(new_last_fired) if new_last_fired is not None else None,
        "previous_fired_utc": _format_utc_iso(eff_last_fired) if eff_last_fired is not None else None,
        "scheduled_tick_utc": _format_utc_iso(latest_due),
        "next_due_utc": _format_utc_iso(next_due),
        "recorded": False,
        "errors": [],
    }
    return result, state_mutated


def evaluate_schedule_due(
    schedule_id: str,
    expr: str | CronSchedule,
    *,
    repo_root: Path | str | None = None,
    now_utc: datetime | str | int | float | None = None,
    last_fired_utc: datetime | str | int | float | None = None,
    record: bool = True,
) -> dict[str, Any]:
    """Evaluate whether ``schedule_id`` (with 5-field UTC cron ``expr``) is due.

    Enforces the coalescing zero-backfill invariant: even after multi-day or
    multi-week machine sleep, returns at most 1 coalesced tick (``ticks in {0, 1}``),
    and repeated calls within the same UTC minute emit 0 ticks. When ``record=True``
    and ``repo_root`` is provided, atomically persists state with ``0o600``
    permissions in ``.eos-local/schedule_state.json``.
    """
    clean_id = _validate_schedule_id(schedule_id)
    sched = _coerce_cron_schedule(expr)
    eff_now = _coerce_utc_datetime(now_utc, default_now=True)
    explicit_last = _coerce_utc_datetime(last_fired_utc) if last_fired_utc is not None else None

    if repo_root is None:
        state_schedules: dict[str, dict[str, Any]] = {}
        res, _mutated = _evaluate_schedule_with_state(
            clean_id,
            sched,
            state_schedules=state_schedules,
            eff_now=eff_now,
            explicit_last_fired=explicit_last,
        )
        return res

    root = _resolve_safe_repo_root(repo_root)
    if not record:
        state = _load_schedule_state(root)
        res, _mutated = _evaluate_schedule_with_state(
            clean_id,
            sched,
            state_schedules=dict(state.get("schedules") or {}),
            eff_now=eff_now,
            explicit_last_fired=explicit_last,
        )
        return res

    with _schedule_state_lock(root):
        state = _load_schedule_state(root)
        schedules = state.setdefault("schedules", {})
        res, mutated = _evaluate_schedule_with_state(
            clean_id,
            sched,
            state_schedules=schedules,
            eff_now=eff_now,
            explicit_last_fired=explicit_last,
        )
        if mutated:
            state["updated_at_utc"] = _format_utc_iso(eff_now)
            _atomic_write_schedule_state(root, state)
            res["recorded"] = True
    return res


def _extract_card_schedule_spec(card: dict[str, Any]) -> tuple[bool, str | None, bool, list[str]]:
    """Extract ``(has_schedule, expr, enabled, errors)`` from a card or rule dict."""
    if "schedule" not in card or card.get("schedule") is None:
        return False, None, True, []

    raw_sched = card.get("schedule")
    raw_enabled = card.get("schedule_enabled", card.get("enabled", True))
    enabled = True if raw_enabled is None else bool(raw_enabled)
    if isinstance(raw_sched, str):
        expr = raw_sched
        return True, expr, enabled, validate_cron_expression(expr)

    if isinstance(raw_sched, dict):
        if "enabled" in raw_sched:
            if not isinstance(raw_sched["enabled"], bool):
                return True, None, False, [
                    f"schedule.enabled must be a boolean, got {type(raw_sched['enabled']).__name__}"
                ]
            enabled = raw_sched["enabled"]
        raw_expr = None
        for key in ("cron", "expr", "expression", "schedule"):
            if key in raw_sched and raw_sched[key] is not None:
                raw_expr = raw_sched[key]
                break
        if raw_expr is None:
            return True, None, enabled, ["schedule mapping must specify 'cron' or 'expr'"]
        if not isinstance(raw_expr, str):
            return True, None, enabled, [
                f"schedule cron value must be a string, got {type(raw_expr).__name__}"
            ]
        return True, raw_expr, enabled, validate_cron_expression(raw_expr)

    return True, None, enabled, [
        f"schedule must be a cron string or mapping, got {type(raw_sched).__name__}"
    ]


def _derive_card_schedule_id(card: dict[str, Any], idx: int) -> str:
    explicit = card.get("schedule_id")
    if isinstance(explicit, str) and explicit.strip():
        return _validate_schedule_id(explicit)
    card_id = str(card.get("id") or card.get("card_id") or "").strip()
    epic_id = str(card.get("epic_id") or card.get("epic") or "").strip()
    if epic_id and card_id:
        return _validate_schedule_id(f"card:{epic_id}/{card_id}")
    if card_id:
        return _validate_schedule_id(f"card:{card_id}")
    raw_path = card.get("_card_path") or card.get("card_path")
    if raw_path:
        return _validate_schedule_id(f"card:{Path(str(raw_path)).stem}")
    return f"schedule:{idx}"


def evaluate_card_schedules(
    repo_root: Path | str | None,
    cards: Iterable[dict[str, Any]],
    *,
    now_utc: datetime | str | int | float | None = None,
    record: bool = True,
) -> dict[str, Any]:
    """Evaluate ``schedule:`` definitions across cards/rules for ``cns_reflex`` and ``epic validate``.

    Validates cron syntax on all items (recording syntax failures in
    ``invalid_schedules`` without crashing), skips closed/disabled cards, and
    applies coalescing zero-backfill UTC evaluation to active schedules.
    """
    eff_now = _coerce_utc_datetime(now_utc, default_now=True)
    cards_list = list(cards)

    due_schedules: list[dict[str, Any]] = []
    waiting_schedules: list[dict[str, Any]] = []
    invalid_schedules: list[dict[str, Any]] = []
    skipped_schedules: list[dict[str, Any]] = []
    scheduled_count = 0

    candidates: list[tuple[dict[str, Any], str, CronSchedule, str, str, str, str]] = []

    for idx, raw_card in enumerate(cards_list):
        if not isinstance(raw_card, dict):
            continue
        has_sched, raw_expr, enabled, errs = _extract_card_schedule_spec(raw_card)
        if not has_sched:
            continue
        scheduled_count += 1

        card_id = str(raw_card.get("id") or raw_card.get("card_id") or "").strip()
        epic_id = str(raw_card.get("epic_id") or raw_card.get("epic") or "").strip()
        status = str(raw_card.get("status") or "").strip().lower()
        card_path = str(raw_card.get("_card_path") or raw_card.get("card_path") or "")

        try:
            sched_id = _derive_card_schedule_id(raw_card, idx)
        except ValueError as exc:
            errs = [*errs, str(exc)]
            sched_id = f"invalid:{idx}"

        if errs or raw_expr is None:
            invalid_schedules.append({
                "schedule_id": sched_id,
                "card_id": card_id,
                "epic_id": epic_id,
                "status": status,
                "card_path": card_path,
                "expr": raw_expr,
                "due": False,
                "ticks": 0,
                "errors": errs or ["invalid schedule"],
            })
            continue

        if status in CLOSED_CARD_STATUSES or not enabled:
            skipped_schedules.append({
                "schedule_id": sched_id,
                "card_id": card_id,
                "epic_id": epic_id,
                "status": status,
                "card_path": card_path,
                "expr": raw_expr,
                "enabled": enabled,
                "due": False,
                "ticks": 0,
                "reason": "closed_status" if status in CLOSED_CARD_STATUSES else "disabled",
            })
            continue

        sched = parse_cron_expression(raw_expr)
        candidates.append((raw_card, sched_id, sched, card_id, epic_id, status, card_path))

    def _run_candidates(state_schedules: dict[str, dict[str, Any]]) -> bool:
        any_mutated = False
        for raw_card, sched_id, sched, card_id, epic_id, status, card_path in candidates:
            explicit_last = (
                _coerce_utc_datetime(raw_card["last_fired_utc"])
                if raw_card.get("last_fired_utc") is not None
                else None
            )
            res, mutated = _evaluate_schedule_with_state(
                sched_id,
                sched,
                state_schedules=state_schedules,
                eff_now=eff_now,
                explicit_last_fired=explicit_last,
            )
            if mutated:
                any_mutated = True
            res["card_id"] = card_id
            res["epic_id"] = epic_id
            res["status"] = status
            res["card_path"] = card_path
            res["title"] = str(raw_card.get("title") or "")
            if res["due"]:
                due_schedules.append(res)
            else:
                waiting_schedules.append(res)
        return any_mutated

    if repo_root is None:
        _run_candidates({})
    else:
        root = _resolve_safe_repo_root(repo_root)
        if not record or not candidates:
            state = _load_schedule_state(root)
            _run_candidates(dict(state.get("schedules") or {}))
        else:
            with _schedule_state_lock(root):
                state = _load_schedule_state(root)
                schedules = state.setdefault("schedules", {})
                if _run_candidates(schedules):
                    state["updated_at_utc"] = _format_utc_iso(eff_now)
                    _atomic_write_schedule_state(root, state)
                    for item in due_schedules:
                        item["recorded"] = True

    return {
        "now_utc": _format_utc_iso(eff_now),
        "due_schedules": due_schedules,
        "waiting_schedules": waiting_schedules,
        "invalid_schedules": invalid_schedules,
        "skipped_schedules": skipped_schedules,
        "summary": {
            "scanned_count": len(cards_list),
            "scheduled_count": scheduled_count,
            "due_count": len(due_schedules),
            "waiting_count": len(waiting_schedules),
            "invalid_count": len(invalid_schedules),
            "skipped_count": len(skipped_schedules),
            "record": bool(record),
        },
    }


__all__ = [
    "ACTIVE_UNHELD_WARN_STATUSES",
    "CLOSED_CARD_STATUSES",
    "CRON_ALIASES",
    "CRON_FIELD_SPECS",
    "CronSchedule",
    "MIN_SCHEDULE_CADENCE_SECONDS",
    "SCHEDULE_LOCK_REL_PATH",
    "SCHEDULE_STATE_REL_PATH",
    "SCHEDULE_STATE_SCHEMA_VERSION",
    "ScheduleStateError",
    "WAKE_ON_ALLOWED_KEYS",
    "WAKE_ON_CONDITION_KEYS",
    "WAKE_ON_GATE_DECISIONS",
    "WAKE_ON_MODES",
    "compute_snooze_until",
    "evaluate_card_schedules",
    "evaluate_schedule_due",
    "evaluate_wake_on",
    "evaluate_wake_on_gate",
    "next_cron_time",
    "normalize_wake_on_for_hash",
    "parse_cron_expression",
    "prev_cron_time",
    "scan_repo_wake_triggers",
    "validate_cron_expression",
    "validate_wake_on_schema",
]
