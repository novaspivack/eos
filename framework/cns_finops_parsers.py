"""Strictly opt-in, read-only, bounded local CLI session parsers & FinOps helpers.

EOS v1.6.0 scopes local session-log & telemetry ingestion strictly to:
- Claude Code JSONL (``claude`` under ``~/.claude/projects``)
- OpenAI Codex JSONL (``codex`` under ``~/.codex/sessions``)
- Antigravity ``2.39.0+`` Dual Opt-In OTLP (JSONL + ``127.0.0.1``/``::1`` loopback receiver; both OFF by default)
- OpenCode isolated read-only SQLite helper (``ingest_opencode_sqlite``; keeping ``.sqlite``/``.db`` blocked in ``BINARY_LOG_SUFFIXES``)
- Explicit ``eos usage record`` helpers (``record_explicit_usage``, including Devin ``--acus``)

Pure Python 3.10+ stdlib + sibling EOS modules (``_atomic``, ``cns_board``,
``cns_device``, ``cns_finops``, ``cns_privacy``, ``cns_site``). Zero third-party
runtime dependencies, zero ``shell=True``, and zero nested ``epic_lock`` +
``board_lock``.
"""

from __future__ import annotations

import collections
import gzip
import hashlib
import http.server
import inspect
import json
import math
import os
import re
import secrets
import socket
import socketserver
import sqlite3
import stat
import threading
import time
import urllib.parse
import zlib
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Sequence

try:
    import fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback
    fcntl = None  # type: ignore[assignment]

try:
    from _atomic import atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_text

try:
    import cns_board
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_board

try:
    import cns_device
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_device

try:
    import cns_finops
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_finops

try:
    import cns_privacy
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_privacy

try:
    import cns_site
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_site


SUPPORTED_INGEST_TOOLS: tuple[str, ...] = ("claude", "codex", "antigravity", "opencode")
DEFERRED_INGEST_TOOLS: tuple[str, ...] = ()
EXPLICIT_ONLY_TOOLS: tuple[str, ...] = ("devin",)

discover_active_session_id = cns_finops.discover_active_session_id

DEFAULT_MAX_FILE_BYTES: int = 16 * 1024 * 1024
DEFAULT_MAX_LINES_PER_FILE: int = 50_000
DEFAULT_MAX_FILES_PER_TOOL: int = 2000
DEFAULT_MAX_CURSOR_HASHES: int = 512
DEFAULT_MAX_PARSE_WARNINGS_PER_FILE: int = 25
DEFAULT_MAX_INGEST_WARNINGS: int = 100
MAX_JSONL_LINE_BYTES: int = 256 * 1024

OTLP_MAX_PAYLOAD_BYTES: int = 512 * 1024
OTLP_MAX_SPANS_PER_REQUEST: int = 500
OTLP_RATE_LIMIT_PER_SEC: int = 60
OTLP_ALLOWED_PATHS: frozenset[str] = frozenset({"/v1/traces", "/v1/metrics"})

OTLP_RECEIVER_GATE_DECISIONS: tuple[str, ...] = (
    "allow_ingest_metrics",
    "deny_non_loopback_bind",
    "deny_invalid_bearer_token",
    "deny_unsupported_media_type",
    "deny_payload_too_large",
    "deny_span_limit_exceeded",
    "deny_rate_limited",
)

ALLOWLISTED_OTLP_FIELDS: tuple[str, ...] = (
    "schema_version",
    "input_tokens",
    "output_tokens",
    "cache_read_tokens",
    "cache_write_tokens",
    "duration_ms",
    "model",
    "tool_name",
    "acus",
    "timestamp_utc",
    "session_id",
)

OPENCODE_DB_SUFFIXES: frozenset[str] = frozenset({".sqlite", ".sqlite3", ".db"})

ALLOWED_LOG_SUFFIXES: frozenset[str] = frozenset({".jsonl", ".ndjson"})
BINARY_LOG_SUFFIXES: frozenset[str] = frozenset({
    ".pb",
    ".sqlite",
    ".sqlite3",
    ".db",
    ".wal",
    ".shm",
    ".bin",
    ".parquet",
    ".pickle",
})

_CLAUDE_NON_USAGE_TYPES: frozenset[str] = frozenset({
    "user",
    "system",
    "summary",
    "progress",
    "file-history-snapshot",
    "queue-operation",
})

_CODEX_META_TYPES: frozenset[str] = frozenset({
    "session_meta",
    "turn_context",
    "response_item",
    "compacted",
})

_CODEX_NON_USAGE_EVENT_MSG_TYPES: frozenset[str] = frozenset({
    "user_message",
    "agent_message",
    "agent_reasoning",
    "turn_aborted",
    "thread_rolled_back",
})


def evaluate_otlp_receiver_gate(
    bind_is_loopback: bool,
    bearer_token_valid: bool,
    content_type_json: bool,
    payload_within_limit: bool,
    spans_within_limit: bool,
    rate_ok: bool,
) -> str:
    """Pure 64-state fail-closed security gate for the OTLP loopback receiver."""
    if not bind_is_loopback:
        return "deny_non_loopback_bind"
    if not bearer_token_valid:
        return "deny_invalid_bearer_token"
    if not content_type_json:
        return "deny_unsupported_media_type"
    if not payload_within_limit:
        return "deny_payload_too_large"
    if not spans_within_limit:
        return "deny_span_limit_exceeded"
    if not rate_ok:
        return "deny_rate_limited"
    return "allow_ingest_metrics"


def _resolve_local_dir(repo_root: Path | str) -> Path:
    root = Path(repo_root).expanduser().resolve()
    mg = root / ".cns-local"
    eos = root / ".eos-local"
    if not (mg.exists() or mg.is_symlink()) and (eos.exists() or eos.is_symlink()):
        return eos
    return mg


def ingest_state_path(repo_root: Path | str) -> Path:
    """Return the gitignored cursor state path (``.cns-local/ingest_state.json`` or ``.eos-local/...``)."""
    return _resolve_local_dir(repo_root) / "ingest_state.json"


def otlp_ingest_path(repo_root: Path | str) -> Path:
    """Return the gitignored OTLP metric-only JSONL sink (``.cns-local/otlp_ingest.jsonl`` or ``.eos-local/...``)."""
    return _resolve_local_dir(repo_root) / "otlp_ingest.jsonl"


def otlp_token_path(repo_root: Path | str) -> Path:
    """Return the gitignored per-boot OTLP receiver bearer token path (``.cns-local/otlp_receiver.token`` or ``.eos-local/...``)."""
    return _resolve_local_dir(repo_root) / "otlp_receiver.token"


def default_search_roots() -> dict[str, list[Path]]:
    """Return default local session directories for every locally-ingestable tool."""
    home = Path.home()
    return {
        "claude": [home / ".claude" / "projects"],
        "codex": [home / ".codex" / "sessions"],
        "antigravity": [home / ".gemini" / "antigravity" / "brain"],
        "opencode": [
            home / ".local" / "share" / "opencode",
            home / "Library" / "Application Support" / "opencode",
        ],
    }


def _make_warning(
    *,
    tool: str,
    code: str,
    message: str,
    path: str = "",
    line: int | None = None,
) -> dict[str, Any]:
    return {
        "tool": str(tool or ""),
        "code": str(code or "parse_warning"),
        "message": str(message or ""),
        "path": str(path or ""),
        "line": line,
    }


def _write_json_0600(path: Path, payload: dict[str, Any]) -> Path:
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    write_kwargs: dict[str, Any] = {}
    if "mode" in inspect.signature(atomic_write_text).parameters:
        write_kwargs["mode"] = 0o600
    atomic_write_text(path, text, **write_kwargs)
    if "mode" not in write_kwargs:
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    return path


def _ensure_eos_local_safe(repo_root: Path | str) -> Path:
    root = Path(repo_root).expanduser().resolve()
    for cand_name in (".cns-local", ".eos-local"):
        cand = root / cand_name
        if cand.is_symlink():
            raise ValueError(f"Refusing symlinked {cand_name} directory: {cand}")
    local_dir = _resolve_local_dir(root)
    local_dir.mkdir(parents=True, exist_ok=True)
    if not _is_within_real_root(local_dir, Path(os.path.realpath(str(root)))):
        raise ValueError(f"{local_dir.name} resolves outside repo_root: {local_dir}")
    return local_dir


@contextmanager
def ingest_state_lock(repo_root: Path | str) -> Iterator[None]:
    """Serialize read-modify-write updates on ``.eos-local/ingest_state.json`` (never nested with epic/board locks)."""
    local_dir = _ensure_eos_local_safe(repo_root)
    lock_path = local_dir / "ingest_state.lock"
    if fcntl is None:
        yield
        return
    with lock_path.open("a+b") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


_ingest_state_lock = ingest_state_lock


@contextmanager
def otlp_lock(repo_root: Path | str) -> Iterator[None]:
    """Serialize appends to ``.eos-local/otlp_ingest.jsonl`` via ``.eos-local/otlp.lock``."""
    local_dir = _ensure_eos_local_safe(repo_root)
    lock_path = local_dir / "otlp.lock"
    if fcntl is None:
        yield
        return
    with lock_path.open("a+b") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def _write_secret_0600_nofollow(path: Path, content: str) -> Path:
    if path.is_symlink():
        raise ValueError(f"Refusing symlinked secret file: {path}")
    flags = os.O_CREAT | os.O_WRONLY | os.O_TRUNC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(str(path), flags, 0o600)
    try:
        try:
            os.fchmod(fd, 0o600)
        except OSError:
            pass
        os.write(fd, content.encode("utf-8"))
    finally:
        os.close(fd)
    return path


def _append_jsonl_0600_nofollow(path: Path, lines: Sequence[str]) -> Path:
    if not lines:
        return path
    if path.is_symlink():
        raise ValueError(f"Refusing symlinked OTLP ingest file: {path}")
    flags = os.O_CREAT | os.O_WRONLY | os.O_APPEND
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(str(path), flags, 0o600)
    try:
        try:
            os.fchmod(fd, 0o600)
        except OSError:
            pass
        payload = "".join(f"{ln.rstrip(chr(10))}\n" for ln in lines).encode("utf-8")
        os.write(fd, payload)
    finally:
        os.close(fd)
    return path


def load_ingest_state(repo_root: Path | str) -> dict[str, Any]:
    """Load ``.eos-local/ingest_state.json`` (returns empty state if absent)."""
    path = ingest_state_path(repo_root)
    if not path.is_file():
        return {"version": 1, "updated_at": "", "files": {}}
    raw = path.read_text(encoding="utf-8")
    if not raw.strip():
        return {"version": 1, "updated_at": "", "files": {}}
    try:
        loaded = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(loaded, dict):
        raise ValueError(f"Ingest state {path} must be a JSON object, got {type(loaded).__name__}")
    raw_files = loaded.get("files") if isinstance(loaded.get("files"), dict) else {}
    files: dict[str, dict[str, Any]] = {}
    for fp, rec in raw_files.items():
        if isinstance(rec, dict):
            files[str(fp)] = dict(rec)
    return {
        "version": int(loaded.get("version") or 1),
        "updated_at": str(loaded.get("updated_at") or ""),
        "files": files,
    }


def _save_ingest_state(repo_root: Path | str, state: dict[str, Any]) -> Path:
    payload = {
        "version": int(state.get("version") or 1),
        "updated_at": cns_finops._utc_iso(),
        "files": dict(state.get("files") or {}),
    }
    return _write_json_0600(ingest_state_path(repo_root), payload)


def _is_within_real_root(candidate: Path, real_root: Path) -> bool:
    """Return True iff ``os.path.realpath(candidate)`` is inside ``real_root``."""
    try:
        real_cand = Path(os.path.realpath(str(candidate)))
    except OSError:
        return False
    return real_cand == real_root or real_cand.is_relative_to(real_root)


def _validate_contained_path(
    candidate: Path,
    allowed_root: Path,
) -> tuple[bool, Path | None, str]:
    """Verify ``candidate`` and every parent up to ``allowed_root`` resolve inside ``allowed_root``."""
    try:
        real_root = Path(os.path.realpath(str(allowed_root)))
    except OSError as exc:
        return False, None, f"Failed to resolve allowed root {allowed_root}: {exc}"

    if not _is_within_real_root(candidate, real_root):
        return False, None, "symlink or path escapes allowed session root"

    # Walk parents between candidate and allowed_root to ensure no symlink hop escapes real_root.
    cur = candidate
    for _ in range(64):
        if not _is_within_real_root(cur, real_root):
            return False, None, "parent directory symlink escapes allowed session root"
        if cur == allowed_root or Path(os.path.realpath(str(cur))) == real_root:
            break
        parent = cur.parent
        if parent == cur:
            break
        cur = parent

    real_cand = Path(os.path.realpath(str(candidate)))
    if not real_cand.is_file():
        return False, None, "target is not a regular file"
    return True, real_cand, ""


def _discover_tool_files(
    tool: str,
    roots: Sequence[Path],
    *,
    max_files: int = DEFAULT_MAX_FILES_PER_TOOL,
    max_depth: int = 6,
) -> tuple[list[tuple[Path, Path]], list[dict[str, Any]]]:
    """Safely discover bounded ``.jsonl``/``.ndjson`` session files inside ``roots``."""
    found: list[tuple[Path, Path]] = []
    seen_real: set[Path] = set()
    warnings: list[dict[str, Any]] = []

    for raw_root in roots:
        root = Path(raw_root).expanduser()
        try:
            st_root = os.stat(str(root))
            if not stat.S_ISDIR(st_root.st_mode):
                continue
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError as exc:
            warnings.append(
                _make_warning(
                    tool=tool,
                    code="unreadable_root",
                    message=f"Cannot access {tool} root {root.name}: {exc.strerror or exc}",
                    path=str(root),
                )
            )
            continue
        real_root = Path(os.path.realpath(str(root)))

        def _on_walk_error(exc: OSError, *, _tool: str = tool, _root: Path = root) -> None:
            bad_path = str(getattr(exc, "filename", None) or _root)
            warnings.append(
                _make_warning(
                    tool=_tool,
                    code="unreadable_root",
                    message=f"Cannot traverse {_tool} directory {Path(bad_path).name}: {exc.strerror or exc}",
                    path=bad_path,
                )
            )

        for dirpath_str, dirnames, filenames in os.walk(str(root), topdown=True, followlinks=False, onerror=_on_walk_error):
            dirpath = Path(dirpath_str)
            try:
                rel_parts = dirpath.relative_to(root).parts
            except ValueError:
                dirnames[:] = []
                continue
            if len(rel_parts) > max_depth:
                dirnames[:] = []
                continue

            if not _is_within_real_root(dirpath, real_root):
                warnings.append(
                    _make_warning(
                        tool=tool,
                        code="symlink_rejected",
                        message=f"Rejected directory escaping allowed {tool} root: {dirpath.name}",
                        path=str(dirpath),
                    )
                )
                dirnames[:] = []
                continue

            kept_dirs: list[str] = []
            for dname in sorted(dirnames):
                sub = dirpath / dname
                if sub.is_symlink():
                    if not _is_within_real_root(sub, real_root):
                        warnings.append(
                            _make_warning(
                                tool=tool,
                                code="symlink_rejected",
                                message=f"Rejected directory symlink escaping allowed {tool} root: {dname}",
                                path=str(sub),
                            )
                        )
                    continue
                kept_dirs.append(dname)
            dirnames[:] = kept_dirs

            for fname in sorted(filenames):
                cand = dirpath / fname
                suffix = cand.suffix.lower()
                if cand.is_symlink():
                    if not _is_within_real_root(cand, real_root):
                        warnings.append(
                            _make_warning(
                                tool=tool,
                                code="symlink_rejected",
                                message=f"Rejected file symlink escaping allowed {tool} root: {fname}",
                                path=str(cand),
                            )
                        )
                        continue
                if suffix in BINARY_LOG_SUFFIXES:
                    continue
                if suffix not in ALLOWED_LOG_SUFFIXES:
                    continue
                ok, real_cand, reason = _validate_contained_path(cand, root)
                if not ok or real_cand is None:
                    warnings.append(
                        _make_warning(
                            tool=tool,
                            code="symlink_rejected",
                            message=f"Rejected {tool} file ({reason}): {fname}",
                            path=str(cand),
                        )
                    )
                    continue
                if real_cand in seen_real:
                    continue
                seen_real.add(real_cand)
                found.append((real_cand, root))
                if len(found) >= max_files:
                    warnings.append(
                        _make_warning(
                            tool=tool,
                            code="max_files_reached",
                            message=f"Stopped {tool} file discovery at max_files={max_files}",
                            path=str(root),
                        )
                    )
                    return found, warnings

    return found, warnings


def _nonneg_strict_int(val: Any) -> int | None:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, int) and val >= 0:
        return int(val)
    return None


def _line_fingerprint(tool: str, real_path: str, byte_offset: int, raw_line: bytes) -> str:
    line_digest = hashlib.sha256(raw_line).hexdigest()
    material = f"{tool}\n{real_path}\n{byte_offset}\n{line_digest}".encode("utf-8")
    return f"sha256:{hashlib.sha256(material).hexdigest()}"


def _parse_timestamp_fields(raw_ts: Any) -> tuple[str, float | None]:
    if isinstance(raw_ts, (int, float)) and not isinstance(raw_ts, bool) and math.isfinite(float(raw_ts)):
        ep = float(raw_ts)
        if ep > 1e12:  # epoch milliseconds
            ep /= 1000.0
        return cns_finops._utc_iso(ep), ep
    if isinstance(raw_ts, str) and raw_ts.strip():
        ep = cns_finops._parse_iso_epoch(raw_ts.strip())
        if ep is not None:
            return cns_finops._utc_iso(ep), ep
        return raw_ts.strip(), None
    return "", None


def _iter_bounded_jsonl_lines(
    path: Path,
    *,
    tool: str,
    offset: int = 0,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    max_lines_per_file: int = DEFAULT_MAX_LINES_PER_FILE,
    allowed_root: Path | None = None,
) -> dict[str, Any]:
    """Read bounded UTF-8 JSONL lines from ``offset`` without fabricating partial trailing writes."""
    warnings: list[dict[str, Any]] = []
    if path.suffix.lower() in BINARY_LOG_SUFFIXES:
        warnings.append(
            _make_warning(
                tool=tool,
                code="binary_file_skipped",
                message=f"Skipped binary file {path.name}",
                path=str(path),
            )
        )
        return {
            "path": str(path),
            "records": [],
            "new_offset": max(0, int(offset)),
            "inode": 0,
            "mtime_ns": 0,
            "size": 0,
            "lines_read": 0,
            "warnings": warnings,
        }

    if allowed_root is not None:
        ok, real_path, reason = _validate_contained_path(path, Path(allowed_root))
        if not ok or real_path is None:
            warnings.append(
                _make_warning(
                    tool=tool,
                    code="symlink_rejected",
                    message=f"Rejected {tool} transcript ({reason}): {path.name}",
                    path=str(path),
                )
            )
            return {
                "path": str(path),
                "records": [],
                "new_offset": max(0, int(offset)),
                "inode": 0,
                "mtime_ns": 0,
                "size": 0,
                "lines_read": 0,
                "warnings": warnings,
            }
    else:
        real_path = Path(os.path.realpath(str(path)))
        if not real_path.is_file():
            return {
                "path": str(real_path),
                "records": [],
                "new_offset": max(0, int(offset)),
                "inode": 0,
                "mtime_ns": 0,
                "size": 0,
                "lines_read": 0,
                "warnings": warnings,
            }

    eff_offset = max(0, int(offset))
    eff_max_bytes = max(1, int(max_file_bytes))
    eff_max_lines = max(1, int(max_lines_per_file))

    with real_path.open("rb") as fh:
        st = os.fstat(fh.fileno())
        file_size = int(st.st_size)
        inode = int(st.st_ino)
        mtime_ns = int(st.st_mtime_ns)
        if eff_offset >= file_size:
            return {
                "path": str(real_path),
                "records": [],
                "new_offset": file_size,
                "inode": inode,
                "mtime_ns": mtime_ns,
                "size": file_size,
                "lines_read": 0,
                "warnings": warnings,
            }
        fh.seek(eff_offset)
        chunk = fh.read(eff_max_bytes)

    if b"\x00" in chunk:
        warnings.append(
            _make_warning(
                tool=tool,
                code="binary_content_skipped",
                message=f"Skipped file containing binary NUL bytes: {real_path.name}",
                path=str(real_path),
            )
        )
        return {
            "path": str(real_path),
            "records": [],
            "new_offset": eff_offset,
            "inode": inode,
            "mtime_ns": mtime_ns,
            "size": file_size,
            "lines_read": 0,
            "warnings": warnings,
        }

    truncated_by_byte_cap = (eff_offset + len(chunk)) < file_size
    raw_lines = chunk.splitlines(keepends=True)
    records: list[dict[str, Any]] = []
    cur_offset = eff_offset
    lines_read = 0

    for idx, raw_line in enumerate(raw_lines):
        if lines_read >= eff_max_lines:
            warnings.append(
                _make_warning(
                    tool=tool,
                    code="max_lines_reached",
                    message=f"Stopped reading {real_path.name} at max_lines_per_file={eff_max_lines}",
                    path=str(real_path),
                    line=lines_read + 1,
                )
            )
            break

        is_last = idx == (len(raw_lines) - 1)
        ends_nl = raw_line.endswith(b"\n")
        line_no = lines_read + 1

        if is_last and not ends_nl and truncated_by_byte_cap:
            if len(raw_lines) == 1:
                warnings.append(
                    _make_warning(
                        tool=tool,
                        code="max_file_bytes_reached",
                        message=f"Single line in {real_path.name} exceeded max_file_bytes={eff_max_bytes}; stopped",
                        path=str(real_path),
                        line=line_no,
                    )
                )
            else:
                warnings.append(
                    _make_warning(
                        tool=tool,
                        code="max_file_bytes_reached",
                        message=f"Stopped reading {real_path.name} at max_file_bytes={eff_max_bytes}",
                        path=str(real_path),
                        line=line_no,
                    )
                )
            break

        if not raw_line.strip():
            cur_offset += len(raw_line)
            lines_read += 1
            continue

        try:
            text = raw_line.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            if is_last and not ends_nl:
                # Active partial UTF-8 write at EOF: preserve offset before this line.
                break
            warnings.append(
                _make_warning(
                    tool=tool,
                    code="invalid_utf8",
                    message=f"Skipped invalid UTF-8 line {line_no} in {real_path.name}",
                    path=str(real_path),
                    line=line_no,
                )
            )
            cur_offset += len(raw_line)
            lines_read += 1
            continue

        try:
            obj = json.loads(text)
        except json.JSONDecodeError:
            if is_last and not ends_nl:
                # Partial trailing line on active write: ignore cleanly and hold cursor before it.
                break
            warnings.append(
                _make_warning(
                    tool=tool,
                    code="invalid_json",
                    message=f"Skipped malformed JSON on line {line_no} of {real_path.name}",
                    path=str(real_path),
                    line=line_no,
                )
            )
            cur_offset += len(raw_line)
            lines_read += 1
            continue

        if not isinstance(obj, dict):
            warnings.append(
                _make_warning(
                    tool=tool,
                    code="non_object_json",
                    message=f"Skipped non-object JSON entry on line {line_no} of {real_path.name}",
                    path=str(real_path),
                    line=line_no,
                )
            )
            cur_offset += len(raw_line)
            lines_read += 1
            continue

        records.append({
            "obj": obj,
            "byte_offset": cur_offset,
            "line_number": line_no,
            "raw_line": raw_line.rstrip(b"\r\n"),
        })
        cur_offset += len(raw_line)
        lines_read += 1

    if truncated_by_byte_cap and len(raw_lines) > 1 and not any(w["code"] == "max_file_bytes_reached" for w in warnings):
        warnings.append(
            _make_warning(
                tool=tool,
                code="max_file_bytes_reached",
                message=f"Stopped reading {real_path.name} at max_file_bytes={eff_max_bytes}",
                path=str(real_path),
                line=lines_read,
            )
        )

    return {
        "path": str(real_path),
        "records": records,
        "new_offset": cur_offset,
        "inode": inode,
        "mtime_ns": mtime_ns,
        "size": file_size,
        "lines_read": lines_read,
        "warnings": warnings,
    }


