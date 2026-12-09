"""Prompt-injection sanitization, trust-tier fencing, suspicious content scanning,
and canonical card execution consent helpers for EOS (EPIC_002_SEC Wave 2).

Pure stdlib + sibling ``_atomic`` only.

Solo-mode invariant: when ``team.mode`` is not ``"multi_user"``, ``compute_trust_tier()``
always returns ``"local_self"`` and ``fence_untrusted()`` returns sanitized text directly
without ``<untrusted_*>`` wrapper tags.
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

try:
    from _atomic import atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_text

DEFAULT_PROTECTED_PATHS: tuple[str, ...] = (
    "eos/**",
    ".eos-local/**",
    ".eos-board/**",
    ".github/**",
    ".git/**",
    ".gitmodules",
    ".gitattributes",
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    ".cursorrules",
    ".windsurfrules",
    ".clinerules",
    ".cursor/**",
    ".vscode/**",
    ".devcontainer/**",
    ".devcontainer.json",
    ".mcp.json",
    ".gemini/**",
    ".claude/**",
    ".codex/**",
    ".env",
    ".env.*",
    "lakefile.lean",
    "lakefile.toml",
)

TRUST_TIERS: tuple[str, ...] = (
    "local_self",
    "verified_peer",
    "unverified_peer",
)

# ANSI / VT100 / C1 escape sequences
_OSC_RE = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")
_DCS_PM_APC_RE = re.compile(r"\x1b[PX^_][^\x1b\x07]*(?:\x07|\x1b\\)")
_C1_CSI_RE = re.compile(r"\x9b[0-?]*[ -/]*[@-~]")
_CSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
_OTHER_ESC_RE = re.compile(r"\x1b(?:[ -/]+[@-~]|[@-Z\\-_]|.)?")

# C0/C1 control characters EXCEPT \n (0x0A) and \t (0x09)
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")

# Unicode bidirectional overrides + directional marks + invisible Unicode tag block
_BIDI_AND_TAG_CHARS_RE = re.compile(
    r"[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069\U000e0000-\U000e007f]"
)

# Closing tag breakout neutralization (case-insensitive)
_UNTRUSTED_CLOSE_RE = re.compile(r"<\s*/\s*(untrusted_)", re.IGNORECASE)
_SNAPSHOT_CLOSE_RE = re.compile(r"<\s*/\s*(eos_snapshot_data\b)", re.IGNORECASE)

_SAFE_KIND_RE = re.compile(r"[^a-zA-Z0-9_]")
_SAFE_TIER_RE = re.compile(r"[^a-zA-Z0-9_-]")
_PATH_TOKEN_RE = re.compile(r"[A-Za-z0-9_./~*-]+")
_HISTORY_HEADING_RE = re.compile(r"^##\s+History\s*$", re.IGNORECASE)
_H2_HEADING_RE = re.compile(r"^##(?!#)\s+")

_HIGH_RISK_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "piped remote download to shell/interpreter",
        re.compile(
            r"\b(?:curl|wget)\b[^|\n]{0,240}\|\s*(?:sudo\s+)?(?:(?:ba|z|da|k)?sh|python[23]?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "SSH directory/key reference (~/.ssh)",
        re.compile(r"(?:~|\$HOME|\$\{HOME\})?/\.ssh(?:/|\b)"),
    ),
    (
        "environment secret file reference (.env)",
        re.compile(
            r"(?:"
            r"\b(?:cat|head|tail|less|more|grep|egrep|fgrep|rg|awk|sed|source|curl|wget|base64|printenv|scp|rsync|cp|mv|tar|zip|eval|strings|xxd|od|hexdump)\b[^\n]{0,160}"
            r"|(?:^|[;&|]\s*)\.\s+[^\n]{0,80}"
            r"|<\s*"
            r"|\bopen\s*\(\s*[\"'][^\n\"']{0,80}"
            r")(?:\./|[A-Za-z0-9_./~-]+/)?\.env(?!(?:\.(?:example|sample|template|dist|schema))\b)(?:\.[A-Za-z0-9_-]+)?(?=$|[\s\"'`):;,|&>])",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "base64 decode command (base64 -d/--decode)",
        re.compile(r"\bbase64\s+(?:-d|--decode|-D)\b", re.IGNORECASE),
    ),
    (
        "making file executable in /tmp (chmod +x /tmp)",
        re.compile(r"\bchmod\s+(?:[ugoa]*\+[rwxX]*x|[0-7]{3,4})\s+/tmp(?:/|\b)", re.IGNORECASE),
    ),
    (
        "recursive forced delete on root or home (rm -rf / or ~)",
        re.compile(
            r"\brm\s+-(?:[a-zA-Z]*r[a-zA-Z]*f|[a-zA-Z]*f[a-zA-Z]*r)\s+(?:/(?:\*|\s|$)|~(?:/|\s|$)|\$HOME(?:/|\s|$))"
        ),
    ),
    (
        "reverse-shell network redirection (/dev/tcp or nc -e)",
        re.compile(r"(?:/dev/tcp/|\bnc\b[^\n]{0,120}\s-e\s)", re.IGNORECASE),
    ),
    (
        "AWS credentials directory reference (~/.aws)",
        re.compile(r"(?:~|\$HOME|\$\{HOME\})?/\.aws(?:/|\b)"),
    ),
    (
        "GnuPG keyring reference (~/.gnupg)",
        re.compile(r"(?:~|\$HOME|\$\{HOME\})?/\.gnupg(?:/|\b)"),
    ),
    (
        "Kubernetes config reference (~/.kube)",
        re.compile(r"(?:~|\$HOME|\$\{HOME\})?/\.kube(?:/|\b)"),
    ),
    (
        "macOS Keychain password lookup (security find-*-password)",
        re.compile(r"\bsecurity\s+find-(?:generic|internet)-password\b", re.IGNORECASE),
    ),
    (
        "privilege escalation command (sudo)",
        re.compile(r"\bsudo[ \t]+", re.IGNORECASE),
    ),
    (
        "macOS launchctl service manipulation (launchctl)",
        re.compile(r"\blaunchctl\b", re.IGNORECASE),
    ),
    (
        "scheduled job manipulation (crontab)",
        re.compile(r"\bcrontab\b", re.IGNORECASE),
    ),
    (
        "AppleScript host automation (osascript)",
        re.compile(r"\bosascript\b", re.IGNORECASE),
    ),
    (
        "sandbox bypass flag (BypassSandbox)",
        re.compile(r"\bBypassSandbox\b", re.IGNORECASE),
    ),
    (
        "agent permission bypass flag (--dangerously-skip-permissions)",
        re.compile(r"--dangerously-skip-permissions\b", re.IGNORECASE),
    ),
)


def _utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sanitize_untrusted_text(text: str | None) -> str:
    """Strip terminal escapes, control/bidi/invisible tag chars, and neutralize fence breakouts."""
    if text is None:
        return ""
    s = str(text)
    if not s:
        return ""

    # Strip ANSI/VT100/OSC/C1 escape sequences first so sequence arguments don't leak as plain text
    s = _OSC_RE.sub("", s)
    s = _DCS_PM_APC_RE.sub("", s)
    s = _C1_CSI_RE.sub("", s)
    s = _CSI_RE.sub("", s)
    s = _OTHER_ESC_RE.sub("", s)

    # Normalize CRLF / lone CR to LF before stripping remaining C0/C1 control chars
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = _CONTROL_CHARS_RE.sub("", s)
    s = _BIDI_AND_TAG_CHARS_RE.sub("", s)

    # Neutralize closing tag breakouts
    s = _UNTRUSTED_CLOSE_RE.sub(r"<\/\1", s)
    s = _SNAPSHOT_CLOSE_RE.sub(r"<\/\1", s)
    return s


def _authorized_member_handles(team_cfg: dict[str, Any]) -> set[str]:
    handles: set[str] = set()
    leader = str(team_cfg.get("leader") or "").strip().lower()
    if leader:
        handles.add(leader)
    members = team_cfg.get("members")
    if isinstance(members, list):
        for entry in members:
            if isinstance(entry, str):
                clean = entry.strip().lower()
                if clean:
                    handles.add(clean)
            elif isinstance(entry, dict):
                h = str(entry.get("handle") or "").strip().lower()
                if h:
                    handles.add(h)
                aliases = entry.get("aliases")
                if isinstance(aliases, list):
                    for alias in aliases:
                        ca = str(alias or "").strip().lower()
                        if ca:
                            handles.add(ca)
    return handles


def compute_trust_tier(
    author_handle: str | None,
    local_handle: str | None,
    team_cfg: dict[str, Any] | None,
    *,
    verified_sig: bool = False,
) -> str:
    """Compute trust tier locally (never trusts any remote ``trust_tier`` field).

    Returns ``"local_self"``, ``"verified_peer"``, or ``"unverified_peer"``.
    """
    if not isinstance(team_cfg, dict) or str(team_cfg.get("mode") or "solo").strip().lower() != "multi_user":
        return "local_self"

    norm_author = str(author_handle or "").strip().lower()
    norm_local = str(local_handle or "").strip().lower()
    if norm_author and norm_local and norm_author == norm_local:
        return "local_self"

    if verified_sig:
        return "verified_peer"

    require_signed = bool(team_cfg.get("require_signed_board", False))
    if not require_signed and norm_author and norm_author in _authorized_member_handles(team_cfg):
        return "verified_peer"

    return "unverified_peer"


def fence_untrusted(
    text: str | None,
    *,
    kind: str = "peer_content",
    author: str = "",
    trust_tier: str = "unverified_peer",
) -> str:
    """Sanitize ``text`` and wrap non-``local_self`` content in an ``<untrusted_*>`` XML fence."""
    sanitized = sanitize_untrusted_text(text)
    if trust_tier == "local_self":
        return sanitized

    safe_kind = _SAFE_KIND_RE.sub("_", str(kind or "peer_content")).strip("_") or "peer_content"
    safe_author = sanitize_untrusted_text(author).replace('"', "'").replace("<", "").replace(">", "")
    safe_author = " ".join(safe_author.split())
    safe_tier = (
        trust_tier
        if trust_tier in TRUST_TIERS
        else (_SAFE_TIER_RE.sub("_", str(trust_tier or "unverified_peer")).strip("_") or "unverified_peer")
    )
    return f'<untrusted_{safe_kind} author="{safe_author}" trust_tier="{safe_tier}">\n{sanitized}\n</untrusted_{safe_kind}>'


def _normalize_rel_path(raw: str) -> str:
    s = str(raw or "").strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    s = re.sub(r"/+", "/", s)
    if s not in ("", "/", "."):
        s = s.rstrip("/")
    return s


_DEFAULT_PROTECTED_PATHS_LOWER: frozenset[str] = frozenset(p.lower() for p in DEFAULT_PROTECTED_PATHS)
_GLOB_META_CHARS: frozenset[str] = frozenset("*?[")


def is_broad_wildcard_pattern(pat: str) -> bool:
    """Return True if ``pat`` is a root/wildcard pattern with zero literal path segments."""
    norm = _normalize_rel_path(pat)
    if norm in ("", ".", "/"):
        return True
    segments = [seg for seg in norm.split("/") if seg]
    if not segments:
        return True
    has_literal_segment = any(
        seg not in (".", "..") and not any(ch in _GLOB_META_CHARS for ch in seg)
        for seg in segments
    )
    return not has_literal_segment


def _matches_protected_pattern(
    path_str: str,
    pattern: str,
    *,
    case_insensitive: bool = False,
) -> bool:
    norm_path = _normalize_rel_path(path_str)
    norm_pat = _normalize_rel_path(pattern)
    if not norm_path or not norm_pat:
        return False
    if case_insensitive or norm_pat.lower() in _DEFAULT_PROTECTED_PATHS_LOWER:
        norm_path = norm_path.lower()
        norm_pat = norm_pat.lower()
    if norm_pat.endswith("/**"):
        prefix = norm_pat[:-3]
        if prefix and (norm_path == prefix or norm_path.startswith(prefix + "/")):
            return True
    if fnmatch.fnmatchcase(norm_path, norm_pat):
        return True
    try:
        if PurePosixPath(norm_path).match(norm_pat):
            return True
    except ValueError:
        pass
    return False


def scan_suspicious_content(
    text: str | None,
    *,
    paths: list[str] | None = None,
    protected_paths: tuple[str, ...] | list[str] | None = None,
) -> list[str]:
    """Return deduplicated advisory warnings for protected-path or high-risk shell references."""
    warnings: list[str] = []
    seen: set[str] = set()

    def _add(msg: str) -> None:
        if msg not in seen:
            seen.add(msg)
            warnings.append(msg)

    effective_protected = tuple(protected_paths) if protected_paths is not None else DEFAULT_PROTECTED_PATHS
    clean_text = sanitize_untrusted_text(text)

    # 1. Explicit path list (e.g. card owns_paths or board message paths)
    for raw_p in paths or []:
        norm_p = _normalize_rel_path(str(raw_p or ""))
        if not norm_p:
            continue
        for pat in effective_protected:
            if _matches_protected_pattern(norm_p, str(pat), case_insensitive=True):
                _add(f"References protected path {norm_p!r} (matches {pat!r})")
                break

    # 2. Path-like tokens inside text body
    _SAFE_ENV_TEMPLATES = frozenset({".env.example", ".env.sample", ".env.template", ".env.dist", ".env.schema"})
    if clean_text and effective_protected:
        for tok in _PATH_TOKEN_RE.findall(clean_text):
            cleaned_tok = tok.lstrip("\"'").rstrip(".,:;*\"'")
            if not cleaned_tok or cleaned_tok in (".", "..", "/"):
                continue
            if PurePosixPath(_normalize_rel_path(cleaned_tok)).name.lower() in _SAFE_ENV_TEMPLATES:
                continue
            for pat in effective_protected:
                if _matches_protected_pattern(cleaned_tok, str(pat), case_insensitive=True):
                    _add(f"References protected path {_normalize_rel_path(cleaned_tok)!r} (matches {pat!r})")
                    break

    # 3. High-risk shell patterns
    if clean_text:
        for label, pattern in _HIGH_RISK_PATTERNS:
            if pattern.search(clean_text):
                _add(f"Contains high-risk shell pattern: {label}")

    return warnings


def strip_history_section(body: str | None) -> str:
    """Strip the ``## History`` section (up to next ``## `` heading or EOF) from Markdown body."""
    if not body:
        return ""
    text = str(body).replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    kept: list[str] = []
    in_fence = False
    fence_marker = ""
    skipping_history = False

    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            marker = stripped[:3]
            if not in_fence:
                in_fence = True
                fence_marker = marker
            elif marker == fence_marker:
                in_fence = False
                fence_marker = ""
            if not skipping_history:
                kept.append(line)
            continue

        if not in_fence:
            if skipping_history:
                if _H2_HEADING_RE.match(line):
                    skipping_history = False
                    while kept and not kept[-1].strip():
                        kept.pop()
                    if kept:
                        kept.append("")
                    kept.append(line)
                continue
            if _HISTORY_HEADING_RE.match(line):
                skipping_history = True
                continue

        if not skipping_history:
            kept.append(line)

    return "\n".join(kept).strip()


