"""Local mechanical ``wake_on:`` conditional trigger engine for EOS.

Pure Python 3.9+ stdlib + PyYAML + sibling EOS modules (``eos_config``,
``eos_privacy``, ``eos_sentinel``). Zero network imports, zero ``shell=True``,
zero nested locks, and 100% read-only evaluation: fired triggers surface to
human operators and NEVER auto-claim or auto-transition cards without explicit
human confirmation.
"""

from __future__ import annotations

import os
import re
import subprocess
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import yaml

try:
    import eos_config
    import eos_privacy
    import eos_sentinel
except ImportError:  # pragma: no cover - package-relative fallback
    from . import eos_config, eos_privacy, eos_sentinel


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
        cleaned = eos_sentinel.validate_slug(val)
    except eos_sentinel.SentinelError:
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
        clean_slug = eos_sentinel.validate_slug(slug)
        resolved_root = repo_root.expanduser().resolve()
        bdir = eos_sentinel.eos_board.board_dir(resolved_root)
        sdir = eos_sentinel.sentinels_dir(resolved_root)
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
        res = eos_sentinel.check_sentinel(resolved_root, clean_slug, require_ci=False, verify_head=False)
    except (eos_sentinel.SentinelError, OSError, ValueError) as exc:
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
                loaded = eos_config.yaml_safe_load(raw_fm)
            except yaml.YAMLError:
                return {}
            if isinstance(loaded, dict):
                return {str(k): v for k, v in loaded.items()}
            return {}
    return {}


def _epic_id_for_dir(ep_dir: Path) -> str:
    ep_md = ep_dir / "_eos" / "EPIC.md"
    if ep_md.is_file() and not ep_md.is_symlink():
        fm = _split_front_matter(ep_md)
        raw_id = fm.get("id")
        if isinstance(raw_id, str) and raw_id.strip():
            return raw_id.strip()
    try:
        disp = eos_config.epic_display_name(ep_dir)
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
    skip_dirs = set(eos_privacy._SCAN_SKIP_DIRS)

    def _register(cand: Path) -> None:
        if cand.is_symlink():
            return
        try:
            res = cand.resolve()
        except OSError:
            return
        if not res.is_relative_to(root_res):
            return
        if (res / "_eos" / "work").is_dir() and res not in seen:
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
            if (cur / "_eos" / "work").is_dir():
                _register(cur)
                dirnames[:] = [d for d in sorted(dirnames) if d not in skip_dirs and d != "_eos"]
                continue
            kept: list[str] = []
            for d in sorted(dirnames):
                if d in skip_dirs:
                    continue
                if d == ".eos-local" and not allow_eos_local:
                    continue
                if (cur / d).is_symlink():
                    continue
                kept.append(d)
            dirnames[:] = kept

    _walk(root_res, allow_eos_local=False)

    priv_root = str(policy.get("private_storage_root") or eos_privacy.DEFAULT_PRIVATE_STORAGE_ROOT)
    for rel_extra in (".eos-local/streams", priv_root):
        raw_extra = root_res / rel_extra
        if not raw_extra.is_symlink() and raw_extra.is_dir():
            _walk(raw_extra, allow_eos_local=True)

    for stream in configured_streams:
        for rel_p in eos_privacy._stream_paths(stream, root_res):
            raw_cand = root_res / rel_p
            if raw_cand.is_symlink():
                continue
            if (raw_cand / "_eos" / "work").is_dir():
                _register(raw_cand)
            elif raw_cand.is_dir():
                _walk(raw_cand, allow_eos_local=True)

    if epic_filter:
        raw_filt = str(epic_filter).strip().replace("\\", "/").rstrip("/")
        if raw_filt and not raw_filt.startswith("/") and ".." not in Path(raw_filt).parts:
            cand_p = root_res / raw_filt
            if cand_p.name == "_eos":
                cand_p = cand_p.parent
            _register(cand_p)

    return sorted(found, key=lambda p: p.as_posix())


def _read_epic_cards(ep_dir: Path) -> list[dict[str, Any]]:
    """Read all card front matter dicts under ``<ep_dir>/_eos/work/*.md`` safely."""
    work_dir = ep_dir / "_eos" / "work"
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
    policy = eos_privacy.load_privacy_policy(root_res)
    configured_streams = eos_privacy._load_all_configured_streams(root_res)
    epic_dirs = _discover_epic_dirs(root_res, configured_streams, policy)

    index: dict[str, dict[str, str]] = {}
    for ep_dir in epic_dirs:
        if exclude_private and eos_privacy.is_epic_in_private_stream(root_res, ep_dir):
            continue
        eid = _epic_id_for_dir(ep_dir)
        statuses: dict[str, str] = {}
        for meta in _read_epic_cards(ep_dir):
            if exclude_private and eos_privacy.card_matches_private_policy(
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
    if parts and parts[-1] == "_eos":
        parts = parts[:-1]
    token = parts[-1] if parts else raw
    if epic_id == token or ep_dir.name == token or ep_dir.name.startswith(f"{token}_"):
        return True
    cand_dir = (root / raw).resolve() if not Path(raw).is_absolute() else Path(raw).resolve()
    if cand_dir.name == "_eos":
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
    policy = eos_privacy.load_privacy_policy(resolved_root)
    configured_streams = eos_privacy._load_all_configured_streams(resolved_root)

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
        if exclude_private and eos_privacy.is_epic_in_private_stream(resolved_root, ep_dir):
            continue
        eid = _epic_id_for_dir(ep_dir)
        cards = _read_epic_cards(ep_dir)
        visible_cards: list[dict[str, Any]] = []
        statuses: dict[str, str] = {}
        for meta in cards:
            if exclude_private and eos_privacy.card_matches_private_policy(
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


__all__ = [
    "ACTIVE_UNHELD_WARN_STATUSES",
    "CLOSED_CARD_STATUSES",
    "WAKE_ON_ALLOWED_KEYS",
    "WAKE_ON_CONDITION_KEYS",
    "WAKE_ON_GATE_DECISIONS",
    "WAKE_ON_MODES",
    "compute_snooze_until",
    "evaluate_wake_on",
    "evaluate_wake_on_gate",
    "normalize_wake_on_for_hash",
    "scan_repo_wake_triggers",
    "validate_wake_on_schema",
]