def _extract_claude_usage(obj: dict[str, Any]) -> tuple[dict[str, Any] | None, str, str, str]:
    """Return ``(usage_dict, model, session_id, raw_timestamp)`` for a Claude JSONL entry."""
    msg = obj.get("message") if isinstance(obj.get("message"), dict) else {}
    res = obj.get("result") if isinstance(obj.get("result"), dict) else {}

    usage: dict[str, Any] | None = None
    if isinstance(msg.get("usage"), dict):
        usage = msg["usage"]
    elif isinstance(obj.get("usage"), dict):
        usage = obj["usage"]
    elif isinstance(res.get("usage"), dict):
        usage = res["usage"]

    model = str(
        msg.get("model")
        or obj.get("model")
        or res.get("model")
        or ""
    ).strip()

    session_id = str(
        obj.get("sessionId")
        or obj.get("session_id")
        or obj.get("session")
        or msg.get("sessionId")
        or msg.get("session_id")
        or ""
    ).strip()

    raw_ts = (
        obj.get("timestamp")
        or obj.get("ts")
        or obj.get("created_at")
        or msg.get("timestamp")
        or ""
    )
    return usage, model, session_id, raw_ts


def parse_claude_jsonl(
    path: Path | str,
    offset: int = 0,
    *,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    max_lines_per_file: int = DEFAULT_MAX_LINES_PER_FILE,
    allowed_root: Path | str | None = None,
    initial_session_id: str = "",
    initial_model: str = "",
) -> dict[str, Any]:
    """Parse Claude Code JSONL transcript lines from ``offset`` without fabricating missing usage."""
    target = Path(path)
    read_res = _iter_bounded_jsonl_lines(
        target,
        tool="claude",
        offset=offset,
        max_file_bytes=max_file_bytes,
        max_lines_per_file=max_lines_per_file,
        allowed_root=Path(allowed_root) if allowed_root is not None else None,
    )
    warnings: list[dict[str, Any]] = list(read_res["warnings"])
    events: list[dict[str, Any]] = []
    real_path_str = read_res["path"]
    ctx_sid = str(initial_session_id or "").strip()
    ctx_model = str(initial_model or "").strip()

    for rec in read_res["records"]:
        obj: dict[str, Any] = rec["obj"]
        line_no: int = rec["line_number"]
        byte_offset: int = rec["byte_offset"]
        raw_line: bytes = rec["raw_line"]

        usage, model, sid, raw_ts = _extract_claude_usage(obj)
        if sid:
            ctx_sid = sid
        else:
            sid = ctx_sid
        if model:
            ctx_model = model
        else:
            model = ctx_model

        raw_type = str(obj.get("type") or "").strip().lower()
        msg = obj.get("message") if isinstance(obj.get("message"), dict) else {}
        msg_role = str(msg.get("role") or obj.get("role") or "").strip().lower()

        is_known_non_usage = raw_type in _CLAUDE_NON_USAGE_TYPES or (not raw_type and msg_role == "user")
        is_assistant_like = raw_type in ("assistant", "message", "result") or msg_role == "assistant"

        if usage is None:
            if is_known_non_usage and not is_assistant_like:
                continue
            warnings.append(
                _make_warning(
                    tool="claude",
                    code="missing_usage" if is_assistant_like else "unrecognized_event",
                    message=(
                        f"Claude entry type={raw_type or msg_role or 'unknown'!r} on line {line_no} "
                        "lacked usage object; skipped without fabrication"
                    ),
                    path=real_path_str,
                    line=line_no,
                )
            )
            continue

        has_any_tok_key = any(
            k in usage
            for k in (
                "input_tokens",
                "output_tokens",
                "cache_read_input_tokens",
                "cache_creation_input_tokens",
            )
        )
        if not has_any_tok_key:
            warnings.append(
                _make_warning(
                    tool="claude",
                    code="missing_usage",
                    message=(
                        f"Claude usage object on line {line_no} lacked token fields; "
                        "skipped without fabrication"
                    ),
                    path=real_path_str,
                    line=line_no,
                )
            )
            continue

        in_tok = _nonneg_strict_int(usage.get("input_tokens"))
        out_tok = _nonneg_strict_int(usage.get("output_tokens"))
        cache_read = _nonneg_strict_int(usage.get("cache_read_input_tokens"))
        cache_create = _nonneg_strict_int(usage.get("cache_creation_input_tokens"))

        invalid_fields = [
            name
            for name, raw_val, parsed_val in (
                ("input_tokens", usage.get("input_tokens"), in_tok),
                ("output_tokens", usage.get("output_tokens"), out_tok),
                ("cache_read_input_tokens", usage.get("cache_read_input_tokens"), cache_read),
                ("cache_creation_input_tokens", usage.get("cache_creation_input_tokens"), cache_create),
            )
            if raw_val is not None and parsed_val is None
        ]
        if invalid_fields:
            warnings.append(
                _make_warning(
                    tool="claude",
                    code="invalid_usage_fields",
                    message=(
                        f"Claude usage on line {line_no} had non-integer/negative field(s) "
                        f"{', '.join(invalid_fields)}; skipped without fabrication"
                    ),
                    path=real_path_str,
                    line=line_no,
                )
            )
            continue

        eff_in = in_tok or 0
        eff_out = out_tok or 0
        eff_cr = cache_read or 0
        eff_cc = cache_create or 0
        total_tok = eff_in + eff_out + eff_cr + eff_cc
        ts_iso, ts_epoch = _parse_timestamp_fields(raw_ts)

        events.append({
            "tool": "claude",
            "model": model,
            "model_family": cns_finops._normalize_model_family(model or "claude"),
            "session_id": sid,
            "timestamp": ts_iso,
            "ts_epoch": ts_epoch,
            "input_tokens": eff_in,
            "output_tokens": eff_out,
            "cache_read_tokens": eff_cr,
            "cache_creation_tokens": eff_cc,
            "tokens": total_tok,
            "line_number": line_no,
            "byte_offset": byte_offset,
            "source_fingerprint": _line_fingerprint("claude", real_path_str, byte_offset, raw_line),
        })

    return {
        "tool": "claude",
        "path": real_path_str,
        "events": events,
        "new_offset": read_res["new_offset"],
        "inode": read_res["inode"],
        "mtime_ns": read_res["mtime_ns"],
        "size": read_res["size"],
        "lines_read": read_res["lines_read"],
        "parse_warnings": warnings,
        "context_session_id": ctx_sid,
        "context_model": ctx_model,
    }


def _peek_codex_header_context(real_path: Path) -> tuple[str, str]:
    """Best-effort read of the first 32 lines of a Codex rollout for ``session_id`` & ``model``."""
    sid = ""
    model = ""
    if not real_path.is_file():
        return sid, model
    head = _iter_bounded_jsonl_lines(
        real_path,
        tool="codex",
        offset=0,
        max_file_bytes=64 * 1024,
        max_lines_per_file=32,
    )
    for rec in head["records"]:
        obj = rec["obj"]
        payload = obj.get("payload") if isinstance(obj.get("payload"), dict) else {}
        cand_sid = str(
            obj.get("session_id")
            or obj.get("sessionId")
            or payload.get("session_id")
            or (payload.get("id") if str(obj.get("type") or "").strip().lower() == "session_meta" else "")
            or ""
        ).strip()
        if cand_sid and not sid:
            sid = cand_sid
        cand_model = str(obj.get("model") or payload.get("model") or "").strip()
        if cand_model and not model:
            model = cand_model
        if sid and model:
            break
    return sid, model


def _extract_codex_usage_and_meta(
    obj: dict[str, Any],
) -> tuple[str, dict[str, Any] | None, str, str, Any]:
    """Return ``(kind, usage_dict, model, session_id, raw_ts)`` for a Codex JSONL entry."""
    raw_type = str(obj.get("type") or "").strip().lower()
    payload = obj.get("payload") if isinstance(obj.get("payload"), dict) else {}
    payload_type = str(payload.get("type") or "").strip().lower()
    resp = obj.get("response") if isinstance(obj.get("response"), dict) else {}

    sid = str(
        obj.get("session_id")
        or obj.get("sessionId")
        or payload.get("session_id")
        or payload.get("sessionId")
        or (payload.get("id") if raw_type == "session_meta" else "")
        or resp.get("session_id")
        or ""
    ).strip()

    model = str(
        resp.get("model")
        or payload.get("model")
        or obj.get("model")
        or ""
    ).strip()

    raw_ts = (
        obj.get("timestamp")
        or obj.get("ts")
        or obj.get("created_at")
        or payload.get("timestamp")
        or ""
    )

    if raw_type == "event_msg" and payload_type == "token_count":
        info = payload.get("info") if isinstance(payload.get("info"), dict) else {}
        # Never fall back to cumulative `total_token_usage` on streamed token_count events.
        usage = (
            info.get("last_token_usage")
            if isinstance(info.get("last_token_usage"), dict)
            else payload.get("usage")
            if isinstance(payload.get("usage"), dict)
            else None
        )
        return "token_count", usage, model, sid, raw_ts

    if raw_type == "token_count":
        info = obj.get("info") if isinstance(obj.get("info"), dict) else {}
        usage = (
            obj.get("last_token_usage")
            if isinstance(obj.get("last_token_usage"), dict)
            else info.get("last_token_usage")
            if isinstance(info.get("last_token_usage"), dict)
            else obj.get("usage")
            if isinstance(obj.get("usage"), dict)
            else payload.get("usage")
            if isinstance(payload.get("usage"), dict)
            else None
        )
        return "token_count", usage, model, sid, raw_ts

    if raw_type == "response.completed" or (raw_type == "event_msg" and payload_type == "response.completed"):
        usage = (
            resp.get("usage")
            if isinstance(resp.get("usage"), dict)
            else obj.get("usage")
            if isinstance(obj.get("usage"), dict)
            else payload.get("usage")
            if isinstance(payload.get("usage"), dict)
            else None
        )
        return "response.completed", usage, model, sid, raw_ts

    if raw_type == "event_msg" and payload_type in _CODEX_NON_USAGE_EVENT_MSG_TYPES:
        return "meta", None, model, sid, raw_ts

    if raw_type in _CODEX_META_TYPES:
        meta_usage = payload.get("usage") if isinstance(payload.get("usage"), dict) else None
        if meta_usage is not None:
            return raw_type, meta_usage, model, sid, raw_ts
        return "meta", None, model, sid, raw_ts

    # Fallback: unknown event type that directly carries a usage block
    direct_usage = obj.get("usage") if isinstance(obj.get("usage"), dict) else None
    if direct_usage is not None:
        return raw_type or "usage", direct_usage, model, sid, raw_ts

    return raw_type or "unknown", None, model, sid, raw_ts


def parse_codex_jsonl(
    path: Path | str,
    offset: int = 0,
    *,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    max_lines_per_file: int = DEFAULT_MAX_LINES_PER_FILE,
    allowed_root: Path | str | None = None,
    initial_session_id: str = "",
    initial_model: str = "",
) -> dict[str, Any]:
    """Parse OpenAI Codex JSONL (flat or ``YYYY/MM/DD/rollout-*.jsonl``) from ``offset``."""
    target = Path(path)
    read_res = _iter_bounded_jsonl_lines(
        target,
        tool="codex",
        offset=offset,
        max_file_bytes=max_file_bytes,
        max_lines_per_file=max_lines_per_file,
        allowed_root=Path(allowed_root) if allowed_root is not None else None,
    )
    warnings: list[dict[str, Any]] = list(read_res["warnings"])
    events: list[dict[str, Any]] = []
    real_path_str = read_res["path"]
    ctx_sid = str(initial_session_id or "").strip()
    ctx_model = str(initial_model or "").strip()

    if offset > 0 and (not ctx_sid or not ctx_model) and real_path_str:
        head_sid, head_model = _peek_codex_header_context(Path(real_path_str))
        if not ctx_sid and head_sid:
            ctx_sid = head_sid
        if not ctx_model and head_model:
            ctx_model = head_model

    for rec in read_res["records"]:
        obj: dict[str, Any] = rec["obj"]
        line_no: int = rec["line_number"]
        byte_offset: int = rec["byte_offset"]
        raw_line: bytes = rec["raw_line"]

        kind, usage, model, sid, raw_ts = _extract_codex_usage_and_meta(obj)
        if sid:
            ctx_sid = sid
        else:
            sid = ctx_sid
        if model:
            ctx_model = model
        else:
            model = ctx_model

        if kind == "meta":
            continue

        if usage is None:
            warnings.append(
                _make_warning(
                    tool="codex",
                    code="missing_usage" if kind in ("token_count", "response.completed") else "unrecognized_event",
                    message=(
                        f"Codex event {kind!r} on line {line_no} lacked usage fields; "
                        "skipped without fabrication"
                    ),
                    path=real_path_str,
                    line=line_no,
                )
            )
            continue

        in_details = usage.get("input_tokens_details") if isinstance(usage.get("input_tokens_details"), dict) else {}
        raw_in = usage.get("input_tokens")
        raw_out = usage.get("output_tokens")
        raw_cached = (
            usage.get("cached_input_tokens")
            if "cached_input_tokens" in usage
            else usage.get("cache_read_input_tokens")
            if "cache_read_input_tokens" in usage
            else in_details.get("cached_tokens")
        )
        raw_total = usage.get("total_tokens")

        has_any_tok_key = any(
            v is not None for v in (raw_in, raw_out, raw_cached, raw_total)
        )
        if not has_any_tok_key:
            warnings.append(
                _make_warning(
                    tool="codex",
                    code="missing_usage",
                    message=(
                        f"Codex usage object on line {line_no} lacked token fields; "
                        "skipped without fabrication"
                    ),
                    path=real_path_str,
                    line=line_no,
                )
            )
            continue

        in_tok = _nonneg_strict_int(raw_in)
        out_tok = _nonneg_strict_int(raw_out)
        cached_tok = _nonneg_strict_int(raw_cached)
        total_tok = _nonneg_strict_int(raw_total)

        invalid_fields = [
            name
            for name, raw_val, parsed_val in (
                ("input_tokens", raw_in, in_tok),
                ("output_tokens", raw_out, out_tok),
                ("cached_input_tokens", raw_cached, cached_tok),
                ("total_tokens", raw_total, total_tok),
            )
            if raw_val is not None and parsed_val is None
        ]
        if invalid_fields:
            warnings.append(
                _make_warning(
                    tool="codex",
                    code="invalid_usage_fields",
                    message=(
                        f"Codex usage on line {line_no} had non-integer/negative field(s) "
                        f"{', '.join(invalid_fields)}; skipped without fabrication"
                    ),
                    path=real_path_str,
                    line=line_no,
                )
            )
            continue

        eff_in = in_tok or 0
        eff_out = out_tok or 0
        eff_cached = cached_tok or 0
        cached_from_input_details = (
            "cached_input_tokens" not in usage
            and "cache_read_input_tokens" not in usage
            and "cached_tokens" in in_details
        )
        if total_tok is not None and total_tok >= (eff_in + eff_out):
            eff_total = total_tok
        elif cached_from_input_details:
            # OpenAI Responses API `input_tokens` already includes `input_tokens_details.cached_tokens`.
            eff_total = eff_in + eff_out
        else:
            eff_total = eff_in + eff_out + eff_cached

        ts_iso, ts_epoch = _parse_timestamp_fields(raw_ts)
        events.append({
            "schema_version": 1,
            "tool": "codex",
            "model": model,
            "model_family": cns_finops._normalize_model_family(model or "codex"),
            "session_id": sid,
            "timestamp": ts_iso,
            "ts_epoch": ts_epoch,
            "input_tokens": eff_in,
            "output_tokens": eff_out,
            "cache_read_tokens": eff_cached,
            "cache_creation_tokens": 0,
            "tokens": eff_total,
            "line_number": line_no,
            "byte_offset": byte_offset,
            "source_fingerprint": _line_fingerprint("codex", real_path_str, byte_offset, raw_line),
        })

    return {
        "tool": "codex",
        "path": real_path_str,
        "events": events,
        "new_offset": read_res["new_offset"],
        "inode": read_res["inode"],
        "mtime_ns": read_res["mtime_ns"],
        "size": read_res["size"],
        "lines_read": read_res["lines_read"],
        "parse_warnings": warnings,
        "context_session_id": ctx_sid,
        "context_model": ctx_model,
    }


ANTIGRAVITY_TRANSCRIPT_FILENAME: str = "transcript.jsonl"
_ANTIGRAVITY_TOKEN_KEYS: tuple[str, ...] = ("input_tokens", "cache_read_tokens", "output_tokens")


def is_antigravity_transcript_path(path: Path | str) -> bool:
    """True for ``<brain>/<conversation-id>/.system_generated/logs/transcript.jsonl`` (never ``transcript_full``)."""
    parts = Path(path).parts
    return (
        len(parts) >= 4
        and parts[-1] == ANTIGRAVITY_TRANSCRIPT_FILENAME
        and parts[-2] == "logs"
        and parts[-3] == ".system_generated"
    )


def _antigravity_conversation_id(path: Path | str) -> str:
    parts = Path(path).parts
    return parts[-4] if is_antigravity_transcript_path(path) else ""


def _discover_antigravity_transcripts(
    roots: Sequence[Path],
    *,
    max_files: int = DEFAULT_MAX_FILES_PER_TOOL,
) -> tuple[list[tuple[Path, Path]], list[dict[str, Any]]]:
    """Discover native Antigravity transcripts without walking the whole ``brain`` tree.

    Looks only at ``<root>/<conversation-id>/.system_generated/logs/transcript.jsonl`` (and the same
    layout when ``root`` is itself a conversation directory), with symlink/containment validation.
    """
    found: list[tuple[Path, Path]] = []
    warnings: list[dict[str, Any]] = []
    seen_real: set[Path] = set()
    for raw_root in roots:
        root = Path(raw_root).expanduser()
        try:
            st_root = os.stat(str(root))
            if not stat.S_ISDIR(st_root.st_mode):
                continue
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError as exc:
            warnings.append(
                _make_warning(
                    tool="antigravity",
                    code="unreadable_root",
                    message=f"Cannot access antigravity transcript root {root.name}: {exc.strerror or exc}",
                    path=str(root),
                )
            )
            continue
        candidates: list[Path] = [root / ".system_generated" / "logs" / ANTIGRAVITY_TRANSCRIPT_FILENAME]
        try:
            conv_dirs = sorted(p for p in root.iterdir() if p.is_dir() and not p.is_symlink())
        except OSError as exc:
            conv_dirs = []
            warnings.append(
                _make_warning(
                    tool="antigravity",
                    code="unreadable_root",
                    message=f"Cannot list antigravity transcript root {root.name}: {exc.strerror or exc}",
                    path=str(root),
                )
            )
        candidates.extend(c / ".system_generated" / "logs" / ANTIGRAVITY_TRANSCRIPT_FILENAME for c in conv_dirs)
        for cand in candidates:
            if not cand.exists() and not cand.is_symlink():
                continue
            ok, real_cand, reason = _validate_contained_path(cand, root)
            if not ok or real_cand is None:
                warnings.append(
                    _make_warning(
                        tool="antigravity",
                        code="symlink_rejected",
                        message=f"Rejected antigravity transcript ({reason}): {cand.parent.parent.parent.name}",
                        path=str(cand),
                    )
                )
                continue
            if real_cand in seen_real:
                continue
            seen_real.add(real_cand)
            found.append((real_cand, root))
            if len(found) >= max_files:
                warnings.append(
                    _make_warning(
                        tool="antigravity",
                        code="max_files_reached",
                        message=f"Stopped antigravity transcript discovery at max_files={max_files}",
                        path=str(root),
                    )
                )
                return found, warnings
    return found, warnings


def _antigravity_scope_pattern(scope_roots: Sequence[Path | str]) -> "re.Pattern[bytes] | None":
    needles: list[bytes] = []
    for raw in scope_roots:
        for variant in {str(raw), os.path.realpath(str(raw))}:
            variant = variant.rstrip("/\\")
            if not variant:
                continue
            for form in (variant, variant.replace("/", "\\/"), variant.replace("\\", "\\\\")):
                enc = re.escape(form.encode("utf-8"))
                if enc not in needles:
                    needles.append(enc)
    if not needles:
        return None
    return re.compile(b"(?:" + b"|".join(needles) + b")(?![A-Za-z0-9_-]|\\.[A-Za-z0-9_])")


