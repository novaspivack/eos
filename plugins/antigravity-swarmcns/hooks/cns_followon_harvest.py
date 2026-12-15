#!/usr/bin/env python3
"""Cross-IDE Stop / AfterResponse follow-on harvester hook.

Pure Python 3.9+ stdlib only (no PyYAML, no network, no subprocesses).
Always fails open by outputting ``{}`` and exiting ``0`` on any error or non-SwarmCNS workspace.

Modes:
  - Default (``auto_harvest``): Atomically ingests unlogged ``## Follow-on tasks`` bullets and
    fenced ``cns-followons`` blocks into ``0o600`` ``.cns-board/followons.json`` with SHA-256
    ``harvest_key`` deduplication and returns ``{}``.
  - Strict (``CNS_FOLLOWON_STRICT=1`` or ``strict_stop_hook: true`` in repo config): If unlogged
    follow-on items exist and ``stop_hook_active`` is falsy, returns a single-shot Claude/IDE
    Stop block payload ``{"decision": "block", "reason": "..."}`` (never loops when
    ``stop_hook_active`` is truthy).
"""

from __future__ import annotations

import contextlib
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
from typing import Any, Iterator

try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - Windows fallback
    _fcntl = None

_SCHEMA_VERSION = 1
_MAX_OPEN_ENTRIES = 500
_MAX_TITLE_CHARS = 200
_MAX_TEXT_CHARS = 1200
_MAX_TRANSCRIPT_TAIL_BYTES = 65536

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

_FOLLOWON_KINDS: tuple[str, ...] = ("explicit", "implied", "bug", "decision")
_FOLLOWON_SEVERITIES: tuple[str, ...] = ("P0", "P1", "P2", "P3")

_FENCE_BLOCK_RE = re.compile(
    r"(?:```|~~~)[ \t]*cns-followons[ \t]*\r?\n(.*?)\r?\n[ \t]*(?:```|~~~)",
    re.DOTALL | re.IGNORECASE,
)
_FENCE_LINE_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})(.*)$")
_HEADING_LINE_RE = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*$")
_FOLLOWON_SECTION_HEADING_RE = re.compile(
    r"^follow-?on\s+tasks(?:\s*\([^)]*\))?(?:\s*[:\u2014\u2013-].*)?$",
    re.IGNORECASE,
)
_BULLET_LINE_RE = re.compile(r"^([ \t]*)(?:[-*+]|\d+[.)])[ \t]+(.*)$")
_FILED_ID_TOKEN = r"(?:FO-\d{8}-\d+|INB-\d+|BUG-\d+|RDM-\d+|S\d+-\d+)"
_LEADING_FO_ID_RE = re.compile(
    r"^(?:[\[(]|\*\*|\([a-z0-9]+\)\s*)*\s*FO-\d{8}-\d+\b",
    re.IGNORECASE,
)
_LEADING_CARD_ID_RE = re.compile(
    r"^(?:\*\*|\[)?(?:INB-\d+|BUG-\d+|RDM-\d+|S\d+-\d+)(?:\]|\*\*)?\s*[:\u2014\u2013-]",
    re.IGNORECASE,
)
_FILED_REF_RE = re.compile(
    rf"(?:\([^)]*\b(?:filed|carded|logged|tracked|promoted)\b[^)]*\b{_FILED_ID_TOKEN}\b[^)]*\)"
    rf"|\b(?:filed|carded|logged|tracked)\s+(?:as|in|under)\s+(?:[A-Za-z0-9_-]+/)?{_FILED_ID_TOKEN}\b"
    rf"|\bpromoted\s+to\s+(?:[A-Za-z0-9_-]+/)?{_FILED_ID_TOKEN}\b"
    rf"|\(\s*FO-\d{{8}}-\d+\s*\))",
    re.IGNORECASE,
)
_BOLD_COLON_OUTSIDE_RE = re.compile(r"^\*\*([^*]{1,64}?)\*\*\s*:\s*(.+)$")
_BOLD_COLON_INSIDE_RE = re.compile(r"^\*\*([^*]{1,64}?):\*\*\s*(.+)$")
_LABEL_PREFIX_RE = re.compile(
    r"^(?:optional(?:\b.*)?|explicit(?:\b.*)?|implied(?:\b.*)?|bugs?(?:\b.*)?|"
    r"pre-existing(?:\s+bug)?(?:\b.*)?|decisions?(?:\b.*)?|open\s+decisions?(?:\b.*)?|"
    r"follow-?ons?(?:\b.*)?|follow-?ups?(?:\b.*)?|actions?(?:\b.*)?|ripples?(?:\b.*)?|"
    r"notes?(?:\b.*)?|next(?:\b.*)?|recommended(?:\b.*)?|tier\s*\d(?:\b.*)?|"
    r"p[0-3]|[a-z]|\([a-z0-9]+\))$",
    re.IGNORECASE,
)
_BRACKET_KIND_RE = re.compile(r"^\[(explicit|implied|bug|decision|p[0-3])\]\s*(.+)$", re.IGNORECASE)
_PLAIN_KIND_COLON_RE = re.compile(
    r"^(explicit|implied|bug|pre-existing\s+bug|decision|optional(?:\s+follow-?up)?)\s*:\s*(.+)$",
    re.IGNORECASE,
)
_SEVERITY_TAG_RE = re.compile(r"^[\[(](P[0-3])[\])]\s*(.+)$", re.IGNORECASE)
_NOOP_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"^none(?:\s*[\u2014\u2013.,:(]|\s+-\s+|\s+(?:checked|found|needed|identified|required|applicable|at this time|yet|so far)\b|$)",
        re.IGNORECASE,
    ),
    re.compile(r"^n/?a(?:\s*[\u2014\u2013.,:(]|\s+-\s+|$)", re.IGNORECASE),
    re.compile(
        r"^no\s+(?:explicit\s+|implied\s+|further\s+|remaining\s+|additional\s+|new\s+)?follow-?ons?"
        r"(?:\s+(?:tasks?|items?|actions?))?(?:\s+(?:found|needed|required|identified|to report))?\.?$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^no\s+(?:further\s+|remaining\s+|additional\s+)?(?:tasks?|items?|actions?)(?:\s+(?:found|needed|required))?\.?$",
        re.IGNORECASE,
    ),
    re.compile(r"^nothing(?:\s+(?:further|remaining|left|to\s+follow\s+up))?\.?$", re.IGNORECASE),
)

