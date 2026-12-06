"""EOS Site generator (static HTML build) and strict-loopback live server.

Builds a self-contained, zero-CDN HTML/CSS/JS dashboard from ``streams.collect_repo_snapshot()``
using crash-safe atomic writes, or serves the same dashboard live over ``127.0.0.1``.

By default ``site serve`` is strictly **read-only** (``405`` on mutating routes).
Passing ``--writable`` opts into a CSRF-protected local human control plane (priority
reordering, holds, answering awaiting questions, Owner Inbox directives, follow-on cards,
standing-stream quick-capture, and guardrailed agentic chat) that ALWAYS refuses direct
edits on cards currently claimed by an active agent (HTTP ``409 card_claimed_by_agent``).
"""

from __future__ import annotations

import gzip
import hashlib
import html
import http.server
import inspect
import json
import os
import re
import secrets
import socketserver
import threading
import time
import urllib.parse
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from _atomic import atomic_write_json, atomic_write_text
import eos_board
import eos_chat_store
import eos_config
import eos_control
try:
    import eos_trust
except ImportError:  # pragma: no cover
    eos_trust = None  # type: ignore[assignment]
import streams

class LocalActorError(Exception):
    """Raised when a POST body's actor handle mismatches local_handle in multi_user mode."""


_DOC_FORBIDDEN_DIRS = frozenset({".git", ".eos-local", ".eos-board", ".eos-chat", ".private-provenance"})


def _has_symlink_component(path: Path, *, stop_at: Path) -> bool:
    """Return True if ``path`` or any ancestor below ``stop_at`` is a symlink."""
    cur = path
    while True:
        try:
            if cur.is_symlink():
                return True
        except OSError:
            return True
        if cur == stop_at or cur.parent == cur:
            break
        cur = cur.parent
    return False


def _is_forbidden_doc_path(rel_parts: tuple[str, ...]) -> bool:
    for part in rel_parts:
        low = part.lower()
        if part in _DOC_FORBIDDEN_DIRS:
            return True
        if low == ".env" or low.startswith(".env.") or low == "eos_local_streams.yaml":
            return True
    return False


def _extract_host_port(host_header: str) -> int | None:
    raw = str(host_header or "").strip()
    if not raw:
        return None
    try:
        parsed = urllib.parse.urlsplit(f"http://{raw}")
        return parsed.port
    except ValueError:
        return None

ASSETS_DIR = Path(__file__).resolve().parent / "site_assets"
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
CONTENT_SECURITY_POLICY = (
    "default-src 'self' 'unsafe-inline' data: blob:; "
    "connect-src 'self'; "
    "frame-ancestors 'none'"
)
MAX_POST_BYTES = 256 * 1024
GZIP_MIN_BYTES = 65536


def is_allowed_loopback_host(host_header: str) -> bool:
    """Return True iff an HTTP ``Host`` header names a loopback host (with optional valid port)."""
    raw = str(host_header or "").strip()
    if not raw or any(ch.isspace() for ch in raw) or "@" in raw or "/" in raw:
        return False

    hostname: str
    port_str: str | None = None

    if raw.startswith("["):
        end_bracket = raw.find("]")
        if end_bracket == -1:
            return False
        hostname = raw[1:end_bracket]
        if hostname != "::1":
            return False
        rest = raw[end_bracket + 1 :]
        if rest:
            if not rest.startswith(":"):
                return False
            port_str = rest[1:]
            if not port_str:
                return False
    elif raw.lower() == "::1":
        hostname = "::1"
    else:
        if raw.count(":") > 1:
            return False
        if ":" in raw:
            hostname, port_str = raw.split(":", 1)
            if not port_str:
                return False
        else:
            hostname = raw

    if port_str is not None:
        if not port_str.isdigit():
            return False
        port = int(port_str)
        if port < 1 or port > 65535:
            return False

    return hostname.lower() in LOOPBACK_HOSTS


def _safe_json_for_script(data: Any) -> str:
    """Serialize JSON safely for embedding inside an inline ``<script>`` tag."""
    raw = json.dumps(data, ensure_ascii=False)
    return (
        raw.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def render_site_html(
    snapshot: dict[str, Any],
    *,
    live_api_url: str | None = None,
    writable: bool = False,
    csrf_token: str | None = None,
    server_boot_id: str | None = None,
) -> str:
    """Render the self-contained EOS Dashboard HTML document."""
    template = (ASSETS_DIR / "index.html").read_text(encoding="utf-8")
    css = (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")
    js = (ASSETS_DIR / "app.js").read_text(encoding="utf-8")
    repo_name = str((snapshot.get("meta") or {}).get("repo_name") or "EOS Dashboard")
    page_title = html.escape(f"{repo_name} — EOS Dashboard", quote=True)

    is_live = bool(live_api_url)
    is_write = bool(writable and live_api_url)
    runtime_cfg = {
        "live_api": live_api_url,
        "writable": is_write,
        "csrf_token": csrf_token if is_live else None,
        "server_boot_id": server_boot_id if is_live else None,
        "action_api": "/api/action" if is_write else None,
        "reorder_api": "/api/card/reorder" if is_write else None,
        "card_reorder_api": "/api/card/reorder" if is_write else None,
        "quick_add_api": "/api/card/quick-add" if is_write else None,
        "card_quick_add_api": "/api/card/quick-add" if is_write else None,
        "card_edit_api": "/api/card/edit" if is_write else None,
        "card_comment_api": "/api/card/comment" if is_write else None,
        "card_reclaim_api": "/api/card/reclaim" if is_write else None,
        "doc_api": "/api/doc" if is_live else None,
        "chronology_api": "/api/chronology" if is_live else None,
        "chat_api": "/api/chat" if is_live else None,
        "chat_state_api": "/api/chat/state" if is_live else None,
        "chat_search_api": "/api/chat/search" if is_live else None,
        "chat_new_phase_api": "/api/chat/new-phase" if is_live else None,
        "settings_api": "/api/settings" if is_live else None,
        "detect_models_api": "/api/settings/detect-models" if is_live else None,
        "transcript_api": "/api/transcript" if is_live else None,
        "board_api": "/api/board" if is_live else None,
        "board_post_api": "/api/board/post" if is_write else None,
        "board_ack_api": "/api/board/ack" if is_write else None,
        "board_moderate_api": "/api/board/moderate" if is_write else None,
        "board_identity_api": "/api/board/identity" if is_write else None,
        "board_governance_api": "/api/board/governance" if is_write else None,
        "board_device_api": "/api/board/device" if is_write else None,
        "board_invite_api": "/api/board/invite" if is_write else None,
        "board_kick_api": "/api/board/kick" if is_write else None,
        "board_search_api": "/api/board/search" if is_live else None,
        "board_archive_read_api": "/api/board/archive" if is_live else None,
        "board_pause_api": "/api/board/pause" if is_write else None,
        "board_resume_api": "/api/board/resume" if is_write else None,
        "board_archive_api": "/api/board/archive" if is_write else None,
    }

    rendered = template.replace("__EOS_PAGE_TITLE__", page_title)
    rendered = rendered.replace("__EOS_INLINE_CSS__", css)
    rendered = rendered.replace("__EOS_SNAPSHOT_JSON__", _safe_json_for_script(snapshot))
    rendered = rendered.replace("__EOS_LIVE_API_JSON__", _safe_json_for_script(live_api_url))
    rendered = rendered.replace("__EOS_RUNTIME_JSON__", _safe_json_for_script(runtime_cfg))
    rendered = rendered.replace("__EOS_INLINE_JS__", js)
    return rendered


def build_site(
    repo_root: Path | str,
    output_dir: Path | str,
    *,
    config_path: Path | None = None,
    extra_streams_path: Path | None = None,
    exclude_private: bool = False,
    epic_mod: Any | None = None,
) -> dict[str, Any]:
    """Generate ``index.html`` and ``snapshot.json`` atomically in ``output_dir``."""
    out = Path(output_dir).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)

    snapshot = streams.collect_repo_snapshot(
        repo_root,
        config_path=config_path,
        extra_streams_path=extra_streams_path,
        exclude_private=exclude_private,
        epic_mod=epic_mod,
    )
    html_doc = render_site_html(snapshot, live_api_url=None, writable=False, csrf_token=None)
    index_path = atomic_write_text(out / "index.html", html_doc, encoding="utf-8")
    snapshot_path = atomic_write_json(out / "snapshot.json", snapshot, indent=2, ensure_ascii=False)
    return {
        "index_path": index_path,
        "snapshot_path": snapshot_path,
        "snapshot": snapshot,
    }


class PublicExportHygieneError(ValueError):
    """Raised when a public progress export payload fails secret, PII, or local-path hygiene."""


_PUBLIC_HYGIENE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Email address / PII", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("OpenAI/Anthropic-style key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("GitHub personal access token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("AWS access key ID", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("Private key PEM header", re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----")),
    ("Bearer/JWT token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("Local macOS/Linux user home path", re.compile(r"(?:/Users/[A-Za-z0-9._-]+/|/home/[A-Za-z0-9._-]+/)")),
    ("Local Windows user home path", re.compile(r"[A-Za-z]:\\\\Users\\\\[A-Za-z0-9._-]+\\\\")),
)

_FORBIDDEN_PUBLIC_KEYS: frozenset[str] = frozenset(
    {
        "repo_root",
        "board",
        "owner_inbox",
        "messages",
        "moderation_queue",
        "applications",
        "invites",
        "ops",
        "email",
        "git_emails",
        "contact",
        "phone",
        "ssh_pub_key",
        "token_hash",
    }
)


def _find_forbidden_public_keys(obj: Any, *, prefix: str = "") -> list[str]:
    hits: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            key_s = str(k)
            path_s = f"{prefix}.{key_s}" if prefix else key_s
            if key_s in _FORBIDDEN_PUBLIC_KEYS:
                hits.append(f"Forbidden private/internal field {path_s!r}")
            hits.extend(_find_forbidden_public_keys(v, prefix=path_s))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            hits.extend(_find_forbidden_public_keys(item, prefix=f"{prefix}[{idx}]"))
    return hits


def check_public_secret_hygiene(
    payload: Any,
    *,
    repo_root: Path | str | None = None,
) -> list[str]:
    """Fail-closed scanner checking serialized public export JSON for secrets, PII, local paths, and private keys."""
    violations: list[str] = []
    if not isinstance(payload, str):
        violations.extend(_find_forbidden_public_keys(payload))
        serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    else:
        serialized = payload

    for label, pat in _PUBLIC_HYGIENE_PATTERNS:
        if pat.search(serialized):
            violations.append(f"Public export hygiene violation ({label})")

    if repo_root is not None:
        resolved = str(Path(repo_root).expanduser().resolve())
        if len(resolved) > 3 and resolved in serialized:
            violations.append("Public export hygiene violation (local repo_root path leaked)")
    return violations


def _sanitize_public_actor(raw_actor: Any) -> str:
    s = str(raw_actor or "").strip()
    if not s:
        return ""
    # Never leak email domains or filesystem paths in actor coloring slot
    if "@" in s:
        local_part = s.split("@", 1)[0].strip()
        return local_part if local_part and "/" not in local_part and "\\" not in local_part else ""
    if "/" in s or "\\" in s:
        return ""
    return s


