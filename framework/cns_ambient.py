"""Ambient cross-chat peer discovery, pre-edit overlap guard, and deterministic conflict arbitration.

Enables independent IDE sessions (Antigravity, Claude Code, Codex, Cursor) working in
the same repository without prior coordination to:
  1. Discover live sibling sessions via atomic TTL-pruned heartbeats in
     ``.cns-board/ambient.json`` (dual-reading ``.eos-board/ambient.json``).
  2. Detect live file/directory/glob overlaps before edits via ``cns_board.paths_overlap``.
  3. Negotiate compatible splits/sequencing over ``.cns-board/messages.jsonl``.
  4. Deterministically elect EXACTLY ONE spokesperson on unresolvable conflicts
     ("one asks, all hold, answer anywhere") under ``cns_board.board_lock``.
  5. Broadcast user answers from any chat or Dashboard to unblock all holding peers.

Pure Python 3.9+ standard library plus sibling ``framework`` modules only:
zero network imports, zero subprocesses, zero ``eval``/``exec``, zero file deletions.
"""

from __future__ import annotations

import copy
import json
import os
import re
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from _atomic import atomic_write_json
import cns_board
import cns_config

AMBIENT_FILENAME = "ambient.json"
DEFAULT_SESSION_TTL_SECONDS = 900
DEFAULT_LEASE_TTL_SECONDS = 600
MAX_RADAR_CHARS = 450

AMBIENT_CONFLICT_STATES: tuple[str, ...] = (
    "none",
    "negotiating",
    "escalated",
    "resolved",
)

AMBIENT_ACTIONS: tuple[str, ...] = (
    "allow",
    "negotiate",
    "ask_user",
    "hold_wait_user",
    "resume_with_decision",
)

_PRIVATE_SEGMENTS: frozenset[str] = frozenset(
    {
        ".cns-local",
        ".eos-local",
        ".private-provenance",
        "private",
    }
)


def evaluate_ambient_conflict_gate(
    has_live_peer_overlap: bool,
    same_session: bool,
    conflict_state: str,
    is_spokesperson: bool,
    has_user_answer: bool,
    force_override: bool = False,
) -> tuple[bool, str, str]:
    """Pure deterministic conflict gate matrix (suitable for Lean 4 ``decide`` export).

    Returns ``(write_allowed, action, reason_code)``.
    """
    state = str(conflict_state or "").strip().lower()
    if state not in AMBIENT_CONFLICT_STATES:
        raise ValueError(
            f"Invalid conflict_state {conflict_state!r}; expected one of {', '.join(AMBIENT_CONFLICT_STATES)}"
        )

    if not bool(has_live_peer_overlap):
        return (True, "allow", "no_peer_overlap")
    if bool(same_session):
        return (True, "allow", "same_session_lease")

    if state == "resolved" or bool(has_user_answer):
        reason = "conflict_resolved" if state == "resolved" else "user_answer_present"
        return (True, "resume_with_decision", reason)

    if bool(force_override):
        return (True, "allow", "force_override")

    if state == "escalated":
        if bool(is_spokesperson):
            return (False, "ask_user", "escalated_spokesperson_ask_user")
        return (False, "hold_wait_user", "escalated_peer_hold_wait_user")

    if state == "negotiating":
        return (False, "negotiate", "overlap_negotiating")
    return (False, "negotiate", "overlap_fresh_negotiate")


def _utc_iso(ts: float | None = None) -> str:
    dt = datetime.fromtimestamp(time.time() if ts is None else float(ts), tz=timezone.utc)
    return dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _current_host() -> str:
    try:
        node = os.uname().nodename
        if node:
            return node.split(".", 1)[0]
    except Exception:  # noqa: BLE001
        pass
    return os.environ.get("HOSTNAME", "").split(".", 1)[0] or "localhost"


def _is_private_path(raw_path: str) -> bool:
    norm = cns_board.normalize_owned_path(raw_path).lower()
    if not norm:
        return False
    if "internal/private" in norm:
        return True
    parts = [p for p in norm.split("/") if p]
    if any(part in _PRIVATE_SEGMENTS for part in parts):
        return True
    if any(part.startswith("private_") or part.endswith("_private") for part in parts):
        return True
    return False


def _filter_paths(paths: list[str], *, exclude_private: bool) -> list[str]:
    if not exclude_private:
        return list(paths)
    return [p for p in paths if not _is_private_path(p)]


def _empty_ambient_doc(now: float) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "updated_at": _utc_iso(now),
        "next_conflict_seq": 1,
        "sessions": {},
        "leases": {},
        "conflicts": {},
    }


def _ambient_read_path(root: Path, bdir: Path) -> Path:
    primary = bdir / AMBIENT_FILENAME
    if primary.is_file():
        return primary
    legacy = root / cns_board.LEGACY_BOARD_DIR_NAME / AMBIENT_FILENAME
    if legacy.is_file():
        return legacy
    return primary


def _load_ambient_unlocked(root: Path, bdir: Path, now: float) -> dict[str, Any]:
    path = _ambient_read_path(root, bdir)
    if not path.is_file() or path.is_symlink():
        return _empty_ambient_doc(now)
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
        loaded = json.loads(raw)
    except (OSError, ValueError):
        return _empty_ambient_doc(now)
    if not isinstance(loaded, dict):
        return _empty_ambient_doc(now)
    doc = _empty_ambient_doc(now)
    doc["updated_at"] = str(loaded.get("updated_at") or doc["updated_at"])
    try:
        doc["next_conflict_seq"] = max(1, int(loaded.get("next_conflict_seq") or 1))
    except (TypeError, ValueError):
        doc["next_conflict_seq"] = 1
    if isinstance(loaded.get("sessions"), dict):
        doc["sessions"] = {
            str(k): dict(v)
            for k, v in loaded["sessions"].items()
            if isinstance(v, dict) and str(k).strip()
        }
    if isinstance(loaded.get("leases"), dict):
        doc["leases"] = {
            str(k): dict(v)
            for k, v in loaded["leases"].items()
            if isinstance(v, dict) and str(k).strip()
        }
    if isinstance(loaded.get("conflicts"), dict):
        doc["conflicts"] = {
            str(k): dict(v)
            for k, v in loaded["conflicts"].items()
            if isinstance(v, dict) and str(k).strip()
        }
    return doc