_HOME_TAIL_RE = re.compile(r"(?:/Users/[A-Za-z0-9._-]+|/home/[A-Za-z0-9._-]+)(?=/|\b|$)")
_SECRET_RES: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"),
)
_STRICT_CFG_RE = re.compile(r"^[ \t]*strict_stop_hook[ \t]*:[ \t]*true(?:[ \t]*(?:#.*)?)$", re.IGNORECASE | re.MULTILINE)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _utc_iso(dt: datetime | None = None) -> str:
    return (dt or _utc_now()).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _scrub_text(raw: Any, *, max_chars: int = _MAX_TEXT_CHARS, single_line: bool = False) -> str:
    if raw is None:
        return ""
    text = str(raw).replace("\x00", "")
    for pat in _SECRET_RES:
        text = pat.sub("[REDACTED]", text)
    text = _HOME_TAIL_RE.sub("[REDACTED]", text)
    try:
        home_str = str(Path.home())
    except Exception:
        home_str = ""
    if home_str and len(home_str) > 1:
        text = text.replace(home_str, "[REDACTED]")
    if single_line:
        text = " ".join(text.splitlines())
    text = text.strip()
    if max_chars > 0 and len(text) > max_chars:
        text = text[:max_chars].rstrip()
    return text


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


def _discover_cns_root(payload: dict[str, Any]) -> Path | None:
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
    if not raw_paths:
        try:
            raw_paths.append(os.getcwd())
        except OSError:
            return None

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
        if common_root is not None and _is_cns_repo_root(common_root):
            return common_root
        for cand in (p, *p.parents):
            if _is_cns_repo_root(cand):
                return cand
    return None


def _is_strict_mode(repo_root: Path) -> bool:
    if os.environ.get("CNS_FOLLOWON_STRICT", "").strip() == "1":
        return True
    for rel in ("cns/cns_repo_config.yaml", "eos/eos_repo_config.yaml"):
        cfg_path = repo_root / rel
        try:
            if cfg_path.is_file() and not cfg_path.is_symlink():
                txt = cfg_path.read_text(encoding="utf-8", errors="replace")
                if _STRICT_CFG_RE.search(txt):
                    return True
        except OSError:
            pass
    return False


