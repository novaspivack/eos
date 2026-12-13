"""Human-in-the-Loop Interactive Wait, Wall-Clock Pause, Reminder & Capability Preflight Engine for EOS v1.9.0.

Pure Python 3.9+ stdlib (+ PyYAML via ``cns_config``) + sibling core modules only.
100% offline: zero network imports, zero ``eval``/``exec``/``subprocess``, zero
``framework -> modules`` imports, and zero nested locks.

State persistence:
- Stores per-card human-wait episodes in gitignored ``0o600``
  ``<repo_root>/.eos-local/human_wait_state.json`` using atomic writes,
  symlink-free ancestor checks, and a dedicated non-nested lock
  (``.eos-local/human_wait.lock``).

Formally exportable finite gates (Lean 4 ``decide`` ready for ``S3-02g``):
- ``evaluate_human_wait_gate(...)`` (160 finite states)
- ``evaluate_capability_preflight_gate(...)`` (48 finite states)
"""

from __future__ import annotations

import contextlib
import copy
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import stat
import sys
import threading
import time
from typing import Any, Iterator, Mapping

try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - Windows fallback
    _fcntl = None  # type: ignore[assignment]

try:
    from _atomic import atomic_write_json
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_json

try:
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config


SCHEMA_VERSION = 1
HUMAN_WAIT_STATE_REL = ".cns-local/human_wait_state.json"
HUMAN_WAIT_LOCK_REL = ".cns-local/human_wait.lock"
DEFAULT_REMINDER_THRESHOLD_MINUTES = 15.0

VALID_AWAITING_KINDS: tuple[str, ...] = (
    "permission",
    "login",
    "external_access",
    "manual_action",
)

VALID_EXECUTION_ENVS: tuple[str, ...] = (
    "local_ide",
    "cloud_vm",
    "headless_ci",
)

ORDERED_DESKTOP_CAPABILITIES: tuple[str, ...] = (
    "desktop_browser",
    "local_keychain",
    "interactive_login",
    "gui_window",
)
DESKTOP_ONLY_CAPABILITIES: frozenset[str] = frozenset(ORDERED_DESKTOP_CAPABILITIES)
_DESKTOP_CAPABILITY_ALIASES: dict[str, str] = {
    "human_login": "interactive_login",
    "browser_login": "desktop_browser",
    "oauth_browser": "desktop_browser",
}

VALID_HUMAN_WAIT_GATE_ACTIONS: tuple[str, ...] = (
    "enter_wait",
    "reclaim_check",
    "wall_budget_check",
    "send_reminder",
    "resume_wait",
)

HUMAN_WAIT_GATE_DECISIONS: tuple[str, ...] = (
    "allow_enter_human_wait",
    "deny_invalid_awaiting_kind",
    "exempt_from_stale_reclaim",
    "normal_reclaim_eligible",
    "pause_wall_clock",
    "count_wall_clock",
    "send_single_reminder",
    "skip_reminder",
    "allow_human_resume",
    "deny_resume_requires_human_and_active_wait",
)

CAPABILITY_PREFLIGHT_GATE_DECISIONS: tuple[str, ...] = (
    "allow_preflight",
    "fail_fast_missing_desktop_capability",
)

_HUMAN_ACTOR_NAMES: frozenset[str] = frozenset(
    {
        "human",
        "owner",
        "human_owner",
        "project_owner",
    }
)

_INPROC_LOCKS_GUARD = threading.Lock()
_INPROC_LOCKS: dict[str, threading.Lock] = {}


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class HumanWaitError(Exception):
    """Base exception for EOS human-wait & capability preflight errors."""


class HumanWaitValidationError(HumanWaitError, ValueError):
    """Raised on invalid human-wait parameters, timestamps, or capability inputs."""


class HumanWaitPermissionError(HumanWaitError, PermissionError):
    """Raised when a non-human actor attempts a human-only wait operation."""


class HumanWaitStateError(HumanWaitError, RuntimeError):
    """Raised when ``.eos-local/human_wait_state.json`` is missing, symlinked, or corrupt."""


class CapabilityPreflightError(HumanWaitError, RuntimeError):
    """Raised when execution environment lacks required desktop capabilities."""


# ---------------------------------------------------------------------------
# 1. Pure Finite Deterministic Gates (160 + 48 states -> Lean 4 exportable)
# ---------------------------------------------------------------------------


def evaluate_human_wait_gate(
    action: str,
    valid_awaiting_kind: bool,
    card_is_waiting_human: bool,
    actor_is_human: bool,
    reminder_already_sent: bool,
    threshold_elapsed: bool,
) -> str:
    """Evaluate the 160-state pure finite human-in-the-loop wait gate.

    Parameters
    ----------
    action:
        One of ``VALID_HUMAN_WAIT_GATE_ACTIONS`` (5 choices).
    valid_awaiting_kind:
        Whether ``awaiting_kind`` is in ``VALID_AWAITING_KINDS``.
    card_is_waiting_human:
        Whether the card currently has an active human wait.
    actor_is_human:
        Whether the acting principal is a verified human owner/operator.
    reminder_already_sent:
        Whether a deduplicated reminder has already fired in the current episode.
    threshold_elapsed:
        Whether ``reminder_threshold_minutes`` has elapsed since wait start.
    """
    if action not in VALID_HUMAN_WAIT_GATE_ACTIONS:
        raise ValueError(
            f"Invalid human-wait gate action {action!r}; expected one of {', '.join(VALID_HUMAN_WAIT_GATE_ACTIONS)}"
        )

    valid_kind = bool(valid_awaiting_kind)
    waiting = bool(card_is_waiting_human)
    is_human = bool(actor_is_human)
    reminded = bool(reminder_already_sent)
    elapsed = bool(threshold_elapsed)

    if action == "enter_wait":
        return "allow_enter_human_wait" if valid_kind else "deny_invalid_awaiting_kind"
    if action == "reclaim_check":
        return "exempt_from_stale_reclaim" if waiting else "normal_reclaim_eligible"
    if action == "wall_budget_check":
        return "pause_wall_clock" if waiting else "count_wall_clock"
    if action == "send_reminder":
        if waiting and elapsed and not reminded:
            return "send_single_reminder"
        return "skip_reminder"
    # action == "resume_wait"
    if waiting and is_human:
        return "allow_human_resume"
    return "deny_resume_requires_human_and_active_wait"