def _extract_public_lean_burndown(modules_snap: dict[str, Any]) -> dict[str, Any]:
    lean_raw = modules_snap.get("lean")
    if not isinstance(lean_raw, dict):
        return {
            "available": False,
            "total_sorrys": 0,
            "proved_count": 0,
            "theorems_total": 0,
            "modules": [],
        }
    summary = lean_raw.get("summary") if isinstance(lean_raw.get("summary"), dict) else {}
    raw_mods = lean_raw.get("modules")
    if not isinstance(raw_mods, list):
        raw_mods = lean_raw.get("sorry_burndown") if isinstance(lean_raw.get("sorry_burndown"), list) else []
    mods_out: list[dict[str, Any]] = []
    for m in raw_mods:
        if not isinstance(m, dict):
            continue
        mods_out.append(
            {
                "name": str(m.get("name") or m.get("module") or m.get("file") or ""),
                "sorry_count": int(m.get("sorry_count") or m.get("sorrys") or 0),
                "proved_count": int(m.get("proved_count") or m.get("proved_decls") or 0),
                "total_decls": int(m.get("total_decls") or 0),
            }
        )
    total_sorrys = int(
        summary.get("sorry_count")
        if "sorry_count" in summary
        else (lean_raw.get("total_sorrys") or lean_raw.get("sorry_count") or 0)
    )
    proved_count = int(
        summary.get("proved_decls")
        if "proved_decls" in summary
        else (lean_raw.get("proved_count") or lean_raw.get("theorems_proved") or 0)
    )
    theorems_total = int(
        summary.get("total_decls")
        if "total_decls" in summary
        else (lean_raw.get("theorems_total") or lean_raw.get("total_theorems") or 0)
    )
    return {
        "available": True,
        "total_sorrys": total_sorrys,
        "proved_count": proved_count,
        "theorems_total": theorems_total,
        "modules": mods_out,
    }


def _extract_public_experiment_leaderboard(
    modules_snap: dict[str, Any],
    *,
    public_uids: set[str] | None = None,
    excluded_epic_ids: set[str] | None = None,
) -> dict[str, Any]:
    exp_raw = modules_snap.get("experiments")
    if not isinstance(exp_raw, dict):
        return {
            "available": False,
            "metric_name": "",
            "metric_direction": "",
            "entries": [],
        }
    raw_entries = exp_raw.get("leaderboard")
    if not isinstance(raw_entries, list):
        raw_entries = exp_raw.get("entries") if isinstance(exp_raw.get("entries"), list) else []
    entries_out: list[dict[str, Any]] = []
    first_metric_name = str(exp_raw.get("metric_name") or "").strip()
    first_metric_dir = str(exp_raw.get("metric_direction") or "").strip()
    for row in raw_entries:
        if not isinstance(row, dict):
            continue
        row_epic = str(row.get("epic") or row.get("epic_id") or "").strip()
        row_cid = str(row.get("card_id") or row.get("id") or "").strip()
        row_uid = str(row.get("uid") or (f"{row_epic}/{row_cid}" if row_epic and row_cid else "")).strip()
        if excluded_epic_ids and row_epic and row_epic in excluded_epic_ids:
            continue
        if public_uids is not None and row_uid and row_uid not in public_uids:
            continue
        m_name = str(row.get("metric_name") or first_metric_name or "").strip()
        m_dir = str(row.get("metric_direction") or first_metric_dir or "").strip()
        if m_name and not first_metric_name:
            first_metric_name = m_name
        if m_dir and not first_metric_dir:
            first_metric_dir = m_dir
        entries_out.append(
            {
                "card_id": row_cid,
                "epic_id": row_epic,
                "title": str(row.get("title") or ""),
                "metric_name": m_name,
                "metric_direction": m_dir,
                "baseline_value": row.get("baseline_value"),
                "candidate_value": row.get("candidate_value"),
                "keep_decision": str(row.get("keep_decision") or ""),
                "wave": row.get("wave"),
            }
        )
    return {
        "available": True,
        "metric_name": first_metric_name,
        "metric_direction": first_metric_dir,
        "entries": entries_out,
    }


def export_public_progress(
    repo_root: Path | str,
    out_dir: Path | str,
    *,
    with_embed: bool = False,
    config_path: Path | None = None,
    extra_streams_path: Path | None = None,
    epic_mod: Any | None = None,
) -> dict[str, Any]:
    """Export an allowlist-only, zero-PII ``public-status.json`` (+ optional embed bundle) atomically."""
    resolved_root = Path(repo_root).expanduser().resolve()
    out = Path(out_dir).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)

    snapshot = streams.collect_repo_snapshot(
        resolved_root,
        config_path=config_path,
        extra_streams_path=extra_streams_path,
        exclude_private=True,
        epic_mod=epic_mod,
        lite=True,
    )

    raw_streams = snapshot.get("streams") if isinstance(snapshot.get("streams"), list) else []
    excluded_stream_ids: set[str] = set()
    for s in raw_streams:
        if not isinstance(s, dict):
            continue
        sid = str(s.get("id") or "").strip()
        cat = str(s.get("category") or "").strip().lower()
        if s.get("private") or cat == "ops" or sid.lower() == "ops":
            if sid:
                excluded_stream_ids.add(sid)

    raw_epics = snapshot.get("epics") if isinstance(snapshot.get("epics"), list) else []
    excluded_epic_ids: set[str] = set()
    public_epics_by_id: dict[str, dict[str, Any]] = {}
    for ep in raw_epics:
        if not isinstance(ep, dict):
            continue
        ep_id = str(ep.get("id") or "").strip()
        sid = str(ep.get("stream_id") or "").strip()
        cat = str(ep.get("category") or "").strip().lower()
        if ep.get("private") or sid in excluded_stream_ids or cat == "ops":
            if ep_id:
                excluded_epic_ids.add(ep_id)
            continue
        if not ep_id:
            continue
        public_epics_by_id[ep_id] = ep

    raw_items = snapshot.get("items") if isinstance(snapshot.get("items"), list) else []
    public_cards: list[dict[str, Any]] = []
    public_uids: set[str] = set()
    epic_stage_counts: dict[str, dict[str, int]] = {eid: {} for eid in public_epics_by_id}
    epic_status_counts: dict[str, dict[str, int]] = {
        eid: {"todo": 0, "in_progress": 0, "blocked": 0, "done": 0, "deferred": 0, "ready": 0, "total": 0}
        for eid in public_epics_by_id
    }

    for item in raw_items:
        if not isinstance(item, dict) or item.get("item_kind") != "card":
            continue
        ep_id = str(item.get("epic_id") or "").strip()
        sid = str(item.get("stream_id") or "").strip()
        cat = str(item.get("category") or "").strip().lower()
        stage = str(item.get("stage") or "").strip()
        if (
            item.get("private")
            or ep_id in excluded_epic_ids
            or sid in excluded_stream_ids
            or cat == "ops"
            or stage.upper() == "CRM"
        ):
            continue
        uid = str(item.get("uid") or "").strip()
        cid = str(item.get("id") or "").strip()
        if not uid or not cid:
            continue
        public_uids.add(uid)
        status_val = str(item.get("status") or "todo").strip().lower()
        eff_val = str(item.get("effective_status") or status_val).strip().lower()
        actor_val = _sanitize_public_actor(item.get("claimed_by") or item.get("agent") or "")
        public_cards.append(
            {
                "uid": uid,
                "id": cid,
                "epic_id": ep_id,
                "title": str(item.get("title") or cid),
                "status": status_val,
                "effective_status": eff_val,
                "stage": stage,
                "priority": int(item.get("priority") or 0),
                "card_kind": str(item.get("card_kind") or "task"),
                "is_bug": bool(item.get("is_bug", False)),
                "actor": actor_val,
                "depends_on": [str(d) for d in (item.get("depends_on") or []) if str(d)],
            }
        )
        if ep_id in epic_stage_counts and stage:
            epic_stage_counts[ep_id][stage] = epic_stage_counts[ep_id].get(stage, 0) + 1
        if ep_id in epic_status_counts:
            ec = epic_status_counts[ep_id]
            ec["total"] += 1
            if status_val in ec:
                ec[status_val] += 1
            if eff_val == "ready":
                ec["ready"] += 1

    # Filter card depends_on strictly to public card UIDs
    for card in public_cards:
        card["depends_on"] = [d for d in card["depends_on"] if d in public_uids]

    public_epics: list[dict[str, Any]] = []
    for ep_id, ep in public_epics_by_id.items():
        ec = epic_status_counts[ep_id]
        ep_total = ec["total"]
        ep_done = ec["done"]
        ep_pct = round((ep_done / ep_total) * 100.0, 1) if ep_total > 0 else 0.0
        ep_status = (
            "blocked" if ec["blocked"] > 0 else
            "in_progress" if ec["in_progress"] > 0 else
            "todo" if ec["todo"] > 0 else
            "done" if ep_done > 0 and ec["deferred"] == 0 else
            "deferred" if ec["deferred"] > 0 else "empty"
        )
        public_epics.append(
            {
                "id": ep_id,
                "title": str(ep.get("title") or ep_id),
                "epic_num": int(ep.get("epic_num") or 0),
                "stream_id": str(ep.get("stream_id") or ""),
                "status": ep_status,
                "counts": ec,
                "stage_counts": epic_stage_counts[ep_id],
                "completion_pct": ep_pct,
            }
        )

    raw_dag = snapshot.get("dag") if isinstance(snapshot.get("dag"), dict) else {}
    raw_nodes = raw_dag.get("nodes") if isinstance(raw_dag.get("nodes"), list) else []
    raw_edges = raw_dag.get("edges") if isinstance(raw_dag.get("edges"), list) else []

    public_nodes: list[dict[str, Any]] = []
    for node in raw_nodes:
        if not isinstance(node, dict):
            continue
        uid = str(node.get("uid") or "").strip()
        if uid not in public_uids:
            continue
        public_nodes.append(
            {
                "uid": uid,
                "id": str(node.get("id") or ""),
                "epic_id": str(node.get("epic_id") or ""),
                "epic_num": int(node.get("epic_num") or 0),
                "epic_title": str(node.get("epic_title") or ""),
                "title": str(node.get("title") or ""),
                "status": str(node.get("status") or "todo"),
                "effective_status": str(node.get("effective_status") or node.get("status") or "todo"),
                "stage": str(node.get("stage") or ""),
                "priority": int(node.get("priority") or 0),
                "is_bug": bool(node.get("is_bug", False)),
                "depth": int(node.get("depth") or 0),
                "in_degree": int(node.get("in_degree") or 0),
                "out_degree": int(node.get("out_degree") or 0),
                "critical_path": bool(node.get("critical_path", False)),
                "actor": _sanitize_public_actor(node.get("claimed_by") or ""),
            }
        )

    public_edges: list[dict[str, Any]] = []
    for edge in raw_edges:
        if not isinstance(edge, dict):
            continue
        src_u = str(edge.get("from") or "").strip()
        dst_u = str(edge.get("to") or "").strip()
        if src_u in public_uids and dst_u in public_uids:
            public_edges.append(
                {
                    "from": src_u,
                    "to": dst_u,
                    "rel": str(edge.get("rel") or "depends_on"),
                    "cross_epic": bool(edge.get("cross_epic", False)),
                }
            )

    total_cards = len(public_cards)
    done_cards = sum(1 for c in public_cards if c["status"] == "done")
    in_progress_cards = sum(1 for c in public_cards if c["status"] == "in_progress")
    blocked_cards = sum(1 for c in public_cards if c["status"] == "blocked")
    todo_cards = sum(1 for c in public_cards if c["status"] == "todo")
    deferred_cards = sum(1 for c in public_cards if c["status"] == "deferred")
    ready_cards = sum(1 for c in public_cards if c["effective_status"] == "ready")
    claimed_cards = sum(1 for c in public_cards if c["effective_status"] == "claimed")
    open_bugs = sum(1 for c in public_cards if c["is_bug"] and c["status"] not in ("done", "moved", "dropped"))

    meta = snapshot.get("meta") if isinstance(snapshot.get("meta"), dict) else {}
    modules_snap = snapshot.get("modules") if isinstance(snapshot.get("modules"), dict) else {}

    public_payload: dict[str, Any] = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "project": {
            "repo_id": str(meta.get("repo_id") or resolved_root.name),
            "title": str(meta.get("repo_name") or meta.get("repo_id") or resolved_root.name),
            "eos_version": str(meta.get("eos_version") or ""),
        },
        "velocity": {
            "total_cards": total_cards,
            "done": done_cards,
            "in_progress": in_progress_cards,
            "ready": ready_cards,
            "blocked": blocked_cards,
            "todo": todo_cards,
            "deferred": deferred_cards,
            "claimed": claimed_cards,
            "open_bugs": open_bugs,
            "completion_pct": round((done_cards / total_cards) * 100.0, 1) if total_cards > 0 else 0.0,
            "epics_total": len(public_epics),
            "epics_done": sum(1 for e in public_epics if e["status"] == "done"),
        },
        "epics": public_epics,
        "cards": public_cards,
        "progress_map": {
            "nodes": public_nodes,
            "edges": public_edges,
        },
        "lean_sorry_burndown": _extract_public_lean_burndown(modules_snap),
        "experiment_leaderboard": _extract_public_experiment_leaderboard(
            modules_snap,
            public_uids=public_uids,
            excluded_epic_ids=excluded_epic_ids,
        ),
    }

    hygiene_violations = check_public_secret_hygiene(public_payload, repo_root=resolved_root)
    if hygiene_violations:
        raise PublicExportHygieneError(
            "Refusing to write public-status.json: " + "; ".join(hygiene_violations)
        )

    status_path = atomic_write_json(out / "public-status.json", public_payload, indent=2, ensure_ascii=False)
    widget_path: Path | None = None
    embed_path: Path | None = None
    if with_embed:
        widget_src = (ASSETS_DIR / "eos-widget.js").read_text(encoding="utf-8")
        embed_src = (ASSETS_DIR / "embed.html").read_text(encoding="utf-8")
        widget_path = atomic_write_text(out / "eos-widget.js", widget_src, encoding="utf-8")
        embed_path = atomic_write_text(out / "embed.html", embed_src, encoding="utf-8")

    return {
        "status_path": status_path,
        "widget_path": widget_path,
        "embed_path": embed_path,
        "payload": public_payload,
    }