def _extract_text_from_content_val(val: Any) -> str:
    if isinstance(val, str):
        return val
    if isinstance(val, dict):
        for k in ("text", "content", "output_text", "message", "value"):
            sub = val.get(k)
            if isinstance(sub, str) and sub.strip():
                return sub
            if isinstance(sub, list):
                joined = _extract_text_from_content_val(sub)
                if joined:
                    return joined
    if isinstance(val, list):
        parts: list[str] = []
        for item in val:
            if isinstance(item, str) and item.strip():
                parts.append(item)
            elif isinstance(item, dict):
                t = str(item.get("type") or "").strip().lower()
                if t in ("", "text", "output_text", "markdown"):
                    sub = _extract_text_from_content_val(item)
                    if sub:
                        parts.append(sub)
        return "\n".join(parts)
    return ""


def _extract_assistant_text_from_transcript_chunk(chunk_text: str, *, last_only: bool = False) -> str:
    lines = [ln for ln in chunk_text.splitlines() if ln.strip()]
    if not lines:
        return ""
    json_objs: list[dict[str, Any]] = []
    parsed_any_json = False
    for ln in lines:
        s = ln.strip()
        if not s.startswith("{"):
            if not parsed_any_json:
                return chunk_text
            continue
        try:
            obj = json.loads(s)
        except ValueError:
            if not parsed_any_json:
                return chunk_text
            continue
        if isinstance(obj, dict):
            parsed_any_json = True
            json_objs.append(obj)

    if not parsed_any_json:
        return chunk_text

    extracted_msgs: list[str] = []
    for obj in json_objs:
        src = str(obj.get("source") or "").strip().upper()
        typ = str(obj.get("type") or "").strip().upper()
        role = str(obj.get("role") or "").strip().lower()
        msg_obj = obj.get("message") if isinstance(obj.get("message"), dict) else {}
        payload_obj = obj.get("payload") if isinstance(obj.get("payload"), dict) else {}
        msg_role = str(msg_obj.get("role") or payload_obj.get("role") or "").strip().lower()

        if src in ("SYSTEM", "USER") or role in ("system", "user") or msg_role in ("system", "user"):
            continue
        if typ in ("SYSTEM_MESSAGE", "USER_INPUT", "GENERIC", "TOOL_RESULT", "TOOL_USE"):
            continue

        is_assistant = (
            (src == "MODEL" and typ in ("PLANNER_RESPONSE", "ASSISTANT", ""))
            or role == "assistant"
            or msg_role == "assistant"
            or typ in ("ASSISTANT", "RESPONSE_ITEM")
            or any(k in obj for k in ("last_assistant_message", "assistantMessage", "assistant"))
        )
        if not is_assistant and (src or role or msg_role or typ):
            continue

        txt = ""
        for cand_key in ("last_assistant_message", "assistantMessage", "assistant", "content", "text", "response"):
            if cand_key in obj:
                txt = _extract_text_from_content_val(obj[cand_key])
                if txt.strip():
                    break
        if not txt.strip() and msg_obj:
            txt = _extract_text_from_content_val(msg_obj.get("content") or msg_obj.get("text"))
        if not txt.strip() and payload_obj:
            txt = _extract_text_from_content_val(payload_obj.get("content") or payload_obj.get("text"))
        if txt.strip():
            extracted_msgs.append(txt)

    if not extracted_msgs:
        return ""
    return extracted_msgs[-1] if last_only else "\n\n".join(extracted_msgs)


def _extract_message_text(payload: dict[str, Any]) -> str:
    for key in ("last_assistant_message", "assistantMessage", "assistant_message", "response", "text", "message", "output"):
        if key in payload and payload[key] is not None:
            txt = _extract_text_from_content_val(payload[key])
            if txt.strip():
                return txt

    tx_raw = payload.get("transcript_path") or payload.get("transcriptPath")
    if isinstance(tx_raw, str) and tx_raw.strip():
        try:
            tx_path = Path(tx_raw.strip()).expanduser()
            if tx_path.is_file() and not tx_path.is_symlink():
                size = tx_path.stat().st_size
                with tx_path.open("rb") as fh:
                    if size > _MAX_TRANSCRIPT_TAIL_BYTES:
                        fh.seek(size - _MAX_TRANSCRIPT_TAIL_BYTES)
                        raw_bytes = fh.read(_MAX_TRANSCRIPT_TAIL_BYTES)
                        nl = raw_bytes.find(b"\n")
                        if nl != -1 and nl + 1 < len(raw_bytes):
                            raw_bytes = raw_bytes[nl + 1 :]
                    else:
                        raw_bytes = fh.read(_MAX_TRANSCRIPT_TAIL_BYTES)
                chunk_text = raw_bytes.decode("utf-8", errors="replace")
                return _extract_assistant_text_from_transcript_chunk(chunk_text, last_only=True)
        except OSError:
            return ""
    return ""


