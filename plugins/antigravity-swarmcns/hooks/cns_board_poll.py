#!/usr/bin/env python3
"""Antigravity PreInvocation hook: ambient peer discovery, conflict radar, and live board directives.

Pure Python 3 stdlib only (no PyYAML, no network, no subprocesses).
Always fails open by outputting ``{}`` and exiting ``0`` on any error or non-SwarmCNS workspace.
"""

from __future__ import annotations

import contextlib
from datetime import datetime, timezone
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Iterator

try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - Windows fallback
    _fcntl = None

_MAX_SEEN_IDS = 200
_MAX_INJECTED_DIRECTIVES = 5
_MAX_BODY_CHARS = 500
_MAX_AMBIENT_RADAR_CHARS = 450
_DEFAULT_AMBIENT_TTL_SECONDS = 900
_DEFAULT_PRESENCE_TTL_SECONDS = 1800
_MAX_SWEEP_BYTES = 65536

_HOOKS_DIR = str(Path(__file__).resolve().parent)
if _HOOKS_DIR not in sys.path:
    sys.path.insert(0, _HOOKS_DIR)
try:
    import cns_followon_harvest as _harvest_mod
except ImportError:
    _harvest_mod = None  # type: ignore[assignment]

_SESSION_ENV_KEYS: tuple[str, ...] = (
    "CNS_SESSION_ID",
    "ANTIGRAVITY_CONVERSATION_ID",
    "CLAUDE_SESSION_ID",
    "CLAUDE_CODE_SESSION_ID",
    "CODEX_SESSION_ID",
    "CODEX_THREAD_ID",
    "CURSOR_SESSION_ID",
    "CURSOR_TRACE_ID",
)