class _ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def create_live_server(
    repo_root: Path | str,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    config_path: Path | None = None,
    extra_streams_path: Path | None = None,
    exclude_private: bool = False,
    writable: bool = False,
    cache_ttl_seconds: float = 2.0,
    epic_mod: Any | None = None,
) -> _ThreadedHTTPServer:
    """Create a strictly loopback HTTP server serving the live EOS dashboard."""
    if host not in LOOPBACK_HOSTS:
        raise ValueError(
            f"Refusing to bind unauthenticated EOS site server to non-loopback host {host!r}; "
            f"use 127.0.0.1 or localhost."
        )

    if epic_mod is None:
        import epic as epic_mod

    csrf_token = secrets.token_urlsafe(32)
    server_boot_id = secrets.token_hex(8)
    lock = threading.Lock()
    build_lock = threading.Lock()
    resolved_root = Path(repo_root).expanduser().resolve()
    cache: dict[str, dict[str, Any]] = {
        "lite": {"ts": 0.0, "snapshot": None, "json_bytes": b"", "etag": ""},
        "full": {"ts": 0.0, "snapshot": None, "json_bytes": b"", "etag": ""},
    }
    try:
        import eos_config as _eos_cfg

        _scfg = _eos_cfg.load_streams_config(
            base_config_path=config_path,
            extra_config_path=extra_streams_path,
            repo_root=resolved_root,
        )
        board_seed_file = (_scfg.get("board") or {}).get("seed_file")
    except Exception:  # noqa: BLE001
        board_seed_file = None

    def _get_snapshot_entry(*, force: bool = False, lite: bool = True) -> dict[str, Any]:
        mode_key = "lite" if lite else "full"
        now = time.monotonic()
        with lock:
            entry = cache[mode_key]
            if not force and entry["snapshot"] is not None and (now - entry["ts"]) < cache_ttl_seconds:
                return dict(entry)
        with build_lock:
            now2 = time.monotonic()
            with lock:
                entry = cache[mode_key]
                if not force and entry["snapshot"] is not None and (now2 - entry["ts"]) < cache_ttl_seconds:
                    return dict(entry)
            snap = streams.collect_repo_snapshot(
                repo_root,
                config_path=config_path,
                extra_streams_path=extra_streams_path,
                exclude_private=exclude_private,
                epic_mod=epic_mod,
                lite=lite,
            )
            if isinstance(snap.get("board"), dict):
                snap["board"] = _enrich_board_payload(snap["board"])
            raw_bytes = json.dumps(snap, ensure_ascii=False).encode("utf-8")
            # Derive ETag from stable semantic hashes (snapshot_hash + board_hash + mode)
            # so per-second volatile fields (meta.generated_at, presence age_seconds) do not defeat 304.
            sem_snap_hash = str((snap.get("meta") or {}).get("snapshot_hash") or "")
            sem_board = snap.get("board") or {}
            sem_board_hash = str(sem_board.get("board_hash") or "")
            sem_attn = [
                (str(a.get("id") or ""), bool(a.get("unread")))
                for a in (sem_board.get("human_attention_items") or [])
                if isinstance(a, dict)
            ]
            sem_ident = sem_board.get("local_identity") or {}
            sem_key = json.dumps(
                {
                    "mode": mode_key,
                    "snapshot_hash": sem_snap_hash,
                    "board_hash": sem_board_hash,
                    "human_attention_items": sem_attn,
                    "local_identity": {
                        "uid": sem_ident.get("uid"),
                        "handle": sem_ident.get("handle"),
                        "display_name": sem_ident.get("display_name"),
                        "role": sem_ident.get("role"),
                    },
                    "team_config": sem_board.get("team_config") or {},
                    "reclaim_config": sem_board.get("reclaim_config") or {},
                    "device_profile": sem_board.get("device_profile") or {},
                    "device_profile_overridden": bool(sem_board.get("device_profile_overridden", False)),
                    "trust_summary": sem_board.get("trust_summary") or {},
                    "usage_24h": sem_board.get("usage_24h") or {},
                },
                sort_keys=True,
                ensure_ascii=False,
            ).encode("utf-8")
            etag = f'"{hashlib.sha256(sem_key).hexdigest()[:16]}"'
            built = {
                "ts": time.monotonic(),
                "snapshot": snap,
                "json_bytes": raw_bytes,
                "etag": etag,
            }
            with lock:
                cache[mode_key] = built
            return dict(built)

    def _get_snapshot(*, force: bool = False, lite: bool = True) -> dict[str, Any]:
        return _get_snapshot_entry(force=force, lite=lite)["snapshot"]

    def _invalidate_cache() -> None:
        with lock:
            for mode_key in ("lite", "full"):
                cache[mode_key] = {"ts": 0.0, "snapshot": None, "json_bytes": b"", "etag": ""}

    def _resolve_local_actor(
        body: dict[str, Any] | None = None,
        *,
        keys: tuple[str, ...] = ("by", "by_handle", "from_agent", "author"),
    ) -> tuple[dict[str, Any], str]:
        eff_cfg = eos_config.load_repo_config(repo_root=resolved_root)
        if not eff_cfg:
            try:
                eff_cfg = eos_config.load_config()
            except Exception:
                eff_cfg = {}
        multi_user = eos_config.is_multi_user_mode(eff_cfg)
        ident = eos_config.resolve_local_identity(resolved_root, eff_cfg)
        local_handle = str(ident.get("handle") or "").strip()
        if multi_user:
            if not local_handle:
                raise LocalActorError(
                    "Local identity handle is not configured in multi_user mode; cannot execute control action."
                )
            if isinstance(body, dict):
                for k in keys:
                    val = str(body.get(k) or "").strip()
                    if not val or val.lower() == "owner":
                        continue
                    if val.lower() != local_handle.lower():
                        raise LocalActorError(
                            f"Actor {val!r} does not match local identity {local_handle!r} in multi_user mode."
                        )
            return ident, local_handle
        default_handle = local_handle or "owner"
        if isinstance(body, dict):
            for k in keys:
                val = str(body.get(k) or "").strip()
                if val:
                    return ident, val
        return ident, default_handle

    def _etag_matches(if_none_match: str | None, etag: str) -> bool:
        raw_hdr = str(if_none_match or "").strip()
        if not raw_hdr or not etag:
            return False
        norm_etag = etag.strip()
        if norm_etag.startswith("W/"):
            norm_etag = norm_etag[2:].strip()
        for tok in raw_hdr.split(","):
            cand = tok.strip()
            if cand == "*":
                return True
            if cand.startswith("W/"):
                cand = cand[2:].strip()
            if cand == norm_etag or cand.strip('"') == norm_etag.strip('"'):
                return True
        return False

    def _client_accepts_gzip(accept_encoding: str | None) -> bool:
        raw = str(accept_encoding or "").strip().lower()
        if not raw:
            return False
        for part in raw.split(","):
            tok = part.strip()
            if not tok:
                continue
            enc, _, params = tok.partition(";")
            if enc.strip() == "gzip":
                if "q=0" in params.replace(" ", "") and "q=0." not in params.replace(" ", ""):
                    return False
                if "q=0.0" in params.replace(" ", ""):
                    return False
                return True
        return False

    def _enrich_board_payload(payload: dict[str, Any]) -> dict[str, Any]:
        enriched = dict(payload)
        control = enriched.get("control") if isinstance(enriched.get("control"), dict) else {}
        if "checkins" not in enriched:
            raw_checkins = control.get("checkins")
            if raw_checkins is None and board_seed_file is None:
                try:
                    ctrl_path = eos_board.board_dir(repo_root) / "control.json"
                    if ctrl_path.is_file():
                        ctrl_disk = json.loads(ctrl_path.read_text(encoding="utf-8", errors="replace"))
                        if isinstance(ctrl_disk, dict) and isinstance(ctrl_disk.get("checkins"), dict):
                            raw_checkins = ctrl_disk["checkins"]
                except Exception:
                    raw_checkins = None
            enriched["checkins"] = dict(raw_checkins) if isinstance(raw_checkins, dict) else {}
        if "invites_count" not in enriched:
            inv_count = 0
            raw_inv = enriched.get("invites")
            if isinstance(raw_inv, list):
                inv_count = sum(1 for it in raw_inv if isinstance(it, dict) and str(it.get("status") or "pending") == "pending")
            elif isinstance(raw_inv, dict):
                inv_count = sum(1 for it in raw_inv.values() if isinstance(it, dict) and str(it.get("status") or "pending") == "pending")
            elif callable(getattr(eos_board, "list_invites", None)):
                try:
                    inv_items = eos_board.list_invites(repo_root, status="pending")
                    inv_count = len(inv_items)
                except TypeError:
                    try:
                        inv_items = eos_board.list_invites(repo_root)
                        inv_count = sum(1 for it in inv_items if isinstance(it, dict) and str(it.get("status") or "pending") == "pending")
                    except Exception:
                        inv_count = 0
                except Exception:
                    inv_count = 0
            else:
                try:
                    inv_path = eos_board.board_dir(repo_root) / "invites.json"
                    if inv_path.is_file():
                        inv_raw = json.loads(inv_path.read_text(encoding="utf-8", errors="replace"))
                        raw_list = inv_raw.get("invites") if isinstance(inv_raw, dict) else inv_raw
                        if isinstance(raw_list, dict):
                            inv_count = sum(1 for it in raw_list.values() if isinstance(it, dict) and str(it.get("status") or "pending") == "pending")
                        elif isinstance(raw_list, list):
                            inv_count = sum(1 for it in raw_list if isinstance(it, dict) and str(it.get("status") or "pending") == "pending")
                except Exception:
                    inv_count = 0
            enriched["invites_count"] = inv_count
        if "moderation_queue_count" not in enriched:
            mod_count = 0
            raw_mod = enriched.get("moderation_queue")
            if isinstance(raw_mod, list):
                mod_count = sum(
                    1
                    for it in raw_mod
                    if isinstance(it, dict) and str(it.get("approval_state") or "").strip().lower() == "pending_moderation"
                )
            elif callable(getattr(eos_board, "list_moderation_queue", None)):
                try:
                    mod_count = len(eos_board.list_moderation_queue(repo_root, status="pending_moderation"))
                except Exception:
                    mod_count = 0
            enriched["moderation_queue_count"] = mod_count
        if "usage_24h" not in enriched:
            usage_24h: dict[str, Any] = {
                "claims_24h": 0,
                "tokens_24h": 0,
                "cost_usd_24h": 0.0,
                "events_24h": 0,
            }
            dev_mod = getattr(eos_board, "eos_device", None)
            summarize_fn = (
                getattr(dev_mod, "summarize_rolling_24h_usage", None)
                if dev_mod is not None
                else None
            )
            if callable(summarize_fn):
                try:
                    usage_res = summarize_fn(resolved_root)
                    if isinstance(usage_res, dict):
                        usage_24h = usage_res
                except Exception:
                    pass
            enriched["usage_24h"] = usage_24h
        return enriched

    def _collect_enriched_board() -> dict[str, Any]:
        payload = eos_board.collect_board_snapshot(repo_root, seed_file=board_seed_file)
        return _enrich_board_payload(payload)

    def _invoke_control_endpoint(
        handler: Any,
        fn_name: str,
        candidate_kwargs: dict[str, Any],
        fallback_action: str,
        fallback_payload: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Invoke a standalone ``eos_control`` helper if present, else ``execute_action``, handling errors."""
        fn = getattr(eos_control, fn_name, None)
        try:
            snap = _get_snapshot(force=True)
            if callable(fn):
                sig = inspect.signature(fn)
                params = sig.parameters
                has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
                call_kw = dict(candidate_kwargs)
                if has_varkw or "repo_root" in params:
                    call_kw["repo_root"] = repo_root
                if "epic_mod" in params or has_varkw:
                    call_kw["epic_mod"] = epic_mod
                if "snapshot" in params:
                    call_kw["snapshot"] = snap
                if not has_varkw:
                    call_kw = {k: v for k, v in call_kw.items() if k in params}
                if any(p.kind == inspect.Parameter.POSITIONAL_ONLY for p in params.values()) or (
                    "repo_root" not in params and not has_varkw
                ):
                    result = fn(repo_root, **{k: v for k, v in call_kw.items() if k != "repo_root"})
                else:
                    result = fn(**call_kw)
            else:
                result = eos_control.execute_action(
                    repo_root,
                    snap,
                    fallback_action,
                    fallback_payload,
                    epic_mod=epic_mod,
                )
        except eos_control.ControlError as exc:
            err_body: dict[str, Any] = {"error": exc.code, "message": str(exc), **exc.extra}
            if exc.code == "queue_rev_conflict":
                _invalidate_cache()
                err_body["snapshot"] = _get_snapshot(force=True)
            handler._send_json(exc.status, err_body)
            return None
        except epic_mod.CardClaimedError as exc:
            handler._send_json(
                409,
                {
                    "error": "card_claimed_by_agent",
                    "message": str(exc),
                    "card_id": exc.card_id,
                    "claimed_by": exc.agent,
                },
            )
            return None
        except epic_mod.EosError as exc:
            handler._send_json(400, {"error": "eos_error", "message": str(exc)})
            return None
        _invalidate_cache()
        fresh = _get_snapshot(force=True)
        handler._send_json(200, {"ok": True, "result": result, "snapshot": fresh})
        return result

    def _call_with_accepted_kwargs(fn: Any, candidate_kwargs: dict[str, Any]) -> Any:
        sig = inspect.signature(fn)
        params = sig.parameters
        has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
        if has_varkw:
            return fn(**candidate_kwargs)
        filtered = {k: v for k, v in candidate_kwargs.items() if k in params}
        return fn(**filtered)

    class _Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # pragma: no cover
            return

        def _send(
            self,
            status: int,
            content_type: str,
            body: bytes,
            *,
            head_only: bool = False,
            etag: str | None = None,
        ) -> None:
            payload = body
            compressed = False
            if (
                status not in (204, 304)
                and len(payload) > GZIP_MIN_BYTES
                and _client_accepts_gzip(self.headers.get("Accept-Encoding"))
            ):
                payload = gzip.compress(payload, compresslevel=5)
                compressed = True

            self.send_response(status)
            if content_type:
                self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-EOS-Boot-Id", server_boot_id)
            if etag:
                self.send_header("ETag", etag)
            if compressed:
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Vary", "Accept-Encoding")
            self.send_header("Content-Security-Policy", CONTENT_SECURITY_POLICY)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            if not head_only and status != 304 and payload:
                self.wfile.write(payload)

        def _send_304(self, etag: str) -> None:
            self.send_response(304)
            self.send_header("Content-Length", "0")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-EOS-Boot-Id", server_boot_id)
            if etag:
                self.send_header("ETag", etag)
            self.send_header("Content-Security-Policy", CONTENT_SECURITY_POLICY)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()

        def _check_host(self, *, head_only: bool = False) -> bool:
            host_header = self.headers.get("Host") or ""
            if not is_allowed_loopback_host(host_header):
                self._send_json(
                    403,
                    {
                        "error": "invalid_host",
                        "message": "Non-loopback Host header refused (DNS rebinding defense).",
                    },
                    head_only=head_only,
                )
                return False
            return True

        def _send_json(
            self,
            status: int,
            payload: dict[str, Any],
            *,
            head_only: bool = False,
            etag: str | None = None,
        ) -> None:
            self._send(
                status,
                "application/json; charset=utf-8",
                json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                head_only=head_only,
                etag=etag,
            )

        def _read_json_body(self) -> dict[str, Any] | None:
            try:
                length = int(self.headers.get("Content-Length") or "0")
            except ValueError:
                self._send_json(400, {"error": "invalid_content_length"})
                return None
            if length <= 0 or length > MAX_POST_BYTES:
                self._send_json(400, {"error": "invalid_body_size"})
                return None
            raw = self.rfile.read(length)
            try:
                parsed = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._send_json(400, {"error": "invalid_json"})
                return None
            if not isinstance(parsed, dict):
                self._send_json(400, {"error": "json_object_required"})
                return None
            return parsed

        def _check_csrf(self) -> bool:
            header_tok = (self.headers.get("X-EOS-CSRF") or "").strip()
            if not secrets.compare_digest(header_tok, csrf_token):
                self._send_json(
                    403,
                    {
                        "error": "invalid_csrf",
                        "message": "Missing or invalid X-EOS-CSRF token.",
                        "server_boot_id": server_boot_id,
                    },
                )
                return False
            sec_fetch_site = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
            if sec_fetch_site and sec_fetch_site not in ("same-origin", "none"):
                self._send_json(
                    403,
                    {
                        "error": "invalid_origin",
                        "message": f"Cross-origin Sec-Fetch-Site ({sec_fetch_site!r}) refused.",
                    },
                )
                return False
            origin = (self.headers.get("Origin") or "").strip()
            if origin:
                parsed_o = urllib.parse.urlsplit(origin)
                if parsed_o.scheme not in ("http", "https") or parsed_o.hostname not in LOOPBACK_HOSTS:
                    self._send_json(403, {"error": "invalid_origin", "message": "Cross-origin requests are refused."})
                    return False
                host_port = _extract_host_port(self.headers.get("Host") or "")
                expected_port = host_port if host_port is not None else int(self.server.server_address[1])
                origin_port = parsed_o.port or (443 if parsed_o.scheme == "https" else 80)
                if origin_port != expected_port:
                    self._send_json(
                        403,
                        {
                            "error": "invalid_origin",
                            "message": f"Cross-port loopback Origin (port {origin_port} != {expected_port}) refused.",
                        },
                    )
                    return False
            return True

        def _dispatch(self, *, head_only: bool) -> None:
            if not self._check_host(head_only=head_only):
                return
            parsed = urllib.parse.urlsplit(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            force = qs.get("refresh", ["0"])[0] in ("1", "true", "yes")
            full_mode = qs.get("full", ["0"])[0] in ("1", "true", "yes")
            if parsed.path in ("/", "/index.html"):
                snap = _get_snapshot(force=force, lite=not full_mode)
                doc = render_site_html(
                    snap,
                    live_api_url="/api/snapshot.json",
                    writable=writable,
                    csrf_token=csrf_token,
                    server_boot_id=server_boot_id,
                ).encode("utf-8")
                self._send(200, "text/html; charset=utf-8", doc, head_only=head_only)
                return
            if parsed.path == "/api/snapshot.json":
                snap_entry = _get_snapshot_entry(force=force, lite=not full_mode)
                etag = snap_entry["etag"]
                if _etag_matches(self.headers.get("If-None-Match"), etag):
                    self._send_304(etag)
                    return
                self._send(
                    200,
                    "application/json; charset=utf-8",
                    snap_entry["json_bytes"],
                    head_only=head_only,
                    etag=etag,
                )
                return
            if parsed.path == "/api/board":
                payload = _collect_enriched_board()
                raw_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                sem_attn = [
                    (str(a.get("id") or ""), bool(a.get("unread")))
                    for a in (payload.get("human_attention_items") or [])
                    if isinstance(a, dict)
                ]
                sem_ident = payload.get("local_identity") or {}
                sem_board_key = json.dumps(
                    {
                        "board_hash": str(payload.get("board_hash") or ""),
                        "human_attention_items": sem_attn,
                        "local_identity": {
                            "uid": sem_ident.get("uid"),
                            "handle": sem_ident.get("handle"),
                            "display_name": sem_ident.get("display_name"),
                            "role": sem_ident.get("role"),
                        },
                        "team_config": payload.get("team_config") or {},
                        "reclaim_config": payload.get("reclaim_config") or {},
                        "device_profile": payload.get("device_profile") or {},
                        "device_profile_overridden": bool(payload.get("device_profile_overridden", False)),
                        "trust_summary": payload.get("trust_summary") or {},
                        "usage_24h": payload.get("usage_24h") or {},
                    },
                    sort_keys=True,
                    ensure_ascii=False,
                ).encode("utf-8")
                etag = f'"{hashlib.sha256(sem_board_key).hexdigest()[:16]}"'
                if _etag_matches(self.headers.get("If-None-Match"), etag):
                    self._send_304(etag)
                    return
                self._send(200, "application/json; charset=utf-8", raw_bytes, head_only=head_only, etag=etag)
                return
            if parsed.path == "/api/doc":
                req_uid = (qs.get("uid") or [""])[0].strip()
                req_path = (qs.get("path") or [""])[0].strip()
                if not req_uid and not req_path:
                    self._send_json(400, {"error": "missing_doc_selector", "message": "Provide ?uid=... or ?path=..."}, head_only=head_only)
                    return
                doc_title = ""
                target_path: Path | None = None
                if req_uid:
                    snap = _get_snapshot(force=False, lite=True)
                    for it in snap.get("items") or []:
                        if it.get("uid") == req_uid and it.get("path"):
                            target_path = Path(str(it["path"]))
                            doc_title = str(it.get("title") or req_uid)
                            break
                    if target_path is None:
                        for ep_rec in snap.get("epics") or []:
                            ep_id = str(ep_rec.get("id") or "")
                            cand_docs = ([ep_rec.get("master_doc")] if ep_rec.get("master_doc") else []) + list(ep_rec.get("specs") or [])
                            for sp in cand_docs:
                                if not isinstance(sp, dict) or not sp.get("path"):
                                    continue
                                sp_id = str(sp.get("id") or "")
                                if req_uid in (f"spec/{ep_id}/{sp_id}", f"{ep_id}/{sp_id}", sp_id, sp.get("rel_path")):
                                    target_path = Path(str(sp["path"]))
                                    doc_title = str(sp.get("title") or sp_id)
                                    break
                            if target_path is not None:
                                break
                    if target_path is None:
                        for dec in snap.get("decisions") or []:
                            if dec.get("uid") == req_uid:
                                self._send_json(
                                    200,
                                    {
                                        "ok": True,
                                        "uid": req_uid,
                                        "title": str(dec.get("title") or req_uid),
                                        "rel_path": str(dec.get("rel_path") or ""),
                                        "markdown": str(dec.get("markdown") or ""),
                                        "truncated": False,
                                    },
                                    head_only=head_only,
                                )
                                return
                if target_path is None and req_path:
                    if "\x00" in req_path:
                        self._send_json(400, {"error": "path_escape", "message": "Invalid document path."}, head_only=head_only)
                        return
                    cand = Path(req_path).expanduser()
                    if not cand.is_absolute():
                        cand = resolved_root / cand
                    target_path = cand
                if target_path is None:
                    self._send_json(404, {"error": "doc_not_found", "message": f"Document {req_uid or req_path!r} not found."}, head_only=head_only)
                    return
                try:
                    resolved_doc = target_path.resolve()
                except OSError:
                    self._send_json(400, {"error": "path_escape", "message": "Invalid document path."}, head_only=head_only)
                    return
                if not resolved_doc.is_relative_to(resolved_root) or resolved_doc == resolved_root:
                    self._send_json(
                        400,
                        {"error": "path_escape", "message": "Document path escapes repository root."},
                        head_only=head_only,
                    )
                    return
                if _has_symlink_component(target_path, stop_at=resolved_root):
                    self._send_json(
                        403,
                        {"error": "forbidden_path", "message": "Symlink access is refused."},
                        head_only=head_only,
                    )
                    return
                try:
                    rel_parts = resolved_doc.relative_to(resolved_root).parts
                except ValueError:
                    rel_parts = ()
                if _is_forbidden_doc_path(rel_parts):
                    self._send_json(
                        403,
                        {"error": "forbidden_path", "message": "Access to internal or sensitive path refused."},
                        head_only=head_only,
                    )
                    return
                if exclude_private:
                    try:
                        scfg = eos_config.load_streams_config(
                            base_config_path=config_path,
                            extra_config_path=extra_streams_path,
                            repo_root=resolved_root,
                        )
                        for st_entry in scfg.get("streams") or []:
                            if not isinstance(st_entry, dict) or not st_entry.get("private"):
                                continue
                            raw_sp = str(st_entry.get("path") or "").strip()
                            if not raw_sp:
                                continue
                            priv_p = Path(raw_sp).expanduser()
                            if not priv_p.is_absolute():
                                priv_p = resolved_root / priv_p
                            try:
                                priv_res = priv_p.resolve()
                            except OSError:
                                continue
                            if resolved_doc == priv_res or resolved_doc.is_relative_to(priv_res):
                                self._send_json(
                                    403,
                                    {"error": "forbidden_path", "message": "Access to private stream document refused."},
                                    head_only=head_only,
                                )
                                return
                    except Exception:
                        pass
                if not resolved_doc.is_file():
                    self._send_json(404, {"error": "doc_not_found", "message": "Document file not found."}, head_only=head_only)
                    return
                text, truncated = streams._safe_read_text(resolved_doc)
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "uid": req_uid or "",
                        "title": doc_title or resolved_doc.stem,
                        "path": str(resolved_doc),
                        "rel_path": streams._rel_display(resolved_doc, resolved_root),
                        "markdown": text,
                        "truncated": truncated,
                    },
                    head_only=head_only,
                )
                return
            if parsed.path == "/api/chronology":
                chron = streams.collect_chronology(
                    repo_root,
                    config_path=config_path,
                    extra_streams_path=extra_streams_path,
                    exclude_private=exclude_private,
                    epic_mod=epic_mod,
                    include_board=True,
                )
                events = list(chron.get("events") or [])
                f_epic = (qs.get("epic") or [""])[0].strip()
                f_group = (qs.get("group") or [""])[0].strip().lower()
                f_kind = (qs.get("kind") or [""])[0].strip().lower()
                if f_epic:
                    events = [e for e in events if e.get("epic_id") == f_epic]
                if f_group:
                    events = [e for e in events if str(e.get("group") or "").lower() == f_group]
                if f_kind:
                    events = [e for e in events if str(e.get("kind") or "").lower() == f_kind]
                total_filtered = len(events)
                raw_off = (qs.get("offset") or ["0"])[0]
                raw_lim = (qs.get("limit") or [""])[0].strip()
                try:
                    off = max(0, int(raw_off))
                except ValueError:
                    off = 0
                if raw_lim:
                    try:
                        lim = max(1, min(int(raw_lim), 5000))
                    except ValueError:
                        lim = 150
                    events = events[off : off + lim]
                elif off > 0:
                    events = events[off:]
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "events": events,
                        "total": total_filtered,
                        "static_count": chron.get("static_count", 0),
                        "board_count": chron.get("board_count", 0),
                    },
                    head_only=head_only,
                )
                return
            if parsed.path == "/api/board/search":
                q = (qs.get("q") or [""])[0]
                kind_f = (qs.get("kind") or [""])[0].strip() or None
                inc_arc = (qs.get("include_archive") or ["1"])[0].lower() not in ("0", "false", "no")
                raw_lim = (qs.get("limit") or ["40"])[0]
                try:
                    lim = max(1, min(int(raw_lim), 100))
                except ValueError:
                    lim = 40
                try:
                    hits = eos_board.search_messages(
                        repo_root,
                        q,
                        include_archive=inc_arc,
                        kind=kind_f,
                        limit=lim,
                    )
                except ValueError as exc:
                    self._send_json(400, {"error": "invalid_board_search", "message": str(exc)}, head_only=head_only)
                    return
                self._send_json(200, {"query": q, "include_archive": inc_arc, "count": len(hits), "hits": hits}, head_only=head_only)
                return
            if parsed.path == "/api/board/archive":
                arc_id = (qs.get("id") or [""])[0].strip()
                if not arc_id:
                    self._send_json(200, {"archives": eos_board.list_archives(repo_root)}, head_only=head_only)
                    return
                try:
                    lim = max(1, min(int((qs.get("limit") or ["100"])[0]), 250))
                except ValueError:
                    lim = 100
                try:
                    off = max(0, int((qs.get("offset") or ["0"])[0]))
                except ValueError:
                    off = 0
                try:
                    data = eos_board.read_archive(repo_root, arc_id, limit=lim, offset=off)
                except ValueError as exc:
                    self._send_json(404, {"error": "archive_not_found", "message": str(exc)}, head_only=head_only)
                    return
                self._send_json(200, data, head_only=head_only)
                return
            if parsed.path == "/api/transcript":
                uid = (qs.get("uid") or [""])[0]
                raw_lim = (qs.get("limit") or ["15"])[0]
                try:
                    limit = max(1, min(int(raw_lim), 40))
                except ValueError:
                    limit = 15
                snap = _get_snapshot(force=False)
                try:
                    payload = eos_control.read_session_transcript(snap, uid, limit=limit)
                except eos_control.ControlError as exc:
                    self._send_json(exc.status, {"error": exc.code, "message": str(exc)}, head_only=head_only)
                    return
                self._send_json(200, payload, head_only=head_only)
                return
            if parsed.path == "/api/chat/state":
                phase_id = (qs.get("phase") or [""])[0].strip() or None
                settings = eos_chat_store.load_settings(repo_root)
                archive = eos_chat_store.ChatArchive(repo_root)
                state_payload = archive.get_state(
                    phase_id=phase_id,
                    budget_tokens=settings["context_budget_tokens"],
                    rollover_ratio=settings["auto_rollover_ratio"],
                )
                state_payload["settings"] = {
                    "provider": settings["provider"],
                    "provider_label": settings["provider_label"],
                    "model": settings["model"],
                    "api_key_present": settings["api_key_present"],
                    "requires_key": settings["requires_key"],
                    "api_key_env": settings["api_key_env"],
                }
                self._send_json(200, state_payload, head_only=head_only)
                return
            if parsed.path == "/api/chat/search":
                q = (qs.get("q") or [""])[0]
                archive = eos_chat_store.ChatArchive(repo_root)
                hits = archive.search_history(q, limit=20)
                self._send_json(200, {"query": q, "hits": hits}, head_only=head_only)
                return
            if parsed.path == "/api/settings":
                self._send_json(200, eos_chat_store.load_settings(repo_root), head_only=head_only)
                return
            if parsed.path == "/api/settings/detect-models":
                base_url = (qs.get("base_url") or [""])[0]
                try:
                    res = eos_chat_store.detect_local_models(base_url)
                except ValueError as exc:
                    self._send_json(400, {"ok": False, "error": str(exc), "models": []}, head_only=head_only)
                    return
                self._send_json(200, res, head_only=head_only)
                return
            if parsed.path == "/api/health":
                snap = _get_snapshot(force=False)
                self._send_json(200, {
                    "status": "ok",
                    "read_only": not writable,
                    "writable": writable,
                    "repo_id": (snap.get("meta") or {}).get("repo_id"),
                    "snapshot_hash": (snap.get("meta") or {}).get("snapshot_hash"),
                }, head_only=head_only)
                return
            self._send_json(404, {"error": "not_found"}, head_only=head_only)

        def do_GET(self) -> None:
            self._dispatch(head_only=False)

        def do_HEAD(self) -> None:
            self._dispatch(head_only=True)

        def do_POST(self) -> None:
            try:
                self._handle_post()
            except LocalActorError as exc:
                self._send_json(403, {"error": "forbidden", "reason": "actor_mismatch", "message": str(exc)})

        def _handle_post(self) -> None:
            if not self._check_host():
                return
            parsed = urllib.parse.urlsplit(self.path)
            if parsed.path == "/api/chat":
                if not writable:
                    self._send_json(
                        405,
                        {
                            "error": "read_only_server",
                            "message": "Server is running read-only. Restart with `epic.py site serve --writable` to use chat.",
                        },
                    )
                    return
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                snap = _get_snapshot(force=False)
                try:
                    result = eos_control.handle_chat_message(
                        repo_root,
                        snap,
                        str(body.get("message") or ""),
                        history=body.get("history") if isinstance(body.get("history"), list) else None,
                        writable=writable,
                    )
                except eos_control.ControlError as exc:
                    err_body = {"error": exc.code, "message": str(exc), **exc.extra}
                    if exc.code == "queue_rev_conflict":
                        _invalidate_cache()
                        err_body["snapshot"] = _get_snapshot(force=True)
                    self._send_json(exc.status, err_body)
                    return
                self._send_json(200, result)
                return

            if parsed.path == "/api/chat/new-phase":
                if not writable:
                    self._send_json(
                        405,
                        {
                            "error": "read_only_server",
                            "message": "Server is running read-only. Restart with `epic.py site serve --writable` to start a new chat phase.",
                        },
                    )
                    return
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                reason = str(body.get("reason") or "Started fresh chat phase from EOS Dashboard").strip()[:160]
                settings = eos_chat_store.load_settings(repo_root)
                archive = eos_chat_store.ChatArchive(repo_root)
                res = archive.start_new_phase(reason=reason)
                state_payload = archive.get_state(
                    budget_tokens=settings["context_budget_tokens"],
                    rollover_ratio=settings["auto_rollover_ratio"],
                )
                self._send_json(200, {"ok": True, **res, "state": state_payload})
                return

            if parsed.path == "/api/settings":
                if not writable:
                    self._send_json(
                        405,
                        {
                            "error": "read_only_server",
                            "message": "Server is running read-only. Restart with `epic.py site serve --writable` to update settings.",
                        },
                    )
                    return
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                scope = str(body.get("scope") or "global").strip().lower()
                if scope == "global":
                    eff_cfg = eos_config.load_repo_config(repo_root=resolved_root)
                    team_cfg = eos_config.load_team_config(eff_cfg)
                    local_ident = eos_config.resolve_local_identity(resolved_root, eff_cfg)
                    trust_pol = (
                        eos_trust.load_local_trust_policy(resolved_root)
                        if eos_trust is not None
                        else {}
                    )
                    is_joined = bool(trust_pol.get("joined_multi_user"))
                    is_non_leader_mu = (
                        team_cfg.get("mode") == "multi_user"
                        and str(local_ident.get("role") or "").strip().lower() != "leader"
                    )
                    unverified_trusted_rt = (
                        os.environ.get("EOS_TRUSTED_RUNTIME", "").strip() == "1"
                        and not bool(trust_pol.get("repo_verified_ok"))
                    )
                    if is_joined or is_non_leader_mu or unverified_trusted_rt:
                        self._send_json(
                            403,
                            {
                                "error": "global_settings_blocked",
                                "message": "Global ~/.eos/settings.json writes are blocked from joined or untrusted repository contexts; use scope='repo'.",
                            },
                        )
                        return
                try:
                    updated = eos_chat_store.save_settings(repo_root, body, scope=scope)
                except ValueError as exc:
                    self._send_json(400, {"error": "invalid_settings", "message": str(exc)})
                    return
                self._send_json(200, {"ok": True, "settings": updated})
                return

            if parsed.path == "/api/board/post":
                if not writable:
                    self._send_json(
                        405,
                        {
                            "error": "read_only_server",
                            "message": "Server is running read-only. Restart with `epic.py site serve --writable` to post to the board.",
                        },
                    )
                    return
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                local_ident, actor_handle = _resolve_local_actor(body, keys=("from_agent", "by", "by_handle", "user"))
                eff_post_cfg = eos_config.load_repo_config(config_path, repo_root=resolved_root)
                is_mu_post = eos_config.is_multi_user_mode(eff_post_cfg)
                local_role = str(local_ident.get("role") or ("leader" if not is_mu_post else "unknown")).strip().lower()
                local_uid_str = str(local_ident.get("uid") or "").strip()
                default_sender_type = "human_owner" if local_role == "leader" else "human_collaborator"
                if is_mu_post:
                    req_uid = str(body.get("uid") or "").strip()
                    if req_uid and local_uid_str and req_uid.lower() != local_uid_str.lower():
                        raise LocalActorError(
                            f"UID {req_uid!r} does not match local identity UID {local_uid_str!r} in multi_user mode."
                        )
                    req_sender_type = str(body.get("sender_type") or "").strip()
                    if req_sender_type and local_role != "leader" and req_sender_type == "human_owner":
                        raise LocalActorError(
                            f"Non-leader role {local_role!r} cannot forge sender_type='human_owner' in multi_user mode."
                        )
                    eff_user = actor_handle
                    eff_uid = local_uid_str or None
                    eff_sender_type = req_sender_type or default_sender_type
                else:
                    eff_user = str(body.get("user") or local_ident.get("handle") or actor_handle).strip() or actor_handle
                    eff_uid = str(body.get("uid") or local_uid_str).strip() or None
                    eff_sender_type = str(body.get("sender_type") or default_sender_type).strip() or default_sender_type
                post_kwargs: dict[str, Any] = {
                    "from_agent": actor_handle,
                    "user": eff_user,
                    "uid": eff_uid,
                    "to": str(body.get("to") or "@all").strip() or "@all",
                    "message": str(body.get("message") or ""),
                    "kind": str(body.get("kind") or "note"),
                    "reply_to": str(body.get("reply_to") or "").strip() or None,
                    "thread_id": str(body.get("thread_id") or "").strip() or None,
                    "role": str(body.get("role") or "").strip() or None,
                    "tool": "dashboard",
                    "epic": str(body.get("epic") or "").strip() or None,
                    "card": str(body.get("card") or "").strip() or None,
                    "sender_type": eff_sender_type,
                }
                if body.get("priority") not in (None, ""):
                    post_kwargs["priority"] = str(body.get("priority")).strip()
                if "needs_human" in body:
                    post_kwargs["needs_human"] = bool(body.get("needs_human"))
                try:
                    post_sig = inspect.signature(eos_board.post_message)
                    post_params = post_sig.parameters
                    has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in post_params.values())
                    if not has_varkw:
                        post_kwargs = {k: v for k, v in post_kwargs.items() if k in post_params}
                    entry = eos_board.post_message(repo_root, **post_kwargs)
                except (ValueError, eos_board.BoardPolicyError) as exc:
                    status_code = 403 if isinstance(exc, eos_board.BoardPolicyError) else 400
                    err_code = "forbidden" if status_code == 403 else "invalid_board_message"
                    self._send_json(status_code, {"error": err_code, "message": str(exc)})
                    return
                _invalidate_cache()
                self._send_json(
                    200,
                    {"ok": True, "entry": entry, "board": _collect_enriched_board()},
                )
                return

            if parsed.path == "/api/board/ack":
                if not writable:
                    self._send_json(405, {"error": "read_only_server", "message": "Restart with `--writable` to acknowledge board messages."})
                    return
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                local_ident, actor_handle = _resolve_local_actor(body, keys=("handle", "by", "by_handle"))
                eff_ack_cfg = eos_config.load_repo_config(config_path, repo_root=resolved_root)
                local_ack_uid = str(local_ident.get("uid") or "").strip()
                req_ack_uid = str(body.get("uid") or "").strip()
                if eos_config.is_multi_user_mode(eff_ack_cfg):
                    if req_ack_uid and local_ack_uid and req_ack_uid.lower() != local_ack_uid.lower():
                        raise LocalActorError(
                            f"UID {req_ack_uid!r} does not match local identity UID {local_ack_uid!r} in multi_user mode."
                        )
                    ack_uid = local_ack_uid
                else:
                    ack_uid = req_ack_uid or local_ack_uid
                up_to_id = str(body.get("up_to_id") or "").strip() or None
                try:
                    ack_res = eos_board.ack_human_attention(
                        repo_root,
                        actor_handle,
                        uid=ack_uid,
                        up_to_id=up_to_id,
                    )
                except ValueError as exc:
                    self._send_json(400, {"error": "invalid_ack", "message": str(exc)})
                    return
                _invalidate_cache()
                self._send_json(200, {"ok": True, "ack": ack_res, "board": _collect_enriched_board()})
                return

            if parsed.path == "/api/board/moderate":
                if not writable:
                    self._send_json(405, {"error": "read_only_server", "message": "Restart with `--writable` to moderate messages."})
                    return
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                _, actor_handle = _resolve_local_actor(body, keys=("by", "by_handle"))
                mod_action = str(body.get("action") or "").strip().lower()
                item_id = str(body.get("item_id") or body.get("id") or "").strip()
                try:
                    if mod_action == "approve":
                        item_res = eos_board.approve_moderation_item(repo_root, item_id, by_handle=actor_handle)
                    elif mod_action == "edit_approve":
                        edited_msg = str(body.get("message") or body.get("edited_message") or "").strip()
                        item_res = eos_board.approve_moderation_item(
                            repo_root,
                            item_id,
                            by_handle=actor_handle,
                            edited_message=edited_msg,
                        )
                    elif mod_action == "reject":
                        reason = str(body.get("reason") or "").strip()
                        item_res = eos_board.reject_moderation_item(
                            repo_root,
                            item_id,
                            by_handle=actor_handle,
                            reason=reason,
                        )
                    else:
                        self._send_json(400, {"error": "invalid_moderation_action", "message": f"Unsupported moderation action {mod_action!r}"})
                        return
                except eos_board.BoardPolicyError as exc:
                    self._send_json(403, {"error": "forbidden", "message": str(exc)})
                    return
                except ValueError as exc:
                    self._send_json(400, {"error": "invalid_moderation", "message": str(exc)})
                    return
                _invalidate_cache()
                self._send_json(200, {"ok": True, "item": item_res, "board": _collect_enriched_board()})
                return

            if parsed.path == "/api/board/identity":
                if not writable:
                    self._send_json(405, {"error": "read_only_server", "message": "Restart with `--writable` to update identity."})
                    return
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                new_handle_raw = str(body.get("handle") or body.get("new_handle") or "").strip()
                try:
                    valid_new = eos_config.validate_handle(new_handle_raw)
                except ValueError as exc:
                    self._send_json(400, {"error": "invalid_handle", "message": str(exc)})
                    return

                repo_cfg = eos_config.load_repo_config(config_path, repo_root=resolved_root)
                team_cfg = eos_config.load_team_config(repo_cfg)
                local_ident = eos_config.resolve_local_identity(resolved_root, repo_cfg)
                is_mu_ident = team_cfg.get("mode") == "multi_user"
                local_uid_id = str(local_ident.get("uid") or "").strip()
                local_role_id = str(local_ident.get("role") or "member").strip().lower()
                raw_req_uid = str(body.get("uid") or "").strip()
                if is_mu_ident and raw_req_uid and local_uid_id and raw_req_uid.lower() != local_uid_id.lower():
                    raise LocalActorError(
                        f"Cannot modify another user's identity UID {raw_req_uid!r} (local UID is {local_uid_id!r}) in multi_user mode."
                    )
                req_uid = local_uid_id if (is_mu_ident and local_uid_id) else (raw_req_uid or local_uid_id)
                cur_handle = str(local_ident.get("handle") or "").strip()
                display_name = str(body.get("display_name") or local_ident.get("display_name") or valid_new).strip() or valid_new
                role_val = str(body.get("role") or local_ident.get("role") or "member").strip().lower()
                if role_val not in eos_config.VALID_TEAM_ROLES:
                    role_val = "member"
                if is_mu_ident and role_val == "leader" and local_role_id != "leader":
                    raise LocalActorError(
                        f"Non-leader identity {cur_handle or local_uid_id!r} cannot self-register as role='leader' in multi_user mode."
                    )

                reg = eos_board.load_user_registry(resolved_root)
                users_map = reg.get("users") if isinstance(reg.get("users"), dict) else {}
                existing_rec = None
                if req_uid and req_uid in users_map:
                    existing_rec = users_map[req_uid]
                elif cur_handle:
                    existing_rec = eos_board._find_registry_user(reg, uid=req_uid, handle=cur_handle)
                existing_uid = str((existing_rec or {}).get("uid") or "").strip()
                existing_handle = str((existing_rec or {}).get("handle") or cur_handle).strip()
                is_live_rename = bool(existing_uid) or bool(
                    team_cfg.get("members") and eos_config.find_team_member(team_cfg, uid=req_uid, handle=cur_handle)
                )

                if team_cfg.get("require_signed_board") and is_live_rename and valid_new.lower() != existing_handle.lower():
                    try:
                        signers_path = eos_board._resolve_allowed_signers_path(resolved_root, team_cfg)
                    except eos_board.BoardPolicyError as exc:
                        self._send_json(403, {"error": "signed_board_rename_blocked", "message": str(exc)})
                        return
                    principals: set[str] = set()
                    if signers_path is not None and signers_path.is_file():
                        for line in signers_path.read_text(encoding="utf-8", errors="replace").splitlines():
                            stripped = line.strip()
                            if stripped and not stripped.startswith("#"):
                                first_col = stripped.split(None, 1)[0]
                                for principal in first_col.split(","):
                                    clean_p = principal.strip().lower()
                                    if clean_p:
                                        principals.add(clean_p)
                    if valid_new.lower() not in principals:
                        self._send_json(
                            403,
                            {
                                "error": "signed_board_rename_blocked",
                                "message": (
                                    f"Live handle rename to {valid_new!r} is refused while require_signed_board is enabled "
                                    "unless the new handle is mapped in allowed_signers."
                                ),
                            },
                        )
                        return

                try:
                    if existing_uid:
                        user_rec = eos_board.rename_user_handle(
                            resolved_root,
                            existing_uid,
                            valid_new,
                            display_name=display_name or None,
                        )
                    else:
                        user_rec = eos_board.register_user_handle(
                            resolved_root,
                            valid_new,
                            uid=req_uid or valid_new,
                            display_name=display_name,
                            role=role_val,
                        )
                except eos_board.HandleConflictError as exc:
                    self._send_json(409, {"error": "handle_conflict", "message": str(exc)})
                    return
                except ValueError as exc:
                    self._send_json(400, {"error": "invalid_handle", "message": str(exc)})
                    return

                # Persist local identity file atomically (0600) so subsequent requests resolve the updated handle
                local_id_path = resolved_root / ".eos-local" / "identity.json"
                existing_local: dict[str, Any] = {}
                if local_id_path.is_file():
                    try:
                        loaded_id = json.loads(local_id_path.read_text(encoding="utf-8", errors="replace"))
                        if isinstance(loaded_id, dict):
                            existing_local = loaded_id
                    except Exception:  # noqa: BLE001
                        existing_local = {}
                updated_local = {
                    **existing_local,
                    "uid": str(user_rec.get("uid") or req_uid or valid_new),
                    "handle": valid_new,
                    "display_name": display_name or str(user_rec.get("display_name") or valid_new),
                    "role": str(user_rec.get("role") or role_val),
                }
                atomic_write_json(local_id_path, updated_local, indent=2, ensure_ascii=False, mode=0o600)

                _invalidate_cache()
                eff_ident = eos_board._resolve_effective_local_identity(
                    resolved_root,
                    eos_board.board_dir(resolved_root),
                    repo_cfg,
                )
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "user": user_rec,
                        "local_identity": eff_ident,
                        "board": _collect_enriched_board(),
                    },
                )
                return

            if parsed.path == "/api/board/governance":
                if not writable:
                    self._send_json(405, {"error": "read_only_server", "message": "Restart with `--writable` to update team governance."})
                    return
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                _, actor_handle = _resolve_local_actor(body, keys=("by", "by_handle"))
                try:
                    gov_res = eos_board.update_team_governance(
                        repo_root,
                        messaging_policy=body.get("messaging_policy"),
                        transfer_leader_to=body.get("transfer_leader_to"),
                        reclaim_policy=body.get("reclaim_policy"),
                        by_handle=actor_handle,
                    )
                except eos_board.BoardPolicyError as exc:
                    self._send_json(403, {"error": "forbidden", "message": str(exc)})
                    return
                except ValueError as exc:
                    self._send_json(400, {"error": "invalid_governance", "message": str(exc)})
                    return
                _invalidate_cache()
                self._send_json(200, {"ok": True, **gov_res, "board": _collect_enriched_board()})
                return

            if parsed.path == "/api/board/device":
                if not writable:
                    self._send_json(405, {"error": "read_only_server", "message": "Restart with `--writable` to configure local device capacity."})
                    return
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                if getattr(eos_board, "eos_device", None) is None:
                    self._send_json(503, {"error": "device_module_unavailable", "message": "Device capacity module is unavailable."})
                    return
                try:
                    saved_overrides = eos_board.eos_device.save_local_device_overrides(
                        resolved_root,
                        body,
                        reset=bool(body.get("reset")),
                    )
                except ValueError as exc:
                    self._send_json(400, {"error": "invalid_device_capacity", "message": str(exc)})
                    return
                with eos_board._BOARD_FILE_CACHE_LOCK:
                    eos_board._DEVICE_PROFILE_CACHE.clear()
                _invalidate_cache()
                enriched_board = _collect_enriched_board()
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "overrides": saved_overrides,
                        "device_profile": enriched_board.get("device_profile") or {},
                        "device_profile_detected": enriched_board.get("device_profile_detected") or {},
                        "device_profile_overridden": bool(enriched_board.get("device_profile_overridden", False)),
                        "usage_24h": enriched_board.get("usage_24h") or {},
                        "board": enriched_board,
                    },
                )
                return

            if parsed.path == "/api/board/invite":
                if not writable:
                    self._send_json(405, {"error": "read_only_server", "message": "Restart with `--writable` to manage invites."})
                    return
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                _, actor_handle = _resolve_local_actor(body, keys=("by", "by_handle"))
                inv_action = str(body.get("action") or "create").strip().lower()
                try:
                    if inv_action == "accept_join" or (body.get("invite_id") and not body.get("github_username")):
                        inv_id = str(body.get("invite_id") or "").strip()
                        inv_res = eos_board.accept_invite_join(repo_root, inv_id, by_handle=actor_handle)
                    else:
                        gh_user = str(body.get("github_username") or "").strip()
                        inv_role = str(body.get("role") or "member").strip().lower()
                        inv_handle = str(body.get("handle") or "").strip() or None
                        ttl_raw = body.get("ttl_seconds", 600)
                        inv_res = eos_board.create_invite(
                            repo_root,
                            github_username=gh_user,
                            role=inv_role,
                            handle=inv_handle,
                            ttl_seconds=int(ttl_raw),
                            by_handle=actor_handle,
                        )
                except eos_board.BoardPolicyError as exc:
                    self._send_json(403, {"error": "forbidden", "message": str(exc)})
                    return
                except (ValueError, eos_board.InviteError) as exc:
                    self._send_json(400, {"error": "invalid_invite", "message": str(exc)})
                    return
                _invalidate_cache()
                self._send_json(200, {"ok": True, "invite": inv_res, "board": _collect_enriched_board()})
                return

            if parsed.path == "/api/board/kick":
                if not writable:
                    self._send_json(405, {"error": "read_only_server", "message": "Restart with `--writable` to revoke members."})
                    return
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                _, actor_handle = _resolve_local_actor(body, keys=("by", "by_handle"))
                target_handle = str(body.get("handle") or body.get("target_handle") or "").strip()
                reason = str(body.get("reason") or f"Revoked by {actor_handle}").strip()
                if not target_handle:
                    self._send_json(400, {"error": "missing_handle", "message": "handle is required"})
                    return

                kick_tokens = {target_handle.lstrip("@").lower()}
                reg = eos_board.load_user_registry(resolved_root)
                reg_rec = eos_board._find_registry_user(reg, handle=target_handle) or eos_board._find_registry_user(reg, uid=target_handle)
                if reg_rec:
                    for val in (reg_rec.get("uid"), reg_rec.get("handle"), *(reg_rec.get("aliases") or []), *(reg_rec.get("previous_handles") or [])):
                        s = str(val or "").strip().lower()
                        if s:
                            kick_tokens.add(s)
                team_cfg = eos_config.load_team_config(eos_config.load_repo_config(config_path, repo_root=resolved_root))
                t_rec = eos_config.find_team_member(team_cfg, handle=target_handle) or eos_config.find_team_member(team_cfg, uid=target_handle)
                if t_rec:
                    for val in (t_rec.get("uid"), t_rec.get("handle"), *(t_rec.get("aliases") or [])):
                        s = str(val or "").strip().lower()
                        if s:
                            kick_tokens.add(s)

                pres_cards: dict[tuple[str, str], str] = {}
                for prow in eos_board.list_presence(resolved_root, include_inactive=True):
                    pu = str(prow.get("user") or "").strip().lower()
                    puid = str(prow.get("uid") or "").strip().lower()
                    pa = str(prow.get("agent") or "").strip().lower()
                    if (pu in kick_tokens or puid in kick_tokens or pa in kick_tokens) and prow.get("card"):
                        pres_cards[(str(prow.get("epic") or ""), str(prow.get("card") or ""))] = str(prow.get("agent") or "")

                try:
                    kick_res = eos_board.revoke_member(
                        repo_root,
                        target_handle,
                        by_handle=actor_handle,
                        reason=reason,
                    )
                except eos_board.BoardPolicyError as exc:
                    self._send_json(403, {"error": "forbidden", "message": str(exc)})
                    return
                except ValueError as exc:
                    self._send_json(400, {"error": "invalid_kick", "message": str(exc)})
                    return

                for rk in (kick_res.get("handle"), kick_res.get("uid")):
                    if str(rk or "").strip():
                        kick_tokens.add(str(rk).strip().lower())

                iter_epics_fn = getattr(epic_mod, "_iter_repo_epics_for_board", None)
                if callable(iter_epics_fn):
                    ep_objs = list(iter_epics_fn(resolved_root))
                else:
                    snap_cur = _get_snapshot(force=True, lite=True)
                    ep_objs = [epic_mod.load_epic(Path(e["path"])) for e in (snap_cur.get("epics") or []) if e.get("path")]

                reclaimed_cards: list[dict[str, Any]] = []
                for ep_obj in ep_objs:
                    ep_cards, _ = epic_mod.load_cards(ep_obj)
                    for cid, card in sorted(ep_cards.items()):
                        if card.error or not epic_mod.is_card_claimed(card):
                            continue
                        holder = (epic_mod.claimed_by(card) or "").strip()
                        h_low = holder.lower()
                        matched = (
                            (ep_obj.name, cid) in pres_cards
                            or ("", cid) in pres_cards
                            or h_low in kick_tokens
                            or any(
                                h_low.startswith(f"{tok}/") or h_low.startswith(f"{tok}-") or h_low.startswith(f"{tok}@")
                                for tok in kick_tokens
                            )
                        )
                        if not matched:
                            continue
                        rec_res = epic_mod.reclaim_card(
                            ep_obj,
                            cid,
                            by_handle=actor_handle,
                            reason=f"Member {kick_res.get('handle') or target_handle} revoked/kicked: {reason}",
                            force=True,
                            to_status="todo",
                            repo_root=resolved_root,
                        )
                        reclaimed_cards.append({
                            "epic": ep_obj.name,
                            "card_id": cid,
                            "previous_holder": holder,
                            "new_status": rec_res.get("new_status"),
                            "claim_epoch": rec_res.get("claim_epoch"),
                            "priority": rec_res.get("priority"),
                            "boosted": rec_res.get("boosted"),
                        })

                kick_res["reclaimed_cards"] = reclaimed_cards
                _invalidate_cache()
                fresh = _get_snapshot(force=True, lite=True)
                self._send_json(200, {"ok": True, **kick_res, "board": fresh.get("board"), "snapshot": fresh})
                return

            if parsed.path == "/api/board/pause":
                if not writable:
                    self._send_json(405, {"error": "read_only_server", "message": "Restart with `--writable` to pause swarms."})
                    return
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                _, actor_handle = _resolve_local_actor(body, keys=("by", "by_handle"))
                try:
                    res = eos_board.pause_board(
                        repo_root,
                        message=str(body.get("message") or ""),
                        by=actor_handle,
                    )
                except ValueError as exc:
                    self._send_json(400, {"error": "invalid_pause", "message": str(exc)})
                    return
                _invalidate_cache()
                self._send_json(
                    200,
                    {"ok": True, **res, "board": _collect_enriched_board()},
                )
                return

            if parsed.path == "/api/board/resume":
                if not writable:
                    self._send_json(405, {"error": "read_only_server", "message": "Restart with `--writable` to resume swarms."})
                    return
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                _, actor_handle = _resolve_local_actor(body, keys=("by", "by_handle"))
                try:
                    res = eos_board.resume_board(
                        repo_root,
                        message=str(body.get("message") or ""),
                        by=actor_handle,
                    )
                except eos_board.BoardPolicyError as exc:
                    self._send_json(403, {"error": "forbidden", "message": str(exc)})
                    return
                _invalidate_cache()
                self._send_json(
                    200,
                    {"ok": True, **res, "board": _collect_enriched_board()},
                )
                return

            if parsed.path == "/api/board/archive":
                if not writable:
                    self._send_json(405, {"error": "read_only_server", "message": "Restart with `--writable` to archive the board."})
                    return
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                if not body.get("confirm"):
                    self._send_json(400, {"error": "confirmation_required", "message": "Archiving requires explicit confirmation (`confirm: true`)."})
                    return
                _, actor_handle = _resolve_local_actor(body, keys=("archived_by", "by", "by_handle"))
                try:
                    res = _call_with_accepted_kwargs(
                        eos_board.archive_board,
                        {
                            "repo_root": repo_root,
                            "reason": str(body.get("reason") or "Archived from EOS Dashboard"),
                            "archived_by": actor_handle,
                            "epic": str(body.get("epic") or "").strip() or None,
                            "clear_released_presence": bool(body.get("clear_released_presence", True)),
                            "force": bool(body.get("force", False)),
                        },
                    )
                except eos_board.BoardPolicyError as exc:
                    self._send_json(409, {"error": "archive_blocked", "message": str(exc)})
                    return
                except ValueError as exc:
                    self._send_json(400, {"error": "invalid_archive", "message": str(exc)})
                    return
                _invalidate_cache()
                self._send_json(
                    200,
                    {"ok": True, **res, "board": _collect_enriched_board()},
                )
                return

            if parsed.path == "/api/card/reclaim":
                if not writable:
                    self._send_json(405, {"error": "read_only_server", "message": "Restart with `--writable` to reclaim cards."})
                    return
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                _, actor_handle = _resolve_local_actor(body, keys=("by", "by_handle"))
                epic_id = str(body.get("epic_id") or "").strip()
                card_id = str(body.get("card_id") or "").strip()
                reason = str(body.get("reason") or "Reclaimed from EOS Dashboard").strip()
                force_flag = bool(body.get("force", False))
                to_status = str(body.get("to_status") or "").strip() or None
                snap = _get_snapshot(force=True, lite=True)
                try:
                    ep = eos_control._resolve_epic(repo_root, epic_id, epic_mod, snapshot=snap)
                    rec_res = epic_mod.reclaim_card(
                        ep,
                        card_id,
                        by_handle=actor_handle,
                        reason=reason,
                        force=force_flag,
                        to_status=to_status,
                        repo_root=resolved_root,
                    )
                except eos_control.ControlError as exc:
                    self._send_json(exc.status, {"error": exc.code, "message": str(exc), **exc.extra})
                    return
                except epic_mod.EosError as exc:
                    msg = str(exc)
                    low = msg.lower()
                    if "only the team leader" in low:
                        self._send_json(403, {"error": "forbidden", "message": msg})
                    elif "appears healthy" in low:
                        self._send_json(409, {"error": "card_healthy", "message": msg})
                    else:
                        self._send_json(400, {"error": "eos_error", "message": msg})
                    return
                _invalidate_cache()
                fresh = _get_snapshot(force=True, lite=True)
                self._send_json(200, {"ok": True, "result": rec_res, "snapshot": fresh})
                return

            if parsed.path == "/api/card/edit":
                if not writable:
                    self._send_json(405, {"error": "read_only_server", "message": "Restart with `--writable` to edit cards."})
                    return
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                _, actor_handle = _resolve_local_actor(body, keys=("by", "by_handle"))
                edit_kwargs: dict[str, Any] = {
                    "epic_id": str(body.get("epic_id") or "").strip(),
                    "card_id": str(body.get("card_id") or "").strip(),
                    "by_handle": actor_handle,
                }
                for key in ("title", "scope", "priority", "stage", "tags", "depends_on", "owns_paths", "hold", "hold_reason"):
                    if key in body:
                        edit_kwargs[key] = body[key]
                _invoke_control_endpoint(
                    self,
                    "edit_card",
                    edit_kwargs,
                    "edit_card",
                    body,
                )
                return

            if parsed.path == "/api/card/comment":
                if not writable:
                    self._send_json(405, {"error": "read_only_server", "message": "Restart with `--writable` to comment on cards."})
                    return
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                _, actor_handle = _resolve_local_actor(body, keys=("author", "by", "by_handle"))
                _invoke_control_endpoint(
                    self,
                    "add_card_comment",
                    {
                        "epic_id": str(body.get("epic_id") or "").strip(),
                        "card_id": str(body.get("card_id") or "").strip(),
                        "author": actor_handle,
                        "message": str(body.get("message") or ""),
                    },
                    "add_card_comment",
                    body,
                )
                return

            if parsed.path == "/api/card/reorder":
                if not writable:
                    self._send_json(
                        405,
                        {
                            "error": "read_only_server",
                            "message": "Server is running read-only. Restart with `epic.py site serve --writable` to reorder cards.",
                        },
                    )
                    return
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                epic_id = str(body.get("epic_id") or "").strip()
                ordered_card_ids = body.get("ordered_card_ids")
                dragged_card_id = str(body.get("dragged_card_id") or "").strip() or None
                expected_queue_rev = str(body.get("expected_queue_rev") or "").strip() or None
                _invoke_control_endpoint(
                    self,
                    "reorder_cards",
                    {
                        "epic_id": epic_id,
                        "ordered_card_ids": ordered_card_ids,
                        "dragged_card_id": dragged_card_id,
                        "expected_queue_rev": expected_queue_rev,
                    },
                    "reorder_cards",
                    body,
                )
                return

            if parsed.path == "/api/card/quick-add":
                if not writable:
                    self._send_json(
                        405,
                        {
                            "error": "read_only_server",
                            "message": "Server is running read-only. Restart with `epic.py site serve --writable` to add cards.",
                        },
                    )
                    return
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                payload = dict(body)
                _, qc_actor = _resolve_local_actor(payload, keys=("by", "by_handle", "created_by", "author"))
                if eos_config.is_multi_user_mode(eos_config.load_repo_config(config_path, repo_root=resolved_root)):
                    payload["by"] = qc_actor
                    payload["created_by"] = qc_actor
                if "priority" in body:
                    payload["priority"] = body.get("priority")
                if "insert_position" in body:
                    payload["insert_position"] = body.get("insert_position")
                qc_fn = getattr(eos_control, "quick_capture_card", None)
                qc_kwargs: dict[str, Any]
                if callable(qc_fn) and "payload" in inspect.signature(qc_fn).parameters:
                    qc_kwargs = {"payload": payload}
                else:
                    qc_kwargs = dict(payload)
                _invoke_control_endpoint(
                    self,
                    "quick_capture_card",
                    qc_kwargs,
                    "quick_capture_card",
                    payload,
                )
                return

            if parsed.path == "/api/action":
                if not writable:
                    self._send_json(
                        405,
                        {
                            "error": "read_only_server",
                            "message": "Server is running read-only. Restart with `epic.py site serve --writable` to apply changes.",
                        },
                    )
                    return
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                action_payload = dict(body.get("payload")) if isinstance(body.get("payload"), dict) else {}
                _, act_actor = _resolve_local_actor(action_payload, keys=("by", "by_handle", "from_agent", "author", "created_by"))
                if eos_config.is_multi_user_mode(eos_config.load_repo_config(config_path, repo_root=resolved_root)):
                    if "by" in action_payload or "by_handle" in action_payload:
                        action_payload["by"] = act_actor
                    if "by_handle" in action_payload:
                        action_payload["by_handle"] = act_actor
                    if "from_agent" in action_payload:
                        action_payload["from_agent"] = act_actor
                    if "author" in action_payload:
                        action_payload["author"] = act_actor
                snap = _get_snapshot(force=True)
                try:
                    result = eos_control.execute_action(
                        repo_root,
                        snap,
                        str(body.get("action") or ""),
                        action_payload,
                        epic_mod=epic_mod,
                    )
                except eos_control.ControlError as exc:
                    err_body = {"error": exc.code, "message": str(exc), **exc.extra}
                    if exc.code == "queue_rev_conflict":
                        _invalidate_cache()
                        err_body["snapshot"] = _get_snapshot(force=True)
                    self._send_json(exc.status, err_body)
                    return
                _invalidate_cache()
                fresh = _get_snapshot(force=True)
                self._send_json(200, {"ok": True, "result": result, "snapshot": fresh})
                return

            self._send_json(405, {"error": "read_only_server" if not writable else "method_not_allowed"})

        def do_PUT(self) -> None:
            if not self._check_host():
                return
            self._send_json(405, {"error": "method_not_allowed"})

        def do_DELETE(self) -> None:
            if not self._check_host():
                return
            self._send_json(405, {"error": "method_not_allowed"})

    server = _ThreadedHTTPServer((host, port), _Handler)
    # Expose token & boot_id on server object for local verification tests
    server.eos_csrf_token = csrf_token  # type: ignore[attr-defined]
    server.eos_boot_id = server_boot_id  # type: ignore[attr-defined]
    return server


def serve_site(
    repo_root: Path | str,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    config_path: Path | None = None,
    extra_streams_path: Path | None = None,
    exclude_private: bool = False,
    writable: bool = False,
    open_browser: bool = True,
    epic_mod: Any | None = None,
) -> None:
    """Start the localhost EOS site server until interrupted."""
    server = create_live_server(
        repo_root,
        host=host,
        port=port,
        config_path=config_path,
        extra_streams_path=extra_streams_path,
        exclude_private=exclude_private,
        writable=writable,
        epic_mod=epic_mod,
    )
    actual_host, actual_port = server.server_address[:2]
    url = f"http://{actual_host}:{actual_port}/"
    mode_lbl = "WRITABLE control plane (claimed cards locked)" if writable else "read-only"
    print(f"EOS Dashboard ({mode_lbl}) serving {Path(repo_root).resolve()} at {url}")
    print("Press Ctrl+C to stop.")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping EOS Dashboard server.")
    finally:
        server.server_close()