def _infer_kind_from_label(label: str) -> str | None:
    low = label.strip().lower()
    if not low:
        return None
    if any(tok in low for tok in ("bug", "defect", "regression")):
        return "bug"
    if "decision" in low:
        return "decision"
    if "explicit" in low:
        return "explicit"
    if "implied" in low:
        return "implied"
    return None


def _is_noop_followon_text(text: str) -> bool:
    clean = " ".join(str(text or "").strip().split())
    if not clean:
        return True
    return any(pat.match(clean) for pat in _NOOP_PATTERNS)


def _is_already_filed_bullet(raw: str) -> bool:
    s = str(raw or "").strip()
    if not s:
        return True
    if _LEADING_FO_ID_RE.match(s) or _LEADING_CARD_ID_RE.match(s):
        return True
    return bool(_FILED_REF_RE.search(s))


def _parse_markdown_followon_bullet(
    raw_text: str,
    extra_lines: list[str],
    *,
    section_kind_hint: str | None = None,
) -> dict[str, Any] | None:
    text = str(raw_text or "").strip()
    if not text:
        return None
    if re.match(r"^\[[xX]\]\s+", text):
        return None
    text = re.sub(r"^\[ \]\s+", "", text).strip()
    if _is_already_filed_bullet(text):
        return None

    text = re.sub(r"^\([a-z0-9]{1,3}\)\s+", "", text, flags=re.IGNORECASE).strip()
    inferred_kind: str | None = section_kind_hint
    inferred_sev = "P2"

    for _ in range(4):
        if not text:
            break
        m_sub = re.match(r"^\*\*\([a-z0-9]{1,3}\)\*\*\s*(.+)$", text, flags=re.IGNORECASE)
        if m_sub:
            text = m_sub.group(1).strip()
            continue
        m_sev = _SEVERITY_TAG_RE.match(text)
        if m_sev:
            inferred_sev = m_sev.group(1).upper()
            text = m_sev.group(2).strip()
            continue
        m_brk = _BRACKET_KIND_RE.match(text)
        if m_brk:
            tok = m_brk.group(1).lower()
            if tok.startswith("p"):
                inferred_sev = tok.upper()
            else:
                inferred_kind = tok
            text = m_brk.group(2).strip()
            continue
        m_bold = _BOLD_COLON_INSIDE_RE.match(text) or _BOLD_COLON_OUTSIDE_RE.match(text)
        if m_bold:
            label = m_bold.group(1).strip()
            rest = m_bold.group(2).strip()
            lbl_kind = _infer_kind_from_label(label)
            if lbl_kind is not None and inferred_kind is None:
                inferred_kind = lbl_kind
            if _LABEL_PREFIX_RE.match(label):
                text = rest
                continue
            text = f"{label}: {rest}"
            break
        m_plain = _PLAIN_KIND_COLON_RE.match(text)
        if m_plain:
            lbl_kind = _infer_kind_from_label(m_plain.group(1))
            if lbl_kind is not None and inferred_kind is None:
                inferred_kind = lbl_kind
            text = m_plain.group(2).strip()
            continue
        break

    if text.startswith("**") and text.endswith("**") and text.count("**") == 2:
        text = text[2:-2].strip()
    if text.endswith(":") and "://" not in text[-6:]:
        text = text[:-1].strip()
    if _is_already_filed_bullet(text) or _is_noop_followon_text(text):
        return None

    if inferred_kind is None:
        low_title = text.lower()
        if re.search(r"\b(?:pre-existing\s+bug|bug\s+fix)\b", low_title) or re.match(
            r"^(?:fix\s+bug|bug\b|regression\s*:)", low_title
        ):
            inferred_kind = "bug"
        elif re.match(r"^(?:decide|decision|choose\s+whether)\b", low_title):
            inferred_kind = "decision"
        else:
            inferred_kind = "implied"

    summary = "\n".join(
        ln.strip() for ln in extra_lines if ln and ln.strip() and not _is_already_filed_bullet(ln)
    ).strip()
    return {"kind": inferred_kind, "severity": inferred_sev, "title": text, "summary": summary}


