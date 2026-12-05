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

import html
import http.server
import inspect
import json
import secrets
import socketserver
import threading
import time
import urllib.parse
import webbrowser
from pathlib import Path
from typing import Any

from _atomic import atomic_write_json, atomic_write_text
import eos_board
import eos_chat_store
import eos_control
import streams

ASSETS_DIR = Path(__file__).resolve().parent / "site_assets"
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
CONTENT_SECURITY_POLICY = (
    "default-src 'self' 'unsafe-inline' data: blob:; "
    "connect-src 'self'; "
    "frame-ancestors 'none'"
)
MAX_POST_BYTES = 256 * 1024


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
) -> str:
    """Render the self-contained EOS Dashboard HTML document."""
    template = (ASSETS_DIR / "index.html").read_text(encoding="utf-8")
    css = (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")
    js = (ASSETS_DIR / "app.js").read_text(encoding="utf-8")
    repo_name = str((snapshot.get("meta") or {}).get("repo_name") or "EOS Dashboard")
    page_title = html.escape(f"{repo_name} — EOS Dashboard", quote=True)

    runtime_cfg = {
        "live_api": live_api_url,
        "writable": bool(writable and live_api_url),
        "csrf_token": csrf_token if live_api_url else None,
        "action_api": "/api/action" if (writable and live_api_url) else None,
        "card_reorder_api": "/api/card/reorder" if (writable and live_api_url) else None,
        "card_quick_add_api": "/api/card/quick-add" if (writable and live_api_url) else None,
        "chat_api": "/api/chat" if live_api_url else None,
        "chat_state_api": "/api/chat/state" if live_api_url else None,
        "chat_search_api": "/api/chat/search" if live_api_url else None,
        "chat_new_phase_api": "/api/chat/new-phase" if live_api_url else None,
        "settings_api": "/api/settings" if live_api_url else None,
        "detect_models_api": "/api/settings/detect-models" if live_api_url else None,
        "transcript_api": "/api/transcript" if live_api_url else None,
        "board_api": "/api/board" if live_api_url else None,
        "board_post_api": "/api/board/post" if (writable and live_api_url) else None,
        "board_search_api": "/api/board/search" if live_api_url else None,
        "board_archive_read_api": "/api/board/archive" if live_api_url else None,
        "board_pause_api": "/api/board/pause" if (writable and live_api_url) else None,
        "board_resume_api": "/api/board/resume" if (writable and live_api_url) else None,
        "board_archive_api": "/api/board/archive" if (writable and live_api_url) else None,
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
    lock = threading.Lock()
    cache: dict[str, Any] = {"ts": 0.0, "snapshot": None}
    try:
        import eos_config as _eos_cfg

        _scfg = _eos_cfg.load_streams_config(
            base_config_path=config_path,
            extra_config_path=extra_streams_path,
            repo_root=Path(repo_root).expanduser().resolve(),
        )
        board_seed_file = (_scfg.get("board") or {}).get("seed_file")
    except Exception:  # noqa: BLE001
        board_seed_file = None

    def _get_snapshot(*, force: bool = False) -> dict[str, Any]:
        now = time.monotonic()
        with lock:
            if not force and cache["snapshot"] is not None and (now - cache["ts"]) < cache_ttl_seconds:
                return cache["snapshot"]
        snap = streams.collect_repo_snapshot(
            repo_root,
            config_path=config_path,
            extra_streams_path=extra_streams_path,
            exclude_private=exclude_private,
            epic_mod=epic_mod,
        )
        with lock:
            cache["ts"] = time.monotonic()
            cache["snapshot"] = snap
        return snap

    def _invalidate_cache() -> None:
        with lock:
            cache["ts"] = 0.0
            cache["snapshot"] = None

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
                mod_count = len(raw_mod)
            elif callable(getattr(eos_board, "list_moderation_queue", None)):
                try:
                    mod_count = len(eos_board.list_moderation_queue(repo_root, status="pending_moderation"))
                except Exception:
                    mod_count = 0
            enriched["moderation_queue_count"] = mod_count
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

        def _send(self, status: int, content_type: str, body: bytes, *, head_only: bool = False) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", CONTENT_SECURITY_POLICY)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            if not head_only:
                self.wfile.write(body)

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

        def _send_json(self, status: int, payload: dict[str, Any], *, head_only: bool = False) -> None:
            self._send(status, "application/json; charset=utf-8", json.dumps(payload, ensure_ascii=False).encode("utf-8"), head_only=head_only)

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
                self._send_json(403, {"error": "invalid_csrf", "message": "Missing or invalid X-EOS-CSRF token."})
                return False
            origin = (self.headers.get("Origin") or "").strip()
            if origin:
                parsed_o = urllib.parse.urlsplit(origin)
                if parsed_o.hostname not in LOOPBACK_HOSTS:
                    self._send_json(403, {"error": "invalid_origin", "message": "Cross-origin requests are refused."})
                    return False
            return True

        def _dispatch(self, *, head_only: bool) -> None:
            if not self._check_host(head_only=head_only):
                return
            parsed = urllib.parse.urlsplit(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            force = qs.get("refresh", ["0"])[0] in ("1", "true", "yes")
            if parsed.path in ("/", "/index.html"):
                snap = _get_snapshot(force=force)
                doc = render_site_html(
                    snap,
                    live_api_url="/api/snapshot.json",
                    writable=writable,
                    csrf_token=csrf_token,
                ).encode("utf-8")
                self._send(200, "text/html; charset=utf-8", doc, head_only=head_only)
                return
            if parsed.path == "/api/snapshot.json":
                snap = _get_snapshot(force=force)
                self._send_json(200, snap, head_only=head_only)
                return
            if parsed.path == "/api/board":
                payload = _collect_enriched_board()
                self._send_json(200, payload, head_only=head_only)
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
            if not self._check_host():
                return
            parsed = urllib.parse.urlsplit(self.path)
            if parsed.path == "/api/chat":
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
                if not self._check_csrf():
                    return
                body = self._read_json_body()
                if body is None:
                    return
                scope = str(body.get("scope") or "global").strip().lower()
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
                post_kwargs: dict[str, Any] = {
                    "from_agent": str(body.get("from_agent") or "owner").strip() or "owner",
                    "to": str(body.get("to") or "@all").strip() or "@all",
                    "message": str(body.get("message") or ""),
                    "kind": str(body.get("kind") or "note"),
                    "reply_to": str(body.get("reply_to") or "").strip() or None,
                    "thread_id": str(body.get("thread_id") or "").strip() or None,
                    "role": str(body.get("role") or "").strip() or None,
                    "tool": "dashboard",
                    "epic": str(body.get("epic") or "").strip() or None,
                    "card": str(body.get("card") or "").strip() or None,
                    "sender_type": str(body.get("sender_type") or "human_owner").strip() or "human_owner",
                }
                if body.get("priority") not in (None, ""):
                    post_kwargs["priority"] = str(body.get("priority")).strip()
                try:
                    post_sig = inspect.signature(eos_board.post_message)
                    post_params = post_sig.parameters
                    has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in post_params.values())
                    if not has_varkw:
                        post_kwargs = {k: v for k, v in post_kwargs.items() if k in post_params}
                    entry = eos_board.post_message(repo_root, **post_kwargs)
                except ValueError as exc:
                    self._send_json(400, {"error": "invalid_board_message", "message": str(exc)})
                    return
                _invalidate_cache()
                self._send_json(
                    200,
                    {"ok": True, "entry": entry, "board": _collect_enriched_board()},
                )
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
                try:
                    res = eos_board.pause_board(
                        repo_root,
                        message=str(body.get("message") or ""),
                        by=str(body.get("by") or "owner").strip() or "owner",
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
                res = eos_board.resume_board(
                    repo_root,
                    message=str(body.get("message") or ""),
                    by=str(body.get("by") or "owner").strip() or "owner",
                )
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
                try:
                    res = _call_with_accepted_kwargs(
                        eos_board.archive_board,
                        {
                            "repo_root": repo_root,
                            "reason": str(body.get("reason") or "Archived from EOS Dashboard"),
                            "archived_by": str(body.get("archived_by") or "owner").strip() or "owner",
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
                snap = _get_snapshot(force=True)
                try:
                    result = eos_control.execute_action(
                        repo_root,
                        snap,
                        str(body.get("action") or ""),
                        body.get("payload") if isinstance(body.get("payload"), dict) else {},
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
    # Expose token on server object for local verification tests
    server.eos_csrf_token = csrf_token  # type: ignore[attr-defined]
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