def _antigravity_transcript_in_scope(
    real_path: Path,
    scope_roots: Sequence[Path | str],
    attr_index: dict[str, Any],
    *,
    max_scan_bytes: int = DEFAULT_MAX_FILE_BYTES,
) -> bool:
    """Scope a transcript to the target repo without retaining any transcript text.

    In scope when the conversation id is a known card/presence session id, or when the resolved
    repo root (or a linked worktree root) is mentioned anywhere in the first ``max_scan_bytes``.
    The scan only tests membership; matched bytes are discarded immediately.
    """
    conv = _antigravity_conversation_id(real_path)
    if conv and (conv in (attr_index.get("sid_to_uids") or {}) or conv in (attr_index.get("sid_to_actors") or {})):
        return True
    pattern = _antigravity_scope_pattern(scope_roots)
    if pattern is None:
        return False
    overlap = 4096
    scanned = 0
    tail = b""
    try:
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(real_path), flags)
        with os.fdopen(fd, "rb") as fh:
            while scanned < max_scan_bytes:
                chunk = fh.read(min(1024 * 1024, max_scan_bytes - scanned))
                if not chunk:
                    break
                scanned += len(chunk)
                window = tail + chunk
                if pattern.search(window):
                    return True
                tail = window[-overlap:]
    except OSError:
        return False
    return False


def _encode_claude_project_slug(path_str: str) -> str:
    """Encode an absolute directory path the way Claude Code names ``~/.claude/projects/<slug>``."""
    return re.sub(r"[^A-Za-z0-9-]", "-", str(path_str or "").rstrip("/\\"))


def _path_within_scope_roots(candidate_path: str, scope_roots: Sequence[Path | str]) -> bool:
    """Return True iff absolute ``candidate_path`` equals or is inside one of ``scope_roots``."""
    clean = str(candidate_path or "").strip()
    if not clean:
        return False
    cand_variants: list[Path] = []
    try:
        p = Path(clean).expanduser()
        if not p.is_absolute():
            return False
        cand_variants.append(p)
        cand_variants.append(Path(os.path.realpath(str(p))))
    except OSError:
        return False
    root_variants: list[Path] = []
    for raw in scope_roots:
        try:
            rp = Path(raw).expanduser()
            root_variants.append(rp)
            root_variants.append(Path(os.path.realpath(str(rp))))
        except OSError:
            continue
    for cp in cand_variants:
        for rp in root_variants:
            if cp == rp:
                return True
            try:
                if cp.is_relative_to(rp):
                    return True
            except ValueError:
                continue
    return False


_CWD_JSON_FIELD_RE = re.compile(r'"cwd"\s*:\s*"((?:[^"\\]|\\.)+)"')


def _extract_claude_project_dir_name(real_path: Path, allowed_root: Path | None) -> str:
    """Return the Claude ``~/.claude/projects/<encoded-slug>`` directory name even for nested subagents."""
    if allowed_root is not None:
        try:
            real_root = Path(os.path.realpath(str(allowed_root)))
            rel_parts = real_path.relative_to(real_root).parts
            if len(rel_parts) >= 2:
                return rel_parts[0]
        except (OSError, ValueError):
            pass
    parts = real_path.parts
    for idx in range(len(parts) - 2, 0, -1):
        if parts[idx - 1] == "projects" and len(parts[idx]) > 2 and parts[idx].startswith("-"):
            return parts[idx]
    return real_path.parent.name


def _claude_or_codex_file_in_scope(
    real_path: Path,
    tool_name: str,
    scope_roots: Sequence[Path | str],
    *,
    allowed_root: Path | None = None,
    max_scan_lines: int = 32,
    max_scan_bytes: int = MAX_JSONL_LINE_BYTES,
) -> bool:
    """Check whether a Claude Code or Codex JSONL session belongs to ``scope_roots``.

    - Claude Code: rejects unrelated ``~/.claude/projects/-<encoded-path>/`` directories (including
      nested ``subagents/*.jsonl`` files) before opening; when the encoded directory matches or is
      a prefix/ancestor, still inspects bounded header lines for ``cwd`` so sibling repos with
      shared prefixes or punctuation (e.g. ``eos`` vs ``eos-docs`` or ``my-repo`` vs ``my_repo``)
      do not falsely match.
    - Codex: inspects bounded header lines (``session_meta.payload.cwd`` or top-level ``cwd``),
      handling large ``session_meta`` lines (>16 KiB) cleanly.
    - Preserves backward compatibility for synthetic fixtures lacking ``cwd`` and encoded project
      slugs by treating them as in-scope.
    """
    is_encoded_claude_dir = False
    claude_dir_matches_slug = False
    if tool_name == "claude":
        proj_dir = _extract_claude_project_dir_name(real_path, allowed_root)
        if len(proj_dir) > 2 and proj_dir.startswith("-") and proj_dir[1].isalnum():
            is_encoded_claude_dir = True
            slugs: set[str] = set()
            for raw in scope_roots:
                for variant in {str(raw), os.path.realpath(str(raw))}:
                    slug = _encode_claude_project_slug(variant)
                    if slug:
                        slugs.add(slug)
            claude_dir_matches_slug = any(proj_dir == s or proj_dir.startswith(s + "-") for s in slugs)
            is_ancestor_slug = any(s.startswith(proj_dir + "-") for s in slugs)
            # Fast-reject unrelated project directories without opening the file.
            if not claude_dir_matches_slug and not is_ancestor_slug:
                return False

    found_cwd: str | None = None
    try:
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(real_path), flags)
        with os.fdopen(fd, "rb") as fh:
            read_bytes = 0
            for _ in range(max_scan_lines):
                if read_bytes >= max_scan_bytes:
                    break
                raw_line = fh.readline(max_scan_bytes - read_bytes)
                if not raw_line:
                    break
                read_bytes += len(raw_line)
                if b"cwd" not in raw_line:
                    continue
                decoded = raw_line.decode("utf-8", errors="replace")
                try:
                    obj = json.loads(decoded)
                except json.JSONDecodeError:
                    obj = None
                cand: Any = None
                if isinstance(obj, dict):
                    cand = obj.get("cwd")
                    if not isinstance(cand, str) or not cand.strip():
                        payload = obj.get("payload")
                        if isinstance(payload, dict):
                            cand = payload.get("cwd")
                if not isinstance(cand, str) or not cand.strip():
                    m_cwd = _CWD_JSON_FIELD_RE.search(decoded)
                    if m_cwd:
                        try:
                            cand = json.loads('"' + m_cwd.group(1) + '"')
                        except json.JSONDecodeError:
                            cand = m_cwd.group(1)
                if isinstance(cand, str) and cand.strip():
                    found_cwd = cand.strip()
                    break
    except OSError:
        return False

    if found_cwd is not None:
        return _path_within_scope_roots(found_cwd, scope_roots)
    if is_encoded_claude_dir:
        # When cwd is absent, trust exact/child slug match and reject bare ancestor dirs.
        return claude_dir_matches_slug
    return True


def _extract_antigravity_model(obj: dict[str, Any]) -> str:
    """Extract an Antigravity model ID from allowlisted metadata fields without reading prompt/reply text."""
    for key in ("model", "model_id", "modelId", "model_name", "modelName"):
        val = str(obj.get(key) or "").strip()
        if val and val.lower() != "unknown":
            return val
    for sub_key in ("metadata", "response", "payload"):
        sub = obj.get(sub_key)
        if isinstance(sub, dict):
            for key in ("model", "model_id", "modelId", "model_name", "modelName"):
                val = str(sub.get(key) or "").strip()
                if val and val.lower() != "unknown":
                    return val
    return ""


def _peek_antigravity_model_context(real_path: Path) -> str:
    """Best-effort read of the first 32 lines of an Antigravity transcript for ``model``."""
    if not real_path.is_file():
        return ""
    head = _iter_bounded_jsonl_lines(
        real_path,
        tool="antigravity",
        offset=0,
        max_file_bytes=64 * 1024,
        max_lines_per_file=32,
    )
    for rec in head["records"]:
        cand = _extract_antigravity_model(rec["obj"])
        if cand:
            return cand
    return ""


def parse_antigravity_transcript_jsonl(
    path: Path | str,
    offset: int = 0,
    *,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    max_lines_per_file: int = DEFAULT_MAX_LINES_PER_FILE,
    allowed_root: Path | str | None = None,
    initial_session_id: str = "",
    initial_model: str = "",
) -> dict[str, Any]:
    """Read-only, metric-only parse of a native Antigravity ``transcript.jsonl``.

    Only ``model``, ``input_tokens``, ``cache_read_tokens``, ``output_tokens``, ``created_at``,
    ``step_index`` and the conversation id (``session_id``) are read from ``MODEL``/
    ``PLANNER_RESPONSE`` turns. Prompt, reply, thinking, and tool text are never copied into events.
    """
    target = Path(path)
    read_res = _iter_bounded_jsonl_lines(
        target,
        tool="antigravity",
        offset=offset,
        max_file_bytes=max_file_bytes,
        max_lines_per_file=max_lines_per_file,
        allowed_root=Path(allowed_root) if allowed_root is not None else None,
    )
    warnings: list[dict[str, Any]] = list(read_res["warnings"])
    events: list[dict[str, Any]] = []
    real_path_str = read_res["path"]
    conv_id = _antigravity_conversation_id(real_path_str) or str(initial_session_id or "").strip()
    ctx_model = str(initial_model or "").strip()
    if ctx_model.lower() == "unknown":
        ctx_model = ""
    if offset > 0 and not ctx_model and real_path_str:
        ctx_model = _peek_antigravity_model_context(Path(real_path_str))

    for rec in read_res["records"]:
        obj: dict[str, Any] = rec["obj"]
        line_no: int = rec["line_number"]
        model = _extract_antigravity_model(obj)
        if model:
            ctx_model = model
        if str(obj.get("source") or "").strip().upper() != "MODEL":
            continue
        if str(obj.get("type") or "").strip().upper() != "PLANNER_RESPONSE":
            continue
        if not any(k in obj for k in _ANTIGRAVITY_TOKEN_KEYS):
            continue

        vals = {k: _nonneg_strict_int(obj.get(k)) for k in _ANTIGRAVITY_TOKEN_KEYS}
        invalid = [k for k in _ANTIGRAVITY_TOKEN_KEYS if obj.get(k) is not None and vals[k] is None]
        if invalid:
            warnings.append(
                _make_warning(
                    tool="antigravity",
                    code="invalid_usage_fields",
                    message=(
                        f"Antigravity transcript line {line_no} had non-integer/negative field(s) "
                        f"{', '.join(invalid)}; skipped without fabrication"
                    ),
                    path=real_path_str,
                    line=line_no,
                )
            )
            continue
        eff_in = vals["input_tokens"] or 0
        eff_cr = vals["cache_read_tokens"] or 0
        eff_out = vals["output_tokens"] or 0
        total_tok = eff_in + eff_cr + eff_out
        if total_tok <= 0:
            continue

        eff_model = model or ctx_model
        raw_ts = obj.get("created_at")
        ts_iso, ts_epoch = _parse_timestamp_fields(raw_ts)
        step_raw = obj.get("step_index")
        step_index = int(step_raw) if isinstance(step_raw, int) and not isinstance(step_raw, bool) and step_raw >= 0 else -1
        fp_material = "\n".join(
            ("antigravity", conv_id, str(step_index), ts_iso, eff_model, str(eff_in), str(eff_cr), str(eff_out))
        )
        events.append({
            "tool": "antigravity",
            "model": eff_model,
            "model_family": cns_finops._normalize_model_family(eff_model or "antigravity"),
            "session_id": conv_id,
            "timestamp": ts_iso,
            "ts_epoch": ts_epoch,
            "step_index": step_index,
            "input_tokens": eff_in,
            "output_tokens": eff_out,
            "cache_read_tokens": eff_cr,
            "cache_creation_tokens": 0,
            "tokens": total_tok,
            "line_number": line_no,
            "byte_offset": rec["byte_offset"],
            "source_fingerprint": f"sha256:{hashlib.sha256(fp_material.encode('utf-8')).hexdigest()}",
        })

    return {
        "tool": "antigravity",
        "path": real_path_str,
        "events": events,
        "new_offset": read_res["new_offset"],
        "inode": read_res["inode"],
        "mtime_ns": read_res["mtime_ns"],
        "size": read_res["size"],
        "lines_read": read_res["lines_read"],
        "parse_warnings": warnings,
        "context_session_id": conv_id,
        "context_model": ctx_model,
    }


def _build_session_attribution_index(repo_root: Path) -> dict[str, Any]:
    """Build deterministic ``session_id`` + claim-window attribution index from cards, presence & ledger."""
    return cns_finops.build_card_claim_window_index(repo_root)


def _resolve_session_attribution(
    session_id: str,
    attr_index: dict[str, Any],
    *,
    ts_epoch: float | None = None,
    tool: str = "",
    actor: str = "",
    now_epoch: float | None = None,
) -> tuple[str, str, str, int, dict[str, Any] | None]:
    """Return ``(card_uid, stage, actor, claim_epoch, ambiguity_warning)``."""
    return cns_finops.attribute_event_to_card(
        {
            "session_id": str(session_id or "").strip(),
            "ts_epoch": ts_epoch,
            "tool": tool,
            "actor": actor,
        },
        attr_index,
        now_epoch=now_epoch,
    )


def _normalize_tools_arg(tools: Sequence[str] | str) -> list[str]:
    if isinstance(tools, str):
        raw_items = [p.strip().lower() for p in tools.split(",") if p.strip()]
    else:
        raw_items = [str(p or "").strip().lower() for p in tools if str(p or "").strip()]
    expanded: list[str] = []
    for item in raw_items:
        if item == "all":
            for t in SUPPORTED_INGEST_TOOLS:
                if t not in expanded:
                    expanded.append(t)
        elif item not in expanded:
            expanded.append(item)
    return expanded


def _resolve_tool_roots(
    tool: str,
    search_roots: dict[str, Any] | None,
) -> list[Path]:
    defaults = default_search_roots()
    if search_roots is not None and tool in search_roots:
        raw = search_roots[tool]
        if raw is None:
            return []
        if isinstance(raw, (str, Path)):
            return [Path(raw)]
        if isinstance(raw, Sequence):
            return [Path(p) for p in raw if p is not None and str(p).strip()]
    return defaults.get(tool, [])


_OTLP_SENSITIVE_DROPPED_KEYS: frozenset[str] = frozenset({
    "gen_ai.prompt",
    "gen_ai.completion",
    "tool.arguments",
    "http.url",
    "user.email",
    "process.command_line",
})

_OTLP_ALLOWED_ATTR_KEYS: frozenset[str] = frozenset({
    "gen_ai.usage.input_tokens",
    "gen_ai.usage.prompt_tokens",
    "gen_ai.usage.output_tokens",
    "gen_ai.usage.completion_tokens",
    "gen_ai.usage.cache_read_input_tokens",
    "gen_ai.usage.cache_read_tokens",
    "gen_ai.usage.cache_creation_input_tokens",
    "gen_ai.usage.cache_write_tokens",
    "gen_ai.usage.acus",
    "gen_ai.token.type",
    "gen_ai.request.model",
    "gen_ai.response.model",
    "gen_ai.system",
    "gen_ai.provider.name",
    "gen_ai.tool.name",
    "gen_ai.conversation.id",
    "gen_ai.client.operation.duration",
    "gen_ai.duration_ms",
    "session.id",
    "session_id",
    "sessionId",
    "conversation.id",
    "model",
    "tool_name",
    "tool.name",
    "service.name",
    "duration_ms",
    "acus",
    "devin.acus",
    "eos.acus",
    "input_tokens",
    "output_tokens",
    "cache_read_tokens",
    "cache_write_tokens",
    "cache_read_input_tokens",
    "cache_creation_input_tokens",
})


def _hash_session_id(raw_sid: Any) -> str:
    clean = str(raw_sid or "").strip()
    if not clean:
        return ""
    return hashlib.sha256(clean.encode("utf-8")).hexdigest()[:16]


def _otlp_any_value(raw_val: Any) -> Any:
    if not isinstance(raw_val, dict):
        return raw_val
    for key in ("stringValue", "intValue", "doubleValue", "boolValue"):
        if key in raw_val:
            return raw_val[key]
    return None


def _decode_otlp_allowlisted_attrs(raw_attrs: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if isinstance(raw_attrs, dict):
        for k, v in raw_attrs.items():
            ks = str(k or "").strip()
            if ks in _OTLP_ALLOWED_ATTR_KEYS and ks not in _OTLP_SENSITIVE_DROPPED_KEYS:
                out[ks] = _otlp_any_value(v)
    elif isinstance(raw_attrs, list):
        for item in raw_attrs:
            if not isinstance(item, dict):
                continue
            ks = str(item.get("key") or "").strip()
            if ks in _OTLP_ALLOWED_ATTR_KEYS and ks not in _OTLP_SENSITIVE_DROPPED_KEYS:
                out[ks] = _otlp_any_value(item.get("value"))
    return out


def _otlp_nonneg_int(val: Any) -> int | None:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, int):
        return int(val) if val >= 0 else None
    if isinstance(val, float):
        if math.isfinite(val) and val >= 0.0 and val.is_integer():
            return int(val)
        return None
    if isinstance(val, str):
        s = val.strip()
        if s.isdigit():
            return int(s)
    return None


def _otlp_nonneg_float(val: Any) -> float | None:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, (int, float)):
        fval = float(val)
        return fval if (math.isfinite(fval) and fval >= 0.0) else None
    if isinstance(val, str):
        s = val.strip()
        if not s:
            return None
        try:
            fval = float(s)
        except ValueError:
            return None
        return fval if (math.isfinite(fval) and fval >= 0.0) else None
    return None


def _otlp_unix_nano_to_epoch(raw_ns: Any) -> float | None:
    ns_int = _otlp_nonneg_int(raw_ns)
    if ns_int is None or ns_int <= 0:
        return None
    return ns_int / 1_000_000_000.0


def project_otlp_metric_record(
    record: dict[str, Any],
    *,
    resource_attributes: Any = None,
    default_tool_name: str = "antigravity",
    metric_name: str = "",
    metric_unit: str = "",
) -> dict[str, Any]:
    """Project an OTLP span, metric dataPoint, or flat record through a strict metric-only allowlist.

    Drops ``gen_ai.prompt``, ``gen_ai.completion``, ``tool.arguments``, ``http.url``,
    ``user.email``, ``process.command_line``, and all non-allowlisted raw attributes
    in-memory before any disk persistence.
    """
    if not isinstance(record, dict):
        raise ValueError("OTLP record must be a JSON object.")

    res_obj = record.get("resource") if isinstance(record.get("resource"), dict) else {}
    res_attrs = _decode_otlp_allowlisted_attrs(
        resource_attributes if resource_attributes is not None else (record.get("resource_attributes") or res_obj.get("attributes"))
    )
    span_attrs = _decode_otlp_allowlisted_attrs(record.get("attributes"))

    # Also allow top-level allowlisted keys on flat records
    merged: dict[str, Any] = dict(res_attrs)
    merged.update(span_attrs)
    for k in _OTLP_ALLOWED_ATTR_KEYS:
        if k in record and k not in _OTLP_SENSITIVE_DROPPED_KEYS and k not in span_attrs:
            merged[k] = _otlp_any_value(record[k])

    raw_acus_present = any(k in merged for k in ("acus", "gen_ai.usage.acus", "devin.acus", "eos.acus"))
    acus_val = 0.0
    if raw_acus_present:
        raw_acus = next(
            (merged[k] for k in ("acus", "gen_ai.usage.acus", "devin.acus", "eos.acus") if k in merged),
            None,
        )
        parsed_acus = _otlp_nonneg_float(raw_acus)
        if parsed_acus is None:
            raise ValueError("OTLP acus field must be a finite non-negative number.")
        acus_val = round(parsed_acus, 6)

    in_tok = (
        _otlp_nonneg_int(merged.get("gen_ai.usage.input_tokens"))
        or _otlp_nonneg_int(merged.get("gen_ai.usage.prompt_tokens"))
        or _otlp_nonneg_int(merged.get("input_tokens"))
        or 0
    )
    out_tok = (
        _otlp_nonneg_int(merged.get("gen_ai.usage.output_tokens"))
        or _otlp_nonneg_int(merged.get("gen_ai.usage.completion_tokens"))
        or _otlp_nonneg_int(merged.get("output_tokens"))
        or 0
    )
    cr_tok = (
        _otlp_nonneg_int(merged.get("gen_ai.usage.cache_read_input_tokens"))
        or _otlp_nonneg_int(merged.get("gen_ai.usage.cache_read_tokens"))
        or _otlp_nonneg_int(merged.get("cache_read_tokens"))
        or _otlp_nonneg_int(merged.get("cache_read_input_tokens"))
        or 0
    )
    cw_tok = (
        _otlp_nonneg_int(merged.get("gen_ai.usage.cache_creation_input_tokens"))
        or _otlp_nonneg_int(merged.get("gen_ai.usage.cache_write_tokens"))
        or _otlp_nonneg_int(merged.get("cache_write_tokens"))
        or _otlp_nonneg_int(merged.get("cache_creation_input_tokens"))
        or 0
    )

    dp_numeric = (
        _otlp_nonneg_float(record.get("asInt"))
        if "asInt" in record
        else _otlp_nonneg_float(record.get("asDouble"))
        if "asDouble" in record
        else _otlp_nonneg_float(record.get("sum"))
    )
    tok_type = str(merged.get("gen_ai.token.type") or "").strip().lower()
    m_name_low = str(metric_name or record.get("metric_name") or "").strip().lower()
    if dp_numeric is not None and (tok_type or "token" in m_name_low):
        dp_int = int(dp_numeric)
        if tok_type in ("input", "prompt"):
            in_tok = max(in_tok, dp_int)
        elif tok_type in ("output", "completion"):
            out_tok = max(out_tok, dp_int)
        elif tok_type in ("cache_read", "cached"):
            cr_tok = max(cr_tok, dp_int)
        elif tok_type in ("cache_creation", "cache_write"):
            cw_tok = max(cw_tok, dp_int)

    duration_ms = 0.0
    explicit_dur_ms = _otlp_nonneg_float(
        merged.get("duration_ms") if "duration_ms" in merged else merged.get("gen_ai.duration_ms")
    )
    if explicit_dur_ms is not None:
        duration_ms = round(explicit_dur_ms, 3)
    elif "gen_ai.client.operation.duration" in merged:
        op_dur = _otlp_nonneg_float(merged.get("gen_ai.client.operation.duration"))
        if op_dur is not None:
            duration_ms = round(op_dur * 1000.0, 3)
    elif "operation.duration" in m_name_low and dp_numeric is not None:
        unit_low = str(metric_unit or "").strip().lower()
        duration_ms = round(dp_numeric if unit_low == "ms" else dp_numeric * 1000.0, 3)
    else:
        start_ns = _otlp_nonneg_int(record.get("startTimeUnixNano"))
        end_ns = _otlp_nonneg_int(record.get("endTimeUnixNano"))
        if start_ns is not None and end_ns is not None and end_ns >= start_ns:
            duration_ms = round((end_ns - start_ns) / 1_000_000.0, 3)

    model = str(
        merged.get("gen_ai.response.model")
        or merged.get("gen_ai.request.model")
        or merged.get("model")
        or ""
    ).strip()[:128]

    tool_name = str(
        merged.get("tool_name")
        or merged.get("tool.name")
        or res_attrs.get("service.name")
        or merged.get("service.name")
        or merged.get("gen_ai.system")
        or merged.get("gen_ai.provider.name")
        or default_tool_name
        or "antigravity"
    ).strip()[:64]

    raw_ts_ep = (
        _otlp_unix_nano_to_epoch(record.get("endTimeUnixNano"))
        or _otlp_unix_nano_to_epoch(record.get("timeUnixNano"))
        or _otlp_unix_nano_to_epoch(record.get("startTimeUnixNano"))
    )
    if raw_ts_ep is not None:
        ts_utc = cns_finops._utc_iso(raw_ts_ep)
    else:
        raw_ts = (
            record.get("timestamp_utc")
            or record.get("timestamp")
            or record.get("ts")
            or record.get("ts_epoch")
        )
        ts_iso, _ep = _parse_timestamp_fields(raw_ts)
        ts_utc = ts_iso if ts_iso else cns_finops._utc_iso()

    raw_sid = (
        merged.get("gen_ai.conversation.id")
        or merged.get("session.id")
        or merged.get("session_id")
        or merged.get("sessionId")
        or merged.get("conversation.id")
        or ""
    )
    hashed_sid = _hash_session_id(raw_sid)

    return {
        "schema_version": 1,
        "input_tokens": int(in_tok),
        "output_tokens": int(out_tok),
        "cache_read_tokens": int(cr_tok),
        "cache_write_tokens": int(cw_tok),
        "duration_ms": float(duration_ms),
        "model": model,
        "tool_name": tool_name,
        "acus": float(acus_val),
        "timestamp_utc": ts_utc,
        "session_id": hashed_sid,
    }