def evaluate_capability_preflight_gate(
    env_kind: str,
    needs_desktop_browser: bool,
    needs_local_keychain: bool,
    needs_interactive_login: bool,
    needs_gui_window: bool,
) -> str:
    """Evaluate the 48-state pure finite desktop-vs-cloud capability preflight gate.

    Enforces Anti-Silent-Degradation: ``cloud_vm`` and ``headless_ci`` fail fast
    with ``"fail_fast_missing_desktop_capability"`` whenever any desktop-only
    capability is required, while ``local_ide`` allows execution.
    """
    if env_kind not in VALID_EXECUTION_ENVS:
        raise ValueError(
            f"Invalid execution env_kind {env_kind!r}; expected one of {', '.join(VALID_EXECUTION_ENVS)}"
        )

    if env_kind == "local_ide":
        return "allow_preflight"

    if (
        bool(needs_desktop_browser)
        or bool(needs_local_keychain)
        or bool(needs_interactive_login)
        or bool(needs_gui_window)
    ):
        return "fail_fast_missing_desktop_capability"
    return "allow_preflight"


# ---------------------------------------------------------------------------
# 2. Internal Validation, Path Safety, Locking & Time Normalization
# ---------------------------------------------------------------------------


def _inproc_lock_for(path: Path) -> threading.Lock:
    key = str(path)
    with _INPROC_LOCKS_GUARD:
        lock = _INPROC_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _INPROC_LOCKS[key] = lock
        return lock


def _is_human_actor(actor: str | None) -> bool:
    norm = str(actor or "").strip().lower()
    return norm in _HUMAN_ACTOR_NAMES


def _normalize_id(value: str, label: str) -> str:
    clean = str(value or "").strip()
    if not clean:
        raise HumanWaitValidationError(f"{label} must be a non-empty string")
    return clean


def _record_key(epic_id: str, card_id: str) -> str:
    return f"{epic_id}::{card_id}"


def _coerce_now_ts(now_ts: float | int | datetime | str | None) -> float:
    if now_ts is None:
        return time.time()
    if isinstance(now_ts, bool):
        raise HumanWaitValidationError("now_ts must not be a boolean")
    if isinstance(now_ts, (int, float)):
        val = float(now_ts)
        if not math.isfinite(val):
            raise HumanWaitValidationError(f"now_ts must be finite, got {now_ts!r}")
        return val
    if isinstance(now_ts, datetime):
        dt = now_ts if now_ts.tzinfo is not None else now_ts.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).timestamp()
    if isinstance(now_ts, str):
        raw = now_ts.strip()
        if not raw:
            return time.time()
        try:
            iso = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
            dt = datetime.fromisoformat(iso)
        except ValueError as exc:
            raise HumanWaitValidationError(f"Invalid ISO timestamp for now_ts: {now_ts!r}") from exc
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).timestamp()
    raise HumanWaitValidationError(f"Unsupported now_ts type: {type(now_ts).__name__}")


def _ts_to_iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _coerce_threshold_minutes(raw: Any) -> float:
    if raw is None:
        return DEFAULT_REMINDER_THRESHOLD_MINUTES
    if isinstance(raw, bool):
        raise HumanWaitValidationError("reminder_threshold_minutes must not be a boolean")
    try:
        val = float(raw)
    except (TypeError, ValueError) as exc:
        raise HumanWaitValidationError(
            f"reminder_threshold_minutes must be numeric, got {raw!r}"
        ) from exc
    if not math.isfinite(val) or val < 0.0:
        raise HumanWaitValidationError(
            f"reminder_threshold_minutes must be finite and >= 0, got {raw!r}"
        )
    return val


def _coerce_elapsed_seconds(raw: Any) -> float:
    if isinstance(raw, bool):
        raise HumanWaitValidationError("total_elapsed_seconds must not be a boolean")
    try:
        val = float(raw)
    except (TypeError, ValueError) as exc:
        raise HumanWaitValidationError(
            f"total_elapsed_seconds must be numeric, got {raw!r}"
        ) from exc
    if not math.isfinite(val):
        raise HumanWaitValidationError(f"total_elapsed_seconds must be finite, got {raw!r}")
    return max(0.0, val)


def _coerce_nonneg_finite_float(raw: Any, *, default: float = 0.0) -> float:
    if raw is None or isinstance(raw, bool):
        return default
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(val) or val < 0.0:
        return default
    return val


def _extract_meta_dict(card_meta: Any) -> dict[str, Any] | None:
    if isinstance(card_meta, dict):
        return card_meta
    if hasattr(card_meta, "meta") and isinstance(getattr(card_meta, "meta"), dict):
        return getattr(card_meta, "meta")
    return None


def detect_execution_env(
    repo_root: Path | str | None = None,
    *,
    env: Mapping[str, str] | None = None,
) -> str:
    """Detect current execution environment (``local_ide``, ``cloud_vm``, or ``headless_ci``)."""
    environ = env if env is not None else os.environ

    explicit = str(environ.get("CNS_EXECUTION_ENV") or "").strip().lower()
    if explicit in VALID_EXECUTION_ENVS:
        return explicit

    for ci_key in ("CI", "GITHUB_ACTIONS", "GITLAB_CI", "BUILDKITE", "CIRCLECI", "JENKINS_URL", "TRAVIS"):
        val = str(environ.get(ci_key) or "").strip().lower()
        if val and val not in ("0", "false", "no", "off"):
            return "headless_ci"

    for cloud_key in (
        "CODESPACES",
        "GITPOD_WORKSPACE_ID",
        "CLOUD_SHELL",
        "KUBERNETES_SERVICE_HOST",
        "REMOTE_CONTAINERS",
        "AWS_EXECUTION_ENV",
        "ECS_CONTAINER_METADATA_URI",
    ):
        val = str(environ.get(cloud_key) or "").strip().lower()
        if val and val not in ("0", "false", "no", "off"):
            return "cloud_vm"

    if sys.platform not in ("darwin", "win32"):
        has_ssh = bool(environ.get("SSH_CONNECTION") or environ.get("SSH_TTY"))
        has_gui = bool(environ.get("DISPLAY") or environ.get("WAYLAND_DISPLAY") or environ.get("TERM_PROGRAM"))
        if has_ssh and not has_gui:
            return "cloud_vm"

    if repo_root is not None:
        try:
            cfg = cns_config.load_repo_config(repo_root=Path(repo_root).expanduser().resolve())
            if isinstance(cfg, dict):
                for section in ("execution", "runtime", "capabilities"):
                    sec = cfg.get(section)
                    if isinstance(sec, dict):
                        ek = str(sec.get("env_kind") or "").strip().lower()
                        if ek in VALID_EXECUTION_ENVS:
                            return ek
        except Exception:  # noqa: BLE001
            pass

    return "local_ide"


def _resolve_safe_repo_root(repo_root: Path | str) -> Path:
    raw = Path(repo_root).expanduser()
    if os.path.islink(str(raw)) or raw.is_symlink():
        raise HumanWaitStateError(f"Refusing symlinked repo_root: {raw}")
    if raw.exists() and not raw.is_dir():
        raise HumanWaitStateError(f"repo_root is not a directory: {raw}")
    return raw.resolve()


