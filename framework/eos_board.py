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
import functools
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
import eos_config
import eos_security

BOARD_DIR_NAME = ".eos-board"
DEFAULT_PRESENCE_TTL_SECONDS = 1800
DEFAULT_RESERVATION_TTL_SECONDS = 1800
DEFAULT_GIT_BOARD_REF = "refs/eos/board"
USER_REFS_PREFIX = "refs/eos/users/"
CONTROL_GIT_REF = "refs/eos/control"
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

# Anti-DoS, lock-safety & clock-skew constants (EPIC_002_SEC S1-02)
MAX_SYNC_BLOB_BYTES = 2 * 1024 * 1024
MAX_MESSAGE_BYTES = 2048
MAX_MESSAGES_PER_PEER = 100
MAX_RESERVATION_TTL_SECONDS = 7200
MAX_RESERVATIONS_PER_USER = 20
MAX_CLOCK_SKEW_SECONDS = 300
MAX_RESERVATION_AGE_DAYS = 7
WILDCARD_ALL_PATHS = frozenset({".", "*", "**", "./*", "/**", "./**", "/*", "/"})
GIT_NETWORK_TIMEOUT_SECONDS = 30


class BoardPolicyError(PermissionError, ValueError):
    """Raised when a board transport or policy violates local allowlist rules."""


class ReservationConflictError(ValueError):
    """Raised when a path or resource reservation collides with an active holder or card."""


class BoardPausedError(ValueError):
    """Raised when an owner emergency pause is active and new work/reservations are blocked."""


class HandleConflictError(RuntimeError):
    """Raised when registering or renaming a user handle collides with an existing handle or alias."""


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


def _clamp_dt(dt: datetime | None, now: datetime) -> datetime:
    if dt is None:
        return now
    max_allowed = now + timedelta(seconds=MAX_CLOCK_SKEW_SECONDS)
    return max_allowed if dt > max_allowed else dt


def _clamp_remote_ts(raw: Any, now: datetime) -> str:
    dt = _parse_iso(str(raw) if raw is not None else None)
    return _utc_iso(_clamp_dt(dt, now))


def _truncate_utf8(text: str, max_bytes: int = MAX_MESSAGE_BYTES) -> str:
    encoded = text.encode("utf-8")
    if len(encoded) <= max_bytes:
        return text
    return encoded[:max_bytes].decode("utf-8", errors="ignore")


def _is_wildcard_all_path(raw_path: str) -> bool:
    raw = str(raw_path or "").strip().replace("\\", "/")
    norm = normalize_owned_path(raw_path)
    return raw in WILDCARD_ALL_PATHS or norm in WILDCARD_ALL_PATHS