def extract_followons_from_text(text: str) -> list[dict[str, Any]]:
    if not text:
        return []
    raw_str = str(text)
    items: list[dict[str, Any]] = []
    seen_titles: set[str] = set()

    for match in _FENCE_BLOCK_RE.finditer(raw_str):
        block = match.group(1).strip()
        if not block:
            continue
        try:
            parsed = json.loads(block)
        except ValueError:
            continue
        entries: list[dict[str, Any]] = []
        if isinstance(parsed, list):
            entries = [dict(e) for e in parsed if isinstance(e, dict)]
        elif isinstance(parsed, dict):
            nested = parsed.get("followons")
            if isinstance(nested, list):
                entries = [dict(e) for e in nested if isinstance(e, dict)]
            else:
                entries = [dict(parsed)]
        for entry in entries:
            raw_title = str(entry.get("title") or entry.get("text") or "").strip()
            if not raw_title or _is_noop_followon_text(raw_title):
                continue
            raw_kind = str(entry.get("kind") or "implied").strip().lower()
            norm_kind = raw_kind if raw_kind in _FOLLOWON_KINDS else "implied"
            raw_sev = str(entry.get("severity") or "P2").strip().upper()
            norm_sev = raw_sev if raw_sev in _FOLLOWON_SEVERITIES else "P2"
            clean_entry = dict(entry)
            clean_entry["kind"] = norm_kind
            clean_entry["severity"] = norm_sev
            clean_entry["title"] = raw_title
            norm_key = " ".join(raw_title.lower().split())
            if norm_key not in seen_titles:
                seen_titles.add(norm_key)
                items.append(clean_entry)

    in_fence = False
    fence_char = ""
    fence_len = 0
    in_section = False
    section_level = 0
    section_kind_hint: str | None = None
    base_indent: int | None = None
    current_bullet: dict[str, Any] | None = None

    def _flush_bullet() -> None:
        nonlocal current_bullet
        if current_bullet is None:
            return
        parsed_b = _parse_markdown_followon_bullet(
            current_bullet["raw"],
            current_bullet["extra"],
            section_kind_hint=current_bullet["hint"],
        )
        current_bullet = None
        if parsed_b is None:
            return
        norm_key = " ".join(parsed_b["title"].lower().split())
        if norm_key and norm_key not in seen_titles:
            seen_titles.add(norm_key)
            items.append(parsed_b)

    for line in raw_str.splitlines():
        fm = _FENCE_LINE_RE.match(line)
        if fm:
            marker = fm.group(1)
            trailing = fm.group(2).strip()
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
                continue
            if marker[0] == fence_char and len(marker) >= fence_len and not trailing:
                in_fence = False
                fence_char = ""
                fence_len = 0
                continue
        if in_fence:
            continue

        hm = _HEADING_LINE_RE.match(line)
        if hm:
            level = len(hm.group(1))
            htext = hm.group(2).strip()
            if _FOLLOWON_SECTION_HEADING_RE.match(htext):
                _flush_bullet()
                in_section = True
                section_level = level
                section_kind_hint = None
                base_indent = None
                continue
            if in_section:
                _flush_bullet()
                if level <= section_level:
                    in_section = False
                    section_level = 0
                    section_kind_hint = None
                    base_indent = None
                else:
                    section_kind_hint = _infer_kind_from_label(htext)
                    base_indent = None
            continue

        if not in_section:
            continue

        bm = _BULLET_LINE_RE.match(line)
        if bm:
            indent = len(bm.group(1).expandtabs(2))
            body = bm.group(2)
            if base_indent is None:
                base_indent = indent
            if indent <= base_indent + 1:
                _flush_bullet()
                current_bullet = {"raw": body, "extra": [], "hint": section_kind_hint}
            elif current_bullet is not None:
                sub_clean = body.strip()
                if sub_clean:
                    current_bullet["extra"].append(sub_clean)
            continue

        stripped = line.strip()
        if not stripped:
            continue
        if current_bullet is not None:
            if line.startswith((" ", "\t")):
                current_bullet["extra"].append(stripped)
            else:
                _flush_bullet()

    _flush_bullet()
    return items