def _utc_iso(ts: float) -> str:
    return (
        datetime.fromtimestamp(ts, tz=timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _detect_tool(payload: dict[str, Any]) -> str:
    raw = str(payload.get("tool") or payload.get("ide") or os.environ.get("CNS_TOOL") or "").strip().lower()
    if raw:
        return raw
    if payload.get("conversationId") or os.environ.get("ANTIGRAVITY_CONVERSATION_ID"):
        return "antigravity"
    if os.environ.get("CLAUDE_SESSION_ID") or os.environ.get("CLAUDE_CODE_SESSION_ID"):
        return "claude"
    if os.environ.get("CODEX_SESSION_ID") or os.environ.get("CODEX_THREAD_ID"):
        return "codex"
    if os.environ.get("CURSOR_SESSION_ID") or os.environ.get("CURSOR_TRACE_ID"):
        return "cursor"
    return "antigravity"


def _detect_session_id(payload: dict[str, Any]) -> str:
    for key in ("conversationId", "conversation_id", "sessionId", "session_id"):
        val = payload.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    for env_key in _SESSION_ENV_KEYS:
        val = os.environ.get(env_key, "").strip()
        if val:
            return val
    return "default"


def _resolve_git_common_root(start_dir: Path) -> Path | None:
    """Resolve primary checkout root via .git dir or worktree .git file without subprocesses."""
    try:
        candidates = [start_dir, *start_dir.parents]
    except OSError:
        return None
    for cur in candidates:
        dot_git = cur / ".git"
        try:
            if dot_git.is_dir():
                return cur
            if dot_git.is_file():
                raw = dot_git.read_text(encoding="utf-8", errors="replace")
                for line in raw.splitlines():
                    stripped = line.strip()
                    if stripped.lower().startswith("gitdir:"):
                        gitdir_raw = stripped.split(":", 1)[1].strip()
                        if not gitdir_raw:
                            break
                        gitdir = Path(gitdir_raw)
                        if not gitdir.is_absolute():
                            gitdir = cur / gitdir
                        gitdir = gitdir.resolve()
                        commondir_file = gitdir / "commondir"
                        if commondir_file.is_file():
                            common_raw = commondir_file.read_text(encoding="utf-8", errors="replace").strip()
                            if common_raw:
                                common_git = Path(common_raw)
                                if not common_git.is_absolute():
                                    common_git = gitdir / common_git
                                return common_git.resolve().parent
                        if gitdir.parent.name == "worktrees" and gitdir.parent.parent.name == ".git":
                            return gitdir.parent.parent.parent
                        return cur
                return cur
        except OSError:
            continue
    return None


def _is_cns_repo_root(repo_root: Path) -> bool:
    """Return True if ``repo_root`` appears to be a SwarmCNS/EOS-managed repository."""
    for rel in (
        ".cns-board",
        ".eos-board",
        ".cns-local",
        ".eos-local",
        "cns",
        "eos",
    ):
        try:
            if (repo_root / rel).is_dir():
                return True
        except OSError:
            pass
    specs_dir = repo_root / "specs"
    try:
        if specs_dir.is_dir():
            for child in specs_dir.iterdir():
                if child.is_dir() and ((child / "_cns").is_dir() or (child / "_eos").is_dir()):
                    return True
    except OSError:
        pass
    return False


def _resolve_board_dir_for_root(repo_root: Path) -> Path:
    cns_b = repo_root / ".cns-board"
    eos_b = repo_root / ".eos-board"
    if cns_b.exists() or cns_b.is_symlink():
        return cns_b
    if eos_b.exists() or eos_b.is_symlink():
        return eos_b
    return cns_b


def _discover_board_dirs(payload: dict[str, Any]) -> list[Path]:
    """Return unique existing ``.cns-board`` or legacy ``.eos-board`` directories containing ``messages.jsonl``."""
    raw_paths: list[str] = []
    cwd = payload.get("cwd")
    if isinstance(cwd, str) and cwd.strip():
        raw_paths.append(cwd.strip())
    ws_paths = payload.get("workspacePaths")
    if ws_paths is None:
        ws_paths = payload.get("workspace_paths")
    if isinstance(ws_paths, list):
        for item in ws_paths:
            if isinstance(item, str) and item.strip():
                raw_paths.append(item.strip())

    found: list[Path] = []
    seen_dirs: set[Path] = set()

    def _add_if_board(repo_root: Path) -> None:
        for bname in (".cns-board", ".eos-board"):
            bdir = repo_root / bname
            msg_file = bdir / "messages.jsonl"
            try:
                if msg_file.is_file() and not msg_file.is_symlink():
                    resolved = bdir.resolve()
                    if resolved not in seen_dirs:
                        seen_dirs.add(resolved)
                        found.append(resolved)
            except OSError:
                pass

    for raw in raw_paths:
        try:
            p = Path(raw).expanduser()
            if not p.exists():
                continue
            p = p.resolve()
            if p.is_file():
                p = p.parent
        except OSError:
            continue

        _add_if_board(p)
        for parent in p.parents:
            if any((parent / bn / "messages.jsonl").is_file() for bn in (".cns-board", ".eos-board")):
                _add_if_board(parent)
                break
        common_root = _resolve_git_common_root(p)
        if common_root is not None:
            _add_if_board(common_root)

    return found


def _read_messages(msg_file: Path) -> list[dict[str, Any]]:
    try:
        raw = msg_file.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    out: list[dict[str, Any]] = []
    for line in raw.splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
        except ValueError:
            continue
        if isinstance(obj, dict) and str(obj.get("id") or "").strip():
            out.append(obj)
    return out


def _read_coordinator_cursor(bdir: Path) -> tuple[str, str]:
    cpath = bdir / "cursors.json"
    try:
        if not cpath.is_file() or cpath.is_symlink():
            return "", ""
        data = json.loads(cpath.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return "", ""
    if not isinstance(data, dict):
        return "", ""
    cur = data.get("coordinator")
    if not isinstance(cur, dict):
        return "", ""
    return str(cur.get("last_read_id") or "").strip(), str(cur.get("last_read_ts") or "").strip()


def _is_before_cursor(
    msg: dict[str, Any],
    idx: int,
    *,
    cursor_id: str,
    cursor_ts: str,
    cursor_idx: int | None,
) -> bool:
    if cursor_idx is not None:
        return idx <= cursor_idx
    if not cursor_ts:
        return False
    ts = str(msg.get("ts") or "")
    mid = str(msg.get("id") or "")
    return ts < cursor_ts or (ts == cursor_ts and bool(cursor_id) and mid <= cursor_id)


def _targets_coordinator_or_epic(msg: dict[str, Any]) -> bool:
    raw_to = str(msg.get("to") or "@all").strip()
    if not raw_to:
        raw_to = "@all"
    tokens = [tok.strip() for tok in re.split(r"[\s,]+", raw_to) if tok.strip()]
    for tok in tokens:
        low = tok.lower()
        if low in ("coordinator", "@coordinator", "@all", "all", "*"):
            return True
        if low.startswith("epic:") or tok.upper().startswith("EPIC_"):
            return True
    return False


_GOV_MARKER_RE = re.compile(r"\[(?:mandate_epoch=|decision_resolved=|rollback_active=)")


def _safe_load_json_dict(path: Path) -> dict[str, Any]:
    try:
        if not path.is_file() or path.is_symlink():
            return {}
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _is_governance_or_decision_active(repo_root: Path) -> tuple[bool, list[dict[str, Any]], dict[str, Any]]:
    """Pure-stdlib Zero-Tax check: return ``(active, pending_decisions, rollback_fence)``."""
    has_mandates = False
    for m_rel in ("cns/mandates.yaml", "eos/mandates.yaml"):
        try:
            mp = repo_root / m_rel
            if mp.is_file() and not mp.is_symlink():
                has_mandates = True
                break
        except OSError:
            pass

    mg_local = repo_root / ".cns-local"
    eos_local = repo_root / ".eos-local"
    cns_local = eos_local if (eos_local.exists() and not mg_local.exists()) else mg_local
    overrides_doc = _safe_load_json_dict(cns_local / "mandate_overrides.json")
    has_overrides = bool(overrides_doc.get("overrides"))

    fence_doc = _safe_load_json_dict(cns_local / "rollback_fence.json")
    fence_active = bool(fence_doc.get("active"))

    ledger_doc = _safe_load_json_dict(cns_local / "decision_ledger.json")
    raw_decs = ledger_doc.get("decisions") if isinstance(ledger_doc.get("decisions"), dict) else {}
    pending_decs: list[dict[str, Any]] = []
    for dec_id in sorted(raw_decs):
        item = raw_decs[dec_id]
        if not isinstance(item, dict):
            continue
        st = str(item.get("status") or "").strip().lower()
        if st in ("pending", "open"):
            pending_decs.append({"id": str(item.get("id") or dec_id), **item})

    active = bool(has_mandates or has_overrides or fence_active or pending_decs)
    return active, pending_decs, fence_doc if fence_active else {}


def _discover_repo_roots(payload: dict[str, Any]) -> list[Path]:
    """Discover unique candidate repository roots from payload cwd/workspacePaths."""
    raw_paths: list[str] = []
    cwd = payload.get("cwd")
    if isinstance(cwd, str) and cwd.strip():
        raw_paths.append(cwd.strip())
    ws_paths = payload.get("workspacePaths")
    if ws_paths is None:
        ws_paths = payload.get("workspace_paths")
    if isinstance(ws_paths, list):
        for item in ws_paths:
            if isinstance(item, str) and item.strip():
                raw_paths.append(item.strip())

    roots: list[Path] = []
    seen: set[Path] = set()

    def _add(p: Path) -> None:
        try:
            rp = p.resolve()
            if rp not in seen:
                seen.add(rp)
                roots.append(rp)
        except OSError:
            pass

    for raw in raw_paths:
        try:
            p = Path(raw).expanduser()
            if not p.exists():
                continue
            p = p.resolve()
            if p.is_file():
                p = p.parent
        except OSError:
            continue
        common_root = _resolve_git_common_root(p)
        if common_root is not None:
            _add(common_root)
        else:
            _add(p)
        for cand in (p, *p.parents):
            if _is_cns_repo_root(cand):
                _add(cand)
                break
    return roots


def _has_governance_marker(msg: dict[str, Any]) -> bool:
    return bool(_GOV_MARKER_RE.search(str(msg.get("message") or "")))


def _collect_unread_directives(bdir: Path, *, allow_governance_markers: bool = False) -> list[dict[str, Any]]:
    messages = _read_messages(bdir / "messages.jsonl")
    if not messages:
        return []
    cursor_id, cursor_ts = _read_coordinator_cursor(bdir)
    cursor_idx: int | None = None
    if cursor_id:
        cursor_idx = next((i for i, m in enumerate(messages) if str(m.get("id") or "").strip() == cursor_id), None)

    out: list[dict[str, Any]] = []
    for idx, msg in enumerate(messages):
        if _is_before_cursor(msg, idx, cursor_id=cursor_id, cursor_ts=cursor_ts, cursor_idx=cursor_idx):
            continue
        is_gov = _has_governance_marker(msg)
        if is_gov and not allow_governance_markers:
            continue
        if str(msg.get("from_agent") or "").strip().lower() == "coordinator" and not is_gov:
            continue
        if str(msg.get("approval_state") or "").strip().lower() == "rejected":
            continue
        kind = str(msg.get("kind") or "note").strip().lower()
        if kind in ("consult", "ambient_negotiate"):
            continue
        priority = str(msg.get("priority") or "normal").strip().lower()
        if kind != "directive" and priority not in ("high", "critical"):
            continue
        if not _targets_coordinator_or_epic(msg):
            continue
        out.append(msg)
    return out


@contextlib.contextmanager
def _board_flock(bdir: Path) -> Iterator[None]:
    bdir.mkdir(parents=True, exist_ok=True)
    lock_file = bdir / ".board.lock"
    with lock_file.open("a+", encoding="utf-8") as fh:
        if _fcntl is not None:
            _fcntl.flock(fh.fileno(), _fcntl.LOCK_EX)
        try:
            yield
        finally:
            if _fcntl is not None:
                _fcntl.flock(fh.fileno(), _fcntl.LOCK_UN)


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_raw = tempfile.mkstemp(prefix=".ambient.", suffix=".tmp", dir=str(path.parent))
    tmp = Path(tmp_raw)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
            fh.flush()
        os.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def _parse_iso_ts(raw_val: Any) -> float:
    if isinstance(raw_val, (int, float)) and not isinstance(raw_val, bool):
        return float(raw_val)
    if not isinstance(raw_val, str) or not raw_val.strip():
        return 0.0
    txt = raw_val.strip()
    if txt.endswith("Z"):
        txt = txt[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(txt)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except ValueError:
        return 0.0


def _load_active_presence(repo_root: Path, bdir: Path, now: float) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    pres_path = bdir / "presence.json"
    if not pres_path.is_file():
        legacy_pres = repo_root / ".eos-board" / "presence.json"
        if legacy_pres.is_file():
            pres_path = legacy_pres
    doc = _safe_load_json_dict(pres_path)
    sessions = doc.get("sessions") if isinstance(doc.get("sessions"), dict) else {}
    by_sid: dict[str, dict[str, Any]] = {}
    by_agent: dict[str, dict[str, Any]] = {}
    for rec in sessions.values():
        if not isinstance(rec, dict):
            continue
        if str(rec.get("status") or "").strip().lower() != "active":
            continue
        ttl = float(rec.get("ttl_seconds") or _DEFAULT_PRESENCE_TTL_SECONDS)
        if ttl <= 0:
            continue
        last_seen_ts = _parse_iso_ts(rec.get("last_seen"))
        if last_seen_ts <= 0 or (now - last_seen_ts) > ttl:
            continue
        sid = str(rec.get("session_id") or "").strip()
        agent = str(rec.get("agent") or "").strip()
        if sid:
            by_sid[sid] = rec
        if agent:
            by_agent[agent.lower()] = rec
    return by_sid, by_agent


def _ambient_heartbeat_and_inspect(
    repo_root: Path,
    *,
    session_id: str,
    agent: str,
    tool: str,
    seen_set: set[str],
) -> tuple[str, list[str]]:
    """Auto-heartbeat into ``ambient.json`` and return ``(radar_text, new_resolved_keys)``."""
    bdir = _resolve_board_dir_for_root(repo_root)
    now = time.time()
    now_iso = _utc_iso(now)
    new_resolved_keys: list[str] = []

    with _board_flock(bdir):
        amb_path = bdir / "ambient.json"
        read_path = amb_path
        if not read_path.is_file():
            legacy_amb = repo_root / ".eos-board" / "ambient.json"
            if legacy_amb.is_file():
                read_path = legacy_amb
        doc = _safe_load_json_dict(read_path)
        if not doc:
            doc = {
                "schema_version": 1,
                "updated_at": now_iso,
                "next_conflict_seq": 1,
                "sessions": {},
                "leases": {},
                "conflicts": {},
            }
        sessions = doc.get("sessions") if isinstance(doc.get("sessions"), dict) else {}
        leases = doc.get("leases") if isinstance(doc.get("leases"), dict) else {}
        conflicts = doc.get("conflicts") if isinstance(doc.get("conflicts"), dict) else {}

        # Prune expired sessions and leases.
        for sid_k in [
            k
            for k, v in sessions.items()
            if not isinstance(v, dict)
            or float(v.get("expires_at_ts") or 0.0) <= now
            or float(v.get("ttl_seconds") or 0) <= 0
        ]:
            sessions.pop(sid_k, None)
        for lid_k in [
            k
            for k, v in leases.items()
            if not isinstance(v, dict)
            or float(v.get("expires_at_ts") or 0.0) <= now
            or float(v.get("ttl_seconds") or 0) <= 0
            or k not in sessions
        ]:
            leases.pop(lid_k, None)

        existing = sessions.get(session_id) if isinstance(sessions.get(session_id), dict) else {}
        created_ts = float(existing.get("created_ts") or now)
        created_at = str(existing.get("created_at") or _utc_iso(created_ts))
        sessions[session_id] = {
            "session_id": session_id,
            "agent": agent,
            "tool": tool,
            "intent": str(existing.get("intent") or ""),
            "paths": list(existing.get("paths") or []),
            "branch": str(existing.get("branch") or ""),
            "host": str(existing.get("host") or (os.uname().nodename.split(".", 1)[0] if hasattr(os, "uname") else os.environ.get("COMPUTERNAME", "local"))),
            "created_at": created_at,
            "created_ts": created_ts,
            "last_seen": now_iso,
            "last_seen_ts": now,
            "ttl_seconds": _DEFAULT_AMBIENT_TTL_SECONDS,
            "expires_at_ts": now + _DEFAULT_AMBIENT_TTL_SECONDS,
        }
        doc["sessions"] = sessions
        doc["leases"] = leases
        doc["conflicts"] = conflicts
        doc["updated_at"] = now_iso
        _atomic_write_json(amb_path, doc)
        pres_by_sid, pres_by_agent = _load_active_presence(repo_root, bdir, now)

    peers = [
        v
        for k, v in sorted(sessions.items(), key=lambda kv: (float(kv[1].get("created_ts") or 0.0), kv[0]))
        if k != session_id
    ]
    escalated: list[dict[str, Any]] = []
    negotiating: list[dict[str, Any]] = []
    resolved_unseen: list[dict[str, Any]] = []

    for cid in sorted(conflicts):
        c = conflicts[cid]
        if not isinstance(c, dict):
            continue
        st = str(c.get("status") or "").strip().lower()
        if st == "escalated":
            escalated.append(c)
        elif st == "negotiating":
            negotiating.append(c)
        elif st == "resolved":
            rkey = f"amb_resolved:{cid}:{c.get('resolved_at') or ''}"
            if rkey not in seen_set:
                resolved_unseen.append(c)
                new_resolved_keys.append(rkey)

    if not peers and not escalated and not negotiating and not resolved_unseen:
        return "", []

    parts: list[str] = []
    if peers:
        running_count = 0
        editing_count = 0
        peer_bits: list[str] = []
        for idx_p, p in enumerate(peers):
            p_sid = str(p.get("session_id") or "").strip()
            p_agent = str(p.get("agent") or "").strip()
            pres_rec = pres_by_sid.get(p_sid) if p_sid else None
            if pres_rec is None and p_agent:
                cand_pres = pres_by_agent.get(p_agent.lower())
                if cand_pres is not None:
                    cand_sid = str(cand_pres.get("session_id") or "").strip()
                    if not cand_sid or cand_sid == p_sid:
                        pres_rec = cand_pres

            lease_rec = leases.get(p_sid) if isinstance(leases.get(p_sid), dict) else {}
            lease_paths = [str(x) for x in (lease_rec.get("paths") or []) if str(x)]

            if pres_rec is not None:
                running_count += 1
                card = str(pres_rec.get("card") or "").strip()
                state_tag = f"[running:{card}]" if card else "[running]"
            elif lease_paths:
                editing_count += 1
                shown = ",".join(lease_paths[:2])
                if len(lease_paths) > 2:
                    shown += f"+{len(lease_paths) - 2}"
                state_tag = f"[editing:{shown}]"
            else:
                state_tag = "[idle]"

            if idx_p < 3:
                label = p_agent or p_sid or "peer"
                ptool = str(p.get("tool") or "").strip()
                tag = f"{label}({ptool})" if ptool else label
                peer_bits.append(f"{tag}:{state_tag}")

        extra = f" +{len(peers) - 3} more" if len(peers) > 3 else ""
        parts.append(
            f"Peers({len(peers)}): {'; '.join(peer_bits)}{extra} "
            f"({running_count} running, {editing_count} editing)"
        )

    for c in escalated[:2]:
        cid = str(c.get("conflict_id") or "CONFLICT")
        spokes_sid = str(c.get("spokesperson_session_id") or "")
        spokes_agent = str(c.get("spokesperson_agent") or spokes_sid)
        if spokes_sid == session_id:
            parts.append(f"{cid} ESCALATED [YOU=SPOKESPERSON ask user once]")
        else:
            parts.append(f"{cid} ESCALATED [HOLD; {spokes_agent} asking user]")

    for c in negotiating[:2]:
        cid = str(c.get("conflict_id") or "CONFLICT")
        cpaths = ",".join(str(x) for x in (c.get("paths") or [])[:2])
        parts.append(f"{cid} NEGOTIATING ({cpaths or 'shared'})")

    for c in resolved_unseen[:1]:
        cid = str(c.get("conflict_id") or "CONFLICT")
        ans = str(c.get("answer") or "").strip().replace("\n", " ")
        if len(ans) > 80:
            ans = ans[:77] + "..."
        parts.append(f"{cid} RESOLVED: {ans}")

    radar = "[CNS AMBIENT] " + " | ".join(parts)
    if len(radar) > _MAX_AMBIENT_RADAR_CHARS:
        radar = radar[: _MAX_AMBIENT_RADAR_CHARS - 3].rstrip() + "..."
    return radar, new_resolved_keys


def _plugin_state_base_dir() -> Path:
    plugin_data = os.environ.get("PLUGIN_DATA", "").strip()
    return Path(plugin_data).expanduser() if plugin_data else (Path(tempfile.gettempdir()) / "cns_board_poll")


def _safe_conv_slug(conversation_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", conversation_id).strip("._-")[:64] or "default"


def _state_file_path(conversation_id: str) -> Path:
    return _plugin_state_base_dir() / f"seen_{_safe_conv_slug(conversation_id)}.json"


def _harvest_cursor_path(conversation_id: str) -> Path:
    return _plugin_state_base_dir() / f"harvest_cursor_{_safe_conv_slug(conversation_id)}.json"


def _resolve_transcript_path(payload: dict[str, Any]) -> Path | None:
    tx_raw = payload.get("transcriptPath") or payload.get("transcript_path")
    if isinstance(tx_raw, str) and tx_raw.strip():
        try:
            cand = Path(tx_raw.strip()).expanduser()
            if cand.is_file() and not cand.is_symlink():
                return cand
        except OSError:
            return None
        return None

    conv_id = str(
        os.environ.get("ANTIGRAVITY_CONVERSATION_ID")
        or payload.get("conversationId")
        or payload.get("conversation_id")
        or ""
    ).strip()
    if conv_id and conv_id != "default" and "/" not in conv_id and "\\" not in conv_id and ".." not in conv_id:
        try:
            cand = Path.home() / ".gemini" / "antigravity" / "brain" / conv_id / ".system_generated" / "logs" / "transcript.jsonl"
            if cand.is_file() and not cand.is_symlink():
                return cand
        except OSError:
            return None
    return None


def _sweep_transcript_incremental(
    repo_root: Path,
    payload: dict[str, Any],
    *,
    session_id: str,
    agent: str,
) -> None:
    if _harvest_mod is None:
        return
    try:
        tx_path = _resolve_transcript_path(payload)
        if tx_path is None:
            return
        st = tx_path.stat()
        cursor_path = _harvest_cursor_path(session_id)
        cursor_doc = _safe_load_json_dict(cursor_path)
        tx_key = str(tx_path)
        has_cursor = (
            cursor_doc.get("path") == tx_key
            and cursor_doc.get("inode") == st.st_ino
            and st.st_size >= int(cursor_doc.get("offset") or 0)
        )
        if has_cursor:
            offset = int(cursor_doc.get("offset") or 0)
        else:
            offset = max(0, st.st_size - _MAX_SWEEP_BYTES)

        if st.st_size <= offset:
            return

        with tx_path.open("rb") as fh:
            fh.seek(offset)
            chunk = fh.read(_MAX_SWEEP_BYTES)

        if not chunk:
            return
        advance_offset = offset
        if not has_cursor and offset > 0:
            first_nl = chunk.find(b"\n")
            if first_nl != -1:
                advance_offset = offset + first_nl + 1
                chunk = chunk[first_nl + 1 :]
        if advance_offset + len(chunk) < st.st_size:
            last_nl = chunk.rfind(b"\n")
            if last_nl != -1:
                chunk = chunk[: last_nl + 1]

        new_offset = advance_offset + len(chunk)
        _atomic_write_json(
            cursor_path,
            {
                "path": tx_key,
                "offset": new_offset,
                "inode": st.st_ino,
                "size": st.st_size,
            },
        )

        chunk_text = chunk.decode("utf-8", errors="replace")
        assistant_text = _harvest_mod._extract_assistant_text_from_transcript_chunk(
            chunk_text,
            last_only=False,
        )
        if not assistant_text.strip():
            return
        extracted = _harvest_mod.extract_followons_from_text(assistant_text)
        if extracted:
            _harvest_mod._auto_harvest_items(
                repo_root,
                extracted,
                session_id=session_id,
                agent=agent,
            )
    except Exception:
        return


def _inspect_followon_radar(repo_root: Path) -> str:
    try:
        fo_path = repo_root / ".cns-board" / "followons.json"
        if not fo_path.is_file():
            legacy_fo = repo_root / ".eos-board" / "followons.json"
            if legacy_fo.is_file():
                fo_path = legacy_fo
        if not fo_path.is_file() or fo_path.is_symlink():
            return ""
        doc = _safe_load_json_dict(fo_path)
        items = doc.get("items")
        if not isinstance(items, list) or not items:
            return ""
        open_count = 0
        high_count = 0
        for it in items:
            if not isinstance(it, dict):
                continue
            if str(it.get("status") or "open").strip().lower() != "open":
                continue
            open_count += 1
            sev = str(it.get("severity") or "P2").strip().upper()
            if sev in ("P0", "P1", "HIGH", "CRITICAL"):
                high_count += 1
        if open_count <= 0:
            return ""
        return f"[CNS FOLLOW-ONS] open={open_count} (high={high_count})"
    except Exception:
        return ""


def _load_seen_ids(path: Path) -> list[str]:
    try:
        if not path.is_file() or path.is_symlink():
            return []
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    return [str(x) for x in data if isinstance(x, str) and x.strip()]


def _save_seen_ids(path: Path, seen_ids: list[str]) -> None:
    bounded = seen_ids[-_MAX_SEEN_IDS:]
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_raw = tempfile.mkstemp(prefix=".seen.", suffix=".tmp", dir=str(path.parent))
        tmp = Path(tmp_raw)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(bounded, fh)
                fh.write("\n")
            os.replace(tmp, path)
        except BaseException:
            try:
                tmp.unlink()
            except OSError:
                pass
    except OSError:
        pass


def _format_system_message(
    directives: list[dict[str, Any]],
    *,
    board_dir_name: str = ".cns-board",
    ambient_radars: list[str] | None = None,
    followon_radars: list[str] | None = None,
) -> str:
    sections: list[str] = []
    if ambient_radars:
        sections.extend(ambient_radars)
    if followon_radars:
        sections.extend(followon_radars)

    if directives:
        shown = directives[-_MAX_INJECTED_DIRECTIVES:]
        lines = [
            "[CNS LIVE BOARD DIRECTIVE — automatic plugin hook]",
            f"{len(directives)} new unread directive(s) on {board_dir_name}/:",
        ]
        for msg in shown:
            mid = str(msg.get("id") or "")
            prio = str(msg.get("priority") or "normal").upper()
            frm = str(msg.get("from_agent") or "unknown")
            to = str(msg.get("to") or "@all")
            epic = str(msg.get("epic") or "").strip()
            epic_tag = f" [{epic}]" if epic else ""
            body = str(msg.get("message") or "").strip().replace("\r\n", "\n").replace("\n", " ")
            if len(body) > _MAX_BODY_CHARS:
                body = body[: _MAX_BODY_CHARS - 3] + "..."
            lines.append(f"- [{mid}] ({prio}) from {frm} -> {to}{epic_tag}: {body}")

        last_id = str(directives[-1].get("id") or "")
        lines.extend(
            [
                "Act on or acknowledge these directive(s):",
                f"- Reply: python3 cns/epic.py board post --from coordinator --kind answer --reply-to {last_id} --message \"<response>\"",
                f"- Acknowledge: python3 cns/epic.py board ack --agent coordinator --up-to {last_id}",
                "(Use `framework/epic.py` instead of `cns/epic.py` inside the SwarmCNS source repo.)",
            ]
        )
        sections.append("\n".join(lines))

    return "\n\n".join(sections)


def run_hook(stdin_text: str) -> dict[str, Any]:
    """Process one Antigravity PreInvocation JSON payload and return a hook response dict."""
    if not stdin_text or not stdin_text.strip():
        return {}
    try:
        payload = json.loads(stdin_text)
    except ValueError:
        return {}
    if not isinstance(payload, dict):
        return {}

    session_id = _detect_session_id(payload)
    tool = _detect_tool(payload)
    agent = str(payload.get("agent") or os.environ.get("CNS_AGENT") or f"{tool}-{session_id[:8]}").strip()

    seen_path = _state_file_path(session_id)
    seen_ids = _load_seen_ids(seen_path)
    seen_set = set(seen_ids)

    board_dirs = _discover_board_dirs(payload)
    repo_roots = _discover_repo_roots(payload)

    # Auto-heartbeat into ambient.json for detected CNS repos and gather compact radar.
    ambient_radars: list[str] = []
    ambient_seen_updates: list[str] = []
    cns_roots: list[Path] = []
    seen_cns: set[Path] = set()
    for rr in repo_roots:
        if _is_cns_repo_root(rr) and rr not in seen_cns:
            seen_cns.add(rr)
            cns_roots.append(rr)
    for bdir in board_dirs:
        b_root = bdir.parent.resolve()
        if b_root not in seen_cns:
            seen_cns.add(b_root)
            cns_roots.append(b_root)

    for cns_root in cns_roots:
        try:
            radar_text, new_res_keys = _ambient_heartbeat_and_inspect(
                cns_root,
                session_id=session_id,
                agent=agent,
                tool=tool,
                seen_set=seen_set,
            )
            if radar_text:
                ambient_radars.append(radar_text)
            ambient_seen_updates.extend(new_res_keys)
        except OSError:
            pass

    if cns_roots:
        _sweep_transcript_incremental(
            cns_roots[0],
            payload,
            session_id=session_id,
            agent=agent,
        )

    followon_radars: list[str] = []
    for cns_root in cns_roots:
        fo_line = _inspect_followon_radar(cns_root)
        if fo_line and fo_line not in followon_radars:
            followon_radars.append(fo_line)

    gov_by_root: dict[Path, tuple[bool, list[dict[str, Any]], dict[str, Any]]] = {}
    for rr in repo_roots:
        gov_by_root[rr] = _is_governance_or_decision_active(rr)

    unread_directives: list[dict[str, Any]] = []
    for bdir in board_dirs:
        b_root = bdir.parent.resolve()
        if b_root not in gov_by_root:
            gov_by_root[b_root] = _is_governance_or_decision_active(b_root)
        gov_active_here = gov_by_root[b_root][0]
        unread_directives.extend(
            _collect_unread_directives(bdir, allow_governance_markers=gov_active_here)
        )

    for rr, (gov_active, pending_decs, fence_doc) in gov_by_root.items():
        if not gov_active:
            continue
        if fence_doc.get("active"):
            f_dec = str(fence_doc.get("decision_id") or "DEC-ROLLBACK")
            unread_directives.append(
                {
                    "id": f"rollback_fence:{f_dec}",
                    "priority": "high",
                    "from_agent": "governance",
                    "to": "@all",
                    "epic": "",
                    "message": f"[rollback_active={f_dec}] Rollback fence active: {fence_doc.get('reason') or f_dec}",
                }
            )
        for pd in pending_decs[:5]:
            did = str(pd.get("id") or "")
            if not did:
                continue
            unread_directives.append(
                {
                    "id": f"pending_dec:{did}",
                    "priority": "high",
                    "from_agent": "governance",
                    "to": "@coordinator",
                    "epic": str(pd.get("epic") or ""),
                    "message": f"[{did}] Pending decision awaits resolution: {pd.get('title') or did}",
                }
            )

    new_directives = [m for m in unread_directives if str(m.get("id") or "") not in seen_set]
    if not new_directives and not ambient_radars and not followon_radars:
        return {}

    updated_seen = list(seen_ids)
    for m in new_directives:
        mid = str(m.get("id") or "")
        if mid and mid not in seen_set:
            updated_seen.append(mid)
            seen_set.add(mid)
    for rkey in ambient_seen_updates:
        if rkey and rkey not in seen_set:
            updated_seen.append(rkey)
            seen_set.add(rkey)
    if updated_seen != seen_ids:
        _save_seen_ids(seen_path, updated_seen)

    board_label = board_dirs[0].name if board_dirs else ".cns-board"
    return {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": _format_system_message(
                        new_directives,
                        board_dir_name=board_label,
                        ambient_radars=ambient_radars,
                        followon_radars=followon_radars,
                    ),
                }
            }
        ]
    }


def main() -> int:
    try:
        raw = sys.stdin.read()
        resp = run_hook(raw)
        sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
    except Exception:
        sys.stdout.write("{}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
