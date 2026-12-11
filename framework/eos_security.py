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
import os
import re
import stat
import subprocess
import sys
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

# Unicode bidirectional overrides + directional marks + invisible Unicode tag block + variation selectors
_BIDI_AND_TAG_CHARS_RE = re.compile(
    r"[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069\ufe00-\ufe0f\U000e0000-\U000e007f\U000e0100-\U000e01ef]"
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
    """Return True if ``pat`` is a root/leading-wildcard pattern lacking a literal prefix segment."""
    norm = _normalize_rel_path(pat)
    if norm in ("", ".", "/"):
        return True
    segments = [seg for seg in norm.split("/") if seg]
    if not segments:
        return True
    first = segments[0]
    if first in (".", "..") or any(ch in _GLOB_META_CHARS for ch in first):
        return True
    return False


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
    ``spec``, ``decisions``, ``depends_on``, ``resources``, ``wake_on`` (normalized excluding
    ``snoozed_until``, included ONLY when non-empty), optional v1.9.0 execution-relevant fields
    (``depends_on_decision``, ``depends_on_repo``, ``schedule``, ``source_visibility`` — included
    ONLY when non-empty so legacy hashes stay backward-compatible), and
    ``strip_history_section(card_body).strip()``.
    Explicitly excludes ``priority``, ``hold``, ``hold_reason``, ``updated``, ``status``,
    ``agent``, ``claim_epoch``, ``session_id``, ``session_tool``, ``created_by``,
    ``wake_on.snoozed_until``, and ``## History``.
    """
    fields = card_fields if isinstance(card_fields, dict) else {}
    raw_resources = fields.get("resources")
    norm_resources = dict(raw_resources) if isinstance(raw_resources, dict) and raw_resources else {}

    payload: dict[str, Any] = {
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
    raw_wake_on = fields.get("wake_on")
    if raw_wake_on:
        try:
            import eos_triggers as _eos_triggers
        except ImportError:  # pragma: no cover - package-relative fallback
            from . import eos_triggers as _eos_triggers
        norm_wake_on = _eos_triggers.normalize_wake_on_for_hash(raw_wake_on)
        if norm_wake_on:
            payload["wake_on"] = norm_wake_on

    dep_decisions = _normalize_str_list(fields.get("depends_on_decision"), sort_items=True)
    if dep_decisions:
        payload["depends_on_decision"] = dep_decisions

    dep_repos = _normalize_str_list(fields.get("depends_on_repo"), sort_items=True)
    if dep_repos:
        payload["depends_on_repo"] = dep_repos

    raw_schedule = fields.get("schedule")
    if isinstance(raw_schedule, dict):
        norm_schedule = {str(k): v for k, v in raw_schedule.items() if v is not None}
        if norm_schedule:
            payload["schedule"] = norm_schedule
    elif raw_schedule is not None:
        sched_str = str(raw_schedule).strip()
        if sched_str:
            payload["schedule"] = sched_str

    src_vis = str(fields.get("source_visibility") or "").strip()
    if src_vis:
        payload["source_visibility"] = src_vis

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


def _coerce_bool_opt(raw: Any, default: bool) -> bool:
    if raw is None:
        return default
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        low = raw.strip().lower()
        if low in ("1", "true", "yes", "on"):
            return True
        if low in ("0", "false", "no", "off"):
            return False
    return bool(raw)


def load_holdout_config(cfg: dict[str, Any] | None) -> dict[str, Any]:
    """Parse optional ``holdout:`` repo config (``paths: list[str]``, ``require_on_milestone: bool``)."""
    defaults: dict[str, Any] = {"paths": [], "require_on_milestone": False}
    if not isinstance(cfg, dict):
        return defaults
    raw = cfg.get("holdout")
    if not isinstance(raw, dict):
        return defaults
    paths: list[str] = []
    for item in _normalize_str_list(raw.get("paths"), as_paths=True):
        if item.startswith("/") or ".." in PurePosixPath(item).parts or is_broad_wildcard_pattern(item):
            continue
        paths.append(item)
    return {
        "paths": paths,
        "require_on_milestone": _coerce_bool_opt(raw.get("require_on_milestone"), False),
    }


def get_holdout_paths(cfg: dict[str, Any] | None) -> tuple[str, ...]:
    """Return normalized protected holdout paths/globs from ``holdout.paths``."""
    return tuple(load_holdout_config(cfg).get("paths") or ())


def matches_holdout_path(
    path_str: str,
    holdout_paths: tuple[str, ...] | list[str] | None,
    *,
    case_insensitive: bool = False,
) -> bool:
    """Return True if ``path_str`` matches any configured read-only holdout path or glob."""
    norm_p = _normalize_rel_path(path_str)
    if not norm_p or not holdout_paths:
        return False
    for pat in holdout_paths:
        norm_pat = _normalize_rel_path(str(pat or ""))
        if not norm_pat or is_broad_wildcard_pattern(norm_pat):
            continue
        p_cmp = norm_p.lower() if case_insensitive else norm_p
        pat_cmp = norm_pat.lower() if case_insensitive else norm_pat
        if not any(ch in _GLOB_META_CHARS for ch in pat_cmp):
            if p_cmp == pat_cmp or p_cmp.startswith(pat_cmp + "/"):
                return True
        if _matches_protected_pattern(norm_p, norm_pat, case_insensitive=case_insensitive):
            return True
    return False


def find_modified_holdout_paths(
    repo_root: Path | str,
    holdout_paths: tuple[str, ...] | list[str] | None,
    *,
    base_ref: str | None = None,
    case_insensitive: bool = False,
) -> list[str]:
    """Inspect git working tree and branch commits to detect any modification to ``holdout_paths``."""
    if not holdout_paths:
        return []
    root = Path(repo_root).expanduser().resolve()
    if not (root / ".git").exists():
        # Check if inside a git worktree via rev-parse
        try:
            chk = subprocess.run(
                ["git", "-C", str(root), "rev-parse", "--git-dir"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if chk.returncode != 0:
                return []
        except (OSError, subprocess.SubprocessError):
            return []

    changed: set[str] = set()
    try:
        st_proc = subprocess.run(
            ["git", "-C", str(root), "-c", "core.quotepath=false", "status", "--porcelain", "-z", "-uall"],
            capture_output=True,
            timeout=10,
            check=False,
        )
        if st_proc.returncode == 0 and st_proc.stdout:
            tokens = st_proc.stdout.split(b"\x00")
            i = 0
            while i < len(tokens):
                entry = tokens[i]
                i += 1
                if not entry or len(entry) < 4:
                    continue
                xy = entry[:2].decode("utf-8", errors="replace")
                path_raw = entry[3:].decode("utf-8", errors="replace")
                norm = _normalize_rel_path(path_raw)
                if norm:
                    changed.add(norm)
                if "R" in xy or "C" in xy:
                    if i < len(tokens) and tokens[i]:
                        orig_raw = tokens[i].decode("utf-8", errors="replace")
                        orig_norm = _normalize_rel_path(orig_raw)
                        if orig_norm:
                            changed.add(orig_norm)
                    i += 1
    except (OSError, subprocess.SubprocessError):
        pass

    # Also check committed changes on non-default branch against base_ref / main / master when available.
    try:
        head_proc = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--verify", "--quiet", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        head_sha = head_proc.stdout.strip() if head_proc.returncode == 0 else ""
        if head_sha:
            ref_candidates: list[str] = []
            if base_ref and str(base_ref).strip():
                ref_candidates.append(str(base_ref).strip())
            else:
                ref_candidates.extend(["origin/main", "main", "origin/master", "master"])
            for cand_ref in ref_candidates:
                mb = subprocess.run(
                    ["git", "-C", str(root), "merge-base", cand_ref, "HEAD"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=False,
                )
                if mb.returncode == 0 and mb.stdout.strip():
                    mb_sha = mb.stdout.strip()
                    if mb_sha != head_sha:
                        dp = subprocess.run(
                            [
                                "git",
                                "-C",
                                str(root),
                                "-c",
                                "core.quotepath=false",
                                "diff",
                                "--no-renames",
                                "--name-only",
                                "-z",
                                f"{mb_sha}..HEAD",
                            ],
                            capture_output=True,
                            timeout=10,
                            check=False,
                        )
                        if dp.returncode == 0 and dp.stdout:
                            for chunk in dp.stdout.split(b"\x00"):
                                if chunk:
                                    norm_c = _normalize_rel_path(chunk.decode("utf-8", errors="replace"))
                                    if norm_c:
                                        changed.add(norm_c)
                    break
    except (OSError, subprocess.SubprocessError):
        pass

    return sorted(
        p for p in changed if matches_holdout_path(p, holdout_paths, case_insensitive=case_insensitive)
    )


class PersonaPermissionError(PermissionError):
    """Raised when a read-only factory agent persona attempts to claim or edit code paths."""


class PersonaImportError(ValueError):
    """Raised when importing an external agent persona fails zero-trust security or schema checks."""


def is_doc_or_spec_path(rel_path: str) -> bool:
    """Return True iff ``rel_path`` is strictly inside ``docs/``, ``specs/``, ``*.md``, or ``*.txt``."""
    norm = _normalize_rel_path(rel_path)
    if not norm or norm in (".", "..") or norm.startswith("/"):
        return False
    low = norm.lower()
    if low == "docs" or low.startswith("docs/"):
        return True
    if low == "specs" or low.startswith("specs/"):
        return True
    if low.endswith(".md") or low.endswith(".txt"):
        return True
    return False


def resolve_agent_persona(
    agent_id: str | None,
    config: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Match ``agent_id`` (exact name or ``<persona>-`` prefix) against ``config['personas']``."""
    if not isinstance(config, dict):
        return None
    raw_personas = config.get("personas")
    if not isinstance(raw_personas, dict) or not raw_personas:
        return None
    clean_agent = str(agent_id or "").strip().lower()
    if not clean_agent:
        return None

    normalized_entries: list[tuple[str, str, dict[str, Any]]] = []
    for raw_name, raw_spec in raw_personas.items():
        if not isinstance(raw_name, str) or not raw_name.strip() or not isinstance(raw_spec, dict):
            continue
        pname = raw_name.strip()
        normalized_entries.append((pname.lower(), pname, raw_spec))

    for p_low, pname, pspec in normalized_entries:
        if clean_agent == p_low:
            out_p = {
                "name": pname,
                "role": str(pspec.get("role") or pname).strip().lower(),
                "can_edit_code": _coerce_bool_opt(pspec.get("can_edit_code"), True),
            }
            if str(pspec.get("model_profile") or "").strip():
                out_p["model_profile"] = str(pspec["model_profile"]).strip()
            return out_p

    prefix_matches = [
        (len(p_low), pname, pspec)
        for p_low, pname, pspec in normalized_entries
        if clean_agent.startswith(p_low + "-")
    ]
    if prefix_matches:
        prefix_matches.sort(key=lambda item: (-item[0], item[1]))
        _plen, pname, pspec = prefix_matches[0]
        out_p = {
            "name": pname,
            "role": str(pspec.get("role") or pname).strip().lower(),
            "can_edit_code": _coerce_bool_opt(pspec.get("can_edit_code"), True),
        }
        if str(pspec.get("model_profile") or "").strip():
            out_p["model_profile"] = str(pspec["model_profile"]).strip()
        return out_p
    return None


def check_persona_claim_permission(
    agent_id: str | None,
    owns_paths: list[str] | tuple[str, ...] | None,
    config: dict[str, Any] | None,
) -> dict[str, Any]:
    """Check whether ``agent_id`` may claim ``owns_paths`` under configured ``personas:``."""
    persona = resolve_agent_persona(agent_id, config)
    norm_owns = _normalize_str_list(owns_paths, as_paths=True)
    code_paths = [p for p in norm_owns if not is_doc_or_spec_path(p)]
    if persona is not None and not persona["can_edit_code"] and code_paths:
        return {
            "allowed": False,
            "persona": persona,
            "code_paths": code_paths,
            "reason": (
                f"Agent {agent_id!r} matches read-only persona {persona['name']!r} "
                f"(role={persona['role']}, can_edit_code=false) and cannot claim or edit code paths: "
                f"{', '.join(code_paths)}"
            ),
        }
    return {
        "allowed": True,
        "persona": persona,
        "code_paths": code_paths,
        "reason": "",
    }


_PERSONA_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_CLAUDE_WRITE_CAPABLE_TOOLS: frozenset[str] = frozenset({
    "write",
    "edit",
    "multiedit",
    "notebookedit",
    "bash",
    "sh",
    "shell",
    "terminal",
    "apply_patch",
    "patch",
    "delete",
    "remove",
})
_CLAUDE_SHELL_TOOLS: frozenset[str] = frozenset({"bash", "sh", "shell", "terminal"})
_READONLY_ROLE_HINTS: frozenset[str] = frozenset({
    "reviewer",
    "auditor",
    "critic",
    "verifier",
    "readonly",
    "read-only",
    "inspector",
    "qa",
    "observer",
    "analyst",
})
_FORBIDDEN_CLAUDE_PERMISSION_MODES: frozenset[str] = frozenset({
    "bypasspermissions",
    "dontask",
})
MAX_PERSONA_FILE_BYTES = 256 * 1024


def _strip_yaml_scalar_quotes(raw: str) -> str:
    s = raw.strip()
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        return s[1:-1]
    return s


def _parse_claude_agent_frontmatter(raw_text: str) -> tuple[dict[str, Any], str]:
    """Pure-stdlib YAML frontmatter parser for ``.claude/agents/*.md`` persona files."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise PersonaImportError("Persona file is empty")
    text = raw_text.replace("\r\n", "\n")
    lines = text.split("\n")
    if lines[0].strip() != "---":
        raise PersonaImportError("Persona file must begin with YAML frontmatter ('---')")
    end_idx = -1
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx < 0:
        raise PersonaImportError("Persona file is missing closing YAML frontmatter delimiter ('---')")

    fm_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :]).strip()
    meta: dict[str, Any] = {}
    idx = 0
    while idx < len(fm_lines):
        line = fm_lines[idx]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            idx += 1
            continue
        if ":" not in line or line.startswith((" ", "\t")):
            idx += 1
            continue
        key_raw, val_raw = line.split(":", 1)
        key = key_raw.strip()
        val_str = val_raw.strip()
        if not key:
            idx += 1
            continue

        if val_str in ("|", ">", "|-", ">-"):
            block_lines: list[str] = []
            idx += 1
            while idx < len(fm_lines):
                nxt = fm_lines[idx]
                if nxt.strip() and not nxt.startswith((" ", "\t")):
                    break
                block_lines.append(nxt.strip())
                idx += 1
            meta[key] = "\n".join(block_lines).strip()
            continue

        if val_str == "":
            # Check for indented block list
            items: list[str] = []
            j = idx + 1
            while j < len(fm_lines):
                nxt = fm_lines[j]
                nxt_s = nxt.strip()
                if not nxt_s or nxt_s.startswith("#"):
                    j += 1
                    continue
                if nxt.startswith((" ", "\t")) and nxt_s.startswith("- "):
                    items.append(_strip_yaml_scalar_quotes(nxt_s[2:]))
                    j += 1
                    continue
                break
            if items:
                meta[key] = items
                idx = j
                continue
            meta[key] = ""
            idx += 1
            continue

        if val_str.startswith("[") and val_str.endswith("]"):
            inner = val_str[1:-1].strip()
            if not inner:
                meta[key] = []
            else:
                meta[key] = [_strip_yaml_scalar_quotes(part) for part in inner.split(",") if _strip_yaml_scalar_quotes(part)]
            idx += 1
            continue

        low_val = val_str.lower()
        if low_val == "true":
            meta[key] = True
        elif low_val == "false":
            meta[key] = False
        elif low_val in ("null", "~"):
            meta[key] = None
        else:
            meta[key] = _strip_yaml_scalar_quotes(val_str)
        idx += 1

    return meta, body


def _claude_base_tool_name(tool_spec: str) -> str:
    s = str(tool_spec or "").strip()
    idx = s.find("(")
    if idx != -1:
        s = s[:idx].strip()
    return s.lower()


def _parse_claude_tool_list(raw_val: Any) -> list[str]:
    if raw_val is None or raw_val == "":
        return []
    if isinstance(raw_val, str):
        parts: list[str] = []
        buf: list[str] = []
        depth = 0
        for ch in raw_val:
            if ch == "(":
                depth += 1
                buf.append(ch)
            elif ch == ")":
                depth = max(0, depth - 1)
                buf.append(ch)
            elif ch == "," and depth == 0:
                tok = _strip_yaml_scalar_quotes("".join(buf))
                if tok:
                    parts.append(tok)
                buf = []
            else:
                buf.append(ch)
        tail = _strip_yaml_scalar_quotes("".join(buf))
        if tail:
            parts.append(tail)
        return parts
    if isinstance(raw_val, (list, tuple)):
        return [str(x).strip() for x in raw_val if str(x).strip()]
    raise PersonaImportError(f"tools/disallowedTools must be a string or list, got {type(raw_val).__name__}")


def _read_persona_file_safe(
    persona_path: Path | str,
    *,
    repo_root: Path | str | None = None,
    max_bytes: int = MAX_PERSONA_FILE_BYTES,
) -> tuple[Path, str]:
    """Read a regular persona markdown file with strict symlink and size guards."""
    raw_str = str(persona_path or "").strip()
    if not raw_str or "\x00" in raw_str:
        raise PersonaImportError("Invalid persona path")
    cand = Path(raw_str).expanduser()
    if not cand.is_absolute():
        if repo_root is not None:
            cand = Path(repo_root).expanduser() / cand
        else:
            cand = Path.cwd() / cand

    # Check symlink on target and every unresolved ancestor component BEFORE resolving
    if os.path.islink(str(cand)) or cand.is_symlink():
        raise PersonaImportError(f"Refusing symlinked persona file: {cand}")

    boundaries: list[Path] = []
    if repo_root is not None:
        raw_rr = Path(repo_root).expanduser()
        boundaries.append(raw_rr)
        try:
            res_rr = raw_rr.resolve()
            if res_rr != raw_rr:
                boundaries.append(res_rr)
        except OSError:
            pass
    try:
        raw_home = Path.home()
        boundaries.append(raw_home)
        res_home = raw_home.resolve()
        if res_home != raw_home:
            boundaries.append(res_home)
    except (OSError, RuntimeError) as exc:
        raise PersonaImportError(f"Failed to resolve user home boundary: {exc}") from exc

    matched_boundary = False
    for boundary in boundaries:
        try:
            rel_parent = cand.parent.relative_to(boundary)
        except ValueError:
            continue
        matched_boundary = True
        cur = boundary
        for part in rel_parent.parts:
            cur = cur / part
            if os.path.islink(str(cur)) or cur.is_symlink():
                raise PersonaImportError(f"Refusing symlinked directory in persona path: {cur}")
    if not matched_boundary:
        anchor = Path(cand.parent.anchor) if cand.parent.anchor else Path("/")
        cur = anchor
        for part in cand.parent.parts[1:] if cand.parent.anchor else cand.parent.parts:
            cur = cur / part
            if sys.platform == "darwin" and len(cur.parts) == 2 and cur.parts[1] in ("var", "tmp", "etc"):
                continue
            if os.path.islink(str(cur)) or cur.is_symlink():
                raise PersonaImportError(f"Refusing symlinked directory in persona path: {cur}")
    if os.path.islink(str(cand.parent)) or cand.parent.is_symlink():
        raise PersonaImportError(f"Refusing symlinked parent directory for persona file: {cand.parent}")

    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(cand), flags)
    except OSError as exc:
        raise PersonaImportError(f"Cannot safely open persona file {cand}: {exc}") from exc
    fh = None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise PersonaImportError(f"Persona path is not a regular file: {cand}")
        fh = os.fdopen(fd, "rb")
        with fh:
            raw_bytes = fh.read(max_bytes + 1)
    except PersonaImportError:
        if fh is None:
            try:
                os.close(fd)
            except OSError:
                pass
        raise
    except OSError as exc:
        if fh is None:
            try:
                os.close(fd)
            except OSError:
                pass
        raise PersonaImportError(f"Failed reading persona file {cand}: {exc}") from exc

    if len(raw_bytes) > max_bytes:
        raise PersonaImportError(f"Persona file {cand.name} exceeds {max_bytes} byte limit")
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PersonaImportError(f"Persona file {cand.name} is not valid UTF-8: {exc}") from exc
    return cand.resolve(), text


def map_claude_model_to_router_profile(
    model_hint: Any,
    *,
    repo_root: Path | str | None = None,
) -> dict[str, Any]:
    """Map ``haiku``/``sonnet``/``opus``/``inherit`` to a live ``eos_llm_router`` profile name."""
    try:
        import eos_llm_router  # noqa: PLC0415
    except ImportError:
        from . import eos_llm_router  # type: ignore[no-redef]

    eff_root = Path(repo_root).expanduser().resolve() if repo_root is not None else Path.cwd().resolve()
    cfg = eos_llm_router.load_effective_models_config(eff_root, surface="headless_worker")
    profiles = dict(cfg.get("profiles") or {})
    if "local_default" not in profiles:
        profiles["local_default"] = {"provider": "local", "model": "eos-local", "cost_tier": "zero", "enabled": True}
    enabled_profiles = {
        pname: pcfg
        for pname, pcfg in profiles.items()
        if isinstance(pcfg, dict) and bool(pcfg.get("enabled", True))
    } or {"local_default": profiles["local_default"]}

    surfaces = cfg.get("surfaces") or {}
    raw_hint = str(model_hint or "").strip()
    hint_low = raw_hint.lower()

    if not hint_low or hint_low == "inherit":
        surf_prof = str((surfaces.get("headless_worker") or {}).get("profile") or cfg.get("selected_profile") or "local_default").strip()
        chosen = surf_prof if surf_prof in enabled_profiles else "local_default"
        return {
            "model_hint": raw_hint or "inherit",
            "model_profile": chosen,
            "source": "inherit",
            "available_profiles": sorted(enabled_profiles.keys()),
        }

    # 1. Exact/case-insensitive profile name match
    for pname in enabled_profiles:
        if pname.lower() == hint_low:
            return {
                "model_hint": raw_hint,
                "model_profile": pname,
                "source": "direct",
                "available_profiles": sorted(enabled_profiles.keys()),
            }

    # 2. Substring match on configured profile's model slug (e.g. sonnet -> anthropic/claude-sonnet-4)
    for pname in sorted(enabled_profiles):
        pmodel = str(enabled_profiles[pname].get("model") or "").lower()
        if hint_low in pmodel and pname != "local_default":
            return {
                "model_hint": raw_hint,
                "model_profile": pname,
                "source": "model_match",
                "available_profiles": sorted(enabled_profiles.keys()),
            }

    # 3. Tier match for Claude shorthand (haiku -> low, sonnet -> standard, opus -> frontier)
    tier_preferences: dict[str, tuple[str, ...]] = {
        "haiku": ("low", "standard", "zero"),
        "sonnet": ("standard", "low", "frontier", "zero"),
        "opus": ("frontier", "standard", "low", "zero"),
    }
    prefs = tier_preferences.get(hint_low, ("standard", "low", "frontier", "zero"))
    for target_tier in prefs:
        candidates = [
            pname
            for pname, pcfg in sorted(enabled_profiles.items())
            if str(pcfg.get("cost_tier") or "").strip().lower() == target_tier and pname != "local_default"
        ]
        if candidates:
            return {
                "model_hint": raw_hint,
                "model_profile": candidates[0],
                "source": "tier_match",
                "available_profiles": sorted(enabled_profiles.keys()),
            }

    return {
        "model_hint": raw_hint,
        "model_profile": "local_default",
        "source": "fallback_local_default",
        "available_profiles": sorted(enabled_profiles.keys()),
    }


def parse_claude_agent_persona(
    persona_path: Path | str,
    *,
    repo_root: Path | str | None = None,
    name_override: str | None = None,
    role_override: str | None = None,
) -> dict[str, Any]:
    """Zero-trust parse & validate a ``.claude/agents/*.md`` persona definition."""
    resolved_path, raw_text = _read_persona_file_safe(persona_path, repo_root=repo_root)

    try:
        import eos_skills  # noqa: PLC0415
    except ImportError:
        from . import eos_skills  # type: ignore[no-redef]

    scan = eos_skills.scan_skill_content(raw_text, repo_root=repo_root)
    if not scan.get("clean"):
        findings = "; ".join(scan.get("findings") or ["trap_scan_failed"])
        raise PersonaImportError(f"Trap/policy scan rejected persona {resolved_path.name}: {findings}")

    fm, _body = _parse_claude_agent_frontmatter(raw_text)
    raw_name = str(name_override or fm.get("name") or resolved_path.stem).strip()
    if not raw_name or not _PERSONA_SLUG_RE.fullmatch(raw_name):
        raise PersonaImportError(f"Invalid persona name {raw_name!r}; must match {_PERSONA_SLUG_RE.pattern}")

    raw_perm = str(fm.get("permissionMode") if "permissionMode" in fm else (fm.get("permission_mode") or "default")).strip()
    perm_norm = raw_perm.lower().replace("-", "").replace("_", "")
    if perm_norm in _FORBIDDEN_CLAUDE_PERMISSION_MODES:
        raise PersonaImportError(
            f"Rejected unsafe permissionMode={raw_perm!r} in {resolved_path.name}: "
            f"'bypassPermissions' and 'dontAsk' are unconditionally forbidden."
        )

    tools_specified = "tools" in fm and fm.get("tools") not in (None, "", [])
    tools_list = _parse_claude_tool_list(fm.get("tools"))
    disallowed_list = _parse_claude_tool_list(
        fm.get("disallowedTools") if "disallowedTools" in fm else fm.get("disallowed_tools")
    )
    disallowed_exact_low = {t.strip().lower() for t in disallowed_list if t.strip()}
    disallowed_unscoped_low = {
        t.strip().lower() for t in disallowed_list if t.strip() and "(" not in t
    }

    if tools_specified:
        effective_tools = [
            t for t in tools_list
            if t.strip().lower() not in disallowed_exact_low
            and _claude_base_tool_name(t) not in disallowed_unscoped_low
        ]
        effective_base_low = {_claude_base_tool_name(t) for t in effective_tools}
        has_write = any(b in _CLAUDE_WRITE_CAPABLE_TOOLS for b in effective_base_low)
        has_bash = any(b in _CLAUDE_SHELL_TOOLS for b in effective_base_low)
    else:
        effective_tools = []
        has_bash = not bool(_CLAUDE_SHELL_TOOLS & disallowed_unscoped_low)
        core_writes = {"write", "edit", "multiedit", "notebookedit", "bash"}
        has_write = not (core_writes <= disallowed_unscoped_low)

    can_edit_code = bool(has_write)
    explicit_role = str(role_override or fm.get("role") or "").strip().lower()
    desc_low = str(fm.get("description") or "").lower()
    name_low = raw_name.lower()
    looks_readonly = (
        perm_norm == "plan"
        or explicit_role in _READONLY_ROLE_HINTS
        or any(tok in name_low for tok in ("review", "audit", "critic", "verif", "readonly", "read-only", "observer"))
        or ("read-only" in desc_low or "readonly" in desc_low)
        or (("write" in disallowed_unscoped_low or "edit" in disallowed_unscoped_low) and has_bash)
    )

    warnings: list[str] = []
    if has_bash and looks_readonly:
        warnings.append(
            f"Persona {raw_name!r} enables write-capable 'Bash' despite read-only role/intent "
            f"(enforcing can_edit_code=true); disallow 'Bash' in disallowedTools for strict read-only containment."
        )

    if explicit_role:
        role = explicit_role
    elif not can_edit_code:
        if any(tok in name_low for tok in ("critic", "review", "audit", "verif")):
            role = "critic"
        else:
            role = "observer"
    else:
        role = "engineer"

    model_res = map_claude_model_to_router_profile(fm.get("model"), repo_root=repo_root)
    if model_res["source"] == "fallback_local_default" and fm.get("model") not in (None, "", "inherit"):
        warnings.append(
            f"No configured paid/local profile matched model={fm.get('model')!r}; bound safely to 'local_default'."
        )

    persona_spec: dict[str, Any] = {
        "role": role,
        "can_edit_code": can_edit_code,
        "model_profile": model_res["model_profile"],
        "source_format": "claude_agent",
        "permission_mode": raw_perm or "default",
        "tools": effective_tools,
        "disallowed_tools": disallowed_list,
    }
    return {
        "ok": True,
        "name": raw_name,
        "source_path": str(resolved_path),
        "persona": persona_spec,
        "model_resolution": model_res,
        "warnings": warnings,
        "always_on_context_bytes": 0,
    }


def import_claude_agent_persona(
    persona_path: Path | str,
    *,
    repo_root: Path | str,
    name_override: str | None = None,
    role_override: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Import a ``.claude/agents/*.md`` persona into ``eos/eos_repo_config.yaml`` (0 B context bloat)."""
    root = Path(repo_root).expanduser().resolve()
    parsed = parse_claude_agent_persona(
        persona_path,
        repo_root=root,
        name_override=name_override,
        role_override=role_override,
    )
    cfg_path = root / "eos" / "eos_repo_config.yaml"
    if not dry_run:
        if os.path.islink(str(root / "eos")) or (root / "eos").is_symlink():
            raise PersonaImportError(f"Refusing symlinked eos directory: {root / 'eos'}")
        if os.path.islink(str(cfg_path)) or cfg_path.is_symlink():
            raise PersonaImportError(f"Refusing symlinked repo config: {cfg_path}")
        try:
            import eos_config  # noqa: PLC0415
        except ImportError:
            from . import eos_config  # type: ignore[no-redef]
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        existing_cfg: dict[str, Any] = {}
        if cfg_path.is_file():
            loaded = eos_config.yaml_safe_load(cfg_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                existing_cfg = loaded
        personas_map = existing_cfg.get("personas")
        if not isinstance(personas_map, dict):
            personas_map = {}
        personas_map[parsed["name"]] = parsed["persona"]
        existing_cfg["personas"] = personas_map
        eos_config._atomic_write_yaml_mapping(cfg_path, existing_cfg)
        eos_config._CONFIG = None

    return {
        **parsed,
        "dry_run": bool(dry_run),
        "config_path": str(cfg_path),
    }


__all__ = [
    "ConsentRequiredError",
    "DEFAULT_PROTECTED_PATHS",
    "MAX_PERSONA_FILE_BYTES",
    "PersonaImportError",
    "PersonaPermissionError",
    "TRUST_TIERS",
    "approvals_path",
    "canonical_card_execution_hash",
    "check_persona_claim_permission",
    "compute_trust_tier",
    "fence_untrusted",
    "find_modified_holdout_paths",
    "get_holdout_paths",
    "import_claude_agent_persona",
    "is_broad_wildcard_pattern",
    "is_card_approved",
    "is_doc_or_spec_path",
    "load_holdout_config",
    "load_local_approvals",
    "map_claude_model_to_router_profile",
    "matches_holdout_path",
    "parse_claude_agent_persona",
    "record_card_approval",
    "resolve_agent_persona",
    "sanitize_untrusted_text",
    "scan_suspicious_content",
    "strip_history_section",
]
