"""Strictly opt-in, read-only, bounded local CLI session parsers & FinOps helpers.

EOS v1.5.0 scopes local session-log ingestion strictly to:
- Claude Code JSONL (``claude`` under ``~/.claude/projects``)
- OpenAI Codex JSONL (``codex`` under ``~/.codex/sessions``)
- Explicit ``eos usage record`` helpers (``record_explicit_usage``)

OpenCode SQLite and Antigravity ``.pb`` parsers are explicitly deferred in v1:
requesting them emits a structured ``parse_warnings`` notice recommending
explicit ``eos usage record`` without touching ``.pb`` or SQLite files.

Pure Python 3.10+ stdlib + sibling EOS modules (``_atomic``, ``eos_board``,
``eos_device``, ``eos_finops``, ``eos_privacy``). Zero third-party runtime
dependencies, zero network imports, zero ``shell=True``, and zero nested
``epic_lock`` + ``board_lock``.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import math
import os
import stat
import time
from contextlib import contextmanager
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
    import eos_board
except ImportError:  # pragma: no cover - package-relative fallback
    from . import eos_board

try:
    import eos_device
except ImportError:  # pragma: no cover - package-relative fallback
    from . import eos_device

try:
    import eos_finops
except ImportError:  # pragma: no cover - package-relative fallback
    from . import eos_finops

try:
    import eos_privacy
except ImportError:  # pragma: no cover - package-relative fallback
    from . import eos_privacy


SUPPORTED_INGEST_TOOLS: tuple[str, ...] = ("claude", "codex")
DEFERRED_INGEST_TOOLS: tuple[str, ...] = ("opencode", "antigravity")
EXPLICIT_ONLY_TOOLS: tuple[str, ...] = ("devin",)

DEFAULT_MAX_FILE_BYTES: int = 16 * 1024 * 1024
DEFAULT_MAX_LINES_PER_FILE: int = 50_000
DEFAULT_MAX_FILES_PER_TOOL: int = 2000
DEFAULT_MAX_CURSOR_HASHES: int = 512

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


def ingest_state_path(repo_root: Path | str) -> Path:
    """Return the gitignored cursor state path (``.eos-local/ingest_state.json``)."""
    return Path(repo_root).expanduser().resolve() / ".eos-local" / "ingest_state.json"


def default_search_roots() -> dict[str, list[Path]]:
    """Return default local session directories for v1 supported tools."""
    home = Path.home()
    return {
        "claude": [home / ".claude" / "projects"],
        "codex": [home / ".codex" / "sessions"],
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


@contextmanager
def _ingest_state_lock(repo_root: Path | str) -> Iterator[None]:
    """Serialize read-modify-write updates on ``.eos-local/ingest_state.json``."""
    lock_path = ingest_state_path(repo_root).parent / "ingest_state.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    if fcntl is None:
        yield
        return
    with lock_path.open("a+b") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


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
        "updated_at": eos_finops._utc_iso(),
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
        if not root.exists() or not root.is_dir():
            continue
        real_root = Path(os.path.realpath(str(root)))

        for dirpath_str, dirnames, filenames in os.walk(str(root), topdown=True, followlinks=False):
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
        return eos_finops._utc_iso(ep), ep
    if isinstance(raw_ts, str) and raw_ts.strip():
        ep = eos_finops._parse_iso_epoch(raw_ts.strip())
        if ep is not None:
            return eos_finops._utc_iso(ep), ep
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
            "model_family": eos_finops._normalize_model_family(model or "claude"),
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
        usage = (
            info.get("last_token_usage")
            if isinstance(info.get("last_token_usage"), dict)
            else info.get("total_token_usage")
            if isinstance(info.get("total_token_usage"), dict)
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
            else info.get("total_token_usage")
            if isinstance(info.get("total_token_usage"), dict)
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
        if total_tok is not None and total_tok >= (eff_in + eff_out):
            eff_total = total_tok
        else:
            eff_total = eff_in + eff_out + eff_cached

        ts_iso, ts_epoch = _parse_timestamp_fields(raw_ts)
        events.append({
            "tool": "codex",
            "model": model,
            "model_family": eos_finops._normalize_model_family(model or "codex"),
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


def _build_session_attribution_index(repo_root: Path) -> dict[str, Any]:
    """Build deterministic ``session_id -> metadata`` index from presence + card YAML."""
    card_index = eos_finops._collect_repo_cards(repo_root)
    cards_by_uid: dict[str, dict[str, Any]] = card_index["cards_by_uid"]
    alias_to_uid: dict[str, str] = card_index["alias_to_uid"]
    policy = card_index["policy"]
    configured_streams = eos_privacy._load_all_configured_streams(repo_root)
    epic_dirs = eos_privacy._discover_epic_dirs_for_privacy(repo_root, configured_streams, policy)
    if (repo_root / "_eos" / "EPIC.md").is_file() and (repo_root / "_eos" / "work").is_dir():
        res_root = repo_root.resolve()
        if res_root not in epic_dirs:
            epic_dirs.append(res_root)

    sid_to_uids: dict[str, set[str]] = {}
    sid_to_actors: dict[str, set[str]] = {}
    uid_meta: dict[str, dict[str, Any]] = {}

    def _add_hit(sid: str, raw_card: str, raw_epic: str = "", actor: str = "", claim_epoch: int = 0) -> None:
        clean_sid = str(sid or "").strip()
        if not clean_sid:
            return
        clean_card = str(raw_card or "").strip()
        clean_epic = str(raw_epic or "").strip()
        resolved_uid = ""
        if clean_card:
            if "/" in clean_card:
                resolved_uid = alias_to_uid.get(clean_card, clean_card)
            elif clean_epic:
                cand = f"{clean_epic}/{clean_card}"
                resolved_uid = alias_to_uid.get(cand, cand)
            else:
                resolved_uid = alias_to_uid.get(clean_card, "")
        if not resolved_uid:
            return
        sid_to_uids.setdefault(clean_sid, set()).add(resolved_uid)
        if actor:
            sid_to_actors.setdefault(clean_sid, set()).add(actor)
        if claim_epoch > 0 and resolved_uid in uid_meta and not uid_meta[resolved_uid].get("claim_epoch"):
            uid_meta[resolved_uid]["claim_epoch"] = claim_epoch

    for ep_dir in epic_dirs:
        work_dir = ep_dir / "_eos" / "work"
        if not work_dir.is_dir():
            continue
        epic_dir_id = ep_dir.name
        for md_path in sorted(work_dir.glob("*.md")):
            if md_path.is_symlink():
                continue
            fm, _body = eos_privacy._split_card_front_matter(md_path)
            card_id = str(fm.get("id") or md_path.stem).strip()
            uid = f"{epic_dir_id}/{card_id}"
            card_rec = cards_by_uid.get(uid) or {}
            stage = str(card_rec.get("stage") or fm.get("stage") or "").strip().upper() or eos_finops._infer_stage_from_card_id(card_id)
            actor = str(fm.get("agent") or "").strip()
            claim_epoch = eos_finops._nonneg_int(fm.get("claim_epoch"))
            uid_meta[uid] = {
                "stage": stage,
                "actor": actor,
                "claim_epoch": claim_epoch,
            }
            for key in ("session_id", "claimed_session_id"):
                val = str(fm.get(key) or "").strip()
                if val:
                    _add_hit(val, uid, actor=actor, claim_epoch=claim_epoch)

    try:
        presence_rows = eos_board.list_presence(repo_root, include_inactive=True)
    except Exception:  # noqa: BLE001
        presence_rows = []

    for prow in presence_rows:
        if not isinstance(prow, dict):
            continue
        p_sid = str(prow.get("session_id") or "").strip()
        p_card = str(prow.get("card") or prow.get("last_card") or "").strip()
        p_epic = str(prow.get("epic") or "").strip()
        p_agent = str(prow.get("agent") or "").strip()
        if p_sid and p_card:
            _add_hit(p_sid, p_card, p_epic, actor=p_agent)

    return {
        "sid_to_uids": sid_to_uids,
        "sid_to_actors": sid_to_actors,
        "uid_meta": uid_meta,
    }


def _resolve_session_attribution(
    session_id: str,
    attr_index: dict[str, Any],
) -> tuple[str, str, str, int, dict[str, Any] | None]:
    """Return ``(card_uid, stage, actor, claim_epoch, ambiguity_warning)``."""
    clean_sid = str(session_id or "").strip()
    if not clean_sid:
        return "", "", "", 0, None

    matched_uids = sorted(attr_index["sid_to_uids"].get(clean_sid) or set())
    actors = sorted(attr_index["sid_to_actors"].get(clean_sid) or set())
    actor = actors[0] if len(actors) == 1 else ""

    if len(matched_uids) == 1:
        uid = matched_uids[0]
        meta = attr_index["uid_meta"].get(uid) or {}
        stage = str(meta.get("stage") or eos_finops._infer_stage_from_card_id(uid))
        eff_actor = actor or str(meta.get("actor") or "")
        claim_epoch = eos_finops._nonneg_int(meta.get("claim_epoch"))
        return uid, stage, eff_actor, claim_epoch, None

    if len(matched_uids) > 1:
        warn = _make_warning(
            tool="attribution",
            code="ambiguous_session_attribution",
            message=(
                f"Session {clean_sid!r} matched {len(matched_uids)} cards ({', '.join(matched_uids)}); "
                "bucketed as unattributed (card_uid='') without guessing."
            ),
        )
        return "", "", actor, 0, warn

    return "", "", actor, 0, None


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


def _known_fingerprints(repo_root: Path) -> set[str]:
    known: set[str] = set()
    try:
        ledger = eos_device.load_usage_ledger(repo_root)
        for ev in ledger.get("events") or []:
            fp = str(ev.get("source_fingerprint") or "").strip()
            if fp:
                known.add(fp)
    except Exception:  # noqa: BLE001
        pass
    try:
        rollup = eos_finops.load_finops_rollup(repo_root)
        for item in rollup.get("archived_event_ids") or []:
            if isinstance(item, str) and item.startswith("fp:"):
                known.add(item[3:])
    except Exception:  # noqa: BLE001
        pass
    return known


def ingest_local_sessions(
    repo_root: Path | str,
    tools: Sequence[str] | str = ("claude", "codex"),
    since_hours: float | None = None,
    search_roots: dict[str, Any] | None = None,
    dry_run: bool = False,
    *,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    max_lines_per_file: int = DEFAULT_MAX_LINES_PER_FILE,
    now_epoch: float | None = None,
) -> dict[str, Any]:
    """Strictly opt-in bounded ingestion of local Claude Code & Codex JSONL session logs."""
    root = Path(repo_root).expanduser().resolve()
    ref_epoch = float(now_epoch) if now_epoch is not None else time.time()
    if not math.isfinite(ref_epoch):
        raise ValueError("now_epoch must be finite.")

    cutoff_epoch: float | None = None
    if since_hours is not None:
        if isinstance(since_hours, bool) or not math.isfinite(float(since_hours)) or float(since_hours) <= 0.0:
            raise ValueError("since_hours must be a positive finite number.")
        cutoff_epoch = ref_epoch - (float(since_hours) * 3600.0)

    requested_tools = _normalize_tools_arg(tools)
    pricing_table = eos_finops.load_pricing_table(root)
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
                        f"Unsupported tool {tool_name!r}; v1 supports 'claude', 'codex', "
                        "or explicit `eos usage record`."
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
            discovered, disc_warnings = _discover_tool_files(tool_name, tool_roots)
            if disc_warnings:
                warnings.extend(disc_warnings)
                tool_stats["warnings"] += len(disc_warnings)

            parser_fn = parse_claude_jsonl if tool_name == "claude" else parse_codex_jsonl

            for real_file, allowed_root in discovered:
                try:
                    st = real_file.stat()
                except OSError:
                    continue
                if cutoff_epoch is not None and float(st.st_mtime) < cutoff_epoch:
                    continue

                files_scanned += 1
                tool_stats["files_scanned"] += 1
                file_key = str(real_file)
                prev = state_files.get(file_key) if isinstance(state_files.get(file_key), dict) else {}

                prev_inode = eos_finops._nonneg_int(prev.get("inode"))
                prev_offset = eos_finops._nonneg_int(prev.get("offset"))
                prev_mtime_ns = eos_finops._nonneg_int(prev.get("mtime_ns"))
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

                parsed = parser_fn(
                    real_file,
                    offset=start_offset,
                    max_file_bytes=max_file_bytes,
                    max_lines_per_file=max_lines_per_file,
                    allowed_root=allowed_root,
                    initial_session_id=init_sid,
                    initial_model=init_model,
                )
                if parsed["parse_warnings"]:
                    warnings.extend(parsed["parse_warnings"])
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

                    card_uid, stage, actor, claim_epoch, amb_warn = _resolve_session_attribution(
                        ev.get("session_id") or "",
                        attr_index,
                    )
                    if amb_warn is not None:
                        sid_tok = str(ev.get("session_id") or "")
                        if sid_tok not in seen_ambiguity_sids:
                            seen_ambiguity_sids.add(sid_tok)
                            warnings.append(amb_warn)
                            tool_stats["warnings"] += 1

                    est_in_tokens = eos_finops._nonneg_int(ev.get("input_tokens")) + eos_finops._nonneg_int(
                        ev.get("cache_creation_tokens")
                    )
                    est = eos_finops.estimate_event_cost(
                        root,
                        model=str(ev.get("model") or ""),
                        tool=tool_name,
                        input_tokens=est_in_tokens,
                        output_tokens=eos_finops._nonneg_int(ev.get("output_tokens")),
                        cache_read_tokens=eos_finops._nonneg_int(ev.get("cache_read_tokens")),
                        total_tokens=eos_finops._nonneg_int(ev.get("tokens")),
                        pricing_table=pricing_table,
                        now_epoch=ref_epoch,
                    )
                    for pw in est.get("pricing_warnings") or []:
                        if pw not in seen_pricing_warnings:
                            seen_pricing_warnings.add(pw)
                            pricing_warnings.append(pw)

                    ev_cost = float(est["cost_usd"])
                    ev_tokens = eos_finops._nonneg_int(ev.get("tokens"))
                    ev_ts = ev.get("ts_epoch") if ev.get("ts_epoch") is not None else ref_epoch

                    if not dry_run:
                        eos_device.record_usage_event(
                            root,
                            kind="usage",
                            card_uid=card_uid,
                            tokens=ev_tokens,
                            cost_usd=ev_cost,
                            actor=actor,
                            now_epoch=float(ev_ts),
                            tool=tool_name,
                            model=str(ev.get("model") or ""),
                            model_family=str(ev.get("model_family") or ""),
                            runner="local-session-log",
                            wall_seconds=0.0,
                            input_tokens=eos_finops._nonneg_int(ev.get("input_tokens")),
                            output_tokens=eos_finops._nonneg_int(ev.get("output_tokens")),
                            cache_read_tokens=eos_finops._nonneg_int(ev.get("cache_read_tokens")),
                            cost_source=str(est["cost_source"]),
                            stage=stage,
                            session_id=str(ev.get("session_id") or ""),
                            claim_epoch=claim_epoch,
                            attempt_outcome="active",
                            source_fingerprint=fp,
                        )
                    if fp:
                        known_fps.add(fp)
                        prev_hash_set.add(fp)
                        new_hashes.append(fp)

                    ingested_events += 1
                    tool_stats["ingested_events"] += 1
                    tool_stats["tokens"] += ev_tokens
                    tool_stats["cost_usd"] = round(tool_stats["cost_usd"] + ev_cost, 6)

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
                    if state_files.get(file_key) != next_rec:
                        state_files[file_key] = next_rec
                        state_dirty = True

            by_tool[tool_name] = tool_stats

        if not dry_run and (state_dirty or not ingest_state_path(root).is_file()):
            _save_ingest_state(root, {"version": 1, "files": state_files})

    return {
        "ingested_events": ingested_events,
        "skipped_duplicates": skipped_duplicates,
        "files_scanned": files_scanned,
        "by_tool": by_tool,
        "warnings": warnings,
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
) -> dict[str, Any]:
    """Explicit ``eos usage record`` helper resolving optional pricing & model metadata cleanly."""
    root = Path(repo_root).expanduser().resolve()
    clean_in = eos_device._validate_nonneg_int_arg(input_tokens, "input_tokens")
    clean_out = eos_device._validate_nonneg_int_arg(output_tokens, "output_tokens")
    clean_cr = eos_device._validate_nonneg_int_arg(cache_read_tokens, "cache_read_tokens")
    if tokens is None:
        eff_tokens = clean_in + clean_out + clean_cr
    else:
        eff_tokens = eos_device._validate_nonneg_int_arg(tokens, "tokens")

    clean_model = str(model or "").strip()
    clean_tool = str(tool or "").strip()
    eff_family = str(model_family or "").strip()
    if eff_family:
        eff_family = eos_finops._normalize_model_family(eff_family)
    elif clean_model or clean_tool:
        eff_family = eos_finops._normalize_model_family(clean_model or clean_tool)

    eff_stage = str(stage or "").strip().upper()
    if not eff_stage and card_uid:
        eff_stage = eos_finops._infer_stage_from_card_id(str(card_uid))

    pricing_warnings: list[str] = []
    billing_mode = "explicit"
    if cost_usd is not None:
        eff_cost = eos_device._validate_nonneg_float_arg(cost_usd, "cost_usd")
        eff_cost_source = "explicit"
    else:
        est = eos_finops.estimate_event_cost(
            root,
            model=clean_model,
            tool=clean_tool,
            input_tokens=clean_in,
            output_tokens=clean_out,
            cache_read_tokens=clean_cr,
            total_tokens=eff_tokens,
            acus=acus,
            now_epoch=now_epoch,
        )
        eff_cost = float(est["cost_usd"])
        eff_cost_source = str(est["cost_source"])
        pricing_warnings = list(est.get("pricing_warnings") or [])
        billing_mode = str(est.get("billing_mode") or "api")

    event = eos_device.record_usage_event(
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
    )
    return {
        "event": event,
        "cost_source": eff_cost_source,
        "billing_mode": billing_mode,
        "pricing_warnings": pricing_warnings,
    }


__all__ = [
    "ALLOWED_LOG_SUFFIXES",
    "BINARY_LOG_SUFFIXES",
    "DEFAULT_MAX_CURSOR_HASHES",
    "DEFAULT_MAX_FILES_PER_TOOL",
    "DEFAULT_MAX_FILE_BYTES",
    "DEFAULT_MAX_LINES_PER_FILE",
    "DEFERRED_INGEST_TOOLS",
    "EXPLICIT_ONLY_TOOLS",
    "SUPPORTED_INGEST_TOOLS",
    "default_search_roots",
    "ingest_local_sessions",
    "ingest_state_path",
    "load_ingest_state",
    "parse_claude_jsonl",
    "parse_codex_jsonl",
    "record_explicit_usage",
]