def _ensure_safe_local_dir(root: Path, *, create: bool) -> Path:
    for cand_name in (".cns-local", ".eos-local"):
        cand = root / cand_name
        if os.path.islink(str(cand)) or cand.is_symlink():
            raise HumanWaitStateError(f"Refusing symlinked {cand_name} directory: {cand}")
    local_dir = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local")
    if local_dir.exists():
        if not local_dir.is_dir():
            raise HumanWaitStateError(f"{local_dir.name} exists and is not a directory: {local_dir}")
        resolved = local_dir.resolve()
        if not resolved.is_relative_to(root):
            raise HumanWaitStateError(f"{local_dir.name} escapes repo_root: {resolved}")
        return resolved
    if not create:
        return local_dir
    local_dir.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        try:
            os.chmod(local_dir, 0o700)
        except OSError:
            pass
    resolved = local_dir.resolve()
    if not resolved.is_relative_to(root):
        raise HumanWaitStateError(f"{local_dir.name} escapes repo_root: {resolved}")
    return resolved


def _safe_local_file_path(root: Path, rel_path: str, *, create_dir: bool) -> Path:
    local_dir = _ensure_safe_local_dir(root, create=create_dir)
    parts = Path(rel_path).parts
    if not parts or parts[0] not in (".cns-local", ".eos-local"):
        raise HumanWaitStateError(f"Invalid local state path: {rel_path}")
    cur = local_dir
    for idx, part in enumerate(parts[1:]):
        cur = cur / part
        is_leaf = idx == len(parts) - 2
        if os.path.islink(str(cur)) or cur.is_symlink():
            raise HumanWaitStateError(f"Refusing symlinked human-wait path: {cur}")
        if not is_leaf:
            if cur.exists():
                if not cur.is_dir():
                    raise HumanWaitStateError(f"Expected directory at {cur}")
                resolved = cur.resolve()
                if not resolved.is_relative_to(root):
                    raise HumanWaitStateError(f"Path escapes repo_root: {resolved}")
            elif create_dir:
                cur.mkdir(parents=True, exist_ok=True)
                if os.name != "nt":
                    try:
                        os.chmod(cur, 0o700)
                    except OSError:
                        pass
            else:
                return cur
    if cur.exists():
        if cur.is_dir():
            raise HumanWaitStateError(f"Expected file, found directory: {cur}")
        resolved = cur.resolve()
        if not resolved.is_relative_to(root):
            raise HumanWaitStateError(f"Human-wait file escapes repo_root: {resolved}")
    return cur


@contextlib.contextmanager
def _human_wait_lock(root: Path) -> Iterator[Path]:
    """Acquire dedicated non-nested ``.eos-local/human_wait.lock`` (mode ``0o600``)."""
    local_dir = _ensure_safe_local_dir(root, create=True)
    lock_path = local_dir / "human_wait.lock"
    if os.path.islink(str(lock_path)) or lock_path.is_symlink():
        raise HumanWaitStateError(f"Refusing symlinked human_wait.lock: {lock_path}")
    inproc = _inproc_lock_for(lock_path)
    with inproc:
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(lock_path), flags, 0o600)
        try:
            if os.name != "nt" and hasattr(os, "fchmod"):
                try:
                    os.fchmod(fd, 0o600)
                except OSError:
                    pass
            if _fcntl is not None:
                _fcntl.flock(fd, _fcntl.LOCK_EX)
            yield lock_path
        finally:
            if _fcntl is not None:
                try:
                    _fcntl.flock(fd, _fcntl.LOCK_UN)
                except OSError:
                    pass
            os.close(fd)


def _default_state() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "records": {},
    }


def _read_state_file(root: Path, *, create_dir: bool) -> tuple[Path, dict[str, Any]]:
    state_path = _safe_local_file_path(root, HUMAN_WAIT_STATE_REL, create_dir=create_dir)
    if (
        not create_dir
        and not state_path.exists()
        and not state_path.is_symlink()
        and state_path.parent.name == ".cns-local"
    ):
        legacy_dir = root / ".eos-local"
        legacy_state = legacy_dir / "human_wait_state.json"
        if legacy_state.exists() or legacy_state.is_symlink():
            if os.path.islink(str(legacy_dir)) or legacy_dir.is_symlink():
                raise HumanWaitStateError(f"Refusing symlinked .eos-local directory: {legacy_dir}")
            if os.path.islink(str(legacy_state)) or legacy_state.is_symlink():
                raise HumanWaitStateError(f"Refusing symlinked human-wait path: {legacy_state}")
            state_path = legacy_state
    if not state_path.exists():
        return state_path, _default_state()
    if os.name != "nt":
        try:
            mode_bits = stat.S_IMODE(state_path.stat().st_mode)
            if mode_bits & 0o077:
                os.chmod(state_path, 0o600)
        except OSError:
            pass
    try:
        raw_text = state_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise HumanWaitStateError(f"Failed to read {state_path}: {exc}") from exc
    if not raw_text.strip():
        return state_path, _default_state()
    try:
        loaded = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise HumanWaitStateError(f"Corrupt JSON in {state_path}: {exc}") from exc
    if not isinstance(loaded, dict):
        raise HumanWaitStateError(
            f"Invalid state format in {state_path}: expected object, got {type(loaded).__name__}"
        )
    records = loaded.get("records")
    if records is None:
        records = {}
    elif not isinstance(records, dict):
        raise HumanWaitStateError(
            f"Invalid 'records' in {state_path}: expected object, got {type(records).__name__}"
        )
    return state_path, {
        "schema_version": int(loaded.get("schema_version") or SCHEMA_VERSION),
        "records": copy.deepcopy(records),
    }


def _write_state_file(state_path: Path, state: dict[str, Any]) -> Path:
    payload = {
        "schema_version": SCHEMA_VERSION,
        "records": state.get("records") or {},
    }
    written = atomic_write_json(
        state_path,
        payload,
        indent=2,
        ensure_ascii=False,
        encoding="utf-8",
        mode=0o600,
    )
    if os.name != "nt":
        try:
            os.chmod(written, 0o600)
        except OSError:
            pass
    return written


def _resolve_repo_id(root: Path) -> str:
    try:
        cfg = cns_config.load_repo_config(repo_root=root)
        repo_id = str(cfg.get("repo_id") or "").strip()
        if repo_id:
            return repo_id
    except Exception:  # noqa: BLE001
        pass
    return root.name or "eos"