def _load_repo_cfg(repo_root: Path | None) -> dict[str, Any]:
    if repo_root is not None:
        cfg_file = Path(repo_root).expanduser().resolve() / "eos" / "eos_repo_config.yaml"
        if cfg_file.is_file():
            try:
                loaded = eos_config.yaml_safe_load(cfg_file.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    return loaded
            except (OSError, yaml.YAMLError):
                return {}
    if repo_root is None or os.environ.get(eos_config.CONFIG_ENV_VAR, "").strip():
        try:
            loaded = eos_config.load_config()
            return loaded if isinstance(loaded, dict) else {}
        except eos_config.EosConfigError:
            return {}
    return {}


def _configured_leader(repo_root: Path | None) -> str | None:
    cfg = _load_repo_cfg(repo_root)
    team = cfg.get("team")
    if not isinstance(team, dict):
        return None
    leader = str(team.get("leader") or "").strip()
    return leader or None


def _is_leader(repo_root: Path | None, *, user: str | None = None, agent: str | None = None) -> bool:
    leader = _configured_leader(repo_root)
    if not leader:
        return False
    cfg = _load_repo_cfg(repo_root)
    team_cfg = eos_config.load_team_config(cfg)
    leader_member = eos_config.find_team_member(team_cfg, handle=leader) or eos_config.find_team_member(
        team_cfg, uid=leader
    )
    leader_tokens = {leader.lower()}
    if leader_member is not None:
        for val in (
            leader_member.get("uid"),
            leader_member.get("handle"),
            *(leader_member.get("aliases") or []),
        ):
            s = str(val or "").strip().lower()
            if s:
                leader_tokens.add(s)
    candidates = {str(user or "").strip().lower(), str(agent or "").strip().lower()} - {""}
    return bool(leader_tokens & candidates)


def _is_broadcast_target(to: str | None) -> bool:
    target = str(to or "@all").strip().lstrip("@").lower()
    return target in ("", "all", "*", "everyone", "team")


def _resolve_allowed_signers_path(root: Path, team_cfg: dict[str, Any]) -> Path | None:
    raw = str(team_cfg.get("allowed_signers_file") or "eos/allowed_signers").strip()
    if not raw:
        return None
    resolved_root = root.expanduser().resolve()
    cand = Path(raw).expanduser()
    if not cand.is_absolute():
        cand = resolved_root / cand
    resolved = cand.resolve()
    if not resolved.is_relative_to(resolved_root):
        raise BoardPolicyError(f"team.allowed_signers_file {raw!r} resolves outside repo_root {resolved_root}")
    return resolved


def _file_sha256(path: Path | None) -> str:
    if path is None or not path.is_file():
        return ""
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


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


@functools.lru_cache(maxsize=128)
def _resolve_primary_repo_root_cached(resolved_base: str) -> Path:
    base = Path(resolved_base)
    # Fast path: primary Git checkouts have a .git directory; linked worktrees have a .git file.
    for p in (base, *base.parents):
        git_entry = p / ".git"
        if git_entry.is_dir():
            return p
        if git_entry.is_file():
            break
    else:
        return base
    try:
        proc = subprocess.run(
            ["git", "-C", str(base), "rev-parse", "--git-common-dir", "--show-toplevel"],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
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


def resolve_primary_repo_root(start: Path | str) -> Path:
    """Resolve the primary Git checkout root (collapsing linked worktrees via ``--git-common-dir``)."""
    base = Path(start).expanduser().resolve()
    if base.is_file():
        base = base.parent
    return _resolve_primary_repo_root_cached(str(base))


def clear_caches() -> None:
    """Clear path and user resolution caches (for tests or post-worktree-mutation calls)."""
    _resolve_primary_repo_root_cached.cache_clear()
    _current_user_cached.cache_clear()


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


def _users_path(bdir: Path) -> Path:
    return bdir / "users.json"


def _moderation_path(bdir: Path) -> Path:
    return bdir / "moderation.json"


def _verified_refs_path(bdir: Path) -> Path:
    return bdir / "verified_refs.json"


def _quarantine_dir(bdir: Path) -> Path:
    return bdir / "quarantine"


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


@functools.lru_cache(maxsize=32)
def _current_user_cached(resolved_root: str) -> str:
    try:
        proc = subprocess.run(
            ["git", "-C", resolved_root, "config", "user.name"],
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        return getpass.getuser()
    except Exception:  # noqa: BLE001
        return os.environ.get("USER") or "unknown"


def _current_user(repo_root: Path) -> str:
    return _current_user_cached(str(repo_root.resolve()))


def _current_host() -> str:
    try:
        return socket.gethostname().split(".", 1)[0] or "localhost"
    except Exception:  # noqa: BLE001
        return "localhost"


def _session_key(
    agent: str,
    host: str,
    session_id: str | None,
    user_handle: str | None = None,
) -> str:
    clean_user = str(user_handle or "").strip()
    clean_agent = str(agent or "").strip()
    clean_host = str(host or "").strip() or "localhost"
    clean_sid = str(session_id or "").strip()
    prefix = f"{clean_user}/{clean_agent}" if clean_user else clean_agent
    return f"{prefix}@{clean_host}" + (f":{clean_sid[:12]}" if clean_sid else "")


def parse_session_key(key: str) -> dict[str, str]:
    """Parse both ``user/agent@host:sid`` and legacy ``agent@host:sid`` session keys."""
    raw = str(key or "").strip()
    head, _, host_sid = raw.partition("@")
    if "/" in head:
        user_part, agent_part = head.split("/", 1)
    else:
        user_part, agent_part = "", head
    if ":" in host_sid:
        host_part, sid_part = host_sid.split(":", 1)
    else:
        host_part, sid_part = host_sid, ""
    return {
        "user": user_part,
        "agent": agent_part,
        "host": host_part,
        "session_id": sid_part,
    }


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


def _quarantine_corrupt_file(path: Path) -> Path | None:
    """Move a corrupt JSON/JSONL file aside to ``<name>.corrupt.<ts>`` before rewriting."""
    if not path.is_file():
        return None
    ts = _utc_now().strftime("%Y%m%dT%H%M%SZ")
    cand = path.with_name(f"{path.name}.corrupt.{ts}")
    idx = 0
    while cand.exists():
        idx += 1
        cand = path.with_name(f"{path.name}.corrupt.{ts}.{idx}")
    try:
        os.replace(path, cand)
        return cand
    except FileNotFoundError:
        return None


def _load_messages_unlocked(bdir: Path) -> list[dict[str, Any]]:
    path = _messages_path(bdir)
    if not path.is_file():
        return []
    out: list[dict[str, Any]] = []
    try:
        raw_text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    if not raw_text.strip():
        return []
    had_corrupt = False
    for line in raw_text.splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
        except json.JSONDecodeError:
            had_corrupt = True
            continue
        if isinstance(obj, dict) and obj.get("id"):
            out.append(obj)
        else:
            had_corrupt = True
    if had_corrupt:
        _quarantine_corrupt_file(path)
        if out:
            body = "".join(json.dumps(m, ensure_ascii=False, separators=(",", ":")) + "\n" for m in out)
            atomic_write_text(path, body, encoding="utf-8")
    return out


def _default_control_state() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "control_id": "",
        "pause_epoch": 0,
        "supersedes_control_id": "",
        "authority_rank": 0,
        "paused": False,
        "corrupted": False,
        "verified_sig": False,
        "reason": "",
        "paused_by": "",
        "paused_at": None,
        "resumed_by": "",
        "resumed_at": None,
        "resume_message": "",
        "updated_at": None,
    }


def _fail_closed_control_state(reason: str) -> dict[str, Any]:
    now_str = _utc_iso()
    state = _default_control_state()
    state.update({
        "control_id": f"CTRL-CORRUPT-{_utc_now().strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}",
        "authority_rank": eos_config.ROLE_AUTHORITY_RANK["leader"],
        "paused": True,
        "corrupted": True,
        "reason": reason,
        "paused_by": "system",
        "paused_at": now_str,
        "updated_at": now_str,
    })
    return state


def _load_control_unlocked(bdir: Path) -> dict[str, Any]:
    base = _default_control_state()
    path = _control_path(bdir)
    if not path.is_file():
        return base
    try:
        raw_text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return _fail_closed_control_state(f"Unreadable control.json ({exc}); fail-closed pause active")
    if not raw_text.strip():
        return base
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        _quarantine_corrupt_file(path)
        fail_closed = _fail_closed_control_state(
            f"Corrupt control.json quarantined ({exc}); fail-closed pause active"
        )
        _save_control_unlocked(bdir, fail_closed)
        return fail_closed
    if not isinstance(data, dict):
        _quarantine_corrupt_file(path)
        fail_closed = _fail_closed_control_state(
            f"Non-object control.json ({type(data).__name__}) quarantined; fail-closed pause active"
        )
        _save_control_unlocked(bdir, fail_closed)
        return fail_closed
    out = dict(base)
    out.update({k: data[k] for k in base if k in data})
    out["paused"] = bool(out.get("paused"))
    out["corrupted"] = bool(out.get("corrupted"))
    out["verified_sig"] = bool(out.get("verified_sig"))
    return out


def _save_control_unlocked(bdir: Path, control: dict[str, Any]) -> None:
    payload = _default_control_state()
    payload.update({k: control[k] for k in payload if k in control})
    payload["paused"] = bool(payload.get("paused"))
    payload["corrupted"] = bool(payload.get("corrupted"))
    payload["verified_sig"] = bool(payload.get("verified_sig"))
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


# ---------------------------------------------------------------------------
# Multi-user handle registry (.eos-board/users.json) & moderation queue
# ---------------------------------------------------------------------------


def _load_user_registry_unlocked(bdir: Path) -> dict[str, Any]:
    path = _users_path(bdir)
    empty: dict[str, Any] = {"schema_version": 1, "updated_at": None, "users": {}}
    if not path.is_file():
        return empty
    try:
        raw_text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return empty
    if not raw_text.strip():
        return empty
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError:
        _quarantine_corrupt_file(path)
        return empty
    if not isinstance(data, dict) or not isinstance(data.get("users"), dict):
        _quarantine_corrupt_file(path)
        return empty
    users = {str(k): dict(v) for k, v in data["users"].items() if isinstance(v, dict)}
    return {
        "schema_version": int(data.get("schema_version") or 1),
        "updated_at": data.get("updated_at"),
        "users": users,
    }


def _save_user_registry_unlocked(bdir: Path, reg: dict[str, Any]) -> None:
    payload = {
        "schema_version": int(reg.get("schema_version") or 1),
        "updated_at": _utc_iso(),
        "users": reg.get("users") if isinstance(reg.get("users"), dict) else {},
    }
    atomic_write_json(_users_path(bdir), payload, indent=2, ensure_ascii=False)


def load_user_registry(repo_root: Path | str) -> dict[str, Any]:
    """Load ``.eos-board/users.json`` handle registry."""
    root = resolve_primary_repo_root(repo_root)
    bdir = board_dir(root)
    return _load_user_registry_unlocked(bdir)


def _find_registry_user(
    reg: dict[str, Any],
    *,
    uid: str = "",
    handle: str = "",
) -> dict[str, Any] | None:
    users = reg.get("users") if isinstance(reg.get("users"), dict) else {}
    q_uid = str(uid or "").strip().lower()
    q_handle = str(handle or "").strip().lower()
    if q_uid:
        for rec_uid, rec in users.items():
            if not isinstance(rec, dict):
                continue
            if str(rec.get("uid") or rec_uid).strip().lower() == q_uid:
                return dict(rec)
    if q_handle:
        for rec in users.values():
            if not isinstance(rec, dict):
                continue
            if str(rec.get("handle") or "").strip().lower() == q_handle:
                return dict(rec)
        for rec in users.values():
            if not isinstance(rec, dict):
                continue
            aliases = [str(a or "").strip().lower() for a in (rec.get("aliases") or [])]
            prev = [str(p or "").strip().lower() for p in (rec.get("previous_handles") or [])]
            if q_handle in aliases or q_handle in prev:
                return dict(rec)
    return None


def _check_handle_collisions(
    handle: str,
    *,
    self_uid: str,
    reg_users: dict[str, dict[str, Any]],
    team_cfg: dict[str, Any],
) -> None:
    norm = handle.strip().lower()
    for rec_uid, rec in reg_users.items():
        cur_uid = str(rec.get("uid") or rec_uid).strip()
        if self_uid and cur_uid == self_uid:
            continue
        taken = {
            str(rec.get("handle") or "").strip().lower(),
            *(str(a or "").strip().lower() for a in (rec.get("aliases") or [])),
            *(str(p or "").strip().lower() for p in (rec.get("previous_handles") or [])),
        } - {""}
        if norm in taken:
            raise HandleConflictError(
                f"Handle {handle!r} collides with existing registered user {cur_uid!r}"
            )
    for member in team_cfg.get("members") or []:
        if not isinstance(member, dict):
            continue
        m_uid = str(member.get("uid") or "").strip()
        if self_uid and m_uid and m_uid == self_uid:
            continue
        taken = {
            str(member.get("handle") or "").strip().lower(),
            *(str(a or "").strip().lower() for a in (member.get("aliases") or [])),
        } - {""}
        if norm in taken:
            raise HandleConflictError(
                f"Handle {handle!r} collides with configured team.members entry {m_uid or member.get('handle')!r}"
            )


def register_user_handle(
    repo_root: Path | str,
    handle: str,
    *,
    uid: str = "",
    display_name: str = "",
    role: str = "member",
) -> dict[str, Any]:
    """Register a unique validated user handle in ``.eos-board/users.json``."""
    valid_handle = eos_config.validate_handle(handle)
    clean_role = str(role or "member").strip().lower()
    if clean_role not in eos_config.VALID_TEAM_ROLES:
        raise ValueError(f"role must be one of {', '.join(eos_config.VALID_TEAM_ROLES)}")
    clean_uid = str(uid or "").strip() or valid_handle
    clean_display = str(display_name or "").strip() or valid_handle
    root = resolve_primary_repo_root(repo_root)
    team_cfg = eos_config.load_team_config(_load_repo_cfg(root))

    with board_lock(root) as bdir:
        reg = _load_user_registry_unlocked(bdir)
        users = reg["users"]
        if clean_uid in users:
            raise HandleConflictError(
                f"User uid {clean_uid!r} is already registered (handle={users[clean_uid].get('handle')!r})"
            )
        _check_handle_collisions(valid_handle, self_uid=clean_uid, reg_users=users, team_cfg=team_cfg)
        now_str = _utc_iso()
        record: dict[str, Any] = {
            "uid": clean_uid,
            "handle": valid_handle,
            "display_name": clean_display,
            "role": clean_role,
            "aliases": [],
            "previous_handles": [],
            "created_at": now_str,
            "updated_at": now_str,
        }
        users[clean_uid] = record
        _save_user_registry_unlocked(bdir, reg)
        return dict(record)


def rename_user_handle(repo_root: Path | str, uid: str, new_handle: str) -> dict[str, Any]:
    """Rename a user's active handle in ``.eos-board/users.json``, preserving ``previous_handles`` and ``aliases``."""
    clean_uid = str(uid or "").strip()
    if not clean_uid:
        raise ValueError("uid is required for rename_user_handle")
    valid_new = eos_config.validate_handle(new_handle)
    root = resolve_primary_repo_root(repo_root)
    team_cfg = eos_config.load_team_config(_load_repo_cfg(root))

    with board_lock(root) as bdir:
        reg = _load_user_registry_unlocked(bdir)
        users = reg["users"]
        if clean_uid not in users:
            raise ValueError(f"Unknown user uid {clean_uid!r}")
        _check_handle_collisions(valid_new, self_uid=clean_uid, reg_users=users, team_cfg=team_cfg)
        rec = dict(users[clean_uid])
        old_handle = str(rec.get("handle") or "").strip()
        aliases = [str(a).strip() for a in (rec.get("aliases") or []) if str(a).strip()]
        prev_handles = [str(p).strip() for p in (rec.get("previous_handles") or []) if str(p).strip()]
        if old_handle and old_handle != valid_new:
            if old_handle not in prev_handles:
                prev_handles.append(old_handle)
            if old_handle not in aliases:
                aliases.append(old_handle)
        rec["handle"] = valid_new
        rec["aliases"] = aliases
        rec["previous_handles"] = prev_handles
        rec["updated_at"] = _utc_iso()
        users[clean_uid] = rec
        _save_user_registry_unlocked(bdir, reg)
        return dict(rec)


def _resolve_user_record_unlocked(
    bdir: Path,
    root: Path,
    *,
    uid: str = "",
    handle: str = "",
    team_cfg: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    eff_team = team_cfg if team_cfg is not None else eos_config.load_team_config(_load_repo_cfg(root))
    reg = _load_user_registry_unlocked(bdir)
    reg_rec = _find_registry_user(reg, uid=uid, handle=handle)
    team_rec = eos_config.find_team_member(eff_team, uid=uid, handle=handle) if eff_team.get("members") else None
    if reg_rec is not None and team_rec is not None:
        merged = dict(reg_rec)
        merged["role"] = team_rec.get("role") or merged.get("role") or "member"
        merged_aliases = list(dict.fromkeys([*(reg_rec.get("aliases") or []), *(team_rec.get("aliases") or [])]))
        merged["aliases"] = merged_aliases
        return merged
    return reg_rec or team_rec


def _resolve_cursor_identity(
    bdir: Path,
    root: Path,
    *,
    agent: str,
    user: str | None = None,
    uid: str | None = None,
) -> tuple[str, str | None, set[str]]:
    """Return ``(cursor_key, resolved_uid, target_match_tokens)``."""
    clean_agent = str(agent or "").strip()
    clean_user = str(user or "").strip()
    clean_uid = str(uid or "").strip()
    team_cfg = eos_config.load_team_config(_load_repo_cfg(root))
    rec = None
    if clean_uid:
        rec = _resolve_user_record_unlocked(bdir, root, uid=clean_uid, team_cfg=team_cfg)
    if rec is None and clean_user:
        rec = _resolve_user_record_unlocked(bdir, root, handle=clean_user, team_cfg=team_cfg)
    if rec is None and clean_agent:
        rec = _resolve_user_record_unlocked(bdir, root, uid=clean_agent, handle=clean_agent, team_cfg=team_cfg)

    resolved_uid = str((rec or {}).get("uid") or clean_uid or "").strip() or None
    tokens: set[str] = set()
    if clean_agent:
        tokens.add(clean_agent.lstrip("@").lower())
    if clean_user:
        tokens.add(clean_user.lstrip("@").lower())
    if rec is not None:
        for val in (
            rec.get("uid"),
            rec.get("handle"),
            *(rec.get("aliases") or []),
            *(rec.get("previous_handles") or []),
        ):
            s = str(val or "").strip().lower()
            if s:
                tokens.add(s)

    if resolved_uid:
        return resolved_uid, resolved_uid, tokens
    return clean_agent, None, tokens


def _load_moderation_unlocked(bdir: Path) -> dict[str, Any]:
    path = _moderation_path(bdir)
    empty: dict[str, Any] = {"schema_version": 1, "updated_at": None, "items": {}}
    if not path.is_file():
        return empty
    try:
        raw_text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return empty
    if not raw_text.strip():
        return empty
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError:
        _quarantine_corrupt_file(path)
        return empty
    if not isinstance(data, dict) or not isinstance(data.get("items"), dict):
        _quarantine_corrupt_file(path)
        return empty
    items = {str(k): dict(v) for k, v in data["items"].items() if isinstance(v, dict)}
    return {
        "schema_version": int(data.get("schema_version") or 1),
        "updated_at": data.get("updated_at"),
        "items": items,
    }


def _save_moderation_unlocked(bdir: Path, data: dict[str, Any]) -> None:
    payload = {
        "schema_version": int(data.get("schema_version") or 1),
        "updated_at": _utc_iso(),
        "items": data.get("items") if isinstance(data.get("items"), dict) else {},
    }
    atomic_write_json(_moderation_path(bdir), payload, indent=2, ensure_ascii=False)


def load_moderation_queue(repo_root: Path | str) -> dict[str, Any]:
    """Load ``.eos-board/moderation.json``."""
    root = resolve_primary_repo_root(repo_root)
    return _load_moderation_unlocked(board_dir(root))


def list_moderation_queue(repo_root: Path | str, *, status: str | None = None) -> list[dict[str, Any]]:
    """Return moderation queue items sorted newest-first, optionally filtered by ``approval_state``."""
    data = load_moderation_queue(repo_root)
    items = [dict(v) for v in (data.get("items") or {}).values() if isinstance(v, dict)]
    if status is not None and str(status).strip():
        want = str(status).strip().lower()
        items = [it for it in items if str(it.get("approval_state") or "").strip().lower() == want]
    items.sort(key=lambda it: (str(it.get("ts") or ""), str(it.get("id") or "")))
    return items


def _require_moderation_leader(root: Path, by_handle: str) -> str:
    clean_by = str(by_handle or "").strip()
    if not clean_by:
        raise BoardPolicyError("by_handle is required for moderation actions")
    cfg = _load_repo_cfg(root)
    team_cfg = eos_config.load_team_config(cfg)
    if team_cfg["mode"] != "multi_user":
        return clean_by
    member = eos_config.find_team_member(team_cfg, handle=clean_by) or eos_config.find_team_member(
        team_cfg, uid=clean_by
    )
    role = str((member or {}).get("role") or "unknown").strip().lower()
    if not eos_config.can_approve_moderation(role):
        raise BoardPolicyError(
            f"Only team leader may approve or reject moderated messages (got {clean_by!r}, role={role!r})"
        )
    return str((member or {}).get("handle") or clean_by)


def approve_moderation_item(
    repo_root: Path | str,
    item_id: str,
    *,
    by_handle: str,
    edited_message: str | None = None,
) -> dict[str, Any]:
    """Approve a ``pending_moderation`` item (Leader only) and promote it to live ``messages.jsonl``."""
    clean_id = str(item_id or "").strip()
    if not clean_id:
        raise ValueError("item_id is required")
    root = resolve_primary_repo_root(repo_root)
    leader_handle = _require_moderation_leader(root, by_handle)
    now_str = _utc_iso()

    with board_lock(root) as bdir:
        mod_data = _load_moderation_unlocked(bdir)
        items = mod_data["items"]
        if clean_id not in items:
            raise ValueError(f"Moderation item {clean_id!r} not found")
        item = dict(items[clean_id])
        if item.get("approval_state") == "rejected":
            raise ValueError(f"Moderation item {clean_id!r} was already rejected")
        if edited_message is not None:
            clean_edit = _truncate_utf8(str(edited_message).strip(), MAX_MESSAGE_BYTES)
            if not clean_edit:
                raise ValueError("edited_message must not be empty")
            item["message"] = clean_edit
        item["approval_state"] = "approved"
        item["approved_by"] = leader_handle
        item["approved_at"] = now_str
        items[clean_id] = item
        _save_moderation_unlocked(bdir, mod_data)

        live_entry = {
            k: v
            for k, v in item.items()
            if k not in ("item_id", "rejected_by", "rejected_at", "rejection_reason")
        }
        live_entry["id"] = str(live_entry.get("id") or clean_id)
        live_entry["approval_state"] = "approved"
        live_entry["approved_by"] = leader_handle
        live_entry["approved_at"] = now_str

        messages = _load_messages_unlocked(bdir)
        idx = next((i for i, m in enumerate(messages) if m.get("id") == live_entry["id"]), None)
        if idx is None:
            messages.append(live_entry)
        else:
            messages[idx] = live_entry
        _save_messages_unlocked(bdir, messages)
        return dict(live_entry)


def reject_moderation_item(
    repo_root: Path | str,
    item_id: str,
    *,
    by_handle: str,
    reason: str = "",
) -> dict[str, Any]:
    """Reject a ``pending_moderation`` item (Leader only) without promoting it to live messages."""
    clean_id = str(item_id or "").strip()
    if not clean_id:
        raise ValueError("item_id is required")
    root = resolve_primary_repo_root(repo_root)
    leader_handle = _require_moderation_leader(root, by_handle)
    now_str = _utc_iso()

    with board_lock(root) as bdir:
        mod_data = _load_moderation_unlocked(bdir)
        items = mod_data["items"]
        if clean_id not in items:
            raise ValueError(f"Moderation item {clean_id!r} not found")
        item = dict(items[clean_id])
        item["approval_state"] = "rejected"
        item["rejected_by"] = leader_handle
        item["rejected_at"] = now_str
        item["rejection_reason"] = str(reason or "").strip()
        items[clean_id] = item
        _save_moderation_unlocked(bdir, mod_data)
        return dict(item)


def _load_verified_refs_unlocked(bdir: Path) -> dict[str, Any]:
    path = _verified_refs_path(bdir)
    empty: dict[str, Any] = {"schema_version": 1, "updated_at": None, "refs": {}}
    if not path.is_file():
        return empty
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return empty
    if not isinstance(data, dict) or not isinstance(data.get("refs"), dict):
        return empty
    refs = {str(k): dict(v) for k, v in data["refs"].items() if isinstance(v, dict)}
    return {
        "schema_version": int(data.get("schema_version") or 1),
        "updated_at": data.get("updated_at"),
        "refs": refs,
    }


def _save_verified_refs_unlocked(bdir: Path, data: dict[str, Any]) -> None:
    payload = {
        "schema_version": int(data.get("schema_version") or 1),
        "updated_at": _utc_iso(),
        "refs": data.get("refs") if isinstance(data.get("refs"), dict) else {},
    }
    atomic_write_json(_verified_refs_path(bdir), payload, indent=2, ensure_ascii=False)


def _write_quarantine_records_unlocked(bdir: Path, records: list[dict[str, Any]]) -> Path | None:
    if not records:
        return None
    qdir = _quarantine_dir(bdir)
    qdir.mkdir(parents=True, exist_ok=True)
    ts = _utc_now().strftime("%Y%m%dT%H%M%SZ")
    out_path = qdir / f"quarantine-{ts}-{secrets.token_hex(3)}.json"
    atomic_write_json(
        out_path,
        {"quarantined_at": _utc_iso(), "count": len(records), "records": records},
        indent=2,
        ensure_ascii=False,
    )
    return out_path


def _load_reservations_unlocked(bdir: Path) -> dict[str, dict[str, Any]]:
    path = _reservations_path(bdir)
    if not path.is_file():
        return {}
    try:
        raw_text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    if not raw_text.strip():
        return {}
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError:
        _quarantine_corrupt_file(path)
        return {}
    raw = data.get("reservations") if isinstance(data, dict) else None
    if not isinstance(raw, dict):
        _quarantine_corrupt_file(path)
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
    """Instantiate configured transport adapter (defaults to local no-op ``BoardTransport``).

    Permits only built-in transports (``""``, ``"local"``, ``"git_ref"``) unless the exact
    ``module:Class`` spec is explicitly allowlisted in local policy
    (``<repo_root>/.eos-local/policy.json`` or ``~/.eos/local_policy.json``).
    """
    root = resolve_primary_repo_root(repo_root)
    cfg = board_cfg if isinstance(board_cfg, dict) else {}
    spec = str(cfg.get("transport") or "local").strip()
    if spec in ("", "local", "git_ref"):
        return BoardTransport(root, cfg)
    if ":" not in spec:
        raise ValueError(f"Invalid board.transport {spec!r}; use 'local', 'git_ref', or 'module.path:ClassName'")
    policy = eos_config.load_local_policy(root)
    allowed_transports = policy.get("allowed_transports") or []
    if spec not in allowed_transports:
        raise BoardPolicyError(
            f"Refusing unallowlisted board.transport {spec!r}; "
            f"add {spec!r} to allowed_transports in .eos-local/policy.json or ~/.eos/local_policy.json to enable it."
        )
    mod_name, cls_name = spec.split(":", 1)
    mod = importlib.import_module(mod_name)
    cls = getattr(mod, cls_name)
    instance = cls(root, cfg)
    return instance


# ---------------------------------------------------------------------------
# Phase 1: Presence, posting, reading, acking, and auto-quiet peer surfacing
# ---------------------------------------------------------------------------


def _upsert_presence_unlocked(
    bdir: Path,
    *,
    clean_agent: str,
    status: str = "active",
    norm_role: str | None = None,
    tool: str | None = None,
    eff_sid: str | None = None,
    eff_user: str = "",
    eff_uid: str = "",
    eff_host: str = "localhost",
    epic: str | None = None,
    card: str | None = None,
    owns_paths: list[str] | None = None,
    worktree: str | None = None,
    branch: str | None = None,
    note: str | None = None,
) -> dict[str, Any]:
    key = _session_key(clean_agent, eff_host, eff_sid, user_handle=eff_user)
    now_str = _utc_iso()
    sessions = _load_presence_unlocked(bdir)
    # If the same user/agent@host previously recorded without a session_id or user prefix, update cleanly
    existing = sessions.get(key)
    if existing is None:
        for k, rec in list(sessions.items()):
            rec_user = str(rec.get("user") or "").strip()
            if (
                rec.get("agent") == clean_agent
                and rec.get("host") == eff_host
                and (not eff_user or rec_user in (eff_user, ""))
            ):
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
        "uid": eff_uid or str((existing or {}).get("uid") or "").strip(),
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
    if not record["uid"]:
        record.pop("uid", None)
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
    return record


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
    verify_claim: bool = False,
    verify_not_paused: bool = False,
    verify_path_reservations: bool = False,
    allow_overlap: bool = False,
) -> dict[str, Any]:
    """Upsert an agent session's presence record atomically under ``board_lock``.

    When ``verify_claim`` (or ``verify_not_paused`` / ``verify_path_reservations``) is set for an
    ``active`` claim, linearizably re-checks pause state and active path reservations under
    ``board_lock`` before recording presence so ``epic.py`` can roll back lost races without
    nesting ``epic_lock`` and ``board_lock``.
    """
    clean_agent = str(agent or "").strip()
    if not clean_agent:
        raise ValueError("agent is required for board presence")
    norm_role = _normalize_role(role)
    root = resolve_primary_repo_root(repo_root)
    eff_host = (host or "").strip() or _current_host()
    eff_sid = (session_id or "").strip() or None
    check_pause = bool(verify_claim or verify_not_paused)
    check_paths = bool((verify_claim or verify_path_reservations) and not allow_overlap)

    with board_lock(root) as bdir:
        eff_user, eff_uid, _, _ = _resolve_actor_identity_for_write(
            root, bdir, user=user, uid=None, fallback_agent=clean_agent
        )
        if status == "active":
            if check_pause:
                ctrl = _load_control_unlocked(bdir)
                if ctrl.get("paused"):
                    _raise_if_paused(ctrl, action=f"claim {card}" if card else "claim new work")
            if check_paths and owns_paths:
                norm_owns = normalize_owned_paths(owns_paths)
                if norm_owns:
                    now = _utc_now()
                    reservations = _load_reservations_unlocked(bdir)
                    for req in norm_owns:
                        for k, rec in reservations.items():
                            if rec.get("kind") != "path" or not _is_reservation_active(rec, now):
                                continue
                            holder = str(rec.get("agent") or "")
                            if holder == clean_agent:
                                continue
                            other_path = str(rec.get("resource") or "")
                            if paths_overlap(req, other_path):
                                raise ReservationConflictError(
                                    f"Path {req!r} overlaps active reservation {k} "
                                    f"(held by {holder}, expires {rec.get('expires_at')})."
                                )
        record = _upsert_presence_unlocked(
            bdir,
            clean_agent=clean_agent,
            status=status,
            norm_role=norm_role,
            tool=tool,
            eff_sid=eff_sid,
            eff_user=eff_user,
            eff_uid=eff_uid,
            eff_host=eff_host,
            epic=epic,
            card=card,
            owns_paths=owns_paths,
            worktree=worktree,
            branch=branch,
            note=note,
        )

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


def _resolve_actor_identity_for_write(
    root: Path,
    bdir: Path,
    *,
    user: str | None,
    uid: str | None,
    fallback_agent: str = "",
) -> tuple[str, str, str, dict[str, Any]]:
    """Return ``(handle, uid, team_role, team_cfg)`` for write-time policy checks."""
    cfg = _load_repo_cfg(root)
    team_cfg = eos_config.load_team_config(cfg)
    if team_cfg["mode"] != "multi_user":
        eff_user = (user or "").strip() or _current_user(root)
        eff_uid = (uid or "").strip()
        if not eff_uid:
            reg = _load_user_registry_unlocked(bdir)
            rec = _find_registry_user(reg, handle=eff_user) or (
                _find_registry_user(reg, handle=fallback_agent) if fallback_agent else None
            )
            if rec is not None:
                eff_uid = str(rec.get("uid") or "").strip()
        return eff_user, eff_uid, "leader", team_cfg

    clean_user = str(user or "").strip()
    clean_uid = str(uid or "").strip()
    if clean_user or clean_uid:
        member = (
            eos_config.find_team_member(team_cfg, uid=clean_uid, handle=clean_user)
            if team_cfg.get("members")
            else None
        )
        if member is not None:
            return member["handle"], member["uid"], member["role"], team_cfg
        if not team_cfg.get("members"):
            reg = _load_user_registry_unlocked(bdir)
            rec = _find_registry_user(reg, uid=clean_uid, handle=clean_user)
            if rec is not None:
                return str(rec["handle"]), str(rec["uid"]), str(rec.get("role") or "member"), team_cfg
        return clean_user or clean_uid, clean_uid, "unknown", team_cfg

    ident = eos_config.resolve_local_identity(root, cfg)
    return (
        str(ident.get("handle") or "").strip(),
        str(ident.get("uid") or "").strip(),
        str(ident.get("role") or "unknown").strip().lower(),
        team_cfg,
    )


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
    uid: str | None = None,
    host: str | None = None,
    epic: str | None = None,
    card: str | None = None,
    paths: list[str] | None = None,
    presence_status: str | None = None,
    update_presence: bool = True,
    transport: BoardTransport | None = None,
) -> dict[str, Any]:
    """Append a cross-session message atomically (enforcing messaging policy & moderation queue)."""
    clean_from = str(from_agent or "").strip()
    clean_msg = _truncate_utf8(str(message or "").strip(), MAX_MESSAGE_BYTES)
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
    eff_sid = (session_id or "").strip() or None
    now = _utc_now()
    msg_id = f"MSG-{now.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}"

    # Do not register human Dashboard posters as active agent sessions, and never
    # accidentally re-activate an already-released agent posting a final handoff note.
    is_human_dashboard = (str(tool or "").strip().lower() == "dashboard") or (clean_from.lower() == "owner")
    presence_record: dict[str, Any] | None = None
    with board_lock(root) as bdir:
        eff_user, eff_uid, team_role, team_cfg = _resolve_actor_identity_for_write(
            root, bdir, user=user, uid=uid, fallback_agent=clean_from
        )
        decision = "approved"
        if team_cfg["mode"] == "multi_user":
            policy = str(team_cfg.get("messaging_policy") or "all_authorized").strip().lower()
            is_bcast = _is_broadcast_target(clean_to)
            decision = eos_config.evaluate_messaging_policy(team_role, policy, is_broadcast=is_bcast)
            if decision == "denied":
                raise BoardPolicyError(
                    f"Messaging policy {policy!r} denies {eff_user or clean_from!r} "
                    f"(role={team_role!r}, to={clean_to!r})."
                )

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
        if eff_uid:
            entry["from_uid"] = eff_uid

        if decision == "pending_moderation":
            mod_data = _load_moderation_unlocked(bdir)
            mod_item = dict(entry)
            mod_item["item_id"] = msg_id
            mod_item["approval_state"] = "pending_moderation"
            mod_item["approved_by"] = None
            mod_item["approved_at"] = None
            mod_item["rejected_by"] = None
            mod_item["rejected_at"] = None
            mod_item["rejection_reason"] = ""
            mod_data["items"][msg_id] = mod_item
            _save_moderation_unlocked(bdir, mod_data)
            return dict(mod_item)

        if team_cfg["mode"] == "multi_user":
            entry["approval_state"] = "approved"
            if team_role == "leader":
                entry["approved_by"] = eff_user

        messages.append(entry)
        _save_messages_unlocked(bdir, messages)

        if update_presence and not is_human_dashboard:
            sessions = _load_presence_unlocked(bdir)
            existing_status = ""
            for rec in sessions.values():
                rec_user = str(rec.get("user") or "").strip()
                if rec.get("agent") == clean_from and rec.get("host") == eff_host and (not eff_user or rec_user in (eff_user, "")):
                    existing_status = str(rec.get("status") or "")
                    break
            eff_status = (presence_status or "").strip().lower()
            if not eff_status:
                if existing_status == "released" and norm_kind in ("handoff", "note"):
                    eff_status = "released"
                else:
                    eff_status = "active"
            if eff_status not in ("active", "released", "offline"):
                eff_status = "active"
            presence_record = _upsert_presence_unlocked(
                bdir,
                clean_agent=clean_from,
                status=eff_status,
                norm_role=norm_role,
                tool=tool,
                eff_sid=eff_sid,
                eff_user=eff_user,
                eff_uid=eff_uid,
                eff_host=eff_host,
                epic=epic,
                card=card if eff_status == "active" else None,
                owns_paths=(paths if paths else None) if eff_status == "active" else [],
                note=clean_msg[:180] if eff_status == "released" else None,
            )

    if transport is not None:
        if presence_record is not None:
            transport.on_presence_updated(presence_record)
        transport.on_message_posted(entry)
    return entry


def _message_targets_agent(
    msg: dict[str, Any],
    agent: str | None,
    *,
    alias_tokens: set[str] | None = None,
) -> bool:
    if not agent:
        return True
    target = str(msg.get("to") or "@all").strip().lstrip("@").lower()
    if target in ("all", "*"):
        return True
    if alias_tokens and target in alias_tokens:
        return True
    return target == agent.strip().lstrip("@").lower()


def _resolve_read_security_ctx(
    root: Path,
    *,
    local_handle: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any], str, tuple[str, ...]]:
    cfg = _load_repo_cfg(root)
    team_cfg = eos_config.load_team_config(cfg)
    protected_paths = eos_config.get_protected_paths(cfg)
    if local_handle is not None and str(local_handle).strip():
        eff_local = str(local_handle).strip()
    elif team_cfg["mode"] == "multi_user":
        ident = eos_config.resolve_local_identity(root, cfg)
        eff_local = str(ident.get("handle") or "").strip()
    else:
        eff_local = "owner"
    return cfg, team_cfg, eff_local, protected_paths