def _count_and_extract_otlp_items(
    payload: dict[str, Any],
    *,
    default_tool_name: str = "antigravity",
) -> tuple[int, list[tuple[dict[str, Any], Any, str, str]]]:
    """Return ``(item_count, [(item_dict, resource_attrs, metric_name, metric_unit), ...])``."""
    if not isinstance(payload, dict):
        return 0, []

    items: list[tuple[dict[str, Any], Any, str, str]] = []
    has_otlp_envelope = False

    res_spans = payload.get("resourceSpans")
    if isinstance(res_spans, list):
        has_otlp_envelope = True
        for rs in res_spans:
            if not isinstance(rs, dict):
                continue
            r_attrs = (rs.get("resource") or {}).get("attributes") if isinstance(rs.get("resource"), dict) else None
            scope_spans = rs.get("scopeSpans") if isinstance(rs.get("scopeSpans"), list) else []
            for ss in scope_spans:
                if not isinstance(ss, dict):
                    continue
                spans = ss.get("spans") if isinstance(ss.get("spans"), list) else []
                for sp in spans:
                    if isinstance(sp, dict):
                        items.append((sp, r_attrs, "", ""))

    res_metrics = payload.get("resourceMetrics")
    if isinstance(res_metrics, list):
        has_otlp_envelope = True
        for rm in res_metrics:
            if not isinstance(rm, dict):
                continue
            r_attrs = (rm.get("resource") or {}).get("attributes") if isinstance(rm.get("resource"), dict) else None
            scope_metrics = rm.get("scopeMetrics") if isinstance(rm.get("scopeMetrics"), list) else []
            for sm in scope_metrics:
                if not isinstance(sm, dict):
                    continue
                metrics = sm.get("metrics") if isinstance(sm.get("metrics"), list) else []
                for metric in metrics:
                    if not isinstance(metric, dict):
                        continue
                    m_name = str(metric.get("name") or "")
                    m_unit = str(metric.get("unit") or "")
                    for agg_key in ("sum", "gauge", "histogram", "exponentialHistogram", "summary"):
                        agg = metric.get(agg_key)
                        if isinstance(agg, dict) and isinstance(agg.get("dataPoints"), list):
                            for dp in agg["dataPoints"]:
                                if isinstance(dp, dict):
                                    items.append((dp, r_attrs, m_name, m_unit))

    if has_otlp_envelope:
        return len(items), items

    # Flat single-record OTLP JSONL entry
    return 1, [(payload, payload.get("resource_attributes"), "", "")]


def _project_otlp_payload(
    payload: dict[str, Any],
    *,
    default_tool_name: str = "antigravity",
) -> tuple[int, list[dict[str, Any]]]:
    item_count, items = _count_and_extract_otlp_items(payload, default_tool_name=default_tool_name)
    projected: list[dict[str, Any]] = []
    for rec, res_attrs, m_name, m_unit in items:
        projected.append(
            project_otlp_metric_record(
                rec,
                resource_attributes=res_attrs,
                default_tool_name=default_tool_name,
                metric_name=m_name,
                metric_unit=m_unit,
            )
        )
    return item_count, projected


def parse_otlp_jsonl(
    path: Path | str,
    offset: int = 0,
    *,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    max_lines_per_file: int = DEFAULT_MAX_LINES_PER_FILE,
    max_line_bytes: int = MAX_JSONL_LINE_BYTES,
    allowed_root: Path | str | None = None,
    tool_name: str = "antigravity",
    initial_session_id: str = "",
    initial_model: str = "",
) -> dict[str, Any]:
    """Bounded OTLP JSONL scanner enforcing ``MAX_JSONL_LINE_BYTES`` BEFORE ``json.loads()``."""
    target = Path(path)
    warnings: list[dict[str, Any]] = []

    if target.suffix.lower() in BINARY_LOG_SUFFIXES:
        warnings.append(
            _make_warning(
                tool=tool_name,
                code="binary_file_skipped",
                message=f"Skipped binary file {target.name}",
                path=str(target),
            )
        )
        return {
            "tool": tool_name,
            "path": str(target),
            "events": [],
            "new_offset": max(0, int(offset)),
            "inode": 0,
            "mtime_ns": 0,
            "size": 0,
            "lines_read": 0,
            "rejected_lines": 0,
            "parse_warnings": warnings,
            "context_session_id": "",
            "context_model": "",
        }

    if target.is_symlink():
        warnings.append(
            _make_warning(
                tool=tool_name,
                code="symlink_rejected",
                message=f"Rejected symlinked {tool_name} OTLP file: {target.name}",
                path=str(target),
            )
        )
        return {
            "tool": tool_name,
            "path": str(target),
            "events": [],
            "new_offset": max(0, int(offset)),
            "inode": 0,
            "mtime_ns": 0,
            "size": 0,
            "lines_read": 0,
            "rejected_lines": 0,
            "parse_warnings": warnings,
            "context_session_id": "",
            "context_model": "",
        }

    if allowed_root is not None:
        ok, real_path, reason = _validate_contained_path(target, Path(allowed_root))
        if not ok or real_path is None:
            warnings.append(
                _make_warning(
                    tool=tool_name,
                    code="symlink_rejected",
                    message=f"Rejected {tool_name} OTLP file ({reason}): {target.name}",
                    path=str(target),
                )
            )
            return {
                "tool": tool_name,
                "path": str(target),
                "events": [],
                "new_offset": max(0, int(offset)),
                "inode": 0,
                "mtime_ns": 0,
                "size": 0,
                "lines_read": 0,
                "rejected_lines": 0,
                "parse_warnings": warnings,
                "context_session_id": "",
                "context_model": "",
            }
    else:
        real_path = Path(os.path.realpath(str(target)))
        if not real_path.is_file():
            return {
                "tool": tool_name,
                "path": str(real_path),
                "events": [],
                "new_offset": max(0, int(offset)),
                "inode": 0,
                "mtime_ns": 0,
                "size": 0,
                "lines_read": 0,
                "rejected_lines": 0,
                "parse_warnings": warnings,
                "context_session_id": "",
                "context_model": "",
            }

    eff_offset = max(0, int(offset))
    eff_max_bytes = max(1, int(max_file_bytes))
    eff_max_lines = max(1, int(max_lines_per_file))
    eff_max_line_bytes = max(1, int(max_line_bytes))

    events: list[dict[str, Any]] = []
    lines_read = 0
    rejected_lines = 0
    bytes_scanned = 0
    cur_offset = eff_offset
    real_path_str = str(real_path)

    with real_path.open("rb") as fh:
        st = os.fstat(fh.fileno())
        file_size = int(st.st_size)
        inode = int(st.st_ino)
        mtime_ns = int(st.st_mtime_ns)
        if eff_offset >= file_size:
            return {
                "tool": tool_name,
                "path": real_path_str,
                "events": [],
                "new_offset": file_size,
                "inode": inode,
                "mtime_ns": mtime_ns,
                "size": file_size,
                "lines_read": 0,
                "rejected_lines": 0,
                "parse_warnings": warnings,
                "context_session_id": "",
                "context_model": "",
            }
        fh.seek(eff_offset)

        while lines_read < eff_max_lines and bytes_scanned < eff_max_bytes:
            line_start_offset = cur_offset
            raw_line = fh.readline(eff_max_line_bytes + 1)
            if not raw_line:
                break

            # Enforce MAX_JSONL_LINE_BYTES BEFORE json.loads()
            body_len = len(raw_line.rstrip(b"\r\n"))
            hit_line_cap = (len(raw_line) > eff_max_line_bytes and not raw_line.endswith(b"\n")) or (
                body_len > eff_max_line_bytes
            )
            if hit_line_cap:
                drained_bytes = len(raw_line)
                ended_nl = raw_line.endswith(b"\n")
                while not ended_nl:
                    chunk = fh.readline(65536)
                    if not chunk:
                        break
                    drained_bytes += len(chunk)
                    if chunk.endswith(b"\n"):
                        ended_nl = True
                    if bytes_scanned + drained_bytes >= eff_max_bytes:
                        break
                bytes_scanned += drained_bytes
                cur_offset += drained_bytes
                lines_read += 1
                rejected_lines += 1
                warnings.append(
                    _make_warning(
                        tool=tool_name,
                        code="line_too_large",
                        message=(
                            f"Rejected oversized line {lines_read} in {real_path.name} "
                            f"(exceeded max_line_bytes={eff_max_line_bytes}) before json.loads()"
                        ),
                        path=real_path_str,
                        line=lines_read,
                    )
                )
                continue

            if bytes_scanned + len(raw_line) > eff_max_bytes:
                warnings.append(
                    _make_warning(
                        tool=tool_name,
                        code="max_file_bytes_reached",
                        message=f"Stopped reading {real_path.name} at max_file_bytes={eff_max_bytes}",
                        path=real_path_str,
                        line=lines_read + 1,
                    )
                )
                break

            if b"\x00" in raw_line:
                warnings.append(
                    _make_warning(
                        tool=tool_name,
                        code="binary_content_skipped",
                        message=f"Skipped binary NUL bytes in {real_path.name}",
                        path=real_path_str,
                        line=lines_read + 1,
                    )
                )
                break

            # Partial trailing line without newline at EOF
            is_eof_partial = (not raw_line.endswith(b"\n")) and (cur_offset + len(raw_line) >= file_size)
            bytes_scanned += len(raw_line)
            line_no = lines_read + 1

            if not raw_line.strip():
                cur_offset += len(raw_line)
                lines_read += 1
                continue

            try:
                text = raw_line.decode("utf-8", errors="strict")
            except UnicodeDecodeError:
                if is_eof_partial:
                    break
                cur_offset += len(raw_line)
                lines_read += 1
                rejected_lines += 1
                warnings.append(
                    _make_warning(
                        tool=tool_name,
                        code="invalid_utf8",
                        message=f"Skipped invalid UTF-8 line {line_no} in {real_path.name}",
                        path=real_path_str,
                        line=line_no,
                    )
                )
                continue

            try:
                obj = json.loads(text)
            except json.JSONDecodeError:
                if is_eof_partial:
                    break
                cur_offset += len(raw_line)
                lines_read += 1
                rejected_lines += 1
                warnings.append(
                    _make_warning(
                        tool=tool_name,
                        code="invalid_json",
                        message=f"Skipped malformed JSON on line {line_no} of {real_path.name}",
                        path=real_path_str,
                        line=line_no,
                    )
                )
                continue

            cur_offset += len(raw_line)
            lines_read += 1

            if not isinstance(obj, dict):
                rejected_lines += 1
                warnings.append(
                    _make_warning(
                        tool=tool_name,
                        code="non_object_json",
                        message=f"Skipped non-object JSON entry on line {line_no} of {real_path.name}",
                        path=real_path_str,
                        line=line_no,
                    )
                )
                continue

            try:
                _count, projected_list = _project_otlp_payload(obj, default_tool_name=tool_name)
            except ValueError as exc:
                rejected_lines += 1
                warnings.append(
                    _make_warning(
                        tool=tool_name,
                        code="invalid_otlp_record",
                        message=f"Rejected OTLP record on line {line_no} of {real_path.name}: {exc}",
                        path=real_path_str,
                        line=line_no,
                    )
                )
                continue

            base_fp = _line_fingerprint(tool_name, real_path_str, line_start_offset, raw_line.rstrip(b"\r\n"))
            for sub_idx, proj in enumerate(projected_list):
                _ts_iso, ts_epoch = _parse_timestamp_fields(proj.get("timestamp_utc"))
                ev_fp = base_fp if sub_idx == 0 else f"{base_fp}#{sub_idx}"
                events.append({
                    **proj,
                    "tool": proj["tool_name"] or tool_name,
                    "model_family": cns_finops._normalize_model_family(proj["model"] or proj["tool_name"] or tool_name),
                    "cache_creation_tokens": proj["cache_write_tokens"],
                    "tokens": (
                        proj["input_tokens"]
                        + proj["output_tokens"]
                        + proj["cache_read_tokens"]
                        + proj["cache_write_tokens"]
                    ),
                    "wall_seconds": round(proj["duration_ms"] / 1000.0, 6),
                    "timestamp": proj["timestamp_utc"],
                    "ts_epoch": ts_epoch,
                    "line_number": line_no,
                    "byte_offset": line_start_offset,
                    "source_fingerprint": ev_fp,
                })

        if lines_read >= eff_max_lines and cur_offset < file_size:
            warnings.append(
                _make_warning(
                    tool=tool_name,
                    code="max_lines_reached",
                    message=f"Stopped reading {real_path.name} at max_lines_per_file={eff_max_lines}",
                    path=real_path_str,
                    line=lines_read + 1,
                )
            )

    return {
        "tool": tool_name,
        "path": real_path_str,
        "events": events,
        "new_offset": cur_offset,
        "inode": inode,
        "mtime_ns": mtime_ns,
        "size": file_size,
        "lines_read": lines_read,
        "rejected_lines": rejected_lines,
        "parse_warnings": warnings,
        "context_session_id": "",
        "context_model": "",
    }


def _cap_warnings(
    warnings: list[dict[str, Any]],
    *,
    limit: int,
    tool: str,
    path: str | None = None,
    raw_total: int | None = None,
) -> list[dict[str, Any]]:
    """Bound warning lists while preserving at least one sample of every distinct warning code."""
    effective_total = max(len(warnings), int(raw_total)) if raw_total is not None else len(warnings)
    if len(warnings) <= limit and effective_total <= len(warnings):
        return warnings
    kept: list[dict[str, Any]] = []
    seen_codes: set[str] = set()
    overflow: list[dict[str, Any]] = []
    for w in warnings:
        code = str(w.get("code") or "")
        if code == "warnings_truncated":
            continue
        if code not in seen_codes:
            seen_codes.add(code)
            kept.append(w)
        else:
            overflow.append(w)
    budget = max(0, limit - len(kept))
    if budget > 0:
        kept.extend(overflow[:budget])
    suppressed = max(0, effective_total - len(kept))
    if suppressed > 0:
        kept.append(
            _make_warning(
                tool=tool,
                code="warnings_truncated",
                message=f"Suppressed {suppressed} additional repetitive warning(s) to keep output bounded.",
                path=path,
            )
        )
    return kept


def _record_otlp_events_to_ledger(
    repo_root: Path,
    projected_events: Sequence[dict[str, Any]],
    *,
    runner: str,
    now_epoch: float | None = None,
) -> int:
    if not projected_events:
        return 0
    pricing_table = cns_finops.load_pricing_table(repo_root)
    attr_index = _build_session_attribution_index(repo_root)
    ref_epoch = float(now_epoch) if now_epoch is not None else time.time()
    recorded = 0
    pending_batch: list[dict[str, Any]] = []
    cw_extras: list[tuple[dict[str, Any], int]] = []
    for ev in projected_events:
        eff_tool = str(ev.get("tool_name") or ev.get("tool") or "antigravity").strip()
        eff_model = str(ev.get("model") or "").strip()
        in_tok = cns_finops._nonneg_int(ev.get("input_tokens"))
        out_tok = cns_finops._nonneg_int(ev.get("output_tokens"))
        cr_tok = cns_finops._nonneg_int(ev.get("cache_read_tokens"))
        cw_tok = cns_finops._nonneg_int(ev.get("cache_write_tokens"))
        total_tok = in_tok + out_tok + cr_tok + cw_tok
        acus_val = cns_finops._nonneg_float(ev.get("acus"))
        est = cns_finops.estimate_event_cost(
            repo_root,
            model=eff_model,
            tool=eff_tool,
            input_tokens=in_tok,
            output_tokens=out_tok,
            cache_read_tokens=cr_tok,
            cache_creation_tokens=cw_tok,
            total_tokens=total_tok,
            acus=acus_val,
            pricing_table=pricing_table,
            now_epoch=ref_epoch,
        )
        _ts_iso, ev_ts = _parse_timestamp_fields(ev.get("timestamp_utc") or ev.get("timestamp"))
        eff_ts = float(ev_ts) if ev_ts is not None else ref_epoch
        wall_s = round(cns_finops._nonneg_float(ev.get("duration_ms")) / 1000.0, 6)
        fp = str(ev.get("source_fingerprint") or "").strip()
        ev_sid = str(ev.get("session_id") or "")
        card_uid, stage, actor, claim_epoch, _amb_warn = _resolve_session_attribution(
            ev_sid,
            attr_index,
            ts_epoch=eff_ts,
            tool=eff_tool,
            now_epoch=ref_epoch,
        )
        ev_cost_raw = est.get("cost_usd")
        ev_cost = float(ev_cost_raw) if ev_cost_raw is not None else None
        ev_unpriced = bool(est.get("unpriced")) or (ev_cost is None)
        spec = {
            "kind": "usage",
            "card_uid": card_uid,
            "tokens": total_tok,
            "cost_usd": ev_cost,
            "unpriced": ev_unpriced,
            "actor": actor,
            "now_epoch": eff_ts,
            "tool": eff_tool,
            "model": eff_model,
            "model_family": cns_finops._normalize_model_family(eff_model or eff_tool),
            "runner": runner,
            "wall_seconds": wall_s,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "cache_read_tokens": cr_tok,
            "cost_source": str(est["cost_source"]),
            "stage": stage,
            "session_id": ev_sid,
            "claim_epoch": claim_epoch,
            "attempt_outcome": "active",
            "source_fingerprint": fp,
            "acus": acus_val,
        }
        pending_batch.append(spec)
        if cw_tok > 0:
            cw_extras.append((spec, cw_tok))
        recorded += 1
    if pending_batch:
        inserted = cns_device.record_usage_events_batch(repo_root, pending_batch)
        if cw_extras and inserted:
            _attach_cache_write_tokens_to_storage(repo_root, inserted, cw_extras)
    return recorded


