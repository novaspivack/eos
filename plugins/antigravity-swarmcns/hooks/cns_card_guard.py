#!/usr/bin/env python3
"""Cross-IDE PreToolUse mechanical guard blocking raw hand-written SwarmCNS cards & epics.

Supports both Antigravity (`toolCall.name` + `toolCall.args` -> protojson
`{"decision": "deny", "reason": "..."}`) and Claude Code / Cursor
(`tool_name` + `tool_input` -> `hookSpecificOutput.permissionDecision`).

Pure Python 3 stdlib only (zero network, zero PyYAML, zero subprocesses).
Always fails open (exit `0`) on malformed input, non-SwarmCNS files, edit tools on
existing cards, or temporary/test fixture directories. Antigravity payloads
allow with `{"decision": "allow"}` (an empty object is read as DENY by
Antigravity); Claude Code / Cursor and malformed input allow with `{}`.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Any

# File-creation / blind-overwrite tools across Antigravity, Antigravity IDE,
# Claude Code, Codex, and Cursor. Targeted edit tools (edit_file,
# replace_file_content, multi_replace_file_content, Edit) are intentionally NOT
# matched so updating existing compliant cards works with zero friction.
_BLOCKED_WRITE_TOOLS: frozenset[str] = frozenset(
    {
        "write_file",
        "write_to_file",
        "create_file",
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

_TEMP_OR_TEST_SEGMENTS: frozenset[str] = frozenset(
    {
        "tmp",
        "tests",
        "test",
        "fixtures",
        "pytest",
    }
)

_EOS_CARD_OR_EPIC_RE = re.compile(
    r"(?:^|/)(?:_cns|_eos)/(?:EPIC\.md|work/[^/]+\.md)$",
    re.IGNORECASE,
)


def _normalize_posix(raw_path: str, cwd: str | None = None) -> str:
    cleaned = raw_path.strip().replace("\\", "/")
    if not cleaned:
        return ""
    # Resolve relative paths against cwd when provided, purely lexically (no I/O needed)
    if cwd and not cleaned.startswith("/") and not re.match(r"^[A-Za-z]:/", cleaned):
        base = cwd.strip().replace("\\", "/").rstrip("/")
        if base:
            cleaned = f"{base}/{cleaned}"
    # Collapse ./ and /../ lexically
    parts: list[str] = []
    for seg in cleaned.split("/"):
        if not seg or seg == ".":
            continue
        if seg == ".." and parts and parts[-1] != "..":
            parts.pop()
        else:
            parts.append(seg)
    prefix = "/" if cleaned.startswith("/") else ""
    return prefix + "/".join(parts)


def _is_temp_or_test_path(norm_path: str, cwd: str | None = None) -> bool:
    low = norm_path.lower()
    temp_prefixes = [
        "/tmp/",
        "/private/tmp/",
        "/var/tmp/",
        "/var/folders/",
        "/private/var/folders/",
    ]
    try:
        sys_tmp = tempfile.gettempdir()
        for cand_tmp in (sys_tmp, os.path.realpath(sys_tmp)):
            norm_tmp = _normalize_posix(cand_tmp).rstrip("/").lower()
            if norm_tmp and norm_tmp != "/":
                temp_prefixes.append(norm_tmp + "/")
    except OSError:
        pass
    if any(low.startswith(pfx) for pfx in temp_prefixes):
        return True

    rel_low = ""
    if cwd:
        norm_cwd = _normalize_posix(cwd).rstrip("/").lower()
        if norm_cwd and (low == norm_cwd or low.startswith(norm_cwd + "/")):
            rel_low = low[len(norm_cwd) :].lstrip("/")
    elif not low.startswith("/") and not re.match(r"^[a-z]:/", low):
        rel_low = low

    if not rel_low:
        return False
    parts = [p for p in rel_low.split("/") if p]
    if any(p in _TEMP_OR_TEST_SEGMENTS for p in parts):
        return True
    if any("pytest" in p or "tmp_path" in p for p in parts):
        return True
    return False


def _extract_target_path(args: dict[str, Any]) -> str:
    for key in _PATH_ARG_KEYS:
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


def _deny_reason(norm_path: str) -> str:
    low = norm_path.lower()
    if low.endswith(("/_cns/epic.md", "/_eos/epic.md")):
        return (
            "SwarmCNS mechanical guard: never hand-write `_cns/EPIC.md` (or `_eos/EPIC.md`) with raw file writes. "
            "Scaffold compliant epics/streams via `cns init ...` (or `python3 cns/epic.py init ...` / "
            "`framework/epic.py init` inside the SwarmCNS source repo) so required front-matter "
            "and `DECISIONS.md` are generated cleanly. Use `edit_file` only for targeted "
            "updates to an already-created `EPIC.md`."
        )
    return (
        "SwarmCNS mechanical guard: never hand-write `_cns/work/<ID>.md` (or `_eos/work/<ID>.md`) with raw file writes. "
        "Create compliant, auto-rendered, validated cards in <1s via "
        "`cns new --auto-id --epic <EPIC_DIR> --title \"...\" --json` "
        "(or `--private --auto-id` / `--batch-json` / MCP `cns_new_card` / `cns_intake_add`; "
        "use `framework/epic.py` inside the SwarmCNS source repo). "
        "Use `edit_file` only to enrich or update an existing card after creation."
    )


def _allow(is_antigravity: bool) -> dict[str, Any]:
    """Allow response. Antigravity's protojson contract requires an explicit decision;
    an empty object is treated as a denial. Claude Code / Cursor allow with `{}`."""
    return {"decision": "allow"} if is_antigravity else {}


def evaluate_hook_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Evaluate a PreToolUse hook JSON dict and return an IDE-appropriate response dict."""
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

    if tool_name not in _BLOCKED_WRITE_TOOLS:
        return _allow(is_antigravity)

    raw_path = _extract_target_path(args)
    if not raw_path:
        return _allow(is_antigravity)

    cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) else None
    norm_path = _normalize_posix(raw_path, cwd=cwd)
    if not norm_path or _is_temp_or_test_path(norm_path, cwd=cwd):
        return _allow(is_antigravity)

    if not _EOS_CARD_OR_EPIC_RE.search(norm_path):
        return _allow(is_antigravity)

    reason = _deny_reason(norm_path)
    if is_antigravity:
        return {
            "decision": "deny",
            "reason": reason,
        }
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }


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