def _build_owner_inbox_payload(
    *,
    card_id: str,
    awaiting_kind: str,
    reason: str,
    actor: str,
    started_ts: float,
    started_iso: str,
) -> tuple[dict[str, Any], str]:
    dt_utc = datetime.fromtimestamp(started_ts, tz=timezone.utc)
    inbox_id = f"OI-{dt_utc.strftime('%Y%m%d-%H%M%S')}-001"
    message = f"[{awaiting_kind}] {reason}"
    entry = {
        "id": inbox_id,
        "kind": "human_permission_required",
        "status": "pending",
        "card": card_id,
        "scope": f"card:{card_id}",
        "author": actor,
        "created": started_iso,
        "awaiting": "owner",
        "awaiting_kind": awaiting_kind,
        "message": message,
    }
    lines = [
        f"## {inbox_id} — human_permission_required",
        "- **Status:** pending",
        f"- **Card:** {card_id}",
        f"- **Scope:** card:{card_id}",
        f"- **Author:** {actor}",
        f"- **Created:** {started_iso}",
        "- **Awaiting:** owner",
        f"- **Awaiting Kind:** {awaiting_kind}",
        f"- **Message:** {message}",
        "",
    ]
    return entry, "\n".join(lines)


def _build_webhook_payload(
    root: Path,
    *,
    event: str,
    epic_id: str,
    card_id: str,
    actor: str,
    summary: str,
    timestamp: str,
    metadata: dict[str, Any],
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "event": event,
        "repo_id": _resolve_repo_id(root),
        "epic": epic_id,
        "card": card_id,
        "actor": actor,
        "summary": summary,
        "timestamp": timestamp,
        "metadata": dict(metadata),
    }


def _card_meta_indicates_human_wait(card_meta: Any) -> bool:
    if card_meta is None:
        return False
    meta: dict[str, Any] | None = None
    if isinstance(card_meta, dict):
        meta = card_meta
    elif hasattr(card_meta, "meta") and isinstance(getattr(card_meta, "meta"), dict):
        meta = getattr(card_meta, "meta")
    if meta is None:
        return False

    if bool(meta.get("human_wait_paused")):
        return True
    status = str(meta.get("status") or "").strip().lower()
    awaiting = str(meta.get("awaiting") or "").strip().lower()
    awaiting_kind = str(meta.get("awaiting_kind") or "").strip().lower()
    if status == "waiting_for_human":
        return True
    if status == "blocked" and awaiting in ("owner", "human") and awaiting_kind in VALID_AWAITING_KINDS:
        return True
    return False


# ---------------------------------------------------------------------------
# 3. Human-Wait State Machine & Capability Preflight API
# ---------------------------------------------------------------------------


def request_human_wait(
    repo_root: Path | str,
    epic_id: str,
    card_id: str,
    *,
    awaiting_kind: str,
    reason: str,
    actor: str = "agent",
    reminder_threshold_minutes: float = DEFAULT_REMINDER_THRESHOLD_MINUTES,
    now_ts: float | int | datetime | str | None = None,
) -> dict[str, Any]:
    """Transition a card into ``waiting_for_human`` and persist ``0o600`` state.

    Validates ``awaiting_kind`` through ``evaluate_human_wait_gate("enter_wait", ...)``,
    persists active wait metadata in ``.eos-local/human_wait_state.json``, and
    returns ready-to-dispatch ``OWNER_INBOX.md`` and ``human_permission_required``
    webhook payloads.
    """
    clean_epic_id = _normalize_id(epic_id, "epic_id")
    clean_card_id = _normalize_id(card_id, "card_id")
    clean_kind = str(awaiting_kind or "").strip().lower()
    valid_kind = clean_kind in VALID_AWAITING_KINDS
    is_human = _is_human_actor(actor)
    gate_decision = evaluate_human_wait_gate(
        "enter_wait",
        valid_kind,
        False,
        is_human,
        False,
        False,
    )
    if gate_decision != "allow_enter_human_wait":
        raise HumanWaitValidationError(
            f"Invalid awaiting_kind {awaiting_kind!r}; expected one of {', '.join(VALID_AWAITING_KINDS)}"
        )

    clean_reason = " ".join(str(reason or "").strip().splitlines())
    if not clean_reason:
        raise HumanWaitValidationError("Human-wait reason must not be empty")

    clean_actor = str(actor or "agent").strip() or "agent"
    threshold_min = _coerce_threshold_minutes(reminder_threshold_minutes)
    ts_now = _coerce_now_ts(now_ts)
    root = _resolve_safe_repo_root(repo_root)
    key = _record_key(clean_epic_id, clean_card_id)

    with _human_wait_lock(root):
        state_path, state = _read_state_file(root, create_dir=True)
        records = state["records"]
        existing = records.get(key)
        already_waiting = bool(isinstance(existing, dict) and existing.get("active"))

        if already_waiting and isinstance(existing, dict):
            # Preserve started_at_ts and reminder_sent so repeated requests never
            # drop elapsed paused time or reset the 1-reminder deduplication latch.
            rec = copy.deepcopy(existing)
            rec["awaiting_kind"] = clean_kind
            rec["reason"] = clean_reason
            rec["reminder_threshold_minutes"] = threshold_min
            rec["updated_at"] = _ts_to_iso(ts_now)
            rec["updated_at_ts"] = ts_now
            started_ts = _coerce_nonneg_finite_float(rec.get("started_at_ts"), default=ts_now)
            rec["started_at_ts"] = started_ts
            rec["paused_wall_seconds"] = _coerce_nonneg_finite_float(rec.get("paused_wall_seconds"), default=0.0)
            started_iso = str(rec.get("started_at") or _ts_to_iso(started_ts))
            episode_num = int(rec.get("episode_count") or 1)
            episodes = rec.get("episodes")
            if isinstance(episodes, list) and episodes:
                episodes[-1]["awaiting_kind"] = clean_kind
                episodes[-1]["reason"] = clean_reason
        else:
            prev_paused = 0.0
            prev_episodes: list[dict[str, Any]] = []
            prev_count = 0
            if isinstance(existing, dict):
                prev_paused = _coerce_nonneg_finite_float(existing.get("paused_wall_seconds"), default=0.0)
                if isinstance(existing.get("episodes"), list):
                    prev_episodes = copy.deepcopy(existing["episodes"])
                prev_count = int(existing.get("episode_count") or len(prev_episodes))

            started_ts = ts_now
            started_iso = _ts_to_iso(started_ts)
            episode_num = prev_count + 1
            ep_entry = {
                "episode": episode_num,
                "awaiting_kind": clean_kind,
                "reason": clean_reason,
                "requested_by": clean_actor,
                "started_at": started_iso,
                "started_at_ts": started_ts,
                "resumed_at": None,
                "resumed_at_ts": None,
                "resumed_by": None,
                "paused_seconds": 0.0,
                "reminder_sent": False,
            }
            prev_episodes.append(ep_entry)
            rec = {
                "epic_id": clean_epic_id,
                "card_id": clean_card_id,
                "active": True,
                "status": "waiting_for_human",
                "awaiting": "owner",
                "awaiting_kind": clean_kind,
                "reason": clean_reason,
                "requested_by": clean_actor,
                "started_at": started_iso,
                "started_at_ts": started_ts,
                "resumed_at": None,
                "resumed_at_ts": None,
                "resumed_by": None,
                "resume_note": "",
                "paused_wall_seconds": prev_paused,
                "reminder_threshold_minutes": threshold_min,
                "reminder_sent": False,
                "reminder_sent_at": None,
                "reminder_sent_at_ts": None,
                "reminder_dedup_key": "",
                "episode_count": episode_num,
                "episodes": prev_episodes,
                "updated_at": started_iso,
                "updated_at_ts": started_ts,
            }

        records[key] = rec
        _write_state_file(state_path, state)

    inbox_entry, inbox_block = _build_owner_inbox_payload(
        card_id=clean_card_id,
        awaiting_kind=clean_kind,
        reason=clean_reason,
        actor=clean_actor,
        started_ts=started_ts,
        started_iso=started_iso,
    )
    webhook_payload = _build_webhook_payload(
        root,
        event="human_permission_required",
        epic_id=clean_epic_id,
        card_id=clean_card_id,
        actor=clean_actor,
        summary=f"[{clean_kind}] {clean_card_id}: {clean_reason}",
        timestamp=started_iso,
        metadata={
            "awaiting": "owner",
            "awaiting_kind": clean_kind,
            "reason": clean_reason,
            "human_wait_paused": True,
            "reminder_threshold_minutes": threshold_min,
            "started_at": started_iso,
            "episode": episode_num,
        },
    )

    return {
        "ok": True,
        "gate_decision": gate_decision,
        "epic_id": clean_epic_id,
        "card_id": clean_card_id,
        "status": "waiting_for_human",
        "card_status": "blocked",
        "awaiting": "owner",
        "awaiting_kind": clean_kind,
        "reason": clean_reason,
        "requested_by": clean_actor,
        "human_wait_paused": True,
        "already_waiting": already_waiting,
        "started_at": started_iso,
        "started_at_ts": started_ts,
        "paused_wall_seconds": float(rec["paused_wall_seconds"]),
        "reminder_threshold_minutes": threshold_min,
        "reminder_sent": bool(rec["reminder_sent"]),
        "episode": episode_num,
        "state_path": str(state_path),
        "card_updates": {
            "status": "blocked",
            "awaiting": "owner",
            "awaiting_kind": clean_kind,
            "human_wait_paused": True,
            "human_wait_started_at": started_iso,
            "human_wait_reason": clean_reason,
        },
        "owner_inbox_entry": inbox_entry,
        "owner_inbox_block": inbox_block,
        "webhook_event": "human_permission_required",
        "webhook_payload": webhook_payload,
    }


