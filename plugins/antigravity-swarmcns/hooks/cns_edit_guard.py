#!/usr/bin/env python3
"""Cross-IDE PreToolUse ambient overlap guard & automatic path lease recorder.

Pure Python 3 stdlib only (no PyYAML, no network, no subprocesses).
Supports both Antigravity (``toolCall.name`` + ``toolCall.args`` -> ``{"decision": "allow"|"deny"}``)
and Claude Code / Cursor (``tool_name`` + ``tool_input`` -> ``hookSpecificOutput`` / ``{}``).

Behavior in SwarmCNS repositories:
  - Clean edit/write (no sibling overlap): auto-records/extends the session's path lease in
    ``.cns-board/ambient.json`` (or ``.eos-board/ambient.json``) and allows.
  - Fresh live peer overlap (or ``negotiating`` conflict): records/updates a ``negotiating``
    conflict (``CONFLICT-XX``) in ``ambient.json`` and emits an actionable overlap warning.
  - Unresolved ``escalated`` conflict covering target path: blocks conflicting writes
    (``decision: "deny"``) with spokesperson vs hold instructions until resolved.

Always fails open on malformed input or non-SwarmCNS workspaces.
"""

from __future__ import annotations

import contextlib
from datetime import datetime, timezone
import fnmatch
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

_EDIT_OR_WRITE_TOOLS: frozenset[str] = frozenset(
    {
        "edit_file",
        "write_file",
        "write_to_file",
        "create_file",
        "replace_file_content",
        "multi_replace_file_content",
        "edit",
        "write",
        "createfile",
    }
)

_PATH_ARG_KEYS: tuple[str, ...] = (
    "Path",
    "path",
    "TargetFile",
    "target_file",
    "file_path",
    "filePath",
    "AbsolutePath",
    "absolute_path",
)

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

_GLOB_CHARS = frozenset("*?[")
_DEFAULT_SESSION_TTL_SECONDS = 900
_DEFAULT_LEASE_TTL_SECONDS = 600