def _enrich_message_for_read(
    msg: dict[str, Any],
    *,
    team_cfg: dict[str, Any],
    local_handle: str,
    protected_paths: tuple[str, ...],
    fence: bool = True,
) -> dict[str, Any]:
    out = dict(msg)
    out.pop("trust_tier", None)
    author = str(msg.get("from_user") or msg.get("user") or msg.get("from_agent") or "").strip()
    tier = eos_security.compute_trust_tier(
        author or None,
        local_handle or None,
        team_cfg,
        verified_sig=bool(msg.get("verified_sig", False)),
    )
    out["trust_tier"] = tier
    raw_msg = str(msg.get("message") or "")
    if tier != "local_self":
        paths = msg.get("paths") if isinstance(msg.get("paths"), list) else None
        warnings = eos_security.scan_suspicious_content(
            raw_msg,
            paths=[str(p) for p in paths] if paths else None,
            protected_paths=protected_paths,
        )
        if warnings:
            out["security_warnings"] = warnings
        if fence:
            fenced = eos_security.fence_untrusted(
                raw_msg,
                kind="peer_content",
                author=author,
                trust_tier=tier,
            )
            out["raw_message"] = raw_msg
            out["formatted_message"] = fenced
            out["message"] = fenced
    return out


def _is_msg_before_cursor(
    msg: dict[str, Any],
    idx: int,
    *,
    cursor_ts: str | None,
    cursor_id: str | None,
    cursor_idx: int | None,
) -> bool:
    if cursor_idx is not None:
        return idx <= cursor_idx
    if not cursor_ts:
        return False
    ts = str(msg.get("ts") or "")
    mid = str(msg.get("id") or "")
    return ts < cursor_ts or (ts == cursor_ts and bool(cursor_id) and mid <= cursor_id)


def _is_own_message(
    msg: dict[str, Any],
    *,
    for_agent: str,
    resolved_uid: str | None,
    alias_tokens: set[str],
) -> bool:
    if str(msg.get("from_agent") or "").strip() == for_agent.strip():
        return True
    if resolved_uid and str(msg.get("from_uid") or "").strip() == resolved_uid:
        return True
    from_user = str(msg.get("from_user") or "").strip().lower()
    return bool(resolved_uid and from_user and from_user in alias_tokens)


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
    user: str | None = None,
    uid: str | None = None,
    local_handle: str | None = None,
    fence: bool = True,
) -> list[dict[str, Any]]:
    """Read board messages (active or a specific archive), computing local trust tiers and fencing peer content."""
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
    cursor_idx: int | None = None
    resolved_uid: str | None = None
    alias_tokens: set[str] = set()
    if for_agent:
        cursor_key, resolved_uid, alias_tokens = _resolve_cursor_identity(
            bdir, root, agent=for_agent, user=user, uid=uid
        )
        if unread_only and not archive_id:
            cur = cursors.get(cursor_key) or cursors.get(for_agent.strip()) or {}
            cursor_ts = cur.get("last_read_ts")
            cursor_id = cur.get("last_read_id")
            if cursor_id:
                cursor_idx = next((i for i, m in enumerate(messages) if m.get("id") == cursor_id), None)

    _, team_cfg, eff_local, protected_paths = _resolve_read_security_ctx(root, local_handle=local_handle)
    out: list[dict[str, Any]] = []
    for idx, msg in enumerate(messages):
        if for_agent and not _message_targets_agent(msg, for_agent, alias_tokens=alias_tokens):
            continue
        if for_agent and unread_only and _is_own_message(
            msg, for_agent=for_agent, resolved_uid=resolved_uid, alias_tokens=alias_tokens
        ):
            continue
        if norm_kind and str(msg.get("kind") or "note").lower() != norm_kind:
            continue
        ts = str(msg.get("ts") or "")
        if since_ts and ts <= since_ts:
            continue
        if unread_only and _is_msg_before_cursor(
            msg, idx, cursor_ts=cursor_ts, cursor_id=cursor_id, cursor_idx=cursor_idx
        ):
            continue
        out.append(
            _enrich_message_for_read(
                msg,
                team_cfg=team_cfg,
                local_handle=eff_local,
                protected_paths=protected_paths,
                fence=fence,
            )
        )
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
    user: str | None = None,
    uid: str | None = None,
    local_handle: str | None = None,
    fence: bool = True,
) -> dict[str, Any]:
    """Read messages plus pagination & archive metadata, applying local trust tiers and fencing."""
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
    cursor_idx: int | None = None
    resolved_uid: str | None = None
    alias_tokens: set[str] = set()
    if for_agent:
        cursor_key, resolved_uid, alias_tokens = _resolve_cursor_identity(
            bdir, root, agent=for_agent, user=user, uid=uid
        )
        if unread_only and not archive_id:
            cur = cursors.get(cursor_key) or cursors.get(for_agent.strip()) or {}
            cursor_ts = cur.get("last_read_ts")
            cursor_id = cur.get("last_read_id")
            if cursor_id:
                cursor_idx = next((i for i, m in enumerate(all_source) if m.get("id") == cursor_id), None)

    _, team_cfg, eff_local, protected_paths = _resolve_read_security_ctx(root, local_handle=local_handle)
    matched: list[dict[str, Any]] = []
    for idx, msg in enumerate(all_source):
        if for_agent and not _message_targets_agent(msg, for_agent, alias_tokens=alias_tokens):
            continue
        if for_agent and unread_only and _is_own_message(
            msg, for_agent=for_agent, resolved_uid=resolved_uid, alias_tokens=alias_tokens
        ):
            continue
        if norm_kind and str(msg.get("kind") or "note").lower() != norm_kind:
            continue
        ts = str(msg.get("ts") or "")
        if since_ts and ts <= since_ts:
            continue
        if unread_only and _is_msg_before_cursor(
            msg, idx, cursor_ts=cursor_ts, cursor_id=cursor_id, cursor_idx=cursor_idx
        ):
            continue
        matched.append(
            _enrich_message_for_read(
                msg,
                team_cfg=team_cfg,
                local_handle=eff_local,
                protected_paths=protected_paths,
                fence=fence,
            )
        )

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
    local_handle: str | None = None,
    fence: bool = True,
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
    _, team_cfg, eff_local, protected_paths = _resolve_read_security_ctx(root, local_handle=local_handle)
    max_hits = max(1, int(limit))
    hits: list[dict[str, Any]] = []

    def _scan_messages_seq(src_id: str, msgs: list[dict[str, Any]]) -> bool:
        for m in reversed(msgs):
            if norm_kind and str(m.get("kind") or "note").lower() != norm_kind:
                continue
            hay = " ".join([
                str(m.get("id") or ""),
                str(m.get("from_agent") or ""),
                str(m.get("from_user") or ""),
                str(m.get("to") or ""),
                str(m.get("kind") or ""),
                str(m.get("epic") or ""),
                str(m.get("card") or ""),
                " ".join(str(p) for p in (m.get("paths") or [])),
                str(m.get("message") or ""),
            ]).lower()
            if all(tok in hay for tok in tokens):
                row = _enrich_message_for_read(
                    m,
                    team_cfg=team_cfg,
                    local_handle=eff_local,
                    protected_paths=protected_paths,
                    fence=fence,
                )
                row["source"] = src_id
                hits.append(row)
                if len(hits) >= max_hits:
                    return True
        return False

    if _scan_messages_seq("active", _load_messages_unlocked(bdir)):
        return hits

    if include_archive:
        for arc in list_archives(root):
            aid = str(arc.get("id") or "")
            if not _ARCHIVE_ID_RE.fullmatch(aid):
                continue
            try:
                arc_msgs = _load_archive_messages_unlocked(bdir, aid)
            except ValueError:
                continue
            if _scan_messages_seq(aid, arc_msgs):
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