def resume_human_wait(
    repo_root: Path | str,
    epic_id: str,
    card_id: str,
    *,
    actor: str = "human",
    note: str = "",
    now_ts: float | int | datetime | str | None = None,
    card_meta: Any = None,
    commit: bool = True,
) -> dict[str, Any]:
    """Human-only resume from ``waiting_for_human``, accumulating ``paused_wall_seconds``."""
    clean_epic_id = _normalize_id(epic_id, "epic_id")
    clean_card_id = _normalize_id(card_id, "card_id")
    is_human = _is_human_actor(actor)
    clean_actor = str(actor or "").strip() or "human"
    clean_note = " ".join(str(note or "").strip().splitlines())
    resumed_ts = _coerce_now_ts(now_ts)
    root = _resolve_safe_repo_root(repo_root)
    key = _record_key(clean_epic_id, clean_card_id)
    meta_dict = _extract_meta_dict(card_meta)

    with _human_wait_lock(root):
        state_path, state = _read_state_file(root, create_dir=False)
        records = state["records"]
        rec = records.get(key)
        is_waiting = bool(isinstance(rec, dict) and rec.get("active"))
        already_resumed_rec: dict[str, Any] | None = None
        recovered_from_meta = False
        if not is_waiting and _card_meta_indicates_human_wait(meta_dict):
            assert meta_dict is not None
            raw_started = meta_dict.get("human_wait_started_at")
            meta_started_ts: float | None = None
            if raw_started:
                try:
                    meta_started_ts = _coerce_now_ts(raw_started)
                except HumanWaitValidationError:
                    meta_started_ts = None

            if isinstance(rec, dict) and str(rec.get("status") or "").strip().lower() == "resumed":
                existing_started_ts = _coerce_nonneg_finite_float(rec.get("started_at_ts"), default=-1.0)
                existing_resumed_ts = _coerce_nonneg_finite_float(rec.get("resumed_at_ts"), default=-1.0)
                same_or_older_episode = (
                    meta_started_ts is None
                    or (existing_started_ts >= 0.0 and abs(meta_started_ts - existing_started_ts) <= 1.0)
                    or (existing_resumed_ts >= 0.0 and meta_started_ts <= existing_resumed_ts)
                )
                if same_or_older_episode:
                    already_resumed_rec = dict(rec)

            if already_resumed_rec is None:
                is_waiting = True
                recovered_from_meta = True
                rec_started_ts = meta_started_ts if meta_started_ts is not None else resumed_ts
                rec_kind = str(meta_dict.get("awaiting_kind") or "manual_action").strip().lower()
                if rec_kind not in VALID_AWAITING_KINDS:
                    rec_kind = "manual_action"
                rec_paused = _coerce_nonneg_finite_float(
                    meta_dict.get("paused_wall_seconds"),
                    default=_coerce_nonneg_finite_float(rec.get("paused_wall_seconds") if isinstance(rec, dict) else 0.0),
                )
                prev_eps = list(rec.get("episodes") or []) if isinstance(rec, dict) else []
                ep_num = int((rec.get("episode_count") if isinstance(rec, dict) else None) or len(prev_eps)) + 1
                rec = {
                    "epic_id": clean_epic_id,
                    "card_id": clean_card_id,
                    "active": True,
                    "status": "waiting_for_human",
                    "awaiting": "owner",
                    "awaiting_kind": rec_kind,
                    "reason": str(meta_dict.get("human_wait_reason") or "Recovered wait episode"),
                    "requested_by": "agent",
                    "started_at": _ts_to_iso(rec_started_ts),
                    "started_at_ts": rec_started_ts,
                    "resumed_at": None,
                    "resumed_at_ts": None,
                    "resumed_by": None,
                    "resume_note": "",
                    "paused_wall_seconds": rec_paused,
                    "reminder_threshold_minutes": DEFAULT_REMINDER_THRESHOLD_MINUTES,
                    "reminder_sent": False,
                    "reminder_sent_at": None,
                    "reminder_sent_at_ts": None,
                    "reminder_dedup_key": "",
                    "episode_count": ep_num,
                    "episodes": [
                        *prev_eps,
                        {
                            "episode": ep_num,
                            "awaiting_kind": rec_kind,
                            "reason": str(meta_dict.get("human_wait_reason") or "Recovered wait episode"),
                            "requested_by": "agent",
                            "started_at": _ts_to_iso(rec_started_ts),
                            "started_at_ts": rec_started_ts,
                            "resumed_at": None,
                            "resumed_at_ts": None,
                            "resumed_by": None,
                            "paused_seconds": 0.0,
                            "reminder_sent": False,
                        },
                    ],
                }

        if already_resumed_rec is not None:
            if not is_human:
                raise HumanWaitPermissionError(
                    f"Only a human owner may resume human-wait card {clean_card_id} (got actor={actor!r})"
                )
            total_paused = _coerce_nonneg_finite_float(already_resumed_rec.get("paused_wall_seconds"), default=0.0)
            resumed_iso = str(already_resumed_rec.get("resumed_at") or _ts_to_iso(resumed_ts))
            rec_resumed_ts = _coerce_nonneg_finite_float(
                already_resumed_rec.get("resumed_at_ts"), default=resumed_ts
            )
            episode_paused = 0.0
            eps = already_resumed_rec.get("episodes")
            if isinstance(eps, list) and eps and isinstance(eps[-1], dict):
                episode_paused = _coerce_nonneg_finite_float(eps[-1].get("paused_seconds"), default=0.0)
            gate_decision = "allow_human_resume"
            rec = already_resumed_rec
        else:
            gate_decision = evaluate_human_wait_gate(
                "resume_wait",
                True,
                is_waiting,
                is_human,
                bool(rec.get("reminder_sent")) if isinstance(rec, dict) else False,
                False,
            )
            if gate_decision != "allow_human_resume":
                if not is_human:
                    raise HumanWaitPermissionError(
                        f"Only a human owner may resume human-wait card {clean_card_id} (got actor={actor!r})"
                    )
                raise HumanWaitStateError(
                    f"Card {clean_epic_id}/{clean_card_id} does not have an active human-wait state"
                )

            assert isinstance(rec, dict)
            rec = copy.deepcopy(rec)
            started_ts = _coerce_nonneg_finite_float(rec.get("started_at_ts"), default=resumed_ts)
            episode_paused = round(max(0.0, resumed_ts - started_ts), 3)
            prev_paused = _coerce_nonneg_finite_float(rec.get("paused_wall_seconds"), default=0.0)
            total_paused = round(prev_paused + episode_paused, 3)
            resumed_iso = _ts_to_iso(resumed_ts)
            rec_resumed_ts = resumed_ts

            rec["active"] = False
            rec["status"] = "resumed"
            rec["awaiting"] = None
            rec["resumed_at"] = resumed_iso
            rec["resumed_at_ts"] = rec_resumed_ts
            rec["resumed_by"] = clean_actor
            rec["resume_note"] = clean_note
            rec["paused_wall_seconds"] = total_paused
            rec["updated_at"] = resumed_iso
            rec["updated_at_ts"] = rec_resumed_ts
            if recovered_from_meta:
                rec["recovered_from_card_meta"] = True

            episodes = rec.get("episodes")
            if isinstance(episodes, list) and episodes:
                episodes[-1]["resumed_at"] = resumed_iso
                episodes[-1]["resumed_at_ts"] = rec_resumed_ts
                episodes[-1]["resumed_by"] = clean_actor
                episodes[-1]["paused_seconds"] = episode_paused

            if commit:
                records[key] = rec
                _write_state_file(state_path, state)

    webhook_payload = _build_webhook_payload(
        root,
        event="resumed",
        epic_id=clean_epic_id,
        card_id=clean_card_id,
        actor=clean_actor,
        summary=f"Human resumed {clean_card_id} after {episode_paused / 60.0:.1f}m wait",
        timestamp=resumed_iso,
        metadata={
            "awaiting_kind": rec.get("awaiting_kind"),
            "episode_paused_seconds": episode_paused,
            "paused_wall_seconds": total_paused,
            "resume_note": clean_note,
            "resumed_at": resumed_iso,
        },
    )

    return {
        "ok": True,
        "gate_decision": gate_decision,
        "epic_id": clean_epic_id,
        "card_id": clean_card_id,
        "status": "resumed",
        "card_status": "todo",
        "awaiting_kind": rec.get("awaiting_kind"),
        "human_wait_paused": False,
        "already_resumed": already_resumed_rec is not None,
        "episode_count": int(rec.get("episode_count") or len(rec.get("episodes") or []) or 0),
        "resumed_at": resumed_iso,
        "resumed_at_ts": rec_resumed_ts,
        "resumed_by": str(rec.get("resumed_by") or clean_actor),
        "resume_note": str(rec.get("resume_note") if already_resumed_rec is not None else clean_note),
        "episode_paused_seconds": episode_paused,
        "paused_wall_seconds": total_paused,
        "paused_wall_minutes": total_paused / 60.0,
        "state_path": str(state_path),
        "card_updates": {
            "status": "todo",
            "awaiting": None,
            "awaiting_kind": None,
            "human_wait_paused": False,
            "human_wait_resumed_at": resumed_iso,
            "paused_wall_seconds": total_paused,
        },
        "webhook_event": "resumed",
        "webhook_payload": webhook_payload,
    }