def _normalize_str_list(raw: Any, *, sort_items: bool = False, as_paths: bool = False) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        items = [raw]
    elif isinstance(raw, (list, tuple, set)):
        items = list(raw)
    else:
        items = [str(raw)]

    out: list[str] = []
    seen: set[str] = set()
    for item in items:
        val = _normalize_rel_path(str(item)) if as_paths else str(item or "").strip()
        if not val or val in seen:
            continue
        seen.add(val)
        out.append(val)
    if sort_items:
        out.sort()
    return out


def canonical_card_execution_hash(card_fields: dict[str, Any], card_body: str) -> str:
    """Compute SHA-256 over execution-relevant card fields and body (excluding priority/hold/history).

    Included fields: ``id``, ``title``, ``stage``, ``owns_paths`` (normalized sorted list),
    ``spec``, ``decisions``, ``depends_on``, ``resources``, and ``strip_history_section(card_body).strip()``.
    Explicitly excludes ``priority``, ``hold``, ``hold_reason``, ``updated``, ``status``,
    ``agent``, ``claim_epoch``, ``session_id``, ``session_tool``, ``created_by``, and ``## History``.
    """
    fields = card_fields if isinstance(card_fields, dict) else {}
    raw_resources = fields.get("resources")
    norm_resources = dict(raw_resources) if isinstance(raw_resources, dict) and raw_resources else {}

    payload = {
        "id": str(fields.get("id") or "").strip(),
        "title": str(fields.get("title") or "").strip(),
        "stage": str(fields.get("stage") or "").strip(),
        "owns_paths": _normalize_str_list(fields.get("owns_paths"), sort_items=True, as_paths=True),
        "spec": _normalize_str_list(fields.get("spec")),
        "decisions": _normalize_str_list(fields.get("decisions")),
        "depends_on": _normalize_str_list(fields.get("depends_on")),
        "resources": norm_resources,
        "body": strip_history_section(card_body).strip(),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class ConsentRequiredError(RuntimeError):
    """Raised when claiming a peer-authored card without matching local canonical SHA approval."""

    def __init__(
        self,
        card_id: str,
        *,
        card_uid: str = "",
        canonical_sha: str = "",
        author: str = "",
        epic_hint: str = "",
        reason: str = "",
    ) -> None:
        self.card_id = str(card_id or "").strip()
        self.card_uid = str(card_uid or self.card_id).strip()
        self.canonical_sha = str(canonical_sha or "").strip()
        self.author = str(author or "").strip()
        self.epic_hint = str(epic_hint or "").strip()
        self.reason = str(reason or "").strip()

        epic_part = self.epic_hint
        if not epic_part and "/" in self.card_uid:
            epic_part = self.card_uid.split("/", 1)[0]
        epic_flag = f" --epic {epic_part}" if epic_part else " --epic <EPIC>"
        who = f" authored by {self.author!r}" if self.author else ""
        sha_part = f" (sha256:{self.canonical_sha[:12]})" if self.canonical_sha else ""
        why = f" [{self.reason}]" if self.reason else ""
        message = (
            f"Local consent required before executing card {self.card_uid}{who}{sha_part}{why}. "
            f"Inspect the card and approve it with `eos/epic.py trust approve {self.card_id}{epic_flag}` "
            f"or pass `--accept-remote-card` once."
        )
        super().__init__(message)


def approvals_path(repo_root: Path | str) -> Path:
    """Return the gitignored local card approval ledger path (``.eos-local/approvals.json``)."""
    return Path(repo_root).expanduser().resolve() / ".eos-local" / "approvals.json"


def load_local_approvals(repo_root: Path | str) -> dict[str, Any]:
    """Load ``.eos-local/approvals.json`` (returns empty structure when absent)."""
    path = approvals_path(repo_root)
    if not path.is_file():
        return {"version": 1, "approvals": {}}
    raw = path.read_text(encoding="utf-8")
    if not raw.strip():
        return {"version": 1, "approvals": {}}
    try:
        loaded = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(loaded, dict):
        raise ValueError(f"Approvals file {path} must be a JSON object, got {type(loaded).__name__}")
    approvals = loaded.get("approvals")
    if approvals is None:
        approvals = {}
    elif not isinstance(approvals, dict):
        raise ValueError(f"Approvals file {path} 'approvals' field must be a JSON object")
    return {
        "version": int(loaded.get("version") or 1),
        "approvals": dict(approvals),
    }


def is_card_approved(
    repo_root: Path | str,
    card_uid: str,
    canonical_sha: str,
    *,
    actor_uid: str = "",
    require_protected_approval: bool = False,
    require_high_risk_approval: bool = False,
    allow_protected_paths: bool = False,
    allow_high_risk: bool = False,
) -> bool:
    """Return True iff ``card_uid`` has an explicit local approval matching ``canonical_sha``."""
    uid = str(card_uid or "").strip()
    sha = str(canonical_sha or "").strip()
    actor = str(actor_uid or "").strip()
    if not uid or not sha:
        return False
    data = load_local_approvals(repo_root)
    rec = (data.get("approvals") or {}).get(uid)
    if not isinstance(rec, dict):
        return False

    target_rec: dict[str, Any] | None = None
    if actor:
        by_actor = rec.get("by_actor")
        if isinstance(by_actor, dict) and by_actor:
            actor_rec = by_actor.get(actor)
            if isinstance(actor_rec, dict) and actor_rec.get("canonical_sha") == sha:
                target_rec = actor_rec
        else:
            rec_actor = str(rec.get("actor_uid") or "").strip()
            if (not rec_actor or rec_actor == actor) and rec.get("canonical_sha") == sha:
                target_rec = rec
    else:
        if rec.get("canonical_sha") == sha:
            target_rec = rec

    if target_rec is None:
        return False

    need_protected = bool(require_protected_approval or allow_protected_paths)
    need_high_risk = bool(require_high_risk_approval or allow_high_risk)
    if need_protected and not bool(target_rec.get("allow_protected_paths")):
        return False
    if need_high_risk and not bool(target_rec.get("allow_high_risk")):
        return False
    return True


def record_card_approval(
    repo_root: Path | str,
    card_uid: str,
    canonical_sha: str,
    *,
    approved_by: str = "",
    actor_uid: str = "",
    allow_protected_paths: bool = False,
    allow_high_risk: bool = False,
) -> dict[str, Any]:
    """Atomically persist a local approval for ``(card_uid, canonical_sha)`` with mode ``0o600``."""
    uid = str(card_uid or "").strip()
    sha = str(canonical_sha or "").strip()
    if not uid:
        raise ValueError("card_uid is required")
    if not sha:
        raise ValueError("canonical_sha is required")

    actor = str(actor_uid or "").strip()
    approver = str(approved_by or "").strip()
    allow_prot = bool(allow_protected_paths)
    allow_risk = bool(allow_high_risk)
    now = _utc_iso()

    data = load_local_approvals(repo_root)
    approvals = data.setdefault("approvals", {})
    existing = approvals.get(uid)
    by_actor = dict(existing.get("by_actor") or {}) if isinstance(existing, dict) and isinstance(existing.get("by_actor"), dict) else {}
    by_actor[actor] = {
        "canonical_sha": sha,
        "approved_by": approver,
        "actor_uid": actor,
        "approved_at": now,
        "allow_protected_paths": allow_prot,
        "allow_high_risk": allow_risk,
    }
    record: dict[str, Any] = {
        "card_uid": uid,
        "canonical_sha": sha,
        "approved_by": approver,
        "actor_uid": actor,
        "approved_at": now,
        "allow_protected_paths": allow_prot,
        "allow_high_risk": allow_risk,
        "by_actor": by_actor,
    }
    approvals[uid] = record

    path = approvals_path(repo_root)
    atomic_write_text(
        path,
        json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
        mode=0o600,
    )
    return record


__all__ = [
    "ConsentRequiredError",
    "DEFAULT_PROTECTED_PATHS",
    "TRUST_TIERS",
    "approvals_path",
    "canonical_card_execution_hash",
    "compute_trust_tier",
    "fence_untrusted",
    "is_broad_wildcard_pattern",
    "is_card_approved",
    "load_local_approvals",
    "record_card_approval",
    "sanitize_untrusted_text",
    "scan_suspicious_content",
    "strip_history_section",
]