def _raise_if_paused(ctrl: dict[str, Any], *, action: str = "claim new work") -> None:
    if ctrl.get("paused"):
        who = str(ctrl.get("paused_by") or "owner")
        reason = str(ctrl.get("reason") or "Emergency pause active")
        ts = str(ctrl.get("paused_at") or "")
        when = f" ({ts})" if ts else ""
        raise BoardPausedError(
            f"METASWARM PAUSED BY {who.upper()}{when}: {reason}. "
            f"Cannot {action} until resumed (`epic.py board resume`). "
            f"Finish your current atomic step cleanly, post a check-in on the board, and hold for instructions."
        )


def ensure_not_paused(repo_root: Path | str, *, action: str = "claim new work") -> None:
    """Raise ``BoardPausedError`` if an owner emergency pause is currently active."""
    ctrl = get_control_state(repo_root)
    _raise_if_paused(ctrl, action=action)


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


def _resolve_control_actor(root: Path, by: str) -> tuple[str, str, int, dict[str, Any]]:
    cfg = _load_repo_cfg(root)
    team_cfg = eos_config.load_team_config(cfg)
    clean_by = str(by or "owner").strip() or "owner"
    if team_cfg["mode"] != "multi_user":
        return clean_by, "leader", eos_config.ROLE_AUTHORITY_RANK["leader"], team_cfg

    member = eos_config.find_team_member(team_cfg, handle=clean_by) or eos_config.find_team_member(
        team_cfg, uid=clean_by
    )
    if member is None and clean_by.lower() == "owner":
        ident = eos_config.resolve_local_identity(root, cfg)
        actor_handle = str(ident.get("handle") or clean_by).strip()
        actor_role = str(ident.get("role") or "unknown").strip().lower()
        actor_uid = str(ident.get("uid") or "").strip()
        rank = eos_config.member_authority_rank(team_cfg, handle=actor_handle, uid=actor_uid)
        return actor_handle, actor_role, rank, team_cfg
    if member is None:
        return clean_by, "unknown", eos_config.ROLE_AUTHORITY_RANK["unknown"], team_cfg
    actor_role = str(member.get("role") or "unknown").strip().lower()
    rank = eos_config.ROLE_AUTHORITY_RANK.get(actor_role, eos_config.ROLE_AUTHORITY_RANK["unknown"])
    return str(member.get("handle") or clean_by), actor_role, rank, team_cfg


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
    root = resolve_primary_repo_root(repo_root)
    actor_handle, actor_role, actor_rank, team_cfg = _resolve_control_actor(root, by)
    if team_cfg["mode"] == "multi_user" and actor_rank < eos_config.ROLE_AUTHORITY_RANK["contributor"]:
        raise BoardPolicyError(
            f"User {actor_handle!r} (role={actor_role!r}) is not authorized to pause the board"
        )
    now = _utc_now()
    now_str = _utc_iso(now)
    ctrl_id = f"CTRL-{now.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(4)}"
    with board_lock(root) as bdir:
        ctrl = _load_control_unlocked(bdir)
        new_epoch = int(ctrl.get("pause_epoch") or 0) + 1
        prev_id = str(ctrl.get("control_id") or "")
        ctrl.update({
            "control_id": ctrl_id,
            "pause_epoch": new_epoch,
            "supersedes_control_id": prev_id,
            "authority_rank": actor_rank,
            "paused": True,
            "corrupted": False,
            "reason": clean_msg,
            "paused_by": actor_handle,
            "paused_at": now_str,
            "updated_at": now_str,
        })
        _save_control_unlocked(bdir, ctrl)
    entry: dict[str, Any] | None = None
    if post_broadcast:
        try:
            entry = post_message(
                root,
                from_agent=actor_handle,
                user=actor_handle if team_cfg["mode"] == "multi_user" else None,
                to="@all",
                kind="warning",
                message=f"⏸ PAUSE REQUESTED BY {actor_handle.upper()}: {clean_msg} — finish your current atomic step cleanly and hold for further instructions.",
                tool="dashboard" if str(by or "").strip().lower() == "owner" else "cli",
                update_presence=False,
                transport=transport,
            )
        except BoardPolicyError:
            entry = None
    return {"control": ctrl, "broadcast": entry}


def resume_board(
    repo_root: Path | str,
    *,
    message: str = "",
    by: str = "owner",
    post_broadcast: bool = True,
    transport: BoardTransport | None = None,
) -> dict[str, Any]:
    """Lift an active Metaswarm pause (Leader only in multi-user mode) and broadcast a resume note."""
    clean_msg = str(message or "").strip()
    root = resolve_primary_repo_root(repo_root)
    actor_handle, actor_role, actor_rank, team_cfg = _resolve_control_actor(root, by)
    if team_cfg["mode"] == "multi_user" and not eos_config.can_override_pause(actor_role):
        raise BoardPolicyError(
            f"Only team leader can resume/override board pause (got {actor_handle!r}, role={actor_role!r})"
        )
    now = _utc_now()
    now_str = _utc_iso(now)
    ctrl_id = f"CTRL-{now.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(4)}"
    with board_lock(root) as bdir:
        ctrl = _load_control_unlocked(bdir)
        new_epoch = int(ctrl.get("pause_epoch") or 0) + 1
        prev_id = str(ctrl.get("control_id") or "")
        ctrl.update({
            "control_id": ctrl_id,
            "pause_epoch": new_epoch,
            "supersedes_control_id": prev_id,
            "authority_rank": actor_rank,
            "paused": False,
            "corrupted": False,
            "resumed_by": actor_handle,
            "resumed_at": now_str,
            "resume_message": clean_msg,
            "updated_at": now_str,
        })
        _save_control_unlocked(bdir, ctrl)
    entry: dict[str, Any] | None = None
    if post_broadcast:
        body = f"▶ PAUSE LIFTED BY {actor_handle.upper()}: {clean_msg}" if clean_msg else f"▶ PAUSE LIFTED BY {actor_handle.upper()}: Resume normal work."
        entry = post_message(
            root,
            from_agent=actor_handle,
            user=actor_handle if team_cfg["mode"] == "multi_user" else None,
            to="@all",
            kind="note",
            message=body,
            tool="dashboard" if str(by or "").strip().lower() == "owner" else "cli",
            update_presence=False,
            transport=transport,
        )
    return {"control": ctrl, "broadcast": entry}


def ack_messages(
    repo_root: Path | str,
    *,
    agent: str,
    up_to_id: str | None = None,
    user: str | None = None,
    uid: str | None = None,
) -> dict[str, str]:
    """Advance ``agent``/user's read cursor (keyed by immutable ``uid`` when known) to ``up_to_id`` or latest."""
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
        cursor_key, _, _ = _resolve_cursor_identity(bdir, root, agent=clean_agent, user=user, uid=uid)
        state = {
            "last_read_id": str(target.get("id") or "") if target else "",
            "last_read_ts": str(target.get("ts") or _utc_iso()) if target else _utc_iso(),
        }
        cursors[cursor_key] = state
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


def _active_card_search_roots(resolved_root: Path) -> list[Path]:
    """Return epic/specs roots to scan for active card path owners instead of walking the full repo."""
    roots: list[Path] = []
    for rel in ("specs", "internal/specs"):
        cand = (resolved_root / rel).resolve()
        if cand.is_dir() and cand not in roots:
            roots.append(cand)
    if (resolved_root / "_eos" / "work").is_dir():
        roots.append(resolved_root)
    for child in sorted(resolved_root.iterdir()):
        if child.is_dir() and not child.is_symlink() and _EPIC_DIR_NUM_RE.match(child.name):
            if child not in roots:
                roots.append(child)
    return roots or [resolved_root]


def _scan_active_card_path_owners(root: Path) -> list[tuple[str, str, list[str]]]:
    """Scan active claimed cards across epic/specs roots returning ``(epic/card, holder, owns_paths)``."""
    owners: list[tuple[str, str, list[str]]] = []
    resolved_root = root.resolve()
    skip = set(_SCAN_SKIP_DIRS)
    search_roots = _active_card_search_roots(resolved_root)
    if all("examples" not in sr.parts for sr in search_roots):
        skip.add("examples")

    for base in search_roots:
        for dirpath, dirnames, _ in os.walk(base, followlinks=False):
            cur = Path(dirpath)
            eos_work = cur / "_eos" / "work"
            if eos_work.is_dir():
                epic_name = cur.name
                for md in sorted(eos_work.glob("*.md")):
                    try:
                        raw = md.read_text(encoding="utf-8", errors="replace")
                    except OSError:
                        continue
                    # Fast raw-text pre-filter before YAML parsing
                    if "owns_paths:" not in raw or ("in_progress" not in raw and "agent:" not in raw):
                        continue
                    if not raw.startswith("---"):
                        continue
                    parts = raw.split("\n---", 1)
                    if len(parts) < 2:
                        continue
                    fm_text = parts[0].lstrip("-").lstrip("\r\n")
                    try:
                        meta = eos_config.yaml_safe_load(fm_text) or {}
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


def _enforce_user_reservation_cap(
    reservations: dict[str, dict[str, Any]],
    *,
    user: str,
    agent: str,
    new_keys: list[str],
    now: datetime,
) -> None:
    owner = (user or agent).strip()
    active_keys = {
        k for k, rec in reservations.items()
        if _is_reservation_active(rec, now)
        and str(rec.get("user") or rec.get("agent") or "").strip() == owner
    }
    if len(active_keys | set(new_keys)) > MAX_RESERVATIONS_PER_USER:
        raise ReservationConflictError(
            f"User {owner!r} would exceed maximum of {MAX_RESERVATIONS_PER_USER} active reservations; "
            f"unreserve unused locks first (`epic.py board unreserve <key>`)."
        )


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
    ttl = min(max(1, int(ttl_seconds)), MAX_RESERVATION_TTL_SECONDS)
    root = resolve_primary_repo_root(repo_root)
    eff_host = (host or "").strip() or _current_host()
    now = _utc_now()
    expires = now + timedelta(seconds=ttl)

    with board_lock(root) as bdir:
        eff_user, eff_uid, _, _ = _resolve_actor_identity_for_write(
            root, bdir, user=user, uid=None, fallback_agent=clean_agent
        )
        ctrl = _load_control_unlocked(bdir)
        _raise_if_paused(ctrl, action="reserve a new epic number")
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
        _enforce_user_reservation_cap(reservations, user=eff_user, agent=clean_agent, new_keys=[key], now=now)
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
        if eff_uid:
            entry["uid"] = eff_uid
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
    ttl = min(max(1, int(ttl_seconds)), MAX_RESERVATION_TTL_SECONDS)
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
    now = _utc_now()
    expires = now + timedelta(seconds=ttl)
    card_num_re = re.compile(rf"^{re.escape(clean_stage)}-(\d+)$", re.IGNORECASE)

    with board_lock(root) as bdir:
        eff_user, eff_uid, _, _ = _resolve_actor_identity_for_write(
            root, bdir, user=user, uid=None, fallback_agent=clean_agent
        )
        ctrl = _load_control_unlocked(bdir)
        _raise_if_paused(ctrl, action="reserve a new card ID")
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
        _enforce_user_reservation_cap(reservations, user=eff_user, agent=clean_agent, new_keys=[key], now=now)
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
        if eff_uid:
            entry["uid"] = eff_uid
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
    ttl = min(max(1, int(ttl_seconds)), MAX_RESERVATION_TTL_SECONDS)
    root = resolve_primary_repo_root(repo_root)
    eff_host = (host or "").strip() or _current_host()
    eff_user_hint = (user or "").strip()
    if not eff_user_hint:
        cfg = _load_repo_cfg(root)
        team_cfg = eos_config.load_team_config(cfg)
        if team_cfg["mode"] == "multi_user":
            eff_user_hint = str(eos_config.resolve_local_identity(root, cfg).get("handle") or "").strip()
        else:
            eff_user_hint = _current_user(root)
    if not _is_leader(root, user=eff_user_hint, agent=clean_agent):
        for raw_p, norm_p in zip(paths, norm_paths):
            if _is_wildcard_all_path(raw_p) or _is_wildcard_all_path(norm_p):
                raise ReservationConflictError(
                    f"Non-leader wildcard-all path reservation {raw_p!r} is forbidden; reserve specific files or subtrees."
                )
        for raw_p in paths:
            if _is_wildcard_all_path(raw_p):
                raise ReservationConflictError(
                    f"Non-leader wildcard-all path reservation {raw_p!r} is forbidden; reserve specific files or subtrees."
                )
    now = _utc_now()
    expires = now + timedelta(seconds=ttl)

    with board_lock(root) as bdir:
        eff_user, eff_uid, _, _ = _resolve_actor_identity_for_write(
            root, bdir, user=user, uid=None, fallback_agent=clean_agent
        )
        ctrl = _load_control_unlocked(bdir)
        _raise_if_paused(ctrl, action="reserve paths")
        reservations = _load_reservations_unlocked(bdir)
        new_keys = [f"path:{req}" for req in norm_paths]
        _enforce_user_reservation_cap(reservations, user=eff_user, agent=clean_agent, new_keys=new_keys, now=now)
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
            if eff_uid:
                entry["uid"] = eff_uid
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
    """Release an active reservation by key (e.g. ``epic:006``, ``card:EPIC_001/S1-04``, ``path:app/x.py``).

    Allowed even while an emergency Pause is active so agents can cleanly release locks.
    """
    clean_key = str(key or "").strip()
    if not clean_key:
        raise ValueError("reservation key is required")
    clean_agent = (agent or "").strip() or None
    root = resolve_primary_repo_root(repo_root)

    with board_lock(root) as bdir:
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
    user: str | None = None,
    uid: str | None = None,
    local_handle: str | None = None,
) -> dict[str, Any]:
    """Compute auto-quiet peer summary.

    ``should_surface`` is True ONLY when ``>= 2`` distinct active sessions exist (or when
    another peer besides ``for_agent`` is active, or direct unread messages exist for
    ``for_agent``). Solo runs remain completely quiet.
    """
    root = resolve_primary_repo_root(repo_root)
    active = list_presence(root, ttl_seconds=ttl_seconds, include_inactive=False)
    control = get_control_state(root)
    clean_for = (for_agent or "").strip() or None
    peers = [r for r in active if not clean_for or r.get("agent") != clean_for]
    unread = (
        read_messages(
            root,
            for_agent=clean_for,
            unread_only=True,
            limit=10,
            user=user,
            uid=uid,
            local_handle=local_handle,
            fence=True,
        )
        if clean_for
        else []
    )
    if not clean_for and len(active) >= 2:
        unread = read_messages(root, limit=5, local_handle=local_handle, fence=True)
    distinct_agents = {str(r.get("agent") or r.get("key")) for r in active}
    should_surface = (
        bool(control.get("paused"))
        or (len(distinct_agents) >= 2)
        or (bool(clean_for) and (bool(peers) or bool(unread)))
    )
    return {
        "repo_root": str(root),
        "active_count": len(active),
        "active": active,
        "peers": peers,
        "unread": unread,
        "control": control,
        "should_surface": should_surface,
    }