def get_human_wait_record(
    repo_root: Path | str,
    epic_id: str,
    card_id: str,
) -> dict[str, Any] | None:
    """Return a copy of the stored human-wait record for ``(epic_id, card_id)`` if present."""
    clean_epic_id = _normalize_id(epic_id, "epic_id")
    clean_card_id = _normalize_id(card_id, "card_id")
    root = _resolve_safe_repo_root(repo_root)
    _, state = _read_state_file(root, create_dir=False)
    rec = state["records"].get(_record_key(clean_epic_id, clean_card_id))
    return copy.deepcopy(rec) if isinstance(rec, dict) else None


def is_human_wait_exempt_from_reclaim(
    repo_root: Path | str,
    epic_id: str,
    card_id: str,
    *,
    card_meta: Any = None,
) -> bool:
    """Return ``True`` when a card is waiting on a human and MUST NOT be stale-reclaimed."""
    clean_epic_id = _normalize_id(epic_id, "epic_id")
    clean_card_id = _normalize_id(card_id, "card_id")
    root = _resolve_safe_repo_root(repo_root)
    _, state = _read_state_file(root, create_dir=False)
    rec = state["records"].get(_record_key(clean_epic_id, clean_card_id))
    state_waiting = bool(isinstance(rec, dict) and rec.get("active"))
    meta_waiting = _card_meta_indicates_human_wait(card_meta)
    card_is_waiting = state_waiting or meta_waiting
    decision = evaluate_human_wait_gate(
        "reclaim_check",
        True,
        card_is_waiting,
        False,
        False,
        False,
    )
    return decision == "exempt_from_stale_reclaim"


