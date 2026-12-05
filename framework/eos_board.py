"""Cross-session presence registry and message board for multi-IDE / multi-device EOS runs.

Phase 1 (Local, zero dependencies):
- Stores ephemeral presence, append-only messages, and per-agent read cursors inside
  gitignored ``.eos-board/`` at the primary checkout root (resolved via
  ``git rev-parse --git-common-dir`` so every linked ``git worktree`` and IDE shares
  one live board with zero Git commit noise).
- Serialized via advisory POSIX ``flock`` and crash-safe atomic writes (``_atomic.py``).
- Auto-quiet when running solo: ``active_peer_summary()`` sets ``should_surface = False``
  when fewer than two distinct sessions are active and no unread direct messages exist.

Phase 2 (Cross-device / multi-user sync):
- Zero-infra Git-ref sync (``sync_git_ref()``) merges presence (last-write-wins by
  ``last_seen``) and messages (set-union deduplicated by ``id``) onto an isolated
  orphan ref (default ``refs/eos/board``) using Git plumbing—never modifying ``main``
  or any working tree.
- Pluggable ``BoardTransport`` interface (``board.transport`` in ``eos_repo_config.yaml``)
  for optional real-time adapters (e.g., Redis, NATS, or HTTP relay) without adding
  dependencies to core EOS.
"""

from __future__ import annotations

import contextlib
import getpass
import importlib
import json
import os
import secrets
import socket
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - Windows fallback
    _fcntl = None

from _atomic import atomic_write_json, atomic_write_text

BOARD_DIR_NAME = ".eos-board"
DEFAULT_PRESENCE_TTL_SECONDS = 1800
DEFAULT_GIT_BOARD_REF = "refs/eos/board"
MAX_BOARD_MESSAGES = 500
VALID_MESSAGE_KINDS = ("note", "handoff", "warning", "request")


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


def _save_messages_unlocked(bdir: Path, messages: list[dict[str, Any]]) -> None:
    trimmed = messages[-MAX_BOARD_MESSAGES:]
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
            "tool": (tool or (existing or {}).get("tool") or "").strip() or None,
            "user": eff_user,
            "host": eff_host,
            "session_id": eff_sid or (existing or {}).get("session_id"),
            "epic": epic if epic is not None else (existing or {}).get("epic"),
            "card": card if card is not None else (existing or {}).get("card"),
            "owns_paths": list(owns_paths) if owns_paths is not None else list((existing or {}).get("owns_paths") or []),
            "worktree": worktree if worktree is not None else (existing or {}).get("worktree"),
            "branch": branch if branch is not None else (existing or {}).get("branch"),
            "status": status,
            "note": (note or "").strip() or None,
            "started_at": (existing or {}).get("started_at") or now_str,
            "last_seen": now_str,
        }
        if status in ("released", "offline"):
            record["card"] = None
            record["owns_paths"] = []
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
    cutoff = _utc_now() - timedelta(seconds=max(1, ttl_seconds))
    sessions = _load_presence_unlocked(bdir)
    out: list[dict[str, Any]] = []
    for rec in sessions.values():
        seen = _parse_iso(rec.get("last_seen"))
        is_fresh = seen is not None and seen >= cutoff
        is_active = rec.get("status") == "active" and is_fresh
        if include_inactive or is_active:
            enriched = dict(rec)
            enriched["is_active"] = is_active
            enriched["age_seconds"] = int((_utc_now() - seen).total_seconds()) if seen else None
            out.append(enriched)
    out.sort(key=lambda r: (not r.get("is_active", False), str(r.get("last_seen") or "")), reverse=False)
    out.sort(key=lambda r: str(r.get("last_seen") or ""), reverse=True)
    out.sort(key=lambda r: not r.get("is_active", False))
    return out


