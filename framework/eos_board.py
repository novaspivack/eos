"""Cross-session presence registry, atomic reservations, and threaded message board.

Phase 1 (Local, zero dependencies):
- Stores ephemeral presence, append-only messages, per-agent read cursors, and
  TTL-backed atomic reservations inside gitignored ``.eos-board/`` at the primary
  checkout root (resolved via ``git rev-parse --git-common-dir`` so every linked
  ``git worktree`` and IDE shares one live board with zero Git commit noise).
- Serialized via advisory POSIX ``flock`` and crash-safe atomic writes (``_atomic.py``).
- Auto-quiet when running solo: ``active_peer_summary()`` sets ``should_surface = False``
  when fewer than two distinct sessions are active and no unread direct messages exist.

Phase 2 (Cross-device / multi-user sync):
- Zero-infra Git-ref sync (``sync_git_ref()``) merges presence (last-write-wins by
  ``last_seen``), messages (set-union deduplicated by ``id``), and reservations
  (surfacing offline duplicate reservation conflicts cleanly) onto an isolated
  orphan ref (default ``refs/eos/board``) using Git plumbing—never modifying ``main``
  or any working tree.
- Pluggable ``BoardTransport`` interface (``board.transport`` in ``eos_repo_config.yaml``)
  for optional real-time adapters (e.g., Redis, NATS, or HTTP relay) without adding
  dependencies to core EOS.
"""

from __future__ import annotations

import contextlib
import fnmatch
import getpass
import hashlib
import importlib
import json
import os
import re
import secrets
import socket
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

import yaml

try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - Windows fallback
    _fcntl = None

from _atomic import atomic_write_json, atomic_write_text

BOARD_DIR_NAME = ".eos-board"
DEFAULT_PRESENCE_TTL_SECONDS = 1800
DEFAULT_RESERVATION_TTL_SECONDS = 1800
DEFAULT_GIT_BOARD_REF = "refs/eos/board"
MAX_BOARD_MESSAGES = 500
VALID_MESSAGE_KINDS = (
    "note",
    "handoff",
    "warning",
    "request",
    "question",
    "answer",
    "proposal",
    "debug",
    "reservation",
)
VALID_PRESENCE_ROLES = ("coordinator", "worker", "standalone", "program-lead")

_GLOB_CHARS = frozenset("*?[")
_SCAN_SKIP_DIRS = frozenset({
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".lake",
    ".eos-site",
    ".eos-chat",
    ".eos-board",
    "_build",
    "build",
    "dist",
})
_EPIC_DIR_NUM_RE = re.compile(r"^EPIC_(\d+)(?:_|$)", re.IGNORECASE)
_ARCHIVE_ID_RE = re.compile(r"^board-(\d{3,6})$")
DEFAULT_COMPLETED_MAX_AGE_SECONDS = 86400


class ReservationConflictError(ValueError):
    """Raised when a path or resource reservation collides with an active holder or card."""