def _utc_iso(ts: float) -> str:
    return (
        datetime.fromtimestamp(ts, tz=timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _normalize_owned_path(raw: str) -> str:
    s = str(raw or "").strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    s = re.sub(r"/+", "/", s)
    if s not in ("", "/", "."):
        s = s.rstrip("/")
    return s


def _has_glob(pattern: str) -> bool:
    return any(ch in pattern for ch in _GLOB_CHARS)


def _segment_prefix_suffix(seg: str) -> tuple[str, str]:
    first_idx = len(seg)
    for ch in _GLOB_CHARS:
        pos = seg.find(ch)
        if pos != -1 and pos < first_idx:
            first_idx = pos
    last_idx = -1
    for ch in ("*", "?", "[", "]"):
        pos = seg.rfind(ch)
        if pos > last_idx:
            last_idx = pos
    prefix = seg[:first_idx]
    suffix = seg[last_idx + 1 :] if last_idx != -1 else seg
    return prefix, suffix


def _segments_overlap(seg_a: str, seg_b: str) -> bool:
    if seg_a == seg_b or seg_a == "*" or seg_b == "*":
        return True
    a_glob, b_glob = _has_glob(seg_a), _has_glob(seg_b)
    if not a_glob and not b_glob:
        return False
    if not a_glob:
        return fnmatch.fnmatchcase(seg_a, seg_b)
    if not b_glob:
        return fnmatch.fnmatchcase(seg_b, seg_a)
    if fnmatch.fnmatchcase(seg_b, seg_a) or fnmatch.fnmatchcase(seg_a, seg_b):
        return True
    pre_a, suf_a = _segment_prefix_suffix(seg_a)
    pre_b, suf_b = _segment_prefix_suffix(seg_b)
    if not (pre_a.startswith(pre_b) or pre_b.startswith(pre_a)):
        return False
    if not (suf_a.endswith(suf_b) or suf_b.endswith(suf_a)):
        return False
    return True


def _glob_segments_overlap(segs_a: list[str], segs_b: list[str]) -> bool:
    n, m = len(segs_a), len(segs_b)
    memo: dict[tuple[int, int], bool] = {}

    def _dp(i: int, j: int) -> bool:
        key = (i, j)
        if key in memo:
            return memo[key]
        if i == n and j == m:
            res = True
        elif i < n and segs_a[i] == "**":
            res = _dp(i + 1, j) or (j < m and _dp(i, j + 1))
        elif j < m and segs_b[j] == "**":
            res = _dp(i, j + 1) or (i < n and _dp(i + 1, j))
        elif i == n or j == m:
            res = False
        else:
            res = _segments_overlap(segs_a[i], segs_b[j]) and _dp(i + 1, j + 1)
        memo[key] = res
        return res

    return _dp(0, 0)


def _paths_overlap(a: str, b: str) -> bool:
    ci = sys.platform == "darwin"
    pa, pb = _normalize_owned_path(a), _normalize_owned_path(b)
    if not pa or not pb:
        return False
    if ci:
        pa, pb = pa.lower(), pb.lower()
    if pa == pb or pa in (".", "*", "**") or pb in (".", "*", "**"):
        return True
    a_tree = pa[:-3] if pa.endswith("/**") else (pa if not _has_glob(pa) else None)
    b_tree = pb[:-3] if pb.endswith("/**") else (pb if not _has_glob(pb) else None)
    if a_tree is not None and (not a_tree or pb == a_tree or pb.startswith(a_tree + "/")):
        return True
    if b_tree is not None and (not b_tree or pa == b_tree or pa.startswith(b_tree + "/")):
        return True
    if fnmatch.fnmatchcase(pb, pa) or fnmatch.fnmatchcase(pa, pb):
        return True
    segs_a = pa.split("/")
    segs_b = pb.split("/")
    if _glob_segments_overlap(segs_a, segs_b):
        return True
    if not _has_glob(pa) and "." not in segs_a[-1] and len(segs_a) < len(segs_b):
        if _glob_segments_overlap(segs_a + ["**"], segs_b):
            return True
    if not _has_glob(pb) and "." not in segs_b[-1] and len(segs_b) < len(segs_a):
        if _glob_segments_overlap(segs_a, segs_b + ["**"]):
            return True
    return False


def _resolve_git_common_root(start_dir: Path) -> Path | None:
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
    for rel in (".cns-board", ".eos-board", ".cns-local", ".eos-local", "cns", "eos"):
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


def _resolve_repo_and_rel_path(raw_path: str, cwd: str | None) -> tuple[Path | None, str]:
    try:
        base_cwd = Path(cwd).expanduser().resolve() if cwd else None
    except OSError:
        base_cwd = None
    try:
        target = Path(raw_path).expanduser()
        if not target.is_absolute():
            if base_cwd is None:
                return None, ""
            target = base_cwd / target
        target_resolved = target.resolve()
    except OSError:
        return None, ""

    probe_dirs: list[Path] = []
    search_start = target_resolved.parent
    common_root = _resolve_git_common_root(search_start)
    if common_root is not None:
        probe_dirs.append(common_root.resolve())
    for cand in (search_start, *search_start.parents):
        try:
            rc = cand.resolve()
            if rc not in probe_dirs:
                probe_dirs.append(rc)
        except OSError:
            continue
    if base_cwd is not None:
        c_common = _resolve_git_common_root(base_cwd)
        if c_common is not None and c_common.resolve() not in probe_dirs:
            probe_dirs.append(c_common.resolve())
        if base_cwd not in probe_dirs:
            probe_dirs.append(base_cwd)

    cns_root: Path | None = None
    for cand in probe_dirs:
        if _is_cns_repo_root(cand):
            cns_root = cand
            break
    if cns_root is None:
        return None, ""

    # Compute relative path against cns_root or the active worktree checkout root.
    rel_str = ""
    try:
        rel_str = target_resolved.relative_to(cns_root).as_posix()
    except ValueError:
        # In a git worktree, target_resolved lives inside the worktree checkout rather than cns_root.
        for cand in (search_start, *search_start.parents):
            if (cand / ".git").exists():
                try:
                    rel_str = target_resolved.relative_to(cand.resolve()).as_posix()
                    break
                except ValueError:
                    pass
    return cns_root, _normalize_owned_path(rel_str)


def _resolve_board_dir(repo_root: Path) -> Path:
    cns_b = repo_root / ".cns-board"
    eos_b = repo_root / ".eos-board"
    if cns_b.exists() or cns_b.is_symlink():
        return cns_b
    if eos_b.exists() or eos_b.is_symlink():
        return eos_b
    return cns_b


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


def _detect_tool(payload: dict[str, Any], is_antigravity: bool) -> str:
    raw = str(payload.get("tool") or payload.get("ide") or os.environ.get("CNS_TOOL") or "").strip().lower()
    if raw:
        return raw
    if is_antigravity or payload.get("conversationId") or os.environ.get("ANTIGRAVITY_CONVERSATION_ID"):
        return "antigravity"
    if os.environ.get("CLAUDE_SESSION_ID") or os.environ.get("CLAUDE_CODE_SESSION_ID"):
        return "claude"
    if os.environ.get("CODEX_SESSION_ID") or os.environ.get("CODEX_THREAD_ID"):
        return "codex"
    if os.environ.get("CURSOR_SESSION_ID") or os.environ.get("CURSOR_TRACE_ID"):
        return "cursor"
    return "antigravity"


def _extract_target_path(args: dict[str, Any]) -> str:
    for key in _PATH_ARG_KEYS:
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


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


def _safe_load_json_dict(path: Path) -> dict[str, Any]:
    try:
        if not path.is_file() or path.is_symlink():
            return {}
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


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


def _allow(is_antigravity: bool, warning: str = "") -> dict[str, Any]:
    if is_antigravity:
        if warning:
            return {"decision": "allow", "reason": warning}
        return {"decision": "allow"}
    if warning:
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "allow",
                "permissionDecisionReason": warning,
                "additionalContext": warning,
            }
        }
    return {}