def _compute_harvest_key(source_session: str, title: str) -> str:
    clean_session = str(source_session or "").strip()
    norm_title = " ".join(str(title or "").lower().split())
    return hashlib.sha256(f"{clean_session}|{norm_title}".encode("utf-8")).hexdigest()[:24]


def _compute_dedup_fingerprint(kind: str, title: str, owns_paths: list[str]) -> str:
    payload = {
        "kind": str(kind).strip().lower(),
        "title": " ".join(str(title).lower().split()),
        "source_epic": "",
        "source_card": "",
        "source_stream": "",
        "source_chain": "",
        "unblocks_chain": "",
        "unblocks_stream": "",
        "owns_paths": sorted(str(p).strip() for p in owns_paths if str(p).strip()),
    }
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    return f"sha256:{digest}"


def _followons_read_path(repo_root: Path) -> Path:
    primary = repo_root / ".cns-board" / "followons.json"
    if primary.exists() or primary.is_symlink():
        return primary
    legacy = repo_root / ".eos-board" / "followons.json"
    if legacy.exists() and not legacy.is_symlink():
        return legacy
    return primary


def _load_ledger_unlocked(repo_root: Path) -> dict[str, Any]:
    path = _followons_read_path(repo_root)
    if not path.is_file() or path.is_symlink():
        return {"schema_version": _SCHEMA_VERSION, "daily_counters": {}, "overflow_alert": None, "items": []}
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
        if not raw.strip():
            return {"schema_version": _SCHEMA_VERSION, "daily_counters": {}, "overflow_alert": None, "items": []}
        data = json.loads(raw)
        if not isinstance(data, dict):
            return {"schema_version": _SCHEMA_VERSION, "daily_counters": {}, "overflow_alert": None, "items": []}
        items = data.get("items") if isinstance(data.get("items"), list) else []
        counters = data.get("daily_counters") if isinstance(data.get("daily_counters"), dict) else {}
        return {
            "schema_version": int(data.get("schema_version") or _SCHEMA_VERSION),
            "daily_counters": dict(counters),
            "overflow_alert": data.get("overflow_alert"),
            "items": [dict(it) for it in items if isinstance(it, dict)],
        }
    except (OSError, ValueError):
        return {"schema_version": _SCHEMA_VERSION, "daily_counters": {}, "overflow_alert": None, "items": []}


@contextlib.contextmanager
def _followon_flock(bdir: Path) -> Iterator[None]:
    bdir.mkdir(parents=True, exist_ok=True)
    lock_file = bdir / ".followons.lock"
    if lock_file.is_symlink():
        raise OSError(f"Refusing symlinked lockfile {lock_file}")
    with lock_file.open("a+", encoding="utf-8") as fh:
        if os.name != "nt":
            try:
                os.chmod(lock_file, 0o600)
            except OSError:
                pass
        if _fcntl is not None:
            _fcntl.flock(fh.fileno(), _fcntl.LOCK_EX)
        try:
            yield
        finally:
            if _fcntl is not None:
                _fcntl.flock(fh.fileno(), _fcntl.LOCK_UN)


def _atomic_write_json_0600(path: Path, data: dict[str, Any]) -> None:
    if path.parent.is_symlink() or path.is_symlink():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_raw = tempfile.mkstemp(prefix=".followons.", suffix=".tmp", dir=str(path.parent))
    tmp = Path(tmp_raw)
    try:
        if os.name != "nt":
            try:
                os.chmod(tmp, 0o600)
            except OSError:
                pass
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
            fh.flush()
        os.replace(tmp, path)
        if os.name != "nt":
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def _next_followon_id_unlocked(ledger: dict[str, Any], now_dt: datetime) -> str:
    day = now_dt.strftime("%Y%m%d")
    prefix = f"FO-{day}-"
    counters = ledger.setdefault("daily_counters", {})
    seq = int(counters.get(day) or 0) + 1
    existing_ids = {str(it.get("id") or "") for it in (ledger.get("items") or ())}
    for eid in existing_ids:
        if eid.startswith(prefix):
            tail = eid[len(prefix) :]
            if tail.isdigit():
                seq = max(seq, int(tail, 10) + 1)
    while f"{prefix}{seq:03d}" in existing_ids:
        seq += 1
    counters[day] = seq
    return f"{prefix}{seq:03d}"