class BoardPausedError(ValueError):
    """Raised when an owner emergency pause is active and new work/reservations are blocked."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _utc_iso(dt: datetime | None = None) -> str:
    return (dt or _utc_now()).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _parse_iso(raw: str | None) -> datetime | None:
    if not raw or not isinstance(raw, str):
        return None
    s = raw.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Path normalization & overlap helpers (shared with epic.py)
# ---------------------------------------------------------------------------


def normalize_owned_path(raw: str) -> str:
    """Normalize a repo-relative file/directory/glob pattern for overlap checks."""
    s = str(raw or "").strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    s = re.sub(r"/+", "/", s)
    if s not in ("", "/", "."):
        s = s.rstrip("/")
    return s


def normalize_owned_paths(paths: list[str] | None) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for raw in paths or []:
        norm = normalize_owned_path(raw)
        if norm and norm not in seen:
            seen.add(norm)
            out.append(norm)
    return out


def _has_glob(pattern: str) -> bool:
    return any(ch in pattern for ch in _GLOB_CHARS)


def _static_prefix(pattern: str) -> str:
    parts: list[str] = []
    for part in pattern.split("/"):
        if _has_glob(part):
            break
        parts.append(part)
    return "/".join(parts)


def paths_overlap(a: str, b: str) -> bool:
    """Return True if two repo-relative paths, directories, or globs may match the same file."""
    pa, pb = normalize_owned_path(a), normalize_owned_path(b)
    if not pa or not pb:
        return False
    if pa == pb or pa in (".", "*", "**") or pb in (".", "*", "**"):
        return True
    a_tree = pa[:-3] if pa.endswith("/**") else (pa if not _has_glob(pa) else None)
    b_tree = pb[:-3] if pb.endswith("/**") else (pb if not _has_glob(pb) else None)
    if a_tree and (pb == a_tree or pb.startswith(a_tree + "/")):
        return True
    if b_tree and (pa == b_tree or pa.startswith(b_tree + "/")):
        return True
    if fnmatch.fnmatchcase(pb, pa) or fnmatch.fnmatchcase(pa, pb):
        return True
    if _has_glob(pa) and _has_glob(pb):
        sa, sb = _static_prefix(pa), _static_prefix(pb)
        if sa == sb:
            a_dir, _, a_base = pa.rpartition("/")
            b_dir, _, b_base = pb.rpartition("/")
            if a_dir == b_dir and (
                "**" in pa
                or "**" in pb
                or fnmatch.fnmatchcase(b_base, a_base)
                or fnmatch.fnmatchcase(a_base, b_base)
                or (a_base.startswith("*") and b_base.endswith("*"))
                or (b_base.startswith("*") and a_base.endswith("*"))
            ):
                return True
        if "**" in pa and (not sa or sb == sa or sb.startswith(sa + "/")):
            return True
        if "**" in pb and (not sb or sa == sb or sa.startswith(sb + "/")):
            return True
    return False


def find_path_overlaps(paths_a: list[str], paths_b: list[str]) -> list[tuple[str, str]]:
    hits: list[tuple[str, str]] = []
    for a in paths_a:
        for b in paths_b:
            if paths_overlap(a, b):
                hits.append((a, b))
    return hits


def resolve_primary_repo_root(start: Path | str) -> Path:
    """Resolve the primary Git checkout root (collapsing linked worktrees via ``--git-common-dir``)."""
    base = Path(start).expanduser().resolve()
    if base.is_file():
        base = base.parent
    try:
        proc = subprocess.run(
            ["git", "-C", str(base), "rev-parse", "--git-common-dir", "--show-toplevel"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return base
    if proc.returncode != 0:
        return base
    lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
    if len(lines) < 2:
        return base
    common_raw, top_raw = lines[0], lines[1]
    common_dir = Path(common_raw)
    if not common_dir.is_absolute():
        common_dir = (base / common_dir).resolve()
    else:
        common_dir = common_dir.resolve()
    if common_dir.name == ".git":
        return common_dir.parent.resolve()
    return Path(top_raw).resolve()


def board_dir(repo_root: Path | str) -> Path:
    return resolve_primary_repo_root(repo_root) / BOARD_DIR_NAME


def _presence_path(bdir: Path) -> Path:
    return bdir / "presence.json"


def _messages_path(bdir: Path) -> Path:
    return bdir / "messages.jsonl"


def _cursors_path(bdir: Path) -> Path:
    return bdir / "cursors.json"


def _reservations_path(bdir: Path) -> Path:
    return bdir / "reservations.json"


def _control_path(bdir: Path) -> Path:
    return bdir / "control.json"


def _archive_dir(bdir: Path) -> Path:
    return bdir / "archive"


def _archive_index_path(bdir: Path) -> Path:
    return _archive_dir(bdir) / "index.json"


@contextlib.contextmanager
def board_lock(repo_root: Path | str) -> Iterator[Path]:
    """Acquire advisory POSIX ``flock`` on ``.eos-board/.board.lock``."""
    bdir = board_dir(repo_root)
    bdir.mkdir(parents=True, exist_ok=True)
    lock_file = bdir / ".board.lock"
    with lock_file.open("a+", encoding="utf-8") as fh:
        if _fcntl is not None:
            _fcntl.flock(fh.fileno(), _fcntl.LOCK_EX)
        try:
            yield bdir
        finally:
            if _fcntl is not None:
                _fcntl.flock(fh.fileno(), _fcntl.LOCK_UN)


def _current_user(repo_root: Path) -> str:
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), "config", "user.name"],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except OSError:
        pass
    try:
        return getpass.getuser()
    except Exception:  # noqa: BLE001
        return os.environ.get("USER") or "unknown"


def _current_host() -> str:
    try:
        return socket.gethostname().split(".", 1)[0] or "localhost"
    except Exception:  # noqa: BLE001
        return "localhost"


def _session_key(agent: str, host: str, session_id: str | None) -> str:
    clean_agent = str(agent or "").strip()
    clean_host = str(host or "").strip() or "localhost"
    clean_sid = str(session_id or "").strip()
    return f"{clean_agent}@{clean_host}" + (f":{clean_sid[:12]}" if clean_sid else "")


def _normalize_role(role: str | None) -> str | None:
    if role is None:
        return None
    norm = str(role).strip().lower()
    if not norm:
        return None
    if norm not in VALID_PRESENCE_ROLES:
        raise ValueError(f"--role must be one of {', '.join(VALID_PRESENCE_ROLES)}")
    return norm


def _load_presence_unlocked(bdir: Path) -> dict[str, dict[str, Any]]:
    path = _presence_path(bdir)
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    sessions = data.get("sessions") if isinstance(data, dict) else None
    if not isinstance(sessions, dict):
        return {}
    return {str(k): v for k, v in sessions.items() if isinstance(v, dict)}


def _save_presence_unlocked(bdir: Path, sessions: dict[str, dict[str, Any]]) -> None:
    atomic_write_json(
        _presence_path(bdir),
        {"schema_version": 1, "updated_at": _utc_iso(), "sessions": sessions},
        indent=2,
        ensure_ascii=False,
    )


def _load_messages_unlocked(bdir: Path) -> list[dict[str, Any]]:
    path = _messages_path(bdir)
    if not path.is_file():
        return []
    out: list[dict[str, Any]] = []
    try:
        raw_lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    for line in raw_lines:
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and obj.get("id"):
            out.append(obj)
    return out


def _default_control_state() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "paused": False,
        "reason": "",
        "paused_by": "",
        "paused_at": None,
        "resumed_by": "",
        "resumed_at": None,
        "resume_message": "",
        "updated_at": None,
    }


def _load_control_unlocked(bdir: Path) -> dict[str, Any]:
    base = _default_control_state()
    path = _control_path(bdir)
    if not path.is_file():
        return base
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return base
    if not isinstance(data, dict):
        return base
    out = dict(base)
    out.update({k: data[k] for k in base if k in data})
    out["paused"] = bool(out.get("paused"))
    return out


def _save_control_unlocked(bdir: Path, control: dict[str, Any]) -> None:
    payload = _default_control_state()
    payload.update({k: control[k] for k in payload if k in control})
    payload["paused"] = bool(payload.get("paused"))
    atomic_write_json(_control_path(bdir), payload, indent=2, ensure_ascii=False)


def _load_archive_index_unlocked(bdir: Path) -> list[dict[str, Any]]:
    path = _archive_index_path(bdir)
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    raw = data.get("archives") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        return []
    return [dict(item) for item in raw if isinstance(item, dict) and item.get("id")]


def _save_archive_index_unlocked(bdir: Path, archives: list[dict[str, Any]]) -> None:
    adir = _archive_dir(bdir)
    adir.mkdir(parents=True, exist_ok=True)
    atomic_write_json(
        _archive_index_path(bdir),
        {"schema_version": 1, "updated_at": _utc_iso(), "archives": archives},
        indent=2,
        ensure_ascii=False,
    )


def _safe_archive_bucket(raw: str | None) -> str:
    clean = re.sub(r"[^A-Za-z0-9._-]+", "_", str(raw or "").strip()).strip("._-")
    return clean[:64] if clean else "general"


def _infer_archive_bucket(chunk: list[dict[str, Any]], explicit_epic: str | None = None) -> str:
    if explicit_epic and str(explicit_epic).strip():
        return _safe_archive_bucket(explicit_epic)
    epics = [str(m.get("epic") or "").strip() for m in chunk if m.get("epic")]
    if epics:
        # Use the most common epic name (strip directory prefixes like specs/EPIC_001_LAB)
        counts: dict[str, int] = {}
        for ep in epics:
            name = Path(ep).name if "/" in ep else ep
            counts[name] = counts.get(name, 0) + 1
        top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        return _safe_archive_bucket(top)
    return "general"


def _write_archive_chunk_unlocked(
    bdir: Path,
    chunk: list[dict[str, Any]],
    *,
    reason: str = "Auto-rollover",
    archived_by: str = "system",
    epic: str | None = None,
) -> dict[str, Any]:
    """Persist ``chunk`` into ``.eos-board/archive/<epic_or_session>/board-NNN.jsonl`` and update top-level ``index.json``."""
    adir = _archive_dir(bdir)
    adir.mkdir(parents=True, exist_ok=True)
    index = _load_archive_index_unlocked(bdir)
    max_num = 0
    for rec in index:
        m = _ARCHIVE_ID_RE.match(str(rec.get("id") or ""))
        if m:
            max_num = max(max_num, int(m.group(1)))
    for p in adir.rglob("board-*.jsonl"):
        m = _ARCHIVE_ID_RE.match(p.stem)
        if m:
            max_num = max(max_num, int(m.group(1)))
    next_id = f"board-{max_num + 1:03d}"
    bucket = _infer_archive_bucket(chunk, explicit_epic=epic)
    bucket_dir = adir / bucket
    bucket_dir.mkdir(parents=True, exist_ok=True)
    fname = f"{next_id}.jsonl"
    rel_file = f"archive/{bucket}/{fname}"
    body = "".join(json.dumps(m, ensure_ascii=False, separators=(",", ":")) + "\n" for m in chunk)
    atomic_write_text(bucket_dir / fname, body, encoding="utf-8")
    agents = sorted({str(m.get("from_agent") or "").strip() for m in chunk if m.get("from_agent")})
    epics = sorted({Path(str(m.get("epic"))).name for m in chunk if m.get("epic")})
    preview = str(chunk[-1].get("message") or "")[:140] if chunk else ""
    meta: dict[str, Any] = {
        "id": next_id,
        "epic": bucket,
        "epics": epics[:8],
        "file": rel_file,
        "created_at": _utc_iso(),
        "archived_by": str(archived_by or "system").strip() or "system",
        "reason": str(reason or "Archived board session").strip(),
        "count": len(chunk),
        "first_ts": str(chunk[0].get("ts") or "") if chunk else "",
        "last_ts": str(chunk[-1].get("ts") or "") if chunk else "",
        "agents": agents[:12],
        "preview": preview,
    }
    index.append(meta)
    _save_archive_index_unlocked(bdir, index)
    return meta


def _save_messages_unlocked(bdir: Path, messages: list[dict[str, Any]]) -> None:
    if len(messages) > MAX_BOARD_MESSAGES:
        overflow = messages[:-MAX_BOARD_MESSAGES]
        if overflow:
            _write_archive_chunk_unlocked(
                bdir,
                overflow,
                reason=f"Auto-rollover (>{MAX_BOARD_MESSAGES} active messages)",
                archived_by="auto-rollover",
            )
        trimmed = messages[-MAX_BOARD_MESSAGES:]
    else:
        trimmed = messages
    body = "".join(json.dumps(m, ensure_ascii=False, separators=(",", ":")) + "\n" for m in trimmed)
    atomic_write_text(_messages_path(bdir), body, encoding="utf-8")


def _load_cursors_unlocked(bdir: Path) -> dict[str, dict[str, str]]:
    path = _cursors_path(bdir)
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return {str(k): v for k, v in data.items() if isinstance(v, dict)} if isinstance(data, dict) else {}


def _save_cursors_unlocked(bdir: Path, cursors: dict[str, dict[str, str]]) -> None:
    atomic_write_json(_cursors_path(bdir), cursors, indent=2, ensure_ascii=False)


def _load_reservations_unlocked(bdir: Path) -> dict[str, dict[str, Any]]:
    path = _reservations_path(bdir)
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    raw = data.get("reservations") if isinstance(data, dict) else None
    if not isinstance(raw, dict):
        return {}
    return {str(k): v for k, v in raw.items() if isinstance(v, dict)}


def _save_reservations_unlocked(bdir: Path, reservations: dict[str, dict[str, Any]]) -> None:
    atomic_write_json(
        _reservations_path(bdir),
        {"schema_version": 1, "updated_at": _utc_iso(), "reservations": reservations},
        indent=2,
        ensure_ascii=False,
    )


def _is_reservation_active(rec: dict[str, Any], now: datetime | None = None) -> bool:
    ref = now or _utc_now()
    exp = _parse_iso(rec.get("expires_at"))
    return exp is not None and exp > ref


# ---------------------------------------------------------------------------
# Phase 2B: Pluggable BoardTransport hook (zero external deps in core)
# ---------------------------------------------------------------------------


class BoardTransport:
    """Optional transport interface for syncing presence and messages across devices.

    Core EOS ships ``local`` (default, ``.eos-board/`` only) and ``git_ref``
    (``refs/eos/board``). Teams wanting sub-second multi-device sync (e.g., Redis,
    NATS, or an HTTP relay) can configure ``board: { transport: "pkg.mod:ClassName" }``
    in ``eos/eos_repo_config.yaml``.
    """

    def __init__(self, repo_root: Path, config: dict[str, Any] | None = None) -> None:
        self.repo_root = repo_root
        self.config = config or {}

    def on_presence_updated(self, record: dict[str, Any]) -> None:
        return None

    def on_message_posted(self, message: dict[str, Any]) -> None:
        return None

    def pull_remote(self) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
        return {}, []


def load_transport(repo_root: Path | str, board_cfg: dict[str, Any] | None = None) -> BoardTransport:
    """Instantiate configured transport adapter (defaults to local no-op ``BoardTransport``)."""
    root = resolve_primary_repo_root(repo_root)
    cfg = board_cfg if isinstance(board_cfg, dict) else {}
    spec = str(cfg.get("transport") or "local").strip()
    if spec in ("", "local", "git_ref"):
        return BoardTransport(root, cfg)
    if ":" not in spec:
        raise ValueError(f"Invalid board.transport {spec!r}; use 'local', 'git_ref', or 'module.path:ClassName'")
    mod_name, cls_name = spec.split(":", 1)
    mod = importlib.import_module(mod_name)
    cls = getattr(mod, cls_name)
    instance = cls(root, cfg)
    return instance


# ---------------------------------------------------------------------------
# Phase 1: Presence, posting, reading, acking, and auto-quiet peer surfacing
# ---------------------------------------------------------------------------


def record_presence(
    repo_root: Path | str,
    *,
    agent: str,
    status: str = "active",
    role: str | None = None,
    tool: str | None = None,
    session_id: str | None = None,
    user: str | None = None,
    host: str | None = None,
    epic: str | None = None,
    card: str | None = None,
    owns_paths: list[str] | None = None,
    worktree: str | None = None,
    branch: str | None = None,
    note: str | None = None,
    transport: BoardTransport | None = None,
) -> dict[str, Any]:
    """Upsert an agent session's presence record atomically under ``board_lock``."""
    clean_agent = str(agent or "").strip()
    if not clean_agent:
        raise ValueError("agent is required for board presence")
    norm_role = _normalize_role(role)
    root = resolve_primary_repo_root(repo_root)
    eff_host = (host or "").strip() or _current_host()
    eff_user = (user or "").strip() or _current_user(root)
    eff_sid = (session_id or "").strip() or None
    key = _session_key(clean_agent, eff_host, eff_sid)
    now_str = _utc_iso()

    with board_lock(root) as bdir:
        sessions = _load_presence_unlocked(bdir)
        # If the same agent@host previously recorded without a session_id (or vice versa), update cleanly
        existing = sessions.get(key)
        if existing is None:
            for k, rec in list(sessions.items()):
                if rec.get("agent") == clean_agent and rec.get("host") == eff_host:
                    existing = rec
                    if k != key:
                        del sessions[k]
                    break
        record: dict[str, Any] = {
            "key": key,
            "agent": clean_agent,
            "role": norm_role or (existing or {}).get("role") or "standalone",
            "tool": (tool or (existing or {}).get("tool") or "").strip() or None,
            "user": eff_user,
            "host": eff_host,
            "session_id": eff_sid or (existing or {}).get("session_id"),
            "epic": epic if epic is not None else (existing or {}).get("epic"),
            "card": card if card is not None else (existing or {}).get("card"),
            "last_card": (existing or {}).get("last_card") or (existing or {}).get("card"),
            "owns_paths": list(owns_paths) if owns_paths is not None else list((existing or {}).get("owns_paths") or []),
            "worktree": worktree if worktree is not None else (existing or {}).get("worktree"),
            "branch": branch if branch is not None else (existing or {}).get("branch"),
            "status": status,
            "note": (note or "").strip() or None,
            "started_at": (existing or {}).get("started_at") or now_str,
            "last_seen": now_str,
        }
        if status in ("released", "offline"):
            finished_card = card or (existing or {}).get("card") or record.get("last_card")
            if finished_card:
                record["last_card"] = finished_card
            record["card"] = None
            record["owns_paths"] = []
            record["released_at"] = now_str
        else:
            if record.get("card"):
                record["last_card"] = record["card"]
            record.pop("released_at", None)
        sessions[key] = record
        _save_presence_unlocked(bdir, sessions)

    if transport is not None:
        transport.on_presence_updated(record)
    return record