def _deny(is_antigravity: bool, reason: str) -> dict[str, Any]:
    if is_antigravity:
        return {"decision": "deny", "reason": reason}
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }


def evaluate_hook_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Evaluate a PreToolUse hook payload against live ambient leases and conflicts."""
    if not isinstance(payload, dict):
        return {}

    is_antigravity = isinstance(payload.get("toolCall"), dict)
    is_claude_code = isinstance(payload.get("tool_name"), str)

    if is_antigravity:
        tc = payload["toolCall"]
        tool_name = str(tc.get("name") or "").strip().lower()
        args = tc.get("args") if isinstance(tc.get("args"), dict) else {}
    elif is_claude_code:
        tool_name = str(payload.get("tool_name") or "").strip().lower()
        args = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else {}
    else:
        return {}

    if tool_name not in _EDIT_OR_WRITE_TOOLS:
        return _allow(is_antigravity)

    raw_path = _extract_target_path(args)
    if not raw_path:
        return _allow(is_antigravity)

    cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) else None
    repo_root, rel_path = _resolve_repo_and_rel_path(raw_path, cwd)
    if repo_root is None or not rel_path:
        return _allow(is_antigravity)

    # Exempt internal board/local state directories from edit conflict blocking.
    low_rel = rel_path.lower()
    if low_rel.startswith((".cns-board/", ".eos-board/", ".cns-local/", ".eos-local/", ".git/")):
        return _allow(is_antigravity)

    session_id = _detect_session_id(payload)
    tool = _detect_tool(payload, is_antigravity)
    agent = str(payload.get("agent") or os.environ.get("CNS_AGENT") or f"{tool}-{session_id[:8]}").strip()
    force_override = bool(payload.get("force_override")) or os.environ.get("CNS_AMBIENT_FORCE_OVERRIDE") == "1"

    bdir = _resolve_board_dir(repo_root)
    now = time.time()
    now_iso = _utc_iso(now)

    with _board_flock(bdir):
        amb_path = bdir / "ambient.json"
        read_path = amb_path
        if not read_path.is_file():
            legacy_amb = repo_root / ".eos-board" / "ambient.json"
            if legacy_amb.is_file():
                read_path = legacy_amb
        loaded = _safe_load_json_dict(read_path)
        doc: dict[str, Any] = {
            "schema_version": 1,
            "updated_at": str(loaded.get("updated_at") or now_iso),
            "next_conflict_seq": max(1, int(loaded.get("next_conflict_seq") or 1)) if loaded else 1,
            "sessions": dict(loaded.get("sessions") or {}) if isinstance(loaded.get("sessions"), dict) else {},
            "leases": dict(loaded.get("leases") or {}) if isinstance(loaded.get("leases"), dict) else {},
            "conflicts": dict(loaded.get("conflicts") or {}) if isinstance(loaded.get("conflicts"), dict) else {},
        }
        sessions = doc["sessions"]
        leases = doc["leases"]
        conflicts = doc["conflicts"]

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

        existing_sess = sessions.get(session_id) if isinstance(sessions.get(session_id), dict) else {}
        created_ts = float(existing_sess.get("created_ts") or now)
        sessions[session_id] = {
            "session_id": session_id,
            "agent": agent,
            "tool": tool,
            "intent": str(existing_sess.get("intent") or ""),
            "paths": list(existing_sess.get("paths") or []),
            "branch": str(existing_sess.get("branch") or ""),
            "host": str(existing_sess.get("host") or (os.uname().nodename.split(".", 1)[0] if hasattr(os, "uname") else os.environ.get("COMPUTERNAME", "local"))),
            "created_at": str(existing_sess.get("created_at") or _utc_iso(created_ts)),
            "created_ts": created_ts,
            "last_seen": now_iso,
            "last_seen_ts": now,
            "ttl_seconds": _DEFAULT_SESSION_TTL_SECONDS,
            "expires_at_ts": now + _DEFAULT_SESSION_TTL_SECONDS,
        }

        # Collect active overlapping peers.
        overlapping_peers: list[tuple[str, str, list[str]]] = []
        peer_sids: set[str] = set()
        for peer_sid, peer_sess in sorted(sessions.items()):
            if peer_sid == session_id or not isinstance(peer_sess, dict):
                continue
            p_paths: list[str] = []
            p_lease = leases.get(peer_sid)
            if isinstance(p_lease, dict) and isinstance(p_lease.get("paths"), list):
                p_paths.extend(str(x) for x in p_lease["paths"] if str(x))
            if isinstance(peer_sess.get("paths"), list):
                p_paths.extend(str(x) for x in peer_sess["paths"] if str(x))
            matched = [pp for pp in p_paths if _paths_overlap(rel_path, pp)]
            if matched:
                peer_sids.add(peer_sid)
                overlapping_peers.append(
                    (peer_sid, str(peer_sess.get("agent") or peer_sid), sorted(set(matched)))
                )

        # 1. Check active escalated conflicts covering rel_path.
        if not force_override:
            for cid in sorted(conflicts):
                c = conflicts[cid]
                if not isinstance(c, dict) or str(c.get("status") or "").lower() != "escalated":
                    continue
                c_paths = [str(p) for p in (c.get("paths") or []) if str(p)]
                if any(_paths_overlap(rel_path, cp) for cp in c_paths):
                    c_sessions = list(c.get("sessions") or [])
                    if session_id not in c_sessions:
                        c_sessions.append(session_id)
                        c["sessions"] = c_sessions
                    c.setdefault("agents", {})[session_id] = agent
                    c["updated_at"] = now_iso
                    spokes_sid = str(c.get("spokesperson_session_id") or "")
                    spokes_agent = str(c.get("spokesperson_agent") or spokes_sid)
                    _atomic_write_json(amb_path, doc)
                    if spokes_sid == session_id:
                        return _deny(
                            is_antigravity,
                            f"[{cid}] Ambient conflict escalated on {rel_path}. You are the elected "
                            f"spokesperson ({spokes_agent}): ask the user once and resolve before writing.",
                        )
                    return _deny(
                        is_antigravity,
                        f"[{cid}] Ambient conflict escalated on {rel_path}. HOLD writes; "
                        f"spokesperson {spokes_agent} ({spokes_sid}) is asking the user. "
                        f"You will unblock automatically when answered in any chat.",
                    )

        # 2. Check resolved conflicts before treating live peer overlap as a new conflict.
        if overlapping_peers and not force_override:
            for cid in sorted(conflicts):
                c = conflicts[cid]
                if not isinstance(c, dict) or str(c.get("status") or "").lower() != "resolved":
                    continue
                c_paths = [str(p) for p in (c.get("paths") or []) if str(p)]
                c_sessions = {str(s) for s in (c.get("sessions") or [])}
                if (
                    session_id in c_sessions
                    and bool(c_sessions & peer_sids)
                    and any(_paths_overlap(rel_path, cp) for cp in c_paths)
                ):
                    _record_lease(doc, session_id, agent, rel_path, now)
                    _atomic_write_json(amb_path, doc)
                    return _allow(is_antigravity)

            # Fresh live overlap or active negotiating conflict -> record negotiating state and warn.
            neg_cid = ""
            for cid in sorted(conflicts):
                c = conflicts[cid]
                if not isinstance(c, dict) or str(c.get("status") or "").lower() != "negotiating":
                    continue
                c_paths = [str(p) for p in (c.get("paths") or []) if str(p)]
                c_sessions = {str(s) for s in (c.get("sessions") or [])}
                if ((session_id in c_sessions) or bool(c_sessions & peer_sids)) and any(
                    _paths_overlap(rel_path, cp) for cp in c_paths
                ):
                    neg_cid = cid
                    c_sessions_list = list(c.get("sessions") or [])
                    for s in [session_id, *sorted(peer_sids)]:
                        if s not in c_sessions_list:
                            c_sessions_list.append(s)
                    c["sessions"] = c_sessions_list
                    agents_map = c.setdefault("agents", {})
                    agents_map[session_id] = agent
                    for psid, pagent, _ in overlapping_peers:
                        agents_map.setdefault(psid, pagent)
                    if rel_path not in c_paths:
                        c_paths.append(rel_path)
                        c["paths"] = c_paths
                    c["updated_at"] = now_iso
                    break

            if not neg_cid:
                seq = int(doc.get("next_conflict_seq") or 1)
                while f"CONFLICT-{seq:02d}" in conflicts:
                    seq += 1
                neg_cid = f"CONFLICT-{seq:02d}"
                doc["next_conflict_seq"] = seq + 1
                involved = sorted(
                    peer_sids | {session_id},
                    key=lambda s: (float(sessions.get(s, {}).get("created_ts") or 0.0), s),
                )
                agents_map = {s: str(sessions.get(s, {}).get("agent") or s) for s in involved}
                agents_map[session_id] = agent
                conflicts[neg_cid] = {
                    "conflict_id": neg_cid,
                    "status": "negotiating",
                    "paths": [rel_path],
                    "sessions": involved,
                    "agents": agents_map,
                    "created_at": now_iso,
                    "created_ts": now,
                    "updated_at": now_iso,
                    "proposals": [],
                    "spokesperson_session_id": "",
                    "spokesperson_agent": "",
                    "question": "",
                    "options": [],
                    "reason": "",
                    "escalated_at": "",
                    "answer": "",
                    "answered_by": "",
                    "answered_in_session": "",
                    "resolved_at": "",
                    "resolution_type": "",
                    "decision_id": "",
                }

            _atomic_write_json(amb_path, doc)
            peer_desc = ", ".join(f"{pa} ({psid})" for psid, pa, _ in overlapping_peers[:3])
            warn_msg = (
                f"[CNS AMBIENT OVERLAP WARNING {neg_cid}] {rel_path} overlaps live peer lease held by "
                f"{peer_desc}. Negotiate compatible split via cns_ambient.negotiate_ambient_conflict() "
                f"or escalate once via cns_ambient.escalate_ambient_conflict()."
            )
            return _allow(is_antigravity, warning=warn_msg)

        # 3. Clean path -> auto-record/extend session lease.
        _record_lease(doc, session_id, agent, rel_path, now)
        _atomic_write_json(amb_path, doc)
        return _allow(is_antigravity)


def _record_lease(doc: dict[str, Any], session_id: str, agent: str, rel_path: str, now: float) -> None:
    leases = doc.setdefault("leases", {})
    existing = leases.get(session_id) if isinstance(leases.get(session_id), dict) else {}
    cur_paths = [str(p) for p in (existing.get("paths") or []) if str(p)]
    if rel_path not in cur_paths:
        cur_paths.append(rel_path)
    acquired_ts = float(existing.get("acquired_ts") or now)
    leases[session_id] = {
        "session_id": session_id,
        "agent": agent,
        "paths": cur_paths,
        "intent": str(existing.get("intent") or ""),
        "acquired_at": str(existing.get("acquired_at") or _utc_iso(acquired_ts)),
        "acquired_ts": acquired_ts,
        "last_seen_ts": now,
        "ttl_seconds": _DEFAULT_LEASE_TTL_SECONDS,
        "expires_at_ts": now + _DEFAULT_LEASE_TTL_SECONDS,
    }
    if session_id in doc.get("sessions", {}):
        doc["sessions"][session_id]["paths"] = list(cur_paths)


def run_hook(stdin_text: str) -> dict[str, Any]:
    if not stdin_text or not stdin_text.strip():
        return {}
    try:
        payload = json.loads(stdin_text)
    except ValueError:
        return {}
    if not isinstance(payload, dict):
        return {}
    return evaluate_hook_payload(payload)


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