def compute_effective_wall_minutes(
    repo_root: Path | str,
    epic_id: str,
    card_id: str,
    *,
    total_elapsed_seconds: float | int,
    now_ts: float | int | datetime | str | None = None,
    card_meta: Any = None,
) -> float:
    """Compute effective agent wall minutes excluding completed + active human-wait intervals."""
    clean_epic_id = _normalize_id(epic_id, "epic_id")
    clean_card_id = _normalize_id(card_id, "card_id")
    total_sec = _coerce_elapsed_seconds(total_elapsed_seconds)
    root = _resolve_safe_repo_root(repo_root)
    _, state = _read_state_file(root, create_dir=False)
    rec = state["records"].get(_record_key(clean_epic_id, clean_card_id))
    meta_dict = _extract_meta_dict(card_meta)

    if not isinstance(rec, dict):
        if _card_meta_indicates_human_wait(meta_dict) and meta_dict is not None:
            evaluate_human_wait_gate("wall_budget_check", True, True, False, False, False)
            completed_paused = _coerce_nonneg_finite_float(meta_dict.get("paused_wall_seconds"), default=0.0)
            cur_ts = _coerce_now_ts(now_ts)
            raw_started = meta_dict.get("human_wait_started_at")
            try:
                started_ts = _coerce_now_ts(raw_started) if raw_started else cur_ts
            except HumanWaitValidationError:
                started_ts = cur_ts
            active_paused = max(0.0, cur_ts - started_ts)
            return max(0.0, total_sec - (completed_paused + active_paused)) / 60.0
        completed_from_meta = _coerce_nonneg_finite_float(
            meta_dict.get("paused_wall_seconds") if meta_dict is not None else 0.0,
            default=0.0,
        )
        evaluate_human_wait_gate("wall_budget_check", True, False, False, False, False)
        return max(0.0, total_sec - completed_from_meta) / 60.0

    completed_paused = _coerce_nonneg_finite_float(rec.get("paused_wall_seconds"), default=0.0)
    active = bool(rec.get("active"))
    decision = evaluate_human_wait_gate("wall_budget_check", True, active, False, False, False)
    active_paused = 0.0
    if decision == "pause_wall_clock":
        cur_ts = _coerce_now_ts(now_ts)
        started_ts = _coerce_nonneg_finite_float(rec.get("started_at_ts"), default=cur_ts)
        active_paused = max(0.0, cur_ts - started_ts)

    effective_seconds = max(0.0, total_sec - (completed_paused + active_paused))
    return effective_seconds / 60.0


def evaluate_human_wait_reminder(
    repo_root: Path | str,
    epic_id: str,
    card_id: str,
    *,
    now_ts: float | int | datetime | str | None = None,
    record_sent: bool = True,
) -> dict[str, Any]:
    """Evaluate (and optionally latch) at most ONE ``$0`` reminder per wait episode."""
    clean_epic_id = _normalize_id(epic_id, "epic_id")
    clean_card_id = _normalize_id(card_id, "card_id")
    cur_ts = _coerce_now_ts(now_ts)
    root = _resolve_safe_repo_root(repo_root)
    key = _record_key(clean_epic_id, clean_card_id)

    def _evaluate_unlocked(
        state_path: Path,
        state: dict[str, Any],
        *,
        allow_write: bool,
    ) -> dict[str, Any]:
        records = state["records"]
        rec = records.get(key)
        if not isinstance(rec, dict) or not rec.get("active"):
            decision = evaluate_human_wait_gate(
                "send_reminder", True, False, False, False, False
            )
            return {
                "ok": True,
                "should_remind": False,
                "gate_decision": decision,
                "reason": "no_active_human_wait",
                "epic_id": clean_epic_id,
                "card_id": clean_card_id,
                "reminder_sent": bool(rec.get("reminder_sent")) if isinstance(rec, dict) else False,
                "recorded": False,
                "elapsed_minutes": 0.0,
                "threshold_minutes": (
                    _coerce_threshold_minutes(rec.get("reminder_threshold_minutes"))
                    if isinstance(rec, dict)
                    else DEFAULT_REMINDER_THRESHOLD_MINUTES
                ),
                "zero_cost": True,
                "dedup_key": "",
            }

        started_ts = _coerce_nonneg_finite_float(rec.get("started_at_ts"), default=cur_ts)
        elapsed_seconds = max(0.0, cur_ts - started_ts)
        elapsed_minutes = elapsed_seconds / 60.0
        threshold_minutes = _coerce_threshold_minutes(rec.get("reminder_threshold_minutes"))
        threshold_elapsed = elapsed_seconds >= (threshold_minutes * 60.0)
        already_sent = bool(rec.get("reminder_sent"))

        decision = evaluate_human_wait_gate(
            "send_reminder",
            True,
            True,
            False,
            already_sent,
            threshold_elapsed,
        )
        episode = int(rec.get("episode_count") or 1)
        dedup_key = f"human_wait_reminder:{clean_epic_id}:{clean_card_id}:ep{episode}"

        if decision == "send_single_reminder":
            recorded = False
            if allow_write and record_sent:
                rec["reminder_sent"] = True
                rec["reminder_sent_at"] = _ts_to_iso(cur_ts)
                rec["reminder_sent_at_ts"] = cur_ts
                rec["reminder_dedup_key"] = dedup_key
                rec["updated_at"] = _ts_to_iso(cur_ts)
                rec["updated_at_ts"] = cur_ts
                episodes = rec.get("episodes")
                if isinstance(episodes, list) and episodes:
                    episodes[-1]["reminder_sent"] = True
                records[key] = rec
                _write_state_file(state_path, state)
                recorded = True
            return {
                "ok": True,
                "should_remind": True,
                "gate_decision": decision,
                "reason": "threshold_elapsed",
                "epic_id": clean_epic_id,
                "card_id": clean_card_id,
                "awaiting_kind": rec.get("awaiting_kind"),
                "wait_reason": rec.get("reason"),
                "reminder_sent": bool(rec.get("reminder_sent")),
                "recorded": recorded,
                "elapsed_minutes": elapsed_minutes,
                "threshold_minutes": threshold_minutes,
                "zero_cost": True,
                "dedup_key": dedup_key,
                "message": (
                    f"[EOS Reminder] Card {clean_card_id} ({clean_epic_id}) has been waiting "
                    f"{elapsed_minutes:.1f}m for human {rec.get('awaiting_kind')}: {rec.get('reason')}"
                ),
            }

        skip_reason = "reminder_already_sent" if already_sent else "threshold_not_elapsed"
        return {
            "ok": True,
            "should_remind": False,
            "gate_decision": decision,
            "reason": skip_reason,
            "epic_id": clean_epic_id,
            "card_id": clean_card_id,
            "awaiting_kind": rec.get("awaiting_kind"),
            "wait_reason": rec.get("reason"),
            "reminder_sent": already_sent,
            "recorded": False,
            "elapsed_minutes": elapsed_minutes,
            "threshold_minutes": threshold_minutes,
            "zero_cost": True,
            "dedup_key": str(rec.get("reminder_dedup_key") or ""),
        }

    if not record_sent:
        state_path, state = _read_state_file(root, create_dir=False)
        return _evaluate_unlocked(state_path, state, allow_write=False)

    local_dir = _ensure_safe_local_dir(root, create=False)
    if not (local_dir / "human_wait_state.json").exists():
        state_path, state = _read_state_file(root, create_dir=False)
        return _evaluate_unlocked(state_path, state, allow_write=False)

    with _human_wait_lock(root):
        state_path, state = _read_state_file(root, create_dir=False)
        return _evaluate_unlocked(state_path, state, allow_write=True)


