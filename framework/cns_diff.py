"""Live, bounded, secret-redacted dirty worktree diff engine for EOS.

Pure Python stdlib + sibling ``_atomic`` only (zero third-party deps, zero
network imports, zero ``shell=True``, zero nested locks).

Security guarantees:
1. Pure formalizable policy gate ``evaluate_dirty_diff_gate()`` enforces
   fail-closed precedence: public export denial -> remote worktree ->
   missing worktree -> outside worktree boundary -> sensitive file redaction
   -> allow live diff.
2. Worktree paths are validated against ``repo_root`` and registered
   ``git worktree list --porcelain`` roots via symlink-resolved boundary
   containment before running any read-only ``git`` diff command.
3. Sensitive paths (``.env*``, private keys, keystores, credential/secret files)
   never emit raw diff bytes; inline secret/token patterns in diff hunks are
   redacted to ``[REDACTED_SECRET]``.
4. Hard caps (``MAX_DIFF_FILES = 25``, ``MAX_DIFF_LINES = 200``,
   ``MAX_DIFF_BYTES = 24576``) prevent unbounded memory/context usage and
   surface explicit ``truncated`` / omitted counts.
5. Reclaim snapshots are persisted strictly under gitignored
   ``.eos-local/reclaim-diffs/`` (mode ``0o600``), never in Git-tracked
   ``_eos/work/<ID>.md`` files.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shlex
import subprocess
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

try:
    from _atomic import atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_text

try:
    import cns_secret_patterns  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_secret_patterns  # type: ignore[no-redef]

MAX_DIFF_FILES: int = 25
MAX_DIFF_LINES: int = 200
MAX_DIFF_BYTES: int = 24 * 1024  # 24576 bytes
DEFAULT_MAX_RECLAIM_SNAPSHOTS: int = 50
MAX_UNTRACKED_PREVIEW_BYTES: int = 8 * 1024
# Per-file backstop (applied only when several files compete for the shared budget) so one
# giant diff cannot starve every other file; deliberately generous relative to the totals.
MAX_PER_FILE_DIFF_BYTES: int = 16 * 1024
MAX_PER_FILE_DIFF_LINES: int = 120
_PER_FILE_MARKER_RESERVE_BYTES: int = 160
_MAX_GITATTRIBUTES_BYTES: int = 64 * 1024
_MAX_GITATTRIBUTES_LINES: int = 2000

SENSITIVE_FILE_MARKER: str = "[SENSITIVE FILE — CONTENT REDACTED]"
BINARY_FILE_MARKER: str = "[BINARY FILE — SKIPPED]"
SYMLINK_FILE_MARKER: str = "[SYMLINK FILE — SKIPPED]"
REDACTED_SECRET_MARKER: str = "[REDACTED_SECRET]"

DIRTY_DIFF_GATE_DECISIONS: tuple[str, ...] = (
    "deny_public_export",
    "unavailable_remote",
    "unavailable_missing",
    "deny_outside_worktree_boundary",
    "redact_sensitive_file",
    "allow_live_diff",
)

_GIT_TIMEOUT_SECONDS: float = 10.0

_SAFE_SNAPSHOT_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_EPOCH_RE = re.compile(r"__epoch(\d+)\.json$")
_REMOTE_URI_PREFIX_RE = re.compile(r"^(?:remote:|ssh://|scp://)", re.IGNORECASE)
_REMOTE_HOST_PATH_RE = re.compile(r"^[A-Za-z0-9._-]{2,}:/")

_SENSITIVE_EXACT_NAMES: frozenset[str] = frozenset(
    {
        ".env",
        ".netrc",
        ".npmrc",
        ".pypirc",
        ".htpasswd",
        "credentials",
        "credentials.json",
        "credentials.yaml",
        "credentials.yml",
        "secrets.json",
        "secrets.yaml",
        "secrets.yml",
        "service-account.json",
    }
)
_SENSITIVE_SUFFIXES: tuple[str, ...] = (
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".jks",
    ".keystore",
    ".crt",
    ".cer",
    ".der",
)
_SENSITIVE_PREFIXES: tuple[str, ...] = (
    ".env.",
    "id_rsa",
    "id_ed25519",
    "id_ecdsa",
    "id_dsa",
)
_SENSITIVE_SEGMENTS: frozenset[str] = frozenset(
    {
        ".ssh",
        ".gnupg",
        ".aws",
        "secrets",
        "credentials",
    }
)

# Secret redaction patterns ordered from most specific (multi-line blocks / typed prefixes)
# to generic inline assignments so specific tokens never double-count.
_PEM_BLOCK_RE = re.compile(
    r"-----BEGIN (?:RSA |OPENSSH |EC |DSA |ENCRYPTED )?PRIVATE KEY-----"
    r"[\s\S]*?"
    r"-----END (?:RSA |OPENSSH |EC |DSA |ENCRYPTED )?PRIVATE KEY-----"
)
_PEM_HEADER_RE = re.compile(
    r"-----BEGIN (?:RSA |OPENSSH |EC |DSA |ENCRYPTED )?PRIVATE KEY-----"
)
_SECRET_TOKEN_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{16,})\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
)
_BEARER_RE = re.compile(
    r"(?i)\b(Bearer\s+)(?!\[REDACTED_SECRET\])([A-Za-z0-9._~+/=-]{12,})"
)
_QUOTED_ASSIGN_RE = re.compile(
    r"(?i)(\b(?:password|passwd|pwd|secret|secret_key|api_key|apikey|access_key|auth_token|access_token|refresh_token|client_secret|private_key|token)\b\s*[:=]\s*)"
    r"([\"'`])(?!\[REDACTED_SECRET\])([^\"'`\r\n]{4,})\2"
)
_UNQUOTED_ENV_ASSIGN_RE = re.compile(
    r"(?im)^([+-]?\s*(?:export\s+)?[A-Z0-9_]*(?:PASSWORD|PASSWD|SECRET|API_KEY|ACCESS_KEY|AUTH_TOKEN|ACCESS_TOKEN|REFRESH_TOKEN|CLIENT_SECRET|PRIVATE_KEY|TOKEN)[A-Z0-9_]*\s*[:=]\s*)"
    r"(?!\[\s*REDACTED_SECRET\s*\]|\[REDACTED_SECRET\]|[\"']|(?:None|null|true|false|\$\{?[A-Za-z_])(?:\s|$))"
    r"([^\s#\"'`\r\n]{6,})"
)


_GENERATED_EXACT_NAMES: frozenset[str] = frozenset(
    {
        "package-lock.json",
        "npm-shrinkwrap.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        "bun.lockb",
        "poetry.lock",
        "pipfile.lock",
        "uv.lock",
        "pdm.lock",
        "cargo.lock",
        "go.sum",
        "gemfile.lock",
        "composer.lock",
        "mix.lock",
        "podfile.lock",
        "packages.lock.json",
        "flake.lock",
        "gradle.lockfile",
    }
)
_GENERATED_SUFFIXES: tuple[str, ...] = (
    ".lock",
    ".min.js",
    ".min.css",
    ".map",
    ".pb.go",
    ".pb.cc",
    ".pb.h",
    "_pb2.py",
    "_pb2_grpc.py",
    ".snap",
    ".g.dart",
    ".designer.cs",
)
_GENERATED_SEGMENTS: frozenset[str] = frozenset(
    {
        "dist",
        "build",
        "node_modules",
        "__pycache__",
        "__generated__",
        "generated",
        ".next",
        ".nuxt",
        "coverage",
        "__snapshots__",
    }
)


def _gitattr_glob_to_regex(pattern: str) -> re.Pattern[str] | None:
    """Translate a ``.gitattributes`` glob into an anchored regex (stdlib only).

    Patterns without ``/`` match the basename at any depth; patterns containing ``/``
    are anchored at the worktree root. ``**``, ``*``, ``?`` and ``[...]`` are supported.
    """
    pat = pattern.strip()
    if not pat or pat.startswith(("!", '"')) or len(pat) > 512:
        return None
    anchored = "/" in pat
    pat = pat.lstrip("/")
    if not pat:
        return None
    out: list[str] = []
    i = 0
    n = len(pat)
    while i < n:
        ch = pat[i]
        if ch == "*":
            if pat.startswith("**/", i):
                out.append("(?:.*/)?")
                i += 3
                continue
            if pat.startswith("**", i):
                out.append(".*")
                i += 2
                continue
            out.append("[^/]*")
        elif ch == "?":
            out.append("[^/]")
        elif ch == "[":
            close = pat.find("]", i + 2)
            if close == -1:
                out.append(re.escape(ch))
            else:
                body = pat[i + 1 : close]
                if body.startswith("!"):
                    body = "^" + body[1:]
                out.append("[" + body.replace("\\", "\\\\") + "]")
                i = close
        else:
            out.append(re.escape(ch))
        i += 1
    prefix = "" if anchored else "(?:.*/)?"
    try:
        return re.compile("^" + prefix + "".join(out) + "$")
    except re.error:
        return None


def load_generated_attribute_rules(wt: Path | str) -> list[tuple[re.Pattern[str], bool]]:
    """Parse the worktree-root ``.gitattributes`` for ``linguist-generated`` hints.

    Returns ordered ``(regex, is_generated)`` rules; later rules override earlier ones.
    ``linguist-generated`` / ``=true`` marks generated; ``-linguist-generated`` / ``=false``
    / ``!linguist-generated`` clears it. Symlinked, oversized or unreadable files yield no
    rules (never raises, never follows symlinks, never touches the network).
    """
    path = Path(wt) / ".gitattributes"
    try:
        if path.is_symlink() or not path.is_file():
            return []
        with path.open("rb") as fh:
            raw = fh.read(_MAX_GITATTRIBUTES_BYTES)
    except OSError:
        return []
    rules: list[tuple[re.Pattern[str], bool]] = []
    for line in raw.decode("utf-8", errors="replace").splitlines()[:_MAX_GITATTRIBUTES_LINES]:
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "[attr]")):
            continue
        parts = stripped.split()
        if len(parts) < 2:
            continue
        verdict: bool | None = None
        for attr in parts[1:]:
            if attr in ("linguist-generated", "linguist-generated=true"):
                verdict = True
            elif attr in (
                "-linguist-generated",
                "!linguist-generated",
                "linguist-generated=false",
            ):
                verdict = False
        if verdict is None:
            continue
        rx = _gitattr_glob_to_regex(parts[0])
        if rx is not None:
            rules.append((rx, verdict))
    return rules


def is_generated_path(
    rel_path: str,
    attr_rules: list[tuple[re.Pattern[str], bool]] | None = None,
) -> bool:
    """Return True for lockfiles, minified/build/generated outputs or ``linguist-generated`` paths."""
    raw = _strip_dot_slash(rel_path)
    if not raw:
        return False
    verdict: bool | None = None
    for rx, flag in attr_rules or []:
        if rx.match(raw):
            verdict = flag
    if verdict is not None:
        return verdict
    parts = [p.lower() for p in PurePosixPath(raw).parts if p and p != "/"]
    if not parts:
        return False
    base = parts[-1]
    if base in _GENERATED_EXACT_NAMES:
        return True
    if any(base.endswith(sfx) for sfx in _GENERATED_SUFFIXES):
        return True
    if ".generated." in base or base.endswith(".generated"):
        return True
    return any(seg in _GENERATED_SEGMENTS for seg in parts[:-1])


def _worktree_mtime_ns(wt: Path, rel_path: str) -> int:
    """Return the worktree file ``mtime`` in ns (``-1`` when missing, e.g. deleted files)."""
    try:
        return int(os.lstat(wt / rel_path).st_mtime_ns)
    except (OSError, ValueError):
        return -1


def _prioritize_dirty_entries(
    wt: Path,
    entries: list[tuple[str, str]],
) -> tuple[list[tuple[str, str]], set[str]]:
    """Order dirty entries source-first, most recently touched first, path as tie-break.

    Generated/lock/minified/build files sort after every non-generated file so they
    only consume budget left over by real source edits. Returns the ordered entries and
    the set of rel paths classified generated.
    """
    attr_rules = load_generated_attribute_rules(wt)
    generated: set[str] = set()
    keyed: list[tuple[int, int, str, tuple[str, str]]] = []
    for entry in entries:
        rel_path = entry[1]
        is_gen = is_generated_path(rel_path, attr_rules)
        if is_gen:
            generated.add(rel_path)
        keyed.append((1 if is_gen else 0, -_worktree_mtime_ns(wt, rel_path), rel_path, entry))
    keyed.sort(key=lambda item: item[:3])
    return ([item[3] for item in keyed], generated)


def _cap_file_section(
    section_lines: list[str], *, max_lines: int, max_bytes: int
) -> tuple[list[str], int, int]:
    """Clip one file's section to the per-file backstop.

    Returns ``(lines, omitted_lines, omitted_bytes)``; a final marker line states what
    was dropped. Sections within the caps are returned untouched.
    """
    total_bytes = sum(len(s.encode("utf-8")) + 1 for s in section_lines)
    if len(section_lines) <= max_lines and total_bytes <= max_bytes:
        return (section_lines, 0, 0)
    limit_lines = max(1, max_lines - 1)
    limit_bytes = max(64, max_bytes - _PER_FILE_MARKER_RESERVE_BYTES)
    kept: list[str] = []
    used = 0
    for line in section_lines:
        if len(kept) >= limit_lines:
            break
        line_bytes = len(line.encode("utf-8")) + 1
        if used + line_bytes > limit_bytes:
            room = limit_bytes - used - 1
            if room > 16 or not kept:
                clipped = line.encode("utf-8")[: max(room, 0)].decode("utf-8", errors="ignore")
                kept.append(clipped)
                used += len(clipped.encode("utf-8")) + 1
            break
        kept.append(line)
        used += line_bytes
    omitted_lines = max(0, len(section_lines) - len(kept))
    omitted_bytes = max(0, total_bytes - used)
    kept.append(
        f"... [FILE DIFF TRUNCATED: {omitted_lines} lines, {omitted_bytes} bytes omitted "
        f"(per-file cap {max_lines} lines / {max_bytes} bytes)]"
    )
    return (kept, omitted_lines, omitted_bytes)


def _utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _local_short_hostname() -> str:
    host = platform.node() or ""
    if not host and hasattr(os, "uname"):
        try:
            host = os.uname().nodename
        except OSError:
            host = ""
    return host.strip().split(".", 1)[0].lower()


def _has_control_chars(value: str) -> bool:
    for ch in value:
        code = ord(ch)
        if code < 32 or (0x7F <= code <= 0x9F):
            return True
    return False


def _realpath_path(path: Path | str) -> Path:
    return Path(os.path.realpath(os.fspath(path)))


def _strip_dot_slash(path: str) -> str:
    norm = str(path or "").replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm.lstrip("/")


def _is_internal_eos_path(rel_path: str) -> bool:
    norm = _strip_dot_slash(rel_path).rstrip("/")
    if not norm:
        return True
    if norm in ("_cns", ".cns-board", ".cns-local", ".cns-site", ".cns-chat", ".cns.lock", "_eos", ".eos-board", ".eos-local", ".eos-site", ".eos-chat", ".eos.lock"):
        return True
    if norm.startswith(("_cns/", ".cns-board/", ".cns-local/", ".cns-site/", ".cns-chat/", "_eos/", ".eos-board/", ".eos-local/", ".eos-site/", ".eos-chat/")):
        return True
    if "/_cns/" in f"/{norm}" or "/_eos/" in f"/{norm}" or norm.endswith(("/.cns.lock", "/.eos.lock")):
        return True
    return False


def evaluate_dirty_diff_gate(
    is_public_export: bool,
    is_remote_worktree: bool,
    worktree_exists: bool,
    inside_worktree_boundary: bool,
    is_sensitive_file: bool,
) -> str:
    """Pure finite policy gate for dirty worktree diff exposure (Lean 4 decidable)."""
    if bool(is_public_export):
        return "deny_public_export"
    if bool(is_remote_worktree):
        return "unavailable_remote"
    if not bool(worktree_exists):
        return "unavailable_missing"
    if not bool(inside_worktree_boundary):
        return "deny_outside_worktree_boundary"
    if bool(is_sensitive_file):
        return "redact_sensitive_file"
    return "allow_live_diff"


def _registered_worktree_roots(repo_root: Path) -> set[Path]:
    """Return resolved roots for ``repo_root`` and all registered ``git worktree list`` entries."""
    roots: set[Path] = {_realpath_path(repo_root)}
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), "worktree", "list", "--porcelain"],
            capture_output=True,
            text=True,
            timeout=_GIT_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return roots
    if proc.returncode != 0:
        return roots
    for line in proc.stdout.splitlines():
        if line.startswith("worktree "):
            wt_raw = line[len("worktree ") :].strip()
            if wt_raw and not _has_control_chars(wt_raw):
                roots.add(_realpath_path(wt_raw))
    return roots


def is_path_inside_worktree_boundary(repo_root: Path | str, candidate_path: Path | str) -> bool:
    """Fail-closed check verifying ``candidate_path`` resolves inside ``repo_root`` or a registered git worktree."""
    if repo_root is None or candidate_path is None:
        return False
    raw_repo = str(repo_root).strip()
    raw_cand = str(candidate_path).strip()
    if not raw_repo or not raw_cand:
        return False
    if _has_control_chars(raw_repo) or _has_control_chars(raw_cand):
        return False
    try:
        resolved_repo = _realpath_path(Path(raw_repo).expanduser())
        cand_obj = Path(raw_cand).expanduser()
        if not cand_obj.is_absolute():
            cand_obj = resolved_repo / cand_obj
        resolved_cand = _realpath_path(cand_obj)
    except (OSError, ValueError, RuntimeError):
        return False

    allowed_roots = _registered_worktree_roots(resolved_repo)
    for root in allowed_roots:
        if resolved_cand == root or resolved_cand.is_relative_to(root):
            return True
    return False


def is_sensitive_path(rel_path: str) -> bool:
    """Return True if ``rel_path`` matches sensitive credential/key/env filename patterns."""
    raw = str(rel_path or "").strip().replace("\\", "/")
    if not raw:
        return False
    while raw.startswith("./"):
        raw = raw[2:]
    parts = [p.lower() for p in PurePosixPath(raw).parts if p and p != "/"]
    if not parts:
        return False
    base = parts[-1]
    if base in _SENSITIVE_EXACT_NAMES:
        return True
    if any(base.startswith(pfx) for pfx in _SENSITIVE_PREFIXES):
        return True
    if any(base.endswith(sfx) for sfx in _SENSITIVE_SUFFIXES):
        return True
    if "secret" in base or "credential" in base or "private_key" in base or "privkey" in base:
        return True
    for seg in parts[:-1]:
        if seg in _SENSITIVE_SEGMENTS or "secret" in seg or "credential" in seg:
            return True
    return False


def redact_diff_text(text: str | None) -> tuple[str, int]:
    """Redact API keys, tokens, JWTs, PEM blocks, and inline secret literals from diff text."""
    if not text:
        return ("", 0)
    out = str(text)
    total = 0

    out, n = _PEM_BLOCK_RE.subn(REDACTED_SECRET_MARKER, out)
    total += n
    out, n = _PEM_HEADER_RE.subn(REDACTED_SECRET_MARKER, out)
    total += n

    for pat in _SECRET_TOKEN_PATTERNS:
        out, n = pat.subn(REDACTED_SECRET_MARKER, out)
        total += n

    out, n = _BEARER_RE.subn(rf"\1{REDACTED_SECRET_MARKER}", out)
    total += n

    out, n = _QUOTED_ASSIGN_RE.subn(rf"\1\2{REDACTED_SECRET_MARKER}\2", out)
    total += n

    out, n = _UNQUOTED_ENV_ASSIGN_RE.subn(rf"\1{REDACTED_SECRET_MARKER}", out)
    total += n

    # Shared canonical credential patterns (age identities, DB URLs, vendor keys) so every
    # scrubber stays in lock-step with ``cns_secret_patterns.SECRET_PATTERNS``.
    out, n = cns_secret_patterns.redact_secret_tokens(out, replacement=REDACTED_SECRET_MARKER)
    total += n

    return (out, total)


def _is_remote_card_worktree(card_meta: dict[str, Any]) -> bool:
    if bool(card_meta.get("remote")) or bool(card_meta.get("is_remote")):
        return True
    raw_wt = str(card_meta.get("worktree") or "").strip()
    if raw_wt:
        if _REMOTE_URI_PREFIX_RE.match(raw_wt):
            return True
        if _REMOTE_HOST_PATH_RE.match(raw_wt) and not raw_wt.lower().startswith("file:/"):
            return True
    meta_host = str(card_meta.get("host") or card_meta.get("worktree_host") or "").strip()
    if meta_host:
        meta_short = meta_host.split(".", 1)[0].lower()
        local_short = _local_short_hostname()
        if local_short and meta_short and meta_short != local_short:
            return True
    return False


def _safe_snapshot_token(value: str, label: str) -> str:
    clean = str(value or "").strip()
    if not clean or "/" in clean or "\\" in clean or ".." in clean or not _SAFE_SNAPSHOT_ID_RE.match(clean):
        raise ValueError(f"Invalid {label} {value!r} for reclaim diff snapshot")
    return clean


def _reclaim_diffs_dir(repo_root: Path | str) -> Path:
    resolved_root = _realpath_path(Path(repo_root).expanduser())
    for cand_name in (".cns-local", ".eos-local"):
        cand = resolved_root / cand_name
        if cand.is_symlink():
            raise ValueError(f"Refusing symlinked directory in reclaim-diffs path: {cand}")
    try:
        import cns_config as _mg_cfg  # type: ignore[import-not-found]
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import cns_config as _mg_cfg  # type: ignore[no-redef]
    cns_local = _mg_cfg.resolve_repo_state_dir(resolved_root, ".cns-local", ".eos-local")
    snap_dir = cns_local / "reclaim-diffs"
    for comp in (cns_local, snap_dir):
        if comp.is_symlink():
            raise ValueError(f"Refusing symlinked directory in reclaim-diffs path: {comp}")
        if comp.exists():
            res_comp = _realpath_path(comp)
            if not res_comp.is_relative_to(resolved_root) or res_comp != comp:
                raise ValueError(f"Reclaim-diffs path escapes repository root: {comp}")
    return snap_dir


RECLAIM_TRIAGE_STATUSES: tuple[str, ...] = ("pending", "kept", "discarded")


def _snapshot_triage_status(path_obj: Path) -> str:
    """Read a snapshot file's triage status safely; returns ``'pending'`` if missing or v1."""
    try:
        raw = path_obj.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, json.JSONDecodeError):
        return "pending"
    if not isinstance(data, dict):
        return "pending"
    triage = data.get("triage")
    if not isinstance(triage, dict):
        return "pending"
    st = str(triage.get("status") or "pending").strip().lower()
    return st if st in RECLAIM_TRIAGE_STATUSES else "pending"