def format_peer_banner(
    summary: dict[str, Any],
    *,
    repo_root: Path | str | None = None,
    local_handle: str | None = None,
) -> list[str]:
    """Format a compact CLI banner for emergency pauses, active peer sessions, and fenced unread messages."""
    if not summary.get("should_surface"):
        return []
    eff_root_raw = repo_root or summary.get("repo_root")
    team_cfg: dict[str, Any] | None = None
    eff_local = str(local_handle or "").strip()
    protected_paths = eos_security.DEFAULT_PROTECTED_PATHS
    if eff_root_raw is not None:
        _, team_cfg, resolved_local, protected_paths = _resolve_read_security_ctx(
            Path(eff_root_raw),
            local_handle=local_handle,
        )
        eff_local = eff_local or resolved_local
    elif isinstance(summary.get("team"), dict):
        team_cfg = eos_config.load_team_config({"team": summary["team"]})
        if not eff_local:
            eff_local = str(summary["team"].get("local_handle") or "").strip()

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
            raw_msg = str(m.get("raw_message") if "raw_message" in m else m.get("message") or "")
            author = str(m.get("from_user") or m.get("user") or m.get("from_agent") or "").strip()
            if team_cfg is not None:
                tier = eos_security.compute_trust_tier(
                    author or None,
                    eff_local or None,
                    team_cfg,
                    verified_sig=bool(m.get("verified_sig", False)),
                )
            elif m.get("trust_tier") in ("verified_peer", "unverified_peer"):
                tier = str(m["trust_tier"])
            else:
                tier = "local_self"
            if tier != "local_self":
                body = eos_security.fence_untrusted(
                    raw_msg,
                    kind="peer_content",
                    author=author,
                    trust_tier=tier,
                )
                msg_paths = m.get("paths") if isinstance(m.get("paths"), list) else None
                warnings = eos_security.scan_suspicious_content(
                    raw_msg,
                    paths=[str(p) for p in msg_paths] if msg_paths else None,
                    protected_paths=protected_paths,
                )
            else:
                body = raw_msg
                warnings = []
            lines.append(
                f"  - [{m.get('id')} {m.get('ts')} {m.get('kind', 'note')}{rep}] {m.get('from_agent')} -> {m.get('to')}: {body}"
            )
            for w in warnings:
                lines.append(f"    ! SECURITY WARNING: {w}")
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
        base_root = Path(repo_root).expanduser().resolve()
        sf = Path(seed_file).expanduser()
        if not sf.is_absolute():
            sf = base_root / sf
        resolved_sf = sf.resolve()
        if not resolved_sf.is_relative_to(base_root):
            raise ValueError(f"seed_file {seed_file!r} resolves outside repo_root {base_root}")
        seeded = _load_seed_board(resolved_sf)
        if seeded is not None:
            return seeded
    root = resolve_primary_repo_root(repo_root)
    bdir = board_dir(root)
    active = list_presence(root, ttl_seconds=ttl_seconds, include_inactive=False)
    completed = list_completed_presence(root)
    all_active_msgs = _load_messages_unlocked(bdir) if _messages_path(bdir).is_file() else []
    _, team_cfg, eff_local, protected_paths = _resolve_read_security_ctx(root)
    messages = [
        _enrich_message_for_read(
            m,
            team_cfg=team_cfg,
            local_handle=eff_local,
            protected_paths=protected_paths,
            fence=False,
        )
        for m in all_active_msgs[-max(1, message_limit):]
    ]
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


def _git_plumbing(
    repo_root: Path,
    args: list[str],
    *,
    stdin_bytes: bytes | None = None,
    timeout: int = GIT_NETWORK_TIMEOUT_SECONDS,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[bytes]:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        ["git", "-C", str(repo_root), *args],
        input=stdin_bytes,
        capture_output=True,
        check=False,
        timeout=timeout,
        env=env,
    )


def _git_blob_exceeds_limit(repo_root: Path, ref: str, blob_name: str, max_bytes: int = MAX_SYNC_BLOB_BYTES) -> bool:
    proc = _git_plumbing(repo_root, ["cat-file", "-s", f"{ref}:{blob_name}"])
    if proc.returncode != 0:
        return False
    try:
        size = int(proc.stdout.decode("utf-8", errors="replace").strip())
    except ValueError:
        return False
    return size > max_bytes


def _read_git_ref_blob(repo_root: Path, ref: str, blob_name: str) -> bytes | None:
    if _git_blob_exceeds_limit(repo_root, ref, blob_name, MAX_SYNC_BLOB_BYTES):
        raise ValueError(f"Synced board blob {blob_name} on {ref} exceeds maximum size of {MAX_SYNC_BLOB_BYTES} bytes")
    proc = _git_plumbing(repo_root, ["show", f"{ref}:{blob_name}"])
    if proc.returncode != 0:
        return None
    if len(proc.stdout) > MAX_SYNC_BLOB_BYTES:
        raise ValueError(f"Synced board blob {blob_name} on {ref} exceeds maximum size of {MAX_SYNC_BLOB_BYTES} bytes")
    return proc.stdout


def _read_git_ref_board(
    repo_root: Path,
    ref: str,
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], dict[str, dict[str, Any]], dict[str, Any]]:
    sessions: dict[str, dict[str, Any]] = {}
    pres_raw = _read_git_ref_blob(repo_root, ref, "presence.json")
    if pres_raw is not None:
        try:
            loaded = json.loads(pres_raw.decode("utf-8", errors="replace"))
            raw_s = loaded.get("sessions") if isinstance(loaded, dict) else None
            if isinstance(raw_s, dict):
                sessions = {str(k): v for k, v in raw_s.items() if isinstance(v, dict)}
        except json.JSONDecodeError:
            sessions = {}

    messages: list[dict[str, Any]] = []
    msg_raw = _read_git_ref_blob(repo_root, ref, "messages.jsonl")
    if msg_raw is not None:
        for line in msg_raw.decode("utf-8", errors="replace").splitlines():
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict) and obj.get("id"):
                messages.append(obj)

    reservations: dict[str, dict[str, Any]] = {}
    res_raw = _read_git_ref_blob(repo_root, ref, "reservations.json")
    if res_raw is not None:
        try:
            loaded_r = json.loads(res_raw.decode("utf-8", errors="replace"))
            raw_r = loaded_r.get("reservations") if isinstance(loaded_r, dict) else None
            if isinstance(raw_r, dict):
                reservations = {str(k): v for k, v in raw_r.items() if isinstance(v, dict)}
        except json.JSONDecodeError:
            reservations = {}

    control = _default_control_state()
    ctrl_raw = _read_git_ref_blob(repo_root, ref, "control.json")
    if ctrl_raw is not None:
        ctrl_text = ctrl_raw.decode("utf-8", errors="replace")
        if ctrl_text.strip():
            try:
                loaded_c = json.loads(ctrl_text)
                if not isinstance(loaded_c, dict):
                    control = _fail_closed_control_state(
                        f"Non-object remote control.json on {ref} ({type(loaded_c).__name__}); fail-closed pause active"
                    )
                else:
                    control.update({k: loaded_c[k] for k in control if k in loaded_c})
                    control["paused"] = bool(control.get("paused"))
                    control["corrupted"] = bool(control.get("corrupted"))
                    control["verified_sig"] = False
            except json.JSONDecodeError as exc:
                control = _fail_closed_control_state(
                    f"Corrupt remote control.json on {ref} ({exc}); fail-closed pause active"
                )

    return sessions, messages, reservations, control


def _normalize_control_for_lattice(raw: dict[str, Any] | None) -> dict[str, Any]:
    base = _default_control_state()
    if isinstance(raw, dict):
        base.update(raw)
    base["paused"] = bool(base.get("paused"))
    base["corrupted"] = bool(base.get("corrupted"))
    base["verified_sig"] = bool(base.get("verified_sig"))
    try:
        base["pause_epoch"] = int(base.get("pause_epoch") or 0)
    except (TypeError, ValueError):
        base["pause_epoch"] = 0
    try:
        base["authority_rank"] = int(base.get("authority_rank") or 0)
    except (TypeError, ValueError):
        base["authority_rank"] = 0
    base["control_id"] = str(base.get("control_id") or "").strip()
    base["supersedes_control_id"] = str(base.get("supersedes_control_id") or "").strip()
    return base


def _control_tiebreak_key(state: dict[str, Any]) -> tuple[str, str, str, str, str, str]:
    return (
        str(state.get("control_id") or ""),
        str(state.get("updated_at") or ""),
        str(state.get("reason") or ""),
        str(state.get("paused_by") or ""),
        str(state.get("resumed_by") or ""),
        json.dumps(state, sort_keys=True, ensure_ascii=False, default=str),
    )