def _prune_expired_unlocked(doc: dict[str, Any], now: float) -> None:
    sessions = doc.get("sessions")
    if isinstance(sessions, dict):
        expired_sids = [
            sid
            for sid, rec in sessions.items()
            if float(rec.get("expires_at_ts") or 0.0) <= now or float(rec.get("ttl_seconds") or 0) <= 0
        ]
        for sid in expired_sids:
            sessions.pop(sid, None)

    leases = doc.get("leases")
    if isinstance(leases, dict):
        expired_lids = [
            sid
            for sid, rec in leases.items()
            if float(rec.get("expires_at_ts") or 0.0) <= now
            or float(rec.get("ttl_seconds") or 0) <= 0
            or (isinstance(sessions, dict) and sid not in sessions)
        ]
        for sid in expired_lids:
            leases.pop(sid, None)


def _save_ambient_unlocked(bdir: Path, doc: dict[str, Any], now: float) -> None:
    doc["updated_at"] = _utc_iso(now)
    bdir.mkdir(parents=True, exist_ok=True)
    atomic_write_json(bdir / AMBIENT_FILENAME, doc, indent=2, ensure_ascii=False)


def _append_board_message_unlocked(
    bdir: Path,
    *,
    from_agent: str,
    kind: str,
    message: str,
    to: str = "@all",
    paths: list[str] | None = None,
    priority: str = "normal",
    sender_type: str = "agent",
    tool: str = "",
    session_id: str = "",
    conflict_id: str = "",
    extra: dict[str, Any] | None = None,
    now: float,
) -> dict[str, Any]:
    """Append an ambient coordination event directly to ``messages.jsonl`` under held ``board_lock``."""
    messages = cns_board._load_messages_unlocked(bdir, allow_repair=True)
    now_iso = _utc_iso(now)
    dt = datetime.fromtimestamp(now, tz=timezone.utc)
    msg_id = f"MSG-{dt.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}"
    clean_msg = str(message or "").strip()
    if len(clean_msg.encode("utf-8")) > cns_board.MAX_MESSAGE_BYTES:
        clean_msg = clean_msg.encode("utf-8")[: cns_board.MAX_MESSAGE_BYTES].decode("utf-8", errors="ignore")
    entry: dict[str, Any] = {
        "id": msg_id,
        "ts": now_iso,
        "from_agent": str(from_agent or "ambient").strip() or "ambient",
        "from_tool": str(tool or "").strip() or None,
        "from_user": None,
        "from_host": _current_host(),
        "to": str(to or "@all").strip() or "@all",
        "epic": None,
        "card": None,
        "paths": cns_board.normalize_owned_paths(list(paths or ())),
        "kind": str(kind).strip().lower(),
        "reply_to": None,
        "thread_id": conflict_id or msg_id,
        "message": clean_msg,
        "sender_type": sender_type,
        "priority": priority,
        "pause_epoch": 0,
        "requires_checkin": False,
        "approval_state": "approved",
    }
    if session_id:
        entry["session_id"] = str(session_id).strip()
    if conflict_id:
        entry["conflict_id"] = str(conflict_id).strip()
    if isinstance(extra, dict):
        for k, v in extra.items():
            if k not in entry:
                entry[k] = v
    messages.append(entry)
    cns_board._save_messages_unlocked(bdir, messages)
    return entry


def _session_sort_key(rec: dict[str, Any]) -> tuple[float, str]:
    try:
        cts = float(rec.get("created_ts") or 0.0)
    except (TypeError, ValueError):
        cts = 0.0
    return (cts, str(rec.get("session_id") or ""))


def _upsert_session_unlocked(
    doc: dict[str, Any],
    *,
    session_id: str,
    agent: str,
    tool: str = "",
    intent: str = "",
    paths: list[str] | tuple[str, ...] = (),
    branch: str = "",
    ttl_seconds: int = DEFAULT_SESSION_TTL_SECONDS,
    now: float,
    merge_paths: bool = False,
) -> dict[str, Any]:
    sid = str(session_id or "").strip()
    if not sid:
        raise ValueError("session_id must be non-empty")
    clean_agent = str(agent or sid).strip() or sid
    ttl = max(1, int(ttl_seconds))
    norm_paths = cns_board.normalize_owned_paths(list(paths or ()))
    sessions = doc.setdefault("sessions", {})
    existing = sessions.get(sid) if isinstance(sessions.get(sid), dict) else {}
    created_ts = float(existing.get("created_ts") or now)
    created_at = str(existing.get("created_at") or _utc_iso(created_ts))
    if merge_paths and isinstance(existing.get("paths"), list):
        norm_paths = cns_board.normalize_owned_paths(list(existing["paths"]) + norm_paths)
    elif not norm_paths and isinstance(existing.get("paths"), list) and not paths:
        norm_paths = cns_board.normalize_owned_paths(list(existing["paths"]))

    rec = {
        "session_id": sid,
        "agent": clean_agent,
        "tool": str(tool or existing.get("tool") or "").strip(),
        "intent": str(intent or existing.get("intent") or "").strip(),
        "paths": norm_paths,
        "branch": str(branch or existing.get("branch") or "").strip(),
        "host": str(existing.get("host") or _current_host()),
        "created_at": created_at,
        "created_ts": created_ts,
        "last_seen": _utc_iso(now),
        "last_seen_ts": now,
        "ttl_seconds": ttl,
        "expires_at_ts": now + ttl,
    }
    sessions[sid] = rec
    return rec


def _peer_active_paths(doc: dict[str, Any], peer_sid: str) -> list[str]:
    paths: list[str] = []
    lease = (doc.get("leases") or {}).get(peer_sid)
    if isinstance(lease, dict) and isinstance(lease.get("paths"), list):
        paths.extend(str(p) for p in lease["paths"])
    sess = (doc.get("sessions") or {}).get(peer_sid)
    if isinstance(sess, dict) and isinstance(sess.get("paths"), list):
        paths.extend(str(p) for p in sess["paths"])
    return cns_board.normalize_owned_paths(paths)


def _paths_list_overlap(paths_a: list[str], paths_b: list[str]) -> list[str]:
    hits: list[str] = []
    seen: set[str] = set()
    for pa in paths_a:
        for pb in paths_b:
            if cns_board.paths_overlap(pa, pb):
                for item in (pa, pb):
                    if item not in seen:
                        seen.add(item)
                        hits.append(item)
    return hits