def check_card_capability_preflight(
    card_meta: Any,
    *,
    env_kind: str = "local_ide",
) -> dict[str, Any]:
    """Preflight card ``requires_capabilities`` against execution environment ``env_kind``."""
    norm_env = str(env_kind or "local_ide").strip().lower()
    if norm_env not in VALID_EXECUTION_ENVS:
        raise HumanWaitValidationError(
            f"Invalid env_kind {env_kind!r}; expected one of {', '.join(VALID_EXECUTION_ENVS)}"
        )

    raw_caps: Any = None
    if card_meta is None:
        raw_caps = None
    elif isinstance(card_meta, dict):
        raw_caps = card_meta.get("requires_capabilities")
    elif hasattr(card_meta, "meta") and isinstance(getattr(card_meta, "meta"), dict):
        raw_caps = getattr(card_meta, "meta").get("requires_capabilities")
    else:
        raise HumanWaitValidationError(
            f"card_meta must be a mapping or Card-like object, got {type(card_meta).__name__}"
        )

    if raw_caps is None:
        cap_items: list[str] = []
    elif isinstance(raw_caps, str):
        cap_items = [raw_caps]
    elif isinstance(raw_caps, (list, tuple, set)):
        cap_items = [str(item) for item in raw_caps]
    else:
        raise HumanWaitValidationError(
            f"requires_capabilities must be a list of strings, got {type(raw_caps).__name__}"
        )

    required_capabilities: list[str] = []
    seen: set[str] = set()
    for item in cap_items:
        norm_cap = str(item or "").strip().lower()
        if not norm_cap or norm_cap in seen:
            continue
        seen.add(norm_cap)
        required_capabilities.append(norm_cap)

    canonical_seen = {_DESKTOP_CAPABILITY_ALIASES.get(c, c) for c in seen}
    needs_desktop_browser = "desktop_browser" in canonical_seen
    needs_local_keychain = "local_keychain" in canonical_seen
    needs_interactive_login = "interactive_login" in canonical_seen
    needs_gui_window = "gui_window" in canonical_seen

    gate_decision = evaluate_capability_preflight_gate(
        norm_env,
        needs_desktop_browser,
        needs_local_keychain,
        needs_interactive_login,
        needs_gui_window,
    )
    allowed = gate_decision == "allow_preflight"
    desktop_reqs = [
        c for c in required_capabilities if c in DESKTOP_ONLY_CAPABILITIES or c in _DESKTOP_CAPABILITY_ALIASES
    ]
    missing_caps = desktop_reqs if not allowed else []

    if allowed:
        recommended_kind: str | None = None
        reason = ""
    else:
        if needs_interactive_login or needs_desktop_browser:
            recommended_kind = "login"
        elif needs_local_keychain:
            recommended_kind = "permission"
        else:
            recommended_kind = "manual_action"
        reason = (
            f"Execution environment {norm_env!r} cannot satisfy desktop-only "
            f"capabilities: {', '.join(missing_caps)}"
        )

    return {
        "ok": allowed,
        "allowed": allowed,
        "gate_decision": gate_decision,
        "env_kind": norm_env,
        "required_capabilities": required_capabilities,
        "desktop_capabilities_required": desktop_reqs,
        "missing_capabilities": missing_caps,
        "recommended_awaiting_kind": recommended_kind,
        "reason": reason,
    }


def list_active_human_waits(repo_root: Path | str) -> list[dict[str, Any]]:
    """Return all currently active ``waiting_for_human`` records sorted deterministically."""
    root = _resolve_safe_repo_root(repo_root)
    _, state = _read_state_file(root, create_dir=False)
    active_items: list[dict[str, Any]] = []
    for rec in state["records"].values():
        if isinstance(rec, dict) and rec.get("active"):
            active_items.append(copy.deepcopy(rec))
    active_items.sort(
        key=lambda item: (
            _coerce_nonneg_finite_float(item.get("started_at_ts"), default=0.0),
            str(item.get("epic_id") or ""),
            str(item.get("card_id") or ""),
        )
    )
    return active_items


def evaluate_all_human_wait_reminders(
    repo_root: Path | str,
    *,
    now_ts: float | int | datetime | str | None = None,
    record_sent: bool = True,
) -> list[dict[str, Any]]:
    """Evaluate reminders across all active human-wait cards deterministically."""
    root = _resolve_safe_repo_root(repo_root)
    cur_ts = _coerce_now_ts(now_ts)
    active = list_active_human_waits(root)
    results: list[dict[str, Any]] = []
    for item in active:
        ep = str(item.get("epic_id") or "").strip()
        cid = str(item.get("card_id") or "").strip()
        if not ep or not cid:
            continue
        results.append(
            evaluate_human_wait_reminder(
                root,
                ep,
                cid,
                now_ts=cur_ts,
                record_sent=record_sent,
            )
        )
    return results


__all__ = [
    "CAPABILITY_PREFLIGHT_GATE_DECISIONS",
    "CapabilityPreflightError",
    "DEFAULT_REMINDER_THRESHOLD_MINUTES",
    "DESKTOP_ONLY_CAPABILITIES",
    "HUMAN_WAIT_GATE_DECISIONS",
    "HUMAN_WAIT_LOCK_REL",
    "HUMAN_WAIT_STATE_REL",
    "HumanWaitError",
    "HumanWaitPermissionError",
    "HumanWaitStateError",
    "HumanWaitValidationError",
    "ORDERED_DESKTOP_CAPABILITIES",
    "SCHEMA_VERSION",
    "VALID_AWAITING_KINDS",
    "VALID_EXECUTION_ENVS",
    "VALID_HUMAN_WAIT_GATE_ACTIONS",
    "check_card_capability_preflight",
    "compute_effective_wall_minutes",
    "detect_execution_env",
    "evaluate_all_human_wait_reminders",
    "evaluate_capability_preflight_gate",
    "evaluate_human_wait_gate",
    "evaluate_human_wait_reminder",
    "get_human_wait_record",
    "is_human_wait_exempt_from_reclaim",
    "list_active_human_waits",
    "request_human_wait",
    "resume_human_wait",
]