def list_presence(
    repo_root: Path | str,
    *,
    ttl_seconds: int = DEFAULT_PRESENCE_TTL_SECONDS,
    include_inactive: bool = False,
) -> list[dict[str, Any]]:
    """Return active (non-expired) presence entries sorted by most recently seen."""
    root = resolve_primary_repo_root(repo_root)
    bdir = board_dir(root)
    if not _presence_path(bdir).is_file():
        return []
    now = _utc_now()
    cutoff = now - timedelta(seconds=max(1, ttl_seconds))
    sessions = _load_presence_unlocked(bdir)
    out: list[dict[str, Any]] = []
    for rec in sessions.values():
        seen = _parse_iso(rec.get("last_seen"))
        is_fresh = seen is not None and seen >= cutoff
        is_active = rec.get("status") == "active" and is_fresh
        if include_inactive or is_active:
            enriched = dict(rec)
            enriched.setdefault("role", "standalone")
            enriched["is_active"] = is_active
            enriched["age_seconds"] = max(0, int((now - seen).total_seconds())) if seen else None
            out.append(enriched)
    out.sort(key=lambda r: str(r.get("last_seen") or ""), reverse=True)
    out.sort(key=lambda r: not r.get("is_active", False))
    return out


def list_completed_presence(
    repo_root: Path | str,
    *,
    max_age_seconds: int = DEFAULT_COMPLETED_MAX_AGE_SECONDS,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Return recently released/completed agent sessions sorted newest-first."""
    root = resolve_primary_repo_root(repo_root)
    bdir = board_dir(root)
    if not _presence_path(bdir).is_file():
        return []
    now = _utc_now()
    cutoff = now - timedelta(seconds=max(60, max_age_seconds))
    sessions = _load_presence_unlocked(bdir)
    out: list[dict[str, Any]] = []
    for rec in sessions.values():
        if rec.get("status") != "released":
            continue
        seen = _parse_iso(rec.get("released_at") or rec.get("last_seen"))
        if seen is None or seen < cutoff:
            continue
        enriched = dict(rec)
        enriched.setdefault("role", "standalone")
        enriched["is_active"] = False
        enriched["age_seconds"] = max(0, int((now - seen).total_seconds()))
        out.append(enriched)
    out.sort(key=lambda r: str(r.get("released_at") or r.get("last_seen") or ""), reverse=True)
    return out[: max(1, limit)]


def post_message(
    repo_root: Path | str,
    *,
    from_agent: str,
    message: str,
    to: str = "@all",
    kind: str = "note",
    reply_to: str | None = None,
    thread_id: str | None = None,
    role: str | None = None,
    tool: str | None = None,
    session_id: str | None = None,
    user: str | None = None,
    host: str | None = None,
    epic: str | None = None,
    card: str | None = None,
    paths: list[str] | None = None,
    presence_status: str | None = None,
    update_presence: bool = True,
    transport: BoardTransport | None = None,
) -> dict[str, Any]:
    """Append a cross-session message atomically (with optional thread/reply linkage) and refresh sender presence."""
    clean_from = str(from_agent or "").strip()
    clean_msg = str(message or "").strip()
    if not clean_from:
        raise ValueError("--from is required when posting to the board")
    if not clean_msg:
        raise ValueError("--message must not be empty")
    norm_kind = str(kind or "note").strip().lower()
    if norm_kind not in VALID_MESSAGE_KINDS:
        raise ValueError(f"--kind must be one of {', '.join(VALID_MESSAGE_KINDS)}")
    norm_role = _normalize_role(role)
    clean_to = str(to or "@all").strip() or "@all"
    clean_reply = (reply_to or "").strip() or None
    clean_thread = (thread_id or "").strip() or None
    root = resolve_primary_repo_root(repo_root)
    eff_host = (host or "").strip() or _current_host()
    eff_user = (user or "").strip() or _current_user(root)
    now = _utc_now()
    msg_id = f"MSG-{now.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}"

    existing_status: str | None = None
    with board_lock(root) as bdir:
        messages = _load_messages_unlocked(bdir)
        eff_thread = clean_thread
        if not eff_thread and clean_reply:
            parent = next((m for m in messages if m.get("id") == clean_reply), None)
            if parent is not None:
                eff_thread = str(parent.get("thread_id") or parent.get("id") or clean_reply)
            else:
                eff_thread = clean_reply
        if not eff_thread:
            eff_thread = msg_id

        entry: dict[str, Any] = {
            "id": msg_id,
            "ts": _utc_iso(now),
            "from_agent": clean_from,
            "from_tool": (tool or "").strip() or None,
            "from_user": eff_user,
            "from_host": eff_host,
            "to": clean_to,
            "epic": epic,
            "card": card,
            "paths": [str(p).strip() for p in (paths or []) if str(p).strip()],
            "kind": norm_kind,
            "reply_to": clean_reply,
            "thread_id": eff_thread,
            "message": clean_msg,
        }
        messages.append(entry)
        _save_messages_unlocked(bdir, messages)

        sessions = _load_presence_unlocked(bdir)
        for rec in sessions.values():
            if rec.get("agent") == clean_from and rec.get("host") == eff_host:
                existing_status = str(rec.get("status") or "")
                break

    # Do not register human Dashboard posters as active agent sessions, and never
    # accidentally re-activate an already-released agent posting a final handoff note.
    is_human_dashboard = (str(tool or "").strip().lower() == "dashboard") or (clean_from.lower() == "owner")
    if update_presence and not is_human_dashboard:
        eff_status = (presence_status or "").strip().lower()
        if not eff_status:
            if existing_status == "released" and norm_kind in ("handoff", "note"):
                eff_status = "released"
            else:
                eff_status = "active"
        if eff_status not in ("active", "released", "offline"):
            eff_status = "active"
        record_presence(
            root,
            agent=clean_from,
            status=eff_status,
            role=norm_role,
            tool=tool,
            session_id=session_id,
            user=eff_user,
            host=eff_host,
            epic=epic,
            card=card if eff_status == "active" else None,
            owns_paths=(paths if paths else None) if eff_status == "active" else [],
            note=clean_msg[:180] if eff_status == "released" else None,
            transport=transport,
        )
    if transport is not None:
        transport.on_message_posted(entry)
    return entry


def _message_targets_agent(msg: dict[str, Any], agent: str | None) -> bool:
    if not agent:
        return True
    target = str(msg.get("to") or "@all").strip().lstrip("@").lower()
    if target in ("all", "*"):
        return True
    return target == agent.strip().lstrip("@").lower()


def read_messages(
    repo_root: Path | str,
    *,
    for_agent: str | None = None,
    unread_only: bool = False,
    kind: str | None = None,
    limit: int = 20,
    offset: int = 0,
    since_ts: str | None = None,
    archive_id: str | None = None,
) -> list[dict[str, Any]]:
    """Read board messages (active or a specific archive), with optional filtering and reverse pagination."""
    norm_kind: str | None = None
    if kind is not None and str(kind).strip():
        norm_kind = str(kind).strip().lower()
        if norm_kind not in VALID_MESSAGE_KINDS:
            raise ValueError(f"--kind must be one of {', '.join(VALID_MESSAGE_KINDS)}")
    root = resolve_primary_repo_root(repo_root)
    bdir = board_dir(root)
    if archive_id:
        messages = _load_archive_messages_unlocked(bdir, archive_id)
    else:
        if not _messages_path(bdir).is_file():
            return []
        messages = _load_messages_unlocked(bdir)
    cursors = _load_cursors_unlocked(bdir)
    cursor_ts: str | None = None
    cursor_id: str | None = None
    if unread_only and for_agent and not archive_id:
        cur = cursors.get(for_agent.strip()) or {}
        cursor_ts = cur.get("last_read_ts")
        cursor_id = cur.get("last_read_id")

    out: list[dict[str, Any]] = []
    for msg in messages:
        if for_agent and not _message_targets_agent(msg, for_agent):
            continue
        if for_agent and unread_only and msg.get("from_agent") == for_agent.strip():
            continue
        if norm_kind and str(msg.get("kind") or "note").lower() != norm_kind:
            continue
        ts = str(msg.get("ts") or "")
        mid = str(msg.get("id") or "")
        if since_ts and ts <= since_ts:
            continue
        if unread_only and cursor_ts:
            if ts < cursor_ts or (ts == cursor_ts and cursor_id and mid <= cursor_id):
                continue
        out.append(msg)
    lim = max(1, int(limit))
    off = max(0, int(offset))
    if off > 0:
        end = max(0, len(out) - off)
        start = max(0, end - lim)
        return out[start:end]
    return out[-lim:]


def _resolve_archive_file_unlocked(bdir: Path, archive_id: str) -> Path:
    clean_id = str(archive_id or "").strip()
    if not _ARCHIVE_ID_RE.fullmatch(clean_id):
        raise ValueError(f"Invalid archive ID {archive_id!r} (expected board-NNN)")
    adir = _archive_dir(bdir).resolve()
    # 1. Check top-level index.json for exact relative path (archive/<epic>/board-NNN.jsonl)
    for rec in _load_archive_index_unlocked(bdir):
        if rec.get("id") == clean_id and rec.get("file"):
            cand = (bdir / str(rec["file"])).resolve()
            if str(cand).startswith(str(adir) + os.sep) and cand.is_file():
                return cand
    # 2. Fallback scan inside .eos-board/archive/** for board-NNN.jsonl
    direct = adir / f"{clean_id}.jsonl"
    if direct.is_file():
        return direct
    if adir.is_dir():
        for match in sorted(adir.rglob(f"{clean_id}.jsonl")):
            resolved = match.resolve()
            if str(resolved).startswith(str(adir) + os.sep) and resolved.is_file():
                return resolved
    raise ValueError(f"Board archive {clean_id!r} not found")


def _load_archive_messages_unlocked(bdir: Path, archive_id: str) -> list[dict[str, Any]]:
    path = _resolve_archive_file_unlocked(bdir, archive_id)
    out: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and obj.get("id"):
            out.append(obj)
    return out


def read_messages_with_meta(
    repo_root: Path | str,
    *,
    for_agent: str | None = None,
    unread_only: bool = False,
    kind: str | None = None,
    limit: int = 20,
    offset: int = 0,
    since_ts: str | None = None,
    archive_id: str | None = None,
) -> dict[str, Any]:
    """Read messages plus pagination & archive metadata so callers know what is below the fold."""
    norm_kind: str | None = None
    if kind is not None and str(kind).strip():
        norm_kind = str(kind).strip().lower()
        if norm_kind not in VALID_MESSAGE_KINDS:
            raise ValueError(f"--kind must be one of {', '.join(VALID_MESSAGE_KINDS)}")
    root = resolve_primary_repo_root(repo_root)
    bdir = board_dir(root)
    if archive_id:
        all_source = _load_archive_messages_unlocked(bdir, archive_id)
    else:
        all_source = _load_messages_unlocked(bdir) if _messages_path(bdir).is_file() else []
    cursors = _load_cursors_unlocked(bdir)
    cursor_ts: str | None = None
    cursor_id: str | None = None
    if unread_only and for_agent and not archive_id:
        cur = cursors.get(for_agent.strip()) or {}
        cursor_ts = cur.get("last_read_ts")
        cursor_id = cur.get("last_read_id")

    matched: list[dict[str, Any]] = []
    for msg in all_source:
        if for_agent and not _message_targets_agent(msg, for_agent):
            continue
        if for_agent and unread_only and msg.get("from_agent") == for_agent.strip():
            continue
        if norm_kind and str(msg.get("kind") or "note").lower() != norm_kind:
            continue
        ts = str(msg.get("ts") or "")
        mid = str(msg.get("id") or "")
        if since_ts and ts <= since_ts:
            continue
        if unread_only and cursor_ts:
            if ts < cursor_ts or (ts == cursor_ts and cursor_id and mid <= cursor_id):
                continue
        matched.append(msg)

    lim = max(1, int(limit))
    off = max(0, int(offset))
    end = max(0, len(matched) - off) if off > 0 else len(matched)
    start = max(0, end - lim)
    page = matched[start:end]
    archives = list_archives(root)
    return {
        "source": archive_id or "active",
        "messages": page,
        "returned": len(page),
        "total_matched": len(matched),
        "older_below_fold": start,
        "offset": off,
        "limit": lim,
        "next_offset": (off + len(page)) if start > 0 else None,
        "archived_chunks": len(archives),
        "archived_messages": sum(int(a.get("count") or 0) for a in archives),
        "archive_index_path": f"{BOARD_DIR_NAME}/archive/index.json",
    }


def list_archives(repo_root: Path | str) -> list[dict[str, Any]]:
    """Return board archive metadata entries newest-first."""
    root = resolve_primary_repo_root(repo_root)
    bdir = board_dir(root)
    entries = _load_archive_index_unlocked(bdir)
    entries.sort(key=lambda r: (str(r.get("created_at") or ""), str(r.get("id") or "")), reverse=True)
    return entries


def read_archive(
    repo_root: Path | str,
    archive_id: str,
    *,
    limit: int = 100,
    offset: int = 0,
) -> dict[str, Any]:
    """Read paginated messages from an archived board session."""
    root = resolve_primary_repo_root(repo_root)
    bdir = board_dir(root)
    all_msgs = _load_archive_messages_unlocked(bdir, archive_id)
    index = _load_archive_index_unlocked(bdir)
    meta = next((r for r in index if r.get("id") == archive_id), {"id": archive_id, "count": len(all_msgs)})
    lim = max(1, int(limit))
    off = max(0, int(offset))
    end = max(0, len(all_msgs) - off)
    start = max(0, end - lim)
    return {
        "archive": meta,
        "total": len(all_msgs),
        "offset": off,
        "limit": lim,
        "messages": all_msgs[start:end],
    }


def search_messages(
    repo_root: Path | str,
    query: str,
    *,
    include_archive: bool = True,
    kind: str | None = None,
    limit: int = 30,
) -> list[dict[str, Any]]:
    """Search active board messages and (optionally) all archived board logs newest-first."""
    clean_q = str(query or "").strip()
    if not clean_q:
        return []
    norm_kind: str | None = None
    if kind is not None and str(kind).strip():
        norm_kind = str(kind).strip().lower()
        if norm_kind not in VALID_MESSAGE_KINDS:
            raise ValueError(f"--kind must be one of {', '.join(VALID_MESSAGE_KINDS)}")
    tokens = [t for t in re.findall(r"[a-z0-9_./:-]+", clean_q.lower()) if t]
    if not tokens:
        return []

    root = resolve_primary_repo_root(repo_root)
    bdir = board_dir(root)
    sources: list[tuple[str, list[dict[str, Any]]]] = [("active", _load_messages_unlocked(bdir))]
    if include_archive:
        for arc in list_archives(root):
            aid = str(arc.get("id") or "")
            if _ARCHIVE_ID_RE.fullmatch(aid):
                try:
                    sources.append((aid, _load_archive_messages_unlocked(bdir, aid)))
                except ValueError:
                    continue

    hits: list[dict[str, Any]] = []
    for src_id, msgs in sources:
        for m in reversed(msgs):
            if norm_kind and str(m.get("kind") or "note").lower() != norm_kind:
                continue
            hay = " ".join([
                str(m.get("id") or ""),
                str(m.get("from_agent") or ""),
                str(m.get("to") or ""),
                str(m.get("kind") or ""),
                str(m.get("epic") or ""),
                str(m.get("card") or ""),
                " ".join(str(p) for p in (m.get("paths") or [])),
                str(m.get("message") or ""),
            ]).lower()
            if all(tok in hay for tok in tokens):
                row = dict(m)
                row["source"] = src_id
                hits.append(row)
                if len(hits) >= max(1, int(limit)):
                    return hits
    return hits


def archive_board(
    repo_root: Path | str,
    *,
    reason: str = "Started fresh board session",
    archived_by: str = "owner",
    epic: str | None = None,
    clear_released_presence: bool = True,
) -> dict[str, Any]:
    """Non-destructively archive active board messages into ``.eos-board/archive/<epic>/`` and clear the live stream.

    Never deletes active sessions or active reservations. When ``clear_released_presence`` is True,
    clears stale ``released`` / ``offline`` presence entries so the fresh board starts clean.
    """
    root = resolve_primary_repo_root(repo_root)
    now = _utc_now()
    with board_lock(root) as bdir:
        messages = _load_messages_unlocked(bdir)
        archive_meta: dict[str, Any] | None = None
        if messages:
            archive_meta = _write_archive_chunk_unlocked(
                bdir,
                messages,
                reason=reason or "Started fresh board session",
                archived_by=archived_by or "owner",
                epic=epic,
            )
            atomic_write_text(_messages_path(bdir), "", encoding="utf-8")
            _save_cursors_unlocked(bdir, {})

        sessions = _load_presence_unlocked(bdir)
        cleared_released = 0
        if clear_released_presence and sessions:
            kept: dict[str, dict[str, Any]] = {}
            for k, rec in sessions.items():
                if rec.get("status") in ("released", "offline"):
                    cleared_released += 1
                else:
                    kept[k] = rec
            if cleared_released:
                _save_presence_unlocked(bdir, kept)
                sessions = kept

        active_res = [r for r in _load_reservations_unlocked(bdir).values() if _is_reservation_active(r, now)]
        active_sess = [r for r in sessions.values() if r.get("status") == "active"]
        return {
            "ok": True,
            "archive": archive_meta,
            "archive_id": archive_meta["id"] if archive_meta else None,
            "archived_messages": len(messages),
            "cleared_released_sessions": cleared_released,
            "remaining_active_sessions": len(active_sess),
            "remaining_reservations": len(active_res),
        }


# ---------------------------------------------------------------------------
# Emergency Interrupt / Pause & Resume Control (.eos-board/control.json)
# ---------------------------------------------------------------------------


def get_control_state(repo_root: Path | str) -> dict[str, Any]:
    """Return the current Metaswarm pause/resume control state."""
    root = resolve_primary_repo_root(repo_root)
    bdir = board_dir(root)
    return _load_control_unlocked(bdir)


def ensure_not_paused(repo_root: Path | str, *, action: str = "claim new work") -> None:
    """Raise ``BoardPausedError`` if an owner emergency pause is currently active."""
    ctrl = get_control_state(repo_root)
    if ctrl.get("paused"):
        who = ctrl.get("paused_by") or "owner"
        reason = ctrl.get("reason") or "Emergency pause active"
        ts = ctrl.get("paused_at") or ""
        when = f" ({ts})" if ts else ""
        raise BoardPausedError(
            f"METASWARM PAUSED BY {who.upper()}{when}: {reason}. "
            f"Cannot {action} until resumed (`epic.py board resume`). "
            f"Finish your current atomic step cleanly, post a check-in on the board, and hold for instructions."
        )


def format_pause_banner(control: dict[str, Any] | None) -> list[str]:
    """Return loud CLI warning lines when the Metaswarm is paused, else ``[]``."""
    if not control or not control.get("paused"):
        return []
    who = str(control.get("paused_by") or "owner").upper()
    reason = str(control.get("reason") or "Hold for further instructions").strip()
    ts = str(control.get("paused_at") or "").strip()
    when = f" ({ts})" if ts else ""
    return [
        f"⏸ METASWARM PAUSED BY {who}{when}: {reason}",
        "  Action required: finish your current atomic step cleanly, do NOT claim new cards or reservations,",
        "  post a brief status check-in (`epic.py board post`), and hold until `epic.py board resume`.",
    ]


def pause_board(
    repo_root: Path | str,
    *,
    message: str,
    by: str = "owner",
    post_broadcast: bool = True,
    transport: BoardTransport | None = None,
) -> dict[str, Any]:
    """Activate an emergency Metaswarm pause and broadcast a high-priority warning to ``@all``."""
    clean_msg = str(message or "").strip()
    if not clean_msg:
        raise ValueError("A pause reason/message is required when pausing swarms")
    clean_by = str(by or "owner").strip() or "owner"
    root = resolve_primary_repo_root(repo_root)
    now_str = _utc_iso()
    with board_lock(root) as bdir:
        ctrl = _load_control_unlocked(bdir)
        ctrl.update({
            "paused": True,
            "reason": clean_msg,
            "paused_by": clean_by,
            "paused_at": now_str,
            "updated_at": now_str,
        })
        _save_control_unlocked(bdir, ctrl)
    entry: dict[str, Any] | None = None
    if post_broadcast:
        entry = post_message(
            root,
            from_agent=clean_by,
            to="@all",
            kind="warning",
            message=f"⏸ PAUSE REQUESTED BY {clean_by.upper()}: {clean_msg} — finish your current atomic step cleanly and hold for further instructions.",
            tool="dashboard" if clean_by.lower() == "owner" else "cli",
            update_presence=False,
            transport=transport,
        )
    return {"control": ctrl, "broadcast": entry}


def resume_board(
    repo_root: Path | str,
    *,
    message: str = "",
    by: str = "owner",
    post_broadcast: bool = True,
    transport: BoardTransport | None = None,
) -> dict[str, Any]:
    """Lift an active Metaswarm pause and broadcast a resume note to ``@all``."""
    clean_msg = str(message or "").strip()
    clean_by = str(by or "owner").strip() or "owner"
    root = resolve_primary_repo_root(repo_root)
    now_str = _utc_iso()
    with board_lock(root) as bdir:
        ctrl = _load_control_unlocked(bdir)
        ctrl.update({
            "paused": False,
            "resumed_by": clean_by,
            "resumed_at": now_str,
            "resume_message": clean_msg,
            "updated_at": now_str,
        })
        _save_control_unlocked(bdir, ctrl)
    entry: dict[str, Any] | None = None
    if post_broadcast:
        body = f"▶ PAUSE LIFTED BY {clean_by.upper()}: {clean_msg}" if clean_msg else f"▶ PAUSE LIFTED BY {clean_by.upper()}: Resume normal work."
        entry = post_message(
            root,
            from_agent=clean_by,
            to="@all",
            kind="note",
            message=body,
            tool="dashboard" if clean_by.lower() == "owner" else "cli",
            update_presence=False,
            transport=transport,
        )
    return {"control": ctrl, "broadcast": entry}


def ack_messages(repo_root: Path | str, *, agent: str, up_to_id: str | None = None) -> dict[str, str]:
    """Advance ``agent``'s read cursor to ``up_to_id`` (or the latest message on the board)."""
    clean_agent = str(agent or "").strip()
    if not clean_agent:
        raise ValueError("--agent is required to acknowledge board messages")
    root = resolve_primary_repo_root(repo_root)
    with board_lock(root) as bdir:
        messages = _load_messages_unlocked(bdir)
        target: dict[str, Any] | None = None
        if up_to_id:
            target = next((m for m in messages if m.get("id") == up_to_id), None)
        elif messages:
            target = messages[-1]
        cursors = _load_cursors_unlocked(bdir)
        state = {
            "last_read_id": str(target.get("id") or "") if target else "",
            "last_read_ts": str(target.get("ts") or _utc_iso()) if target else _utc_iso(),
        }
        cursors[clean_agent] = state
        _save_cursors_unlocked(bdir, cursors)
        return state


# ---------------------------------------------------------------------------
# Atomic TTL-Backed Reservations (epic numbers, card IDs, and not-yet-created paths)
# ---------------------------------------------------------------------------


def _scan_existing_epic_numbers(root: Path, specs_root: str = "specs") -> set[int]:
    used: set[int] = set()
    raw_sr = Path(specs_root).expanduser()
    search_roots: list[Path] = []
    if raw_sr.is_absolute():
        if raw_sr.is_dir():
            search_roots.append(raw_sr.resolve())
    else:
        cand = (root / raw_sr).resolve()
        if cand.is_dir():
            search_roots.append(cand)
        elif str(specs_root).strip("/") == "specs" and (root / "internal" / "specs").is_dir():
            search_roots.append((root / "internal" / "specs").resolve())
        else:
            search_roots.append(root.resolve())

    skip = set(_SCAN_SKIP_DIRS)
    # Avoid counting bundled example repos when scanning the repo root generically.
    skip_examples = all("examples" not in sr.parts for sr in search_roots)
    if skip_examples:
        skip.add("examples")

    for base in search_roots:
        for dirpath, dirnames, _ in os.walk(base, followlinks=False):
            kept: list[str] = []
            for d in dirnames:
                if d in skip or d == "_eos":
                    continue
                m = _EPIC_DIR_NUM_RE.match(d)
                if m:
                    used.add(int(m.group(1)))
                kept.append(d)
            dirnames[:] = kept
    return used


def _scan_active_card_path_owners(root: Path) -> list[tuple[str, str, list[str]]]:
    """Scan active claimed cards across ``root`` returning ``(epic/card, holder, owns_paths)``."""
    owners: list[tuple[str, str, list[str]]] = []
    resolved_root = root.resolve()
    skip = set(_SCAN_SKIP_DIRS)
    if "examples" not in resolved_root.parts:
        skip.add("examples")

    for dirpath, dirnames, _ in os.walk(resolved_root, followlinks=False):
        cur = Path(dirpath)
        eos_work = cur / "_eos" / "work"
        if eos_work.is_dir():
            epic_name = cur.name
            for md in sorted(eos_work.glob("*.md")):
                try:
                    raw = md.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                if not raw.startswith("---"):
                    continue
                parts = raw.split("\n---", 1)
                if len(parts) < 2:
                    continue
                fm_text = parts[0].lstrip("-").lstrip("\r\n")
                try:
                    meta = yaml.safe_load(fm_text) or {}
                except yaml.YAMLError:
                    continue
                if not isinstance(meta, dict):
                    continue
                status = str(meta.get("status") or "").strip()
                holder = str(meta.get("agent") or "").strip()
                if not holder and status != "in_progress":
                    continue
                raw_owns = meta.get("owns_paths")
                if not isinstance(raw_owns, list) or not raw_owns:
                    continue
                norm_owns = normalize_owned_paths([str(x) for x in raw_owns if x])
                if norm_owns:
                    card_id = str(meta.get("id") or md.stem)
                    owners.append((f"{epic_name}/{card_id}", holder or "another agent", norm_owns))
            dirnames[:] = [d for d in dirnames if d not in skip and d != "_eos"]
            continue
        dirnames[:] = [d for d in dirnames if d not in skip]
    return owners


def reserve_epic(
    repo_root: Path | str,
    *,
    agent: str,
    specs_root: str = "specs",
    ttl_seconds: int = DEFAULT_RESERVATION_TTL_SECONDS,
    note: str = "",
    tool: str | None = None,
    user: str | None = None,
    host: str | None = None,
    role: str | None = None,
    transport: BoardTransport | None = None,
) -> dict[str, Any]:
    """Atomically allocate and reserve the next free 3-digit ``EPIC_<NNN>`` prefix."""
    clean_agent = str(agent or "").strip()
    if not clean_agent:
        raise ValueError("--agent is required to reserve an epic number")
    ttl = max(1, int(ttl_seconds))
    root = resolve_primary_repo_root(repo_root)
    eff_host = (host or "").strip() or _current_host()
    eff_user = (user or "").strip() or _current_user(root)
    now = _utc_now()
    expires = now + timedelta(seconds=ttl)

    with board_lock(root) as bdir:
        ctrl = _load_control_unlocked(bdir)
        if ctrl.get("paused"):
            ensure_not_paused(root, action="reserve a new epic number")
        used = _scan_existing_epic_numbers(root, specs_root=specs_root)
        reservations = _load_reservations_unlocked(bdir)
        for k, rec in reservations.items():
            if not _is_reservation_active(rec, now):
                continue
            if rec.get("kind") == "epic":
                m = re.match(r"^epic:(\d+)$", k) or _EPIC_DIR_NUM_RE.match(str(rec.get("resource") or ""))
                if m:
                    used.add(int(m.group(1)))

        next_num = max(used, default=0) + 1
        num_str = f"{next_num:03d}"
        key = f"epic:{num_str}"
        prefix = f"EPIC_{num_str}"
        entry: dict[str, Any] = {
            "key": key,
            "kind": "epic",
            "resource": prefix,
            "specs_root": str(specs_root),
            "agent": clean_agent,
            "tool": (tool or "").strip() or None,
            "user": eff_user,
            "host": eff_host,
            "epic": None,
            "note": (note or "").strip() or None,
            "created_at": _utc_iso(now),
            "expires_at": _utc_iso(expires),
        }
        reservations[key] = entry
        _save_reservations_unlocked(bdir, reservations)

    record_presence(
        root,
        agent=clean_agent,
        status="active",
        role=role,
        tool=tool,
        user=eff_user,
        host=eff_host,
        note=note or f"Reserved {prefix}",
        transport=transport,
    )
    return entry


def reserve_card(
    repo_root: Path | str,
    *,
    epic_dir: Path | str,
    stage: str,
    agent: str,
    ttl_seconds: int = DEFAULT_RESERVATION_TTL_SECONDS,
    note: str = "",
    tool: str | None = None,
    user: str | None = None,
    host: str | None = None,
    role: str | None = None,
    transport: BoardTransport | None = None,
) -> dict[str, Any]:
    """Atomically allocate and reserve the next free ``<STAGE>-<NN>`` card ID for an epic."""
    clean_agent = str(agent or "").strip()
    if not clean_agent:
        raise ValueError("--agent is required to reserve a card ID")
    clean_stage = str(stage or "").strip().upper()
    if not clean_stage or not re.fullmatch(r"[A-Z0-9]+", clean_stage):
        raise ValueError(f"Invalid stage {stage!r} for card reservation (expected e.g. S1, BUG, IDE)")
    ttl = max(1, int(ttl_seconds))
    root = resolve_primary_repo_root(repo_root)
    raw_ep = Path(epic_dir).expanduser()
    if not raw_ep.is_absolute():
        if raw_ep.exists():
            ep_path = raw_ep.resolve()
        else:
            ep_path = (root / raw_ep).resolve()
    else:
        ep_path = raw_ep.resolve()
    if ep_path.name == "_eos":
        ep_path = ep_path.parent
    epic_name = ep_path.name
    work_dir = ep_path / "_eos" / "work"
    eff_host = (host or "").strip() or _current_host()
    eff_user = (user or "").strip() or _current_user(root)
    now = _utc_now()
    expires = now + timedelta(seconds=ttl)
    card_num_re = re.compile(rf"^{re.escape(clean_stage)}-(\d+)$", re.IGNORECASE)

    with board_lock(root) as bdir:
        ctrl = _load_control_unlocked(bdir)
        if ctrl.get("paused"):
            ensure_not_paused(root, action="reserve a new card ID")
        used: set[int] = set()
        if work_dir.is_dir():
            for md in work_dir.glob("*.md"):
                m = card_num_re.match(md.stem)
                if m:
                    used.add(int(m.group(1)))
        reservations = _load_reservations_unlocked(bdir)
        for _k, rec in reservations.items():
            if not _is_reservation_active(rec, now):
                continue
            if rec.get("kind") == "card" and str(rec.get("epic") or "") == epic_name:
                m = card_num_re.match(str(rec.get("resource") or ""))
                if m:
                    used.add(int(m.group(1)))

        next_num = max(used, default=0) + 1
        card_id = f"{clean_stage}-{next_num:02d}"
        key = f"card:{epic_name}/{card_id}"
        entry: dict[str, Any] = {
            "key": key,
            "kind": "card",
            "resource": card_id,
            "epic": epic_name,
            "stage": clean_stage,
            "agent": clean_agent,
            "tool": (tool or "").strip() or None,
            "user": eff_user,
            "host": eff_host,
            "note": (note or "").strip() or None,
            "created_at": _utc_iso(now),
            "expires_at": _utc_iso(expires),
        }
        reservations[key] = entry
        _save_reservations_unlocked(bdir, reservations)

    record_presence(
        root,
        agent=clean_agent,
        status="active",
        role=role,
        tool=tool,
        user=eff_user,
        host=eff_host,
        epic=epic_name,
        note=note or f"Reserved {epic_name}/{card_id}",
        transport=transport,
    )
    return entry


def reserve_paths(
    repo_root: Path | str,
    *,
    paths: list[str],
    agent: str,
    ttl_seconds: int = DEFAULT_RESERVATION_TTL_SECONDS,
    note: str = "",
    epic: str | None = None,
    tool: str | None = None,
    user: str | None = None,
    host: str | None = None,
    role: str | None = None,
    transport: BoardTransport | None = None,
) -> list[dict[str, Any]]:
    """Atomically reserve one or more file/directory/glob paths before creating or claiming them.

    Refuses with ``ReservationConflictError`` if another active agent already holds an
    overlapping path reservation OR holds an active claimed card owning an overlapping path.
    """
    clean_agent = str(agent or "").strip()
    if not clean_agent:
        raise ValueError("--agent is required to reserve paths")
    norm_paths = normalize_owned_paths(paths)
    if not norm_paths:
        raise ValueError("at least one non-empty path is required")
    ttl = max(1, int(ttl_seconds))
    root = resolve_primary_repo_root(repo_root)
    eff_host = (host or "").strip() or _current_host()
    eff_user = (user or "").strip() or _current_user(root)
    now = _utc_now()
    expires = now + timedelta(seconds=ttl)

    with board_lock(root) as bdir:
        ctrl = _load_control_unlocked(bdir)
        if ctrl.get("paused"):
            ensure_not_paused(root, action="reserve paths")
        reservations = _load_reservations_unlocked(bdir)
        # 1. Check active path reservations held by other agents
        for req in norm_paths:
            for k, rec in reservations.items():
                if rec.get("kind") != "path" or not _is_reservation_active(rec, now):
                    continue
                holder = str(rec.get("agent") or "")
                if holder == clean_agent:
                    continue
                other_path = str(rec.get("resource") or "")
                if paths_overlap(req, other_path):
                    raise ReservationConflictError(
                        f"Path {req!r} overlaps active reservation {k} (held by {holder}, expires {rec.get('expires_at')}). "
                        f"Coordinate via `epic.py board post --to @{holder}` or wait for release/expiry."
                    )

        # 2. Check active claimed cards across the repo owning an overlapping path
        card_owners = _scan_active_card_path_owners(root)
        for req in norm_paths:
            for card_ref, holder, owned_paths in card_owners:
                if holder == clean_agent:
                    continue
                for owned in owned_paths:
                    if paths_overlap(req, owned):
                        raise ReservationConflictError(
                            f"Path {req!r} overlaps active claimed card {card_ref} (claimed by {holder}; owns {owned!r}). "
                            f"Wait for {card_ref} to release or coordinate via `epic.py board post --to @{holder}`."
                        )

        created: list[dict[str, Any]] = []
        for req in norm_paths:
            key = f"path:{req}"
            entry: dict[str, Any] = {
                "key": key,
                "kind": "path",
                "resource": req,
                "epic": epic,
                "agent": clean_agent,
                "tool": (tool or "").strip() or None,
                "user": eff_user,
                "host": eff_host,
                "note": (note or "").strip() or None,
                "created_at": _utc_iso(now),
                "expires_at": _utc_iso(expires),
            }
            reservations[key] = entry
            created.append(entry)
        _save_reservations_unlocked(bdir, reservations)

    record_presence(
        root,
        agent=clean_agent,
        status="active",
        role=role,
        tool=tool,
        user=eff_user,
        host=eff_host,
        epic=epic,
        note=note or f"Reserved {', '.join(norm_paths[:3])}",
        transport=transport,
    )
    return created


def unreserve(
    repo_root: Path | str,
    *,
    key: str,
    agent: str | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Release an active reservation by key (e.g. ``epic:006``, ``card:EPIC_001/S1-04``, ``path:app/x.py``)."""
    clean_key = str(key or "").strip()
    if not clean_key:
        raise ValueError("reservation key is required")
    clean_agent = (agent or "").strip() or None
    root = resolve_primary_repo_root(repo_root)

    with board_lock(root) as bdir:
        ctrl = _load_control_unlocked(bdir)
        if ctrl.get("paused"):
            ensure_not_paused(root, action="reserve paths")
        reservations = _load_reservations_unlocked(bdir)
        actual_key: str | None = None
        if clean_key in reservations:
            actual_key = clean_key
        else:
            # Convenience lookup for bare EPIC_006 or bare path
            m_ep = re.fullmatch(r"EPIC_(\d+)", clean_key, re.IGNORECASE)
            if m_ep:
                cand = f"epic:{int(m_ep.group(1)):03d}"
                if cand in reservations:
                    actual_key = cand
            elif f"path:{normalize_owned_path(clean_key)}" in reservations:
                actual_key = f"path:{normalize_owned_path(clean_key)}"

        if actual_key is None:
            raise ValueError(f"No reservation found for {clean_key!r}")
        rec = reservations[actual_key]
        holder = str(rec.get("agent") or "")
        if clean_agent and not force and holder and holder != clean_agent:
            raise ReservationConflictError(
                f"Reservation {actual_key!r} is held by {holder}, not {clean_agent}. Pass --force to override."
            )
        removed = reservations.pop(actual_key)
        _save_reservations_unlocked(bdir, reservations)
        return removed


def list_reservations(
    repo_root: Path | str,
    *,
    include_expired: bool = False,
) -> list[dict[str, Any]]:
    """Return active (or all) reservations sorted by kind then key."""
    root = resolve_primary_repo_root(repo_root)
    bdir = board_dir(root)
    if not _reservations_path(bdir).is_file():
        return []
    now = _utc_now()
    reservations = _load_reservations_unlocked(bdir)
    out: list[dict[str, Any]] = []
    for k, rec in reservations.items():
        exp = _parse_iso(rec.get("expires_at"))
        is_active = exp is not None and exp > now
        if include_expired or is_active:
            enriched = dict(rec)
            enriched.setdefault("key", k)
            enriched["is_active"] = is_active
            enriched["remaining_seconds"] = max(0, int((exp - now).total_seconds())) if (exp and is_active) else 0
            out.append(enriched)
    out.sort(key=lambda r: (not r.get("is_active", False), str(r.get("kind") or ""), str(r.get("key") or "")))
    return out


def find_conflicting_path_reservations(
    repo_root: Path | str,
    paths: list[str],
    *,
    exclude_agent: str | None = None,
) -> list[tuple[str, dict[str, Any]]]:
    """Return ``(requested_path, reservation_dict)`` pairs overlapping active path reservations held by others."""
    norm_paths = normalize_owned_paths(paths)
    if not norm_paths:
        return []
    clean_exclude = (exclude_agent or "").strip() or None
    active = list_reservations(repo_root, include_expired=False)
    hits: list[tuple[str, dict[str, Any]]] = []
    for req in norm_paths:
        for res in active:
            if res.get("kind") != "path":
                continue
            if clean_exclude and str(res.get("agent") or "") == clean_exclude:
                continue
            if paths_overlap(req, str(res.get("resource") or "")):
                hits.append((req, res))
    return hits


# ---------------------------------------------------------------------------
# Auto-quiet peer surfacing & Dashboard snapshot
# ---------------------------------------------------------------------------


def active_peer_summary(
    repo_root: Path | str,
    *,
    for_agent: str | None = None,
    ttl_seconds: int = DEFAULT_PRESENCE_TTL_SECONDS,
) -> dict[str, Any]:
    """Compute auto-quiet peer summary.

    ``should_surface`` is True ONLY when ``>= 2`` distinct active sessions exist (or when
    another peer besides ``for_agent`` is active, or direct unread messages exist for
    ``for_agent``). Solo runs remain completely quiet.
    """
    active = list_presence(repo_root, ttl_seconds=ttl_seconds, include_inactive=False)
    control = get_control_state(repo_root)
    clean_for = (for_agent or "").strip() or None
    peers = [r for r in active if not clean_for or r.get("agent") != clean_for]
    unread = read_messages(repo_root, for_agent=clean_for, unread_only=True, limit=10) if clean_for else []
    if not clean_for and len(active) >= 2:
        unread = read_messages(repo_root, limit=5)
    distinct_agents = {str(r.get("agent") or r.get("key")) for r in active}
    should_surface = (
        bool(control.get("paused"))
        or (len(distinct_agents) >= 2)
        or (bool(clean_for) and (bool(peers) or bool(unread)))
    )
    return {
        "active_count": len(active),
        "active": active,
        "peers": peers,
        "unread": unread,
        "control": control,
        "should_surface": should_surface,
    }


def format_peer_banner(summary: dict[str, Any]) -> list[str]:
    """Format a compact CLI banner for emergency pauses, active peer sessions, and unread messages."""
    if not summary.get("should_surface"):
        return []
    lines: list[str] = []
    lines.extend(format_pause_banner(summary.get("control")))
    active = summary.get("active") or []
    if active:
        lines.append(f"ACTIVE CROSS-SESSION PRESENCE ({len(active)}):")
        for r in active:
            role = r.get("role")
            rtxt = f"[{role}] " if role and role != "standalone" else ""
            who = f"{rtxt}{r.get('agent')} ({r.get('tool') or 'cli'} · {r.get('user')}@{r.get('host')})"
            where = f"on {r.get('card')}" if r.get("card") else "idle"
            paths = r.get("owns_paths") or []
            ptxt = f" [{', '.join(paths[:3])}]" if paths else ""
            age = r.get("age_seconds")
            atxt = f" · seen {age}s ago" if isinstance(age, int) else ""
            lines.append(f"  - {who} {where}{ptxt}{atxt}")
    unread = summary.get("unread") or []
    if unread:
        lines.append(f"CROSS-SESSION BOARD MESSAGES ({len(unread)}):")
        for m in unread:
            rep = f" reply:{m.get('reply_to')}" if m.get("reply_to") else ""
            lines.append(
                f"  - [{m.get('id')} {m.get('ts')} {m.get('kind', 'note')}{rep}] {m.get('from_agent')} -> {m.get('to')}: {m.get('message')}"
            )
    return lines


def _compute_board_hash(
    presence: list[dict[str, Any]],
    recently_completed: list[dict[str, Any]],
    messages: list[dict[str, Any]],
    reservations: list[dict[str, Any]],
    control: dict[str, Any],
    archives: list[dict[str, Any]],
) -> str:
    payload = json.dumps(
        {
            "p": [(p.get("key"), p.get("status"), p.get("card"), p.get("last_seen"), p.get("owns_paths")) for p in presence],
            "c": [(p.get("key"), p.get("last_card"), p.get("released_at") or p.get("last_seen")) for p in recently_completed],
            "m": [m.get("id") for m in messages],
            "r": [(r.get("key"), r.get("agent"), r.get("expires_at")) for r in reservations],
            "ctrl": (bool(control.get("paused")), control.get("updated_at"), control.get("reason")),
            "a": [a.get("id") for a in archives],
        },
        sort_keys=True,
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:12]


def _load_seed_board(seed_file: Path) -> dict[str, Any] | None:
    if not seed_file.is_file():
        return None
    try:
        data = json.loads(seed_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    presence = [dict(p) for p in (data.get("presence") or []) if isinstance(p, dict)]
    for p in presence:
        p.setdefault("role", "standalone")
        p.setdefault("is_active", True)
        p.setdefault("status", "active")
    completed = [dict(p) for p in (data.get("recently_completed") or []) if isinstance(p, dict)]
    messages = [dict(m) for m in (data.get("messages") or []) if isinstance(m, dict)]
    reservations = [dict(r) for r in (data.get("reservations") or []) if isinstance(r, dict)]
    for r in reservations:
        r.setdefault("is_active", True)
    control = _default_control_state()
    if isinstance(data.get("control"), dict):
        control.update({k: data["control"][k] for k in control if k in data["control"]})
    archives = [dict(a) for a in (data.get("archives") or []) if isinstance(a, dict)]
    return {
        "active_count": sum(1 for p in presence if p.get("is_active")),
        "presence": presence,
        "recently_completed": completed,
        "messages": messages,
        "total_messages": len(messages),
        "has_more_active": False,
        "reservations": reservations,
        "control": control,
        "archives": archives,
        "archived_messages_count": sum(int(a.get("count") or 0) for a in archives),
        "archive_index_path": f"{BOARD_DIR_NAME}/archive/index.json",
        "board_hash": _compute_board_hash(presence, completed, messages, reservations, control, archives),
    }


def collect_board_snapshot(
    repo_root: Path | str,
    *,
    ttl_seconds: int = DEFAULT_PRESENCE_TTL_SECONDS,
    message_limit: int = 50,
    seed_file: Path | str | None = None,
) -> dict[str, Any]:
    """Read-only JSON-serializable board snapshot for the local EOS Dashboard."""
    if seed_file is not None:
        sf = Path(seed_file).expanduser()
        if not sf.is_absolute():
            sf = Path(repo_root).expanduser().resolve() / sf
        seeded = _load_seed_board(sf)
        if seeded is not None:
            return seeded
    root = resolve_primary_repo_root(repo_root)
    bdir = board_dir(root)
    active = list_presence(root, ttl_seconds=ttl_seconds, include_inactive=False)
    completed = list_completed_presence(root)
    all_active_msgs = _load_messages_unlocked(bdir) if _messages_path(bdir).is_file() else []
    messages = all_active_msgs[-max(1, message_limit):]
    reservations = list_reservations(root, include_expired=False)
    control = _load_control_unlocked(bdir)
    archives = list_archives(root)
    return {
        "active_count": len(active),
        "presence": active,
        "recently_completed": completed,
        "messages": messages,
        "total_messages": len(all_active_msgs),
        "has_more_active": len(all_active_msgs) > len(messages),
        "reservations": reservations,
        "control": control,
        "archives": archives,
        "archived_messages_count": sum(int(a.get("count") or 0) for a in archives),
        "archive_index_path": f"{BOARD_DIR_NAME}/archive/index.json",
        "board_hash": _compute_board_hash(active, completed, messages, reservations, control, archives),
    }


# ---------------------------------------------------------------------------
# Phase 2A: Zero-infra Cross-Device Git-Ref Sync (refs/eos/board)
# ---------------------------------------------------------------------------


def _git_plumbing(repo_root: Path, args: list[str], *, stdin_bytes: bytes | None = None) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", "-C", str(repo_root), *args],
        input=stdin_bytes,
        capture_output=True,
        check=False,
    )


def _read_git_ref_board(
    repo_root: Path,
    ref: str,
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], dict[str, dict[str, Any]], dict[str, Any]]:
    pres_proc = _git_plumbing(repo_root, ["show", f"{ref}:presence.json"])
    sessions: dict[str, dict[str, Any]] = {}
    if pres_proc.returncode == 0:
        try:
            loaded = json.loads(pres_proc.stdout.decode("utf-8", errors="replace"))
            raw_s = loaded.get("sessions") if isinstance(loaded, dict) else None
            if isinstance(raw_s, dict):
                sessions = {str(k): v for k, v in raw_s.items() if isinstance(v, dict)}
        except json.JSONDecodeError:
            sessions = {}

    msg_proc = _git_plumbing(repo_root, ["show", f"{ref}:messages.jsonl"])
    messages: list[dict[str, Any]] = []
    if msg_proc.returncode == 0:
        for line in msg_proc.stdout.decode("utf-8", errors="replace").splitlines():
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict) and obj.get("id"):
                messages.append(obj)

    res_proc = _git_plumbing(repo_root, ["show", f"{ref}:reservations.json"])
    reservations: dict[str, dict[str, Any]] = {}
    if res_proc.returncode == 0:
        try:
            loaded_r = json.loads(res_proc.stdout.decode("utf-8", errors="replace"))
            raw_r = loaded_r.get("reservations") if isinstance(loaded_r, dict) else None
            if isinstance(raw_r, dict):
                reservations = {str(k): v for k, v in raw_r.items() if isinstance(v, dict)}
        except json.JSONDecodeError:
            reservations = {}

    ctrl_proc = _git_plumbing(repo_root, ["show", f"{ref}:control.json"])
    control = _default_control_state()
    if ctrl_proc.returncode == 0:
        try:
            loaded_c = json.loads(ctrl_proc.stdout.decode("utf-8", errors="replace"))
            if isinstance(loaded_c, dict):
                control.update({k: loaded_c[k] for k in control if k in loaded_c})
                control["paused"] = bool(control.get("paused"))
        except json.JSONDecodeError:
            control = _default_control_state()

    return sessions, messages, reservations, control


def _merge_control(local: dict[str, Any], remote: dict[str, Any]) -> dict[str, Any]:
    l_ts = str(local.get("updated_at") or "")
    r_ts = str(remote.get("updated_at") or "")
    if r_ts and (not l_ts or r_ts > l_ts):
        return dict(remote)
    return dict(local)


def _merge_presence(
    local: dict[str, dict[str, Any]],
    remote: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    merged = dict(local)
    for k, rec in remote.items():
        cur = merged.get(k)
        if cur is None or str(rec.get("last_seen") or "") > str(cur.get("last_seen") or ""):
            merged[k] = rec
    return merged


def _merge_messages(
    local: list[dict[str, Any]],
    remote: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    by_id: dict[str, dict[str, Any]] = {}
    for m in local + remote:
        mid = str(m.get("id") or "")
        if mid and mid not in by_id:
            by_id[mid] = m
    ordered = sorted(by_id.values(), key=lambda m: (str(m.get("ts") or ""), str(m.get("id") or "")))
    return ordered[-MAX_BOARD_MESSAGES:]


def _merge_reservations(
    local: dict[str, dict[str, Any]],
    remote: dict[str, dict[str, Any]],
    *,
    now: datetime | None = None,
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Merge local and remote reservations, surfacing any offline duplicate or overlapping conflicts."""
    ref_now = now or _utc_now()
    merged = dict(local)
    conflicts: list[dict[str, Any]] = []
    seen_conflict_keys: set[tuple[str, str]] = set()

    for k, r_rec in remote.items():
        l_rec = merged.get(k)
        if l_rec is None:
            # Check cross-key active path overlap between remote and existing local reservations
            if r_rec.get("kind") == "path" and _is_reservation_active(r_rec, ref_now):
                for lk, existing in local.items():
                    if existing.get("kind") != "path" or not _is_reservation_active(existing, ref_now):
                        continue
                    if str(existing.get("agent") or "") == str(r_rec.get("agent") or ""):
                        continue
                    if paths_overlap(str(existing.get("resource") or ""), str(r_rec.get("resource") or "")):
                        pair = (min(lk, k), max(lk, k))
                        if pair not in seen_conflict_keys:
                            seen_conflict_keys.add(pair)
                            conflicts.append({
                                "type": "path_overlap",
                                "key": f"{lk} <-> {k}",
                                "kind": "path",
                                "resource": f"{existing.get('resource')} <-> {r_rec.get('resource')}",
                                "local_agent": existing.get("agent"),
                                "local_host": existing.get("host"),
                                "local_created_at": existing.get("created_at"),
                                "remote_agent": r_rec.get("agent"),
                                "remote_host": r_rec.get("host"),
                                "remote_created_at": r_rec.get("created_at"),
                                "winner": None,
                            })
            merged[k] = r_rec
            continue

        l_active = _is_reservation_active(l_rec, ref_now)
        r_active = _is_reservation_active(r_rec, ref_now)
        l_agent = str(l_rec.get("agent") or "")
        r_agent = str(r_rec.get("agent") or "")

        if l_active and r_active and l_agent and r_agent and l_agent != r_agent:
            # Deterministic earliest-claim winner (tie-break by agent name so all clones converge)
            l_rank = (str(l_rec.get("created_at") or "9999"), l_agent)
            r_rank = (str(r_rec.get("created_at") or "9999"), r_agent)
            winner_rec = l_rec if l_rank <= r_rank else r_rec
            merged[k] = winner_rec
            pair = (k, k)
            if pair not in seen_conflict_keys:
                seen_conflict_keys.add(pair)
                conflicts.append({
                    "type": "duplicate_reservation",
                    "key": k,
                    "kind": l_rec.get("kind") or r_rec.get("kind"),
                    "resource": l_rec.get("resource") or r_rec.get("resource"),
                    "local_agent": l_agent,
                    "local_host": l_rec.get("host"),
                    "local_created_at": l_rec.get("created_at"),
                    "remote_agent": r_agent,
                    "remote_host": r_rec.get("host"),
                    "remote_created_at": r_rec.get("created_at"),
                    "winner": winner_rec.get("agent"),
                })
        elif r_active and not l_active:
            merged[k] = r_rec
        elif str(r_rec.get("expires_at") or "") > str(l_rec.get("expires_at") or ""):
            merged[k] = r_rec

    return merged, conflicts


def _write_git_ref_snapshot(
    repo_root: Path,
    ref: str,
    sessions: dict[str, dict[str, Any]],
    messages: list[dict[str, Any]],
    reservations: dict[str, dict[str, Any]] | None = None,
    control: dict[str, Any] | None = None,
    parent_sha: str | None = None,
) -> str:
    res_map = reservations or {}
    ctrl_obj = control or _default_control_state()
    pres_bytes = (
        json.dumps({"schema_version": 1, "updated_at": _utc_iso(), "sessions": sessions}, indent=2, ensure_ascii=False)
        + "\n"
    ).encode("utf-8")
    msg_bytes = "".join(
        json.dumps(m, ensure_ascii=False, separators=(",", ":")) + "\n" for m in messages
    ).encode("utf-8")
    res_bytes = (
        json.dumps({"schema_version": 1, "updated_at": _utc_iso(), "reservations": res_map}, indent=2, ensure_ascii=False)
        + "\n"
    ).encode("utf-8")
    ctrl_bytes = (json.dumps(ctrl_obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8")

    b_pres = _git_plumbing(repo_root, ["hash-object", "-w", "--stdin"], stdin_bytes=pres_bytes)
    if b_pres.returncode != 0:
        raise RuntimeError(f"git hash-object presence failed: {b_pres.stderr.decode(errors='replace')}")
    b_msg = _git_plumbing(repo_root, ["hash-object", "-w", "--stdin"], stdin_bytes=msg_bytes)
    if b_msg.returncode != 0:
        raise RuntimeError(f"git hash-object messages failed: {b_msg.stderr.decode(errors='replace')}")
    b_res = _git_plumbing(repo_root, ["hash-object", "-w", "--stdin"], stdin_bytes=res_bytes)
    if b_res.returncode != 0:
        raise RuntimeError(f"git hash-object reservations failed: {b_res.stderr.decode(errors='replace')}")
    b_ctrl = _git_plumbing(repo_root, ["hash-object", "-w", "--stdin"], stdin_bytes=ctrl_bytes)
    if b_ctrl.returncode != 0:
        raise RuntimeError(f"git hash-object control failed: {b_ctrl.stderr.decode(errors='replace')}")

    pres_oid = b_pres.stdout.decode().strip()
    msg_oid = b_msg.stdout.decode().strip()
    res_oid = b_res.stdout.decode().strip()
    ctrl_oid = b_ctrl.stdout.decode().strip()
    tree_input = (
        f"100644 blob {ctrl_oid}\tcontrol.json\n"
        f"100644 blob {msg_oid}\tmessages.jsonl\n"
        f"100644 blob {pres_oid}\tpresence.json\n"
        f"100644 blob {res_oid}\treservations.json\n"
    ).encode("utf-8")
    t_proc = _git_plumbing(repo_root, ["mktree"], stdin_bytes=tree_input)
    if t_proc.returncode != 0:
        raise RuntimeError(f"git mktree failed: {t_proc.stderr.decode(errors='replace')}")
    tree_oid = t_proc.stdout.decode().strip()

    commit_args = [
        "commit-tree",
        tree_oid,
        "-m",
        f"eos(board): sync {len(sessions)} session(s), {len(messages)} message(s), {len(res_map)} reservation(s)",
    ]
    if parent_sha:
        commit_args[2:2] = ["-p", parent_sha]
    c_proc = _git_plumbing(repo_root, commit_args)
    if c_proc.returncode != 0:
        raise RuntimeError(f"git commit-tree failed: {c_proc.stderr.decode(errors='replace')}")
    commit_oid = c_proc.stdout.decode().strip()

    u_proc = _git_plumbing(repo_root, ["update-ref", ref, commit_oid])
    if u_proc.returncode != 0:
        raise RuntimeError(f"git update-ref failed: {u_proc.stderr.decode(errors='replace')}")
    return commit_oid


def sync_git_ref(
    repo_root: Path | str,
    *,
    remote: str = "origin",
    ref: str = DEFAULT_GIT_BOARD_REF,
    pull_only: bool = False,
    push_only: bool = False,
    transport: BoardTransport | None = None,
) -> dict[str, Any]:
    """Sync ``.eos-board/`` (presence, messages, reservations) via an isolated orphan Git ref.

    Never modifies ``main`` or any working tree. Retries once on non-fast-forward remote push race
    and surfaces any offline duplicate/overlapping reservation conflicts in ``reservation_conflicts``.
    """
    root = resolve_primary_repo_root(repo_root)
    remote_tracking = "refs/eos/_remote_board"
    fetched = False
    pushed = False
    commit_oid: str | None = None
    all_conflicts: list[dict[str, Any]] = []

    with board_lock(root) as bdir:
        local_sessions = _load_presence_unlocked(bdir)
        local_messages = _load_messages_unlocked(bdir)
        local_reservations = _load_reservations_unlocked(bdir)
        local_control = _load_control_unlocked(bdir)

        if transport is not None:
            t_sessions, t_messages = transport.pull_remote()
            if t_sessions:
                local_sessions = _merge_presence(local_sessions, t_sessions)
            if t_messages:
                local_messages = _merge_messages(local_messages, t_messages)

        for attempt in range(2):
            remote_sha: str | None = None
            if not push_only or attempt > 0:
                f_proc = _git_plumbing(root, ["fetch", "--force", remote, f"{ref}:{remote_tracking}"])
                if f_proc.returncode == 0:
                    fetched = True
                    rev = _git_plumbing(root, ["rev-parse", "--verify", remote_tracking])
                    if rev.returncode == 0:
                        remote_sha = rev.stdout.decode().strip()
                        r_sessions, r_messages, r_reservations, r_control = _read_git_ref_board(root, remote_tracking)
                        local_sessions = _merge_presence(local_sessions, r_sessions)
                        local_messages = _merge_messages(local_messages, r_messages)
                        local_reservations, conflicts = _merge_reservations(local_reservations, r_reservations)
                        local_control = _merge_control(local_control, r_control)
                        for c in conflicts:
                            if c not in all_conflicts:
                                all_conflicts.append(c)

            _save_presence_unlocked(bdir, local_sessions)
            _save_messages_unlocked(bdir, local_messages)
            _save_reservations_unlocked(bdir, local_reservations)
            _save_control_unlocked(bdir, local_control)

            if pull_only:
                break

            parent = remote_sha
            if parent is None:
                cur_ref = _git_plumbing(root, ["rev-parse", "--verify", ref])
                if cur_ref.returncode == 0:
                    parent = cur_ref.stdout.decode().strip()
            commit_oid = _write_git_ref_snapshot(
                root,
                ref,
                local_sessions,
                local_messages,
                local_reservations,
                local_control,
                parent_sha=parent,
            )
            p_proc = _git_plumbing(root, ["push", remote, f"{ref}:{ref}"])
            if p_proc.returncode == 0:
                pushed = True
                break
            if attempt == 1:
                raise RuntimeError(f"git push {remote} {ref} failed: {p_proc.stderr.decode(errors='replace').strip()}")

        return {
            "remote": remote,
            "ref": ref,
            "fetched": fetched,
            "pushed": pushed,
            "commit": commit_oid,
            "sessions": len(local_sessions),
            "messages": len(local_messages),
            "reservations": len(local_reservations),
            "paused": bool(local_control.get("paused")),
            "reservation_conflicts": all_conflicts,
        }