def post_message(
    repo_root: Path | str,
    *,
    from_agent: str,
    message: str,
    to: str = "@all",
    kind: str = "note",
    tool: str | None = None,
    session_id: str | None = None,
    user: str | None = None,
    host: str | None = None,
    epic: str | None = None,
    card: str | None = None,
    paths: list[str] | None = None,
    transport: BoardTransport | None = None,
) -> dict[str, Any]:
    """Append a cross-session message atomically and refresh sender presence."""
    clean_from = str(from_agent or "").strip()
    clean_msg = str(message or "").strip()
    if not clean_from:
        raise ValueError("--from is required when posting to the board")
    if not clean_msg:
        raise ValueError("--message must not be empty")
    norm_kind = str(kind or "note").strip().lower()
    if norm_kind not in VALID_MESSAGE_KINDS:
        raise ValueError(f"--kind must be one of {', '.join(VALID_MESSAGE_KINDS)}")
    clean_to = str(to or "@all").strip() or "@all"
    root = resolve_primary_repo_root(repo_root)
    eff_host = (host or "").strip() or _current_host()
    eff_user = (user or "").strip() or _current_user(root)
    now = _utc_now()
    msg_id = f"MSG-{now.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}"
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
        "message": clean_msg,
    }
    with board_lock(root) as bdir:
        messages = _load_messages_unlocked(bdir)
        messages.append(entry)
        _save_messages_unlocked(bdir, messages)
    record_presence(
        root,
        agent=clean_from,
        status="active",
        tool=tool,
        session_id=session_id,
        user=eff_user,
        host=eff_host,
        epic=epic,
        card=card,
        owns_paths=paths if paths else None,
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
    limit: int = 20,
    since_ts: str | None = None,
) -> list[dict[str, Any]]:
    """Read board messages, optionally filtered to a recipient and unread cursor."""
    root = resolve_primary_repo_root(repo_root)
    bdir = board_dir(root)
    if not _messages_path(bdir).is_file():
        return []
    messages = _load_messages_unlocked(bdir)
    cursors = _load_cursors_unlocked(bdir)
    cursor_ts: str | None = None
    cursor_id: str | None = None
    if unread_only and for_agent:
        cur = cursors.get(for_agent.strip()) or {}
        cursor_ts = cur.get("last_read_ts")
        cursor_id = cur.get("last_read_id")

    out: list[dict[str, Any]] = []
    for msg in messages:
        if for_agent and not _message_targets_agent(msg, for_agent):
            continue
        if for_agent and unread_only and msg.get("from_agent") == for_agent.strip():
            continue
        ts = str(msg.get("ts") or "")
        mid = str(msg.get("id") or "")
        if since_ts and ts <= since_ts:
            continue
        if unread_only and cursor_ts:
            if ts < cursor_ts or (ts == cursor_ts and cursor_id and mid <= cursor_id):
                continue
        out.append(msg)
    return out[-max(1, limit):]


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
    clean_for = (for_agent or "").strip() or None
    peers = [r for r in active if not clean_for or r.get("agent") != clean_for]
    unread = read_messages(repo_root, for_agent=clean_for, unread_only=True, limit=10) if clean_for else []
    if not clean_for and len(active) >= 2:
        unread = read_messages(repo_root, limit=5)
    distinct_agents = {str(r.get("agent") or r.get("key")) for r in active}
    should_surface = (len(distinct_agents) >= 2) or (bool(clean_for) and (bool(peers) or bool(unread)))
    return {
        "active_count": len(active),
        "active": active,
        "peers": peers,
        "unread": unread,
        "should_surface": should_surface,
    }


def format_peer_banner(summary: dict[str, Any]) -> list[str]:
    """Format a compact CLI banner for active peer sessions and unread cross-session messages."""
    if not summary.get("should_surface"):
        return []
    lines: list[str] = []
    active = summary.get("active") or []
    if active:
        lines.append(f"ACTIVE CROSS-SESSION PRESENCE ({len(active)}):")
        for r in active:
            who = f"{r.get('agent')} ({r.get('tool') or 'cli'} · {r.get('user')}@{r.get('host')})"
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
            lines.append(
                f"  - [{m.get('id')} {m.get('ts')}] {m.get('from_agent')} -> {m.get('to')}: {m.get('message')}"
            )
    return lines


