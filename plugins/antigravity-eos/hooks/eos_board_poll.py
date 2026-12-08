#!/usr/bin/env python3
"""Antigravity PreInvocation hook: push unread EOS live board directives into turn context.

Pure Python 3 stdlib only (no PyYAML, no network, no subprocesses).
Always fails open by outputting ``{}`` and exiting ``0`` on any error or non-EOS workspace.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

_MAX_SEEN_IDS = 200
_MAX_INJECTED_DIRECTIVES = 5
_MAX_BODY_CHARS = 500


def _resolve_git_common_root(start_dir: Path) -> Path | None:
    """Resolve primary checkout root via .git dir or worktree .git file without subprocesses."""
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
                        # Fallback: <repo>/.git/worktrees/<name>
                        if gitdir.parent.name == "worktrees" and gitdir.parent.parent.name == ".git":
                            return gitdir.parent.parent.parent
                        return cur
                return cur
        except OSError:
            continue
    return None


def _discover_board_dirs(payload: dict[str, Any]) -> list[Path]:
    """Return unique existing ``.eos-board`` directories containing ``messages.jsonl``."""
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

    found: list[Path] = []
    seen_dirs: set[Path] = set()

    def _add_if_board(repo_root: Path) -> None:
        bdir = repo_root / ".eos-board"
        msg_file = bdir / "messages.jsonl"
        try:
            if msg_file.is_file() and not msg_file.is_symlink():
                resolved = bdir.resolve()
                if resolved not in seen_dirs:
                    seen_dirs.add(resolved)
                    found.append(resolved)
        except OSError:
            pass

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

        _add_if_board(p)
        for parent in p.parents:
            if (parent / ".eos-board" / "messages.jsonl").is_file():
                _add_if_board(parent)
                break
        common_root = _resolve_git_common_root(p)
        if common_root is not None:
            _add_if_board(common_root)

    return found


def _read_messages(msg_file: Path) -> list[dict[str, Any]]:
    try:
        raw = msg_file.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    out: list[dict[str, Any]] = []
    for line in raw.splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
        except ValueError:
            continue
        if isinstance(obj, dict) and str(obj.get("id") or "").strip():
            out.append(obj)
    return out


def _read_coordinator_cursor(bdir: Path) -> tuple[str, str]:
    cpath = bdir / "cursors.json"
    try:
        if not cpath.is_file() or cpath.is_symlink():
            return "", ""
        data = json.loads(cpath.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return "", ""
    if not isinstance(data, dict):
        return "", ""
    cur = data.get("coordinator")
    if not isinstance(cur, dict):
        return "", ""
    return str(cur.get("last_read_id") or "").strip(), str(cur.get("last_read_ts") or "").strip()


def _is_before_cursor(
    msg: dict[str, Any],
    idx: int,
    *,
    cursor_id: str,
    cursor_ts: str,
    cursor_idx: int | None,
) -> bool:
    if cursor_idx is not None:
        return idx <= cursor_idx
    if not cursor_ts:
        return False
    ts = str(msg.get("ts") or "")
    mid = str(msg.get("id") or "")
    return ts < cursor_ts or (ts == cursor_ts and bool(cursor_id) and mid <= cursor_id)


def _targets_coordinator_or_epic(msg: dict[str, Any]) -> bool:
    raw_to = str(msg.get("to") or "@all").strip()
    if not raw_to:
        raw_to = "@all"
    tokens = [tok.strip() for tok in re.split(r"[\s,]+", raw_to) if tok.strip()]
    for tok in tokens:
        low = tok.lower()
        if low in ("coordinator", "@coordinator", "@all", "all", "*"):
            return True
        if low.startswith("epic:") or tok.upper().startswith("EPIC_"):
            return True
    return False


def _collect_unread_directives(bdir: Path) -> list[dict[str, Any]]:
    messages = _read_messages(bdir / "messages.jsonl")
    if not messages:
        return []
    cursor_id, cursor_ts = _read_coordinator_cursor(bdir)
    cursor_idx: int | None = None
    if cursor_id:
        cursor_idx = next((i for i, m in enumerate(messages) if str(m.get("id") or "").strip() == cursor_id), None)

    out: list[dict[str, Any]] = []
    for idx, msg in enumerate(messages):
        if _is_before_cursor(msg, idx, cursor_id=cursor_id, cursor_ts=cursor_ts, cursor_idx=cursor_idx):
            continue
        if str(msg.get("from_agent") or "").strip().lower() == "coordinator":
            continue
        if str(msg.get("approval_state") or "").strip().lower() == "rejected":
            continue
        kind = str(msg.get("kind") or "note").strip().lower()
        priority = str(msg.get("priority") or "normal").strip().lower()
        if kind != "directive" and priority not in ("high", "critical"):
            continue
        if not _targets_coordinator_or_epic(msg):
            continue
        out.append(msg)
    return out


def _state_file_path(conversation_id: str) -> Path:
    plugin_data = os.environ.get("PLUGIN_DATA", "").strip()
    base = Path(plugin_data).expanduser() if plugin_data else (Path(tempfile.gettempdir()) / "eos_board_poll")
    safe_conv = re.sub(r"[^A-Za-z0-9._-]+", "_", conversation_id).strip("._-")[:64] or "default"
    return base / f"seen_{safe_conv}.json"


def _load_seen_ids(path: Path) -> list[str]:
    try:
        if not path.is_file() or path.is_symlink():
            return []
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    return [str(x) for x in data if isinstance(x, str) and x.strip()]


def _save_seen_ids(path: Path, seen_ids: list[str]) -> None:
    bounded = seen_ids[-_MAX_SEEN_IDS:]
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_raw = tempfile.mkstemp(prefix=".seen.", suffix=".tmp", dir=str(path.parent))
        tmp = Path(tmp_raw)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(bounded, fh)
                fh.write("\n")
            os.replace(tmp, path)
        except BaseException:
            try:
                tmp.unlink()
            except OSError:
                pass
    except OSError:
        pass


def _format_system_message(directives: list[dict[str, Any]]) -> str:
    shown = directives[-_MAX_INJECTED_DIRECTIVES:]
    lines = [
        "[EOS LIVE BOARD DIRECTIVE — automatic plugin hook]",
        f"{len(directives)} new unread directive(s) on .eos-board/:",
    ]
    for msg in shown:
        mid = str(msg.get("id") or "")
        prio = str(msg.get("priority") or "normal").upper()
        frm = str(msg.get("from_agent") or "unknown")
        to = str(msg.get("to") or "@all")
        epic = str(msg.get("epic") or "").strip()
        epic_tag = f" [{epic}]" if epic else ""
        body = str(msg.get("message") or "").strip().replace("\r\n", "\n").replace("\n", " ")
        if len(body) > _MAX_BODY_CHARS:
            body = body[: _MAX_BODY_CHARS - 3] + "..."
        lines.append(f"- [{mid}] ({prio}) from {frm} -> {to}{epic_tag}: {body}")

    last_id = str(directives[-1].get("id") or "")
    lines.extend(
        [
            "Act on or acknowledge these directive(s):",
            f"- Reply: python3 eos/epic.py board post --from coordinator --kind answer --reply-to {last_id} --message \"<response>\"",
            f"- Acknowledge: python3 eos/epic.py board ack --agent coordinator --up-to {last_id}",
            "(Use `framework/epic.py` instead of `eos/epic.py` inside the EOS source repo.)",
        ]
    )
    return "\n".join(lines)


def run_hook(stdin_text: str) -> dict[str, Any]:
    """Process one Antigravity PreInvocation JSON payload and return a hook response dict."""
    if not stdin_text or not stdin_text.strip():
        return {}
    try:
        payload = json.loads(stdin_text)
    except ValueError:
        return {}
    if not isinstance(payload, dict):
        return {}

    board_dirs = _discover_board_dirs(payload)
    if not board_dirs:
        return {}

    unread_directives: list[dict[str, Any]] = []
    for bdir in board_dirs:
        unread_directives.extend(_collect_unread_directives(bdir))
    if not unread_directives:
        return {}

    conv_id = str(payload.get("conversationId") or payload.get("conversation_id") or "default")
    seen_path = _state_file_path(conv_id)
    seen_ids = _load_seen_ids(seen_path)
    seen_set = set(seen_ids)

    new_directives = [m for m in unread_directives if str(m.get("id") or "") not in seen_set]
    if not new_directives:
        return {}

    updated_seen = list(seen_ids)
    for m in new_directives:
        mid = str(m.get("id") or "")
        if mid and mid not in seen_set:
            updated_seen.append(mid)
            seen_set.add(mid)
    _save_seen_ids(seen_path, updated_seen)

    return {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": _format_system_message(new_directives),
                }
            }
        ]
    }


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
