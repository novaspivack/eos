"""Pure-stdlib Live Terminal Control Room (``eos top``) for EOS.

Pure Python 3.10+ stdlib + sibling EOS modules (``cns_board``, ``cns_config``,
``cns_device``, ``cns_diff``, ``cns_finops``, ``cns_version``, ``cns_worktree``,
``streams``) with lazy ``epic`` import for liveness/reclaim/inbox operations.

Guarantees:
1. Zero third-party TUI dependencies (no ``textual``, ``rich``, ``urwid``,
   ``blessed``, or ``windows-curses``), zero network imports, zero ``shell=True``,
   zero ``os.system``, and zero nested ``epic_lock`` + ``board_lock``.
2. Mandatory ``sanitize_terminal_text()`` strips C0/C1, DEL, ANSI CSI/OSC/DCS/
   APC/PM/SOS escape sequences (including OSC 52 clipboard hijacks and title
   spoofing), Unicode BiDi overrides, and Unicode Tag characters from every
   dynamic/untrusted string before terminal rendering.
3. Pure formalizable ``evaluate_top_action_gate()`` enforces read-only mode,
   pause-state preconditions, multi-user Leader authority, stall checks, and
   explicit operator confirmation.
4. ``TopSnapshotCache`` + ``collect_top_snapshot()`` gate rebuilds on
   ``os.stat()`` signatures ``(st_mtime_ns, st_size, st_ino)`` across
   ``.eos-board/``, ``.eos-local/``, and epic ``_eos/`` paths with zero
   subprocess calls on cache hits.
5. Multi-backend renderer supports ``curses`` (with ``_safe_addstr`` clipping &
   ``KEY_RESIZE``), pure-stdlib VT100 ANSI loop fallback (when ``curses`` is
   unavailable), and non-TTY ``--once`` / ``--json`` / ``--plain`` /
   ``--status-line`` modes.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Sequence

try:
    import curses as _curses_mod
except ImportError:  # pragma: no cover - e.g. Windows CPython without windows-curses
    _curses_mod = None  # type: ignore[assignment]

# Exposed at module scope so tests can simulate missing curses cleanly.
CURSES_MODULE: Any = _curses_mod

try:
    import select
except ImportError:  # pragma: no cover
    select = None  # type: ignore[assignment]

try:
    import termios
    import tty
except ImportError:  # pragma: no cover - non-POSIX fallback
    termios = None  # type: ignore[assignment]
    tty = None  # type: ignore[assignment]

try:
    import msvcrt  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - POSIX
    msvcrt = None  # type: ignore[assignment]

try:
    import ctypes
except ImportError:  # pragma: no cover
    ctypes = None  # type: ignore[assignment]

try:
    import cns_board
    import cns_config
    import cns_cross_repo
    import cns_device
    import cns_diff
    import cns_finops
    import cns_privacy
    import cns_triggers
    import cns_trust
    import cns_version
    import cns_worktree
    import streams
except ImportError:  # pragma: no cover - package-relative fallback
    from . import (
        cns_board,
        cns_config,
        cns_cross_repo,
        cns_device,
        cns_diff,
        cns_finops,
        cns_privacy,
        cns_triggers,
        cns_trust,
        cns_version,
        cns_worktree,
        streams,
    )


TOP_ACTIONS: tuple[str, ...] = (
    "pause",
    "resume",
    "reclaim",
    "force_reclaim",
    "dirty_diff",
    "directive",
    "leaderboard",
    "quit",
)

TOP_ACTOR_ROLES: tuple[str, ...] = (
    "leader",
    "member",
    "observer",
)

TOP_ACTION_GATE_DECISIONS: tuple[str, ...] = (
    "allow_read_action",
    "allow_mutating_action",
    "deny_readonly",
    "deny_requires_confirmation",
    "deny_requires_leader_role",
    "deny_no_selected_card",
    "deny_card_not_stalled",
    "deny_invalid_pause_state",
)

MIN_TERMINAL_COLS = 24
MIN_TERMINAL_ROWS = 8
COMPACT_BREAKPOINT = 65
WIDE_BREAKPOINT = 110
DEFAULT_LIVENESS_REFRESH_SECONDS = 5.0
MIN_POLL_INTERVAL_SECONDS = 0.25

# ANSI / VT100 / C1 escape sequences
_OSC_RE = re.compile(r"\x1b\][^\x07\x1b\x9c]*(?:\x07|\x1b\\|\x9c|$)")
_C1_OSC_RE = re.compile(r"\x9d[^\x07\x1b\x9c]*(?:\x07|\x1b\\|\x9c|$)")
_ESC_DCS_PM_APC_SOS_RE = re.compile(r"\x1b[PX^_][^\x07\x1b\x9c]*(?:\x07|\x1b\\|\x9c|$)")
_C1_DCS_PM_APC_SOS_RE = re.compile(
    r"[\x90\x98\x9e\x9f][^\x07\x1b\x9c\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]*(?:\x07|\x1b\\|\x9c|$)"
)
_CSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
_C1_CSI_RE = re.compile(r"\x9b[0-?]*[ -/]*[@-~]")
_OTHER_ESC_RE = re.compile(r"\x1b(?:[ -/]+[@-~]|[@-Z\\-_]|.)?")

_WHITESPACE_CTRL_RE = re.compile(r"(?:\r\n|[\r\n\t])+")
_CONTROL_AND_C1_RE = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_BIDI_AND_TAG_CHARS_RE = re.compile(
    r"[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069\U000e0000-\U000e007f]"
)
_UNTRUSTED_DIFF_CLOSE_RE = re.compile(r"<\s*/\s*(untrusted_diff\b)", re.IGNORECASE)


def sanitize_terminal_text(text: str | None, max_len: int | None = None) -> str:
    """Strip all terminal escape sequences, C0/C1/DEL control chars, BiDi overrides, and Unicode tags.

    Normalizes ``\\r``, ``\\n``, and ``\\t`` to single spaces so untrusted titles,
    branch names, diffs, and board messages cannot spoof lines or hijack the
    operator's terminal.
    """
    if text is None:
        return ""
    s = str(text)
    if not s:
        return ""

    # Strip full escape sequences before normalizing/stripping single control bytes
    # so sequence payloads (such as OSC 52 clipboard payloads or title strings) vanish too.
    s = _OSC_RE.sub("", s)
    s = _C1_OSC_RE.sub("", s)
    s = _ESC_DCS_PM_APC_SOS_RE.sub("", s)
    s = _C1_DCS_PM_APC_SOS_RE.sub("", s)
    s = _CSI_RE.sub("", s)
    s = _C1_CSI_RE.sub("", s)
    s = _OTHER_ESC_RE.sub("", s)

    s = _WHITESPACE_CTRL_RE.sub(" ", s)
    s = _CONTROL_AND_C1_RE.sub("", s)
    s = _BIDI_AND_TAG_CHARS_RE.sub("", s)

    if max_len is not None:
        limit = int(max_len)
        if limit <= 0:
            return ""
        if len(s) > limit:
            if limit >= 4:
                return s[: limit - 3] + "..."
            return s[:limit]
    return s


def evaluate_top_action_gate(
    action: str,
    is_readonly: bool,
    is_multi_user: bool,
    actor_role: str,
    board_paused: bool,
    has_selected_card: bool,
    selected_card_stalled: bool,
    confirmed: bool,
) -> str:
    """Pure finite control gate for ``eos top`` interactive keystrokes (Lean 4 decidable)."""
    act = str(action or "").strip().lower()
    role = str(actor_role or "").strip().lower()

    if act in ("quit", "leaderboard"):
        return "allow_read_action"
    if act == "dirty_diff":
        if not bool(has_selected_card):
            return "deny_no_selected_card"
        return "allow_read_action"

    if act not in ("pause", "resume", "reclaim", "force_reclaim", "directive"):
        raise ValueError(f"Unknown eos top action {action!r} (expected one of {', '.join(TOP_ACTIONS)})")

    if bool(is_readonly):
        return "deny_readonly"

    if act == "pause" and bool(board_paused):
        return "deny_invalid_pause_state"
    if act == "resume" and not bool(board_paused):
        return "deny_invalid_pause_state"
    if act in ("reclaim", "force_reclaim") and not bool(has_selected_card):
        return "deny_no_selected_card"

    if bool(is_multi_user):
        if role not in TOP_ACTOR_ROLES or role == "observer":
            return "deny_requires_leader_role"
        if role != "leader" and act in ("resume", "force_reclaim"):
            return "deny_requires_leader_role"

    if act == "reclaim" and not bool(selected_card_stalled):
        return "deny_card_not_stalled"

    if not bool(confirmed):
        return "deny_requires_confirmation"

    return "allow_mutating_action"


@dataclass
class TopSnapshotCache:
    """``os.stat()``-gated snapshot cache avoiding redundant rebuilds and subprocess calls."""

    repo_root: str = ""
    epic_filter: str | None = None
    exclude_private: bool = False
    global_home: str | None = None
    signature: tuple[Any, ...] | None = None
    snapshot: dict[str, Any] | None = None
    last_built_monotonic: float = 0.0
    last_liveness_monotonic: float = 0.0
    liveness_refresh_interval: float = DEFAULT_LIVENESS_REFRESH_SECONDS
    cache_hits: int = 0
    cache_misses: int = 0

    def invalidate(self) -> None:
        self.signature = None
        self.snapshot = None
        self.last_liveness_monotonic = 0.0


def _stat_sig(path: Path) -> tuple[int, int, int] | None:
    try:
        st = path.stat()
        return (int(st.st_mtime_ns), int(st.st_size), int(st.st_ino))
    except OSError:
        return None


def _dir_md_sig(directory: Path) -> tuple[Any, ...]:
    dir_sig = _stat_sig(directory)
    if dir_sig is None or not directory.is_dir():
        return (None, ())
    entries: list[tuple[str, tuple[int, int, int] | None]] = []
    try:
        with os.scandir(directory) as it:
            for entry in sorted(it, key=lambda e: e.name):
                if not entry.name.endswith(".md"):
                    continue
                try:
                    if entry.is_symlink():
                        continue
                    st = entry.stat(follow_symlinks=False)
                    entries.append((entry.name, (int(st.st_mtime_ns), int(st.st_size), int(st.st_ino))))
                except OSError:
                    entries.append((entry.name, None))
    except OSError:
        return (dir_sig, ())
    return (dir_sig, tuple(entries))


def _load_epic_mod() -> Any:
    try:
        import epic as epic_mod
        return epic_mod
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import epic as epic_mod
        return epic_mod


def _utc_iso(epoch: float | None = None) -> str:
    ref = float(epoch) if epoch is not None else time.time()
    return (
        datetime.fromtimestamp(ref, tz=timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _normalize_epic_token(epic_filter: str | None) -> str:
    raw = str(epic_filter or "").strip().replace("\\", "/").rstrip("/")
    if not raw:
        return ""
    parts = [p for p in raw.split("/") if p and p != "."]
    if not parts:
        return ""
    if parts[-1] in ("_cns", "_eos") and len(parts) >= 2:
        return parts[-2]
    return parts[-1]


def _discover_epic_dirs_for_top(root: Path, epic_filter: str | None = None) -> list[Path]:
    discovered: list[Path] = []
    seen: set[Path] = set()

    def _add(p: Path) -> None:
        rp = p.resolve()
        if rp not in seen and any((rp / m / "EPIC.md").is_file() for m in ("_cns", "_eos")):
            seen.add(rp)
            discovered.append(rp)

    if any((root / m / "EPIC.md").is_file() for m in ("_cns", "_eos")):
        _add(root)
    for p in streams._discover_epic_dirs(root, max_depth=5):
        _add(p)

    if not epic_filter:
        return sorted(discovered, key=lambda p: p.as_posix())

    filter_norm = _normalize_epic_token(epic_filter)
    filter_path = Path(str(epic_filter)).expanduser()
    filter_resolved = (root / filter_path).resolve() if not filter_path.is_absolute() else filter_path.resolve()
    if filter_resolved.name in ("_cns", "_eos"):
        filter_resolved = filter_resolved.parent

    matched: list[Path] = []
    for ep_dir in discovered:
        try:
            disp = cns_config.epic_display_name(ep_dir)
        except Exception:  # noqa: BLE001
            disp = ep_dir.name
        if (
            ep_dir == filter_resolved
            or ep_dir.name == filter_norm
            or disp == filter_norm
            or ep_dir.name.startswith(f"{filter_norm}_")
        ):
            matched.append(ep_dir)

    if not matched and any((filter_resolved / m / "EPIC.md").is_file() for m in ("_cns", "_eos")):
        matched.append(filter_resolved)
    return sorted(matched, key=lambda p: p.as_posix())


def _compute_top_stat_signature(root: Path, epic_dirs: list[Path]) -> tuple[Any, ...]:
    bdir = cns_board.board_dir(root)
    local_dir = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local")
    watch_files = (
        bdir / "control.json",
        bdir / "presence.json",
        bdir / "messages.jsonl",
        bdir / "reservations.json",
        local_dir / "usage_ledger.json",
        local_dir / "finops_rollup.json",
        local_dir / "pricing.json",
        local_dir / "owner_inbox.md",
        local_dir / "device_profile.json",
        local_dir / "chains",
        root / "cns" / "cns_repo_config.yaml",
        root / "eos" / "cns_repo_config.yaml",
        root / "framework" / "cns_repo_config.yaml",
        root / "streams.yaml",
        root / "cns" / "streams.yaml",
        root / "eos" / "streams.yaml",
        local_dir / "streams.yaml",
        local_dir / "cns_local_streams.yaml",
        root / "cns" / "cns_local_streams.yaml",
        root / "eos" / "cns_local_streams.yaml",
        local_dir / "privacy_policy.yaml",
        root / "cns" / "privacy_policy.yaml",
        root / "eos" / "privacy_policy.yaml",
    )
    file_sigs = tuple((str(p), _stat_sig(p)) for p in watch_files)
    def _ep_meta_sigs(ep: Path) -> tuple[Any, ...]:
        meta = cns_config.resolve_epic_meta_dir(ep)
        return (
            str(ep),
            _stat_sig(meta / "EPIC.md"),
            _stat_sig(meta / "STATE.md"),
            _stat_sig(meta / "OWNER_INBOX.md"),
            _dir_md_sig(meta / "work"),
        )
    epic_sigs = tuple(_ep_meta_sigs(ep) for ep in epic_dirs)
    return (file_sigs, epic_sigs)


def _format_duration_compact(seconds: float | None) -> str:
    if seconds is None:
        return "-"
    secs = max(0, int(seconds))
    if secs < 60:
        return f"{secs}s"
    mins, rem_s = divmod(secs, 60)
    if mins < 60:
        return f"{mins}m" if rem_s == 0 else f"{mins}m{rem_s:02d}s"
    hrs, rem_m = divmod(mins, 60)
    if hrs < 24:
        return f"{hrs}h{rem_m:02d}m"
    days, rem_h = divmod(hrs, 24)
    return f"{days}d{rem_h}h"


def _format_tokens_compact(tokens: int) -> str:
    val = max(0, int(tokens or 0))
    if val >= 1_000_000:
        return f"{val / 1_000_000:.1f}M"
    if val >= 1_000:
        return f"{val / 1_000:.1f}k"
    return str(val)


def _parse_iso_epoch(raw: Any) -> float | None:
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def _infer_stage_key(card: Any) -> str:
    st = str(getattr(card, "stage", "") or "").strip().upper()
    if st:
        return st
    cid = str(getattr(card, "id", "") or "").strip()
    if "-" in cid:
        return cid.split("-", 1)[0].upper()
    return "OTHER"


def _compute_health_badge(
    *,
    paused: bool,
    retry_loop_detected: bool,
    retry_loop_count: int,
    pid_alive: bool | None,
    stalled: bool,
    liveness_status: str,
    worktree_dirty: bool,
    budget_status: str,
    budget_max_ratio: float,
) -> str:
    if retry_loop_detected:
        return f"RETRY-LOOP ({retry_loop_count}x)"
    if pid_alive is False:
        return "PID-DEAD"
    if stalled and (liveness_status == "stalled_dirty" or worktree_dirty):
        return "DIRTY-STALL"
    if stalled:
        return "STALLED"
    if budget_status == "exceeded":
        return "BUDGET!"
    if budget_status == "warning":
        pct = int(round(max(0.0, float(budget_max_ratio)) * 100.0))
        return f"WARN {pct}%"
    if paused:
        return "PAUSED"
    return "OK"


def _safe_worktree_index(root: Path) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    by_path: dict[str, dict[str, Any]] = {}
    by_branch: dict[str, dict[str, Any]] = {}
    if not (root / ".git").exists():
        return by_path, by_branch
    try:
        worktrees = cns_worktree.discover_worktrees(root)
    except Exception:  # noqa: BLE001
        return by_path, by_branch
    for wt in worktrees:
        if not isinstance(wt, dict):
            continue
        p = str(wt.get("path") or "").strip()
        if p:
            try:
                by_path[os.path.realpath(p)] = wt
            except OSError:
                by_path[p] = wt
        br = str(wt.get("branch") or "").strip()
        if br and br not in by_branch:
            by_branch[br] = wt
    return by_path, by_branch


def _match_worktree(
    wt_hint: str | None,
    branch_hint: str | None,
    by_path: dict[str, dict[str, Any]],
    by_branch: dict[str, dict[str, Any]],
    root: Path,
) -> dict[str, Any] | None:
    if wt_hint:
        raw = str(wt_hint).strip()
        cand = Path(raw).expanduser()
        if not cand.is_absolute():
            cand = root / cand
        try:
            key = os.path.realpath(str(cand))
        except OSError:
            key = str(cand)
        if key in by_path:
            return by_path[key]
    if branch_hint and str(branch_hint).strip() in by_branch:
        return by_branch[str(branch_hint).strip()]
    return None


def _build_snapshot_uncached(
    root: Path,
    epic_dirs: list[Path],
    *,
    epic_filter: str | None,
    now_epoch: float,
    exclude_private: bool = False,
    global_home: Path | None = None,
) -> dict[str, Any]:
    epic_mod = _load_epic_mod()
    bdir = cns_board.board_dir(root)
    ctrl = cns_board._load_control_readonly(cns_board._control_path(bdir))
    paused = bool(ctrl.get("paused"))
    pause_reason = str(ctrl.get("reason") or "")
    pause_epoch = int(ctrl.get("pause_epoch") or 0)
    paused_by = str(ctrl.get("paused_by") or "")

    priv_scope: dict[str, Any] = {}
    priv_epic_names: set[str] = set()
    priv_rel_paths: set[str] = set()
    priv_card_uids: set[str] = set()
    priv_policy: dict[str, Any] = {}
    if exclude_private:
        priv_scope = streams.collect_private_board_scope(root)
        priv_epic_names = set(priv_scope.get("priv_epic_names") or ())
        priv_rel_paths = set()
        for _p in (priv_scope.get("priv_rel_paths") or ()):
            _s = str(_p).strip().replace("\\", "/").lstrip("/")
            while _s.startswith("./"):
                _s = _s[2:]
            _s = _s.rstrip("/")
            if _s:
                priv_rel_paths.add(_s)
        priv_card_uids = set(priv_scope.get("priv_card_uids") or ())
        priv_policy = cns_privacy.load_privacy_policy(root)

    def _is_card_private(card_obj: Any, epic_name: str) -> bool:
        if not exclude_private:
            return False
        if f"{epic_name}/{card_obj.id}" in priv_card_uids:
            return True
        return bool(
            cns_privacy.card_matches_private_policy(
                visibility=card_obj.opt("visibility"),
                stream_id=card_obj.opt("stream"),
                tags=card_obj.lst("tags"),
                card_meta=getattr(card_obj, "meta", None),
                policy=priv_policy,
                repo_root=root,
            )
        )

    repo_cfg = cns_config.load_repo_config(repo_root=root)
    repo_quotas = repo_cfg.get("quotas") if isinstance(repo_cfg.get("quotas"), dict) else {}
    device_profile = cns_device.load_effective_device_profile(root, allow_detect=False)

    raw_usage_24h = cns_device.summarize_rolling_24h_usage(root, now_epoch=now_epoch)
    usage_24h: dict[str, Any] = {
        **raw_usage_24h,
        "max_daily_tokens": device_profile.get("max_daily_tokens"),
        "max_daily_cost_usd": device_profile.get("max_daily_cost_usd"),
        "max_cards_per_day": device_profile.get("max_cards_per_day"),
        "max_concurrent_agents": device_profile.get("max_concurrent_agents"),
    }

    try:
        pricing_status = cns_finops.check_pricing_staleness(repo_root=root, now_epoch=now_epoch)
    except Exception as exc:  # noqa: BLE001
        pricing_status = {
            "source": "unknown",
            "cost_source": "unattributed",
            "uses_fallback": True,
            "is_stale": False,
            "age_days": None,
            "warnings": [str(exc)],
        }

    active_presence = cns_board.list_presence(root, include_inactive=False)
    all_presence = cns_board.list_presence(root, include_inactive=True)
    completed_presence = cns_board.list_completed_presence(root, limit=10)
    if exclude_private:
        active_presence = [p for p in active_presence if not streams.is_board_record_private(p, priv_scope)]
        all_presence = [p for p in all_presence if not streams.is_board_record_private(p, priv_scope)]
        completed_presence = [p for p in completed_presence if not streams.is_board_record_private(p, priv_scope)]
    pres_by_agent: dict[str, dict[str, Any]] = {}
    for p in all_presence:
        ag = str(p.get("agent") or "").strip()
        if ag and ag not in pres_by_agent:
            pres_by_agent[ag] = p

    wt_by_path, wt_by_branch = _safe_worktree_index(root)

    chains_list: list[dict[str, Any]] = []
    try:
        import cns_chain as _cns_chain_mod  # noqa: PLC0415

        chains_res = _cns_chain_mod.get_chain_status(root, exclude_private=exclude_private)
        chains_list = [ch for ch in (chains_res.get("chains") or []) if isinstance(ch, dict)]
    except Exception:  # noqa: BLE001
        chains_list = []

    queue_counts: dict[str, int] = {
        "todo": 0,
        "ready": 0,
        "in_progress": 0,
        "blocked": 0,
        "done": 0,
        "deferred": 0,
        "total": 0,
    }
    epics_out: list[dict[str, Any]] = []
    stage_buckets: dict[str, dict[str, Any]] = {}
    active_fleet: list[dict[str, Any]] = []
    ready_queue_items: list[tuple[tuple[Any, ...], dict[str, Any]]] = []
    owner_inbox_items: list[dict[str, Any]] = []
    matched_agents: set[str] = set()
    now_dt = datetime.fromtimestamp(now_epoch, tz=timezone.utc)

    for ep_dir in epic_dirs:
        if exclude_private:
            try:
                rel_ep = ep_dir.resolve().relative_to(root.resolve()).as_posix()
            except ValueError:
                rel_ep = ""
            if (
                ep_dir.name in priv_epic_names
                or (rel_ep and rel_ep in priv_rel_paths)
                or cns_privacy.is_epic_in_private_stream(root, ep_dir)
            ):
                continue
            epic_md = cns_config.resolve_epic_meta_dir(ep_dir) / "EPIC.md"
            if epic_md.is_file():
                ep_fm, _ = cns_privacy._split_card_front_matter(epic_md)
                if streams._is_epic_meta_private(ep_fm):
                    continue
        try:
            ep_obj = epic_mod.Epic(ep_dir)
            cards_map, _errs = epic_mod.load_cards(ep_obj)
        except Exception:  # noqa: BLE001
            continue

        work_map = epic_mod.work_cards({k: c for k, c in cards_map.items() if not c.error})
        if exclude_private:
            work_map = {k: c for k, c in work_map.items() if not _is_card_private(c, ep_obj.name)}
        if not work_map and cards_map and epic_filter is None:
            # Skip pure ledger epics from queue counts when scanning all epics
            continue

        try:
            ready_list = epic_mod.ready_cards(
                cards_map,
                repo_root=root,
            )
        except Exception:  # noqa: BLE001
            ready_list = []
        if exclude_private:
            ready_list = [c for c in ready_list if not _is_card_private(c, ep_obj.name)]

        ready_ids = {c.id for c in ready_list}
        ep_counts: dict[str, int] = {
            "todo": 0,
            "ready": len(ready_ids),
            "in_progress": 0,
            "blocked": 0,
            "done": 0,
            "deferred": 0,
            "moved": 0,
            "dropped": 0,
            "total": len(work_map),
        }
        for c in ready_list:
            sort_k = epic_mod.card_queue_sort_key(c)
            ready_queue_items.append(
                (
                    sort_k,
                    {
                        "epic_id": ep_obj.name,
                        "card_id": c.id,
                        "card_uid": f"{ep_obj.name}/{c.id}",
                        "title": c.title,
                        "stage": _infer_stage_key(c),
                        "priority": c.meta.get("priority"),
                        "owns_paths": c.lst("owns_paths"),
                    },
                )
            )

        for card in work_map.values():
            st = str(card.status or "todo").strip().lower()
            queue_counts["total"] += 1
            if st in queue_counts:
                queue_counts[st] += 1
            if st in ep_counts:
                ep_counts[st] += 1
            if card.id in ready_ids:
                queue_counts["ready"] += 1

            st_key = _infer_stage_key(card)
            sb = stage_buckets.setdefault(
                st_key,
                {"stage": st_key, "done": 0, "total": 0, "in_progress": 0, "blocked": 0, "todo": 0},
            )
            sb["total"] += 1
            if st == "done":
                sb["done"] += 1
            elif st == "in_progress":
                sb["in_progress"] += 1
            elif st == "blocked":
                sb["blocked"] += 1
            elif st == "todo":
                sb["todo"] += 1

            holder = epic_mod.claimed_by(card)
            is_claimed = epic_mod.is_card_claimed(card)
            if not is_claimed and st != "in_progress":
                continue

            if holder:
                matched_agents.add(holder)
            pres = pres_by_agent.get(holder or "") or {}
            card_uid = f"{ep_obj.name}/{card.id}"
            wt_hint = card.opt("worktree") or (str(pres.get("worktree") or "").strip() or None)
            branch_hint = card.opt("branch") or (str(pres.get("branch") or "").strip() or None)
            wt_info = _match_worktree(wt_hint, branch_hint, wt_by_path, wt_by_branch, root)

            try:
                liveness = epic_mod.assess_card_liveness(
                    ep_obj,
                    card,
                    repo_root=root,
                    cfg=repo_cfg,
                    now=now_dt,
                    all_cards=cards_map,
                    presence_by_agent=pres_by_agent,
                )
            except Exception:  # noqa: BLE001
                liveness = {
                    "status": "unknown",
                    "stalled": False,
                    "dirty": False,
                    "dirty_files": [],
                    "pid_alive": None,
                    "retry_loop_detected": False,
                    "retry_loop_count": 0,
                    "reason": "",
                }

            tel = card.meta.get("telemetry") if isinstance(card.meta.get("telemetry"), dict) else {}
            yaml_tok = int(tel.get("tokens") or 0) if isinstance(tel.get("tokens"), int) else 0
            yaml_cost = float(tel.get("cost_usd") or 0.0) if isinstance(tel.get("cost_usd"), (int, float)) else 0.0
            yaml_wall = float(tel.get("wall_clock_seconds") or 0.0) if isinstance(tel.get("wall_clock_seconds"), (int, float)) else 0.0
            budget_eval = cns_device.evaluate_card_budget(
                root,
                card_uid,
                card_budget=card.budget if isinstance(card.budget, dict) else None,
                profile=device_profile,
                repo_quotas=repo_quotas,
                card_id=card.id,
                claimed_at=card.opt("claimed_at") or card.opt("started"),
                wall_clock_seconds=yaml_wall,
                yaml_tokens=yaml_tok,
                yaml_cost_usd=yaml_cost,
                now_epoch=now_epoch,
            )

            claimed_ep = _parse_iso_epoch(card.opt("claimed_at") or card.opt("started"))
            elapsed_s: float | None = None
            if claimed_ep is not None:
                elapsed_s = max(0.0, now_epoch - claimed_ep)
            elif pres.get("age_seconds") is not None:
                elapsed_s = float(pres.get("age_seconds") or 0.0)

            tool_name = str(card.opt("session_tool") or card.opt("writer_tool") or pres.get("tool") or "").strip()
            model_name = str(card.opt("writer_model") or card.opt("model") or pres.get("model") or "").strip()

            wt_dirty = bool((wt_info or {}).get("is_dirty")) or bool(liveness.get("dirty"))
            wt_dirty_count = int((wt_info or {}).get("dirty_files") or len(liveness.get("dirty_files") or []))
            provider = str((wt_info or {}).get("provider") or "").strip()
            if not provider and wt_hint:
                provider = cns_worktree.classify_worktree_provider(wt_hint, branch_hint)

            budget_status = str(budget_eval.get("status") or "none")
            budget_max_ratio = float((budget_eval.get("ratios") or {}).get("max") or 0.0)
            retry_detected = bool(liveness.get("retry_loop_detected"))
            retry_count = int(liveness.get("retry_loop_count") or 0)
            pid_alive = liveness.get("pid_alive")
            stalled = bool(liveness.get("stalled"))
            liveness_status = str(liveness.get("status") or "healthy")

            usage_info = budget_eval.get("usage") if isinstance(budget_eval.get("usage"), dict) else {}
            card_tokens = int(usage_info.get("tokens") or 0)
            card_cost = float(usage_info.get("cost_usd") or 0.0)
            claim_epoch = int(card.meta.get("claim_epoch") or 0) if isinstance(card.meta.get("claim_epoch"), int) else 0

            health_badge = _compute_health_badge(
                paused=paused,
                retry_loop_detected=retry_detected,
                retry_loop_count=retry_count,
                pid_alive=pid_alive,
                stalled=stalled,
                liveness_status=liveness_status,
                worktree_dirty=wt_dirty,
                budget_status=budget_status,
                budget_max_ratio=budget_max_ratio,
            )

            active_fleet.append(
                {
                    "agent": holder or str(pres.get("agent") or "unassigned"),
                    "role": str(pres.get("role") or "worker"),
                    "tool": tool_name,
                    "model": model_name,
                    "epic_id": ep_obj.name,
                    "card_id": card.id,
                    "card_uid": card_uid,
                    "card_title": card.title,
                    "status": st,
                    "worktree": str((wt_info or {}).get("path") or wt_hint or ""),
                    "branch": str((wt_info or {}).get("branch") or branch_hint or ""),
                    "provider": provider,
                    "worktree_dirty": wt_dirty,
                    "worktree_dirty_files": wt_dirty_count,
                    "owns_paths": card.lst("owns_paths"),
                    "elapsed_seconds": round(elapsed_s, 1) if elapsed_s is not None else None,
                    "tokens": card_tokens,
                    "cost_usd": round(card_cost, 6),
                    "budget_status": budget_status,
                    "budget_max_ratio": budget_max_ratio,
                    "stalled": stalled,
                    "liveness_status": liveness_status,
                    "liveness_reason": str(liveness.get("reason") or ""),
                    "pid_alive": pid_alive,
                    "retry_loop_detected": retry_detected,
                    "retry_loop_count": retry_count,
                    "health_badge": health_badge,
                    "claim_epoch": claim_epoch,
                    "card_meta": {
                        "worktree": str((wt_info or {}).get("path") or wt_hint or ""),
                        "branch": str((wt_info or {}).get("branch") or branch_hint or ""),
                        "claim_epoch": claim_epoch,
                        "host": str(pres.get("host") or card.opt("host") or ""),
                        "remote": bool(liveness.get("remote")),
                    },
                }
            )

        ep_charter_status = epic_mod._epic_declared_status(ep_obj) or "active"
        work_card_ids = set(work_map.keys())
        ep_pres_n = 0
        for p_rec in active_presence:
            if not isinstance(p_rec, dict):
                continue
            if str(p_rec.get("status") or "").strip().lower() != "active":
                continue
            p_ep = str(p_rec.get("epic") or "").strip()
            p_card = str(p_rec.get("card") or "").strip()
            if p_ep == ep_obj.name or (not p_ep and p_card and p_card in work_card_ids):
                ep_pres_n += 1
        ep_chain_n = 0
        for ch in chains_list:
            if str(ch.get("status") or "").strip().lower() != "running":
                continue
            matched_ch = str(ch.get("epic") or "").strip() == ep_obj.name
            if not matched_ch and isinstance(ch.get("streams"), dict):
                for sr in ch["streams"].values():
                    if (
                        isinstance(sr, dict)
                        and str(sr.get("epic") or "").strip() == ep_obj.name
                        and str(sr.get("status") or "").strip().lower()
                        in ("", "running", "active", "dispatched", "in_progress")
                    ):
                        matched_ch = True
                        break
            if matched_ch:
                ep_chain_n += 1
        ep_exec_state = epic_mod.compute_epic_execution_state(
            ep_charter_status,
            ep_counts,
            active_presence_count=ep_pres_n,
            running_chain_count=ep_chain_n,
        )
        epics_out.append(
            {
                "id": ep_obj.name,
                "charter_status": ep_charter_status,
                "status": ep_charter_status,
                "execution_state": ep_exec_state,
                "active_presence_count": ep_pres_n,
                "running_chain_count": ep_chain_n,
                "counts": ep_counts,
            }
        )

        try:
            inbox_entries = epic_mod.load_effective_owner_inbox(ep_obj, repo_root=root, cfg=repo_cfg)
        except Exception:  # noqa: BLE001
            inbox_entries = []
        for entry in inbox_entries:
            if not isinstance(entry, dict):
                continue
            status_val = str(entry.get("status") or entry.get("approval") or "pending").strip().lower()
            if status_val in ("resolved", "done", "acknowledged", "archived"):
                continue
            if exclude_private and streams.is_board_record_private(
                {
                    "epic_id": ep_obj.name,
                    "card": str(entry.get("card") or ""),
                    "message": str(entry.get("text") or entry.get("message") or ""),
                },
                priv_scope,
            ):
                continue
            owner_inbox_items.append(
                {
                    "epic_id": ep_obj.name,
                    "ts": str(entry.get("ts") or entry.get("created") or ""),
                    "author": str(entry.get("author") or "owner"),
                    "card": str(entry.get("card") or ""),
                    "status": status_val,
                    "text": str(entry.get("text") or entry.get("message") or ""),
                }
            )

    # Include active board sessions not directly holding a claimed card
    for pres in active_presence:
        ag = str(pres.get("agent") or "").strip()
        if not ag or ag in matched_agents:
            continue
        wt_hint = str(pres.get("worktree") or "").strip() or None
        br_hint = str(pres.get("branch") or "").strip() or None
        wt_info = _match_worktree(wt_hint, br_hint, wt_by_path, wt_by_branch, root)
        provider = str((wt_info or {}).get("provider") or "").strip()
        if not provider and wt_hint:
            provider = cns_worktree.classify_worktree_provider(wt_hint, br_hint)
        ep_name = str(pres.get("epic") or "").strip()
        c_name = str(pres.get("card") or "").strip()
        if exclude_private and (
            ep_name in priv_epic_names
            or (ep_name and c_name and f"{ep_name}/{c_name}" in priv_card_uids)
        ):
            continue
        if epic_filter and ep_name and _normalize_epic_token(epic_filter) not in (ep_name, _normalize_epic_token(ep_name)):
            continue
        active_fleet.append(
            {
                "agent": ag,
                "role": str(pres.get("role") or "standalone"),
                "tool": str(pres.get("tool") or "").strip(),
                "model": str(pres.get("model") or "").strip(),
                "epic_id": ep_name,
                "card_id": c_name,
                "card_uid": f"{ep_name}/{c_name}" if (ep_name and c_name) else c_name,
                "card_title": "",
                "status": str(pres.get("status") or "active"),
                "worktree": str((wt_info or {}).get("path") or wt_hint or ""),
                "branch": str((wt_info or {}).get("branch") or br_hint or ""),
                "provider": provider,
                "worktree_dirty": bool((wt_info or {}).get("is_dirty")),
                "worktree_dirty_files": int((wt_info or {}).get("dirty_files") or 0),
                "owns_paths": list(pres.get("paths") or []) if isinstance(pres.get("paths"), list) else [],
                "elapsed_seconds": float(pres.get("age_seconds")) if pres.get("age_seconds") is not None else None,
                "tokens": 0,
                "cost_usd": 0.0,
                "budget_status": "none",
                "budget_max_ratio": 0.0,
                "stalled": False,
                "liveness_status": "healthy",
                "liveness_reason": "active presence",
                "pid_alive": None,
                "retry_loop_detected": False,
                "retry_loop_count": 0,
                "health_badge": "PAUSED" if paused else "OK",
                "claim_epoch": 0,
                "card_meta": {
                    "worktree": str((wt_info or {}).get("path") or wt_hint or ""),
                    "branch": str((wt_info or {}).get("branch") or br_hint or ""),
                    "claim_epoch": 0,
                    "host": str(pres.get("host") or ""),
                    "remote": False,
                },
            }
        )

    active_fleet.sort(
        key=lambda r: (
            0 if r["stalled"] or r["retry_loop_detected"] else 1,
            0 if r["card_id"] else 1,
            str(r["epic_id"]),
            str(r["card_id"]),
            str(r["agent"]),
        )
    )

    ready_queue_items.sort(key=lambda item: item[0])
    top_ready = [item[1] for item in ready_queue_items[:5]]

    completed_out: list[dict[str, Any]] = []
    for p in completed_presence[:5]:
        completed_out.append(
            {
                "agent": str(p.get("agent") or ""),
                "role": str(p.get("role") or "standalone"),
                "tool": str(p.get("tool") or ""),
                "epic": str(p.get("epic") or ""),
                "card": str(p.get("card") or ""),
                "released_at": str(p.get("released_at") or p.get("last_seen") or ""),
                "age_seconds": p.get("age_seconds"),
            }
        )

    try:
        raw_msgs = cns_board.read_messages(root, limit=50 if exclude_private else 12, fence=False)
        if exclude_private:
            raw_msgs = streams.filter_board_records_for_private(root, raw_msgs, scope=priv_scope)[-12:]
    except Exception:  # noqa: BLE001
        raw_msgs = []
    board_msgs: list[dict[str, Any]] = []
    for m in reversed(raw_msgs):
        board_msgs.append(
            {
                "id": str(m.get("id") or ""),
                "ts": str(m.get("ts") or ""),
                "from": str(m.get("from") or ""),
                "to": str(m.get("to") or "@all"),
                "kind": str(m.get("kind") or "note"),
                "priority": str(m.get("priority") or "normal"),
                "epic": str(m.get("epic") or ""),
                "card": str(m.get("card") or ""),
                "message": str(m.get("message") or ""),
            }
        )

    try:
        leaderboard = cns_finops.compute_finops_leaderboard(
            root,
            epic_filter=epic_filter,
            include_private=not exclude_private,
        )
    except Exception as exc:  # noqa: BLE001
        leaderboard = {
            "version": 1,
            "rows": [],
            "by_stage": [],
            "summary": {
                "total_verified_cards": 0,
                "verified_cost_usd": 0.0,
                "rework_cost_usd": 0.0,
                "unattributed_cost_usd": 0.0,
                "total_cost_usd": 0.0,
                "total_tokens": 0,
            },
            "pricing_status": pricing_status,
            "pricing_warnings": [str(exc)],
        }

    stage_order = {st: idx for idx, st in enumerate(cns_config.all_stages(repo_root=root))}
    stage_progress = sorted(
        stage_buckets.values(),
        key=lambda s: (stage_order.get(s["stage"], 999), s["stage"]),
    )

    cross_repo_summary = _collect_sanitized_cross_repo_summary(
        root,
        now_dt=now_dt,
        exclude_private=bool(exclude_private),
        global_home=global_home,
    )

    return {
        "version": 1,
        "generated_at": _utc_iso(now_epoch),
        "repo_name": root.name,
        "repo_root": str(root),
        "epic_filter": epic_filter,
        "epic_count": len(epic_dirs),
        "cns_version": cns_version.CNS_VERSION,
        "paused": paused,
        "pause_reason": pause_reason,
        "pause_epoch": pause_epoch,
        "paused_by": paused_by,
        "usage_24h": usage_24h,
        "pricing_status": pricing_status,
        "queue_counts": queue_counts,
        "epics": epics_out,
        "running_epics_count": sum(1 for e in epics_out if e["execution_state"] == "running"),
        "planned_epics_count": sum(1 for e in epics_out if e["execution_state"] == "planned"),
        "idle_epics_count": sum(1 for e in epics_out if e["execution_state"] == "idle"),
        "stage_progress": stage_progress,
        "active_fleet": active_fleet,
        "idle_fallback": {
            "completed_presence": completed_out,
            "ready_queue": top_ready,
        },
        "board_feed": {
            "messages": board_msgs,
            "owner_inbox": owner_inbox_items[:8],
        },
        "leaderboard": leaderboard,
        "cross_repo": cross_repo_summary,
    }


def _empty_cross_repo_summary() -> dict[str, Any]:
    return {
        "has_links": False,
        "ok": True,
        "cross_repo_blocked_count": 0,
        "cross_repo_cycles": [],
        "cross_repo_opaque_stalls": [],
        "blocked_cards": [],
    }


def _collect_sanitized_cross_repo_summary(
    root: Path,
    *,
    now_dt: datetime,
    exclude_private: bool,
    global_home: Path | None = None,
) -> dict[str, Any]:
    try:
        xr_eval = cns_cross_repo.evaluate_repo_cross_links(
            root,
            now_utc=now_dt,
            exclude_private=bool(exclude_private),
            global_home=global_home,
        )
    except Exception:  # noqa: BLE001
        return _empty_cross_repo_summary()

    if not xr_eval.get("has_links"):
        return _empty_cross_repo_summary()

    cycles_out = [
        {
            "cycle": [sanitize_terminal_text(str(node), max_len=120) for node in (cyc.get("cycle") or [])],
            "hops": int(cyc.get("hops") or 0),
            "repos": [sanitize_terminal_text(str(r), max_len=64) for r in (cyc.get("repos") or [])],
        }
        for cyc in (xr_eval.get("cycles") or [])
        if isinstance(cyc, dict)
    ]
    stalls_out = [
        {
            "kind": sanitize_terminal_text(str(st.get("kind") or "cross_repo_opaque_stall"), max_len=48),
            "epic_id": sanitize_terminal_text(str(st.get("epic_id") or ""), max_len=64),
            "card_id": sanitize_terminal_text(str(st.get("card_id") or ""), max_len=32),
            "card_uid": sanitize_terminal_text(str(st.get("card_uid") or ""), max_len=96),
            "ref": sanitize_terminal_text(str(st.get("ref") or ""), max_len=120),
            "target_slug": sanitize_terminal_text(str(st.get("target_slug") or ""), max_len=64),
            "opaque": bool(st.get("opaque")),
            "reachable": bool(st.get("reachable")),
            "blocked_hours": st.get("blocked_hours"),
            "stall_hours": st.get("stall_hours"),
            "summary": sanitize_terminal_text(str(st.get("summary") or ""), max_len=180),
        }
        for st in (xr_eval.get("opaque_stalls") or [])
        if isinstance(st, dict)
    ]
    blocked_out = [
        {
            "epic_id": sanitize_terminal_text(str(b.get("epic_id") or ""), max_len=64),
            "card_id": sanitize_terminal_text(str(b.get("card_id") or ""), max_len=32),
            "card_uid": sanitize_terminal_text(str(b.get("card_uid") or ""), max_len=96),
            "unmet_refs": [sanitize_terminal_text(str(u), max_len=120) for u in (b.get("unmet_refs") or [])],
            "opaque_count": int(b.get("opaque_count") or 0),
            "unreachable_count": int(b.get("unreachable_count") or 0),
            "escalate_attention": bool(b.get("escalate_attention")),
            "blocked_hours": b.get("blocked_hours"),
        }
        for b in (xr_eval.get("blocked_cards") or [])
        if isinstance(b, dict)
    ]
    return {
        "has_links": True,
        "ok": bool(xr_eval.get("ok", True)),
        "cross_repo_blocked_count": len(blocked_out),
        "cross_repo_cycles": cycles_out,
        "cross_repo_opaque_stalls": stalls_out,
        "blocked_cards": blocked_out,
    }


def _extract_registry_paths(raw_obj: Any, base_dir: Path) -> list[Path]:
    """Extract normalized directory Paths from ``repos.json`` or ``portfolio.yaml`` payloads."""
    raw_items: list[Any] = []
    if isinstance(raw_obj, list):
        raw_items = raw_obj
    elif isinstance(raw_obj, dict):
        if isinstance(raw_obj.get("repos"), list):
            raw_items = list(raw_obj["repos"])
        elif isinstance(raw_obj.get("repos"), dict):
            raw_items = list(raw_obj["repos"].values())
        elif isinstance(raw_obj.get("portfolio"), list):
            raw_items = list(raw_obj["portfolio"])
        else:
            for val in raw_obj.values():
                if isinstance(val, (str, dict)):
                    raw_items.append(val)

    out: list[Path] = []
    for item in raw_items:
        raw_p: Any = None
        if isinstance(item, str):
            raw_p = item
        elif isinstance(item, dict):
            raw_p = item.get("path") or item.get("repo_root") or item.get("root")
        if not isinstance(raw_p, str) or not raw_p.strip():
            continue
        cand = Path(raw_p.strip()).expanduser()
        if not cand.is_absolute():
            cand = base_dir / cand
        try:
            resolved = cand.resolve()
        except OSError:
            continue
        if resolved.is_dir():
            out.append(resolved)
    return out


def discover_portfolio_repos(
    primary_repo: Path | str | None = None,
    *,
    repos: Sequence[Path | str] | None = None,
    global_home: Path | None = None,
) -> list[Path]:
    """Discover registered portfolio repositories from ``--repos`` or ``~/.eos/`` registries."""
    discovered: list[Path] = []
    seen: set[Path] = set()

    def _add_path(p: Path) -> None:
        if p not in seen and p.is_dir():
            seen.add(p)
            discovered.append(p)

    if repos:
        for raw_r in repos:
            try:
                resolved = Path(raw_r).expanduser().resolve()
            except OSError:
                continue
            _add_path(resolved)
        return discovered

    if global_home is not None:
        gh = Path(global_home).expanduser().resolve()
        eff_home = gh / ".eos" if (gh / ".eos").exists() and not (gh / ".cns").exists() else gh / ".cns"
    else:
        eff_home = cns_config.global_home_dir() if hasattr(cns_config, "global_home_dir") else cns_trust.global_eos_home()
    if eff_home.is_dir() and not eff_home.is_symlink():
        repos_json = eff_home / "repos.json"
        if repos_json.is_file() and not repos_json.is_symlink():
            try:
                loaded_json = json.loads(repos_json.read_text(encoding="utf-8"))
                for p in _extract_registry_paths(loaded_json, eff_home):
                    _add_path(p)
            except Exception:  # noqa: BLE001
                pass

        for yaml_name in ("portfolio.yaml", "portfolio.yml"):
            pf_yaml = eff_home / yaml_name
            if pf_yaml.is_file() and not pf_yaml.is_symlink():
                try:
                    loaded_yaml = cns_config.yaml_safe_load(pf_yaml.read_text(encoding="utf-8"))
                    for p in _extract_registry_paths(loaded_yaml, eff_home):
                        _add_path(p)
                except Exception:  # noqa: BLE001
                    pass

    if not discovered and primary_repo is not None:
        try:
            prim_resolved = cns_board.resolve_primary_repo_root(primary_repo)
        except Exception:  # noqa: BLE001
            prim_resolved = Path(primary_repo).expanduser().resolve()
        _add_path(prim_resolved)

    return discovered


def collect_portfolio_snapshot(
    repos: Sequence[Path | str] | None = None,
    *,
    primary_repo: Path | str | None = None,
    epic_filter: str | None = None,
    global_home: Path | None = None,
    now_epoch: float | None = None,
) -> dict[str, Any]:
    """Collect a read-only multi-repo portfolio snapshot with trust verification and active-swarm pinning."""
    cur_epoch = float(now_epoch) if now_epoch is not None else time.time()
    repo_paths = discover_portfolio_repos(
        primary_repo,
        repos=repos,
        global_home=global_home,
    )

    entries: list[dict[str, Any]] = []
    for raw_root in repo_paths:
        try:
            root = cns_board.resolve_primary_repo_root(raw_root)
        except Exception:  # noqa: BLE001
            root = raw_root.expanduser().resolve()

        try:
            trust_rep = cns_trust.verify_repo_security(root, global_home=global_home)
        except Exception as exc:  # noqa: BLE001
            trust_rep = {
                "ok": False,
                "status": "critical_failed",
                "critical_findings": [f"Security check error: {exc}"],
                "warnings": [],
            }
        try:
            trust_pol = cns_trust.load_local_trust_policy(root)
        except Exception:  # noqa: BLE001
            trust_pol = {}

        trust_status = str(trust_rep.get("status") or "unknown")
        is_trusted = (
            bool(trust_rep.get("ok", False))
            and trust_status != "critical_failed"
            and not bool(trust_pol.get("untrusted"))
        )
        trust_badge = "TRUSTED" if is_trusted else "[UNTRUSTED]"
        trust_warnings = [
            sanitize_terminal_text(str(w), max_len=160)
            for w in (
                *(trust_rep.get("critical_findings") or []),
                *(trust_rep.get("warnings") or []),
            )
            if str(w).strip()
        ]

        try:
            snap = collect_top_snapshot(
                root,
                epic_filter=epic_filter,
                force=True,
                now_epoch=cur_epoch,
                exclude_private=True,
                global_home=global_home,
            )
        except Exception:  # noqa: BLE001
            snap = {
                "repo_name": root.name,
                "repo_root": str(root),
                "paused": False,
                "pause_reason": "",
                "usage_24h": {"tokens_24h": 0, "cost_usd_24h": 0.0},
                "queue_counts": {
                    "todo": 0,
                    "ready": 0,
                    "in_progress": 0,
                    "blocked": 0,
                    "done": 0,
                    "deferred": 0,
                    "total": 0,
                },
                "active_fleet": [],
                "cross_repo": _empty_cross_repo_summary(),
            }

        epic_titles: list[str] = []
        try:
            priv_scope = streams.collect_private_board_scope(root)
            priv_epic_names = set(priv_scope.get("priv_epic_names") or ())
            priv_rel_paths = set(priv_scope.get("priv_rel_paths") or ())
            for ep_dir in _discover_epic_dirs_for_top(root, epic_filter=epic_filter):
                try:
                    rel_ep = ep_dir.resolve().relative_to(root.resolve()).as_posix()
                except ValueError:
                    rel_ep = ""
                if ep_dir.name in priv_epic_names or (rel_ep and rel_ep in priv_rel_paths):
                    continue
                if cns_privacy.is_epic_in_private_stream(root, ep_dir):
                    continue
                epic_md = cns_config.resolve_epic_meta_dir(ep_dir) / "EPIC.md"
                if epic_md.is_file():
                    ep_fm, _ = cns_privacy._split_card_front_matter(epic_md)
                    if streams._is_epic_meta_private(ep_fm):
                        continue
                ep_title = cns_config.epic_display_name(ep_dir)
                clean_ep = sanitize_terminal_text(ep_title, max_len=80)
                if clean_ep and clean_ep not in priv_epic_names:
                    epic_titles.append(clean_ep)
        except Exception:  # noqa: BLE001
            pass

        woken_items_out: list[dict[str, Any]] = []
        try:
            wake_res = cns_triggers.scan_repo_wake_triggers(
                root,
                epic_filter=epic_filter,
                exclude_private=True,
            )
            for w_item in wake_res.get("woken_candidates") or []:
                if isinstance(w_item, dict):
                    woken_items_out.append(
                        {
                            "epic_id": sanitize_terminal_text(str(w_item.get("epic_id") or "")),
                            "card_id": sanitize_terminal_text(str(w_item.get("card_id") or "")),
                            "title": sanitize_terminal_text(str(w_item.get("title") or ""), max_len=120),
                            "summary": sanitize_terminal_text(str(w_item.get("summary") or ""), max_len=160),
                        }
                    )
        except Exception:  # noqa: BLE001
            woken_items_out = []

        raw_fleet = [r for r in (snap.get("active_fleet") or []) if isinstance(r, dict)]
        sanitized_fleet: list[dict[str, Any]] = []
        stalled_count = 0
        for row in raw_fleet:
            if row.get("stalled") or row.get("retry_loop_detected"):
                stalled_count += 1
            sanitized_fleet.append(
                {
                    "agent": sanitize_terminal_text(str(row.get("agent") or ""), max_len=48),
                    "role": sanitize_terminal_text(str(row.get("role") or "worker"), max_len=24),
                    "tool": sanitize_terminal_text(str(row.get("tool") or ""), max_len=32),
                    "model": sanitize_terminal_text(str(row.get("model") or ""), max_len=48),
                    "epic_id": sanitize_terminal_text(str(row.get("epic_id") or ""), max_len=64),
                    "card_id": sanitize_terminal_text(str(row.get("card_id") or ""), max_len=32),
                    "card_title": sanitize_terminal_text(str(row.get("card_title") or ""), max_len=120),
                    "status": sanitize_terminal_text(str(row.get("status") or ""), max_len=24),
                    "branch": sanitize_terminal_text(str(row.get("branch") or ""), max_len=64),
                    "health_badge": sanitize_terminal_text(str(row.get("health_badge") or "OK"), max_len=24),
                    "elapsed_seconds": row.get("elapsed_seconds"),
                    "tokens": int(row.get("tokens") or 0),
                    "cost_usd": float(row.get("cost_usd") or 0.0),
                    "stalled": bool(row.get("stalled")),
                    "retry_loop_detected": bool(row.get("retry_loop_detected")),
                }
            )

        qc = snap.get("queue_counts") if isinstance(snap.get("queue_counts"), dict) else {}
        u24 = snap.get("usage_24h") if isinstance(snap.get("usage_24h"), dict) else {}
        xr_snap = snap.get("cross_repo") if isinstance(snap.get("cross_repo"), dict) else _empty_cross_repo_summary()
        active_agents = len(sanitized_fleet)
        active_swarm = active_agents > 0 or int(qc.get("in_progress") or 0) > 0
        clean_repo_name = sanitize_terminal_text(str(snap.get("repo_name") or root.name), max_len=48)

        entries.append(
            {
                "index": 0,
                "repo_name": clean_repo_name or "repo",
                "repo_root": str(root),
                "trusted": is_trusted,
                "trust_status": trust_status,
                "trust_badge": trust_badge,
                "readonly_forced": not is_trusted,
                "trust_warnings": trust_warnings,
                "paused": bool(snap.get("paused")),
                "pause_reason": sanitize_terminal_text(str(snap.get("pause_reason") or ""), max_len=160),
                "active_swarm": active_swarm,
                "active_agents": active_agents,
                "stalled_agents": stalled_count,
                "woken_candidates": len(woken_items_out),
                "woken_candidate_items": woken_items_out,
                "epic_titles": epic_titles,
                "queue_counts": {
                    "todo": int(qc.get("todo") or 0),
                    "ready": int(qc.get("ready") or 0),
                    "in_progress": int(qc.get("in_progress") or 0),
                    "blocked": int(qc.get("blocked") or 0),
                    "done": int(qc.get("done") or 0),
                    "deferred": int(qc.get("deferred") or 0),
                    "total": int(qc.get("total") or 0),
                },
                "usage_24h": {
                    "tokens_24h": int(u24.get("tokens_24h") or 0),
                    "cost_usd_24h": float(u24.get("cost_usd_24h") or 0.0),
                },
                "active_fleet": sanitized_fleet,
                "cross_repo": xr_snap,
            }
        )

    entries.sort(
        key=lambda r: (
            0 if r["active_swarm"] else 1,
            -int(r["active_agents"]),
            -int(r["queue_counts"]["in_progress"]),
            -int(r["woken_candidates"]),
            str(r["repo_name"]).lower(),
            str(r["repo_root"]),
        )
    )
    for idx, entry in enumerate(entries, start=1):
        entry["index"] = idx

    pf_xr_blocked = 0
    pf_xr_cycles: list[dict[str, Any]] = []
    pf_xr_stalls: list[dict[str, Any]] = []
    pf_xr_has_links = False
    pf_xr_ok = True
    for entry in entries:
        exr = entry.get("cross_repo") if isinstance(entry.get("cross_repo"), dict) else {}
        if exr.get("has_links"):
            pf_xr_has_links = True
        if not exr.get("ok", True):
            pf_xr_ok = False
        pf_xr_blocked += int(exr.get("cross_repo_blocked_count") or 0)
        for cyc in exr.get("cross_repo_cycles") or []:
            if isinstance(cyc, dict):
                pf_xr_cycles.append({"repo_name": entry["repo_name"], **cyc})
        for st in exr.get("cross_repo_opaque_stalls") or []:
            if isinstance(st, dict):
                pf_xr_stalls.append({"repo_name": entry["repo_name"], **st})

    return {
        "version": 1,
        "mode": "portfolio",
        "generated_at": _utc_iso(cur_epoch),
        "cns_version": cns_version.CNS_VERSION,
        "repos": entries,
        "cross_repo": {
            "has_links": pf_xr_has_links,
            "ok": pf_xr_ok,
            "cross_repo_blocked_count": pf_xr_blocked,
            "cross_repo_cycles": pf_xr_cycles,
            "cross_repo_opaque_stalls": pf_xr_stalls,
        },
        "summary": {
            "total_repos": len(entries),
            "active_swarm_repos": sum(1 for r in entries if r["active_swarm"]),
            "total_active_agents": sum(int(r["active_agents"]) for r in entries),
            "untrusted_repos": sum(1 for r in entries if not r["trusted"]),
            "total_woken_candidates": sum(int(r["woken_candidates"]) for r in entries),
            "total_tokens_24h": sum(int(r["usage_24h"]["tokens_24h"]) for r in entries),
            "total_cost_usd_24h": round(sum(float(r["usage_24h"]["cost_usd_24h"]) for r in entries), 6),
            "cross_repo_blocked_count": pf_xr_blocked,
            "cross_repo_cycles_count": len(pf_xr_cycles),
            "cross_repo_opaque_stalls_count": len(pf_xr_stalls),
        },
    }


def render_portfolio_status_line(portfolio_snapshot: dict[str, Any]) -> str:
    """Render a compact single-line status summary for ``eos top --portfolio --status-line``."""
    summary = portfolio_snapshot.get("summary") if isinstance(portfolio_snapshot.get("summary"), dict) else {}
    return sanitize_terminal_text(
        f"EOS PORTFOLIO repos={int(summary.get('total_repos') or 0)} "
        f"swarms={int(summary.get('active_swarm_repos') or 0)} "
        f"agents={int(summary.get('total_active_agents') or 0)} "
        f"wake={int(summary.get('total_woken_candidates') or 0)} "
        f"untrusted={int(summary.get('untrusted_repos') or 0)} "
        f"24h:${float(summary.get('total_cost_usd_24h') or 0.0):.2f}"
    )


def render_portfolio_snapshot(
    portfolio_snapshot: dict[str, Any],
    width: int = 100,
    no_color: bool = False,
    *,
    height: int | None = None,
    selected_idx: int = 0,
    status_notice: str = "",
) -> str:
    """Render a responsive plain-text (or ANSI-accented) multi-repo ``eos top --portfolio`` view."""
    cols = int(width)
    if cols < MIN_TERMINAL_COLS or (height is not None and int(height) < MIN_TERMINAL_ROWS):
        return "Terminal too small (min 24x8)"

    ver = sanitize_terminal_text(str(portfolio_snapshot.get("cns_version") or cns_version.CNS_VERSION), max_len=16)
    summary = portfolio_snapshot.get("summary") if isinstance(portfolio_snapshot.get("summary"), dict) else {}
    repos = [r for r in (portfolio_snapshot.get("repos") or []) if isinstance(r, dict)]

    total_repos = int(summary.get("total_repos") or len(repos))
    swarm_repos = int(summary.get("active_swarm_repos") or 0)
    total_wake = int(summary.get("total_woken_candidates") or 0)
    untrusted_cnt = int(summary.get("untrusted_repos") or 0)
    tok_24 = int(summary.get("total_tokens_24h") or 0)
    cost_24 = float(summary.get("total_cost_usd_24h") or 0.0)

    lines: list[str] = []
    if cols < COMPACT_BREAKPOINT:
        lines.append(f"EOS PORTFOLIO v{ver} repos={total_repos} swarms={swarm_repos}"[:cols])
        lines.append(f"wake={total_wake} untrusted={untrusted_cnt} ${cost_24:.2f}"[:cols])
    else:
        hdr = (
            f"EOS TOP PORTFOLIO v{ver}  repos:{total_repos}  swarms:{swarm_repos}  "
            f"wake:{total_wake}  untrusted:{untrusted_cnt}  "
            f"24h:{_format_tokens_compact(tok_24)} tok / ${cost_24:.2f}"
        )
        lines.append(hdr)

    lines.append("")
    if not repos:
        lines.append("No repositories registered. Pass --repos <path...> or configure ~/.eos/repos.json.")
    else:
        if cols < COMPACT_BREAKPOINT:
            lines.append(f"  #  {_pad_trunc('REPO', 16)} {'ACT':>3} {'WK':>2} {'TRUST':<11}")
            lines.append("  " + "-" * min(cols - 2, 46))
        elif cols <= WIDE_BREAKPOINT:
            lines.append(
                f"  #  {_pad_trunc('REPO', 22)} {_pad_trunc('SWARM', 10)} "
                f"{_pad_trunc('QUEUE', 12)} {'WAKE':>4} {'24H$':>7} {'TRUST':<12}"
            )
            lines.append("  " + "-" * min(cols - 2, 82))
        else:
            lines.append(
                f"  #  {_pad_trunc('REPO', 24)} {_pad_trunc('SWARM', 12)} "
                f"{_pad_trunc('QUEUE', 14)} {'WAKE':>4} {'24H$':>8} {_pad_trunc('EPICS', 20)} {'TRUST':<12}"
            )
            lines.append("  " + "-" * min(cols - 2, 108))

        for idx, entry in enumerate(repos):
            cursor = ">" if idx == selected_idx else " "
            num_lbl = f"{idx + 1}" if idx < 9 else "-"
            rname = sanitize_terminal_text(str(entry.get("repo_name") or "repo"))
            if entry.get("active_swarm"):
                rname = "* " + rname
            trusted = bool(entry.get("trusted", True))
            trust_raw = sanitize_terminal_text(str(entry.get("trust_badge") or ("TRUSTED" if trusted else "[UNTRUSTED]")))
            trust_disp = (
                _colorize(trust_raw, "32", no_color=no_color)
                if trusted
                else _colorize(trust_raw, "1;31", no_color=no_color)
            )
            act_n = int(entry.get("active_agents") or 0)
            wake_n = int(entry.get("woken_candidates") or 0)
            qc = entry.get("queue_counts") if isinstance(entry.get("queue_counts"), dict) else {}
            q_str = f"{int(qc.get('in_progress') or 0)}p/{int(qc.get('ready') or 0)}r/{int(qc.get('done') or 0)}d"
            u24 = entry.get("usage_24h") if isinstance(entry.get("usage_24h"), dict) else {}
            cost_s = f"${float(u24.get('cost_usd_24h') or 0.0):.2f}"
            if entry.get("paused"):
                swarm_s = "PAUSED"
            elif entry.get("active_swarm"):
                swarm_s = f"SWARM({act_n})"
            else:
                swarm_s = "IDLE"

            ep_titles = [sanitize_terminal_text(str(t)) for t in (entry.get("epic_titles") or []) if str(t).strip()]
            ep_str = ", ".join(ep_titles) if ep_titles else "-"

            if cols < COMPACT_BREAKPOINT:
                row_line = f"{cursor} {num_lbl}  {_pad_trunc(rname, 16)} {act_n:>3} {wake_n:>2} {trust_disp}"
            elif cols <= WIDE_BREAKPOINT:
                row_line = (
                    f"{cursor} {num_lbl}  {_pad_trunc(rname, 22)} {_pad_trunc(swarm_s, 10)} "
                    f"{_pad_trunc(q_str, 12)} {wake_n:>4} {cost_s:>7} {trust_disp}"
                )
            else:
                row_line = (
                    f"{cursor} {num_lbl}  {_pad_trunc(rname, 24)} {_pad_trunc(swarm_s, 12)} "
                    f"{_pad_trunc(q_str, 14)} {wake_n:>4} {cost_s:>8} {_pad_trunc(ep_str, 20)} {trust_disp}"
                )
            lines.append(row_line)

        active_details: list[str] = []
        for entry in repos:
            rname = sanitize_terminal_text(str(entry.get("repo_name") or "repo"), max_len=24)
            for row in entry.get("active_fleet") or []:
                if not isinstance(row, dict):
                    continue
                ag = sanitize_terminal_text(str(row.get("agent") or "-"), max_len=20)
                cid = sanitize_terminal_text(str(row.get("card_id") or "-"), max_len=16)
                ctitle = sanitize_terminal_text(str(row.get("card_title") or ""), max_len=max(16, cols - 48))
                badge = sanitize_terminal_text(str(row.get("health_badge") or "OK"), max_len=14)
                active_details.append(f"  * [{rname}] {ag} -> {cid}: {ctitle} [{badge}]")

        if active_details:
            lines.append("")
            lines.append("Pinned Active Swarms:")
            lines.extend(active_details[:8])

        untrusted_entries = [e for e in repos if not bool(e.get("trusted", True))]
        if untrusted_entries:
            lines.append("")
            lines.append("Supply-Chain Warnings (read-only isolation enforced):")
            for ue in untrusted_entries[:4]:
                rname = sanitize_terminal_text(str(ue.get("repo_name") or "repo"), max_len=24)
                warns = [sanitize_terminal_text(str(w), max_len=max(20, cols - 32)) for w in (ue.get("trust_warnings") or [])]
                warn_txt = warns[0] if warns else "Repository failed verify_repo_security()"
                lines.append(f"  ! [UNTRUSTED] {rname}: {warn_txt}")

        pf_xr = portfolio_snapshot.get("cross_repo") if isinstance(portfolio_snapshot.get("cross_repo"), dict) else {}
        pf_xr_blk = int(pf_xr.get("cross_repo_blocked_count") or 0)
        pf_xr_cyc = [c for c in (pf_xr.get("cross_repo_cycles") or []) if isinstance(c, dict)]
        pf_xr_stl = [s for s in (pf_xr.get("cross_repo_opaque_stalls") or []) if isinstance(s, dict)]
        if pf_xr_blk > 0 or pf_xr_cyc or pf_xr_stl:
            lines.append("")
            lines.append(
                f"Cross-Repo Links: blocked={pf_xr_blk} cycles={len(pf_xr_cyc)} opaque_stalls={len(pf_xr_stl)}"
            )
            for st in pf_xr_stl[:3]:
                lines.append(f"  ! [STALL] {sanitize_terminal_text(str(st.get('summary') or ''), max_len=max(20, cols - 12))}")

    if status_notice:
        lines.append("")
        lines.append(_colorize("NOTICE: " + sanitize_terminal_text(status_notice, max_len=cols - 8), "36", no_color=no_color))

    lines.append("")
    if cols < COMPACT_BREAKPOINT:
        footer = "[1-9/Enter]Inspect [j/k]Sel [q]Quit"
    else:
        footer = "[1-9/Enter] Inspect Repo  [j/k] Select  [R] Refresh  [q] Quit"
    lines.append(footer[:cols])

    if height is not None and int(height) > 0:
        max_h = int(height)
        if len(lines) > max_h:
            lines = lines[: max_h - 1] + [footer]
    return "\n".join(_clip_line_width(ln, cols, no_color=no_color) for ln in lines)


def collect_top_snapshot(
    repo_root: Path | str,
    epic_filter: str | None = None,
    cache: TopSnapshotCache | None = None,
    *,
    force: bool = False,
    liveness_interval: float | None = None,
    now_monotonic: float | None = None,
    now_epoch: float | None = None,
    exclude_private: bool = False,
    global_home: Path | None = None,
) -> dict[str, Any]:
    """Collect a ``stat()``-gated ``eos top`` snapshot with zero subprocess calls on cache hits."""
    root = cns_board.resolve_primary_repo_root(repo_root)
    epic_dirs = _discover_epic_dirs_for_top(root, epic_filter=epic_filter)
    sig = _compute_top_stat_signature(root, epic_dirs)

    cur_mono = float(now_monotonic) if now_monotonic is not None else time.monotonic()
    cur_epoch = float(now_epoch) if now_epoch is not None else time.time()

    cur_gh = str(global_home) if global_home is not None else None
    if cache is not None and not force and cache.snapshot is not None:
        eff_live = (
            float(cache.liveness_refresh_interval)
            if liveness_interval is None
            else float(liveness_interval)
        )
        liveness_fresh = eff_live <= 0.0 or (cur_mono - cache.last_liveness_monotonic) < eff_live
        if (
            cache.repo_root == str(root)
            and cache.epic_filter == epic_filter
            and cache.exclude_private == bool(exclude_private)
            and cache.global_home == cur_gh
            and cache.signature == sig
            and liveness_fresh
        ):
            cache.cache_hits += 1
            return cache.snapshot

    snapshot = _build_snapshot_uncached(
        root,
        epic_dirs,
        epic_filter=epic_filter,
        now_epoch=cur_epoch,
        exclude_private=bool(exclude_private),
        global_home=global_home,
    )
    if cache is not None:
        cache.repo_root = str(root)
        cache.epic_filter = epic_filter
        cache.exclude_private = bool(exclude_private)
        cache.global_home = cur_gh
        cache.signature = sig
        cache.snapshot = snapshot
        cache.last_built_monotonic = cur_mono
        cache.last_liveness_monotonic = cur_mono
        cache.cache_misses += 1
    return snapshot


def _pad_trunc(text: str, width: int) -> str:
    clean = sanitize_terminal_text(text)
    if width <= 0:
        return ""
    if len(clean) > width:
        return (clean[: width - 1] + "~") if width >= 2 else clean[:width]
    return clean.ljust(width)


def _progress_bar(done: int, total: int, width: int = 8) -> str:
    if total <= 0 or width <= 0:
        return "[" + ("-" * max(1, width)) + "]"
    filled = int(round((max(0, min(done, total)) / float(total)) * width))
    return "[" + ("#" * filled) + ("-" * (width - filled)) + "]"


def _colorize(text: str, code: str, *, no_color: bool) -> str:
    if no_color or not code:
        return text
    return f"\x1b[{code}m{text}\x1b[0m"


def _clip_line_width(line: str, cols: int, *, no_color: bool) -> str:
    if cols <= 0:
        return ""
    if no_color or "\x1b" not in line:
        return line[:cols] if len(line) > cols else line
    out: list[str] = []
    vis = 0
    idx = 0
    n = len(line)
    saw_sgr = False
    while idx < n and vis < cols:
        if line[idx] == "\x1b":
            m = _CSI_RE.match(line, idx)
            if m:
                out.append(m.group(0))
                saw_sgr = True
                idx = m.end()
                continue
        out.append(line[idx])
        vis += 1
        idx += 1
    if saw_sgr and idx < n:
        out.append("\x1b[0m")
    return "".join(out)


def render_status_line(snapshot: dict[str, Any]) -> str:
    """Render a compact 1-line tmux/Ghostty/prompt status string from a snapshot."""
    repo = sanitize_terminal_text(snapshot.get("repo_name") or "repo", max_len=24)
    paused = bool(snapshot.get("paused"))
    fleet = [r for r in (snapshot.get("active_fleet") or []) if isinstance(r, dict)]
    qc = snapshot.get("queue_counts") if isinstance(snapshot.get("queue_counts"), dict) else {}
    u24 = snapshot.get("usage_24h") if isinstance(snapshot.get("usage_24h"), dict) else {}

    alerts = sum(
        1
        for r in fleet
        if r.get("stalled") or r.get("retry_loop_detected") or r.get("pid_alive") is False
    )
    if paused:
        state_tok = "PAUSED"
    elif alerts > 0:
        state_tok = f"ALERT:{alerts}"
    elif fleet:
        state_tok = "RUNNING"
    else:
        state_tok = "IDLE"

    done_n = int(qc.get("done") or 0)
    total_n = int(qc.get("total") or 0)
    ready_n = int(qc.get("ready") or 0)
    tok_s = _format_tokens_compact(int(u24.get("tokens_24h") or 0))
    cost_s = f"${float(u24.get('cost_usd_24h') or 0.0):.2f}"
    return sanitize_terminal_text(
        f"EOS [{repo}] {state_tok} | active:{len(fleet)} ready:{ready_n} done:{done_n}/{total_n} | 24h:{tok_s}/{cost_s}"
    )


def render_dirty_diff_overlay(diff_result: dict[str, Any] | None, width: int = 100) -> str:
    """Render a sanitized, ``<untrusted_diff>``-fenced dirty worktree diff overlay."""
    cols = max(MIN_TERMINAL_COLS, int(width))
    res = diff_result if isinstance(diff_result, dict) else {}

    epic_id = sanitize_terminal_text(res.get("epic_id") or "", max_len=40)
    card_id = sanitize_terminal_text(res.get("card_id") or "", max_len=24)
    uid = f"{epic_id}/{card_id}" if (epic_id and card_id) else (card_id or "card")
    branch = sanitize_terminal_text(res.get("branch") or "-", max_len=40)
    wt = sanitize_terminal_text(res.get("worktree") or "-", max_len=max(20, cols - 20))
    decision = sanitize_terminal_text(res.get("decision") or res.get("status") or "unknown", max_len=36)
    source = sanitize_terminal_text(res.get("source") or "none", max_len=24)

    shown_f = int(res.get("shown_files") or 0)
    total_f = int(res.get("total_files") or 0)
    shown_l = int(res.get("shown_lines") or 0)
    total_l = int(res.get("total_lines") or 0)
    red_n = int(res.get("redaction_count") or 0)
    trunc = bool(res.get("truncated"))

    lines: list[str] = [
        f"DIRTY DIFF: {uid} | branch: {branch} | gate: {decision} ({source})",
        f"worktree: {wt}",
        f"files: {shown_f}/{total_f} | lines: {shown_l}/{total_l} | redacted: {red_n}"
        + (" | TRUNCATED" if trunc else ""),
    ]

    files_list = [f for f in (res.get("files") or []) if isinstance(f, dict)]
    if files_list:
        lines.append("Changed files:")
        for f in files_list[:15]:
            fpath = sanitize_terminal_text(f.get("path") or "", max_len=max(16, cols - 24))
            fst = sanitize_terminal_text(f.get("status") or "M", max_len=4)
            add_n = int(f.get("added") or 0)
            rem_n = int(f.get("removed") or 0)
            sens_tag = " [SENSITIVE]" if f.get("sensitive") else ""
            lines.append(f"  {fst} {fpath} (+{add_n}/-{rem_n}){sens_tag}")

    lines.append("<untrusted_diff>")
    raw_diff_text = str(res.get("diff_text") or "")
    if raw_diff_text.strip():
        for raw_ln in raw_diff_text.splitlines():
            clean_ln = sanitize_terminal_text(raw_ln, max_len=cols)
            clean_ln = _UNTRUSTED_DIFF_CLOSE_RE.sub(r"<\/\1", clean_ln)
            lines.append(clean_ln)
    else:
        hints = [sanitize_terminal_text(h, max_len=cols - 4) for h in (res.get("hint_commands") or [])]
        if hints:
            lines.append("(no diff hunks available; suggested commands)")
            for h in hints[:4]:
                lines.append(f"  {h}")
        else:
            lines.append("(no dirty diff hunks)")
    lines.append("</untrusted_diff>")
    lines.append("[j/k/Up/Down] Scroll  [q/Esc/d] Close Diff")
    return "\n".join(line[:cols] if len(line) > cols else line for line in lines)


def _render_leaderboard_lines(
    snapshot: dict[str, Any],
    *,
    width: int,
    no_color: bool,
) -> list[str]:
    lb = snapshot.get("leaderboard") if isinstance(snapshot.get("leaderboard"), dict) else {}
    rows = [r for r in (lb.get("rows") or []) if isinstance(r, dict)]
    summary = lb.get("summary") if isinstance(lb.get("summary"), dict) else {}
    pricing_st = lb.get("pricing_status") if isinstance(lb.get("pricing_status"), dict) else {}
    cost_src = sanitize_terminal_text(pricing_st.get("cost_source") or "estimated_fallback", max_len=24)

    sum_tel = summary.get("has_cost_telemetry") is not False
    hdr_v_s = cns_finops.format_usd_or_unmetered(summary.get("verified_cost_usd"), has_telemetry=sum_tel, decimals=3, unmetered_label="—")
    hdr_r_s = cns_finops.format_usd_or_unmetered(summary.get("rework_cost_usd"), has_telemetry=sum_tel, decimals=3, unmetered_label="—")
    lines: list[str] = []
    hdr = (
        f"FINOPS LEADERBOARD | verified:{int(summary.get('total_verified_cards') or 0)} "
        f"| verified$:{hdr_v_s} "
        f"| rework$:{hdr_r_s} "
        f"| pricing:{cost_src}"
    )
    lines.append(_colorize(hdr[:width], "1;36", no_color=no_color))

    for warn in (lb.get("pricing_warnings") or [])[:2]:
        lines.append(_colorize("WARN: " + sanitize_terminal_text(warn, max_len=width - 6), "33", no_color=no_color))

    if width < COMPACT_BREAKPOINT:
        lines.append(f"{_pad_trunc('MODEL/TOOL', 18)} {'VER':>3} {'$/CRD':>7} {'1ST%':>5}")
        lines.append("-" * min(width, 38))
        if not rows:
            lines.append("(no FinOps usage events recorded yet)")
        for row in rows:
            tool = sanitize_terminal_text(row.get("tool") or "unknown")
            model = sanitize_terminal_text(row.get("model") or "unknown")
            label = model if model not in ("", "unknown") else tool
            cpc = row.get("cost_per_verified_card_usd")
            cpc_s = f"${float(cpc):.3f}" if isinstance(cpc, (int, float)) else "n/a"
            fp = row.get("first_pass_verify_rate")
            fp_s = f"{float(fp) * 100:.0f}%" if isinstance(fp, (int, float)) else "n/a"
            lines.append(
                f"{_pad_trunc(label, 18)} {int(row.get('verified_cards') or 0):>3} {cpc_s:>7} {fp_s:>5}"
            )
    else:
        lines.append(
            f"{_pad_trunc('TOOL / MODEL', 26)} {'VER':>4} {'COST/CRD':>9} {'REWORK$':>9} "
            f"{'1ST-PASS':>8} {'RETRY%':>6} {'CYCLE':>7} {'SOURCE':<12}"
        )
        lines.append("-" * min(width, 92))
        if not rows:
            lines.append("(no FinOps usage events recorded yet; run `eos usage record` or `eos usage ingest`)")
        for row in rows:
            tool = sanitize_terminal_text(row.get("tool") or "unknown")
            model = sanitize_terminal_text(row.get("model") or "unknown")
            label = f"{tool}/{model}" if (model and model != "unknown" and model != tool) else tool
            v_cards = int(row.get("verified_cards") or 0)
            row_tel = row.get("has_cost_telemetry") is not False
            cpc = row.get("cost_per_verified_card_usd")
            cpc_s = cns_finops.format_usd_or_unmetered(cpc, has_telemetry=row_tel, decimals=3, unmetered_label="—")
            rew_s = cns_finops.format_usd_or_unmetered(row.get("rework_cost_usd"), has_telemetry=row_tel, decimals=3, unmetered_label="—")
            fp = row.get("first_pass_verify_rate")
            fp_s = f"{float(fp) * 100:.0f}%" if isinstance(fp, (int, float)) else "n/a"
            rl_s = f"{float(row.get('retry_loop_rate') or 0.0) * 100:.0f}%"
            cyc = row.get("median_cycle_seconds")
            cyc_s = _format_duration_compact(float(cyc)) if isinstance(cyc, (int, float)) else "n/a"
            cs_sum = row.get("cost_source_summary") if isinstance(row.get("cost_source_summary"), dict) else {}
            src_s = sanitize_terminal_text(cs_sum.get("primary") or "unattributed", max_len=12)
            lines.append(
                f"{_pad_trunc(label, 26)} {v_cards:>4} {cpc_s:>9} {rew_s:>9} "
                f"{fp_s:>8} {rl_s:>6} {cyc_s:>7} {src_s:<12}"
            )

    by_stage = [s for s in (lb.get("by_stage") or []) if isinstance(s, dict)]
    if by_stage:
        stage_parts = [
            f"{sanitize_terminal_text(s.get('stage') or '')}:"
            f"{cns_finops.format_usd_or_unmetered(s.get('verified_cost_usd'), has_telemetry=sum_tel, decimals=2, unmetered_label='—')}"
            f"(+{cns_finops.format_usd_or_unmetered(s.get('rework_cost_usd'), has_telemetry=sum_tel, decimals=2, unmetered_label='—')} rew)"
            for s in by_stage[:5]
        ]
        lines.append("Stages: " + " | ".join(stage_parts))

    return [ln[:width] if len(ln) > width else ln for ln in lines]


def render_plain_snapshot(
    snapshot: dict[str, Any],
    width: int = 100,
    show_leaderboard: bool = False,
    no_color: bool = False,
    *,
    height: int | None = None,
    selected_idx: int = 0,
    status_notice: str = "",
    from_portfolio: bool = False,
) -> str:
    """Render a responsive plain-text (or ANSI-accented) snapshot of ``eos top``."""
    cols = int(width)
    if cols < MIN_TERMINAL_COLS or (height is not None and int(height) < MIN_TERMINAL_ROWS):
        return "Terminal too small (min 24x8)"

    repo = sanitize_terminal_text(snapshot.get("repo_name") or "repo", max_len=28)
    ver = sanitize_terminal_text(snapshot.get("cns_version") or cns_version.CNS_VERSION, max_len=16)
    paused = bool(snapshot.get("paused"))
    pause_reason = sanitize_terminal_text(snapshot.get("pause_reason") or "", max_len=max(12, cols - 30))

    u24 = snapshot.get("usage_24h") if isinstance(snapshot.get("usage_24h"), dict) else {}
    tok_24 = int(u24.get("tokens_24h") or 0)
    cost_24 = float(u24.get("cost_usd_24h") or 0.0)
    max_tok = u24.get("max_daily_tokens")
    max_cost = u24.get("max_daily_cost_usd")
    quota_str = ""
    if isinstance(max_tok, int) and max_tok > 0:
        quota_str = f"/{_format_tokens_compact(max_tok)}"
    cost_quota_str = ""
    if isinstance(max_cost, (int, float)) and float(max_cost) > 0:
        cost_quota_str = f"/${float(max_cost):.2f}"

    pricing_st = snapshot.get("pricing_status") if isinstance(snapshot.get("pricing_status"), dict) else {}
    pricing_src = sanitize_terminal_text(pricing_st.get("cost_source") or "estimated_fallback", max_len=20)
    if pricing_st.get("is_stale"):
        pricing_src += "!"

    fleet_now = [r for r in (snapshot.get("active_fleet") or []) if isinstance(r, dict)]
    running_ep_n = int(snapshot.get("running_epics_count") or 0)
    planned_ep_n = int(snapshot.get("planned_epics_count") or 0)
    idle_ep_n = int(snapshot.get("idle_epics_count") or 0)
    state_label = "METASWARM PAUSED" if paused else ("RUNNING" if (fleet_now or running_ep_n > 0) else "IDLE")
    state_colored = _colorize(state_label, "1;31" if paused else ("1;32" if state_label == "RUNNING" else "36"), no_color=no_color)

    lines: list[str] = []
    if cols < COMPACT_BREAKPOINT:
        hdr = f"EOS TOP v{ver} [{repo}] {state_label}"
        lines.append(hdr[:cols])
        lines.append(
            f"24h:{_format_tokens_compact(tok_24)}{quota_str} ${cost_24:.2f}{cost_quota_str} [{pricing_src}]"[:cols]
        )
    else:
        hdr = (
            f"EOS TOP v{ver} [{repo}]  {state_colored}  "
            f"24h:{_format_tokens_compact(tok_24)}{quota_str} tok / ${cost_24:.2f}{cost_quota_str}  "
            f"pricing:{pricing_src}"
        )
        lines.append(hdr)

    if paused and pause_reason:
        lines.append(_colorize(f"PAUSE REASON: {pause_reason}"[:cols], "33", no_color=no_color))

    if show_leaderboard:
        lines.append("")
        lines.extend(_render_leaderboard_lines(snapshot, width=cols, no_color=no_color))
    else:
        qc = snapshot.get("queue_counts") if isinstance(snapshot.get("queue_counts"), dict) else {}
        q_line = (
            f"Queue: todo={int(qc.get('todo') or 0)} ready={int(qc.get('ready') or 0)} "
            f"active={int(qc.get('in_progress') or 0)} blocked={int(qc.get('blocked') or 0)} "
            f"done={int(qc.get('done') or 0)}/{int(qc.get('total') or 0)}"
        )
        lines.append(q_line[:cols])
        if snapshot.get("epics"):
            ep_line = f"Epics: running={running_ep_n} planned={planned_ep_n} idle={idle_ep_n}"
            lines.append(ep_line[:cols])

        stages = [s for s in (snapshot.get("stage_progress") or []) if isinstance(s, dict)]
        if stages:
            bar_w = 5 if cols < COMPACT_BREAKPOINT else 8
            seg_limit = 3 if cols < COMPACT_BREAKPOINT else 6
            segs = [
                f"{sanitize_terminal_text(s.get('stage') or '')} "
                f"{_progress_bar(int(s.get('done') or 0), int(s.get('total') or 0), bar_w)} "
                f"{int(s.get('done') or 0)}/{int(s.get('total') or 0)}"
                for s in stages[:seg_limit]
            ]
            lines.append(("Stages: " + "  ".join(segs))[:cols])

        fleet = [r for r in (snapshot.get("active_fleet") or []) if isinstance(r, dict)]
        lines.append("")
        if fleet:
            if cols < COMPACT_BREAKPOINT:
                lines.append(f"  {_pad_trunc('AGENT', 14)} {_pad_trunc('CARD', 12)} {'HEALTH':<14}")
                lines.append("  " + "-" * min(cols - 2, 44))
            elif cols <= WIDE_BREAKPOINT:
                lines.append(
                    f"  {_pad_trunc('AGENT', 13)} {_pad_trunc('TOOL/MODEL', 16)} "
                    f"{_pad_trunc('CARD', 14)} {_pad_trunc('WKT/BR', 14)} {'COST':>6} {'HEALTH':<14}"
                )
                lines.append("  " + "-" * min(cols - 2, 84))
            else:
                lines.append(
                    f"  {_pad_trunc('AGENT', 14)} {_pad_trunc('TOOL/MODEL', 18)} "
                    f"{_pad_trunc('EPIC/CARD', 20)} {_pad_trunc('BRANCH/WKT', 20)} "
                    f"{_pad_trunc('OWNS', 14)} {'ELAP':>6} {'COST':>6} {'HEALTH':<15}"
                )
                lines.append("  " + "-" * min(cols - 2, 120))

            for idx, row in enumerate(fleet):
                cursor = ">" if idx == selected_idx else " "
                agent_s = sanitize_terminal_text(row.get("agent") or "-")
                tool_s = sanitize_terminal_text(row.get("tool") or "")
                model_s = sanitize_terminal_text(row.get("model") or "")
                tm_s = f"{tool_s}/{model_s}".strip("/") or "-"
                ep_s = sanitize_terminal_text(row.get("epic_id") or "")
                cid_s = sanitize_terminal_text(row.get("card_id") or "")
                card_disp = f"{ep_s}/{cid_s}" if (ep_s and cid_s and cols > WIDE_BREAKPOINT) else (cid_s or ep_s or "-")
                br_s = sanitize_terminal_text(row.get("branch") or "")
                prov_s = sanitize_terminal_text(row.get("provider") or "")
                wkt_disp = f"{prov_s}:{br_s}" if (prov_s and br_s) else (br_s or prov_s or "-")
                if row.get("worktree_dirty"):
                    wkt_disp = "*" + wkt_disp
                owns_list = [sanitize_terminal_text(x) for x in (row.get("owns_paths") or [])]
                owns_s = ",".join(owns_list) if owns_list else "-"
                elap_s = _format_duration_compact(row.get("elapsed_seconds"))
                cost_s = f"${float(row.get('cost_usd') or 0.0):.2f}"
                health_raw = sanitize_terminal_text(row.get("health_badge") or "OK")
                if health_raw.startswith(("RETRY-LOOP", "PID-DEAD", "DIRTY-STALL", "STALLED", "BUDGET!")):
                    health_disp = _colorize(health_raw, "1;31", no_color=no_color)
                elif health_raw.startswith(("WARN", "PAUSED")):
                    health_disp = _colorize(health_raw, "33", no_color=no_color)
                else:
                    health_disp = _colorize(health_raw, "32", no_color=no_color)

                if cols < COMPACT_BREAKPOINT:
                    line = f"{cursor} {_pad_trunc(agent_s, 14)} {_pad_trunc(cid_s or '-', 12)} {health_disp}"
                elif cols <= WIDE_BREAKPOINT:
                    line = (
                        f"{cursor} {_pad_trunc(agent_s, 13)} {_pad_trunc(tm_s, 16)} "
                        f"{_pad_trunc(card_disp, 14)} {_pad_trunc(wkt_disp, 14)} {cost_s:>6} {health_disp}"
                    )
                else:
                    line = (
                        f"{cursor} {_pad_trunc(agent_s, 14)} {_pad_trunc(tm_s, 18)} "
                        f"{_pad_trunc(card_disp, 20)} {_pad_trunc(wkt_disp, 20)} "
                        f"{_pad_trunc(owns_s, 14)} {elap_s:>6} {cost_s:>6} {health_disp}"
                    )
                lines.append(line)
        else:
            idle = snapshot.get("idle_fallback") if isinstance(snapshot.get("idle_fallback"), dict) else {}
            completed = [c for c in (idle.get("completed_presence") or []) if isinstance(c, dict)]
            ready_q = [c for c in (idle.get("ready_queue") or []) if isinstance(c, dict)]
            lines.append("Active Fleet: IDLE (0 active agents)")
            if int(qc.get("total") or 0) == 0 and not stages and int(snapshot.get("epic_count") or 0) == 0:
                lines.append(
                    _colorize(
                        "Onboarding: No EOS epics found — run `eos init` first."[:cols],
                        "36",
                        no_color=no_color,
                    )
                )
            if completed:
                lines.append("Recent Completed Sessions:")
                for c in completed[:4]:
                    c_line = (
                        f"  - {sanitize_terminal_text(c.get('agent') or '')} "
                        f"[{sanitize_terminal_text(c.get('tool') or c.get('role') or '-')}] "
                        f"{sanitize_terminal_text(c.get('card') or c.get('epic') or '')} "
                        f"({_format_duration_compact(c.get('age_seconds'))} ago)"
                    )
                    lines.append(c_line[:cols])
            if ready_q:
                lines.append("Ready Queue (Top 5):")
                for rq in ready_q[:5]:
                    r_line = (
                        f"  * {sanitize_terminal_text(rq.get('card_uid') or '')}: "
                        f"{sanitize_terminal_text(rq.get('title') or '', max_len=max(16, cols - 28))}"
                    )
                    lines.append(r_line[:cols])
            lb_sum = ((snapshot.get("leaderboard") or {}).get("summary") or {}) if isinstance(snapshot.get("leaderboard"), dict) else {}
            lb_tel = lb_sum.get("has_cost_telemetry") is not False
            pv_s = cns_finops.format_usd_or_unmetered(lb_sum.get("verified_cost_usd"), has_telemetry=lb_tel, decimals=3, unmetered_label="—")
            pr_s = cns_finops.format_usd_or_unmetered(lb_sum.get("rework_cost_usd"), has_telemetry=lb_tel, decimals=3, unmetered_label="—")
            lines.append(
                f"FinOps Summary: verified={int(lb_sum.get('total_verified_cards') or 0)} "
                f"verified$={pv_s} "
                f"rework$={pr_s}"[:cols]
            )

        feed = snapshot.get("board_feed") if isinstance(snapshot.get("board_feed"), dict) else {}
        msgs = [m for m in (feed.get("messages") or []) if isinstance(m, dict)]
        inbox = [i for i in (feed.get("owner_inbox") or []) if isinstance(i, dict)]
        if msgs or inbox:
            lines.append("")
            lines.append("Board & Escalation Feed:")
            for item in inbox[:3]:
                i_line = (
                    f"  [INBOX {sanitize_terminal_text(item.get('epic_id') or '')}] "
                    f"{sanitize_terminal_text(item.get('text') or '', max_len=max(16, cols - 24))}"
                )
                lines.append(i_line[:cols])
            for m in msgs[:4]:
                m_line = (
                    f"  [{sanitize_terminal_text(m.get('kind') or 'note')} "
                    f"{sanitize_terminal_text(m.get('from') or '')}->"
                    f"{sanitize_terminal_text(m.get('to') or '@all')}] "
                    f"{sanitize_terminal_text(m.get('message') or '', max_len=max(16, cols - 32))}"
                )
                lines.append(m_line[:cols])

        xr = snapshot.get("cross_repo") if isinstance(snapshot.get("cross_repo"), dict) else {}
        xr_blk = int(xr.get("cross_repo_blocked_count") or 0)
        xr_cyc = [c for c in (xr.get("cross_repo_cycles") or []) if isinstance(c, dict)]
        xr_stl = [s for s in (xr.get("cross_repo_opaque_stalls") or []) if isinstance(s, dict)]
        if xr_blk > 0 or xr_cyc or xr_stl:
            lines.append("")
            lines.append(
                f"Cross-Repo: blocked={xr_blk} cycles={len(xr_cyc)} opaque_stalls={len(xr_stl)}"[:cols]
            )

    if status_notice:
        lines.append("")
        lines.append(_colorize("NOTICE: " + sanitize_terminal_text(status_notice, max_len=cols - 8), "36", no_color=no_color))

    lines.append("")
    if cols < COMPACT_BREAKPOINT:
        footer = "[p]Pause [r]Reclaim [d]Diff [m]Dir [l]FinOps [q]Quit"
        if from_portfolio:
            footer = "[b]Back " + footer
    else:
        footer = "[j/k] Select  [p] Pause/Resume  [r] Reclaim  [d] Dirty Diff  [m] Directive  [l] Leaderboard  [R] Refresh  [q] Quit"
        if from_portfolio:
            footer = "[b/Esc] Portfolio  " + footer
    lines.append(footer[:cols])

    if height is not None and int(height) > 0:
        max_h = int(height)
        if len(lines) > max_h:
            lines = lines[: max_h - 1] + [footer]
    return "\n".join(_clip_line_width(ln, cols, no_color=no_color) for ln in lines)


def _resolve_actor_context(root: Path, agent: str) -> tuple[bool, str]:
    cfg = cns_config.load_repo_config(repo_root=root)
    is_multi = cns_config.is_multi_user_mode(cfg)
    if not is_multi:
        return False, "leader"
    team_cfg = cns_config.load_team_config(cfg)
    member = cns_config.find_team_member(team_cfg, handle=agent, uid=agent)
    if member is None:
        ident = cns_config.resolve_local_identity(root, cfg)
        raw_role = str(ident.get("role") or "unknown").strip().lower()
        leader_tok = str(team_cfg.get("leader") or "").strip().lower()
        if leader_tok and str(agent or "").strip().lower() == leader_tok:
            raw_role = "leader"
    else:
        raw_role = str(member.get("role") or "unknown").strip().lower()
    if raw_role == "leader":
        return True, "leader"
    if raw_role in ("contributor", "member"):
        return True, "member"
    return True, "observer"


def _gate_denial_message(decision: str) -> str:
    messages = {
        "deny_readonly": "Denied: eos top was started in --readonly mode.",
        "deny_requires_confirmation": "Action cancelled (confirmation required).",
        "deny_requires_leader_role": "Denied: multi-user Leader role required for this action.",
        "deny_no_selected_card": "No active card selected.",
        "deny_card_not_stalled": "Selected card appears healthy; force-reclaim requires Leader approval.",
        "deny_invalid_pause_state": "Action invalid for current board pause state.",
    }
    return messages.get(decision, f"Action denied ({decision}).")


def _directive_cli_hint(target_epic: str | None) -> str:
    if target_epic:
        return f'eos board post --to-epic {target_epic} --kind directive --message "..."'
    return 'eos board post --to @all --kind directive --message "..."'


def _perform_pause_toggle(
    root: Path,
    *,
    snapshot: dict[str, Any],
    is_readonly: bool,
    is_multi_user: bool,
    actor_role: str,
    agent: str,
    prompt_fn: Callable[[str], str],
) -> str:
    board_paused = bool(snapshot.get("paused"))
    action = "resume" if board_paused else "pause"
    pre = evaluate_top_action_gate(
        action,
        is_readonly=is_readonly,
        is_multi_user=is_multi_user,
        actor_role=actor_role,
        board_paused=board_paused,
        has_selected_card=bool(snapshot.get("active_fleet")),
        selected_card_stalled=False,
        confirmed=False,
    )
    if pre != "deny_requires_confirmation":
        return _gate_denial_message(pre)

    verb = "Resume board" if board_paused else "Pause all swarms"
    ans = prompt_fn(f"{verb}? Type 'y' to confirm (or 'y:reason'): ").strip()
    if not ans.lower().startswith("y"):
        return "Action cancelled."
    reason = ""
    if ":" in ans:
        reason = ans.split(":", 1)[1].strip()
    if not reason and action == "pause":
        reason = prompt_fn("Pause reason (blank = 'Operator pause from eos top'): ").strip() or "Operator pause from eos top"

    verdict = evaluate_top_action_gate(
        action,
        is_readonly=is_readonly,
        is_multi_user=is_multi_user,
        actor_role=actor_role,
        board_paused=board_paused,
        has_selected_card=bool(snapshot.get("active_fleet")),
        selected_card_stalled=False,
        confirmed=True,
    )
    if verdict != "allow_mutating_action":
        return _gate_denial_message(verdict)

    try:
        if action == "pause":
            cns_board.pause_board(root, message=reason, by=agent)
            return f"Board paused by {agent}."
        cns_board.resume_board(root, message=reason or "Resumed from eos top", by=agent)
        return f"Board resumed by {agent}."
    except Exception as exc:  # noqa: BLE001
        return f"Pause/resume failed: {exc}"


def _perform_reclaim(
    root: Path,
    *,
    snapshot: dict[str, Any],
    selected_row: dict[str, Any] | None,
    is_readonly: bool,
    is_multi_user: bool,
    actor_role: str,
    agent: str,
    prompt_fn: Callable[[str], str],
) -> str:
    has_card = bool(selected_row and selected_row.get("epic_id") and selected_row.get("card_id"))
    stalled = bool(selected_row and selected_row.get("stalled"))
    board_paused = bool(snapshot.get("paused"))

    action = "reclaim" if stalled else "force_reclaim"
    pre = evaluate_top_action_gate(
        action,
        is_readonly=is_readonly,
        is_multi_user=is_multi_user,
        actor_role=actor_role,
        board_paused=board_paused,
        has_selected_card=has_card,
        selected_card_stalled=stalled,
        confirmed=False,
    )
    if pre != "deny_requires_confirmation":
        return _gate_denial_message(pre)

    assert selected_row is not None
    epic_id = str(selected_row["epic_id"])
    card_id = str(selected_row["card_id"])
    reason_preview = sanitize_terminal_text(selected_row.get("liveness_reason") or "operator inspect", max_len=60)
    mode_lbl = "FORCE reclaim healthy card" if not stalled else "Reclaim stalled card"
    ans = prompt_fn(f"{mode_lbl} {epic_id}/{card_id} ({reason_preview})? [y/N]: ").strip().lower()
    if ans not in ("y", "yes"):
        return "Reclaim cancelled."

    verdict = evaluate_top_action_gate(
        action,
        is_readonly=is_readonly,
        is_multi_user=is_multi_user,
        actor_role=actor_role,
        board_paused=board_paused,
        has_selected_card=has_card,
        selected_card_stalled=stalled,
        confirmed=True,
    )
    if verdict != "allow_mutating_action":
        return _gate_denial_message(verdict)

    epic_mod = _load_epic_mod()
    ep_folder = epic_mod.find_epic_folder(root, epic_id)
    if ep_folder is None and (root / "_eos" / "EPIC.md").is_file():
        ep_folder = root
    if ep_folder is None:
        return f"Could not locate epic folder for {epic_id}."

    try:
        ep_obj = epic_mod.load_epic(ep_folder)
        res = epic_mod.reclaim_card(
            ep_obj,
            card_id,
            by_handle=agent,
            reason=f"Reclaimed from eos top ({reason_preview})",
            force=(not stalled),
            repo_root=root,
        )
        return f"Reclaimed {epic_id}/{card_id} -> {res.get('status', 'todo')} (epoch {res.get('claim_epoch', '?')})."
    except Exception as exc:  # noqa: BLE001
        return f"Reclaim failed: {exc}"


def _perform_directive(
    root: Path,
    *,
    snapshot: dict[str, Any],
    selected_row: dict[str, Any] | None,
    epic_filter: str | None,
    is_readonly: bool,
    is_multi_user: bool,
    actor_role: str,
    agent: str,
    prompt_fn: Callable[[str], str],
) -> str:
    board_paused = bool(snapshot.get("paused"))
    has_card = bool(selected_row and selected_row.get("card_id"))
    stalled = bool(selected_row and selected_row.get("stalled"))
    pre = evaluate_top_action_gate(
        "directive",
        is_readonly=is_readonly,
        is_multi_user=is_multi_user,
        actor_role=actor_role,
        board_paused=board_paused,
        has_selected_card=has_card,
        selected_card_stalled=stalled,
        confirmed=False,
    )
    if pre != "deny_requires_confirmation":
        return _gate_denial_message(pre)

    target_epic = epic_filter or (str(selected_row.get("epic_id") or "") if selected_row else "") or None
    hint = _directive_cli_hint(target_epic)
    raw_msg = prompt_fn(f"Directive (1-line, blank=CLI hint): ").strip()
    if not raw_msg:
        return f"CLI handoff: {hint}"

    verdict = evaluate_top_action_gate(
        "directive",
        is_readonly=is_readonly,
        is_multi_user=is_multi_user,
        actor_role=actor_role,
        board_paused=board_paused,
        has_selected_card=has_card,
        selected_card_stalled=stalled,
        confirmed=True,
    )
    if verdict != "allow_mutating_action":
        return _gate_denial_message(verdict)

    try:
        if target_epic:
            try:
                cns_board.post_message(
                    root,
                    from_agent=agent,
                    to_epic=target_epic,
                    kind="directive",
                    message=raw_msg,
                    allow_offline=True,
                    update_presence=False,
                )
                return f"Posted directive to epic {target_epic}."
            except cns_board.NoActiveEpicSessionError:
                pass
        cns_board.post_message(
            root,
            from_agent=agent,
            to="@all",
            epic=target_epic,
            kind="directive",
            message=raw_msg,
            allow_offline=True,
            update_presence=False,
        )
        return "Posted @all directive."
    except Exception as exc:  # noqa: BLE001
        return f"Directive failed ({exc}); CLI: {hint}"


def _open_dirty_diff_for_row(
    root: Path,
    *,
    selected_row: dict[str, Any] | None,
    board_paused: bool,
    is_readonly: bool,
    is_multi_user: bool,
    actor_role: str,
) -> tuple[dict[str, Any] | None, str]:
    has_card = bool(selected_row and selected_row.get("epic_id") and selected_row.get("card_id"))
    stalled = bool(selected_row and selected_row.get("stalled"))
    gate = evaluate_top_action_gate(
        "dirty_diff",
        is_readonly=is_readonly,
        is_multi_user=is_multi_user,
        actor_role=actor_role,
        board_paused=board_paused,
        has_selected_card=has_card,
        selected_card_stalled=stalled,
        confirmed=True,
    )
    if gate != "allow_read_action":
        return None, _gate_denial_message(gate)
    assert selected_row is not None
    diff_res = cns_diff.collect_card_dirty_diff(
        root,
        epic_id=str(selected_row["epic_id"]),
        card_id=str(selected_row["card_id"]),
        card_meta=dict(selected_row.get("card_meta") or {}),
    )
    return diff_res, ""


def _safe_addstr(win: Any, y: int, x: int, text: str, curses_mod: Any, attr: int = 0) -> None:
    try:
        max_y, max_x = win.getmaxyx()
    except Exception:  # noqa: BLE001
        return
    if y < 0 or y >= max_y or x < 0 or x >= max_x:
        return
    avail = max_x - x - 1
    if avail <= 0:
        return
    clean = sanitize_terminal_text(text)[:avail]
    if not clean:
        return
    try:
        if attr:
            win.addnstr(y, x, clean, avail, attr)
        else:
            win.addnstr(y, x, clean, avail)
    except Exception as exc:  # noqa: BLE001
        if curses_mod is not None and isinstance(exc, getattr(curses_mod, "error", Exception)):
            return
        raise


def _run_curses_loop(
    root: Path,
    *,
    epic_filter: str | None,
    interval: float,
    no_color: bool,
    agent: str,
    is_readonly: bool,
    is_multi_user: bool,
    actor_role: str,
    curses_mod: Any,
    portfolio: bool = False,
    repos: Sequence[Path | str] | None = None,
) -> int:
    cache = TopSnapshotCache()
    eff_interval = max(MIN_POLL_INTERVAL_SECONDS, float(interval))

    def _main(stdscr: Any) -> int:
        try:
            curses_mod.curs_set(0)
        except Exception:  # noqa: BLE001
            pass
        stdscr.nodelay(False)
        halfdelay_tenths = max(3, min(255, int(round(eff_interval * 10))))
        try:
            curses_mod.halfdelay(halfdelay_tenths)
        except Exception:  # noqa: BLE001
            stdscr.timeout(int(eff_interval * 1000))

        use_color = False
        if not no_color:
            try:
                if curses_mod.has_colors():
                    curses_mod.start_color()
                    curses_mod.use_default_colors()
                    use_color = True
            except Exception:  # noqa: BLE001
                use_color = False

        selected_idx = 0
        portfolio_selected_idx = 0
        in_portfolio_view = bool(portfolio)
        active_root = root
        active_readonly = bool(is_readonly)
        active_is_multi_user = is_multi_user
        active_actor_role = actor_role
        show_leaderboard = False
        diff_overlay_lines: list[str] | None = None
        diff_scroll = 0
        status_notice = ""
        force_next = True

        def _prompt_curses(prompt_text: str) -> str:
            max_y, max_x = stdscr.getmaxyx()
            row = max(0, max_y - 1)
            stdscr.move(row, 0)
            stdscr.clrtoeol()
            _safe_addstr(stdscr, row, 0, prompt_text, curses_mod)
            stdscr.refresh()
            try:
                curses_mod.nocbreak()
                curses_mod.echo()
                curses_mod.curs_set(1)
            except Exception:  # noqa: BLE001
                pass
            stdscr.timeout(-1)
            try:
                raw_bytes = stdscr.getstr(row, min(max(0, max_x - 2), len(prompt_text)), 240)
                return raw_bytes.decode("utf-8", errors="replace") if isinstance(raw_bytes, bytes) else str(raw_bytes)
            except Exception:  # noqa: BLE001
                return ""
            finally:
                try:
                    curses_mod.noecho()
                    curses_mod.curs_set(0)
                    curses_mod.halfdelay(halfdelay_tenths)
                except Exception:  # noqa: BLE001
                    stdscr.timeout(int(eff_interval * 1000))

        while True:
            max_y, max_x = stdscr.getmaxyx()
            stdscr.erase()
            if in_portfolio_view:
                pf_snap = collect_portfolio_snapshot(
                    repos=repos,
                    primary_repo=root,
                    epic_filter=epic_filter,
                )
                pf_repos = pf_snap.get("repos") or []
                portfolio_selected_idx = max(0, min(portfolio_selected_idx, len(pf_repos) - 1)) if pf_repos else 0
                if max_x < MIN_TERMINAL_COLS or max_y < MIN_TERMINAL_ROWS:
                    _safe_addstr(stdscr, 0, 0, "Terminal too small (min 24x8)", curses_mod)
                else:
                    rendered_pf = render_portfolio_snapshot(
                        pf_snap,
                        width=max(MIN_TERMINAL_COLS, max_x),
                        height=max_y,
                        no_color=True,
                        selected_idx=portfolio_selected_idx,
                        status_notice=status_notice,
                    )
                    for r_idx, line in enumerate(rendered_pf.splitlines()[:max_y]):
                        _safe_addstr(stdscr, r_idx, 0, line, curses_mod)
                stdscr.refresh()
                try:
                    ch = stdscr.getch()
                except KeyboardInterrupt:
                    return 0
                if ch == -1 or ch == getattr(curses_mod, "KEY_RESIZE", -999):
                    continue
                if ch == ord("q"):
                    return 0
                if ch in (ord("j"), getattr(curses_mod, "KEY_DOWN", -1)) and pf_repos:
                    portfolio_selected_idx = min(len(pf_repos) - 1, portfolio_selected_idx + 1)
                elif ch in (ord("k"), getattr(curses_mod, "KEY_UP", -1)) and pf_repos:
                    portfolio_selected_idx = max(0, portfolio_selected_idx - 1)
                elif ch == ord("R"):
                    status_notice = "Refreshed portfolio."
                else:
                    jump_target: dict[str, Any] | None = None
                    if ord("1") <= ch <= ord("9"):
                        j_idx = ch - ord("1")
                        if j_idx < len(pf_repos):
                            jump_target = pf_repos[j_idx]
                            portfolio_selected_idx = j_idx
                    elif ch in (10, 13, getattr(curses_mod, "KEY_ENTER", -1)) and pf_repos:
                        jump_target = pf_repos[portfolio_selected_idx]
                    if jump_target is not None:
                        active_root = Path(jump_target["repo_root"])
                        in_portfolio_view = False
                        selected_idx = 0
                        show_leaderboard = False
                        diff_overlay_lines = None
                        cache.invalidate()
                        force_next = True
                        active_is_multi_user, active_actor_role = _resolve_actor_context(active_root, agent)
                        forced_ro = bool(jump_target.get("readonly_forced") or not jump_target.get("trusted", True))
                        active_readonly = bool(is_readonly or forced_ro)
                        status_notice = (
                            "UNTRUSTED repo (forced read-only)."
                            if forced_ro
                            else f"Inspecting {jump_target.get('repo_name') or active_root.name}."
                        )
                continue

            snap = collect_top_snapshot(active_root, epic_filter=epic_filter, cache=cache, force=force_next)
            force_next = False
            fleet = snap.get("active_fleet") or []
            if fleet:
                selected_idx = max(0, min(selected_idx, len(fleet) - 1))
            else:
                selected_idx = 0
            selected_row = fleet[selected_idx] if fleet else None

            if max_x < MIN_TERMINAL_COLS or max_y < MIN_TERMINAL_ROWS:
                _safe_addstr(stdscr, 0, 0, "Terminal too small (min 24x8)", curses_mod)
            elif diff_overlay_lines is not None:
                visible = diff_overlay_lines[diff_scroll : diff_scroll + max(1, max_y)]
                clip_w = max(1, max_x)
                for r_idx, line in enumerate(visible):
                    _safe_addstr(stdscr, r_idx, 0, line[:clip_w], curses_mod)
            else:
                rendered = render_plain_snapshot(
                    snap,
                    width=max(MIN_TERMINAL_COLS, max_x),
                    height=max_y,
                    show_leaderboard=show_leaderboard,
                    no_color=True,  # curses renders plain text without raw ANSI SGR escapes
                    selected_idx=selected_idx,
                    status_notice=status_notice,
                    from_portfolio=bool(portfolio),
                )
                for r_idx, line in enumerate(rendered.splitlines()[:max_y]):
                    _safe_addstr(stdscr, r_idx, 0, line, curses_mod)
            stdscr.refresh()

            try:
                ch = stdscr.getch()
            except KeyboardInterrupt:
                return 0
            if ch == -1:
                continue
            if ch == getattr(curses_mod, "KEY_RESIZE", -999):
                continue

            if diff_overlay_lines is not None:
                if ch in (ord("q"), ord("d"), 27, 10, 13):
                    diff_overlay_lines = None
                    diff_scroll = 0
                elif ch in (ord("j"), getattr(curses_mod, "KEY_DOWN", -1)):
                    diff_scroll = min(max(0, len(diff_overlay_lines) - 1), diff_scroll + 1)
                elif ch in (ord("k"), getattr(curses_mod, "KEY_UP", -1)):
                    diff_scroll = max(0, diff_scroll - 1)
                elif ch == ord(" "):
                    diff_scroll = min(max(0, len(diff_overlay_lines) - 1), diff_scroll + max(1, max_y - 2))
                continue

            if ch == ord("q"):
                return 0
            if portfolio and ch in (ord("b"), 27):
                in_portfolio_view = True
                show_leaderboard = False
                status_notice = ""
                continue
            if ch in (ord("j"), getattr(curses_mod, "KEY_DOWN", -1)):
                if fleet:
                    selected_idx = min(len(fleet) - 1, selected_idx + 1)
            elif ch in (ord("k"), getattr(curses_mod, "KEY_UP", -1)):
                if fleet:
                    selected_idx = max(0, selected_idx - 1)
            elif ch == ord("R"):
                force_next = True
                status_notice = "Refreshed."
            elif ch == ord("l"):
                show_leaderboard = not show_leaderboard
            elif ch == ord("d"):
                diff_res, err = _open_dirty_diff_for_row(
                    active_root,
                    selected_row=selected_row,
                    board_paused=bool(snap.get("paused")),
                    is_readonly=active_readonly,
                    is_multi_user=active_is_multi_user,
                    actor_role=active_actor_role,
                )
                if err:
                    status_notice = err
                elif diff_res is not None:
                    diff_overlay_lines = render_dirty_diff_overlay(diff_res, width=max(MIN_TERMINAL_COLS, max_x)).splitlines()
                    diff_scroll = 0
            elif ch == ord("p"):
                status_notice = _perform_pause_toggle(
                    active_root,
                    snapshot=snap,
                    is_readonly=active_readonly,
                    is_multi_user=active_is_multi_user,
                    actor_role=active_actor_role,
                    agent=agent,
                    prompt_fn=_prompt_curses,
                )
                force_next = True
            elif ch == ord("r"):
                status_notice = _perform_reclaim(
                    active_root,
                    snapshot=snap,
                    selected_row=selected_row,
                    is_readonly=active_readonly,
                    is_multi_user=active_is_multi_user,
                    actor_role=active_actor_role,
                    agent=agent,
                    prompt_fn=_prompt_curses,
                )
                force_next = True
            elif ch == ord("m"):
                status_notice = _perform_directive(
                    active_root,
                    snapshot=snap,
                    selected_row=selected_row,
                    epic_filter=epic_filter,
                    is_readonly=active_readonly,
                    is_multi_user=active_is_multi_user,
                    actor_role=active_actor_role,
                    agent=agent,
                    prompt_fn=_prompt_curses,
                )
                force_next = True

    try:
        return int(curses_mod.wrapper(_main))
    except KeyboardInterrupt:
        return 0


def _enable_windows_vt100() -> None:
    if os.name != "nt" or ctypes is None:
        return
    try:
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
    except Exception:  # noqa: BLE001
        pass


def _read_vt100_key_posix(timeout: float) -> str:
    if select is None:
        time.sleep(timeout)
        return ""
    try:
        rlist, _, _ = select.select([sys.stdin], [], [], timeout)
    except (OSError, ValueError):
        return ""
    if not rlist:
        return ""
    ch = sys.stdin.read(1)
    if ch == "\x1b":
        try:
            more, _, _ = select.select([sys.stdin], [], [], 0.02)
        except (OSError, ValueError):
            more = []
        if more:
            next_ch = sys.stdin.read(1)
            if next_ch == "[":
                csi_buf: list[str] = []
                for _ in range(32):
                    try:
                        m2, _, _ = select.select([sys.stdin], [], [], 0.01)
                    except (OSError, ValueError):
                        break
                    if not m2:
                        break
                    b = sys.stdin.read(1)
                    if not b:
                        break
                    csi_buf.append(b)
                    if 0x40 <= ord(b) <= 0x7E:  # CSI final byte [@-~]
                        break
                csi_seq = "".join(csi_buf)
                if csi_seq == "A":
                    return "UP"
                if csi_seq == "B":
                    return "DOWN"
                return "ESC"
            if next_ch == "O":
                try:
                    m2, _, _ = select.select([sys.stdin], [], [], 0.01)
                except (OSError, ValueError):
                    m2 = []
                if m2:
                    b = sys.stdin.read(1)
                    if b == "A":
                        return "UP"
                    if b == "B":
                        return "DOWN"
        return "ESC"
    return ch


def _read_vt100_key_windows(timeout: float) -> str:
    if msvcrt is None:
        time.sleep(timeout)
        return ""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if msvcrt.kbhit():
            ch = msvcrt.getwch()
            if ch in ("\x00", "\xe0") and msvcrt.kbhit():
                ext = msvcrt.getwch()
                if ext == "H":
                    return "UP"
                if ext == "P":
                    return "DOWN"
                return ""
            return ch
        time.sleep(0.05)
    return ""


def _run_vt100_loop(
    root: Path,
    *,
    epic_filter: str | None,
    interval: float,
    no_color: bool,
    agent: str,
    is_readonly: bool,
    is_multi_user: bool,
    actor_role: str,
    read_key_fn: Callable[[float], str] | None = None,
    prompt_fn: Callable[[str], str] | None = None,
    write_fn: Callable[[str], None] | None = None,
    size_fn: Callable[[], tuple[int, int]] | None = None,
    max_ticks: int | None = None,
    portfolio: bool = False,
    repos: Sequence[Path | str] | None = None,
) -> int:
    """Pure-stdlib VT100 ANSI screen loop fallback when ``curses`` is unavailable."""
    _enable_windows_vt100()
    cache = TopSnapshotCache()
    eff_interval = max(MIN_POLL_INTERVAL_SECONDS, float(interval))

    out_write = write_fn if write_fn is not None else (lambda s: (sys.stdout.write(s), sys.stdout.flush())[0])
    get_size = (
        size_fn
        if size_fn is not None
        else (lambda: tuple(shutil.get_terminal_size((100, 24))))  # type: ignore[return-value]
    )

    posix_fd: int | None = None
    old_termios: Any = None
    if read_key_fn is None and termios is not None and tty is not None:
        try:
            if sys.stdin.isatty():
                posix_fd = sys.stdin.fileno()
                old_termios = termios.tcgetattr(posix_fd)
                tty.setcbreak(posix_fd)
        except Exception:  # noqa: BLE001
            posix_fd = None
            old_termios = None

    def _default_read_key(timeout: float) -> str:
        if os.name == "nt":
            return _read_vt100_key_windows(timeout)
        return _read_vt100_key_posix(timeout)

    key_reader = read_key_fn if read_key_fn is not None else _default_read_key

    def _default_prompt(prompt_text: str) -> str:
        if posix_fd is not None and old_termios is not None and termios is not None:
            termios.tcsetattr(posix_fd, termios.TCSADRAIN, old_termios)
        try:
            out_write("\x1b[?25h\n" + sanitize_terminal_text(prompt_text))
            return input()
        except EOFError:
            return ""
        finally:
            if posix_fd is not None and tty is not None:
                try:
                    tty.setcbreak(posix_fd)
                except Exception:  # noqa: BLE001
                    pass
            out_write("\x1b[?25l")

    ask_prompt = prompt_fn if prompt_fn is not None else _default_prompt

    selected_idx = 0
    portfolio_selected_idx = 0
    in_portfolio_view = bool(portfolio)
    active_root = root
    active_readonly = bool(is_readonly)
    active_is_multi_user = is_multi_user
    active_actor_role = actor_role
    show_leaderboard = False
    diff_overlay_lines: list[str] | None = None
    diff_scroll = 0
    status_notice = ""
    force_next = True
    ticks = 0

    try:
        out_write("\x1b[?1049h\x1b[?25l")
        while max_ticks is None or ticks < max_ticks:
            ticks += 1
            cols, rows = get_size()

            if in_portfolio_view:
                pf_snap = collect_portfolio_snapshot(
                    repos=repos,
                    primary_repo=root,
                    epic_filter=epic_filter,
                )
                pf_repos = pf_snap.get("repos") or []
                portfolio_selected_idx = max(0, min(portfolio_selected_idx, len(pf_repos) - 1)) if pf_repos else 0
                body = render_portfolio_snapshot(
                    pf_snap,
                    width=cols,
                    height=rows,
                    no_color=no_color,
                    selected_idx=portfolio_selected_idx,
                    status_notice=status_notice,
                )
                out_write("\x1b[H\x1b[2J" + body)

                key = key_reader(eff_interval)
                if not key:
                    continue
                if key == "q":
                    return 0
                if key in ("j", "DOWN") and pf_repos:
                    portfolio_selected_idx = min(len(pf_repos) - 1, portfolio_selected_idx + 1)
                elif key in ("k", "UP") and pf_repos:
                    portfolio_selected_idx = max(0, portfolio_selected_idx - 1)
                elif key == "R":
                    status_notice = "Refreshed portfolio."
                else:
                    jump_target: dict[str, Any] | None = None
                    if len(key) == 1 and "1" <= key <= "9":
                        j_idx = int(key) - 1
                        if j_idx < len(pf_repos):
                            jump_target = pf_repos[j_idx]
                            portfolio_selected_idx = j_idx
                    elif key in ("\n", "\r") and pf_repos:
                        jump_target = pf_repos[portfolio_selected_idx]
                    if jump_target is not None:
                        active_root = Path(jump_target["repo_root"])
                        in_portfolio_view = False
                        selected_idx = 0
                        show_leaderboard = False
                        diff_overlay_lines = None
                        cache.invalidate()
                        force_next = True
                        active_is_multi_user, active_actor_role = _resolve_actor_context(active_root, agent)
                        forced_ro = bool(jump_target.get("readonly_forced") or not jump_target.get("trusted", True))
                        active_readonly = bool(is_readonly or forced_ro)
                        status_notice = (
                            "UNTRUSTED repo (forced read-only)."
                            if forced_ro
                            else f"Inspecting {jump_target.get('repo_name') or active_root.name}."
                        )
                continue

            snap = collect_top_snapshot(active_root, epic_filter=epic_filter, cache=cache, force=force_next)
            force_next = False
            fleet = snap.get("active_fleet") or []
            selected_idx = max(0, min(selected_idx, len(fleet) - 1)) if fleet else 0
            selected_row = fleet[selected_idx] if fleet else None

            if diff_overlay_lines is not None:
                clip_w = max(1, cols)
                visible_overlay = [
                    ln[:clip_w] if len(ln) > clip_w else ln
                    for ln in diff_overlay_lines[diff_scroll : diff_scroll + max(1, rows)]
                ]
                body = "\n".join(visible_overlay)
            else:
                body = render_plain_snapshot(
                    snap,
                    width=cols,
                    height=rows,
                    show_leaderboard=show_leaderboard,
                    no_color=no_color,
                    selected_idx=selected_idx,
                    status_notice=status_notice,
                    from_portfolio=bool(portfolio),
                )
            out_write("\x1b[H\x1b[2J" + body)

            key = key_reader(eff_interval)
            if not key:
                continue
            if diff_overlay_lines is not None:
                if key in ("q", "d", "ESC", "\x1b", "\n", "\r"):
                    diff_overlay_lines = None
                    diff_scroll = 0
                elif key in ("j", "DOWN"):
                    diff_scroll = min(max(0, len(diff_overlay_lines) - 1), diff_scroll + 1)
                elif key in ("k", "UP"):
                    diff_scroll = max(0, diff_scroll - 1)
                elif key == " ":
                    diff_scroll = min(max(0, len(diff_overlay_lines) - 1), diff_scroll + max(1, rows - 2))
                continue

            if key == "q":
                return 0
            if portfolio and key in ("b", "ESC", "\x1b"):
                in_portfolio_view = True
                show_leaderboard = False
                status_notice = ""
                continue
            if key in ("j", "DOWN") and fleet:
                selected_idx = min(len(fleet) - 1, selected_idx + 1)
            elif key in ("k", "UP") and fleet:
                selected_idx = max(0, selected_idx - 1)
            elif key == "R":
                force_next = True
                status_notice = "Refreshed."
            elif key == "l":
                show_leaderboard = not show_leaderboard
            elif key == "d":
                diff_res, err = _open_dirty_diff_for_row(
                    active_root,
                    selected_row=selected_row,
                    board_paused=bool(snap.get("paused")),
                    is_readonly=active_readonly,
                    is_multi_user=active_is_multi_user,
                    actor_role=active_actor_role,
                )
                if err:
                    status_notice = err
                elif diff_res is not None:
                    diff_overlay_lines = render_dirty_diff_overlay(diff_res, width=max(MIN_TERMINAL_COLS, cols)).splitlines()
                    diff_scroll = 0
            elif key == "p":
                status_notice = _perform_pause_toggle(
                    active_root,
                    snapshot=snap,
                    is_readonly=active_readonly,
                    is_multi_user=active_is_multi_user,
                    actor_role=active_actor_role,
                    agent=agent,
                    prompt_fn=ask_prompt,
                )
                force_next = True
            elif key == "r":
                status_notice = _perform_reclaim(
                    active_root,
                    snapshot=snap,
                    selected_row=selected_row,
                    is_readonly=active_readonly,
                    is_multi_user=active_is_multi_user,
                    actor_role=active_actor_role,
                    agent=agent,
                    prompt_fn=ask_prompt,
                )
                force_next = True
            elif key == "m":
                status_notice = _perform_directive(
                    active_root,
                    snapshot=snap,
                    selected_row=selected_row,
                    epic_filter=epic_filter,
                    is_readonly=active_readonly,
                    is_multi_user=active_is_multi_user,
                    actor_role=active_actor_role,
                    agent=agent,
                    prompt_fn=ask_prompt,
                )
                force_next = True
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        if posix_fd is not None and old_termios is not None and termios is not None:
            try:
                termios.tcsetattr(posix_fd, termios.TCSADRAIN, old_termios)
            except Exception:  # noqa: BLE001
                pass
        out_write("\x1b[?25h\x1b[?1049l")


def run_top_cli(
    repo_root: Path | str,
    *,
    epic: str | None = None,
    interval: float = 1.0,
    once: bool = False,
    as_json: bool = False,
    plain: bool = False,
    no_color: bool = False,
    status_line: bool = False,
    agent: str = "operator",
    readonly: bool = False,
    portfolio: bool = False,
    repos: Sequence[Path | str] | None = None,
) -> int:
    """CLI entrypoint for ``epic.py top`` supporting JSON, status-line, plain, VT100, curses, and portfolio modes."""
    root = cns_board.resolve_primary_repo_root(repo_root)
    is_tty = bool(getattr(sys.stdout, "isatty", lambda: False)() and getattr(sys.stdin, "isatty", lambda: False)())
    eff_portfolio = bool(portfolio or repos)

    if status_line or as_json or once or plain or not is_tty:
        if eff_portfolio:
            pf_snapshot = collect_portfolio_snapshot(
                repos=repos,
                primary_repo=root,
                epic_filter=epic,
            )
            if status_line:
                print(render_portfolio_status_line(pf_snapshot))
                return 0
            if as_json:
                print(json.dumps(pf_snapshot, indent=2, ensure_ascii=False, default=str))
                return 0
            term_sz = shutil.get_terminal_size((100, 24))
            print(
                render_portfolio_snapshot(
                    pf_snapshot,
                    width=term_sz.columns,
                    height=term_sz.lines,
                    no_color=no_color or plain,
                )
            )
            return 0

        snapshot = collect_top_snapshot(root, epic_filter=epic, force=True)
        if status_line:
            print(render_status_line(snapshot))
            return 0
        if as_json:
            print(json.dumps(snapshot, indent=2, ensure_ascii=False, default=str))
            return 0
        term_sz = shutil.get_terminal_size((100, 24))
        print(
            render_plain_snapshot(
                snapshot,
                width=term_sz.columns,
                height=term_sz.lines,
                show_leaderboard=False,
                no_color=no_color or plain,
            )
        )
        return 0

    is_multi_user, actor_role = _resolve_actor_context(root, agent)
    if CURSES_MODULE is not None:
        return _run_curses_loop(
            root,
            epic_filter=epic,
            interval=interval,
            no_color=no_color,
            agent=agent,
            is_readonly=bool(readonly),
            is_multi_user=is_multi_user,
            actor_role=actor_role,
            curses_mod=CURSES_MODULE,
            portfolio=eff_portfolio,
            repos=repos,
        )

    return _run_vt100_loop(
        root,
        epic_filter=epic,
        interval=interval,
        no_color=no_color,
        agent=agent,
        is_readonly=bool(readonly),
        is_multi_user=is_multi_user,
        actor_role=actor_role,
        portfolio=eff_portfolio,
        repos=repos,
    )


__all__ = [
    "CURSES_MODULE",
    "TOP_ACTIONS",
    "TOP_ACTION_GATE_DECISIONS",
    "TOP_ACTOR_ROLES",
    "TopSnapshotCache",
    "collect_portfolio_snapshot",
    "collect_top_snapshot",
    "discover_portfolio_repos",
    "evaluate_top_action_gate",
    "render_dirty_diff_overlay",
    "render_plain_snapshot",
    "render_portfolio_snapshot",
    "render_portfolio_status_line",
    "render_status_line",
    "run_top_cli",
    "sanitize_terminal_text",
]