def _default_reclaim_provenance() -> dict[str, Any]:
    return {
        "previous_owner": None,
        "reclaimed_by": None,
        "reclaim_reason": None,
        "liveness_status": None,
        "head_sha": None,
        "last_verify_passed": None,
        "last_verify_head": None,
        "last_agent_status": None,
        "seconds_since_last_commit": None,
        "snapshot_sha256": None,
    }


def _default_reclaim_triage() -> dict[str, Any]:
    return {
        "status": "pending",
        "triaged_by": None,
        "triaged_at": None,
        "note": "",
    }


def _compute_reclaim_snapshot_sha256(snapshot_record: dict[str, Any]) -> str:
    canonical_body = {
        "epic_id": snapshot_record.get("epic_id"),
        "card_id": snapshot_record.get("card_id"),
        "claim_epoch": snapshot_record.get("claim_epoch"),
        "worktree": snapshot_record.get("worktree"),
        "branch": snapshot_record.get("branch"),
        "files": snapshot_record.get("files") or [],
        "diff_text": snapshot_record.get("diff_text") or "",
    }
    encoded = json.dumps(canonical_body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def prune_reclaim_diff_snapshots(
    repo_root: Path | str,
    *,
    max_keep: int = DEFAULT_MAX_RECLAIM_SNAPSHOTS,
) -> int:
    """Prune oldest unpinned reclaim diff snapshots under ``.cns-local/reclaim-diffs/`` beyond ``max_keep``.

    Snapshots marked ``triage.status == "kept"`` are pinned and NEVER auto-pruned.
    """
    keep = max(0, int(max_keep))
    try:
        snap_dir = _reclaim_diffs_dir(repo_root)
    except ValueError:
        return 0
    if not snap_dir.is_dir():
        return 0
    all_count = 0
    unpinned_candidates: list[tuple[int, str, Path]] = []
    for p in snap_dir.iterdir():
        if not p.is_file() or p.is_symlink() or p.suffix != ".json":
            continue
        resolved = _realpath_path(p)
        if not resolved.is_relative_to(snap_dir):
            continue
        all_count += 1
        if _snapshot_triage_status(resolved) == "kept":
            continue
        try:
            st = resolved.stat()
            mtime_ns = int(st.st_mtime_ns)
        except OSError:
            mtime_ns = 0
        unpinned_candidates.append((mtime_ns, resolved.name, resolved))
    excess = all_count - keep
    if excess <= 0 or not unpinned_candidates:
        return 0
    unpinned_candidates.sort(key=lambda item: (item[0], item[1]))
    to_remove = unpinned_candidates[: min(excess, len(unpinned_candidates))]
    removed = 0
    for _mtime, _name, path_obj in to_remove:
        try:
            path_obj.unlink()
            removed += 1
        except OSError:
            pass
    return removed


def save_reclaim_diff_snapshot(
    repo_root: Path | str,
    *,
    epic_id: str,
    card_id: str,
    claim_epoch: int,
    diff_payload: dict[str, Any],
    max_keep: int = DEFAULT_MAX_RECLAIM_SNAPSHOTS,
    provenance: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Atomically write a bounded, secret-redacted reclaim diff snapshot (v2) under ``.cns-local/reclaim-diffs/``."""
    safe_epic = _safe_snapshot_token(epic_id, "epic_id")
    safe_card = _safe_snapshot_token(card_id, "card_id")
    epoch_num = max(0, int(claim_epoch or 0))
    resolved_root = _realpath_path(Path(repo_root).expanduser())
    snap_dir = _reclaim_diffs_dir(resolved_root)
    snap_name = f"{safe_epic}__{safe_card}__epoch{epoch_num}.json"
    snap_path = snap_dir / snap_name
    if snap_path.is_symlink():
        raise ValueError(f"Refusing symlinked reclaim snapshot path: {snap_path}")
    resolved_snap = _realpath_path(snap_path)
    if not resolved_snap.is_relative_to(snap_dir) or not resolved_snap.is_relative_to(resolved_root):
        raise ValueError(f"Snapshot path escapes reclaim-diffs directory: {snap_path}")

    # Enforce redaction and bounds on persisted snapshot payload even if caller constructed one manually.
    files_out: list[dict[str, Any]] = []
    extra_redactions = 0
    for raw_f in (diff_payload.get("files") or [])[:MAX_DIFF_FILES]:
        if not isinstance(raw_f, dict):
            continue
        rel_p = str(raw_f.get("path") or "")
        sensitive = bool(raw_f.get("sensitive")) or is_sensitive_path(rel_p)
        if sensitive:
            clean_lines = [SENSITIVE_FILE_MARKER]
            f_redactions = max(1, int(raw_f.get("redacted_count") or 1))
        else:
            joined = "\n".join(str(x) for x in (raw_f.get("diff_lines") or []))
            clean_joined, n_red = redact_diff_text(joined)
            extra_redactions += n_red
            clean_lines = clean_joined.splitlines() if clean_joined else []
            f_redactions = int(raw_f.get("redacted_count") or 0) + n_red
        snap_file: dict[str, Any] = {
            "path": rel_p,
            "status": str(raw_f.get("status") or "M"),
            "added": int(raw_f.get("added") or 0),
            "removed": int(raw_f.get("removed") or 0),
            "binary": bool(raw_f.get("binary")),
            "sensitive": sensitive,
            "redacted_count": f_redactions,
            "diff_lines": clean_lines[:MAX_DIFF_LINES],
        }
        if raw_f.get("generated"):
            snap_file["generated"] = True
        if raw_f.get("file_truncated"):
            snap_file["file_truncated"] = True
            snap_file["omitted_lines"] = int(raw_f.get("omitted_lines") or 0)
            snap_file["omitted_bytes"] = int(raw_f.get("omitted_bytes") or 0)
        files_out.append(snap_file)

    raw_diff_text = str(diff_payload.get("diff_text") or "")
    redacted_diff_text, text_redactions = redact_diff_text(raw_diff_text)
    bounded_text, bounded_lines, text_was_trimmed = _truncate_text_bounds(
        redacted_diff_text, max_lines=MAX_DIFF_LINES, max_bytes=MAX_DIFF_BYTES
    )
    redaction_count = int(diff_payload.get("redaction_count") or 0) + extra_redactions + text_redactions
    shown_files = min(len(files_out), int(diff_payload.get("shown_files") or len(files_out)))
    total_files = max(shown_files, int(diff_payload.get("total_files") or shown_files))
    total_lines = max(bounded_lines, int(diff_payload.get("total_lines") or bounded_lines))
    truncated = bool(diff_payload.get("truncated")) or text_was_trimmed or (total_files > shown_files)

    raw_prov = dict(provenance) if isinstance(provenance, dict) else {}
    raw_reason = raw_prov.get("reclaim_reason")
    clean_reason: str | None = None
    if raw_reason is not None and str(raw_reason).strip():
        clean_reason, _ = redact_diff_text(str(raw_reason).strip())
    raw_sec = raw_prov.get("seconds_since_last_commit")
    clean_sec: float | int | None = None
    if raw_sec is not None and not isinstance(raw_sec, bool):
        try:
            clean_sec = int(raw_sec) if float(raw_sec).is_integer() else float(raw_sec)
        except (TypeError, ValueError):
            clean_sec = None
    raw_lvp = raw_prov.get("last_verify_passed")
    clean_lvp = bool(raw_lvp) if raw_lvp is not None else None

    prov_record: dict[str, Any] = {
        "previous_owner": str(raw_prov.get("previous_owner")).strip() if raw_prov.get("previous_owner") else None,
        "reclaimed_by": str(raw_prov.get("reclaimed_by")).strip() if raw_prov.get("reclaimed_by") else None,
        "reclaim_reason": clean_reason,
        "liveness_status": str(raw_prov.get("liveness_status")).strip() if raw_prov.get("liveness_status") else None,
        "head_sha": str(raw_prov.get("head_sha")).strip() if raw_prov.get("head_sha") else None,
        "last_verify_passed": clean_lvp,
        "last_verify_head": str(raw_prov.get("last_verify_head")).strip() if raw_prov.get("last_verify_head") else None,
        "last_agent_status": str(raw_prov.get("last_agent_status")).strip() if raw_prov.get("last_agent_status") else None,
        "seconds_since_last_commit": clean_sec,
        "snapshot_sha256": None,
    }

    snapshot_id = snap_path.stem
    snapshot_record: dict[str, Any] = {
        "version": 2,
        "snapshot_id": snapshot_id,
        "saved_at": _utc_iso(),
        "ok": bool(diff_payload.get("ok", True)),
        "decision": str(diff_payload.get("decision") or "allow_live_diff"),
        "status": "reclaim_snapshot",
        "source": "reclaim_snapshot",
        "epic_id": safe_epic,
        "card_id": safe_card,
        "worktree": diff_payload.get("worktree"),
        "branch": diff_payload.get("branch"),
        "claim_epoch": epoch_num,
        "files": files_out,
        "diff_text": bounded_text,
        "total_files": total_files,
        "shown_files": shown_files,
        "omitted_files": max(0, total_files - shown_files),
        "total_lines": total_lines,
        "shown_lines": bounded_lines,
        "omitted_lines": max(0, total_lines - bounded_lines),
        "truncated": truncated,
        "redaction_count": redaction_count,
        "hint_commands": list(diff_payload.get("hint_commands") or []),
        "provenance": prov_record,
        "triage": _default_reclaim_triage(),
    }
    prov_record["snapshot_sha256"] = _compute_reclaim_snapshot_sha256(snapshot_record)

    atomic_write_text(
        snap_path,
        json.dumps(snapshot_record, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        mode=0o600,
    )
    prune_reclaim_diff_snapshots(resolved_root, max_keep=max_keep)
    return {
        "path": str(snap_path),
        "rel_path": snap_path.relative_to(resolved_root).as_posix(),
        "claim_epoch": epoch_num,
        "snapshot_id": snapshot_id,
        "snapshot_sha256": prov_record["snapshot_sha256"],
        "version": 2,
    }


def _resolve_reclaim_snapshot_path(
    snap_dir: Path,
    resolved_root: Path,
    safe_epic: str,
    safe_card: str,
    snapshot_id_or_latest: str | int | None = None,
) -> Path | None:
    raw = str(snapshot_id_or_latest or "").strip()
    if not raw or raw.lower() == "latest":
        prefix = f"{safe_epic}__{safe_card}__epoch"
        matches: list[tuple[int, int, Path]] = []
        for p in snap_dir.iterdir():
            if not p.is_file() or p.is_symlink() or not p.name.startswith(prefix) or not p.name.endswith(".json"):
                continue
            m = _EPOCH_RE.search(p.name)
            ep_val = int(m.group(1)) if m else -1
            try:
                mtime_ns = int(p.stat().st_mtime_ns)
            except OSError:
                mtime_ns = 0
            matches.append((ep_val, mtime_ns, _realpath_path(p)))
        if not matches:
            return None
        matches.sort(key=lambda item: (item[0], item[1]))
        target = matches[-1][2]
    else:
        token = raw[:-5] if raw.endswith(".json") else raw
        safe_tok = _safe_snapshot_token(token, "snapshot_id")
        if safe_tok.startswith(f"{safe_epic}__{safe_card}__epoch"):
            cand = snap_dir / f"{safe_tok}.json"
        elif safe_tok.isdigit():
            cand = snap_dir / f"{safe_epic}__{safe_card}__epoch{int(safe_tok)}.json"
        elif safe_tok.startswith("epoch") and safe_tok[5:].isdigit():
            cand = snap_dir / f"{safe_epic}__{safe_card}__{safe_tok}.json"
        else:
            raise ValueError(f"Snapshot ID {snapshot_id_or_latest!r} does not belong to {safe_epic}/{safe_card}")
        if cand.is_symlink():
            raise ValueError(f"Refusing symlinked reclaim snapshot path: {cand}")
        if not cand.is_file():
            return None
        target = _realpath_path(cand)

    if not target.is_relative_to(snap_dir) or not target.is_relative_to(resolved_root):
        raise ValueError(f"Snapshot path escapes reclaim-diffs directory: {target}")
    return target


def set_reclaim_diff_triage(
    repo_root: Path | str,
    epic_id: str,
    card_id: str,
    snapshot_id_or_latest: str | int | None = "latest",
    *,
    status: str,
    actor: str,
    note: str = "",
) -> dict[str, Any]:
    """Update triage state (``pending`` | ``kept`` | ``discarded``) on a reclaim diff snapshot."""
    clean_status = str(status or "").strip().lower()
    if clean_status not in RECLAIM_TRIAGE_STATUSES:
        raise ValueError(
            f"Invalid reclaim diff triage status {status!r}; expected one of {', '.join(RECLAIM_TRIAGE_STATUSES)}"
        )
    clean_actor = str(actor or "").strip()
    if not clean_actor or _has_control_chars(clean_actor):
        raise ValueError("Valid actor is required for reclaim diff triage")

    safe_epic = _safe_snapshot_token(epic_id, "epic_id")
    safe_card = _safe_snapshot_token(card_id, "card_id")
    resolved_root = _realpath_path(Path(repo_root).expanduser())
    snap_dir = _reclaim_diffs_dir(resolved_root)
    if not snap_dir.is_dir():
        raise FileNotFoundError(f"No reclaim-diffs directory exists under {resolved_root}")

    target = _resolve_reclaim_snapshot_path(
        snap_dir,
        resolved_root,
        safe_epic,
        safe_card,
        snapshot_id_or_latest,
    )
    if target is None or not target.is_file():
        raise FileNotFoundError(
            f"No reclaim diff snapshot found for {safe_epic}/{safe_card} ({snapshot_id_or_latest!r})"
        )

    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Corrupt reclaim diff snapshot {target.name}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Invalid reclaim diff snapshot payload in {target.name}")

    clean_note, _ = redact_diff_text(str(note or "").strip())
    if len(clean_note) > 2000:
        clean_note = clean_note[:2000]

    triage_record = {
        "status": clean_status,
        "triaged_by": clean_actor,
        "triaged_at": _utc_iso(),
        "note": clean_note,
    }
    data.setdefault("version", 1)
    data.setdefault("snapshot_id", target.stem)
    if not isinstance(data.get("provenance"), dict):
        prov = _default_reclaim_provenance()
        prov["snapshot_sha256"] = _compute_reclaim_snapshot_sha256(data)
        data["provenance"] = prov
    data["triage"] = triage_record

    atomic_write_text(
        target,
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        mode=0o600,
    )
    return {
        "ok": True,
        "snapshot_id": target.stem,
        "epic_id": safe_epic,
        "card_id": safe_card,
        "claim_epoch": data.get("claim_epoch"),
        "triage": triage_record,
        "path": str(target),
        "rel_path": target.relative_to(resolved_root).as_posix(),
    }


def load_reclaim_diff_snapshot(
    repo_root: Path | str,
    *,
    epic_id: str,
    card_id: str,
    claim_epoch: int | None = None,
) -> dict[str, Any] | None:
    """Load the matching (or latest epoch) reclaim diff snapshot (v1 or v2) from ``.cns-local/reclaim-diffs/``."""
    try:
        safe_epic = _safe_snapshot_token(epic_id, "epic_id")
        safe_card = _safe_snapshot_token(card_id, "card_id")
    except ValueError:
        return None
    try:
        resolved_root = _realpath_path(Path(repo_root).expanduser())
        snap_dir = _reclaim_diffs_dir(resolved_root)
    except ValueError:
        return None
    if not snap_dir.is_dir():
        return None

    target: Path | None = None
    if claim_epoch is not None:
        cand = snap_dir / f"{safe_epic}__{safe_card}__epoch{max(0, int(claim_epoch))}.json"
        if cand.is_file() and not cand.is_symlink():
            target = _realpath_path(cand)
    else:
        prefix = f"{safe_epic}__{safe_card}__epoch"
        matches: list[tuple[int, int, Path]] = []
        for p in snap_dir.iterdir():
            if not p.is_file() or p.is_symlink() or not p.name.startswith(prefix) or not p.name.endswith(".json"):
                continue
            m = _EPOCH_RE.search(p.name)
            ep_val = int(m.group(1)) if m else -1
            try:
                mtime_ns = int(p.stat().st_mtime_ns)
            except OSError:
                mtime_ns = 0
            matches.append((ep_val, mtime_ns, _realpath_path(p)))
        if matches:
            matches.sort(key=lambda item: (item[0], item[1]))
            target = matches[-1][2]

    if target is None or not target.is_relative_to(snap_dir) or not target.is_relative_to(resolved_root):
        return None
    try:
        raw = target.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    data.setdefault("version", 1)
    data.setdefault("snapshot_id", target.stem)
    prov = _default_reclaim_provenance()
    if isinstance(data.get("provenance"), dict):
        prov.update(data["provenance"])
    data["provenance"] = prov
    triage = _default_reclaim_triage()
    if isinstance(data.get("triage"), dict):
        triage.update(data["triage"])
    data["triage"] = triage
    data["source"] = "reclaim_snapshot"
    data["status"] = "reclaim_snapshot"
    data["ok"] = True
    return data


def _truncate_text_bounds(text: str, *, max_lines: int, max_bytes: int) -> tuple[str, int, bool]:
    if not text:
        return ("", 0, False)
    raw_lines = text.splitlines()
    kept_lines: list[str] = []
    used_bytes = 0
    trimmed = False
    for line in raw_lines:
        if len(kept_lines) >= max_lines:
            trimmed = True
            break
        line_bytes = len((line + ("\n" if kept_lines else "")).encode("utf-8"))
        if used_bytes + line_bytes > max_bytes:
            # If even the first line exceeds max_bytes, slice its UTF-8 bytes cleanly.
            if not kept_lines:
                budget = max(0, max_bytes)
                encoded = line.encode("utf-8")[:budget]
                kept_lines.append(encoded.decode("utf-8", errors="ignore"))
            trimmed = True
            break
        kept_lines.append(line)
        used_bytes += line_bytes
    return ("\n".join(kept_lines), len(kept_lines), trimmed)


def _git_run(wt: Path, args: list[str], *, text: bool = True) -> subprocess.CompletedProcess[Any] | None:
    try:
        return subprocess.run(
            ["git", "-C", str(wt), *args],
            capture_output=True,
            text=text,
            timeout=_GIT_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None


def _has_git_head(wt: Path) -> bool:
    proc = _git_run(wt, ["rev-parse", "--verify", "HEAD"])
    return bool(proc is not None and proc.returncode == 0)


def _git_current_branch(wt: Path) -> str | None:
    proc = _git_run(wt, ["rev-parse", "--abbrev-ref", "HEAD"])
    if proc is None or proc.returncode != 0:
        return None
    br = proc.stdout.strip()
    return br or None


def _parse_status_porcelain_z(raw_bytes: bytes) -> list[tuple[str, str]]:
    if not raw_bytes:
        return []
    tokens = raw_bytes.decode("utf-8", errors="replace").split("\x00")
    entries: list[tuple[str, str]] = []
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        idx += 1
        if not tok or len(tok) < 4:
            continue
        xy = tok[:2]
        rel_path = tok[3:]
        if xy[0] in ("R", "C") or xy[1] in ("R", "C"):
            # Consume old_path token emitted by porcelain -z on renames/copies.
            if idx < len(tokens):
                idx += 1
        norm = _strip_dot_slash(rel_path)
        if norm and not _is_internal_eos_path(norm):
            entries.append((xy, norm))
    entries.sort(key=lambda item: item[1])
    return entries


def _collect_numstat(wt: Path, *, has_head: bool) -> dict[str, tuple[int, int, bool]]:
    """Return ``{rel_path: (added, removed, is_binary)}`` from ``git diff --numstat -z``."""
    args = ["diff", "--numstat", "-z", "HEAD"] if has_head else ["diff", "--numstat", "-z", "--cached"]
    proc = _git_run(wt, args, text=False)
    out: dict[str, tuple[int, int, bool]] = {}
    if proc is None or proc.returncode != 0 or not proc.stdout:
        return out
    tokens = proc.stdout.decode("utf-8", errors="replace").split("\x00")
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        idx += 1
        if not tok:
            continue
        parts = tok.split("\t", 2)
        if len(parts) != 3:
            continue
        add_s, rem_s, path_s = parts
        if path_s == "":
            # Rename entry in numstat -z: empty path followed by old_path\0new_path\0
            if idx + 1 < len(tokens):
                _old_p = tokens[idx]
                path_s = tokens[idx + 1]
                idx += 2
            else:
                break
        is_bin = add_s == "-" or rem_s == "-"
        added = 0 if is_bin else int(add_s or 0)
        removed = 0 if is_bin else int(rem_s or 0)
        norm = _strip_dot_slash(path_s)
        if norm:
            out[norm] = (added, removed, is_bin)
    return out


def _build_untracked_preview(wt: Path, rel_path: str) -> tuple[list[str], int, int, bool]:
    """Return ``(diff_lines, added_count, redaction_count, is_binary)`` for an untracked file."""
    cand = wt / rel_path
    try:
        if cand.is_symlink():
            return ([SYMLINK_FILE_MARKER], 0, 0, False)
        resolved = _realpath_path(cand)
        if not resolved.is_relative_to(_realpath_path(wt)) or not resolved.is_file():
            return ([], 0, 0, False)
        with resolved.open("rb") as fh:
            raw = fh.read(MAX_UNTRACKED_PREVIEW_BYTES + 1)
    except OSError:
        return ([], 0, 0, False)

    if b"\x00" in raw:
        return ([BINARY_FILE_MARKER], 0, 0, True)

    was_capped = len(raw) > MAX_UNTRACKED_PREVIEW_BYTES
    text = raw[:MAX_UNTRACKED_PREVIEW_BYTES].decode("utf-8", errors="replace")
    redacted_text, red_count = redact_diff_text(text)
    body_lines = redacted_text.splitlines()
    header = [
        "--- /dev/null",
        f"+++ b/{rel_path}",
        f"@@ -0,0 +1,{len(body_lines)} @@",
    ]
    diff_lines = header + [f"+{ln}" for ln in body_lines]
    if was_capped:
        diff_lines.append("... [UNTRACKED FILE PREVIEW TRUNCATED]")
    return (diff_lines, len(body_lines), red_count, False)


def _build_tracked_diff(
    wt: Path,
    rel_path: str,
    *,
    has_head: bool,
    is_bin_hint: bool,
) -> tuple[list[str], int, bool]:
    """Return ``(diff_lines, redaction_count, is_binary)`` for a tracked dirty file."""
    if is_bin_hint:
        return ([BINARY_FILE_MARKER], 0, True)
    base_args = ["diff", "--no-color", "-U3", "HEAD", "--", rel_path] if has_head else ["diff", "--no-color", "-U3", "--cached", "--", rel_path]
    proc = _git_run(wt, base_args, text=False)
    if proc is None or proc.returncode != 0:
        return ([], 0, False)
    raw = proc.stdout or b""
    if b"\x00" in raw:
        return ([BINARY_FILE_MARKER], 0, True)
    text = raw.decode("utf-8", errors="replace")
    if "\nGIT binary patch\n" in text or re.search(r"^Binary files .+ differ$", text, re.MULTILINE):
        return ([BINARY_FILE_MARKER], 0, True)
    redacted, red_count = redact_diff_text(text)
    return (redacted.splitlines(), red_count, False)


def _empty_payload(
    *,
    ok: bool,
    decision: str,
    status: str,
    source: str,
    epic_id: str,
    card_id: str,
    worktree: str | None,
    branch: str | None,
    claim_epoch: int,
    hint_commands: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "ok": ok,
        "decision": decision,
        "status": status,
        "source": source,
        "epic_id": epic_id,
        "card_id": card_id,
        "worktree": worktree,
        "branch": branch,
        "claim_epoch": claim_epoch,
        "files": [],
        "diff_text": "",
        "total_files": 0,
        "shown_files": 0,
        "omitted_files": 0,
        "total_lines": 0,
        "shown_lines": 0,
        "omitted_lines": 0,
        "truncated": False,
        "redaction_count": 0,
        "hint_commands": list(hint_commands or []),
    }


def collect_card_dirty_diff(
    repo_root: Path | str,
    *,
    epic_id: str,
    card_id: str,
    card_meta: dict[str, Any] | None = None,
    is_public_export: bool = False,
    max_files: int = MAX_DIFF_FILES,
    max_lines: int = MAX_DIFF_LINES,
    max_bytes: int = MAX_DIFF_BYTES,
) -> dict[str, Any]:
    """Collect a bounded, secret-redacted dirty diff for ``epic_id/card_id``."""
    meta = dict(card_meta) if isinstance(card_meta, dict) else {}
    raw_wt = str(meta.get("worktree") or "").strip()
    branch = str(meta.get("branch") or "").strip() or None
    try:
        claim_epoch = max(0, int(meta.get("claim_epoch") or 0))
    except (TypeError, ValueError):
        claim_epoch = 0

    eff_max_files = max(1, min(int(max_files), MAX_DIFF_FILES))
    eff_max_lines = max(1, min(int(max_lines), MAX_DIFF_LINES))
    eff_max_bytes = max(256, min(int(max_bytes), MAX_DIFF_BYTES))

    # 1. Public export gate (highest precedence)
    if is_public_export:
        decision = evaluate_dirty_diff_gate(True, False, False, False, False)
        return _empty_payload(
            ok=False,
            decision=decision,
            status=decision,
            source="none",
            epic_id=epic_id,
            card_id=card_id,
            worktree=raw_wt or None,
            branch=branch,
            claim_epoch=claim_epoch,
        )

    # 2. Remote worktree gate
    if _is_remote_card_worktree(meta):
        decision = evaluate_dirty_diff_gate(False, True, False, False, False)
        return _empty_payload(
            ok=False,
            decision=decision,
            status=decision,
            source="none",
            epic_id=epic_id,
            card_id=card_id,
            worktree=raw_wt or None,
            branch=branch,
            claim_epoch=claim_epoch,
        )

    resolved_repo = _realpath_path(Path(repo_root).expanduser())

    # 3. Missing worktree string -> try reclaim snapshot first, else unavailable_missing
    if not raw_wt:
        snap = load_reclaim_diff_snapshot(resolved_repo, epic_id=epic_id, card_id=card_id)
        if snap is not None:
            return snap
        decision = evaluate_dirty_diff_gate(False, False, False, True, False)
        return _empty_payload(
            ok=False,
            decision=decision,
            status=decision,
            source="none",
            epic_id=epic_id,
            card_id=card_id,
            worktree=None,
            branch=branch,
            claim_epoch=claim_epoch,
        )

    # 4. Worktree boundary check BEFORE probing disk existence (never stat outside boundary).
    #    If a previously registered linked worktree was removed after reclaim, allow serving
    #    its matching local reclaim snapshot ONLY when snapshot.worktree matches raw_wt.
    if not is_path_inside_worktree_boundary(resolved_repo, raw_wt):
        snap = load_reclaim_diff_snapshot(resolved_repo, epic_id=epic_id, card_id=card_id)
        if snap is not None and snap.get("worktree"):
            try:
                cand_raw = Path(raw_wt).expanduser()
                if not cand_raw.is_absolute():
                    cand_raw = resolved_repo / cand_raw
                if _realpath_path(cand_raw) == _realpath_path(str(snap.get("worktree"))):
                    return snap
            except (OSError, ValueError, RuntimeError):
                pass
        decision = evaluate_dirty_diff_gate(False, False, True, False, False)
        return _empty_payload(
            ok=False,
            decision=decision,
            status=decision,
            source="none",
            epic_id=epic_id,
            card_id=card_id,
            worktree=raw_wt,
            branch=branch,
            claim_epoch=claim_epoch,
        )

    cand_obj = Path(raw_wt).expanduser()
    if not cand_obj.is_absolute():
        cand_obj = resolved_repo / cand_obj
    wt_path = _realpath_path(cand_obj)

    wt_exists = wt_path.is_dir()
    if wt_exists:
        probe = _git_run(wt_path, ["rev-parse", "--is-inside-work-tree"])
        if probe is None or probe.returncode != 0 or probe.stdout.strip().lower() != "true":
            wt_exists = False

    if not wt_exists:
        snap = load_reclaim_diff_snapshot(resolved_repo, epic_id=epic_id, card_id=card_id)
        if snap is not None:
            return snap
        decision = evaluate_dirty_diff_gate(False, False, False, True, False)
        return _empty_payload(
            ok=False,
            decision=decision,
            status=decision,
            source="none",
            epic_id=epic_id,
            card_id=card_id,
            worktree=raw_wt,
            branch=branch,
            claim_epoch=claim_epoch,
        )

    if branch is None:
        branch = _git_current_branch(wt_path)

    wt_display = str(wt_path)
    q_wt = shlex.quote(wt_display)
    hints = [
        f"cd {q_wt} && git status",
        f"cd {q_wt} && git diff",
    ]

    status_proc = _git_run(wt_path, ["status", "--porcelain=v1", "-z", "-uall"], text=False)
    if status_proc is None or status_proc.returncode != 0:
        decision = evaluate_dirty_diff_gate(False, False, False, True, False)
        return _empty_payload(
            ok=False,
            decision=decision,
            status=decision,
            source="none",
            epic_id=epic_id,
            card_id=card_id,
            worktree=wt_display,
            branch=branch,
            claim_epoch=claim_epoch,
            hint_commands=hints,
        )

    dirty_entries = _parse_status_porcelain_z(status_proc.stdout or b"")
    total_files = len(dirty_entries)
    if total_files == 0:
        decision = evaluate_dirty_diff_gate(False, False, True, True, False)
        return _empty_payload(
            ok=True,
            decision=decision,
            status="clean",
            source="live",
            epic_id=epic_id,
            card_id=card_id,
            worktree=wt_display,
            branch=branch,
            claim_epoch=claim_epoch,
            hint_commands=hints,
        )

    has_head = _has_git_head(wt_path)
    numstat = _collect_numstat(wt_path, has_head=has_head)

    # Budget allocation: recency-first source files, generated/lock files last; the file
    # cap is applied after ordering so the freshest edits are the ones that survive.
    dirty_entries, generated_paths = _prioritize_dirty_entries(wt_path, dirty_entries)
    selected_entries = dirty_entries[:eff_max_files]
    pf_lines = min(MAX_PER_FILE_DIFF_LINES, eff_max_lines)
    pf_bytes = min(MAX_PER_FILE_DIFF_BYTES, eff_max_bytes)
    apply_file_cap = len(selected_entries) > 1 and (pf_lines < eff_max_lines or pf_bytes < eff_max_bytes)

    files_out: list[dict[str, Any]] = []
    all_diff_lines_total = 0
    total_redactions = 0
    any_sensitive = False
    truncated = total_files > eff_max_files

    shown_text_lines: list[str] = []
    used_bytes = 0
    budget_exhausted = False

    for xy, rel_path in selected_entries:
        sensitive = is_sensitive_path(rel_path)
        file_gate = evaluate_dirty_diff_gate(False, False, True, True, sensitive)
        status_code = xy.strip() or "M"
        added, removed, is_bin_hint = numstat.get(rel_path, (0, 0, False))

        if file_gate == "redact_sensitive_file":
            any_sensitive = True
            file_lines = [SENSITIVE_FILE_MARKER]
            f_redactions = 1
            is_binary = False
        elif xy == "??":
            file_lines, untrack_added, f_redactions, is_binary = _build_untracked_preview(wt_path, rel_path)
            if added == 0:
                added = untrack_added
        else:
            file_lines, f_redactions, is_binary = _build_tracked_diff(
                wt_path,
                rel_path,
                has_head=has_head,
                is_bin_hint=is_bin_hint,
            )

        total_redactions += f_redactions
        section_lines = [f"diff --git a/{rel_path} b/{rel_path}", *file_lines]
        all_diff_lines_total += len(section_lines)
        cap_omitted_lines = 0
        cap_omitted_bytes = 0
        if apply_file_cap:
            section_lines, cap_omitted_lines, cap_omitted_bytes = _cap_file_section(
                section_lines, max_lines=pf_lines, max_bytes=pf_bytes
            )

        kept_file_lines: list[str] = []
        if not budget_exhausted:
            # Check whether we can fit at least the header + first line (or stop cleanly)
            for s_idx, s_line in enumerate(section_lines):
                if len(shown_text_lines) >= eff_max_lines:
                    truncated = True
                    budget_exhausted = True
                    break
                line_bytes = len((s_line + ("\n" if shown_text_lines else "")).encode("utf-8"))
                if used_bytes + line_bytes > eff_max_bytes:
                    truncated = True
                    budget_exhausted = True
                    break
                shown_text_lines.append(s_line)
                used_bytes += line_bytes
                if s_idx > 0:
                    kept_file_lines.append(s_line)
            if kept_file_lines or (not budget_exhausted):
                file_entry: dict[str, Any] = {
                    "path": rel_path,
                    "status": status_code,
                    "added": added,
                    "removed": removed,
                    "binary": is_binary,
                    "sensitive": sensitive,
                    "redacted_count": f_redactions,
                    "diff_lines": kept_file_lines,
                }
                if rel_path in generated_paths:
                    file_entry["generated"] = True
                if cap_omitted_lines or cap_omitted_bytes:
                    file_entry["file_truncated"] = True
                    file_entry["omitted_lines"] = cap_omitted_lines
                    file_entry["omitted_bytes"] = cap_omitted_bytes
                    truncated = True
                files_out.append(file_entry)
        else:
            truncated = True

    shown_files = len(files_out)
    omitted_files = max(0, total_files - shown_files)
    shown_lines = len(shown_text_lines)
    omitted_lines = max(0, all_diff_lines_total - shown_lines)
    if omitted_files > 0 or omitted_lines > 0:
        truncated = True

    top_decision = evaluate_dirty_diff_gate(False, False, True, True, any_sensitive)
    return {
        "ok": True,
        "decision": top_decision,
        "status": "dirty",
        "source": "live",
        "epic_id": epic_id,
        "card_id": card_id,
        "worktree": wt_display,
        "branch": branch,
        "claim_epoch": claim_epoch,
        "files": files_out,
        "diff_text": "\n".join(shown_text_lines),
        "total_files": total_files,
        "shown_files": shown_files,
        "omitted_files": omitted_files,
        "total_lines": all_diff_lines_total,
        "shown_lines": shown_lines,
        "omitted_lines": omitted_lines,
        "truncated": truncated,
        "redaction_count": total_redactions,
        "hint_commands": hints,
    }


def format_dirty_diff_text(payload: dict[str, Any]) -> str:
    """Render a dirty diff payload as clean, bounded terminal text."""
    epic_id = str(payload.get("epic_id") or "")
    card_id = str(payload.get("card_id") or "")
    status = str(payload.get("status") or "unknown")
    source = str(payload.get("source") or "none")
    decision = str(payload.get("decision") or "unknown")
    wt = payload.get("worktree") or "(none)"
    branch = payload.get("branch") or "(unknown)"
    epoch = int(payload.get("claim_epoch") or 0)

    lines = [
        f"Card {epic_id}/{card_id} dirty diff (status={status}, source={source}, decision={decision})",
        f"worktree={wt} branch={branch} claim_epoch={epoch}",
    ]
    if not payload.get("ok"):
        lines.append(f"Unavailable: {decision}")
        return "\n".join(lines)

    total_files = int(payload.get("total_files") or 0)
    if total_files == 0:
        lines.append("(clean working tree; no non-EOS dirty files)")
        return "\n".join(lines)

    lines.append(f"Changed files ({payload.get('shown_files', 0)}/{total_files}):")
    for f in payload.get("files") or []:
        tags: list[str] = []
        if f.get("sensitive"):
            tags.append("SENSITIVE REDACTED")
        elif f.get("binary"):
            tags.append("BINARY")
        elif f.get("redacted_count"):
            tags.append(f"redacted={f['redacted_count']}")
        tag_str = f" [{' | '.join(tags)}]" if tags else ""
        lines.append(
            f"  {f.get('status', 'M')} {f.get('path', '?')} "
            f"(+{int(f.get('added') or 0)} / -{int(f.get('removed') or 0)}){tag_str}"
        )

    red_total = int(payload.get("redaction_count") or 0)
    if red_total > 0:
        lines.append(f"[Redacted {red_total} sensitive/secret item(s)]")

    diff_text = str(payload.get("diff_text") or "").strip()
    if diff_text:
        lines.append("")
        lines.append(diff_text)

    if payload.get("truncated"):
        lines.append(
            f"\n[TRUNCATED: showing {payload.get('shown_files', 0)}/{total_files} files, "
            f"{payload.get('shown_lines', 0)}/{payload.get('total_lines', 0)} lines "
            f"({payload.get('omitted_files', 0)} files, {payload.get('omitted_lines', 0)} lines omitted)]"
        )

    hints = payload.get("hint_commands") or []
    if hints:
        lines.append("\nInspect locally:")
        for cmd in hints:
            lines.append(f"  {cmd}")

    return "\n".join(lines)


__all__ = [
    "BINARY_FILE_MARKER",
    "DEFAULT_MAX_RECLAIM_SNAPSHOTS",
    "DIRTY_DIFF_GATE_DECISIONS",
    "MAX_DIFF_BYTES",
    "MAX_DIFF_FILES",
    "MAX_DIFF_LINES",
    "MAX_PER_FILE_DIFF_BYTES",
    "MAX_PER_FILE_DIFF_LINES",
    "RECLAIM_TRIAGE_STATUSES",
    "REDACTED_SECRET_MARKER",
    "SENSITIVE_FILE_MARKER",
    "SYMLINK_FILE_MARKER",
    "collect_card_dirty_diff",
    "evaluate_dirty_diff_gate",
    "format_dirty_diff_text",
    "is_generated_path",
    "is_path_inside_worktree_boundary",
    "is_sensitive_path",
    "load_generated_attribute_rules",
    "load_reclaim_diff_snapshot",
    "prune_reclaim_diff_snapshots",
    "redact_diff_text",
    "save_reclaim_diff_snapshot",
    "set_reclaim_diff_triage",
]