def _auto_harvest_items(
    repo_root: Path,
    extracted: list[dict[str, Any]],
    *,
    session_id: str,
    agent: str,
) -> int:
    if not extracted:
        return 0
    bdir = repo_root / ".cns-board"
    if bdir.is_symlink():
        return 0
    write_path = bdir / "followons.json"
    if write_path.is_symlink():
        return 0

    now_dt = _utc_now()
    now_iso = _utc_iso(now_dt)
    clean_session = _scrub_text(session_id, max_chars=128, single_line=True)
    clean_agent = _scrub_text(agent or "stop-hook", max_chars=128, single_line=True) or "stop-hook"

    added = 0
    with _followon_flock(bdir):
        ledger = _load_ledger_unlocked(repo_root)
        items = ledger["items"]
        existing_harvest_keys = {
            str(it.get("harvest_key") or "").strip()
            for it in items
            if str(it.get("harvest_key") or "").strip()
        }
        existing_open_fps = {
            str(it.get("dedup_fingerprint") or "").strip()
            for it in items
            if str(it.get("status") or "open") == "open"
            and str(it.get("dedup_fingerprint") or "").strip()
        }
        existing_open_titles = {
            " ".join(str(it.get("title") or "").lower().split())
            for it in items
            if str(it.get("status") or "open") == "open" and str(it.get("title") or "").strip()
        }
        open_count = sum(1 for it in items if str(it.get("status") or "open") == "open")
        dirty = False

        for raw in extracted:
            raw_kind = str(raw.get("kind") or "implied").strip().lower()
            norm_kind = raw_kind if raw_kind in _FOLLOWON_KINDS else "implied"
            raw_sev = str(raw.get("severity") or "P2").strip().upper()
            norm_sev = raw_sev if raw_sev in _FOLLOWON_SEVERITIES else "P2"
            clean_title = _scrub_text(raw.get("title"), max_chars=_MAX_TITLE_CHARS, single_line=True)
            if not clean_title:
                continue

            harvest_key = _compute_harvest_key(clean_session, clean_title)
            norm_title = " ".join(clean_title.lower().split())
            if harvest_key in existing_harvest_keys or norm_title in existing_open_titles:
                continue

            owns_raw = raw.get("owns_paths")
            owns_paths = (
                [str(p).strip().replace("\\", "/") for p in owns_raw if str(p).strip()]
                if isinstance(owns_raw, list)
                else []
            )
            fingerprint = _compute_dedup_fingerprint(norm_kind, clean_title, owns_paths)
            if fingerprint in existing_open_fps:
                continue
            if open_count >= _MAX_OPEN_ENTRIES:
                break

            clean_summary = _scrub_text(raw.get("summary"), max_chars=_MAX_TEXT_CHARS, single_line=False)
            clean_rec = _scrub_text(raw.get("recommendation"), max_chars=_MAX_TEXT_CHARS, single_line=False)
            raw_opts = raw.get("options") if isinstance(raw.get("options"), list) else []
            clean_opts = [
                _scrub_text(o, max_chars=200, single_line=True)
                for o in raw_opts[:6]
                if _scrub_text(o, max_chars=200, single_line=True)
            ]
            raw_tags = raw.get("tags") if isinstance(raw.get("tags"), list) else []
            clean_tags = [
                _scrub_text(t, max_chars=64, single_line=True)
                for t in raw_tags[:24]
                if _scrub_text(t, max_chars=64, single_line=True)
            ]

            vis = "public"
            raw_vis = str(raw.get("visibility") or "").strip().lower()
            if raw_vis in ("repo_private", "local_private", "private"):
                vis = "local_private" if raw_vis in ("local_private", "private") else "repo_private"
            for op in owns_paths:
                low_op = op.lstrip("./").lower()
                if low_op.startswith((".cns-local/", ".eos-local/", "internal/private/", "internal/founder-private/")):
                    vis = "local_private"
                    break

            fid = _next_followon_id_unlocked(ledger, now_dt)
            record = {
                "id": fid,
                "schema_version": _SCHEMA_VERSION,
                "kind": norm_kind,
                "severity": norm_sev,
                "status": "open",
                "title": clean_title,
                "summary": clean_summary,
                "recommendation": clean_rec,
                "options": clean_opts,
                "source_epic": "",
                "source_card": "",
                "source_stream": "",
                "source_swarm": "",
                "source_chain": "",
                "source_run_id": clean_session,
                "source_session": clean_session,
                "created_by": clean_agent,
                "created_at": now_iso,
                "updated_at": now_iso,
                "seen_count": 1,
                "visibility": vis,
                "trust_tier": "local_self",
                "owns_paths": owns_paths,
                "touches_protected_path": False,
                "tags": clean_tags,
                "autopilot_tier": "tier_3_human" if norm_kind == "decision" else "tier_2_card",
                "unblocks_chain": "",
                "unblocks_stream": "",
                "resolution": None,
                "resolved_by": None,
                "resolved_via": None,
                "resolved_at": None,
                "promoted_card_ref": None,
                "decision_id": None,
                "dedup_fingerprint": fingerprint,
                "harvest_key": harvest_key,
            }
            items.append(record)
            existing_harvest_keys.add(harvest_key)
            existing_open_fps.add(fingerprint)
            existing_open_titles.add(norm_title)
            open_count += 1
            added += 1
            dirty = True

        if dirty:
            ledger["overflow_alert"] = None
            _atomic_write_json_0600(write_path, ledger)
    return added