def ingest_otlp_jsonl(
    repo_root: Path | str,
    paths: Sequence[Path | str] | Path | str | None = None,
    *,
    allowed_root: Path | str | None = None,
    tool_name: str = "antigravity",
    roll_into_ledger: bool = False,
    dry_run: bool = False,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    max_lines_per_file: int = DEFAULT_MAX_LINES_PER_FILE,
    max_line_bytes: int = MAX_JSONL_LINE_BYTES,
    now_epoch: float | None = None,
) -> dict[str, Any]:
    """Opt-in bounded OTLP JSONL file ingestion projecting strictly allowlisted metrics."""
    root = Path(repo_root).expanduser().resolve()
    sink_path = otlp_ingest_path(root)
    sink_real = Path(os.path.realpath(str(sink_path)))

    raw_inputs: list[Path] = []
    if paths is None:
        raw_inputs = []
    elif isinstance(paths, (str, Path)):
        raw_inputs = [Path(paths)]
    else:
        raw_inputs = [Path(p) for p in paths]

    candidate_files: list[tuple[Path, Path | None]] = []
    warnings: list[dict[str, Any]] = []
    eff_allowed = Path(allowed_root) if allowed_root is not None else None

    for raw_item in raw_inputs:
        item = raw_item.expanduser()
        if item.is_symlink():
            warnings.append(
                _make_warning(
                    tool=tool_name,
                    code="symlink_rejected",
                    message=f"Rejected symlinked OTLP input: {item.name}",
                    path=str(item),
                )
            )
            continue
        if item.is_dir():
            dir_allowed = eff_allowed if eff_allowed is not None else item
            disc, disc_warns = _discover_tool_files(tool_name, [item])
            warnings.extend(disc_warns)
            for real_f, disc_root in disc:
                if eff_allowed is not None:
                    ok, _, reason = _validate_contained_path(real_f, eff_allowed)
                    if not ok:
                        warnings.append(
                            _make_warning(
                                tool=tool_name,
                                code="symlink_rejected",
                                message=f"Rejected OTLP file ({reason}): {real_f.name}",
                                path=str(real_f),
                            )
                        )
                        continue
                candidate_files.append((real_f, dir_allowed))
        else:
            candidate_files.append((item, eff_allowed))

    all_projected: list[dict[str, Any]] = []
    ledger_pending: list[dict[str, Any]] = []
    lines_to_append: list[str] = []
    skipped_duplicates = 0
    rejected_lines = 0
    files_scanned = 0

    with ingest_state_lock(root):
        state = load_ingest_state(root)
        state_files: dict[str, dict[str, Any]] = dict(state.get("files") or {})
        known_fps = _known_fingerprints(root)
        state_dirty = False

        for cand_path, cand_root in candidate_files:
            if cand_path.is_symlink():
                warnings.append(
                    _make_warning(
                        tool=tool_name,
                        code="symlink_rejected",
                        message=f"Rejected symlinked OTLP file: {cand_path.name}",
                        path=str(cand_path),
                    )
                )
                continue
            if cand_root is not None:
                ok, real_f, reason = _validate_contained_path(cand_path, cand_root)
                if not ok or real_f is None:
                    warnings.append(
                        _make_warning(
                            tool=tool_name,
                            code="symlink_rejected",
                            message=f"Rejected OTLP file ({reason}): {cand_path.name}",
                            path=str(cand_path),
                        )
                    )
                    continue
            else:
                real_f = Path(os.path.realpath(str(cand_path)))
                if not real_f.is_file():
                    continue

            files_scanned += 1
            file_key = f"otlp:{real_f}"
            prev = state_files.get(file_key) if isinstance(state_files.get(file_key), dict) else {}
            try:
                st = real_f.stat()
            except OSError:
                continue

            prev_inode = cns_finops._nonneg_int(prev.get("inode"))
            prev_offset = cns_finops._nonneg_int(prev.get("offset"))
            prev_mtime_ns = cns_finops._nonneg_int(prev.get("mtime_ns"))
            prev_hashes = [str(h) for h in (prev.get("cursor_hashes") or []) if isinstance(h, str)]
            prev_hash_set = set(prev_hashes)
            cur_inode = int(st.st_ino)
            cur_size = int(st.st_size)
            cur_mtime_ns = int(st.st_mtime_ns)

            start_offset = prev_offset if (prev and prev_inode == cur_inode and cur_size >= prev_offset) else 0
            if prev and prev_inode == cur_inode and cur_size == start_offset and prev_mtime_ns == cur_mtime_ns:
                continue

            parsed = parse_otlp_jsonl(
                real_f,
                offset=start_offset,
                max_file_bytes=max_file_bytes,
                max_lines_per_file=max_lines_per_file,
                max_line_bytes=max_line_bytes,
                allowed_root=cand_root,
                tool_name=tool_name,
            )
            warnings.extend(parsed["parse_warnings"])
            rejected_lines += int(parsed.get("rejected_lines") or 0)

            new_hashes = list(prev_hashes)
            for ev in parsed["events"]:
                fp = str(ev.get("source_fingerprint") or "").strip()
                if fp and (fp in prev_hash_set or fp in known_fps):
                    skipped_duplicates += 1
                    continue

                strict_rec = {k: ev[k] for k in ALLOWLISTED_OTLP_FIELDS}
                all_projected.append(strict_rec)
                if real_f != sink_real:
                    lines_to_append.append(json.dumps(strict_rec, sort_keys=True, separators=(",", ":")))
                ledger_pending.append({**strict_rec, "source_fingerprint": fp})

                if fp:
                    known_fps.add(fp)
                    prev_hash_set.add(fp)
                    new_hashes.append(fp)

            if not dry_run:
                next_rec = {
                    "inode": int(parsed["inode"] or cur_inode),
                    "offset": int(parsed["new_offset"]),
                    "mtime_ns": int(parsed["mtime_ns"] or cur_mtime_ns),
                    "cursor_hashes": new_hashes[-DEFAULT_MAX_CURSOR_HASHES:],
                    "session_id": "",
                    "model": "",
                }
                if state_files.get(file_key) != next_rec:
                    state_files[file_key] = next_rec
                    state_dirty = True

        if not dry_run and state_dirty:
            _save_ingest_state(root, {"version": 1, "files": state_files})

    if not dry_run and lines_to_append:
        with otlp_lock(root):
            _append_jsonl_0600_nofollow(sink_path, lines_to_append)

    if not dry_run and roll_into_ledger and ledger_pending:
        _record_otlp_events_to_ledger(
            root,
            ledger_pending,
            runner="otlp-jsonl",
            now_epoch=now_epoch,
        )

    return {
        "ingested_events": len(all_projected),
        "skipped_duplicates": skipped_duplicates,
        "rejected_lines": rejected_lines,
        "files_scanned": files_scanned,
        "records": all_projected,
        "otlp_ingest_path": str(sink_path),
        "warnings": warnings,
        "dry_run": bool(dry_run),
    }


def format_otlp_env_snippet(host: str, port: int, token: str) -> str:
    """Return a copy-ready shell snippet configuring OTLP HTTP/JSON export to the EOS loopback receiver."""
    clean_host = str(host or "127.0.0.1").strip().strip("[]")
    url_host = f"[{clean_host}]" if ":" in clean_host else clean_host
    endpoint = f"http://{url_host}:{int(port)}"
    return (
        f'export OTEL_EXPORTER_OTLP_ENDPOINT="{endpoint}"\n'
        f'export OTEL_EXPORTER_OTLP_PROTOCOL="http/json"\n'
        f'export OTEL_EXPORTER_OTLP_HEADERS="Authorization=Bearer {token}"'
    )


def _normalize_bind_host(host: str) -> str:
    clean = str(host or "").strip()
    if clean.startswith("[") and clean.endswith("]"):
        clean = clean[1:-1].strip()
    return clean


def _parse_content_length_header(raw_header: str | None) -> int | None:
    if raw_header is None:
        return None
    clean = str(raw_header).strip()
    if not clean or not clean.isdigit():
        return None
    return int(clean)


class OtlpLoopbackServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    """Pure-stdlib loopback-only OTLP HTTP/JSON receiver (127.0.0.1 / ::1)."""

    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        repo_root: Path | str,
        *,
        host: str = "127.0.0.1",
        port: int = 0,
        roll_into_ledger: bool = False,
        max_payload_bytes: int = OTLP_MAX_PAYLOAD_BYTES,
        max_spans_per_request: int = OTLP_MAX_SPANS_PER_REQUEST,
        rate_limit_per_sec: int = OTLP_RATE_LIMIT_PER_SEC,
        default_tool_name: str = "antigravity",
    ) -> None:
        clean_host = _normalize_bind_host(host)
        bind_is_loopback = clean_host.lower() in cns_site.LOOPBACK_HOSTS
        gate = evaluate_otlp_receiver_gate(
            bind_is_loopback=bind_is_loopback,
            bearer_token_valid=True,
            content_type_json=True,
            payload_within_limit=True,
            spans_within_limit=True,
            rate_ok=True,
        )
        if gate != "allow_ingest_metrics":
            raise ValueError(
                f"Refusing to bind OTLP receiver to non-loopback host {host!r} ({gate}); "
                "use 127.0.0.1 or ::1."
            )

        self.repo_root = Path(repo_root).expanduser().resolve()
        self.bind_host = clean_host
        self.roll_into_ledger = bool(roll_into_ledger)
        self.max_payload_bytes = max(1, int(max_payload_bytes))
        self.max_spans_per_request = max(1, int(max_spans_per_request))
        self.rate_limit_per_sec = max(1, int(rate_limit_per_sec))
        self.default_tool_name = str(default_tool_name or "antigravity").strip() or "antigravity"

        _ensure_eos_local_safe(self.repo_root)
        self.token = secrets.token_urlsafe(32)
        self.token_path = _write_secret_0600_nofollow(otlp_token_path(self.repo_root), self.token + "\n")
        self.ingest_path = otlp_ingest_path(self.repo_root)

        self._rate_lock = threading.Lock()
        self._rate_window: collections.deque[float] = collections.deque()
        self._seq_lock = threading.Lock()
        self._req_seq = 0
        self._thread: threading.Thread | None = None

        if ":" in clean_host:
            self.address_family = socket.AF_INET6
        else:
            self.address_family = socket.AF_INET

        handler_cls = self._build_handler()
        super().__init__((clean_host, int(port)), handler_cls)

    @property
    def host(self) -> str:
        return str(self.server_address[0])

    @property
    def port(self) -> int:
        return int(self.server_address[1])

    def env_snippet(self) -> str:
        return format_otlp_env_snippet(self.bind_host, self.port, self.token)

    def _next_req_id(self) -> int:
        with self._seq_lock:
            self._req_seq += 1
            return self._req_seq

    def _consume_rate_slot(self) -> bool:
        now = time.monotonic()
        with self._rate_lock:
            cutoff = now - 1.0
            while self._rate_window and self._rate_window[0] <= cutoff:
                self._rate_window.popleft()
            if len(self._rate_window) >= self.rate_limit_per_sec:
                return False
            self._rate_window.append(now)
            return True

    def start_background(self) -> "OtlpLoopbackServer":
        if self._thread is not None and self._thread.is_alive():
            return self
        self._thread = threading.Thread(
            target=self.serve_forever,
            kwargs={"poll_interval": 0.05},
            daemon=True,
            name="eos-otlp-loopback",
        )
        self._thread.start()
        return self

    def stop(self) -> None:
        try:
            self.shutdown()
        except Exception:  # noqa: BLE001
            pass
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=3.0)
        try:
            self.server_close()
        except Exception:  # noqa: BLE001
            pass

    def __enter__(self) -> "OtlpLoopbackServer":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.stop()

    def _build_handler(self) -> type[http.server.BaseHTTPRequestHandler]:
        srv = self

        class _OtlpHandler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args: Any) -> None:  # pragma: no cover
                return

            def _send_json(
                self,
                status: int,
                payload: dict[str, Any],
                *,
                extra_headers: dict[str, str] | None = None,
            ) -> None:
                body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("X-Frame-Options", "DENY")
                if status >= 400:
                    self.close_connection = True
                    self.send_header("Connection", "close")
                if extra_headers:
                    for hk, hv in extra_headers.items():
                        self.send_header(hk, hv)
                self.end_headers()
                self.wfile.write(body)
                self.wfile.flush()

            def _check_loopback_headers(self) -> bool:
                host_header = self.headers.get("Host") or ""
                if not cns_site.is_allowed_loopback_host(host_header):
                    self._send_json(
                        403,
                        {"error": "invalid_host", "message": "Non-loopback Host header refused."},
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
                    if not cns_site.is_allowed_loopback_origin(origin, expected_port=srv.port):
                        self._send_json(
                            403,
                            {"error": "invalid_origin", "message": "Cross-origin requests are refused."},
                        )
                        return False
                return True

            def _method_not_allowed(self) -> None:
                self._send_json(
                    405,
                    {"error": "method_not_allowed", "message": "Only POST /v1/traces or /v1/metrics is supported."},
                    extra_headers={"Allow": "POST"},
                )

            def do_GET(self) -> None:
                self._method_not_allowed()

            def do_HEAD(self) -> None:
                self._method_not_allowed()

            def do_PUT(self) -> None:
                self._method_not_allowed()

            def do_DELETE(self) -> None:
                self._method_not_allowed()

            def do_POST(self) -> None:
                if not self._check_loopback_headers():
                    return

                req_path = urllib.parse.urlsplit(self.path or "/").path or "/"
                if req_path not in OTLP_ALLOWED_PATHS:
                    self._send_json(
                        404,
                        {"error": "not_found", "message": "Only /v1/traces and /v1/metrics are accepted."},
                    )
                    return

                auth_hdr = self.headers.get("Authorization") or ""
                supplied_token = ""
                if len(auth_hdr) > 7 and auth_hdr[:7].lower() == "bearer ":
                    supplied_token = auth_hdr[7:].strip()
                bearer_ok = bool(supplied_token) and secrets.compare_digest(supplied_token, srv.token)

                raw_ctype = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
                ctype_json = raw_ctype == "application/json"

                raw_te = (self.headers.get("Transfer-Encoding") or "").strip().lower()
                is_chunked = "chunked" in [t.strip() for t in raw_te.split(",") if t.strip()]
                raw_ce = (self.headers.get("Content-Encoding") or "").strip().lower()
                raw_cl_hdr = self.headers.get("Content-Length")
                content_len = _parse_content_length_header(raw_cl_hdr)
                if not is_chunked and raw_cl_hdr is not None and content_len is None:
                    self._send_json(400, {"error": "invalid_content_length", "message": "Invalid Content-Length header."})
                    return

                payload_within_limit = is_chunked or (content_len is None) or (content_len <= srv.max_payload_bytes)
                pre_gate = evaluate_otlp_receiver_gate(
                    bind_is_loopback=True,
                    bearer_token_valid=bearer_ok,
                    content_type_json=ctype_json,
                    payload_within_limit=payload_within_limit,
                    spans_within_limit=True,
                    rate_ok=True,
                )
                if pre_gate == "deny_invalid_bearer_token":
                    self._send_json(
                        401,
                        {"error": "unauthorized", "message": "Missing or invalid Bearer token."},
                        extra_headers={"WWW-Authenticate": "Bearer"},
                    )
                    return
                if pre_gate == "deny_unsupported_media_type":
                    self._send_json(
                        415,
                        {"error": "unsupported_media_type", "message": "Only Content-Type: application/json is supported."},
                    )
                    return
                if pre_gate == "deny_payload_too_large":
                    self._send_json(
                        413,
                        {"error": "payload_too_large", "message": f"Payload exceeds {srv.max_payload_bytes} bytes."},
                    )
                    return

                if is_chunked:
                    chunks: list[bytes] = []
                    total_read = 0
                    try:
                        while True:
                            size_line = self.rfile.readline(128)
                            if not size_line or not size_line.endswith(b"\n"):
                                raise ValueError("Truncated chunked header")
                            size_tok = size_line.split(b";", 1)[0].strip()
                            chunk_size = int(size_tok, 16)
                            if chunk_size < 0:
                                raise ValueError("Negative chunk size")
                            if chunk_size == 0:
                                while True:
                                    trailer = self.rfile.readline(256)
                                    if not trailer or trailer in (b"\r\n", b"\n"):
                                        break
                                break
                            total_read += chunk_size
                            if total_read > srv.max_payload_bytes:
                                self._send_json(
                                    413,
                                    {"error": "payload_too_large", "message": f"Payload exceeds {srv.max_payload_bytes} bytes."},
                                )
                                return
                            chunk_data = self.rfile.read(chunk_size)
                            if len(chunk_data) != chunk_size:
                                raise ValueError("Truncated chunk body")
                            chunks.append(chunk_data)
                            crlf = self.rfile.readline(8)
                            if crlf not in (b"\r\n", b"\n"):
                                raise ValueError("Missing chunk terminator")
                    except ValueError:
                        self._send_json(400, {"error": "invalid_chunked_body", "message": "Malformed Transfer-Encoding: chunked body."})
                        return
                    raw_body = b"".join(chunks)
                elif content_len is None:
                    raw_body = self.rfile.read(srv.max_payload_bytes + 1)
                else:
                    raw_body = self.rfile.read(min(content_len, srv.max_payload_bytes + 1))

                if len(raw_body) > srv.max_payload_bytes:
                    self._send_json(
                        413,
                        {"error": "payload_too_large", "message": f"Payload exceeds {srv.max_payload_bytes} bytes."},
                    )
                    return

                if raw_ce in ("gzip", "x-gzip", "deflate"):
                    try:
                        wbits = (16 + zlib.MAX_WBITS) if raw_ce in ("gzip", "x-gzip") else zlib.MAX_WBITS
                        decomp = zlib.decompressobj(wbits)
                        decompressed = decomp.decompress(raw_body, srv.max_payload_bytes + 1)
                        if len(decompressed) > srv.max_payload_bytes or decomp.unconsumed_tail:
                            self._send_json(
                                413,
                                {"error": "payload_too_large", "message": f"Decompressed payload exceeds {srv.max_payload_bytes} bytes."},
                            )
                            return
                        raw_body = decompressed + decomp.flush()
                        if len(raw_body) > srv.max_payload_bytes:
                            self._send_json(
                                413,
                                {"error": "payload_too_large", "message": f"Decompressed payload exceeds {srv.max_payload_bytes} bytes."},
                            )
                            return
                    except (zlib.error, EOFError, OSError):
                        self._send_json(400, {"error": "invalid_compressed_body", "message": f"Invalid {raw_ce} Content-Encoding payload."})
                        return
                elif raw_ce and raw_ce != "identity":
                    self._send_json(415, {"error": "unsupported_content_encoding", "message": f"Unsupported Content-Encoding: {raw_ce}"})
                    return

                try:
                    decoded = raw_body.decode("utf-8", errors="strict")
                    payload_obj = json.loads(decoded)
                except (UnicodeDecodeError, json.JSONDecodeError):
                    self._send_json(400, {"error": "invalid_json", "message": "Request body must be valid UTF-8 JSON."})
                    return

                if not isinstance(payload_obj, dict):
                    self._send_json(400, {"error": "invalid_json", "message": "Request body must be a JSON object."})
                    return

                item_count, _items = _count_and_extract_otlp_items(
                    payload_obj,
                    default_tool_name=srv.default_tool_name,
                )
                spans_ok = item_count <= srv.max_spans_per_request
                rate_ok = srv._consume_rate_slot() if spans_ok else True

                final_gate = evaluate_otlp_receiver_gate(
                    bind_is_loopback=True,
                    bearer_token_valid=True,
                    content_type_json=True,
                    payload_within_limit=True,
                    spans_within_limit=spans_ok,
                    rate_ok=rate_ok,
                )
                if final_gate == "deny_span_limit_exceeded":
                    self._send_json(
                        422,
                        {
                            "error": "span_limit_exceeded",
                            "message": f"Request has {item_count} items (limit {srv.max_spans_per_request}).",
                        },
                    )
                    return
                if final_gate == "deny_rate_limited":
                    self._send_json(
                        429,
                        {"error": "rate_limited", "message": f"Exceeded {srv.rate_limit_per_sec} req/s rate limit."},
                        extra_headers={"Retry-After": "1"},
                    )
                    return

                try:
                    _cnt, projected = _project_otlp_payload(
                        payload_obj,
                        default_tool_name=srv.default_tool_name,
                    )
                except ValueError as exc:
                    self._send_json(422, {"error": "invalid_otlp_record", "message": str(exc)})
                    return

                req_id = srv._next_req_id()
                lines = [json.dumps(rec, sort_keys=True, separators=(",", ":")) for rec in projected]
                if lines:
                    with otlp_lock(srv.repo_root):
                        _append_jsonl_0600_nofollow(srv.ingest_path, lines)

                if srv.roll_into_ledger and projected:
                    ledger_batch = [
                        {
                            **rec,
                            "source_fingerprint": f"otlp-http:{req_id}:{idx}:{hashlib.sha256(lines[idx].encode('utf-8')).hexdigest()[:16]}",
                        }
                        for idx, rec in enumerate(projected)
                    ]
                    _record_otlp_events_to_ledger(
                        srv.repo_root,
                        ledger_batch,
                        runner="otlp-loopback",
                    )

                self._send_json(
                    200,
                    {"ok": True, "ingested": len(projected), "partialSuccess": {}},
                )

        return _OtlpHandler


def start_otlp_receiver(
    repo_root: Path | str,
    *,
    host: str = "127.0.0.1",
    port: int = 0,
    roll_into_ledger: bool = False,
    max_payload_bytes: int = OTLP_MAX_PAYLOAD_BYTES,
    max_spans_per_request: int = OTLP_MAX_SPANS_PER_REQUEST,
    rate_limit_per_sec: int = OTLP_RATE_LIMIT_PER_SEC,
    default_tool_name: str = "antigravity",
) -> OtlpLoopbackServer:
    """Create and start a background loopback OTLP HTTP/JSON receiver."""
    srv = OtlpLoopbackServer(
        repo_root,
        host=host,
        port=port,
        roll_into_ledger=roll_into_ledger,
        max_payload_bytes=max_payload_bytes,
        max_spans_per_request=max_spans_per_request,
        rate_limit_per_sec=rate_limit_per_sec,
        default_tool_name=default_tool_name,
    )
    return srv.start_background()


def run_otlp_receiver(
    repo_root: Path | str,
    *,
    host: str = "127.0.0.1",
    port: int = 4318,
    roll_into_ledger: bool = False,
    json_status: bool = False,
    serve: bool = True,
) -> dict[str, Any]:
    """Run (or print startup status for) the EOS loopback OTLP receiver."""
    srv = OtlpLoopbackServer(
        repo_root,
        host=host,
        port=port,
        roll_into_ledger=roll_into_ledger,
    )
    info = {
        "ok": True,
        "host": srv.bind_host,
        "port": srv.port,
        "endpoint": f"http://{f'[{srv.bind_host}]' if ':' in srv.bind_host else srv.bind_host}:{srv.port}",
        "token_path": str(srv.token_path),
        "ingest_path": str(srv.ingest_path),
        "env_snippet": srv.env_snippet(),
        "roll_into_ledger": srv.roll_into_ledger,
    }
    if not serve:
        srv.server_close()
        return info
    if json_status:
        print(json.dumps({k: v for k, v in info.items() if k != "env_snippet"}, sort_keys=True), flush=True)
    else:
        print(f"EOS OTLP loopback receiver listening on {info['endpoint']}", flush=True)
        print(f"Token stored (0600): {info['token_path']}", flush=True)
        print(info["env_snippet"], flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:  # pragma: no cover
        pass
    finally:
        srv.server_close()
    return info


_OPENCODE_COL_ALIASES: dict[str, tuple[str, ...]] = {
    "row_id": ("id",),
    "session_id": ("session_id", "sessionid", "conversation_id"),
    "model": ("model_id", "modelid", "model"),
    "provider": ("provider_id", "providerid", "provider"),
    "input_tokens": ("input_tokens", "tokens_input", "prompt_tokens"),
    "output_tokens": ("output_tokens", "tokens_output", "completion_tokens"),
    "cache_read_tokens": ("cache_read_tokens", "tokens_cache_read", "cache_read_input_tokens", "cached_tokens"),
    "cache_write_tokens": ("cache_write_tokens", "tokens_cache_write", "cache_creation_input_tokens", "cache_creation_tokens"),
    "total_tokens": ("total_tokens", "tokens"),
    "cost_usd": ("cost_usd", "cost"),
    "duration_ms": ("duration_ms", "wall_ms"),
    "timestamp": ("created_at", "time_created", "timestamp", "ts", "updated_at"),
    "data": ("data", "payload"),
}


def _extract_opencode_data_fields(raw_data: Any) -> dict[str, Any]:
    """Extract strictly allowlisted numeric/model/timestamp fields from OpenCode JSON ``data`` column."""
    if not isinstance(raw_data, (str, bytes, bytearray)):
        return {}
    if isinstance(raw_data, (bytes, bytearray)):
        raw_str = raw_data.decode("utf-8", errors="ignore").strip()
    else:
        raw_str = raw_data.strip()
    if not raw_str or not raw_str.startswith("{") or len(raw_str) > MAX_JSONL_LINE_BYTES:
        return {}
    try:
        obj = json.loads(raw_str)
    except json.JSONDecodeError:
        return {}
    if not isinstance(obj, dict):
        return {}
    tokens = obj.get("tokens") if isinstance(obj.get("tokens"), dict) else {}
    cache = tokens.get("cache") if isinstance(tokens.get("cache"), dict) else {}
    time_obj = obj.get("time") if isinstance(obj.get("time"), dict) else {}
    out: dict[str, Any] = {}
    if tokens:
        if "input" in tokens:
            out["input_tokens"] = tokens.get("input")
        if "output" in tokens:
            out["output_tokens"] = tokens.get("output")
        if "total" in tokens:
            out["total_tokens"] = tokens.get("total")
        if "read" in cache:
            out["cache_read_tokens"] = cache.get("read")
        if "write" in cache:
            out["cache_write_tokens"] = cache.get("write")
    for k_src, k_dst in (
        ("modelID", "model"),
        ("model_id", "model"),
        ("model", "model"),
        ("providerID", "provider"),
        ("provider_id", "provider"),
        ("provider", "provider"),
        ("sessionID", "session_id"),
        ("session_id", "session_id"),
        ("cost", "cost_usd"),
        ("cost_usd", "cost_usd"),
    ):
        if k_dst not in out and obj.get(k_src) is not None:
            out[k_dst] = obj.get(k_src)
    if time_obj:
        if time_obj.get("created") is not None:
            out["timestamp"] = time_obj.get("created")
        if time_obj.get("completed") is not None and time_obj.get("created") is not None:
            c_num = _otlp_nonneg_float(time_obj.get("created"))
            e_num = _otlp_nonneg_float(time_obj.get("completed"))
            if c_num is not None and e_num is not None and e_num >= c_num:
                out["duration_ms"] = e_num - c_num
    return out


def _quote_sqlite_ident(name: str) -> str:
    return '"' + str(name).replace('"', '""') + '"'


def _discover_opencode_dbs(
    roots: Sequence[Path],
    *,
    max_files: int = DEFAULT_MAX_FILES_PER_TOOL,
    max_depth: int = 6,
) -> tuple[list[tuple[Path, Path]], list[dict[str, Any]]]:
    """Discover bounded OpenCode SQLite files inside ``roots`` with symlink & containment validation."""
    found: list[tuple[Path, Path]] = []
    seen_real: set[Path] = set()
    warnings: list[dict[str, Any]] = []

    for raw_root in roots:
        root = Path(raw_root).expanduser()
        try:
            st_root = os.stat(str(root))
            if not stat.S_ISDIR(st_root.st_mode):
                continue
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError as exc:
            warnings.append(
                _make_warning(
                    tool="opencode",
                    code="unreadable_root",
                    message=f"Cannot access opencode root {root.name}: {exc.strerror or exc}",
                    path=str(root),
                )
            )
            continue
        real_root = Path(os.path.realpath(str(root)))

        def _on_oc_walk_error(exc: OSError, *, _root: Path = root) -> None:
            bad_path = str(getattr(exc, "filename", None) or _root)
            warnings.append(
                _make_warning(
                    tool="opencode",
                    code="unreadable_root",
                    message=f"Cannot traverse opencode directory {Path(bad_path).name}: {exc.strerror or exc}",
                    path=bad_path,
                )
            )

        for dirpath_str, dirnames, filenames in os.walk(str(root), topdown=True, followlinks=False, onerror=_on_oc_walk_error):
            dirpath = Path(dirpath_str)
            try:
                rel_parts = dirpath.relative_to(root).parts
            except ValueError:
                dirnames[:] = []
                continue
            if len(rel_parts) > max_depth or not _is_within_real_root(dirpath, real_root):
                dirnames[:] = []
                continue

            kept_dirs: list[str] = []
            for dname in sorted(dirnames):
                sub = dirpath / dname
                if sub.is_symlink():
                    if not _is_within_real_root(sub, real_root):
                        warnings.append(
                            _make_warning(
                                tool="opencode",
                                code="symlink_rejected",
                                message=f"Rejected directory symlink escaping allowed opencode root: {dname}",
                                path=str(sub),
                            )
                        )
                    continue
                kept_dirs.append(dname)
            dirnames[:] = kept_dirs

            for fname in sorted(filenames):
                cand = dirpath / fname
                if cand.is_symlink():
                    warnings.append(
                        _make_warning(
                            tool="opencode",
                            code="symlink_rejected",
                            message=f"Rejected symlinked opencode database: {fname}",
                            path=str(cand),
                        )
                    )
                    continue
                if cand.suffix.lower() not in OPENCODE_DB_SUFFIXES:
                    continue
                ok, real_cand, reason = _validate_contained_path(cand, root)
                if not ok or real_cand is None:
                    warnings.append(
                        _make_warning(
                            tool="opencode",
                            code="symlink_rejected",
                            message=f"Rejected opencode file ({reason}): {fname}",
                            path=str(cand),
                        )
                    )
                    continue
                if real_cand in seen_real:
                    continue
                seen_real.add(real_cand)
                found.append((real_cand, root))
                if len(found) >= max_files:
                    return found, warnings
    return found, warnings


def ingest_opencode_sqlite(
    db_path: Path | str,
    *,
    repo_root: Path | str,
    allowed_root: Path | str | None = None,
    limit: int = 5000,
    dry_run: bool = False,
    roll_into_ledger: bool = True,
    now_epoch: float | None = None,
    since_rowid: int | dict[str, int] | None = None,
    use_cursor: bool = False,
    _state_files: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Isolated read-only SQLite helper for OpenCode usage rows (strict metric-only allowlist)."""
    if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
        raise ValueError("limit must be a positive integer.")
    eff_limit = min(int(limit), 50_000)

    root = Path(repo_root).expanduser().resolve()
    target = Path(db_path)
    warnings: list[dict[str, Any]] = []

    if target.is_symlink():
        warnings.append(
            _make_warning(
                tool="opencode",
                code="symlink_rejected",
                message=f"Rejected symlinked OpenCode SQLite database: {target.name}",
                path=str(target),
            )
        )
        return {
            "tool": "opencode",
            "path": str(target),
            "events": [],
            "ingested_events": 0,
            "skipped_duplicates": 0,
            "parse_warnings": warnings,
            "warnings": warnings,
        }

    if allowed_root is not None:
        ok, real_db, reason = _validate_contained_path(target, Path(allowed_root))
        if not ok or real_db is None:
            warnings.append(
                _make_warning(
                    tool="opencode",
                    code="symlink_rejected",
                    message=f"Rejected OpenCode SQLite database ({reason}): {target.name}",
                    path=str(target),
                )
            )
            return {
                "tool": "opencode",
                "path": str(target),
                "events": [],
                "ingested_events": 0,
                "skipped_duplicates": 0,
                "parse_warnings": warnings,
                "warnings": warnings,
            }
    else:
        real_db = Path(os.path.realpath(str(target)))
        if not real_db.is_file():
            warnings.append(
                _make_warning(
                    tool="opencode",
                    code="missing_db",
                    message=f"OpenCode SQLite database not found: {target.name}",
                    path=str(target),
                )
            )
            return {
                "tool": "opencode",
                "path": str(real_db),
                "events": [],
                "ingested_events": 0,
                "skipped_duplicates": 0,
                "parse_warnings": warnings,
                "warnings": warnings,
            }

    escaped_db = str(real_db).replace("%", "%25").replace("?", "%3F").replace("#", "%23")
    uri = f"file:{escaped_db}?mode=ro"
    events: list[dict[str, Any]] = []
    state_key = f"opencode:{real_db}"
    persisted_rowids: dict[str, int] = {}
    if isinstance(since_rowid, dict):
        for k, v in since_rowid.items():
            if isinstance(v, int) and not isinstance(v, bool) and v >= 0:
                persisted_rowids[str(k)] = v
    elif use_cursor:
        st_files = _state_files
        if st_files is None:
            st_data = load_ingest_state(root)
            st_files = st_data.get("files") if isinstance(st_data.get("files"), dict) else {}
        prev_rec = st_files.get(state_key) if isinstance(st_files, dict) else None
        if isinstance(prev_rec, dict) and isinstance(prev_rec.get("table_rowids"), dict):
            for k, v in prev_rec["table_rowids"].items():
                if isinstance(v, int) and not isinstance(v, bool) and v >= 0:
                    persisted_rowids[str(k)] = v
    max_rowid_by_table: dict[str, int] = dict(persisted_rowids)

    conn: sqlite3.Connection | None = None
    try:
        conn = sqlite3.connect(uri, uri=True, timeout=5.0)
        if hasattr(conn, "enable_load_extension"):
            try:
                conn.enable_load_extension(False)
            except sqlite3.Error:
                pass
        conn.execute("PRAGMA query_only = ON;")

        tables = [
            str(r[0])
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
            if r and r[0]
        ]

        remaining = eff_limit
        for tbl in tables:
            if remaining <= 0:
                break
            col_rows = conn.execute(f"PRAGMA table_info({_quote_sqlite_ident(tbl)})").fetchall()
            actual_cols = {str(cr[1]).lower(): str(cr[1]) for cr in col_rows if len(cr) >= 2 and cr[1]}

            selected: dict[str, str] = {}
            for logical, candidates in _OPENCODE_COL_ALIASES.items():
                for cand in candidates:
                    if cand in actual_cols:
                        selected[logical] = actual_cols[cand]
                        break

            if not any(k in selected for k in ("input_tokens", "output_tokens", "total_tokens", "data")):
                continue

            select_cols: list[str] = ["rowid AS _eos_rowid"]
            col_order: list[str] = ["_eos_rowid"]
            for logical in (
                "row_id",
                "session_id",
                "model",
                "provider",
                "input_tokens",
                "output_tokens",
                "cache_read_tokens",
                "cache_write_tokens",
                "total_tokens",
                "cost_usd",
                "duration_ms",
                "timestamp",
                "data",
            ):
                if logical in selected:
                    select_cols.append(f"{_quote_sqlite_ident(selected[logical])} AS {_quote_sqlite_ident(logical)}")
                    col_order.append(logical)

            tbl_since = (
                int(since_rowid)
                if isinstance(since_rowid, int) and not isinstance(since_rowid, bool)
                else persisted_rowids.get(tbl, 0)
            )
            if tbl_since > 0:
                sql = (
                    f"SELECT {', '.join(select_cols)} FROM {_quote_sqlite_ident(tbl)} "
                    "WHERE rowid > ? ORDER BY rowid ASC LIMIT ?"
                )
                rows = conn.execute(sql, (tbl_since, remaining)).fetchall()
            else:
                sql = f"SELECT {', '.join(select_cols)} FROM {_quote_sqlite_ident(tbl)} ORDER BY rowid ASC LIMIT ?"
                rows = conn.execute(sql, (remaining,)).fetchall()
            remaining -= len(rows)

            for raw_row in rows:
                row_map = dict(zip(col_order, raw_row))
                raw_rowid_val = row_map.get("_eos_rowid")
                if isinstance(raw_rowid_val, int) and not isinstance(raw_rowid_val, bool):
                    max_rowid_by_table[tbl] = max(max_rowid_by_table.get(tbl, 0), raw_rowid_val)
                data_fields = _extract_opencode_data_fields(row_map.get("data")) if "data" in row_map else {}
                for k_df, v_df in data_fields.items():
                    if row_map.get(k_df) is None:
                        row_map[k_df] = v_df

                in_tok = _otlp_nonneg_int(row_map.get("input_tokens")) or 0
                out_tok = _otlp_nonneg_int(row_map.get("output_tokens")) or 0
                cr_tok = _otlp_nonneg_int(row_map.get("cache_read_tokens")) or 0
                cw_tok = _otlp_nonneg_int(row_map.get("cache_write_tokens")) or 0
                tot_tok = _otlp_nonneg_int(row_map.get("total_tokens"))
                if tot_tok is None or tot_tok < (in_tok + out_tok):
                    tot_tok = in_tok + out_tok + cr_tok + cw_tok

                if tot_tok == 0 and in_tok == 0 and out_tok == 0 and cr_tok == 0 and cw_tok == 0:
                    continue

                raw_model = str(row_map.get("model") or "").strip()
                raw_prov = str(row_map.get("provider") or "").strip()
                if raw_model and raw_prov and "/" not in raw_model:
                    eff_model = f"{raw_prov}/{raw_model}"
                else:
                    eff_model = raw_model or raw_prov

                dur_ms = _otlp_nonneg_float(row_map.get("duration_ms")) or 0.0
                explicit_cost = _otlp_nonneg_float(row_map.get("cost_usd"))
                ts_iso, ts_epoch = _parse_timestamp_fields(row_map.get("timestamp"))
                raw_sid = str(row_map.get("session_id") or "").strip()
                hashed_sid = _hash_session_id(raw_sid)
                row_key = str(row_map.get("row_id") or row_map.get("_eos_rowid") or "")
                fp_mat = f"opencode\n{real_db}\n{tbl}\n{row_key}".encode("utf-8")
                fp = f"sha256:{hashlib.sha256(fp_mat).hexdigest()}"

                events.append({
                    "schema_version": 1,
                    "tool": "opencode",
                    "tool_name": "opencode",
                    "model": eff_model,
                    "model_family": cns_finops._normalize_model_family(eff_model or "opencode"),
                    "input_tokens": in_tok,
                    "output_tokens": out_tok,
                    "cache_read_tokens": cr_tok,
                    "cache_write_tokens": cw_tok,
                    "cache_creation_tokens": cw_tok,
                    "tokens": tot_tok,
                    "duration_ms": round(dur_ms, 3),
                    "wall_seconds": round(dur_ms / 1000.0, 6),
                    "explicit_cost_usd": explicit_cost,
                    "acus": 0.0,
                    "timestamp": ts_iso,
                    "timestamp_utc": ts_iso or cns_finops._utc_iso(),
                    "ts_epoch": ts_epoch,
                    "session_id": hashed_sid,
                    "_raw_session_id": raw_sid,
                    "source_fingerprint": fp,
                })
    except sqlite3.Error as exc:
        warnings.append(
            _make_warning(
                tool="opencode",
                code="sqlite_error",
                message=f"Failed to read OpenCode SQLite database {real_db.name}: {exc}",
                path=str(real_db),
            )
        )
        events = []
    finally:
        if conn is not None:
            conn.close()

    ingested_events = 0
    skipped_duplicates = 0
    if not dry_run and roll_into_ledger and events:
        known_fps = _known_fingerprints(root)
        pricing_table = cns_finops.load_pricing_table(root)
        attr_index = _build_session_attribution_index(root)
        ref_epoch = float(now_epoch) if now_epoch is not None else time.time()
        oc_batch: list[dict[str, Any]] = []
        oc_cw_extras: list[tuple[dict[str, Any], int]] = []
        for ev in events:
            fp = str(ev["source_fingerprint"])
            if fp in known_fps:
                skipped_duplicates += 1
                continue
            ev_ts = ev["ts_epoch"] if ev["ts_epoch"] is not None else ref_epoch
            card_uid, stage, actor, claim_epoch, amb_warn = _resolve_session_attribution(
                ev.get("_raw_session_id") or "",
                attr_index,
                ts_epoch=float(ev_ts),
                tool="opencode",
                now_epoch=ref_epoch,
            )
            if amb_warn is not None:
                warnings.append(amb_warn)
            if ev["explicit_cost_usd"] is not None:
                ev_cost: float | None = float(ev["explicit_cost_usd"])
                ev_cost_source = "explicit"
                ev_unpriced = False
            else:
                est = cns_finops.estimate_event_cost(
                    root,
                    model=ev["model"],
                    tool="opencode",
                    input_tokens=ev["input_tokens"],
                    output_tokens=ev["output_tokens"],
                    cache_read_tokens=ev["cache_read_tokens"],
                    cache_creation_tokens=ev["cache_write_tokens"],
                    total_tokens=ev["tokens"],
                    pricing_table=pricing_table,
                    now_epoch=ref_epoch,
                )
                ev_cost_raw = est.get("cost_usd")
                ev_cost = float(ev_cost_raw) if ev_cost_raw is not None else None
                ev_unpriced = bool(est.get("unpriced")) or (ev_cost is None)
                ev_cost_source = str(est["cost_source"])
            spec = {
                "kind": "usage",
                "card_uid": card_uid,
                "tokens": ev["tokens"],
                "cost_usd": ev_cost,
                "unpriced": ev_unpriced,
                "actor": actor,
                "now_epoch": float(ev_ts),
                "tool": "opencode",
                "model": ev["model"],
                "model_family": ev["model_family"],
                "runner": "opencode-sqlite-ro",
                "wall_seconds": ev["wall_seconds"],
                "input_tokens": ev["input_tokens"],
                "output_tokens": ev["output_tokens"],
                "cache_read_tokens": ev["cache_read_tokens"],
                "cost_source": ev_cost_source,
                "stage": stage,
                "session_id": ev["session_id"],
                "claim_epoch": claim_epoch,
                "attempt_outcome": "active",
                "source_fingerprint": fp,
            }
            oc_batch.append(spec)
            cw_val = cns_finops._nonneg_int(ev.get("cache_write_tokens"))
            if cw_val > 0:
                oc_cw_extras.append((spec, cw_val))
            known_fps.add(fp)
            ingested_events += 1
        if oc_batch:
            inserted_oc = cns_device.record_usage_events_batch(root, oc_batch, now_epoch=now_epoch)
            if oc_cw_extras and inserted_oc:
                _attach_cache_write_tokens_to_storage(root, inserted_oc, oc_cw_extras)
    else:
        ingested_events = len(events)

    if not dry_run and use_cursor and max_rowid_by_table:
        if _state_files is not None:
            _state_files[state_key] = {"table_rowids": max_rowid_by_table}
        else:
            with ingest_state_lock(root):
                st_cur = load_ingest_state(root)
                st_files_map = dict(st_cur.get("files") or {})
                st_files_map[state_key] = {"table_rowids": max_rowid_by_table}
                _save_ingest_state(root, {"version": 1, "files": st_files_map})

    # Strip internal _raw_session_id before returning
    public_events = [
        {k: v for k, v in ev.items() if k != "_raw_session_id" and k != "explicit_cost_usd"}
        for ev in events
    ]
    new_since_rowid = max(max_rowid_by_table.values()) if max_rowid_by_table else 0
    return {
        "tool": "opencode",
        "path": str(real_db),
        "events": public_events,
        "ingested_events": ingested_events,
        "skipped_duplicates": skipped_duplicates,
        "max_rowid_by_table": max_rowid_by_table,
        "new_since_rowid": new_since_rowid,
        "parse_warnings": warnings,
        "warnings": warnings,
    }


def _attach_cache_write_tokens_to_storage(
    repo_root: Path,
    inserted_events: Sequence[dict[str, Any]],
    cw_extras: Sequence[tuple[dict[str, Any], int]],
) -> None:
    """Persist ``cache_write_tokens`` & ``cache_denom_tokens`` for newly inserted events when ``cw > 0``."""
    if not inserted_events or not cw_extras:
        return

    fp_to_cw: dict[str, int] = {}
    fallback_items: list[tuple[dict[str, Any], int]] = []
    for spec, cw in cw_extras:
        clean_cw = cns_finops._nonneg_int(cw)
        if clean_cw <= 0:
            continue
        fp = str(spec.get("source_fingerprint") or "").strip()
        if fp:
            fp_to_cw[fp] = clean_cw
        else:
            fallback_items.append((spec, clean_cw))
    if not fp_to_cw and not fallback_items:
        return

    inserted_fps = {
        str(ev.get("source_fingerprint") or "").strip()
        for ev in inserted_events
        if str(ev.get("source_fingerprint") or "").strip()
    }
    remaining_fps = {fp: cw for fp, cw in fp_to_cw.items() if fp in inserted_fps}
    remaining_fallback = list(fallback_items)

    with cns_device._usage_ledger_lock(repo_root):
        ledger = cns_device.load_usage_ledger(repo_root)
        events = ledger.get("events") or []
        changed = False
        for ev in reversed(events):
            if not isinstance(ev, dict):
                continue
            ev_fp = str(ev.get("source_fingerprint") or "").strip()
            cw_val: int | None = None
            if ev_fp and ev_fp in remaining_fps:
                cw_val = remaining_fps.pop(ev_fp)
            elif not ev_fp and remaining_fallback:
                for idx, (spec, cand_cw) in enumerate(remaining_fallback):
                    if (
                        ev.get("ts_epoch") == spec.get("now_epoch", ev.get("ts_epoch"))
                        and str(ev.get("card_uid") or "") == str(spec.get("card_uid") or "")
                        and str(ev.get("tool") or "") == str(spec.get("tool") or "")
                        and str(ev.get("model") or "") == str(spec.get("model") or "")
                        and str(ev.get("session_id") or "") == str(spec.get("session_id") or "")
                    ):
                        cw_val = cand_cw
                        remaining_fallback.pop(idx)
                        break
            if cw_val is not None and cw_val > 0:
                ev["cache_write_tokens"] = cw_val
                ev["cache_denom_tokens"] = cns_finops.compute_cache_hit_metrics(
                    str(ev.get("tool") or ""),
                    cns_finops._nonneg_int(ev.get("input_tokens")),
                    cns_finops._nonneg_int(ev.get("cache_read_tokens")),
                    cw_val,
                )["cache_denom_tokens"]
                changed = True
        if changed:
            cns_device._write_ledger_atomically(cns_device.usage_ledger_path(repo_root), ledger)

    # Also update finops_rollup.json if any newly inserted events with cw > 0 were pruned (>7d) immediately
    if remaining_fps or remaining_fallback:
        pruned_targets: list[tuple[dict[str, Any], int]] = []
        for ev in inserted_events:
            ev_fp = str(ev.get("source_fingerprint") or "").strip()
            if ev_fp and ev_fp in remaining_fps:
                pruned_targets.append((ev, remaining_fps.pop(ev_fp)))
            elif not ev_fp and remaining_fallback:
                for idx, (spec, cand_cw) in enumerate(remaining_fallback):
                    if (
                        str(ev.get("card_uid") or "") == str(spec.get("card_uid") or "")
                        and str(ev.get("tool") or "") == str(spec.get("tool") or "")
                        and str(ev.get("model") or "") == str(spec.get("model") or "")
                        and str(ev.get("session_id") or "") == str(spec.get("session_id") or "")
                    ):
                        pruned_targets.append((ev, cand_cw))
                        remaining_fallback.pop(idx)
                        break
        if pruned_targets and cns_finops.finops_rollup_path(repo_root).is_file():
            with cns_finops._finops_rollup_lock(repo_root):
                rollup = cns_finops.load_finops_rollup(repo_root)
                buckets = rollup.get("buckets") or {}
                archived_ids = set(rollup.get("archived_event_ids") or [])
                r_changed = False
                for ev, cw_val in pruned_targets:
                    ev_fp = str(ev.get("source_fingerprint") or "").strip()
                    if ev_fp and f"fp:{ev_fp}" not in archived_ids:
                        continue
                    b_key, _meta = cns_finops._bucket_key_for_event(ev)
                    bucket = buckets.get(b_key)
                    if not isinstance(bucket, dict):
                        continue
                    base_denom = cns_finops.compute_cache_hit_metrics(
                        str(ev.get("tool") or ""),
                        cns_finops._nonneg_int(ev.get("input_tokens")),
                        cns_finops._nonneg_int(ev.get("cache_read_tokens")),
                        0,
                    )["cache_denom_tokens"]
                    with_cw_denom = cns_finops.compute_cache_hit_metrics(
                        str(ev.get("tool") or ""),
                        cns_finops._nonneg_int(ev.get("input_tokens")),
                        cns_finops._nonneg_int(ev.get("cache_read_tokens")),
                        cw_val,
                    )["cache_denom_tokens"]
                    delta_denom = max(0, with_cw_denom - base_denom)
                    bucket["cache_write_tokens"] = cns_finops._nonneg_int(bucket.get("cache_write_tokens")) + cw_val
                    prev_denom = (
                        cns_finops._nonneg_int(bucket.get("cache_denom_tokens"))
                        if bucket.get("cache_denom_tokens") is not None
                        else cns_finops.compute_cache_hit_metrics(
                            str(bucket.get("tool") or ""),
                            cns_finops._nonneg_int(bucket.get("input_tokens")),
                            cns_finops._nonneg_int(bucket.get("cache_read_tokens")),
                            0,
                        )["cache_denom_tokens"]
                    )
                    bucket["cache_denom_tokens"] = prev_denom + delta_denom
                    r_changed = True
                if r_changed:
                    rollup["updated_at"] = cns_finops._utc_iso()
                    rollup["summary"] = {
                        "total_tokens": sum(cns_finops._nonneg_int(b.get("tokens")) for b in buckets.values()),
                        "cache_read_tokens": sum(cns_finops._nonneg_int(b.get("cache_read_tokens")) for b in buckets.values()),
                        "cache_write_tokens": sum(cns_finops._nonneg_int(b.get("cache_write_tokens")) for b in buckets.values()),
                        "cache_denom_tokens": sum(cns_finops._nonneg_int(b.get("cache_denom_tokens")) for b in buckets.values()),
                        "total_cost_usd": round(sum(cns_finops._nonneg_float(b.get("cost_usd")) for b in buckets.values()), 6),
                        "total_wall_seconds": round(sum(cns_finops._nonneg_float(b.get("wall_seconds")) for b in buckets.values()), 6),
                        "total_acus": round(sum(cns_finops._nonneg_float(b.get("acus")) for b in buckets.values()), 6),
                        "total_events": sum(cns_finops._nonneg_int(b.get("event_count")) for b in buckets.values()),
                        "unpriced_events": sum(cns_finops._nonneg_int(b.get("unpriced_events")) for b in buckets.values()),
                        "unpriced_tokens": sum(cns_finops._nonneg_int(b.get("unpriced_tokens")) for b in buckets.values()),
                    }
                    cns_finops._write_json_0600(cns_finops.finops_rollup_path(repo_root), rollup)


def _attach_acus_to_ledger_event(
    repo_root: Path,
    recorded_event: dict[str, Any],
    acus: float,
) -> None:
    if acus <= 0.0:
        return
    with cns_device._usage_ledger_lock(repo_root):
        ledger = cns_device.load_usage_ledger(repo_root)
        events = ledger.get("events") or []
        target_fp = str(recorded_event.get("source_fingerprint") or "").strip()
        updated = False
        for ev in reversed(events):
            if target_fp and str(ev.get("source_fingerprint") or "").strip() == target_fp:
                ev["acus"] = round(float(acus), 6)
                updated = True
                break
            if (
                not target_fp
                and ev.get("ts_epoch") == recorded_event.get("ts_epoch")
                and ev.get("card_uid") == recorded_event.get("card_uid")
                and ev.get("tool") == recorded_event.get("tool")
            ):
                ev["acus"] = round(float(acus), 6)
                updated = True
                break
        if updated:
            cns_device._write_ledger_atomically(cns_device.usage_ledger_path(repo_root), ledger)
    recorded_event["acus"] = round(float(acus), 6)
def _known_fingerprints(repo_root: Path) -> set[str]:
    known: set[str] = set()
    try:
        ledger = cns_device.load_usage_ledger(repo_root)
        for ev in ledger.get("events") or []:
            fp = str(ev.get("source_fingerprint") or "").strip()
            if fp:
                known.add(fp)
    except Exception:  # noqa: BLE001
        pass
    try:
        rollup = cns_finops.load_finops_rollup(repo_root)
        for item in rollup.get("archived_event_ids") or []:
            if isinstance(item, str) and item.startswith("fp:"):
                known.add(item[3:])
    except Exception:  # noqa: BLE001
        pass
    return known


def ingest_local_sessions(
    repo_root: Path | str,
    tools: Sequence[str] | str = SUPPORTED_INGEST_TOOLS,
    since_hours: float | None = None,
    search_roots: dict[str, Any] | None = None,
    dry_run: bool = False,
    *,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    max_lines_per_file: int = DEFAULT_MAX_LINES_PER_FILE,
    now_epoch: float | None = None,
    scope_roots: Sequence[Path | str] | None = None,
    repo_scoped: bool = True,
) -> dict[str, Any]:
    """Strictly opt-in bounded read-only ingestion of local session logs.

    Covers Claude Code, Codex, Antigravity (native ``transcript.jsonl`` + OTLP JSONL), and OpenCode
    (read-only SQLite) by default. When ``repo_scoped=True`` (default), Claude Code, Codex, and
    Antigravity sessions are scoped to ``repo_root`` (plus any extra ``scope_roots`` such as linked
    worktrees) so unrelated repositories do not pollute this repository's FinOps ledger.
    """
    root = Path(repo_root).expanduser().resolve()
    scope_root_list: list[Path] = [root]
    for extra_scope in scope_roots or ():
        if str(extra_scope or "").strip():
            scope_root_list.append(Path(extra_scope).expanduser())
    ref_epoch = float(now_epoch) if now_epoch is not None else time.time()
    if not math.isfinite(ref_epoch):
        raise ValueError("now_epoch must be finite.")

    cutoff_epoch: float | None = None
    if since_hours is not None:
        if isinstance(since_hours, bool) or not math.isfinite(float(since_hours)) or float(since_hours) <= 0.0:
            raise ValueError("since_hours must be a positive finite number.")
        cutoff_epoch = ref_epoch - (float(since_hours) * 3600.0)

    requested_tools = _normalize_tools_arg(tools)
    pricing_table = cns_finops.load_pricing_table(root)
    attr_index = _build_session_attribution_index(root)

    warnings: list[dict[str, Any]] = []
    pricing_warnings: list[str] = []
    seen_pricing_warnings: set[str] = set()
    seen_ambiguity_sids: set[str] = set()
    by_tool: dict[str, dict[str, Any]] = {}
    ingested_events = 0
    skipped_duplicates = 0
    files_scanned = 0

    with _ingest_state_lock(root):
        state = load_ingest_state(root)
        state_files: dict[str, dict[str, Any]] = dict(state.get("files") or {})
        known_fps = _known_fingerprints(root)
        state_dirty = False
        pending_ledger_events: list[dict[str, Any]] = []
        pending_cw_extras: list[tuple[dict[str, Any], int]] = []

        for tool_name in requested_tools:
            if tool_name in DEFERRED_INGEST_TOOLS:
                warn = _make_warning(
                    tool=tool_name,
                    code="deferred_tool",
                    message=(
                        f"Tool {tool_name!r} parser is explicitly deferred in EOS v1.5.0; "
                        "v1 supports 'claude' and 'codex' JSONL ingestion. "
                        f"Use explicit `eos usage record --tool {tool_name} ...` instead."
                    ),
                )
                warnings.append(warn)
                by_tool[tool_name] = {
                    "supported": False,
                    "deferred": True,
                    "files_scanned": 0,
                    "ingested_events": 0,
                    "skipped_duplicates": 0,
                    "tokens": 0,
                    "cost_usd": 0.0,
                    "warnings": 1,
                }
                continue

            if tool_name in EXPLICIT_ONLY_TOOLS:
                warn = _make_warning(
                    tool=tool_name,
                    code="explicit_only_tool",
                    message=(
                        f"Tool {tool_name!r} has no local session log; "
                        "use explicit `eos usage record --tool devin ...`."
                    ),
                )
                warnings.append(warn)
                by_tool[tool_name] = {
                    "supported": False,
                    "deferred": False,
                    "files_scanned": 0,
                    "ingested_events": 0,
                    "skipped_duplicates": 0,
                    "tokens": 0,
                    "cost_usd": 0.0,
                    "warnings": 1,
                }
                continue

            if tool_name not in SUPPORTED_INGEST_TOOLS:
                warn = _make_warning(
                    tool=tool_name,
                    code="unknown_tool",
                    message=(
                        f"Unsupported tool {tool_name!r}; supported tools are 'claude', 'codex', "
                        "'antigravity', 'opencode', or explicit `eos usage record`."
                    ),
                )
                warnings.append(warn)
                by_tool[tool_name] = {
                    "supported": False,
                    "deferred": False,
                    "files_scanned": 0,
                    "ingested_events": 0,
                    "skipped_duplicates": 0,
                    "tokens": 0,
                    "cost_usd": 0.0,
                    "warnings": 1,
                }
                continue

            tool_stats: dict[str, Any] = {
                "supported": True,
                "deferred": False,
                "files_scanned": 0,
                "ingested_events": 0,
                "skipped_duplicates": 0,
                "tokens": 0,
                "cost_usd": 0.0,
                "warnings": 0,
            }
            tool_roots = _resolve_tool_roots(tool_name, search_roots)
            if tool_name == "opencode":
                db_files, disc_warnings = _discover_opencode_dbs(tool_roots)
                if disc_warnings:
                    warnings.extend(disc_warnings)
                    tool_stats["warnings"] += len(disc_warnings)
                for real_db, allowed_root in db_files:
                    files_scanned += 1
                    tool_stats["files_scanned"] += 1
                    oc_res = ingest_opencode_sqlite(
                        real_db,
                        repo_root=root,
                        allowed_root=allowed_root,
                        dry_run=dry_run,
                        roll_into_ledger=False,
                        now_epoch=ref_epoch,
                        use_cursor=True,
                        _state_files=state_files,
                    )
                    if not dry_run and oc_res.get("max_rowid_by_table"):
                        state_dirty = True
                    if oc_res["parse_warnings"]:
                        warnings.extend(oc_res["parse_warnings"])
                        tool_stats["warnings"] += len(oc_res["parse_warnings"])
                    for ev in oc_res["events"]:
                        fp = str(ev.get("source_fingerprint") or "").strip()
                        if cutoff_epoch is not None:
                            ev_ep = ev.get("ts_epoch")
                            if ev_ep is not None and float(ev_ep) < cutoff_epoch:
                                continue
                        if fp and fp in known_fps:
                            skipped_duplicates += 1
                            tool_stats["skipped_duplicates"] += 1
                            continue
                        est = cns_finops.estimate_event_cost(
                            root,
                            model=str(ev.get("model") or ""),
                            tool="opencode",
                            input_tokens=cns_finops._nonneg_int(ev.get("input_tokens")),
                            output_tokens=cns_finops._nonneg_int(ev.get("output_tokens")),
                            cache_read_tokens=cns_finops._nonneg_int(ev.get("cache_read_tokens")),
                            cache_creation_tokens=cns_finops._nonneg_int(ev.get("cache_write_tokens")),
                            total_tokens=cns_finops._nonneg_int(ev.get("tokens")),
                            pricing_table=pricing_table,
                            now_epoch=ref_epoch,
                        )
                        for pw in est.get("pricing_warnings") or []:
                            if pw not in seen_pricing_warnings:
                                seen_pricing_warnings.add(pw)
                                pricing_warnings.append(pw)
                        ev_cost_raw = est.get("cost_usd")
                        ev_cost = float(ev_cost_raw) if ev_cost_raw is not None else None
                        ev_unpriced = bool(est.get("unpriced")) or (ev_cost is None)
                        ev_tokens = cns_finops._nonneg_int(ev.get("tokens"))
                        ev_ts = ev.get("ts_epoch") if ev.get("ts_epoch") is not None else ref_epoch
                        card_uid, stage, actor, claim_epoch, amb_warn = _resolve_session_attribution(
                            ev.get("_raw_session_id") or ev.get("session_id") or "",
                            attr_index,
                            ts_epoch=float(ev_ts),
                            tool="opencode",
                            now_epoch=ref_epoch,
                        )
                        if amb_warn is not None:
                            sid_tok = str(ev.get("_raw_session_id") or ev.get("session_id") or "")
                            if sid_tok not in seen_ambiguity_sids:
                                seen_ambiguity_sids.add(sid_tok)
                                warnings.append(amb_warn)
                                tool_stats["warnings"] += 1
                        if not dry_run:
                            oc_spec = {
                                "kind": "usage",
                                "card_uid": card_uid,
                                "tokens": ev_tokens,
                                "cost_usd": ev_cost,
                                "unpriced": ev_unpriced,
                                "actor": actor,
                                "now_epoch": float(ev_ts),
                                "tool": "opencode",
                                "model": str(ev.get("model") or ""),
                                "model_family": str(ev.get("model_family") or ""),
                                "runner": "opencode-sqlite-ro",
                                "wall_seconds": cns_finops._nonneg_float(ev.get("wall_seconds")),
                                "input_tokens": cns_finops._nonneg_int(ev.get("input_tokens")),
                                "output_tokens": cns_finops._nonneg_int(ev.get("output_tokens")),
                                "cache_read_tokens": cns_finops._nonneg_int(ev.get("cache_read_tokens")),
                                "cost_source": str(est["cost_source"]),
                                "stage": stage,
                                "session_id": str(ev.get("session_id") or ""),
                                "claim_epoch": claim_epoch,
                                "attempt_outcome": "active",
                                "source_fingerprint": fp,
                            }
                            pending_ledger_events.append(oc_spec)
                            cw_oc = cns_finops._nonneg_int(
                                ev.get("cache_write_tokens")
                                if ev.get("cache_write_tokens") is not None
                                else ev.get("cache_creation_tokens")
                            )
                            if cw_oc > 0:
                                pending_cw_extras.append((oc_spec, cw_oc))
                        if fp:
                            known_fps.add(fp)
                        ingested_events += 1
                        tool_stats["ingested_events"] += 1
                        tool_stats["tokens"] += ev_tokens
                        tool_stats["cost_usd"] = round(tool_stats["cost_usd"] + (ev_cost or 0.0), 6)
                        if ev_unpriced and ev_tokens > 0:
                            tool_stats["unpriced_events"] = int(tool_stats.get("unpriced_events") or 0) + 1
                            tool_stats["unpriced_tokens"] = int(tool_stats.get("unpriced_tokens") or 0) + ev_tokens
                by_tool[tool_name] = tool_stats
                continue

            discovered: list[tuple[Path, Path]] = []
            disc_warnings: list[dict[str, Any]] = []
            transcript_files: set[Path] = set()
            if tool_name != "antigravity":
                discovered, disc_warnings = _discover_tool_files(tool_name, tool_roots)
                if repo_scoped and tool_name in ("claude", "codex"):
                    tool_stats["skipped_out_of_scope"] = 0
            if tool_name == "antigravity":
                default_brain_roots = {
                    Path(os.path.realpath(str(p))) for p in default_search_roots().get("antigravity", [])
                }
                otlp_roots = [
                    r for r in tool_roots if Path(os.path.realpath(str(r))) not in default_brain_roots
                ]
                discovered, disc_warnings = _discover_tool_files(tool_name, otlp_roots)
                discovered = [
                    (rf, ar) for rf, ar in discovered if ".system_generated" not in rf.parts
                ]
                transcripts, tr_warnings = _discover_antigravity_transcripts(tool_roots)
                disc_warnings = list(disc_warnings) + list(tr_warnings)
                transcript_files = {rf for rf, _ar in transcripts}
                discovered = list(discovered) + transcripts
                tool_stats["skipped_out_of_scope"] = 0
            if disc_warnings:
                warnings.extend(disc_warnings)
                tool_stats["warnings"] += len(disc_warnings)

            if tool_name == "claude":
                parser_fn = parse_claude_jsonl
            elif tool_name == "codex":
                parser_fn = parse_codex_jsonl
            else:
                parser_fn = parse_otlp_jsonl

            for real_file, allowed_root in discovered:
                try:
                    st = real_file.stat()
                except OSError:
                    continue
                if cutoff_epoch is not None and float(st.st_mtime) < cutoff_epoch:
                    continue

                is_transcript = real_file in transcript_files
                check_repo_scope = is_transcript or (repo_scoped and tool_name in ("claude", "codex"))
                file_parser = parse_antigravity_transcript_jsonl if is_transcript else parser_fn
                file_key = str(real_file)
                prev = state_files.get(file_key) if isinstance(state_files.get(file_key), dict) else {}
                scope_ok = True
                if check_repo_scope:
                    if prev.get("scope_ok") is False:
                        if (
                            cns_finops._nonneg_int(prev.get("inode")) == int(st.st_ino)
                            and cns_finops._nonneg_int(prev.get("size")) == int(st.st_size)
                            and cns_finops._nonneg_int(prev.get("mtime_ns")) == int(st.st_mtime_ns)
                        ):
                            tool_stats["skipped_out_of_scope"] = int(tool_stats.get("skipped_out_of_scope") or 0) + 1
                            continue
                        prev = {}
                    cached_positive = prev.get("scope_ok") is True and (is_transcript or prev.get("scope_checked") is True)
                    if not cached_positive:
                        if is_transcript:
                            scope_ok = _antigravity_transcript_in_scope(
                                real_file, scope_root_list, attr_index, max_scan_bytes=max_file_bytes
                            )
                        else:
                            scope_ok = _claude_or_codex_file_in_scope(
                                real_file, tool_name, scope_root_list, allowed_root=allowed_root
                            )
                    if not scope_ok:
                        tool_stats["skipped_out_of_scope"] = int(tool_stats.get("skipped_out_of_scope") or 0) + 1
                        if not dry_run:
                            neg_rec = {
                                "inode": int(st.st_ino),
                                "size": int(st.st_size),
                                "mtime_ns": int(st.st_mtime_ns),
                                "scope_ok": False,
                                "scope_checked": True,
                            }
                            if state_files.get(file_key) != neg_rec:
                                state_files[file_key] = neg_rec
                                state_dirty = True
                        continue

                files_scanned += 1
                tool_stats["files_scanned"] += 1

                prev_inode = cns_finops._nonneg_int(prev.get("inode"))
                prev_offset = cns_finops._nonneg_int(prev.get("offset"))
                prev_mtime_ns = cns_finops._nonneg_int(prev.get("mtime_ns"))
                prev_hashes = [str(h) for h in (prev.get("cursor_hashes") or []) if isinstance(h, str)]
                prev_hash_set = set(prev_hashes)
                cur_inode = int(st.st_ino)
                cur_size = int(st.st_size)
                cur_mtime_ns = int(st.st_mtime_ns)

                if prev and prev_inode == cur_inode and cur_size >= prev_offset:
                    start_offset = prev_offset
                    init_sid = str(prev.get("session_id") or "")
                    init_model = str(prev.get("model") or "")
                else:
                    start_offset = 0
                    init_sid = ""
                    init_model = ""

                if prev and prev_inode == cur_inode and cur_size == start_offset and prev_mtime_ns == cur_mtime_ns:
                    continue

                parsed = file_parser(
                    real_file,
                    offset=start_offset,
                    max_file_bytes=max_file_bytes,
                    max_lines_per_file=max_lines_per_file,
                    allowed_root=allowed_root,
                    initial_session_id=init_sid,
                    initial_model=init_model,
                )
                if parsed["parse_warnings"]:
                    capped_pw = _cap_warnings(
                        list(parsed["parse_warnings"]),
                        limit=DEFAULT_MAX_PARSE_WARNINGS_PER_FILE,
                        tool=tool_name,
                        path=str(real_file),
                    )
                    warnings.extend(capped_pw)
                    tool_stats["warnings"] += len(parsed["parse_warnings"])

                new_hashes = list(prev_hashes)
                for ev in parsed["events"]:
                    fp = str(ev.get("source_fingerprint") or "").strip()
                    if cutoff_epoch is not None:
                        ev_ep = ev.get("ts_epoch")
                        if ev_ep is not None and float(ev_ep) < cutoff_epoch:
                            continue

                    if fp and (fp in prev_hash_set or fp in known_fps):
                        skipped_duplicates += 1
                        tool_stats["skipped_duplicates"] += 1
                        continue

                    ev_ts = ev.get("ts_epoch") if ev.get("ts_epoch") is not None else ref_epoch
                    card_uid, stage, actor, claim_epoch, amb_warn = _resolve_session_attribution(
                        ev.get("session_id") or "",
                        attr_index,
                        ts_epoch=float(ev_ts),
                        tool=tool_name,
                        now_epoch=ref_epoch,
                    )
                    if amb_warn is not None:
                        sid_tok = str(ev.get("session_id") or "")
                        if sid_tok not in seen_ambiguity_sids:
                            seen_ambiguity_sids.add(sid_tok)
                            warnings.append(amb_warn)
                            tool_stats["warnings"] += 1

                    ev_cw_tok = cns_finops._nonneg_int(
                        ev.get("cache_creation_tokens")
                        if ev.get("cache_creation_tokens") is not None
                        else ev.get("cache_write_tokens")
                    )
                    est = cns_finops.estimate_event_cost(
                        root,
                        model=str(ev.get("model") or ""),
                        tool=tool_name,
                        input_tokens=cns_finops._nonneg_int(ev.get("input_tokens")),
                        output_tokens=cns_finops._nonneg_int(ev.get("output_tokens")),
                        cache_read_tokens=cns_finops._nonneg_int(ev.get("cache_read_tokens")),
                        cache_creation_tokens=ev_cw_tok,
                        total_tokens=cns_finops._nonneg_int(ev.get("tokens")),
                        pricing_table=pricing_table,
                        now_epoch=ref_epoch,
                    )
                    for pw in est.get("pricing_warnings") or []:
                        if pw not in seen_pricing_warnings:
                            seen_pricing_warnings.add(pw)
                            pricing_warnings.append(pw)

                    ev_cost_raw = est.get("cost_usd")
                    ev_cost = float(ev_cost_raw) if ev_cost_raw is not None else None
                    ev_unpriced = bool(est.get("unpriced")) or (ev_cost is None)
                    ev_tokens = cns_finops._nonneg_int(ev.get("tokens"))

                    if not dry_run:
                        ev_spec = {
                            "kind": "usage",
                            "card_uid": card_uid,
                            "tokens": ev_tokens,
                            "cost_usd": ev_cost,
                            "unpriced": ev_unpriced,
                            "actor": actor,
                            "now_epoch": float(ev_ts),
                            "tool": tool_name,
                            "model": str(ev.get("model") or ""),
                            "model_family": str(ev.get("model_family") or ""),
                            "runner": "local-session-log",
                            "wall_seconds": 0.0,
                            "input_tokens": cns_finops._nonneg_int(ev.get("input_tokens")),
                            "output_tokens": cns_finops._nonneg_int(ev.get("output_tokens")),
                            "cache_read_tokens": cns_finops._nonneg_int(ev.get("cache_read_tokens")),
                            "cost_source": str(est["cost_source"]),
                            "stage": stage,
                            "session_id": str(ev.get("session_id") or ""),
                            "claim_epoch": claim_epoch,
                            "attempt_outcome": "active",
                            "source_fingerprint": fp,
                        }
                        pending_ledger_events.append(ev_spec)
                        if ev_cw_tok > 0:
                            pending_cw_extras.append((ev_spec, ev_cw_tok))
                    if fp:
                        known_fps.add(fp)
                        prev_hash_set.add(fp)
                        new_hashes.append(fp)

                    ingested_events += 1
                    tool_stats["ingested_events"] += 1
                    tool_stats["tokens"] += ev_tokens
                    tool_stats["cost_usd"] = round(tool_stats["cost_usd"] + (ev_cost or 0.0), 6)
                    if ev_unpriced and ev_tokens > 0:
                        tool_stats["unpriced_events"] = int(tool_stats.get("unpriced_events") or 0) + 1
                        tool_stats["unpriced_tokens"] = int(tool_stats.get("unpriced_tokens") or 0) + ev_tokens

                if not dry_run:
                    trimmed_hashes = new_hashes[-DEFAULT_MAX_CURSOR_HASHES:]
                    next_rec = {
                        "inode": int(parsed["inode"] or cur_inode),
                        "offset": int(parsed["new_offset"]),
                        "mtime_ns": int(parsed["mtime_ns"] or cur_mtime_ns),
                        "cursor_hashes": trimmed_hashes,
                        "session_id": parsed["context_session_id"],
                        "model": parsed["context_model"],
                    }
                    if check_repo_scope:
                        next_rec["scope_ok"] = True
                        next_rec["scope_checked"] = True
                    if state_files.get(file_key) != next_rec:
                        state_files[file_key] = next_rec
                        state_dirty = True

            by_tool[tool_name] = tool_stats

        if not dry_run and pending_ledger_events:
            inserted_batch = cns_device.record_usage_events_batch(root, pending_ledger_events, now_epoch=now_epoch)
            if pending_cw_extras and inserted_batch:
                _attach_cache_write_tokens_to_storage(root, inserted_batch, pending_cw_extras)

        if not dry_run and (state_dirty or not ingest_state_path(root).is_file()):
            _save_ingest_state(root, {"version": 1, "files": state_files})

    raw_warning_total = max(
        len(warnings),
        sum(int(v.get("warnings") or 0) for v in by_tool.values()),
    )
    capped_warnings = _cap_warnings(
        warnings,
        limit=DEFAULT_MAX_INGEST_WARNINGS,
        tool="ingest",
        raw_total=raw_warning_total,
    )
    return {
        "ingested_events": ingested_events,
        "skipped_duplicates": skipped_duplicates,
        "files_scanned": files_scanned,
        "by_tool": by_tool,
        "warnings": capped_warnings,
        "total_warnings": raw_warning_total,
        "pricing_warnings": pricing_warnings,
        "dry_run": bool(dry_run),
    }


def record_explicit_usage(
    repo_root: Path | str,
    *,
    kind: str = "usage",
    card_uid: str = "",
    tokens: int | None = None,
    input_tokens: int = 0,
    output_tokens: int = 0,
    cache_read_tokens: int = 0,
    cache_write_tokens: int = 0,
    cache_creation_tokens: int = 0,
    cost_usd: float | None = None,
    actor: str = "",
    tool: str = "",
    model: str = "",
    model_family: str = "",
    runner: str = "",
    wall_seconds: float = 0.0,
    stage: str = "",
    session_id: str = "",
    claim_epoch: int = 0,
    attempt_outcome: str = "active",
    source_fingerprint: str = "",
    acus: float = 0.0,
    now_epoch: float | None = None,
    cost_source: str | None = None,
) -> dict[str, Any]:
    """Explicit ``eos usage record`` helper resolving optional pricing & model metadata cleanly.

    ``cost_source`` may override the default ``explicit`` tag when ``cost_usd`` is supplied
    (e.g. ``unattributed`` for zero-telemetry lifecycle markers).
    """
    root = Path(repo_root).expanduser().resolve()
    clean_in = cns_device._validate_nonneg_int_arg(input_tokens, "input_tokens")
    clean_out = cns_device._validate_nonneg_int_arg(output_tokens, "output_tokens")
    clean_cr = cns_device._validate_nonneg_int_arg(cache_read_tokens, "cache_read_tokens")
    clean_cw = cns_device._validate_nonneg_int_arg(
        cache_write_tokens if cache_write_tokens else cache_creation_tokens,
        "cache_write_tokens",
    )
    clean_acus = cns_device._validate_nonneg_float_arg(acus, "acus")
    if tokens is None:
        eff_tokens = clean_in + clean_out + clean_cr + clean_cw
    else:
        eff_tokens = cns_device._validate_nonneg_int_arg(tokens, "tokens")

    clean_model = str(model or "").strip()
    clean_tool = str(tool or "").strip()
    eff_family = str(model_family or "").strip()
    if eff_family:
        eff_family = cns_finops._normalize_model_family(eff_family)
    elif clean_model or clean_tool:
        eff_family = cns_finops._normalize_model_family(clean_model or clean_tool)

    eff_stage = str(stage or "").strip().upper()
    if not eff_stage and card_uid:
        eff_stage = cns_finops._infer_stage_from_card_id(str(card_uid))

    pricing_warnings: list[str] = []
    billing_mode = "explicit"
    eff_unpriced = False
    if cost_usd is not None:
        eff_cost: float | None = cns_device._validate_nonneg_float_arg(cost_usd, "cost_usd")
        eff_cost_source = "explicit"
        if cost_source is not None and str(cost_source).strip():
            eff_cost_source = str(cost_source).strip().lower()
            if eff_cost_source not in cns_finops.VALID_COST_SOURCES:
                raise ValueError(
                    f"Invalid cost_source {eff_cost_source!r} (expected one of "
                    f"{', '.join(cns_finops.VALID_COST_SOURCES)})"
                )
        if eff_cost_source == "unattributed" and eff_cost == 0.0 and clean_acus == 0.0:
            eff_unpriced = True
    else:
        est = cns_finops.estimate_event_cost(
            root,
            model=clean_model,
            tool=clean_tool,
            input_tokens=clean_in,
            output_tokens=clean_out,
            cache_read_tokens=clean_cr,
            cache_creation_tokens=clean_cw,
            total_tokens=eff_tokens,
            acus=clean_acus,
            now_epoch=now_epoch,
        )
        eff_cost = float(est["cost_usd"]) if est.get("cost_usd") is not None else None
        eff_unpriced = bool(est.get("unpriced")) or (eff_cost is None)
        eff_cost_source = str(est["cost_source"])
        pricing_warnings = list(est.get("pricing_warnings") or [])
        billing_mode = str(est.get("billing_mode") or "api")

    event = cns_device.record_usage_event(
        root,
        kind=kind,
        card_uid=card_uid,
        tokens=eff_tokens,
        cost_usd=eff_cost,
        actor=actor,
        now_epoch=now_epoch,
        tool=clean_tool,
        model=clean_model,
        model_family=eff_family,
        runner=runner,
        wall_seconds=wall_seconds,
        input_tokens=clean_in,
        output_tokens=clean_out,
        cache_read_tokens=clean_cr,
        cost_source=eff_cost_source,
        stage=eff_stage,
        session_id=session_id,
        claim_epoch=claim_epoch,
        attempt_outcome=attempt_outcome,
        source_fingerprint=source_fingerprint,
        unpriced=eff_unpriced,
    )
    if clean_acus > 0.0:
        _attach_acus_to_ledger_event(root, event, clean_acus)
    else:
        event["acus"] = 0.0
    if clean_cw > 0:
        _attach_cache_write_tokens_to_storage(
            root,
            [event],
            [({
                "source_fingerprint": source_fingerprint,
                "now_epoch": event.get("ts_epoch"),
                "card_uid": str(card_uid or "").strip(),
                "tool": clean_tool,
                "model": clean_model,
                "session_id": str(session_id or "").strip(),
            }, clean_cw)],
        )
        event["cache_write_tokens"] = clean_cw
        event["cache_denom_tokens"] = cns_finops.compute_cache_hit_metrics(
            clean_tool,
            clean_in,
            clean_cr,
            clean_cw,
        )["cache_denom_tokens"]
    return {
        "event": event,
        "cost_source": eff_cost_source,
        "billing_mode": billing_mode,
        "pricing_warnings": pricing_warnings,
        "unpriced": eff_unpriced,
    }


def parse_devin_sessions(
    source: Path | str | dict[str, Any] | list[Any],
    *,
    allowed_root: Path | str | None = None,
) -> dict[str, Any]:
    """Parse Cognition Devin API/export JSON payloads (zero network calls, zero prompt capture)."""
    warnings: list[dict[str, Any]] = []
    source_label = "<memory>"
    raw_obj: Any = source

    if isinstance(source, (Path, str)):
        if isinstance(source, str) and source.lstrip().startswith(("{", "[")):
            try:
                raw_obj = json.loads(source)
            except json.JSONDecodeError as exc:
                warnings.append(
                    _make_warning(
                        tool="devin",
                        code="invalid_json",
                        message=f"Failed to parse Devin JSON payload: {exc}",
                    )
                )
                return {"tool": "devin", "events": [], "parse_warnings": warnings}
        else:
            p = Path(source)
            source_label = str(p)
            if p.is_symlink():
                warnings.append(
                    _make_warning(
                        tool="devin",
                        code="symlink_rejected",
                        message=f"Rejected symlinked Devin export file: {p.name}",
                        path=str(p),
                    )
                )
                return {"tool": "devin", "events": [], "parse_warnings": warnings}
            if allowed_root is not None:
                ok, real_p, reason = _validate_contained_path(p, Path(allowed_root))
                if not ok or real_p is None:
                    warnings.append(
                        _make_warning(
                            tool="devin",
                            code="symlink_rejected",
                            message=f"Rejected Devin export file ({reason}): {p.name}",
                            path=str(p),
                        )
                    )
                    return {"tool": "devin", "events": [], "parse_warnings": warnings}
                p = real_p
            if not p.is_file():
                warnings.append(
                    _make_warning(
                        tool="devin",
                        code="missing_file",
                        message=f"Devin export file not found: {p.name}",
                        path=str(p),
                    )
                )
                return {"tool": "devin", "events": [], "parse_warnings": warnings}
            try:
                raw_obj = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                warnings.append(
                    _make_warning(
                        tool="devin",
                        code="invalid_json",
                        message=f"Failed to read Devin JSON export {p.name}: {exc}",
                        path=str(p),
                    )
                )
                return {"tool": "devin", "events": [], "parse_warnings": warnings}

    if isinstance(raw_obj, list):
        items = raw_obj
    elif isinstance(raw_obj, dict):
        if isinstance(raw_obj.get("sessions"), list):
            items = raw_obj["sessions"]
        elif isinstance(raw_obj.get("items"), list):
            items = raw_obj["items"]
        elif isinstance(raw_obj.get("data"), list):
            items = raw_obj["data"]
        else:
            items = [raw_obj]
    else:
        warnings.append(
            _make_warning(
                tool="devin",
                code="invalid_payload",
                message="Devin export payload must be a JSON object or array",
                path=source_label,
            )
        )
        return {"tool": "devin", "events": [], "parse_warnings": warnings}

    events: list[dict[str, Any]] = []
    for idx, entry in enumerate(items):
        if not isinstance(entry, dict):
            warnings.append(
                _make_warning(
                    tool="devin",
                    code="invalid_session_item",
                    message=f"Devin session item [{idx}] is not a JSON object",
                    path=source_label,
                )
            )
            continue

        raw_sid = str(entry.get("session_id") or entry.get("id") or entry.get("sessionId") or "").strip()
        raw_acus = None
        for ak in ("acus_used", "acus", "num_acus", "consumed_acus", "acu_used"):
            if entry.get(ak) is not None:
                raw_acus = entry.get(ak)
                break
        acus_val = _otlp_nonneg_float(raw_acus) if raw_acus is not None else 0.0
        if raw_acus is not None and acus_val is None:
            warnings.append(
                _make_warning(
                    tool="devin",
                    code="invalid_acus",
                    message=f"Devin session [{idx}] had invalid non-numeric/negative acus value; skipped",
                    path=source_label,
                )
            )
            continue

        usage = entry.get("usage") if isinstance(entry.get("usage"), dict) else (
            entry.get("token_usage") if isinstance(entry.get("token_usage"), dict) else {}
        )
        in_tok = _otlp_nonneg_int(usage.get("input_tokens") if usage else entry.get("input_tokens")) or 0
        out_tok = _otlp_nonneg_int(usage.get("output_tokens") if usage else entry.get("output_tokens")) or 0
        cr_tok = _otlp_nonneg_int(usage.get("cache_read_tokens") if usage else entry.get("cache_read_tokens")) or 0

        if (acus_val or 0.0) <= 0.0 and in_tok == 0 and out_tok == 0 and cr_tok == 0:
            warnings.append(
                _make_warning(
                    tool="devin",
                    code="missing_usage",
                    message=f"Devin session [{idx}] lacked ACUs and token usage; skipped",
                    path=source_label,
                )
            )
            continue

        model = str(entry.get("model") or "devin-acu").strip()[:128] or "devin-acu"
        raw_ts = entry.get("updated_at") or entry.get("created_at") or entry.get("timestamp") or ""
        ts_iso, ts_epoch = _parse_timestamp_fields(raw_ts)
        dur_ms = _otlp_nonneg_float(entry.get("duration_ms"))
        if dur_ms is None and entry.get("duration_seconds") is not None:
            ds = _otlp_nonneg_float(entry.get("duration_seconds"))
            dur_ms = (ds * 1000.0) if ds is not None else 0.0
        wall_seconds = round((dur_ms or 0.0) / 1000.0, 6)
        explicit_cost = _otlp_nonneg_float(entry.get("cost_usd"))
        hashed_sid = _hash_session_id(raw_sid)
        fp_key = raw_sid or f"{idx}:{ts_iso}:{acus_val}"
        fp_mat = f"devin\n{fp_key}\n{acus_val}\n{in_tok}\n{out_tok}".encode("utf-8")
        fp = f"sha256:{hashlib.sha256(fp_mat).hexdigest()}"

        events.append({
            "schema_version": 1,
            "tool": "devin",
            "tool_name": "devin",
            "model": model,
            "model_family": cns_finops._normalize_model_family(model),
            "session_id": hashed_sid,
            "acus": round(float(acus_val or 0.0), 6),
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "cache_read_tokens": cr_tok,
            "tokens": in_tok + out_tok + cr_tok,
            "wall_seconds": wall_seconds,
            "explicit_cost_usd": explicit_cost,
            "timestamp": ts_iso,
            "ts_epoch": ts_epoch,
            "source_fingerprint": fp,
            "_raw_session_id": raw_sid,
        })

    return {
        "tool": "devin",
        "path": source_label,
        "events": events,
        "parse_warnings": warnings,
    }


def ingest_devin_sessions(
    repo_root: Path | str,
    source: Path | str | dict[str, Any] | list[Any],
    *,
    allowed_root: Path | str | None = None,
    card_uid: str = "",
    actor: str = "devin-cloud",
    dry_run: bool = False,
    now_epoch: float | None = None,
) -> dict[str, Any]:
    """Ingest parsed Cognition Devin session exports idempotently into the usage ledger."""
    root = Path(repo_root).expanduser().resolve()
    parsed = parse_devin_sessions(source, allowed_root=allowed_root)
    warnings = list(parsed["parse_warnings"])
    events = parsed["events"]

    known_fps = _known_fingerprints(root)
    ref_epoch = float(now_epoch) if now_epoch is not None else time.time()
    ingested = 0
    skipped = 0
    total_acus = 0.0

    for ev in events:
        fp = str(ev["source_fingerprint"])
        if fp in known_fps:
            skipped += 1
            continue
        if not dry_run:
            record_explicit_usage(
                root,
                kind="usage",
                card_uid=card_uid,
                tokens=ev["tokens"],
                input_tokens=ev["input_tokens"],
                output_tokens=ev["output_tokens"],
                cache_read_tokens=ev["cache_read_tokens"],
                cost_usd=ev.get("explicit_cost_usd"),
                actor=actor,
                tool="devin",
                model=ev["model"],
                model_family="devin",
                runner="devin-export",
                wall_seconds=ev["wall_seconds"],
                session_id=ev["session_id"],
                source_fingerprint=fp,
                acus=ev["acus"],
                now_epoch=ev["ts_epoch"] if ev["ts_epoch"] is not None else ref_epoch,
            )
            known_fps.add(fp)
        ingested += 1
        total_acus = round(total_acus + float(ev["acus"]), 6)

    public_events = [
        {k: v for k, v in ev.items() if k not in ("_raw_session_id", "explicit_cost_usd")}
        for ev in events
    ]
    return {
        "tool": "devin",
        "events": public_events,
        "ingested_events": ingested,
        "skipped_duplicates": skipped,
        "total_acus": total_acus,
        "dry_run": bool(dry_run),
        "warnings": warnings,
        "parse_warnings": warnings,
    }


__all__ = [
    "ALLOWED_LOG_SUFFIXES",
    "ALLOWLISTED_OTLP_FIELDS",
    "BINARY_LOG_SUFFIXES",
    "DEFAULT_MAX_CURSOR_HASHES",
    "DEFAULT_MAX_FILES_PER_TOOL",
    "DEFAULT_MAX_FILE_BYTES",
    "DEFAULT_MAX_LINES_PER_FILE",
    "DEFERRED_INGEST_TOOLS",
    "EXPLICIT_ONLY_TOOLS",
    "MAX_JSONL_LINE_BYTES",
    "OPENCODE_DB_SUFFIXES",
    "OTLP_ALLOWED_PATHS",
    "OTLP_MAX_PAYLOAD_BYTES",
    "OTLP_MAX_SPANS_PER_REQUEST",
    "OTLP_RATE_LIMIT_PER_SEC",
    "OTLP_RECEIVER_GATE_DECISIONS",
    "OtlpLoopbackServer",
    "SUPPORTED_INGEST_TOOLS",
    "default_search_roots",
    "evaluate_otlp_receiver_gate",
    "format_otlp_env_snippet",
    "ingest_devin_sessions",
    "ingest_local_sessions",
    "ingest_opencode_sqlite",
    "ingest_otlp_jsonl",
    "ingest_state_lock",
    "ingest_state_path",
    "load_ingest_state",
    "otlp_ingest_path",
    "otlp_lock",
    "otlp_token_path",
    "parse_claude_jsonl",
    "parse_codex_jsonl",
    "parse_devin_sessions",
    "parse_otlp_jsonl",
    "project_otlp_metric_record",
    "record_explicit_usage",
    "run_otlp_receiver",
    "start_otlp_receiver",
]