def merge_control_states(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    """Pure, commutative, idempotent causal lattice over board control states.

    Lattice ordering:
    1. Fail-closed ``corrupted and paused`` wins.
    2. Higher ``pause_epoch`` wins.
    3. Equal ``pause_epoch``: explicit ``supersedes_control_id == other["control_id"]`` wins.
    4. Otherwise higher ``authority_rank`` wins.
    5. Concurrent tie on differing ``paused`` values: **Pause strictly beats Resume**.
    6. Identical ``paused`` values tie-break deterministically by ``control_id`` (then canonical fields).
    """
    na = _normalize_control_for_lattice(a)
    nb = _normalize_control_for_lattice(b)

    a_corrupt = na["corrupted"] and na["paused"]
    b_corrupt = nb["corrupted"] and nb["paused"]
    if a_corrupt != b_corrupt:
        return na if a_corrupt else nb
    if a_corrupt and b_corrupt:
        return na if _control_tiebreak_key(na) >= _control_tiebreak_key(nb) else nb

    if na["pause_epoch"] != nb["pause_epoch"]:
        return na if na["pause_epoch"] > nb["pause_epoch"] else nb

    a_sup_b = bool(na["supersedes_control_id"] and nb["control_id"] and na["supersedes_control_id"] == nb["control_id"])
    b_sup_a = bool(nb["supersedes_control_id"] and na["control_id"] and nb["supersedes_control_id"] == na["control_id"])
    if a_sup_b and not b_sup_a:
        return na
    if b_sup_a and not a_sup_b:
        return nb

    if na["authority_rank"] != nb["authority_rank"]:
        return na if na["authority_rank"] > nb["authority_rank"] else nb

    if na["paused"] != nb["paused"]:
        return na if na["paused"] else nb

    return na if _control_tiebreak_key(na) >= _control_tiebreak_key(nb) else nb


def _has_causal_control_fields(ctrl: dict[str, Any] | None) -> bool:
    if not isinstance(ctrl, dict):
        return False
    if int(ctrl.get("pause_epoch") or 0) > 0:
        return True
    if str(ctrl.get("control_id") or "").strip():
        return True
    if str(ctrl.get("supersedes_control_id") or "").strip():
        return True
    if "authority_rank" in ctrl and int(ctrl.get("authority_rank") or 0) != 0:
        return True
    return False


def _sanitize_remote_control(remote: dict[str, Any], now: datetime) -> dict[str, Any]:
    out = _default_control_state()
    out.update({k: remote[k] for k in out if k in remote})
    out["paused"] = bool(out.get("paused"))
    out["corrupted"] = bool(out.get("corrupted"))
    out["verified_sig"] = bool(out.get("verified_sig"))
    for ts_key in ("updated_at", "paused_at", "resumed_at"):
        if out.get(ts_key):
            out[ts_key] = _clamp_remote_ts(out.get(ts_key), now)
    return _normalize_control_for_lattice(out)


def _merge_control(
    local: dict[str, Any],
    remote: dict[str, Any],
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    ref_now = now or _utc_now()
    san_remote = _sanitize_remote_control(remote, ref_now)
    if san_remote.get("corrupted") and san_remote.get("paused"):
        return san_remote
    if local.get("corrupted") and local.get("paused"):
        return dict(local)
    # Preserve Wave 1 clock-skew guard when both dicts are legacy timestamp-only (no causal lattice fields)
    if not _has_causal_control_fields(local) and not _has_causal_control_fields(remote):
        l_dt = _parse_iso(str(local.get("updated_at") or ""))
        r_dt = _parse_iso(str(san_remote.get("updated_at") or ""))
        if l_dt is not None and r_dt is not None and l_dt != r_dt:
            return san_remote if r_dt > l_dt else dict(local)
    return merge_control_states(local, san_remote)


def _merge_presence(
    local: dict[str, dict[str, Any]],
    remote: dict[str, dict[str, Any]],
    *,
    now: datetime | None = None,
) -> dict[str, dict[str, Any]]:
    ref_now = now or _utc_now()
    merged = dict(local)
    for k, rec in remote.items():
        if not isinstance(rec, dict):
            continue
        san_rec = dict(rec)
        san_rec["last_seen"] = _clamp_remote_ts(rec.get("last_seen"), ref_now)
        if san_rec.get("started_at"):
            san_rec["started_at"] = _clamp_remote_ts(rec.get("started_at"), ref_now)
        if san_rec.get("released_at"):
            san_rec["released_at"] = _clamp_remote_ts(rec.get("released_at"), ref_now)
        cur = merged.get(k)
        cur_dt = _parse_iso(str(cur.get("last_seen") or "")) if cur is not None else None
        rec_dt = _parse_iso(san_rec["last_seen"])
        if cur is None or (rec_dt is not None and (cur_dt is None or rec_dt > cur_dt)):
            merged[k] = san_rec
    return merged


def _sanitize_remote_message(msg: dict[str, Any], now: datetime) -> dict[str, Any]:
    out = dict(msg)
    out.pop("trust_tier", None)
    out["ts"] = _clamp_remote_ts(msg.get("ts"), now)
    out["message"] = _truncate_utf8(str(msg.get("message") or ""), MAX_MESSAGE_BYTES)
    return out


def _resolve_sender_role_for_ingest(
    msg: dict[str, Any],
    team_cfg: dict[str, Any],
    users_reg: dict[str, Any] | None = None,
) -> str:
    from_user = str(msg.get("from_user") or msg.get("user") or "").strip()
    from_uid = str(msg.get("from_uid") or "").strip()
    member = (
        eos_config.find_team_member(team_cfg, uid=from_uid, handle=from_user)
        if team_cfg.get("members")
        else None
    )
    if member is not None:
        return str(member.get("role") or "unknown").strip().lower()
    if not team_cfg.get("members") and users_reg is not None:
        reg_user = _find_registry_user(users_reg, uid=from_uid, handle=from_user)
        if reg_user is not None:
            return str(reg_user.get("role") or "member").strip().lower()
    return "unknown"


def _merge_messages(
    local: list[dict[str, Any]],
    remote: list[dict[str, Any]],
    *,
    now: datetime | None = None,
    repo_root: Path | None = None,
    cfg: dict[str, Any] | None = None,
    trusted_control: bool = False,
    pending_moderation_out: list[dict[str, Any]] | None = None,
    quarantined_out: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    ref_now = now or _utc_now()
    eff_cfg = cfg if cfg is not None else (_load_repo_cfg(repo_root) if repo_root is not None else {})
    team_cfg = eos_config.load_team_config(eff_cfg)
    multi_user = team_cfg["mode"] == "multi_user"
    policy = str(team_cfg.get("messaging_policy") or "all_authorized").strip().lower()
    users_reg = _load_user_registry_unlocked(board_dir(repo_root)) if (multi_user and repo_root is not None) else None

    by_id: dict[str, dict[str, Any]] = {}
    for m in local:
        mid = str(m.get("id") or "")
        if mid and mid not in by_id:
            san = dict(m)
            san["message"] = _truncate_utf8(str(m.get("message") or ""), MAX_MESSAGE_BYTES)
            by_id[mid] = san

    for m in remote:
        mid = str(m.get("id") or "")
        if not mid or mid in by_id:
            continue
        san = _sanitize_remote_message(m, ref_now)
        if multi_user:
            sender_role = _resolve_sender_role_for_ingest(san, team_cfg, users_reg)
            is_leader_approved_receipt = bool(
                trusted_control
                and san.get("approval_state") == "approved"
                and san.get("approved_by")
                and _is_leader(repo_root, user=str(san.get("approved_by") or ""))
            )
            if not is_leader_approved_receipt:
                is_bcast = _is_broadcast_target(san.get("to"))
                decision = eos_config.evaluate_messaging_policy(sender_role, policy, is_broadcast=is_bcast)
                if decision == "denied":
                    if quarantined_out is not None:
                        quarantined_out.append({
                            "kind": "policy_denied_message",
                            "reason": f"Denied at ingest by messaging_policy={policy!r} (role={sender_role!r})",
                            "record": san,
                        })
                    continue
                if decision == "pending_moderation":
                    mod_rec = dict(san)
                    mod_rec["item_id"] = mid
                    mod_rec["approval_state"] = "pending_moderation"
                    mod_rec["approved_by"] = None
                    mod_rec["approved_at"] = None
                    if pending_moderation_out is not None:
                        pending_moderation_out.append(mod_rec)
                    continue
                if sender_role != "leader":
                    san.pop("approved_by", None)
                    san.pop("approved_at", None)
                    san["approval_state"] = "approved"
        by_id[mid] = san

    ordered = sorted(by_id.values(), key=lambda m: (str(m.get("ts") or ""), str(m.get("id") or "")))
    # Cap active messages per peer handle (keeping newest MAX_MESSAGES_PER_PEER per handle)
    per_peer_counts: dict[str, int] = {}
    kept_rev: list[dict[str, Any]] = []
    for m in reversed(ordered):
        handle = str(m.get("from_agent") or m.get("from_user") or "").strip().lower() or "_unknown"
        count = per_peer_counts.get(handle, 0)
        if count >= MAX_MESSAGES_PER_PEER:
            continue
        per_peer_counts[handle] = count + 1
        kept_rev.append(m)
    kept_rev.reverse()
    return kept_rev[-MAX_BOARD_MESSAGES:]


def _reservation_tiebreak_rank(rec: dict[str, Any], ref_now: datetime) -> tuple[str, str]:
    agent = str(rec.get("agent") or "")
    dt = _parse_iso(rec.get("created_at"))
    min_valid = ref_now - timedelta(days=MAX_RESERVATION_AGE_DAYS)
    max_valid = ref_now + timedelta(seconds=MAX_CLOCK_SKEW_SECONDS)
    if dt is None or dt < min_valid:
        return ("9999-99-99T99:99:99Z", agent)
    if dt > max_valid:
        dt = max_valid
    return (_utc_iso(dt), agent)


def _sanitize_remote_reservation(rec: dict[str, Any], ref_now: datetime) -> dict[str, Any]:
    out = dict(rec)
    if out.get("created_at") is not None:
        out["created_at"] = _clamp_remote_ts(out.get("created_at"), ref_now)
    exp = _parse_iso(out.get("expires_at"))
    max_exp = ref_now + timedelta(seconds=MAX_RESERVATION_TTL_SECONDS)
    if exp is not None and exp > max_exp:
        out["expires_at"] = _utc_iso(max_exp)
    elif exp is not None:
        out["expires_at"] = _utc_iso(exp)
    return out


def _merge_reservations(
    local: dict[str, dict[str, Any]],
    remote: dict[str, dict[str, Any]],
    *,
    now: datetime | None = None,
    repo_root: Path | None = None,
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Merge local and remote reservations, surfacing any offline duplicate or overlapping conflicts."""
    ref_now = now or _utc_now()
    merged = dict(local)
    conflicts: list[dict[str, Any]] = []
    seen_conflict_keys: set[tuple[str, str]] = set()

    # Count existing active reservations per user so remote ingest cannot exceed MAX_RESERVATIONS_PER_USER
    user_active_keys: dict[str, set[str]] = {}
    for lk, l_rec in local.items():
        if _is_reservation_active(l_rec, ref_now):
            owner = str(l_rec.get("user") or l_rec.get("agent") or "").strip()
            if owner:
                user_active_keys.setdefault(owner, set()).add(lk)

    for k, raw_r_rec in sorted(remote.items(), key=lambda kv: kv[0]):
        if not isinstance(raw_r_rec, dict):
            continue
        r_rec = _sanitize_remote_reservation(raw_r_rec, ref_now)
        # Reject non-leader wildcard-all path reservations on ingest
        if r_rec.get("kind") == "path" and _is_wildcard_all_path(str(r_rec.get("resource") or "")):
            if not _is_leader(repo_root, user=r_rec.get("user"), agent=r_rec.get("agent")):
                continue

        r_active = _is_reservation_active(r_rec, ref_now)
        r_owner = str(r_rec.get("user") or r_rec.get("agent") or "").strip()
        if r_active and r_owner:
            existing_keys = user_active_keys.get(r_owner, set())
            if k not in existing_keys and len(existing_keys) >= MAX_RESERVATIONS_PER_USER:
                continue

        l_rec = merged.get(k)
        if l_rec is None:
            # Check cross-key active path overlap between remote and existing local reservations
            if r_rec.get("kind") == "path" and r_active:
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
            if r_active and r_owner:
                user_active_keys.setdefault(r_owner, set()).add(k)
            continue

        l_active = _is_reservation_active(l_rec, ref_now)
        l_agent = str(l_rec.get("agent") or "")
        r_agent = str(r_rec.get("agent") or "")

        if l_active and r_active and l_agent and r_agent and l_agent != r_agent:
            # Deterministic earliest-claim winner (ignoring created_at < now - 7d; tie-break by agent name)
            l_rank = _reservation_tiebreak_rank(l_rec, ref_now)
            r_rank = _reservation_tiebreak_rank(r_rec, ref_now)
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
            if r_owner:
                user_active_keys.setdefault(r_owner, set()).add(k)
        else:
            r_exp = _parse_iso(r_rec.get("expires_at"))
            l_exp = _parse_iso(l_rec.get("expires_at"))
            if r_exp is not None and (l_exp is None or r_exp > l_exp):
                merged[k] = r_rec

    return merged, conflicts


def _commit_identity_env(repo_root: Path) -> dict[str, str]:
    """Provide fallback Git author/committer env vars only when Git identity is unset."""
    extra: dict[str, str] = {}
    has_name = bool(os.environ.get("GIT_AUTHOR_NAME", "").strip())
    if not has_name:
        p = _git_plumbing(repo_root, ["config", "user.name"])
        has_name = p.returncode == 0 and bool(p.stdout.decode("utf-8", errors="replace").strip())
    if not has_name:
        extra["GIT_AUTHOR_NAME"] = "EOS Board"
        extra["GIT_COMMITTER_NAME"] = "EOS Board"
    has_email = bool(os.environ.get("GIT_AUTHOR_EMAIL", "").strip())
    if not has_email:
        p = _git_plumbing(repo_root, ["config", "user.email"])
        has_email = p.returncode == 0 and bool(p.stdout.decode("utf-8", errors="replace").strip())
    if not has_email:
        extra["GIT_AUTHOR_EMAIL"] = "eos-board@localhost"
        extra["GIT_COMMITTER_EMAIL"] = "eos-board@localhost"
    return extra


def _write_git_ref_snapshot(
    repo_root: Path,
    ref: str,
    sessions: dict[str, dict[str, Any]],
    messages: list[dict[str, Any]],
    reservations: dict[str, dict[str, Any]] | None = None,
    control: dict[str, Any] | None = None,
    parent_sha: str | None = None,
    *,
    sign_commit: bool = False,
    require_signed: bool = False,
    extra_blobs: dict[str, bytes] | None = None,
    include_control: bool = True,
) -> str:
    res_map = reservations or {}
    blobs: dict[str, bytes] = {
        "presence.json": (
            json.dumps({"schema_version": 1, "updated_at": _utc_iso(), "sessions": sessions}, indent=2, ensure_ascii=False)
            + "\n"
        ).encode("utf-8"),
        "messages.jsonl": "".join(
            json.dumps(m, ensure_ascii=False, separators=(",", ":")) + "\n" for m in messages
        ).encode("utf-8"),
        "reservations.json": (
            json.dumps({"schema_version": 1, "updated_at": _utc_iso(), "reservations": res_map}, indent=2, ensure_ascii=False)
            + "\n"
        ).encode("utf-8"),
    }
    if include_control:
        ctrl_obj = control or _default_control_state()
        blobs["control.json"] = (json.dumps(ctrl_obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    if extra_blobs:
        for bname, bbytes in extra_blobs.items():
            blobs[bname] = bbytes

    tree_lines: list[str] = []
    for fname in sorted(blobs):
        b_proc = _git_plumbing(repo_root, ["hash-object", "-w", "--stdin"], stdin_bytes=blobs[fname])
        if b_proc.returncode != 0:
            raise RuntimeError(f"git hash-object {fname} failed: {b_proc.stderr.decode(errors='replace')}")
        oid = b_proc.stdout.decode().strip()
        tree_lines.append(f"100644 blob {oid}\t{fname}\n")
    tree_input = "".join(tree_lines).encode("utf-8")

    t_proc = _git_plumbing(repo_root, ["mktree"], stdin_bytes=tree_input)
    if t_proc.returncode != 0:
        raise RuntimeError(f"git mktree failed: {t_proc.stderr.decode(errors='replace')}")
    tree_oid = t_proc.stdout.decode().strip()

    commit_msg = f"eos(board): sync {len(sessions)} session(s), {len(messages)} message(s), {len(res_map)} reservation(s)"
    base_args = ["commit-tree", tree_oid]
    if parent_sha:
        base_args.extend(["-p", parent_sha])
    commit_env = _commit_identity_env(repo_root)

    if sign_commit or require_signed:
        signed_args = [*base_args, "-S", "-m", commit_msg]
        c_proc = _git_plumbing(repo_root, signed_args, extra_env=commit_env)
        if c_proc.returncode != 0:
            err_msg = c_proc.stderr.decode(errors="replace").strip()
            if require_signed:
                raise RuntimeError(f"git commit-tree -S failed (require_signed_board=true): {err_msg}")
            c_proc = _git_plumbing(repo_root, [*base_args, "-m", commit_msg], extra_env=commit_env)
    else:
        c_proc = _git_plumbing(repo_root, [*base_args, "-m", commit_msg], extra_env=commit_env)

    if c_proc.returncode != 0:
        raise RuntimeError(f"git commit-tree failed: {c_proc.stderr.decode(errors='replace')}")
    commit_oid = c_proc.stdout.decode().strip()

    u_proc = _git_plumbing(repo_root, ["update-ref", ref, commit_oid])
    if u_proc.returncode != 0:
        raise RuntimeError(f"git update-ref failed: {u_proc.stderr.decode(errors='replace')}")
    return commit_oid


_SSH_GOODSIG_RE = re.compile(
    r'^Good\s+"git"\s+signature\s+for\s+(.+?)\s+with\s+\S+\s+key\b',
    re.MULTILINE,
)
_GPG_GOODSIG_RE = re.compile(
    r"^\[GNUPG:\]\s+GOODSIG\s+\S+\s+(.+)$",
    re.MULTILINE,
)


def _parse_verify_commit_principal(stdout_text: str, stderr_text: str) -> str | None:
    combined = "\n".join(part for part in (stdout_text, stderr_text) if part)
    m_ssh = _SSH_GOODSIG_RE.search(combined)
    if m_ssh:
        return m_ssh.group(1).strip()
    m_gpg = _GPG_GOODSIG_RE.search(combined)
    if m_gpg:
        return m_gpg.group(1).strip()
    return None


def _verify_git_commit_ssh(
    repo_root: Path,
    oid: str,
    allowed_signers_path: Path | None,
) -> tuple[bool, str, str]:
    """Run ``git verify-commit --raw`` OUTSIDE ``board_lock`` and return ``(ok, principal, error)``."""
    if allowed_signers_path is None or not allowed_signers_path.is_file():
        return False, "", "allowed_signers file is missing"
    proc = _git_plumbing(
        repo_root,
        ["-c", f"gpg.ssh.allowedSignersFile={allowed_signers_path}", "verify-commit", "--raw", oid],
        timeout=GIT_NETWORK_TIMEOUT_SECONDS,
    )
    out_s = proc.stdout.decode("utf-8", errors="replace")
    err_s = proc.stderr.decode("utf-8", errors="replace")
    if proc.returncode != 0:
        return False, "", err_s.strip() or out_s.strip() or "signature verification failed"
    principal = _parse_verify_commit_principal(out_s, err_s)
    if not principal:
        return False, "", "unable to parse verified signer principal from verify-commit output"
    return True, principal, ""


def _allowed_identities_for_handle(
    handle: str,
    team_cfg: dict[str, Any],
    users_reg: dict[str, Any],
    *,
    include_emails: bool = False,
) -> set[str]:
    clean = str(handle or "").strip().lower()
    tokens: set[str] = {clean} if clean else set()
    member = eos_config.find_team_member(team_cfg, handle=handle) if team_cfg.get("members") else None
    if member is not None:
        for val in (member.get("uid"), member.get("handle"), *(member.get("aliases") or [])):
            s = str(val or "").strip().lower()
            if s:
                tokens.add(s)
        if include_emails:
            for em in member.get("git_emails") or []:
                s = str(em or "").strip().lower()
                if s:
                    tokens.add(s)
    reg_user = _find_registry_user(users_reg, handle=handle)
    if reg_user is not None:
        for val in (
            reg_user.get("uid"),
            reg_user.get("handle"),
            *(reg_user.get("aliases") or []),
            *(reg_user.get("previous_handles") or []),
        ):
            s = str(val or "").strip().lower()
            if s:
                tokens.add(s)
    return tokens


def _read_refs_batch(
    repo_root: Path,
    ref_specs: list[tuple[str, str]],
    blob_names: list[str],
) -> tuple[dict[str, dict[str, bytes]], set[str]]:
    """Read blobs across multiple ``(logical_ref, oid)`` pairs via ``git cat-file --batch``.

    Returns ``(blobs_by_ref, oversized_refs)``. Must be called OUTSIDE ``board_lock``.
    """
    if not ref_specs or not blob_names:
        return {}, set()

    queries: list[tuple[str, str, str, str]] = []
    for logical_ref, oid in ref_specs:
        for bname in blob_names:
            spec = f"{oid}:{bname}"
            queries.append((spec, logical_ref, oid, bname))

    check_input = ("\n".join(q[0] for q in queries) + "\n").encode("utf-8")
    chk = _git_plumbing(repo_root, ["cat-file", "--batch-check"], stdin_bytes=check_input)
    if chk.returncode != 0:
        raise RuntimeError(f"git cat-file --batch-check failed: {chk.stderr.decode(errors='replace').strip()}")

    check_lines = chk.stdout.decode("utf-8", errors="replace").splitlines()
    oversized_refs: set[str] = set()
    valid_queries: list[tuple[str, str, str, str]] = []
    for q, line in zip(queries, check_lines):
        spec, logical_ref, _oid, _bname = q
        if line.endswith(" missing"):
            continue
        parts = line.split()
        if len(parts) < 3 or parts[1] != "blob":
            continue
        try:
            size = int(parts[2])
        except ValueError:
            continue
        if size > MAX_SYNC_BLOB_BYTES:
            oversized_refs.add(logical_ref)
            continue
        valid_queries.append(q)

    valid_queries = [q for q in valid_queries if q[1] not in oversized_refs]
    if not valid_queries:
        return {}, oversized_refs

    batch_input = ("\n".join(q[0] for q in valid_queries) + "\n").encode("utf-8")
    bat = _git_plumbing(repo_root, ["cat-file", "--batch"], stdin_bytes=batch_input)
    if bat.returncode != 0:
        raise RuntimeError(f"git cat-file --batch failed: {bat.stderr.decode(errors='replace').strip()}")

    raw = bat.stdout
    pos = 0
    blobs_by_ref: dict[str, dict[str, bytes]] = {}
    for spec, logical_ref, _oid, bname in valid_queries:
        nl = raw.find(b"\n", pos)
        if nl == -1:
            break
        hdr = raw[pos:nl].decode("utf-8", errors="replace")
        pos = nl + 1
        if hdr.endswith(" missing"):
            continue
        parts = hdr.split()
        if len(parts) < 3:
            continue
        try:
            size = int(parts[2])
        except ValueError:
            continue
        data = raw[pos : pos + size]
        pos += size
        if pos < len(raw) and raw[pos : pos + 1] == b"\n":
            pos += 1
        blobs_by_ref.setdefault(logical_ref, {})[bname] = data

    return blobs_by_ref, oversized_refs


def _decode_ref_blobs(
    logical_ref: str,
    blobs: dict[str, bytes],
    *,
    sig_verified: bool,
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], dict[str, dict[str, Any]], dict[str, Any] | None, dict[str, dict[str, Any]]]:
    sessions: dict[str, dict[str, Any]] = {}
    if "presence.json" in blobs:
        try:
            loaded = json.loads(blobs["presence.json"].decode("utf-8", errors="replace"))
            raw_s = loaded.get("sessions") if isinstance(loaded, dict) else None
            if isinstance(raw_s, dict):
                sessions = {str(k): v for k, v in raw_s.items() if isinstance(v, dict)}
        except json.JSONDecodeError:
            sessions = {}

    messages: list[dict[str, Any]] = []
    if "messages.jsonl" in blobs:
        for line in blobs["messages.jsonl"].decode("utf-8", errors="replace").splitlines():
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict) and obj.get("id"):
                obj.pop("trust_tier", None)
                obj["verified_sig"] = bool(sig_verified)
                messages.append(obj)

    reservations: dict[str, dict[str, Any]] = {}
    if "reservations.json" in blobs:
        try:
            loaded_r = json.loads(blobs["reservations.json"].decode("utf-8", errors="replace"))
            raw_r = loaded_r.get("reservations") if isinstance(loaded_r, dict) else None
            if isinstance(raw_r, dict):
                reservations = {str(k): v for k, v in raw_r.items() if isinstance(v, dict)}
        except json.JSONDecodeError:
            reservations = {}

    control: dict[str, Any] | None = None
    if "control.json" in blobs:
        ctrl_text = blobs["control.json"].decode("utf-8", errors="replace")
        if ctrl_text.strip():
            try:
                loaded_c = json.loads(ctrl_text)
                if not isinstance(loaded_c, dict):
                    control = _fail_closed_control_state(
                        f"Non-object remote control.json on {logical_ref} ({type(loaded_c).__name__}); fail-closed pause active"
                    )
                else:
                    c_out = _default_control_state()
                    c_out.update({k: loaded_c[k] for k in c_out if k in loaded_c})
                    c_out["paused"] = bool(c_out.get("paused"))
                    c_out["corrupted"] = bool(c_out.get("corrupted"))
                    # Always stamp verified_sig strictly from local Git signature verification
                    c_out["verified_sig"] = bool(sig_verified)
                    control = _normalize_control_for_lattice(c_out)
            except json.JSONDecodeError as exc:
                control = _fail_closed_control_state(
                    f"Corrupt remote control.json on {logical_ref} ({exc}); fail-closed pause active"
                )

    mod_items: dict[str, dict[str, Any]] = {}
    if "moderation.json" in blobs:
        try:
            loaded_m = json.loads(blobs["moderation.json"].decode("utf-8", errors="replace"))
            raw_items = loaded_m.get("items") if isinstance(loaded_m, dict) else None
            if isinstance(raw_items, dict):
                for k, v in raw_items.items():
                    if isinstance(v, dict):
                        item = dict(v)
                        item.pop("trust_tier", None)
                        item["verified_sig"] = bool(sig_verified)
                        mod_items[str(k)] = item
        except json.JSONDecodeError:
            mod_items = {}

    return sessions, messages, reservations, control, mod_items


def _git_commit_gpgsign_enabled(root: Path) -> bool:
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "config", "--bool", "commit.gpgsign"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return proc.returncode == 0 and proc.stdout.strip().lower() == "true"
    except (OSError, subprocess.SubprocessError):
        return False


def _sync_per_user_refs(
    root: Path,
    *,
    remote: str,
    pull_only: bool,
    push_only: bool,
    transport: BoardTransport | None,
    cfg: dict[str, Any],
    team_cfg: dict[str, Any],
    board_cfg: dict[str, Any],
    user_handle: str | None,
    verify_signatures: bool,
    include_legacy_board: bool,
) -> dict[str, Any]:
    require_signed = bool(team_cfg.get("require_signed_board", False))
    sign_commits = require_signed or bool(board_cfg.get("sign_commits", False)) or _git_commit_gpgsign_enabled(root)
    allowed_signers_path = _resolve_allowed_signers_path(root, team_cfg)
    allowed_sha = _file_sha256(allowed_signers_path)
    need_verify = require_signed or (bool(verify_signatures) and allowed_signers_path is not None and allowed_signers_path.is_file())

    if user_handle is not None and str(user_handle).strip():
        clean_uh = str(user_handle).strip()
        member = eos_config.find_team_member(team_cfg, handle=clean_uh) if team_cfg.get("members") else None
        if member is not None:
            local_handle = member["handle"]
            local_uid = member["uid"]
            local_role = member["role"]
            local_aliases = list(member.get("aliases") or [])
        else:
            local_handle = clean_uh
            local_uid = ""
            local_role = "unknown" if team_cfg["mode"] == "multi_user" and team_cfg.get("members") else "member"
            local_aliases = []
    elif team_cfg["mode"] == "multi_user":
        ident = eos_config.resolve_local_identity(root, cfg)
        local_handle = str(ident.get("handle") or "").strip()
        local_uid = str(ident.get("uid") or "").strip()
        local_role = str(ident.get("role") or "unknown").strip().lower()
        member = eos_config.find_team_member(team_cfg, uid=local_uid, handle=local_handle) if team_cfg.get("members") else None
        local_aliases = list((member or {}).get("aliases") or [])
    else:
        local_handle = _current_user(root)
        local_uid = ""
        local_role = "leader"
        local_aliases = []

    if not pull_only and team_cfg["mode"] == "multi_user" and local_role in ("unknown", "observer"):
        raise BoardPolicyError(
            f"User {local_handle or '?'!r} (role={local_role!r}) cannot push board shard in multi_user mode"
        )

    is_leader = (
        local_role == "leader"
        or _is_leader(root, user=local_handle, agent=local_uid)
        or (team_cfg["mode"] != "multi_user")
    )
    local_user_ref = f"{USER_REFS_PREFIX}{local_handle}"
    local_policy = eos_config.load_local_policy(root)
    ignore_remote_pause = bool(local_policy.get("ignore_remote_pause", False))

    t_sessions: dict[str, dict[str, Any]] = {}
    t_messages: list[dict[str, Any]] = []
    if transport is not None:
        t_sessions, t_messages = transport.pull_remote()

    bdir_unlocked = board_dir(root)
    reg_snapshot = _load_user_registry_unlocked(bdir_unlocked)
    existing_cache_snapshot = _load_verified_refs_unlocked(bdir_unlocked).get("refs", {})

    fetched = False
    pushed = False
    commit_oid: str | None = None
    all_conflicts: list[dict[str, Any]] = []
    all_quarantined: list[dict[str, Any]] = []
    synced_refs: list[str] = []
    pushed_refs: list[str] = []
    cache_hits: list[str] = []
    final_sessions: dict[str, dict[str, Any]] = {}
    final_messages: list[dict[str, Any]] = []
    final_reservations: dict[str, dict[str, Any]] = {}
    final_control: dict[str, Any] = _default_control_state()
    final_verified_refs: dict[str, dict[str, Any]] = dict(existing_cache_snapshot)

    for attempt in range(2):
        remote_refs: list[tuple[str, str]] = []
        decoded_refs: dict[str, tuple[dict[str, dict[str, Any]], list[dict[str, Any]], dict[str, dict[str, Any]], dict[str, Any] | None, dict[str, dict[str, Any]], bool, str]] = {}
        attempt_quarantine: list[dict[str, Any]] = []
        attempt_verified_updates: dict[str, dict[str, Any]] = {}
        remote_user_oids: dict[str, str] = {}

        # 1. Network fetch + for-each-ref + verify-commit + cat-file --batch OUTSIDE board_lock
        if not push_only or attempt > 0:
            try:
                f_proc = _git_plumbing(
                    root,
                    ["fetch", "--prune", "--force", remote, "+refs/eos/*:refs/eos/_remote/*"],
                    timeout=GIT_NETWORK_TIMEOUT_SECONDS,
                )
            except subprocess.TimeoutExpired as exc:
                raise RuntimeError(f"git fetch {remote} refs/eos/* timed out after {GIT_NETWORK_TIMEOUT_SECONDS}s") from exc
            if f_proc.returncode == 0:
                fetched = True
                enum_proc = _git_plumbing(
                    root,
                    ["for-each-ref", "--format=%(refname) %(objectname)", "refs/eos/_remote/"],
                )
                if enum_proc.returncode == 0:
                    for line in enum_proc.stdout.decode("utf-8", errors="replace").splitlines():
                        parts = line.strip().split()
                        if len(parts) != 2:
                            continue
                        rname, oid = parts
                        if rname.startswith("refs/eos/_remote/users/"):
                            logical = USER_REFS_PREFIX + rname[len("refs/eos/_remote/users/"):]
                            remote_refs.append((logical, oid))
                            remote_user_oids[logical] = oid
                        elif rname == "refs/eos/_remote/control":
                            remote_refs.append((CONTROL_GIT_REF, oid))
                            remote_user_oids[CONTROL_GIT_REF] = oid
                        elif rname == "refs/eos/_remote/board" and include_legacy_board:
                            remote_refs.append((DEFAULT_GIT_BOARD_REF, oid))

            # Check verified_refs cache & verify changed refs OUTSIDE board_lock
            refs_to_read: list[tuple[str, str]] = []
            sig_state_by_ref: dict[str, tuple[bool, str]] = {}
            for logical_ref, oid in remote_refs:
                if logical_ref not in synced_refs:
                    synced_refs.append(logical_ref)
                cached = final_verified_refs.get(logical_ref)
                if cached and cached.get("oid") == oid and cached.get("allowed_signers_sha256") == allowed_sha:
                    if need_verify:
                        if cached.get("verified") is True:
                            if logical_ref not in cache_hits:
                                cache_hits.append(logical_ref)
                            continue
                    else:
                        if cached.get("ingested") is True or cached.get("verified") is True:
                            if logical_ref not in cache_hits:
                                cache_hits.append(logical_ref)
                            continue

                if need_verify:
                    ok_sig, principal, err_sig = _verify_git_commit_ssh(root, oid, allowed_signers_path)
                    if not ok_sig:
                        attempt_quarantine.append({
                            "kind": "unsigned_or_invalid_signature",
                            "ref": logical_ref,
                            "oid": oid,
                            "reason": err_sig,
                        })
                        continue
                    # Assert signer principal matches ref owner
                    if logical_ref.startswith(USER_REFS_PREFIX):
                        shard_handle = logical_ref[len(USER_REFS_PREFIX):]
                        if team_cfg.get("members"):
                            member = eos_config.find_team_member(team_cfg, handle=shard_handle)
                            if member is None:
                                attempt_quarantine.append({
                                    "kind": "unknown_user_ref",
                                    "ref": logical_ref,
                                    "oid": oid,
                                    "reason": f"User ref {logical_ref!r} has no matching team member",
                                })
                                continue
                        allowed_principals = _allowed_identities_for_handle(
                            shard_handle, team_cfg, reg_snapshot, include_emails=True
                        )
                    elif logical_ref == CONTROL_GIT_REF:
                        leader_tok = str(team_cfg.get("leader") or "").strip()
                        if not leader_tok:
                            attempt_quarantine.append({
                                "kind": "unverified_control_ref",
                                "ref": logical_ref,
                                "oid": oid,
                                "reason": "No team.leader configured to verify refs/eos/control",
                            })
                            continue
                        leader_member = eos_config.find_team_member(team_cfg, handle=leader_tok) or eos_config.find_team_member(
                            team_cfg, uid=leader_tok
                        )
                        leader_handle = str((leader_member or {}).get("handle") or leader_tok)
                        allowed_principals = _allowed_identities_for_handle(
                            leader_handle, team_cfg, reg_snapshot, include_emails=True
                        )
                    else:
                        # Legacy refs/eos/board in signed mode: allow any authorized team member principal
                        allowed_principals = set()
                        for m in team_cfg.get("members") or []:
                            if isinstance(m, dict):
                                allowed_principals |= _allowed_identities_for_handle(
                                    str(m.get("handle") or ""), team_cfg, reg_snapshot, include_emails=True
                                )
                    if principal.strip().lower() not in allowed_principals:
                        attempt_quarantine.append({
                            "kind": "signer_principal_mismatch",
                            "ref": logical_ref,
                            "oid": oid,
                            "signer": principal,
                            "reason": f"Verified signer {principal!r} is not authorized for {logical_ref!r}",
                        })
                        continue
                    sig_state_by_ref[logical_ref] = (True, principal)
                else:
                    sig_state_by_ref[logical_ref] = (False, "")

                refs_to_read.append((logical_ref, oid))

            blobs_by_ref, oversized_refs = _read_refs_batch(
                root,
                refs_to_read,
                ["presence.json", "messages.jsonl", "reservations.json", "control.json", "moderation.json"],
            )
            for oref in sorted(oversized_refs):
                attempt_quarantine.append({
                    "kind": "oversized_blob",
                    "ref": oref,
                    "oid": remote_user_oids.get(oref, ""),
                    "reason": f"Blob on {oref} exceeds MAX_SYNC_BLOB_BYTES ({MAX_SYNC_BLOB_BYTES})",
                })
            for logical_ref, oid in refs_to_read:
                if logical_ref in oversized_refs:
                    continue
                sig_ok, signer_p = sig_state_by_ref.get(logical_ref, (False, ""))
                r_blobs = blobs_by_ref.get(logical_ref, {})
                sess, msgs, ress, ctrl, mods = _decode_ref_blobs(logical_ref, r_blobs, sig_verified=sig_ok)
                decoded_refs[logical_ref] = (sess, msgs, ress, ctrl, mods, sig_ok, signer_p)
                attempt_verified_updates[logical_ref] = {
                    "oid": oid,
                    "allowed_signers_sha256": allowed_sha,
                    "verified": bool(sig_ok),
                    "ingested": True,
                    "signer": signer_p,
                    "verified_at": _utc_iso(),
                }

        # 2. Local merge + atomic writes + local commit-tree INSIDE board_lock
        with board_lock(root) as bdir:
            local_sessions = _load_presence_unlocked(bdir)
            local_messages = _load_messages_unlocked(bdir)
            local_reservations = _load_reservations_unlocked(bdir)
            local_control = _load_control_unlocked(bdir)
            local_mod = _load_moderation_unlocked(bdir)
            mod_items = dict(local_mod["items"])
            users_reg = _load_user_registry_unlocked(bdir)
            verified_refs_data = _load_verified_refs_unlocked(bdir)
            verified_refs_map = dict(verified_refs_data["refs"])

            if attempt == 0:
                if t_sessions:
                    local_sessions = _merge_presence(local_sessions, t_sessions)
                if t_messages:
                    pending_t: list[dict[str, Any]] = []
                    quar_t: list[dict[str, Any]] = []
                    local_messages = _merge_messages(
                        local_messages,
                        t_messages,
                        repo_root=root,
                        cfg=cfg,
                        pending_moderation_out=pending_t,
                        quarantined_out=quar_t,
                    )
                    for p_item in pending_t:
                        pid = str(p_item.get("id") or "")
                        if pid and pid not in mod_items:
                            mod_items[pid] = p_item
                    attempt_quarantine.extend(quar_t)

            for logical_ref, (r_sess, r_msgs, r_res, r_ctrl, r_mods, sig_ok, _signer) in decoded_refs.items():
                if logical_ref.startswith(USER_REFS_PREFIX):
                    shard_handle = logical_ref[len(USER_REFS_PREFIX):]
                    allowed_ids = _allowed_identities_for_handle(shard_handle, team_cfg, users_reg)

                    # Assert every record in refs/eos/users/<handle> belongs to <handle>
                    clean_sess: dict[str, dict[str, Any]] = {}
                    for sk, srec in r_sess.items():
                        su = str(srec.get("user") or "").strip().lower()
                        suid = str(srec.get("uid") or "").strip().lower()
                        if su in allowed_ids or (suid and suid in allowed_ids and (not su or su in allowed_ids)):
                            clean_sess[sk] = srec
                        else:
                            attempt_quarantine.append({
                                "kind": "spoofed_presence",
                                "ref": logical_ref,
                                "expected_handle": shard_handle,
                                "record": srec,
                            })

                    clean_msgs: list[dict[str, Any]] = []
                    for m in r_msgs:
                        mu = str(m.get("from_user") or "").strip().lower()
                        muid = str(m.get("from_uid") or "").strip().lower()
                        if mu in allowed_ids and (not muid or muid in allowed_ids):
                            clean_msgs.append(m)
                        else:
                            attempt_quarantine.append({
                                "kind": "spoofed_message",
                                "ref": logical_ref,
                                "expected_handle": shard_handle,
                                "record": m,
                            })

                    clean_res: dict[str, dict[str, Any]] = {}
                    for rk, rrec in r_res.items():
                        ru = str(rrec.get("user") or "").strip().lower()
                        ruid = str(rrec.get("uid") or "").strip().lower()
                        if ru in allowed_ids and (not ruid or ruid in allowed_ids):
                            clean_res[rk] = rrec
                        else:
                            attempt_quarantine.append({
                                "kind": "spoofed_reservation",
                                "ref": logical_ref,
                                "expected_handle": shard_handle,
                                "record": rrec,
                            })

                    if r_ctrl is not None and (r_ctrl.get("paused") or r_ctrl.get("control_id")):
                        attempt_quarantine.append({
                            "kind": "unauthorized_control_in_user_shard",
                            "ref": logical_ref,
                            "expected_handle": shard_handle,
                            "record": r_ctrl,
                        })

                    local_sessions = _merge_presence(local_sessions, clean_sess)
                    pending_u: list[dict[str, Any]] = []
                    quar_u: list[dict[str, Any]] = []
                    local_messages = _merge_messages(
                        local_messages,
                        clean_msgs,
                        repo_root=root,
                        cfg=cfg,
                        trusted_control=False,
                        pending_moderation_out=pending_u,
                        quarantined_out=quar_u,
                    )
                    for p_item in pending_u:
                        pid = str(p_item.get("id") or "")
                        if pid and pid not in mod_items:
                            mod_items[pid] = p_item
                    attempt_quarantine.extend(quar_u)

                    for mk, mitem in r_mods.items():
                        mu = str(mitem.get("from_user") or "").strip().lower()
                        muid = str(mitem.get("from_uid") or "").strip().lower()
                        if mu in allowed_ids and (not muid or muid in allowed_ids):
                            existing_m = mod_items.get(mk)
                            if existing_m is None:
                                clean_item = dict(mitem)
                                clean_item["approval_state"] = "pending_moderation"
                                clean_item["approved_by"] = None
                                clean_item["approved_at"] = None
                                mod_items[mk] = clean_item
                        else:
                            attempt_quarantine.append({
                                "kind": "spoofed_moderation_item",
                                "ref": logical_ref,
                                "expected_handle": shard_handle,
                                "record": mitem,
                            })

                    local_reservations, conflicts = _merge_reservations(local_reservations, clean_res, repo_root=root)
                    for c in conflicts:
                        if c not in all_conflicts:
                            all_conflicts.append(c)

                elif logical_ref == CONTROL_GIT_REF:
                    if r_ctrl is not None:
                        ctrl_actor = str(r_ctrl.get("paused_by") if r_ctrl.get("paused") else r_ctrl.get("resumed_by") or "").strip()
                        if team_cfg["mode"] == "multi_user":
                            # Derive authority_rank locally from team_cfg; never trust remote rank
                            local_rank = eos_config.member_authority_rank(team_cfg, handle=ctrl_actor)
                            if not _is_leader(root, user=ctrl_actor) and not sig_ok:
                                attempt_quarantine.append({
                                    "kind": "non_leader_control_state",
                                    "ref": logical_ref,
                                    "record": r_ctrl,
                                })
                                r_ctrl = None
                            else:
                                r_ctrl = dict(r_ctrl)
                                r_ctrl["authority_rank"] = local_rank
                        if r_ctrl is not None:
                            if ignore_remote_pause and r_ctrl.get("paused") and not local_control.get("paused"):
                                pass
                            else:
                                local_control = _merge_control(local_control, r_ctrl)

                    # Process leader moderation receipts from refs/eos/control
                    for mk, mitem in r_mods.items():
                        st = str(mitem.get("approval_state") or "").strip().lower()
                        decider = str(mitem.get("approved_by") if st == "approved" else mitem.get("rejected_by") or "").strip()
                        if team_cfg["mode"] == "multi_user" and not _is_leader(root, user=decider) and not sig_ok:
                            attempt_quarantine.append({
                                "kind": "non_leader_moderation_receipt",
                                "ref": logical_ref,
                                "record": mitem,
                            })
                            continue
                        if st in ("approved", "rejected"):
                            mod_items[mk] = dict(mitem)
                            if st == "approved":
                                live_msg = {
                                    k: v
                                    for k, v in mitem.items()
                                    if k not in ("item_id", "rejected_by", "rejected_at", "rejection_reason")
                                }
                                live_msg["id"] = str(live_msg.get("id") or mk)
                                local_messages = _merge_messages(
                                    local_messages,
                                    [live_msg],
                                    repo_root=root,
                                    cfg=cfg,
                                    trusted_control=True,
                                )

                elif logical_ref == DEFAULT_GIT_BOARD_REF:
                    # Legacy single ref (only ingested here when not rejected by signing)
                    local_sessions = _merge_presence(local_sessions, r_sess)
                    pending_l: list[dict[str, Any]] = []
                    quar_l: list[dict[str, Any]] = []
                    local_messages = _merge_messages(
                        local_messages,
                        r_msgs,
                        repo_root=root,
                        cfg=cfg,
                        trusted_control=False,
                        pending_moderation_out=pending_l,
                        quarantined_out=quar_l,
                    )
                    for p_item in pending_l:
                        pid = str(p_item.get("id") or "")
                        if pid and pid not in mod_items:
                            mod_items[pid] = p_item
                    attempt_quarantine.extend(quar_l)
                    local_reservations, conflicts = _merge_reservations(local_reservations, r_res, repo_root=root)
                    for c in conflicts:
                        if c not in all_conflicts:
                            all_conflicts.append(c)

            if attempt_quarantine:
                _write_quarantine_records_unlocked(bdir, attempt_quarantine)
                all_quarantined.extend(attempt_quarantine)

            if attempt_verified_updates:
                verified_refs_map.update(attempt_verified_updates)
                verified_refs_data["refs"] = verified_refs_map
                _save_verified_refs_unlocked(bdir, verified_refs_data)
                final_verified_refs = dict(verified_refs_map)

            local_mod["items"] = mod_items
            _save_moderation_unlocked(bdir, local_mod)
            _save_presence_unlocked(bdir, local_sessions)
            _save_messages_unlocked(bdir, local_messages)
            _save_reservations_unlocked(bdir, local_reservations)
            _save_control_unlocked(bdir, local_control)

            final_sessions = local_sessions
            final_messages = local_messages
            final_reservations = local_reservations
            final_control = local_control

            to_push: list[str] = []
            if not pull_only:
                own_tokens = {local_handle.lower(), local_uid.lower(), *(a.lower() for a in local_aliases)} - {""}
                own_sessions = {
                    k: v
                    for k, v in local_sessions.items()
                    if str(v.get("user") or "").strip().lower() in own_tokens
                    or (local_uid and str(v.get("uid") or "").strip().lower() == local_uid.lower())
                }
                own_messages = [
                    m
                    for m in local_messages
                    if str(m.get("from_user") or "").strip().lower() in own_tokens
                    or (local_uid and str(m.get("from_uid") or "").strip().lower() == local_uid.lower())
                ]
                own_reservations = {
                    k: v
                    for k, v in local_reservations.items()
                    if str(v.get("user") or "").strip().lower() in own_tokens
                    or (local_uid and str(v.get("uid") or "").strip().lower() == local_uid.lower())
                }
                own_pending_mod = {
                    k: v
                    for k, v in mod_items.items()
                    if v.get("approval_state") == "pending_moderation"
                    and (
                        str(v.get("from_user") or "").strip().lower() in own_tokens
                        or (local_uid and str(v.get("from_uid") or "").strip().lower() == local_uid.lower())
                    )
                }
                own_mod_bytes = (
                    json.dumps({"schema_version": 1, "updated_at": _utc_iso(), "items": own_pending_mod}, indent=2, ensure_ascii=False)
                    + "\n"
                ).encode("utf-8")

                user_parent = remote_user_oids.get(local_user_ref)
                if user_parent is None:
                    cur_u = _git_plumbing(root, ["rev-parse", "--verify", local_user_ref])
                    if cur_u.returncode == 0:
                        user_parent = cur_u.stdout.decode().strip()

                commit_oid = _write_git_ref_snapshot(
                    root,
                    local_user_ref,
                    own_sessions,
                    own_messages,
                    own_reservations,
                    control=None,
                    parent_sha=user_parent,
                    sign_commit=sign_commits,
                    require_signed=require_signed,
                    extra_blobs={"moderation.json": own_mod_bytes} if own_pending_mod else None,
                    include_control=False,
                )
                to_push.append(local_user_ref)

                if is_leader:
                    leader_receipts = {
                        k: v for k, v in mod_items.items() if v.get("approval_state") in ("approved", "rejected")
                    }
                    ctrl_mod_bytes = (
                        json.dumps({"schema_version": 1, "updated_at": _utc_iso(), "items": leader_receipts}, indent=2, ensure_ascii=False)
                        + "\n"
                    ).encode("utf-8")
                    ctrl_parent = remote_user_oids.get(CONTROL_GIT_REF)
                    if ctrl_parent is None:
                        cur_c = _git_plumbing(root, ["rev-parse", "--verify", CONTROL_GIT_REF])
                        if cur_c.returncode == 0:
                            ctrl_parent = cur_c.stdout.decode().strip()
                    _write_git_ref_snapshot(
                        root,
                        CONTROL_GIT_REF,
                        {},
                        [],
                        {},
                        control=local_control,
                        parent_sha=ctrl_parent,
                        sign_commit=sign_commits,
                        require_signed=require_signed,
                        extra_blobs={"moderation.json": ctrl_mod_bytes},
                        include_control=True,
                    )
                    to_push.append(CONTROL_GIT_REF)

        if pull_only:
            break

        # 3. Network push OUTSIDE board_lock
        push_specs = [f"{r}:{r}" for r in to_push]
        try:
            p_proc = _git_plumbing(
                root,
                ["push", remote, *push_specs],
                timeout=GIT_NETWORK_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"git push {remote} {push_specs} timed out after {GIT_NETWORK_TIMEOUT_SECONDS}s") from exc
        if p_proc.returncode == 0:
            pushed = True
            pushed_refs = list(to_push)
            break
        if attempt == 1:
            raise RuntimeError(f"git push {remote} {push_specs} failed: {p_proc.stderr.decode(errors='replace').strip()}")

    return {
        "remote": remote,
        "ref": local_user_ref,
        "refs_synced": synced_refs,
        "pushed_refs": pushed_refs,
        "fetched": fetched,
        "pushed": pushed,
        "commit": commit_oid,
        "sessions": len(final_sessions),
        "messages": len(final_messages),
        "reservations": len(final_reservations),
        "paused": bool(final_control.get("paused")),
        "reservation_conflicts": all_conflicts,
        "quarantined_count": len(all_quarantined),
        "quarantined": all_quarantined,
        "cache_hits": cache_hits,
        "verified_refs": final_verified_refs,
    }


def sync_git_ref(
    repo_root: Path | str,
    *,
    remote: str = "origin",
    ref: str = DEFAULT_GIT_BOARD_REF,
    pull_only: bool = False,
    push_only: bool = False,
    transport: BoardTransport | None = None,
    user_handle: str | None = None,
    verify_signatures: bool = True,
    include_legacy_board: bool = True,
) -> dict[str, Any]:
    """Sync ``.eos-board/`` via isolated orphan Git refs.

    - Solo mode (default): syncs legacy ``refs/eos/board`` identically (zero friction).
    - ``multi_user`` mode (or ``board.layout == "per_user_refs"``): each user pushes only
      their own shard to ``refs/eos/users/<handle>`` and the Leader pushes global control /
      moderation receipts to ``refs/eos/control`` (sibling namespaces with zero D/F collision
      against ``refs/eos/board``).

    Runs ``git fetch``, ``git push``, ``git for-each-ref``, ``git cat-file --batch``, and
    ``git verify-commit`` strictly OUTSIDE ``board_lock`` (``timeout=30``, ``GIT_TERMINAL_PROMPT=0``).
    """
    root = resolve_primary_repo_root(repo_root)
    cfg = _load_repo_cfg(root)
    team_cfg = eos_config.load_team_config(cfg)
    board_cfg = cfg.get("board") if isinstance(cfg.get("board"), dict) else {}
    is_per_user_layout = (team_cfg["mode"] == "multi_user") or (
        str(board_cfg.get("layout") or "").strip() == "per_user_refs"
    )
    if is_per_user_layout and ref == DEFAULT_GIT_BOARD_REF:
        return _sync_per_user_refs(
            root,
            remote=remote,
            pull_only=pull_only,
            push_only=push_only,
            transport=transport,
            cfg=cfg,
            team_cfg=team_cfg,
            board_cfg=board_cfg,
            user_handle=user_handle,
            verify_signatures=verify_signatures,
            include_legacy_board=include_legacy_board,
        )

    require_signed = bool(team_cfg.get("require_signed_board", False))
    sign_commits = require_signed or bool(board_cfg.get("sign_commits", False)) or _git_commit_gpgsign_enabled(root)
    allowed_signers_path = _resolve_allowed_signers_path(root, team_cfg)
    need_verify = require_signed or (
        bool(verify_signatures) and allowed_signers_path is not None and allowed_signers_path.is_file()
    )

    remote_tracking = "refs/eos/_remote_board"
    fetched = False
    pushed = False
    commit_oid: str | None = None
    all_conflicts: list[dict[str, Any]] = []
    all_quarantined: list[dict[str, Any]] = []

    t_sessions: dict[str, dict[str, Any]] = {}
    t_messages: list[dict[str, Any]] = []
    if transport is not None:
        t_sessions, t_messages = transport.pull_remote()

    final_sessions: dict[str, dict[str, Any]] = {}
    final_messages: list[dict[str, Any]] = []
    final_reservations: dict[str, dict[str, Any]] = {}
    final_control: dict[str, Any] = _default_control_state()

    for attempt in range(2):
        remote_sha: str | None = None
        r_sessions: dict[str, dict[str, Any]] = {}
        r_messages: list[dict[str, Any]] = []
        r_reservations: dict[str, dict[str, Any]] = {}
        r_control: dict[str, Any] | None = None

        # 1. Network fetch + verify + blob decode OUTSIDE board_lock
        if not push_only or attempt > 0:
            try:
                f_proc = _git_plumbing(
                    root,
                    ["fetch", "--force", remote, f"{ref}:{remote_tracking}"],
                    timeout=GIT_NETWORK_TIMEOUT_SECONDS,
                )
            except subprocess.TimeoutExpired as exc:
                raise RuntimeError(f"git fetch {remote} {ref} timed out after {GIT_NETWORK_TIMEOUT_SECONDS}s") from exc
            if f_proc.returncode == 0:
                fetched = True
                rev = _git_plumbing(root, ["rev-parse", "--verify", remote_tracking])
                if rev.returncode == 0:
                    remote_sha = rev.stdout.decode().strip()
                    sig_ok = False
                    if need_verify:
                        sig_ok, _principal, err_sig = _verify_git_commit_ssh(root, remote_sha, allowed_signers_path)
                        if not sig_ok:
                            all_quarantined.append({
                                "kind": "unsigned_or_invalid_signature",
                                "ref": ref,
                                "oid": remote_sha,
                                "reason": err_sig,
                            })
                            remote_sha = None
                    if remote_sha is not None:
                        r_sessions, r_messages, r_reservations, r_control = _read_git_ref_board(root, remote_tracking)
                        for rm in r_messages:
                            rm.pop("trust_tier", None)
                            rm["verified_sig"] = bool(sig_ok)

        # 2. Local merge + atomic write + local commit-tree INSIDE board_lock
        with board_lock(root) as bdir:
            local_sessions = _load_presence_unlocked(bdir)
            local_messages = _load_messages_unlocked(bdir)
            local_reservations = _load_reservations_unlocked(bdir)
            local_control = _load_control_unlocked(bdir)

            if attempt == 0:
                if t_sessions:
                    local_sessions = _merge_presence(local_sessions, t_sessions)
                if t_messages:
                    local_messages = _merge_messages(local_messages, t_messages, repo_root=root, cfg=cfg)

            if remote_sha is not None and r_control is not None:
                local_sessions = _merge_presence(local_sessions, r_sessions)
                local_messages = _merge_messages(local_messages, r_messages, repo_root=root, cfg=cfg)
                local_reservations, conflicts = _merge_reservations(
                    local_reservations,
                    r_reservations,
                    repo_root=root,
                )
                local_control = _merge_control(local_control, r_control)
                for c in conflicts:
                    if c not in all_conflicts:
                        all_conflicts.append(c)

            if all_quarantined:
                _write_quarantine_records_unlocked(bdir, all_quarantined)

            _save_presence_unlocked(bdir, local_sessions)
            _save_messages_unlocked(bdir, local_messages)
            _save_reservations_unlocked(bdir, local_reservations)
            _save_control_unlocked(bdir, local_control)

            final_sessions = local_sessions
            final_messages = local_messages
            final_reservations = local_reservations
            final_control = local_control

            if not pull_only:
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
                    sign_commit=sign_commits,
                    require_signed=require_signed,
                )

        if pull_only:
            break

        # 3. Network push OUTSIDE board_lock
        try:
            p_proc = _git_plumbing(
                root,
                ["push", remote, f"{ref}:{ref}"],
                timeout=GIT_NETWORK_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"git push {remote} {ref} timed out after {GIT_NETWORK_TIMEOUT_SECONDS}s") from exc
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
        "sessions": len(final_sessions),
        "messages": len(final_messages),
        "reservations": len(final_reservations),
        "paused": bool(final_control.get("paused")),
        "reservation_conflicts": all_conflicts,
        "quarantined_count": len(all_quarantined),
        "quarantined": all_quarantined,
    }