def _find_unlogged_items(repo_root: Path, extracted: list[dict[str, Any]], *, session_id: str) -> list[dict[str, Any]]:
    ledger = _load_ledger_unlocked(repo_root)
    items = ledger.get("items") or []
    existing_harvest_keys = {
        str(it.get("harvest_key") or "").strip()
        for it in items
        if str(it.get("harvest_key") or "").strip()
    }
    existing_open_titles = {
        " ".join(str(it.get("title") or "").lower().split())
        for it in items
        if str(it.get("status") or "open") == "open" and str(it.get("title") or "").strip()
    }
    unlogged: list[dict[str, Any]] = []
    for raw in extracted:
        clean_title = _scrub_text(raw.get("title"), max_chars=_MAX_TITLE_CHARS, single_line=True)
        if not clean_title:
            continue
        hkey = _compute_harvest_key(session_id, clean_title)
        norm_title = " ".join(clean_title.lower().split())
        if hkey in existing_harvest_keys or norm_title in existing_open_titles:
            continue
        unlogged.append({**raw, "title": clean_title})
    return unlogged


def run_hook(stdin_text: str) -> dict[str, Any]:
    """Process one Stop / AfterResponse JSON payload and return a hook response dict."""
    if not stdin_text or not stdin_text.strip():
        return {}
    try:
        payload = json.loads(stdin_text)
    except ValueError:
        return {}
    if not isinstance(payload, dict):
        return {}

    repo_root = _discover_cns_root(payload)
    if repo_root is None:
        return {}

    session_id = _detect_session_id(payload)
    agent = str(payload.get("agent") or os.environ.get("CNS_AGENT") or f"session-{session_id[:8]}").strip()
    msg_text = _extract_message_text(payload)
    if not msg_text.strip():
        return {}

    extracted = extract_followons_from_text(msg_text)
    if not extracted:
        return {}

    if _is_strict_mode(repo_root):
        if bool(payload.get("stop_hook_active") or payload.get("stopHookActive")):
            return {}
        unlogged = _find_unlogged_items(repo_root, extracted, session_id=session_id)
        if not unlogged:
            return {}
        preview = "; ".join(it["title"] for it in unlogged[:5])
        more = f" (+{len(unlogged) - 5} more)" if len(unlogged) > 5 else ""
        return {
            "decision": "block",
            "reason": (
                f"SwarmCNS Stop hook (strict mode): {len(unlogged)} unlogged follow-on item(s) detected: "
                f"{preview}{more}. Record them with `cns followon add` or `cns release --followon`."
            ),
        }

    try:
        _auto_harvest_items(repo_root, extracted, session_id=session_id, agent=agent)
    except OSError:
        return {}
    return {}


def main() -> int:
    try:
        stdin_text = sys.stdin.read()
        result = run_hook(stdin_text)
    except Exception:
        result = {}
    sys.stdout.write(json.dumps(result) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