def _next_conflict_id_unlocked(doc: dict[str, Any]) -> str:
    conflicts = doc.setdefault("conflicts", {})
    seq = int(doc.get("next_conflict_seq") or 1)
    while True:
        cid = f"CONFLICT-{seq:02d}"
        seq += 1
        if cid not in conflicts:
            doc["next_conflict_seq"] = seq
            return cid


def _find_matching_conflict_unlocked(
    doc: dict[str, Any],
    *,
    session_id: str,
    target_paths: list[str],
    peer_sids: set[str],
    statuses: tuple[str, ...],
) -> dict[str, Any] | None:
    conflicts = doc.get("conflicts") or {}
    for cid in sorted(conflicts):
        c = conflicts[cid]
        if not isinstance(c, dict):
            continue
        st = str(c.get("status") or "").strip().lower()
        if st not in statuses:
            continue
        c_paths = cns_board.normalize_owned_paths(list(c.get("paths") or ()))
        if not _paths_list_overlap(target_paths, c_paths):
            continue
        c_sessions = set(str(s) for s in (c.get("sessions") or ()))
        if st == "resolved":
            if session_id in c_sessions and (not peer_sids or bool(c_sessions & peer_sids)):
                return c
        else:
            if (session_id in c_sessions) or bool(c_sessions & peer_sids):
                return c
    return None