def collect_board_snapshot(
    repo_root: Path | str,
    *,
    ttl_seconds: int = DEFAULT_PRESENCE_TTL_SECONDS,
    message_limit: int = 30,
) -> dict[str, Any]:
    """Read-only JSON-serializable board snapshot for the local EOS Dashboard."""
    active = list_presence(repo_root, ttl_seconds=ttl_seconds, include_inactive=False)
    messages = read_messages(repo_root, limit=message_limit)
    return {
        "active_count": len(active),
        "presence": active,
        "messages": messages,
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


def _read_git_ref_board(repo_root: Path, ref: str) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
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
    return sessions, messages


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


def _write_git_ref_snapshot(
    repo_root: Path,
    ref: str,
    sessions: dict[str, dict[str, Any]],
    messages: list[dict[str, Any]],
    parent_sha: str | None = None,
) -> str:
    pres_bytes = (
        json.dumps({"schema_version": 1, "updated_at": _utc_iso(), "sessions": sessions}, indent=2, ensure_ascii=False)
        + "\n"
    ).encode("utf-8")
    msg_bytes = "".join(
        json.dumps(m, ensure_ascii=False, separators=(",", ":")) + "\n" for m in messages
    ).encode("utf-8")

    b_pres = _git_plumbing(repo_root, ["hash-object", "-w", "--stdin"], stdin_bytes=pres_bytes)
    if b_pres.returncode != 0:
        raise RuntimeError(f"git hash-object presence failed: {b_pres.stderr.decode(errors='replace')}")
    b_msg = _git_plumbing(repo_root, ["hash-object", "-w", "--stdin"], stdin_bytes=msg_bytes)
    if b_msg.returncode != 0:
        raise RuntimeError(f"git hash-object messages failed: {b_msg.stderr.decode(errors='replace')}")

    pres_oid = b_pres.stdout.decode().strip()
    msg_oid = b_msg.stdout.decode().strip()
    tree_input = f"100644 blob {msg_oid}\tmessages.jsonl\n100644 blob {pres_oid}\tpresence.json\n".encode("utf-8")
    t_proc = _git_plumbing(repo_root, ["mktree"], stdin_bytes=tree_input)
    if t_proc.returncode != 0:
        raise RuntimeError(f"git mktree failed: {t_proc.stderr.decode(errors='replace')}")
    tree_oid = t_proc.stdout.decode().strip()

    commit_args = ["commit-tree", tree_oid, "-m", f"eos(board): sync {len(sessions)} session(s), {len(messages)} message(s)"]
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
    """Sync ``.eos-board/`` across devices via an isolated orphan Git ref (default ``refs/eos/board``).

    Never modifies ``main`` or any working tree. Retries once on non-fast-forward remote push race.
    """
    root = resolve_primary_repo_root(repo_root)
    remote_tracking = "refs/eos/_remote_board"
    fetched = False
    pushed = False
    commit_oid: str | None = None

    with board_lock(root) as bdir:
        local_sessions = _load_presence_unlocked(bdir)
        local_messages = _load_messages_unlocked(bdir)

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
                        r_sessions, r_messages = _read_git_ref_board(root, remote_tracking)
                        local_sessions = _merge_presence(local_sessions, r_sessions)
                        local_messages = _merge_messages(local_messages, r_messages)

            _save_presence_unlocked(bdir, local_sessions)
            _save_messages_unlocked(bdir, local_messages)

            if pull_only:
                break

            parent = remote_sha
            if parent is None:
                cur_ref = _git_plumbing(root, ["rev-parse", "--verify", ref])
                if cur_ref.returncode == 0:
                    parent = cur_ref.stdout.decode().strip()
            commit_oid = _write_git_ref_snapshot(root, ref, local_sessions, local_messages, parent_sha=parent)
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
        }