def heartbeat_ambient_session(
    repo_root: Path | str,
    *,
    session_id: str,
    agent: str,
    tool: str = "",
    intent: str = "",
    paths: list[str] | tuple[str, ...] = (),
    branch: str = "",
    ttl_seconds: int = DEFAULT_SESSION_TTL_SECONDS,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Atomically upsert session in ``.cns-board/ambient.json``, prune expired TTLs, and return active peers."""
    root = cns_board.resolve_primary_repo_root(repo_root)
    now = time.time() if now_ts is None else float(now_ts)
    sid = str(session_id or "").strip()
    with cns_board.board_lock(root) as bdir:
        doc = _load_ambient_unlocked(root, bdir, now)
        _prune_expired_unlocked(doc, now)
        rec = _upsert_session_unlocked(
            doc,
            session_id=sid,
            agent=agent,
            tool=tool,
            intent=intent,
            paths=paths,
            branch=branch,
            ttl_seconds=ttl_seconds,
            now=now,
        )
        _save_ambient_unlocked(bdir, doc, now)
        peers = [
            copy.deepcopy(v)
            for k, v in sorted(doc["sessions"].items(), key=lambda kv: _session_sort_key(kv[1]))
            if k != sid
        ]
    return {
        "ok": True,
        "session_id": sid,
        "session": copy.deepcopy(rec),
        "peers": peers,
        "active_peer_count": len(peers),
    }


def acquire_ambient_lease(
    repo_root: Path | str,
    *,
    session_id: str,
    agent: str,
    paths: list[str] | tuple[str, ...],
    intent: str = "",
    ttl_seconds: int = DEFAULT_LEASE_TTL_SECONDS,
    tool: str = "",
    branch: str = "",
    force_override: bool = False,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Acquire/extend a non-overlapping path lease or return a deterministic conflict gate action."""
    root = cns_board.resolve_primary_repo_root(repo_root)
    now = time.time() if now_ts is None else float(now_ts)
    sid = str(session_id or "").strip()
    if not sid:
        raise ValueError("session_id must be non-empty")
    clean_agent = str(agent or sid).strip() or sid
    norm_paths = cns_board.normalize_owned_paths(list(paths or ()))
    ttl = max(1, int(ttl_seconds))

    with cns_board.board_lock(root) as bdir:
        doc = _load_ambient_unlocked(root, bdir, now)
        _prune_expired_unlocked(doc, now)
        _upsert_session_unlocked(
            doc,
            session_id=sid,
            agent=clean_agent,
            tool=tool,
            intent=intent,
            paths=(),
            branch=branch,
            ttl_seconds=max(DEFAULT_SESSION_TTL_SECONDS, ttl),
            now=now,
        )

        if not norm_paths:
            _save_ambient_unlocked(bdir, doc, now)
            allowed, action, reason_code = evaluate_ambient_conflict_gate(
                False, True, "none", False, False, force_override
            )
            return {
                "ok": allowed,
                "action": action,
                "reason_code": reason_code,
                "conflict_id": None,
                "overlapping_peers": [],
                "overlapping_paths": [],
                "lease": None,
            }

        # Collect overlapping active peer sessions/leases.
        overlapping_peers: list[dict[str, Any]] = []
        overlapping_paths: list[str] = []
        seen_op_paths: set[str] = set()
        peer_sids: set[str] = set()

        for peer_sid, peer_sess in sorted(doc["sessions"].items(), key=lambda kv: _session_sort_key(kv[1])):
            if peer_sid == sid:
                continue
            peer_paths = _peer_active_paths(doc, peer_sid)
            if not peer_paths:
                continue
            matched_req = [
                req for req in norm_paths if any(cns_board.paths_overlap(req, pp) for pp in peer_paths)
            ]
            matched_peer = [
                pp for pp in peer_paths if any(cns_board.paths_overlap(req, pp) for req in norm_paths)
            ]
            if matched_req:
                peer_sids.add(peer_sid)
                overlapping_peers.append(
                    {
                        "session_id": peer_sid,
                        "agent": str(peer_sess.get("agent") or peer_sid),
                        "tool": str(peer_sess.get("tool") or ""),
                        "intent": str(peer_sess.get("intent") or ""),
                        "paths": matched_peer,
                    }
                )
                for p_item in matched_req:
                    if p_item not in seen_op_paths:
                        seen_op_paths.add(p_item)
                        overlapping_paths.append(p_item)

        # Also block if an unresolved escalated conflict covers the requested path(s) even if the
        # originating peer's lease hasn't been refreshed.
        escalated_match = _find_matching_conflict_unlocked(
            doc,
            session_id=sid,
            target_paths=norm_paths,
            peer_sids=peer_sids,
            statuses=("escalated",),
        )
        if escalated_match is not None and not force_override:
            cid = str(escalated_match["conflict_id"])
            c_sessions = list(escalated_match.get("sessions") or [])
            if sid not in c_sessions:
                c_sessions.append(sid)
                escalated_match["sessions"] = c_sessions
            agents_map = escalated_match.setdefault("agents", {})
            agents_map[sid] = clean_agent
            escalated_match["updated_at"] = _utc_iso(now)
            spokesperson_sid = str(escalated_match.get("spokesperson_session_id") or "")
            is_spokesperson = bool(spokesperson_sid and spokesperson_sid == sid)
            allowed, action, reason_code = evaluate_ambient_conflict_gate(
                True,
                False,
                "escalated",
                is_spokesperson,
                False,
                force_override,
            )
            _save_ambient_unlocked(bdir, doc, now)
            return {
                "ok": allowed,
                "action": action,
                "reason_code": reason_code,
                "conflict_id": cid,
                "spokesperson_session_id": spokesperson_sid,
                "is_spokesperson": is_spokesperson,
                "overlapping_peers": overlapping_peers,
                "overlapping_paths": overlapping_paths or norm_paths,
                "lease": None,
            }

        if overlapping_peers and not force_override:
            # Check if a resolved conflict already answered this overlap for these peers.
            resolved_match = _find_matching_conflict_unlocked(
                doc,
                session_id=sid,
                target_paths=norm_paths,
                peer_sids=peer_sids,
                statuses=("resolved",),
            )
            if resolved_match is not None:
                allowed, action, reason_code = evaluate_ambient_conflict_gate(
                    True,
                    False,
                    "resolved",
                    str(resolved_match.get("spokesperson_session_id") or "") == sid,
                    bool(resolved_match.get("answer")),
                    force_override,
                )
                lease_rec = _record_lease_unlocked(doc, sid, clean_agent, norm_paths, intent, ttl, now)
                _save_ambient_unlocked(bdir, doc, now)
                return {
                    "ok": allowed,
                    "action": action,
                    "reason_code": reason_code,
                    "conflict_id": str(resolved_match["conflict_id"]),
                    "answer": str(resolved_match.get("answer") or ""),
                    "overlapping_peers": overlapping_peers,
                    "overlapping_paths": overlapping_paths,
                    "lease": copy.deepcopy(lease_rec),
                }

            # Reuse existing negotiating conflict or create a new one.
            neg_match = _find_matching_conflict_unlocked(
                doc,
                session_id=sid,
                target_paths=norm_paths,
                peer_sids=peer_sids,
                statuses=("negotiating",),
            )
            if neg_match is None:
                cid = _next_conflict_id_unlocked(doc)
                involved = sorted(peer_sids | {sid}, key=lambda s: _session_sort_key(doc["sessions"].get(s, {"session_id": s})))
                agents_map = {s: str(doc["sessions"].get(s, {}).get("agent") or s) for s in involved}
                agents_map[sid] = clean_agent
                neg_match = {
                    "conflict_id": cid,
                    "status": "negotiating",
                    "paths": cns_board.normalize_owned_paths(overlapping_paths),
                    "sessions": involved,
                    "agents": agents_map,
                    "created_at": _utc_iso(now),
                    "created_ts": now,
                    "updated_at": _utc_iso(now),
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
                doc.setdefault("conflicts", {})[cid] = neg_match
            else:
                cid = str(neg_match["conflict_id"])
                cur_sessions = set(str(s) for s in (neg_match.get("sessions") or []))
                cur_sessions |= peer_sids | {sid}
                neg_match["sessions"] = sorted(
                    cur_sessions,
                    key=lambda s: _session_sort_key(doc["sessions"].get(s, {"session_id": s})),
                )
                agents_map = neg_match.setdefault("agents", {})
                for ps in peer_sids:
                    agents_map.setdefault(ps, str(doc["sessions"].get(ps, {}).get("agent") or ps))
                agents_map[sid] = clean_agent
                neg_match["paths"] = cns_board.normalize_owned_paths(
                    list(neg_match.get("paths") or []) + overlapping_paths
                )
                neg_match["updated_at"] = _utc_iso(now)

            allowed, action, reason_code = evaluate_ambient_conflict_gate(
                True, False, "negotiating", False, False, force_override
            )
            _save_ambient_unlocked(bdir, doc, now)
            return {
                "ok": allowed,
                "action": action,
                "reason_code": reason_code,
                "conflict_id": cid,
                "overlapping_peers": overlapping_peers,
                "overlapping_paths": overlapping_paths,
                "lease": None,
            }

        # Clean path lease (or force_override).
        lease_rec = _record_lease_unlocked(doc, sid, clean_agent, norm_paths, intent, ttl, now)
        _save_ambient_unlocked(bdir, doc, now)
        allowed, action, reason_code = evaluate_ambient_conflict_gate(
            bool(overlapping_peers), not bool(overlapping_peers), "none", False, False, force_override
        )
        return {
            "ok": allowed,
            "action": action,
            "reason_code": reason_code,
            "conflict_id": None,
            "overlapping_peers": overlapping_peers,
            "overlapping_paths": [],
            "lease": copy.deepcopy(lease_rec),
        }


def _record_lease_unlocked(
    doc: dict[str, Any],
    sid: str,
    agent: str,
    norm_paths: list[str],
    intent: str,
    ttl: int,
    now: float,
) -> dict[str, Any]:
    leases = doc.setdefault("leases", {})
    existing_lease = leases.get(sid) if isinstance(leases.get(sid), dict) else {}
    merged_paths = cns_board.normalize_owned_paths(list(existing_lease.get("paths") or []) + norm_paths)
    acquired_ts = float(existing_lease.get("acquired_ts") or now)
    lease_rec = {
        "session_id": sid,
        "agent": agent,
        "paths": merged_paths,
        "intent": str(intent or existing_lease.get("intent") or "").strip(),
        "acquired_at": str(existing_lease.get("acquired_at") or _utc_iso(acquired_ts)),
        "acquired_ts": acquired_ts,
        "last_seen_ts": now,
        "ttl_seconds": ttl,
        "expires_at_ts": now + ttl,
    }
    leases[sid] = lease_rec
    if sid in doc.get("sessions", {}):
        doc["sessions"][sid]["paths"] = list(merged_paths)
    return lease_rec


def negotiate_ambient_conflict(
    repo_root: Path | str,
    *,
    conflict_id: str,
    session_id: str,
    agent: str,
    proposal: str,
    compatible: bool = True,
    resolved_paths: list[str] | tuple[str, ...] | None = None,
    sequenced: bool = False,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Post a peer negotiation proposal and self-resolve cleanly if all peers agree non-overlapping/sequenced."""
    root = cns_board.resolve_primary_repo_root(repo_root)
    now = time.time() if now_ts is None else float(now_ts)
    cid = str(conflict_id or "").strip()
    sid = str(session_id or "").strip()
    clean_agent = str(agent or sid).strip() or sid
    clean_proposal = str(proposal or "").strip()
    if not cid or not sid:
        raise ValueError("conflict_id and session_id are required")
    if not clean_proposal:
        raise ValueError("proposal must be non-empty")

    norm_resolved: list[str] | None = None
    if resolved_paths is not None:
        norm_resolved = cns_board.normalize_owned_paths(list(resolved_paths))

    with cns_board.board_lock(root) as bdir:
        doc = _load_ambient_unlocked(root, bdir, now)
        _prune_expired_unlocked(doc, now)
        conflicts = doc.get("conflicts") or {}
        conflict = conflicts.get(cid)
        if not isinstance(conflict, dict):
            raise ValueError(f"Unknown ambient conflict {cid!r}")

        sessions_list = list(conflict.get("sessions") or [])
        if sid not in sessions_list:
            sessions_list.append(sid)
            conflict["sessions"] = sessions_list
        conflict.setdefault("agents", {})[sid] = clean_agent

        proposals = conflict.setdefault("proposals", [])
        prop_rec: dict[str, Any] = {
            "session_id": sid,
            "agent": clean_agent,
            "proposal": clean_proposal,
            "compatible": bool(compatible),
            "resolved_paths": norm_resolved,
            "sequenced": bool(sequenced),
            "ts": _utc_iso(now),
        }
        proposals.append(prop_rec)
        conflict["updated_at"] = _utc_iso(now)

        msg_entry = _append_board_message_unlocked(
            bdir,
            from_agent=clean_agent,
            kind="ambient_negotiate",
            message=f"[{cid} NEGOTIATE] {clean_proposal}",
            to="@all",
            paths=norm_resolved or [],
            priority="normal",
            session_id=sid,
            conflict_id=cid,
            extra={"compatible": bool(compatible), "sequenced": bool(sequenced)},
            now=now,
        )

        # Evaluate whether all involved peers have agreed on a compatible resolution.
        latest_by_sid: dict[str, dict[str, Any]] = {}
        for pr in proposals:
            if isinstance(pr, dict) and pr.get("session_id"):
                latest_by_sid[str(pr["session_id"])] = pr

        involved = [str(s) for s in conflict.get("sessions") or [] if str(s)]
        auto_resolved = False
        resolve_block_reason = ""

        if conflict.get("status") == "resolved":
            auto_resolved = True
        elif (
            conflict.get("status") == "negotiating"
            and len(involved) >= 2
            and all(s in latest_by_sid for s in involved)
            and all(bool(latest_by_sid[s].get("compatible")) for s in involved)
        ):
            # Check whether proposed paths are non-overlapping or explicitly sequenced.
            any_sequenced = any(bool(latest_by_sid[s].get("sequenced")) for s in involved)
            supplied_nonempty = [
                (s, latest_by_sid[s]["resolved_paths"])
                for s in involved
                if latest_by_sid[s].get("resolved_paths") is not None
                and len(latest_by_sid[s]["resolved_paths"]) > 0
            ]
            paths_still_overlap = False
            if not any_sequenced and len(supplied_nonempty) >= 2:
                for i in range(len(supplied_nonempty)):
                    for j in range(i + 1, len(supplied_nonempty)):
                        if _paths_list_overlap(supplied_nonempty[i][1], supplied_nonempty[j][1]):
                            paths_still_overlap = True
                            break
                    if paths_still_overlap:
                        break

            if not paths_still_overlap:
                # Apply agreed resolved_paths to peer leases & sessions cleanly.
                for s in involved:
                    rp = latest_by_sid[s].get("resolved_paths")
                    if rp is not None:
                        if s in doc.get("leases", {}):
                            doc["leases"][s]["paths"] = list(rp)
                        if s in doc.get("sessions", {}):
                            doc["sessions"][s]["paths"] = list(rp)
                conflict["status"] = "resolved"
                conflict["resolution_type"] = "negotiated"
                conflict["answer"] = " ; ".join(
                    f"{latest_by_sid[s]['agent']}: {latest_by_sid[s]['proposal']}" for s in involved
                )
                conflict["resolved_at"] = _utc_iso(now)
                conflict["updated_at"] = _utc_iso(now)
                auto_resolved = True
            else:
                resolve_block_reason = "resolved_paths_still_overlap"

        _save_ambient_unlocked(bdir, doc, now)

    return {
        "ok": True,
        "conflict_id": cid,
        "status": str(conflict.get("status") or "negotiating"),
        "resolved": auto_resolved,
        "reason": resolve_block_reason or ("negotiated_cleanly" if auto_resolved else "awaiting_peer_response"),
        "message_id": msg_entry["id"],
    }


def escalate_ambient_conflict(
    repo_root: Path | str,
    *,
    conflict_id: str,
    session_id: str,
    agent: str,
    question: str,
    options: list[str] | tuple[str, ...] = (),
    reason: str = "",
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Escalate conflict and deterministically elect EXACTLY ONE spokesperson under ``board_lock``."""
    root = cns_board.resolve_primary_repo_root(repo_root)
    now = time.time() if now_ts is None else float(now_ts)
    cid = str(conflict_id or "").strip()
    sid = str(session_id or "").strip()
    clean_agent = str(agent or sid).strip() or sid
    clean_question = str(question or "").strip()
    if not cid or not sid:
        raise ValueError("conflict_id and session_id are required")
    if not clean_question:
        raise ValueError("question must be non-empty")
    clean_options = [str(o).strip() for o in (options or ()) if str(o).strip()]

    with cns_board.board_lock(root) as bdir:
        doc = _load_ambient_unlocked(root, bdir, now)
        _prune_expired_unlocked(doc, now)
        conflicts = doc.get("conflicts") or {}
        conflict = conflicts.get(cid)
        if not isinstance(conflict, dict):
            raise ValueError(f"Unknown ambient conflict {cid!r}")

        cur_status = str(conflict.get("status") or "negotiating").strip().lower()
        if cur_status == "resolved":
            spokes_sid = str(conflict.get("spokesperson_session_id") or "")
            return {
                "ok": True,
                "conflict_id": cid,
                "status": "resolved",
                "spokesperson_session_id": spokes_sid,
                "spokesperson_agent": str(conflict.get("spokesperson_agent") or ""),
                "is_spokesperson": False,
                "action": "resume_with_decision",
                "message": f"[{cid}] Already resolved: {conflict.get('answer') or 'negotiated'}",
                "already_escalated": False,
            }

        sessions_list = list(conflict.get("sessions") or [])
        if sid not in sessions_list:
            sessions_list.append(sid)
            conflict["sessions"] = sessions_list
        agents_map = conflict.setdefault("agents", {})
        agents_map[sid] = clean_agent

        active_sessions = doc.get("sessions") or {}
        already_escalated = cur_status == "escalated" and bool(conflict.get("spokesperson_session_id"))

        if already_escalated:
            spokes_sid = str(conflict["spokesperson_session_id"])
            spokes_agent = str(conflict.get("spokesperson_agent") or agents_map.get(spokes_sid) or spokes_sid)
        else:
            candidates = [s for s in sessions_list if s in active_sessions] or list(sessions_list)
            spokes_sid = min(
                candidates,
                key=lambda s: _session_sort_key(active_sessions.get(s, {"created_ts": float("inf"), "session_id": s})),
            )
            spokes_agent = str(
                active_sessions.get(spokes_sid, {}).get("agent")
                or agents_map.get(spokes_sid)
                or spokes_sid
            )
            conflict["status"] = "escalated"
            conflict["spokesperson_session_id"] = spokes_sid
            conflict["spokesperson_agent"] = spokes_agent
            conflict["question"] = clean_question
            conflict["options"] = clean_options
            conflict["reason"] = str(reason or "").strip()
            conflict["escalated_at"] = _utc_iso(now)
            conflict["updated_at"] = _utc_iso(now)

            opts_txt = f" Options: {' | '.join(clean_options)}" if clean_options else ""
            _append_board_message_unlocked(
                bdir,
                from_agent=clean_agent,
                kind="ambient_conflict_escalated",
                message=(
                    f"[{cid} ESCALATED] Spokesperson={spokes_agent} ({spokes_sid}). "
                    f"All other peers HOLD. Question: {clean_question}{opts_txt}"
                ),
                to="@all",
                paths=list(conflict.get("paths") or []),
                priority="high",
                session_id=sid,
                conflict_id=cid,
                extra={
                    "spokesperson_session_id": spokes_sid,
                    "spokesperson_agent": spokes_agent,
                    "needs_human": True,
                },
                now=now,
            )

        is_spokesperson = sid == spokes_sid
        _, action, _ = evaluate_ambient_conflict_gate(
            True, False, "escalated", is_spokesperson, False, False
        )
        if is_spokesperson:
            opts_line = f" Options: {', '.join(clean_options)}." if clean_options else ""
            tailored_msg = (
                f"[{cid}] You are the elected SPOKESPERSON ({spokes_agent}). "
                f"Ask the user ONCE: {conflict.get('question') or clean_question}.{opts_line} "
                f"Hold edits on {', '.join(conflict.get('paths') or [])} until resolved."
            )
        else:
            tailored_msg = (
                f"[{cid}] HOLD writes on {', '.join(conflict.get('paths') or [])}. "
                f"Spokesperson {spokes_agent} ({spokes_sid}) is asking the user; "
                f"do NOT ask a duplicate question. You will unblock when answered in any chat."
            )

        _save_ambient_unlocked(bdir, doc, now)

    return {
        "ok": True,
        "conflict_id": cid,
        "status": "escalated",
        "spokesperson_session_id": spokes_sid,
        "spokesperson_agent": spokes_agent,
        "is_spokesperson": is_spokesperson,
        "action": action,
        "message": tailored_msg,
        "already_escalated": already_escalated,
    }


def resolve_ambient_conflict(
    repo_root: Path | str,
    *,
    conflict_id: str,
    answer: str,
    answered_by: str = "owner",
    answered_in_session: str = "",
    create_decision: bool = False,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Answer-anywhere resolution: record user's answer, clear hold barrier, and broadcast to all peers."""
    root = cns_board.resolve_primary_repo_root(repo_root)
    now = time.time() if now_ts is None else float(now_ts)
    cid = str(conflict_id or "").strip()
    clean_answer = str(answer or "").strip()
    clean_by = str(answered_by or "owner").strip() or "owner"
    clean_ans_sid = str(answered_in_session or "").strip()
    if not cid:
        raise ValueError("conflict_id is required")
    if not clean_answer:
        raise ValueError("answer must be non-empty")

    with cns_board.board_lock(root) as bdir:
        doc = _load_ambient_unlocked(root, bdir, now)
        _prune_expired_unlocked(doc, now)
        conflicts = doc.get("conflicts") or {}
        conflict = conflicts.get(cid)
        if not isinstance(conflict, dict):
            raise ValueError(f"Unknown ambient conflict {cid!r}")

        conflict["status"] = "resolved"
        conflict["resolution_type"] = "user_answered"
        conflict["answer"] = clean_answer
        conflict["answered_by"] = clean_by
        conflict["answered_in_session"] = clean_ans_sid
        conflict["resolved_at"] = _utc_iso(now)
        conflict["updated_at"] = _utc_iso(now)
        conflict_paths = list(conflict.get("paths") or [])

        msg_entry = _append_board_message_unlocked(
            bdir,
            from_agent=clean_by,
            kind="ambient_conflict_resolved",
            message=f"[{cid} RESOLVED by {clean_by}] {clean_answer} (resume work per decision)",
            to="@all",
            paths=conflict_paths,
            priority="high",
            sender_type="human_owner",
            session_id=clean_ans_sid,
            conflict_id=cid,
            extra={
                "answer": clean_answer,
                "answered_by": clean_by,
                "answered_in_session": clean_ans_sid,
                "unblock_sessions": list(conflict.get("sessions") or []),
            },
            now=now,
        )
        _save_ambient_unlocked(bdir, doc, now)

    decision_id = ""
    if create_decision:
        decision_id = _record_ambient_decision(
            root,
            conflict_id=cid,
            answer=clean_answer,
            answered_by=clean_by,
            paths=conflict_paths,
            now_ts=now,
        )
        if decision_id:
            with cns_board.board_lock(root) as bdir:
                doc2 = _load_ambient_unlocked(root, bdir, now)
                if cid in (doc2.get("conflicts") or {}):
                    doc2["conflicts"][cid]["decision_id"] = decision_id
                    _save_ambient_unlocked(bdir, doc2, now)

    return {
        "ok": True,
        "conflict_id": cid,
        "status": "resolved",
        "answer": clean_answer,
        "answered_by": clean_by,
        "answered_in_session": clean_ans_sid,
        "message_id": msg_entry["id"],
        "decision_id": decision_id,
        "unblocked_sessions": list(conflict.get("sessions") or []),
    }


def _record_ambient_decision(
    root: Path,
    *,
    conflict_id: str,
    answer: str,
    answered_by: str,
    paths: list[str],
    now_ts: float,
) -> str:
    try:
        import cns_mandates
    except ImportError:
        return ""
    suffix = re.sub(r"[^A-Za-z0-9]+", "", conflict_id.replace("CONFLICT-", "")).upper() or "01"
    dec_id = f"DEC-AMB-{suffix}"
    try:
        cns_mandates.register_decision(
            root,
            dec_id,
            title=f"Ambient conflict {conflict_id}",
            owner_agent=answered_by,
            actor_type="human",
            target_paths=paths,
            summary=answer[:240],
            now_ts=now_ts,
        )
    except Exception:  # noqa: BLE001
        pass
    try:
        cns_mandates.resolve_decision(
            root,
            dec_id,
            resolution=answer,
            actor=answered_by,
            actor_type="human",
            now_ts=now_ts,
        )
    except Exception:  # noqa: BLE001
        return ""
    return dec_id


def classify_peer_activity(
    peer_session: dict[str, Any] | None = None,
    *,
    has_active_lease: bool = False,
    active_presence_cards: list[str] | tuple[str, ...] = (),
    has_active_presence: bool = False,
) -> str:
    """Pure deterministic peer activity classifier returning ``'running' | 'editing' | 'idle'``."""
    _ = peer_session
    clean_cards = [str(c).strip() for c in (active_presence_cards or ()) if str(c).strip()]
    if bool(has_active_presence) or bool(clean_cards):
        return "running"
    if bool(has_active_lease):
        return "editing"
    return "idle"


def format_ambient_radar(
    status: dict[str, Any],
    *,
    session_id: str | None = None,
    max_chars: int = MAX_RADAR_CHARS,
) -> str:
    """Format a compact, bounded (``<= 450`` chars) peer radar summary. Returns ``''`` when solo."""
    sessions = list(status.get("sessions") or [])
    peers = [s for s in sessions if not session_id or s.get("session_id") != session_id]
    open_conflicts = list(status.get("open_conflicts") or [])
    escalated = list(status.get("escalated_conflicts") or [])
    resolved = list(status.get("resolved_conflicts") or [])

    if not peers and not open_conflicts and not escalated and not resolved:
        return ""

    parts: list[str] = []
    if peers:
        peer_bits: list[str] = []
        running_n = 0
        editing_n = 0
        for p in peers:
            act = str(p.get("activity") or "").strip().lower()
            if act not in ("running", "editing", "idle"):
                act = classify_peer_activity(
                    p,
                    has_active_lease=bool(p.get("has_active_lease")),
                    active_presence_cards=list(p.get("active_cards") or ()),
                    has_active_presence=False,
                )
            if act == "running":
                running_n += 1
            elif act == "editing":
                editing_n += 1

        for p in peers[:3]:
            label = str(p.get("agent") or p.get("session_id") or "peer")
            tool = str(p.get("tool") or "").strip()
            tag = f"{label}({tool})" if tool else label
            act = str(p.get("activity") or "").strip().lower()
            if act not in ("running", "editing", "idle"):
                act = classify_peer_activity(
                    p,
                    has_active_lease=bool(p.get("has_active_lease")),
                    active_presence_cards=list(p.get("active_cards") or ()),
                    has_active_presence=False,
                )
            if act == "running":
                cards = [str(c).strip() for c in (p.get("active_cards") or ()) if str(c).strip()]
                if cards:
                    shown_c = ",".join(cards[:2])
                    if len(cards) > 2:
                        shown_c += f"+{len(cards) - 2}"
                    peer_bits.append(f"{tag}[running:{shown_c}]")
                else:
                    peer_bits.append(f"{tag}[running]")
            elif act == "editing":
                p_paths = [str(x) for x in (p.get("paths") or [])]
                if p.get("has_private_paths") and not p_paths:
                    peer_bits.append(f"{tag}[editing:private]")
                elif p_paths:
                    shown = ",".join(p_paths[:2])
                    if len(p_paths) > 2:
                        shown += f"+{len(p_paths) - 2}"
                    if p.get("has_private_paths"):
                        shown += ",private"
                    peer_bits.append(f"{tag}[editing:{shown}]")
                elif p.get("has_private_paths"):
                    peer_bits.append(f"{tag}[editing:private]")
                else:
                    peer_bits.append(f"{tag}[editing]")
            else:
                if p.get("has_private_paths"):
                    peer_bits.append(f"{tag}[idle]:[private]")
                else:
                    peer_bits.append(f"{tag}[idle]")
        extra_peers = f" +{len(peers) - 3} more" if len(peers) > 3 else ""
        counts_tail = f" ({running_n} running, {editing_n} editing)"
        parts.append(f"Peers({len(peers)}): {'; '.join(peer_bits)}{extra_peers}{counts_tail}")

    for c in escalated[:2]:
        cid = str(c.get("conflict_id") or "CONFLICT")
        spokes_sid = str(c.get("spokesperson_session_id") or "")
        spokes_agent = str(c.get("spokesperson_agent") or spokes_sid)
        if session_id and session_id == spokes_sid:
            parts.append(f"{cid} ESCALATED [YOU=SPOKESPERSON ask user once]")
        else:
            parts.append(f"{cid} ESCALATED [HOLD; {spokes_agent} asking user]")

    for c in open_conflicts[:2]:
        if str(c.get("status") or "") == "negotiating":
            cid = str(c.get("conflict_id") or "CONFLICT")
            c_paths = ",".join(str(x) for x in (c.get("paths") or [])[:2])
            parts.append(f"{cid} NEGOTIATING ({c_paths or 'shared'})")

    for c in resolved[:1]:
        cid = str(c.get("conflict_id") or "CONFLICT")
        ans = str(c.get("answer") or "").strip().replace("\n", " ")
        if len(ans) > 80:
            ans = ans[:77] + "..."
        parts.append(f"{cid} RESOLVED: {ans}")

    if not parts:
        return ""
    text = "[CNS AMBIENT] " + " | ".join(parts)
    cap = max(32, int(max_chars))
    if len(text) > cap:
        text = text[: cap - 3].rstrip() + "..."
    return text


def get_ambient_status(
    repo_root: Path | str,
    *,
    session_id: str | None = None,
    exclude_private: bool = False,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Return active sessions, leases, categorized conflicts, and compact radar text."""
    root = cns_board.resolve_primary_repo_root(repo_root)
    bdir = cns_board.board_dir(root)
    now = time.time() if now_ts is None else float(now_ts)
    doc = _load_ambient_unlocked(root, bdir, now)
    _prune_expired_unlocked(doc, now)

    try:
        active_presence = cns_board.list_presence(
            root,
            include_inactive=False,
            exclude_private=exclude_private,
        )
    except Exception:  # noqa: BLE001
        active_presence = []

    active_leases_by_sid = doc.get("leases") if isinstance(doc.get("leases"), dict) else {}

    sessions_out: list[dict[str, Any]] = []
    for _, rec in sorted((doc.get("sessions") or {}).items(), key=lambda kv: _session_sort_key(kv[1])):
        item = copy.deepcopy(rec)
        sid = str(item.get("session_id") or "").strip()
        agent = str(item.get("agent") or "").strip()
        raw_paths = list(item.get("paths") or [])
        filtered = _filter_paths(raw_paths, exclude_private=exclude_private)

        lease_rec = active_leases_by_sid.get(sid)
        lease_raw_paths = (
            cns_board.normalize_owned_paths(list(lease_rec.get("paths") or ()))
            if isinstance(lease_rec, dict)
            else []
        )
        lease_filtered = _filter_paths(lease_raw_paths, exclude_private=exclude_private)
        has_active_lease = bool(lease_raw_paths)

        item["has_private_paths"] = exclude_private and (
            len(filtered) < len(raw_paths) or len(lease_filtered) < len(lease_raw_paths)
        )
        item["paths"] = filtered

        has_active_presence = False
        active_cards: list[str] = []
        seen_cards: set[str] = set()
        for p_rec in active_presence:
            if not isinstance(p_rec, dict):
                continue
            if str(p_rec.get("status") or "").strip().lower() != "active":
                continue
            p_sid = str(p_rec.get("session_id") or "").strip()
            p_agent = str(p_rec.get("agent") or "").strip()
            if (sid and p_sid and p_sid == sid) or (not p_sid and agent and p_agent and p_agent.lower() == agent.lower()):
                has_active_presence = True
                card_tok = str(p_rec.get("card") or "").strip()
                if card_tok and card_tok not in seen_cards:
                    seen_cards.add(card_tok)
                    active_cards.append(card_tok)

        try:
            last_seen_val = float(item.get("last_seen_ts") or now)
        except (TypeError, ValueError):
            last_seen_val = now
        idle_seconds = max(0, int(now - last_seen_val))

        activity = classify_peer_activity(
            item,
            has_active_lease=has_active_lease,
            active_presence_cards=active_cards,
            has_active_presence=has_active_presence,
        )
        item["activity"] = activity
        item["active_cards"] = active_cards
        item["has_active_lease"] = has_active_lease
        item["idle_seconds"] = idle_seconds
        sessions_out.append(item)

    leases_out: list[dict[str, Any]] = []
    for sid, rec in sorted((doc.get("leases") or {}).items()):
        item = copy.deepcopy(rec)
        raw_paths = list(item.get("paths") or [])
        filtered = _filter_paths(raw_paths, exclude_private=exclude_private)
        item["has_private_paths"] = exclude_private and len(filtered) < len(raw_paths)
        item["paths"] = filtered
        leases_out.append(item)

    open_conflicts: list[dict[str, Any]] = []
    escalated_conflicts: list[dict[str, Any]] = []
    resolved_conflicts: list[dict[str, Any]] = []
    all_conflicts: list[dict[str, Any]] = []

    for cid in sorted(doc.get("conflicts") or {}):
        c = copy.deepcopy(doc["conflicts"][cid])
        raw_c_paths = list(c.get("paths") or [])
        filtered_c = _filter_paths(raw_c_paths, exclude_private=exclude_private)
        c["has_private_paths"] = exclude_private and len(filtered_c) < len(raw_c_paths)
        c["paths"] = filtered_c
        if exclude_private and isinstance(c.get("proposals"), list):
            for pr in c["proposals"]:
                if isinstance(pr, dict) and isinstance(pr.get("resolved_paths"), list):
                    pr["resolved_paths"] = _filter_paths(pr["resolved_paths"], exclude_private=True)
        all_conflicts.append(c)
        st = str(c.get("status") or "").strip().lower()
        if st == "escalated":
            escalated_conflicts.append(c)
            open_conflicts.append(c)
        elif st == "negotiating":
            open_conflicts.append(c)
        elif st == "resolved":
            resolved_conflicts.append(c)

    sid_filter = str(session_id or "").strip() or None
    peers_out = [s for s in sessions_out if not sid_filter or s.get("session_id") != sid_filter]
    running_peer_count = sum(1 for p in peers_out if p.get("activity") == "running")
    editing_peer_count = sum(1 for p in peers_out if p.get("activity") == "editing")
    idle_peer_count = sum(1 for p in peers_out if p.get("activity") == "idle")
    status_payload: dict[str, Any] = {
        "repo_root": str(root),
        "sessions": sessions_out,
        "peers": peers_out,
        "running_peer_count": running_peer_count,
        "editing_peer_count": editing_peer_count,
        "idle_peer_count": idle_peer_count,
        "leases": leases_out,
        "conflicts": all_conflicts,
        "open_conflicts": open_conflicts,
        "escalated_conflicts": escalated_conflicts,
        "resolved_conflicts": resolved_conflicts,
        "solo": len(peers_out) == 0 and len(open_conflicts) == 0 and len(resolved_conflicts) == 0,
    }
    status_payload["radar"] = format_ambient_radar(status_payload, session_id=sid_filter, max_chars=MAX_RADAR_CHARS)
    return status_payload


__all__ = [
    "AMBIENT_ACTIONS",
    "AMBIENT_CONFLICT_STATES",
    "AMBIENT_FILENAME",
    "DEFAULT_LEASE_TTL_SECONDS",
    "DEFAULT_SESSION_TTL_SECONDS",
    "MAX_RADAR_CHARS",
    "acquire_ambient_lease",
    "classify_peer_activity",
    "escalate_ambient_conflict",
    "evaluate_ambient_conflict_gate",
    "format_ambient_radar",
    "get_ambient_status",
    "heartbeat_ambient_session",
    "negotiate_ambient_conflict",
    "resolve_ambient_conflict",
]
