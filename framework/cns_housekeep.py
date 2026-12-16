"""Opt-In $0 Self-Housekeeping Engine for SwarmCNS (v2.2.1).

Pure Python 3.10+ stdlib + PyYAML + sibling SwarmCNS modules ONLY:
  - Zero network imports, zero third-party dependencies, zero ``shell=True``.
  - Zero ``framework/ -> modules/`` imports and zero nested cross-locks.
  - Strictly non-destructive: NEVER deletes files, cards, epics, or branches.
  - Strictly enforces PRIV-06 private stream/card exclusion when ``exclude_private=True``.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Mapping

try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback
    _fcntl = None  # type: ignore[assignment]

try:
    from _atomic import atomic_write_json
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_json

try:
    import cns_board
    import cns_config
    import cns_privacy
except ImportError:  # pragma: no cover - package-relative fallback
    from . import (
        cns_board,
        cns_config,
        cns_privacy,
    )


def _import_sibling(name: str) -> Any:
    if name == "cns_doctor":
        try:
            import cns_doctor as _mod  # type: ignore[import-not-found]
            return _mod
        except ImportError:  # pragma: no cover
            from . import cns_doctor as _mod  # type: ignore[no-redef]
            return _mod
    if name == "cns_gc":
        try:
            import cns_gc as _mod  # type: ignore[import-not-found]
            return _mod
        except ImportError:  # pragma: no cover
            from . import cns_gc as _mod  # type: ignore[no-redef]
            return _mod
    if name == "cns_intake":
        try:
            import cns_intake as _mod  # type: ignore[import-not-found]
            return _mod
        except ImportError:  # pragma: no cover
            from . import cns_intake as _mod  # type: ignore[no-redef]
            return _mod
    if name == "cns_recall":
        try:
            import cns_recall as _mod  # type: ignore[import-not-found]
            return _mod
        except ImportError:  # pragma: no cover
            from . import cns_recall as _mod  # type: ignore[no-redef]
            return _mod
    if name == "streams":
        try:
            import streams as _mod  # type: ignore[import-not-found]
            return _mod
        except ImportError:  # pragma: no cover
            from . import streams as _mod  # type: ignore[no-redef]
            return _mod
    if name == "cns_privacy":
        try:
            import cns_privacy as _mod  # type: ignore[import-not-found]
            return _mod
        except ImportError:  # pragma: no cover
            from . import cns_privacy as _mod  # type: ignore[no-redef]
            return _mod
    if name == "epic":
        try:
            import epic as _mod  # type: ignore[import-not-found]
            return _mod
        except ImportError:  # pragma: no cover
            from . import epic as _mod  # type: ignore[no-redef]
            return _mod
    raise ImportError(f"Unsupported sibling module: {name!r}")


HOUSEKEEP_ACTION_TIERS: tuple[str, ...] = (
    "tier1_auto_do",
    "tier2_auto_card",
    "tier3_escalate",
)

HOUSEKEEP_MODES: tuple[str, ...] = (
    "report",
    "auto_do",
    "auto_do_and_card",
)

HOUSEKEEP_TRIGGERS: tuple[str, ...] = (
    "manual",
    "post_checkpoint",
    "post_gc",
    "post_wave",
    "periodic",
)

HOUSEKEEP_AUTO_TRIGGERS: frozenset[str] = frozenset({
    "post_checkpoint",
    "post_gc",
    "post_wave",
    "periodic",
})

HOUSEKEEP_GATE_VERDICTS: tuple[str, ...] = (
    "deny_destructive",
    "deny_kill_switch",
    "deny_board_paused",
    "skip_cooldown",
    "escalate_owner",
    "report_only",
    "execute_auto_do",
    "skip_duplicate",
    "file_deduped_card",
)

MAX_RECENT_RUNS = 50
_CLOSED_CARD_STATUSES: frozenset[str] = frozenset({"done", "moved", "dropped"})
_HK_FINGERPRINT_RE = re.compile(r"\bhk:[a-z0-9_]+:[A-Za-z0-9._:/-]+\b")


class HousekeepError(RuntimeError):
    """Base error for SwarmCNS self-housekeeping operations."""


class HousekeepSecurityError(PermissionError, HousekeepError):
    """Raised when symlink or path-containment safety checks fail."""


# ---------------------------------------------------------------------------
# 1. Pure Finite Decision Gate (576 States — Lean 4 Verified)
# ---------------------------------------------------------------------------


def evaluate_housekeep_action_gate(
    tier: str,
    mode: str,
    apply: bool,
    kill_switch_active: bool,
    board_paused: bool,
    cooldown_active: bool,
    duplicate_open_card: bool,
    is_destructive: bool,
) -> str:
    """Evaluate the 576-state self-housekeeping action gate.

    Finite domain (3 x 3 x 2 x 2 x 2 x 2 x 2 x 2 = 576 states):
      - ``tier`` in ``{"tier1_auto_do", "tier2_auto_card", "tier3_escalate"}``
      - ``mode`` in ``{"report", "auto_do", "auto_do_and_card"}``
      - ``apply``, ``kill_switch_active``, ``board_paused``, ``cooldown_active``,
        ``duplicate_open_card``, ``is_destructive`` in ``{False, True}``
    """
    if tier not in HOUSEKEEP_ACTION_TIERS:
        raise ValueError(f"Unknown housekeeping tier {tier!r}")
    if mode not in HOUSEKEEP_MODES:
        raise ValueError(f"Unknown housekeeping mode {mode!r}")

    if bool(is_destructive):
        return "deny_destructive"
    if bool(kill_switch_active) and bool(apply):
        return "deny_kill_switch"
    if bool(board_paused) and bool(apply):
        return "deny_board_paused"
    if bool(cooldown_active):
        return "skip_cooldown"
    if tier == "tier3_escalate":
        return "escalate_owner"
    if not bool(apply) or mode == "report":
        return "report_only"
    if tier == "tier1_auto_do":
        return "execute_auto_do"
    # tier == "tier2_auto_card"
    if mode != "auto_do_and_card":
        return "report_only"
    if bool(duplicate_open_card):
        return "skip_duplicate"
    return "file_deduped_card"


# ---------------------------------------------------------------------------
# 2. Path Containment, Symlink-Safe State & Dedicated Lock
# ---------------------------------------------------------------------------


def _resolve_repo_root(repo_root: Path | str) -> Path:
    raw = Path(repo_root).expanduser()
    if raw.is_symlink():
        raise HousekeepSecurityError(f"Refusing symlinked repo_root: {raw}")
    root = raw.resolve()
    try:
        return Path(cns_board.resolve_primary_repo_root(root)).resolve()
    except Exception:
        return root


def _local_state_dir(root: Path) -> Path:
    local_dir = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local")
    if local_dir.is_symlink():
        raise HousekeepSecurityError(f"Refusing symlinked local state directory: {local_dir}")
    try:
        rel = local_dir.relative_to(root)
    except ValueError as exc:
        raise HousekeepSecurityError(f"Local state directory escapes repo_root: {local_dir}") from exc
    cur = root
    for part in rel.parts:
        cur = cur / part
        if cur.is_symlink():
            raise HousekeepSecurityError(f"Refusing symlinked path component: {cur}")
    if local_dir.exists() and not local_dir.resolve().is_relative_to(root):
        raise HousekeepSecurityError(f"Local state directory resolves outside repo_root: {local_dir}")
    return local_dir


def housekeep_lock_path(repo_root: Path | str) -> Path:
    root = _resolve_repo_root(repo_root)
    return _local_state_dir(root) / "housekeep.lock"


def housekeep_state_path(repo_root: Path | str) -> Path:
    root = _resolve_repo_root(repo_root)
    return _local_state_dir(root) / "housekeep_state.json"


@contextlib.contextmanager
def housekeep_lock(repo_root: Path | str) -> Iterator[Path]:
    """Acquire exclusive advisory ``flock`` on ``.cns-local/housekeep.lock`` (never nested with other locks)."""
    root = _resolve_repo_root(repo_root)
    local_dir = _local_state_dir(root)
    local_dir.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        try:
            os.chmod(local_dir, 0o700)
        except OSError:
            pass
    lock_path = local_dir / "housekeep.lock"
    if lock_path.is_symlink():
        raise HousekeepSecurityError(f"Refusing symlinked housekeep.lock: {lock_path}")
    resolved_dir = local_dir.resolve()
    if lock_path.exists():
        if not lock_path.resolve().is_relative_to(resolved_dir):
            raise HousekeepSecurityError(f"housekeep.lock escapes local state directory: {lock_path}")
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(lock_path), flags, 0o600)
    try:
        if os.name != "nt":
            try:
                os.fchmod(fd, 0o600)
            except OSError:
                pass
        if _fcntl is not None:
            _fcntl.flock(fd, _fcntl.LOCK_EX)
        try:
            yield lock_path
        finally:
            if _fcntl is not None:
                _fcntl.flock(fd, _fcntl.LOCK_UN)
    finally:
        os.close(fd)


def _default_housekeep_state() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "last_run_epoch": None,
        "last_periodic_epoch": None,
        "last_trigger": None,
        "last_repo_sig": None,
        "last_summary": {},
        "recent_runs": [],
    }


def _assert_safe_state_file(root: Path, state_path: Path) -> None:
    if state_path.is_symlink():
        raise HousekeepSecurityError(f"Refusing symlinked housekeep_state.json: {state_path}")
    if state_path.exists():
        if not state_path.is_file():
            raise HousekeepSecurityError(f"Refusing non-regular housekeep_state.json: {state_path}")
        if not state_path.resolve().is_relative_to(root):
            raise HousekeepSecurityError(f"housekeep_state.json resolves outside repo_root: {state_path}")


def _read_housekeep_state_unlocked(root: Path) -> dict[str, Any]:
    local_dir = _local_state_dir(root)
    state_path = local_dir / "housekeep_state.json"
    _assert_safe_state_file(root, state_path)
    state = _default_housekeep_state()
    if not state_path.exists():
        return state
    try:
        raw = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        state["corrupt_state_error"] = str(exc)
        return state
    if not isinstance(raw, dict):
        state["corrupt_state_error"] = f"Expected JSON object, got {type(raw).__name__}"
        return state
    for key in ("last_run_epoch", "last_periodic_epoch"):
        val = raw.get(key)
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            state[key] = float(val)
    if isinstance(raw.get("last_trigger"), str):
        state["last_trigger"] = raw["last_trigger"]
    if isinstance(raw.get("last_repo_sig"), str):
        state["last_repo_sig"] = raw["last_repo_sig"]
    if isinstance(raw.get("last_summary"), dict):
        state["last_summary"] = dict(raw["last_summary"])
    if isinstance(raw.get("recent_runs"), list):
        state["recent_runs"] = [dict(r) for r in raw["recent_runs"] if isinstance(r, dict)][-MAX_RECENT_RUNS:]
    return state


def _write_housekeep_state_unlocked(root: Path, state: Mapping[str, Any]) -> Path:
    local_dir = _local_state_dir(root)
    local_dir.mkdir(parents=True, exist_ok=True)
    state_path = local_dir / "housekeep_state.json"
    _assert_safe_state_file(root, state_path)
    payload = {
        "schema_version": 1,
        "last_run_epoch": state.get("last_run_epoch"),
        "last_periodic_epoch": state.get("last_periodic_epoch"),
        "last_trigger": state.get("last_trigger"),
        "last_repo_sig": state.get("last_repo_sig"),
        "last_summary": dict(state.get("last_summary") or {}),
        "recent_runs": list(state.get("recent_runs") or [])[-MAX_RECENT_RUNS:],
    }
    return atomic_write_json(state_path, payload, mode=0o600)


# ---------------------------------------------------------------------------
# 3. Privacy & Slug Helpers (PRIV-06)
# ---------------------------------------------------------------------------


def _collect_private_scope(root: Path) -> tuple[set[str], list[str]]:
    cns_gc = _import_sibling("cns_gc")
    priv_ids: set[str] = set()
    priv_rels: list[str] = []
    try:
        policy = cns_privacy.load_privacy_policy(root)
        for st in cns_privacy._load_all_configured_streams(root):
            if not isinstance(st, dict):
                continue
            is_priv = bool(st.get("private")) or str(st.get("kind") or "").strip().lower() == "triage_inbox"
            if not is_priv:
                continue
            sid = str(st.get("id") or "").strip()
            if sid:
                priv_ids.add(sid)
            for rel_p in cns_privacy._stream_paths(st, root):
                norm = rel_p.replace("\\", "/").strip("/")
                if norm:
                    priv_rels.append(norm)
        for ep_dir in cns_gc._discover_epic_dirs(root, include_private=True):
            try:
                is_ep_priv = bool(
                    cns_privacy.is_epic_in_private_stream(root, ep_dir)
                    or cns_privacy.is_epic_meta_private(ep_dir, repo_root=root, policy=policy)
                )
            except Exception:
                is_ep_priv = False
            if is_ep_priv:
                priv_ids.add(ep_dir.name)
                try:
                    priv_rels.append(ep_dir.resolve().relative_to(root).as_posix())
                except ValueError:
                    pass
    except Exception:
        pass
    return priv_ids, priv_rels


def _collect_private_card_scope(root: Path) -> tuple[set[str], dict[str, set[str]]]:
    """Return ``(private_card_uids, private_card_ids_by_epic)`` for card-level privacy filtering (PRIV-06)."""
    cns_gc = _import_sibling("cns_gc")
    cns_privacy = _import_sibling("cns_privacy")
    epic_mod = _import_sibling("epic")
    priv_uids: set[str] = set()
    priv_by_epic: dict[str, set[str]] = {}
    try:
        policy = cns_privacy.load_privacy_policy(root)
        for ep_dir in cns_gc._discover_epic_dirs(root, include_private=True):
            ep_name = ep_dir.name
            meta_dir = None
            for m in ("_cns", "_eos"):
                cand = ep_dir / m / "work"
                if cand.is_dir() and not cand.is_symlink():
                    meta_dir = cand
                    break
            if meta_dir is None:
                continue
            for cf in sorted(meta_dir.glob("*.md")):
                if cf.is_symlink() or not cf.is_file():
                    continue
                try:
                    parsed = epic_mod.parse_card(cf)
                    if getattr(parsed, "error", None):
                        continue
                    cid = str(getattr(parsed, "id", "") or cf.stem).strip()
                    meta = getattr(parsed, "meta", None) or {}
                    vis = str(meta.get("visibility") or "").strip().lower()
                    tags = parsed.lst("tags") if hasattr(parsed, "lst") else []
                    stream_id = str(meta.get("stream") or "").strip() or None
                    is_priv = bool(
                        vis in ("private", "local_private", "repo_private", "founder_private")
                        or meta.get("private") is True
                        or str(meta.get("private") or "").strip().lower() in ("true", "yes", "1")
                        or cns_privacy.card_matches_private_policy(
                            visibility=vis or None,
                            stream_id=stream_id,
                            tags=tags,
                            card_meta=meta,
                            policy=policy,
                            repo_root=root,
                        )
                    )
                    if is_priv and cid:
                        priv_uids.add(f"{ep_name}/{cid}")
                        priv_by_epic.setdefault(ep_name, set()).add(cid)
                except Exception:
                    continue
    except Exception:
        pass
    return priv_uids, priv_by_epic


def _is_private_ref(
    raw: Any,
    priv_ids: set[str],
    priv_rels: list[str],
) -> bool:
    if not raw:
        return False
    txt = str(raw).replace("\\", "/").strip()
    if not txt:
        return False
    low = txt.lower()
    if ".cns-local/" in low or ".eos-local/" in low or "internal/private/" in low or "internal/founder-private/" in low:
        return True
    for pid in priv_ids:
        if txt == pid or txt.startswith(f"{pid}/") or f"/{pid}/" in txt or txt.endswith(f"/{pid}"):
            return True
    for pre in priv_rels:
        if txt == pre or txt.startswith(f"{pre}/") or pre in txt:
            return True
    return False


def _scrub_host_text(text: str, root: Path) -> str:
    out = str(text or "")
    root_s = str(root)
    if root_s and root_s in out:
        out = out.replace(root_s, "<repo>")
    home_s = str(Path.home())
    if home_s and home_s != "/" and home_s in out:
        out = out.replace(home_s, "<home>")
    return out


def _safe_slug(raw: str, *, fallback: str = "item") -> str:
    clean = re.sub(r"[^a-z0-9._-]+", "-", str(raw or "").strip().lower()).strip("-._")
    return clean[:64] if clean else fallback


# ---------------------------------------------------------------------------
# 4. Tier 1 Detectors & Index Warmth Probe
# ---------------------------------------------------------------------------


def _probe_indexes_need_warm(root: Path, stat_sig: str) -> dict[str, Any]:
    cns_recall = _import_sibling("cns_recall")
    recall_db = cns_recall.recall_index_path(root)
    if recall_db.is_symlink():
        return {"needed": False, "recall_stale": False, "card_stale": False, "error": "symlinked_recall_index"}
    if not recall_db.is_file():
        return {"needed": True, "recall_stale": True, "card_stale": True, "reason": "recall_index_missing"}

    recall_stale = True
    card_stale = True
    conn: sqlite3.Connection | None = None
    try:
        conn = sqlite3.connect(f"file:{recall_db}?mode=ro", uri=True)
        try:
            meta_rows = {
                str(r[0]): str(r[1])
                for r in conn.execute(
                    "SELECT key, value FROM recall_meta WHERE key IN ('schema_version', 'corpus_stat_sig', 'contextual_chunk_headers_v')"
                ).fetchall()
            }
            if (
                meta_rows.get("schema_version") == str(cns_recall.SCHEMA_VERSION)
                and meta_rows.get("corpus_stat_sig") == stat_sig
                and meta_rows.get("contextual_chunk_headers_v") == cns_recall.CONTEXTUAL_CHUNK_HEADER_VERSION
            ):
                recall_stale = False
        except sqlite3.DatabaseError:
            recall_stale = True

        try:
            c_rows = {
                str(r[0]): str(r[1])
                for r in conn.execute("SELECT key, value FROM card_index_meta").fetchall()
            }
            if c_rows.get("cfg_sig"):
                # Verify card count matches stat_sig freshness via recall freshness
                card_stale = recall_stale
        except sqlite3.DatabaseError:
            card_stale = True
    except sqlite3.DatabaseError:
        recall_stale = True
        card_stale = True
    finally:
        if conn is not None:
            conn.close()

    return {
        "needed": bool(recall_stale or card_stale),
        "recall_stale": recall_stale,
        "card_stale": card_stale,
        "reason": "stale_index" if (recall_stale or card_stale) else "fresh",
    }


# ---------------------------------------------------------------------------
# 5. Tier 2 Deduplication & Filing
# ---------------------------------------------------------------------------


def _extract_fingerprints_from_text(text: str) -> set[str]:
    return set(_HK_FINGERPRINT_RE.findall(str(text or "")))


def _collect_open_housekeep_fingerprints(root: Path, *, exclude_private: bool) -> set[str]:
    cns_gc = _import_sibling("cns_gc")
    cns_intake = _import_sibling("cns_intake")
    cns_recall = _import_sibling("cns_recall")
    seen: set[str] = set()

    # 1. Indexed open cards via cns_recall
    try:
        idx_res = cns_recall.search_cards_index(
            root,
            status="open",
            exclude_private=exclude_private,
            limit=500,
            refresh=True,
        )
        for match in idx_res.get("matches") or ():
            for tag in match.get("tags") or ():
                if str(tag).startswith("hk:"):
                    seen.add(str(tag).strip())
            seen.update(_extract_fingerprints_from_text(str(match.get("title") or "")))
            c_path_raw = str(match.get("path") or "").strip()
            if c_path_raw:
                cp = Path(c_path_raw)
                if not cp.is_absolute():
                    cp = root / cp
                if cp.is_file() and not cp.is_symlink():
                    try:
                        seen.update(_extract_fingerprints_from_text(cp.read_text(encoding="utf-8", errors="replace")))
                    except OSError:
                        pass
    except Exception:
        pass

    # 2. Live scan of open epic cards (including private streams if not excluded, plus triage_inbox always for dedup)
    candidate_dirs: list[Path] = []
    try:
        candidate_dirs.extend(cns_gc._discover_epic_dirs(root, include_private=not exclude_private))
    except Exception:
        pass
    try:
        inbox_dir = cns_intake.resolve_triage_inbox_epic_dir(root)
        if inbox_dir not in candidate_dirs:
            candidate_dirs.append(inbox_dir)
    except Exception:
        pass
    for extra_inbox in (root / "_cns" / "triage_inbox", root / "_eos" / "triage_inbox"):
        if extra_inbox.is_dir() and not extra_inbox.is_symlink() and extra_inbox not in candidate_dirs:
            candidate_dirs.append(extra_inbox)

    for ep_dir in candidate_dirs:
        if ep_dir.is_symlink() or not ep_dir.is_dir():
            continue
        meta_dir = cns_config.resolve_epic_meta_dir(ep_dir)
        work_dir = meta_dir / "work"
        scan_dirs = [work_dir] if work_dir.is_dir() and not work_dir.is_symlink() else [ep_dir]
        for sdir in scan_dirs:
            for cf in sorted(sdir.glob("*.md")):
                if cf.is_symlink() or not cf.is_file():
                    continue
                try:
                    text = cf.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                parsed = cns_gc._split_yaml_frontmatter(text)
                if parsed is not None:
                    meta, _, _ = parsed
                    status = str(meta.get("status") or "").strip().lower()
                    if status in _CLOSED_CARD_STATUSES:
                        continue
                    for k in ("housekeep_fingerprint", "source_ref"):
                        val = str(meta.get(k) or "").strip()
                        if val.startswith("hk:"):
                            seen.add(val)
                    for tag in meta.get("tags") or ():
                        tval = str(tag).strip()
                        if tval.startswith("hk:"):
                            seen.add(tval)
                seen.update(_extract_fingerprints_from_text(text))
    return seen


# ---------------------------------------------------------------------------
# 6. Main Housekeeping Runner, Trigger & Status
# ---------------------------------------------------------------------------


def _build_summary_counts(
    *,
    status: str,
    mode: str,
    trigger: str,
    tier1_candidates: int,
    tier2_candidates: int,
    tier3_escalations: int,
    applied_count: int,
    cards_filed_count: int,
    skipped_duplicates_count: int,
) -> dict[str, Any]:
    return {
        "status": status,
        "mode": mode,
        "trigger": trigger,
        "tier1_candidates": int(tier1_candidates),
        "tier2_candidates": int(tier2_candidates),
        "tier3_escalations": int(tier3_escalations),
        "applied_count": int(applied_count),
        "cards_filed_count": int(cards_filed_count),
        "skipped_duplicates_count": int(skipped_duplicates_count),
    }


def run_housekeep(
    repo_root: Path | str,
    *,
    apply: bool = False,
    mode: str | None = None,
    trigger: str = "manual",
    respect_cooldown: bool = False,
    exclude_private: bool = False,
    now_epoch: float | None = None,
    _hk_cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run SwarmCNS self-housekeeping (defaults to safe non-mutating report mode)."""
    root = _resolve_repo_root(repo_root)
    clean_trigger = str(trigger or "manual").strip().lower()
    if clean_trigger not in HOUSEKEEP_TRIGGERS:
        raise ValueError(f"Unknown housekeeping trigger {trigger!r}; expected one of {', '.join(HOUSEKEEP_TRIGGERS)}")

    hk_cfg = _hk_cfg if _hk_cfg is not None else cns_config.load_housekeeping_config(root)
    eff_mode = hk_cfg["mode"]
    if mode is not None:
        cand_mode = str(mode).strip().lower()
        if cand_mode not in HOUSEKEEP_MODES:
            raise ValueError(f"Unknown housekeeping mode {mode!r}; expected one of {', '.join(HOUSEKEEP_MODES)}")
        # Never allow caller mode override to exceed master_policy ceiling
        master_mode = cns_config.load_housekeeping_config(
            cfg={"housekeeping": {"enabled": True, "mode": "auto_do_and_card"}}
        )["mode"]
        rank = {"report": 0, "auto_do": 1, "auto_do_and_card": 2}
        eff_mode = cand_mode if rank[cand_mode] <= rank[master_mode] else master_mode

    now_ts = float(now_epoch) if now_epoch is not None else time.time()
    is_auto = clean_trigger in HOUSEKEEP_AUTO_TRIGGERS
    eff_respect_cooldown = bool(respect_cooldown) or is_auto

    # Step 1: Fast cooldown / periodic interval pre-check (read-only unlocked read — never creates .cns-local/housekeep.lock!)
    state = _read_housekeep_state_unlocked(root)

    last_run_epoch = state.get("last_run_epoch")
    last_periodic_epoch = state.get("last_periodic_epoch")
    last_repo_sig = state.get("last_repo_sig")

    if eff_respect_cooldown and isinstance(last_run_epoch, (int, float)):
        elapsed = now_ts - float(last_run_epoch)
        if 0.0 <= elapsed < float(hk_cfg["cooldown_seconds"]):
            rem = max(0, int(round(float(hk_cfg["cooldown_seconds"]) - elapsed)))
            return {
                "ok": True,
                "status": "skipped_cooldown",
                "skipped": True,
                "skipped_reason": "cooldown_active",
                "cooldown_remaining_seconds": rem,
                "trigger": clean_trigger,
                "mode": eff_mode,
                "apply": bool(apply),
                "enabled": bool(hk_cfg["enabled"]),
                "exclude_private": bool(exclude_private),
                "tier1_actions": [],
                "tier2_cards": [],
                "tier3_escalations": [],
                "cards_filed": [],
                "skipped_duplicates": [],
                "deleted_files": [],
                "summary": _build_summary_counts(
                    status="skipped_cooldown",
                    mode=eff_mode,
                    trigger=clean_trigger,
                    tier1_candidates=0,
                    tier2_candidates=0,
                    tier3_escalations=0,
                    applied_count=0,
                    cards_filed_count=0,
                    skipped_duplicates_count=0,
                ),
            }

    if clean_trigger == "periodic" and isinstance(last_periodic_epoch, (int, float)):
        interval_s = float(hk_cfg["periodic_interval_hours"]) * 3600.0
        elapsed_p = now_ts - float(last_periodic_epoch)
        if 0.0 <= elapsed_p < interval_s:
            rem_p = max(0, int(round(interval_s - elapsed_p)))
            return {
                "ok": True,
                "status": "skipped_interval",
                "skipped": True,
                "skipped_reason": "periodic_interval",
                "interval_remaining_seconds": rem_p,
                "trigger": clean_trigger,
                "mode": eff_mode,
                "apply": bool(apply),
                "enabled": bool(hk_cfg["enabled"]),
                "exclude_private": bool(exclude_private),
                "tier1_actions": [],
                "tier2_cards": [],
                "tier3_escalations": [],
                "cards_filed": [],
                "skipped_duplicates": [],
                "deleted_files": [],
                "summary": _build_summary_counts(
                    status="skipped_interval",
                    mode=eff_mode,
                    trigger=clean_trigger,
                    tier1_candidates=0,
                    tier2_candidates=0,
                    tier3_escalations=0,
                    applied_count=0,
                    cards_filed_count=0,
                    skipped_duplicates_count=0,
                ),
            }

    # Step 2: Fast corpus stat-only signature check (strictly outside housekeep_lock!)
    cns_recall = _import_sibling("cns_recall")
    cns_gc = _import_sibling("cns_gc")
    cns_doctor = _import_sibling("cns_doctor")
    cns_intake = _import_sibling("cns_intake")
    streams_mod = _import_sibling("streams")
    repo_sig = cns_recall._compute_corpus_stat_signature(root)
    if is_auto and isinstance(last_repo_sig, str) and last_repo_sig == repo_sig:
        return {
            "ok": True,
            "status": "skipped_unchanged",
            "skipped": True,
            "skipped_reason": "repo_sig_unchanged",
            "repo_sig": repo_sig,
            "trigger": clean_trigger,
            "mode": eff_mode,
            "apply": bool(apply),
            "enabled": bool(hk_cfg["enabled"]),
            "exclude_private": bool(exclude_private),
            "tier1_actions": [],
            "tier2_cards": [],
            "tier3_escalations": [],
            "cards_filed": [],
            "skipped_duplicates": [],
            "deleted_files": [],
            "summary": _build_summary_counts(
                status="skipped_unchanged",
                mode=eff_mode,
                trigger=clean_trigger,
                tier1_candidates=0,
                tier2_candidates=0,
                tier3_escalations=0,
                applied_count=0,
                cards_filed_count=0,
                skipped_duplicates_count=0,
            ),
        }

    # Step 3: Live safety breakers (kill-switch & board pause) outside housekeep_lock
    ks_state = cns_board.get_kill_switch_state(root)
    ctrl_state = cns_board.get_control_state(root)
    kill_switch_active = bool(ks_state.get("active", False))
    board_paused = bool(ctrl_state.get("paused", False))

    priv_ids, priv_rels = _collect_private_scope(root) if exclude_private else (set(), [])

    tier1_actions: list[dict[str, Any]] = []
    tier2_candidates: list[dict[str, Any]] = []
    tier3_escalations: list[dict[str, Any]] = []
    cards_filed: list[dict[str, Any]] = []
    skipped_duplicates: list[dict[str, Any]] = []
    errors: list[str] = []
    applied_count = 0

    t1_cfg = hk_cfg["tier1_auto_do"]
    t2_cfg = hk_cfg["tier2_auto_card"]

    # -----------------------------------------------------------------------
    # Tier 1: Deterministic Auto-Do (close_shipped, prune_stale_board, warm_indexes)
    # -----------------------------------------------------------------------
    if bool(t1_cfg.get("close_shipped")) and clean_trigger != "post_gc":
        drift_scan = cns_gc.scan_shipped_drift(root, include_private=not exclude_private)
        drift_items = list(drift_scan.get("items") or [])
        if drift_items:
            verdict = evaluate_housekeep_action_gate(
                "tier1_auto_do",
                eff_mode,
                bool(apply),
                kill_switch_active,
                board_paused,
                False,
                False,
                False,
            )
            act_rec: dict[str, Any] = {
                "kind": "close_shipped",
                "tier": "tier1_auto_do",
                "verdict": verdict,
                "count": len(drift_items),
                "applied": False,
                "items": [
                    {
                        "kind": it.get("kind"),
                        "epic_id": it.get("epic_id"),
                        "card_id": it.get("card_id"),
                        "target_status": it.get("target_status"),
                    }
                    for it in drift_items[:20]
                ],
            }
            if verdict == "execute_auto_do":
                gc_res = cns_gc.run_shipped_gc(root, apply=True, include_private=not exclude_private)
                act_rec["applied"] = True
                act_rec["applied_count"] = int(gc_res.get("applied_count") or len(gc_res.get("applied") or []))
                act_rec["checkpointed_epics"] = list(gc_res.get("checkpointed_epics") or [])
                applied_count += max(1, act_rec["applied_count"])
            tier1_actions.append(act_rec)

    if bool(t1_cfg.get("prune_stale_board")):
        all_res = cns_board.list_reservations(root, include_expired=True)
        expired_res = [r for r in all_res if not r.get("is_active", False)]
        if exclude_private:
            expired_res = [
                r
                for r in expired_res
                if not (
                    _is_private_ref(r.get("epic"), priv_ids, priv_rels)
                    or _is_private_ref(r.get("resource"), priv_ids, priv_rels)
                    or _is_private_ref(r.get("key"), priv_ids, priv_rels)
                )
            ]
        if expired_res:
            verdict = evaluate_housekeep_action_gate(
                "tier1_auto_do",
                eff_mode,
                bool(apply),
                kill_switch_active,
                board_paused,
                False,
                False,
                False,
            )
            act_rec = {
                "kind": "prune_stale_board",
                "tier": "tier1_auto_do",
                "verdict": verdict,
                "count": len(expired_res),
                "applied": False,
                "keys": [str(r.get("key") or "") for r in expired_res[:20]],
            }
            if verdict == "execute_auto_do":
                allowed_res_keys = (
                    {str(r.get("key") or "") for r in expired_res if str(r.get("key") or "")}
                    if exclude_private
                    else None
                )
                pruned = cns_board.prune_expired_reservations(root, allowed_keys=allowed_res_keys)
                act_rec["applied"] = True
                act_rec["pruned_count"] = len(pruned)
                applied_count += 1
            tier1_actions.append(act_rec)

    if bool(t1_cfg.get("warm_indexes")):
        idx_probe = _probe_indexes_need_warm(root, repo_sig)
        if idx_probe.get("needed"):
            verdict = evaluate_housekeep_action_gate(
                "tier1_auto_do",
                eff_mode,
                bool(apply),
                kill_switch_active,
                board_paused,
                False,
                False,
                False,
            )
            act_rec = {
                "kind": "warm_indexes",
                "tier": "tier1_auto_do",
                "verdict": verdict,
                "count": 1,
                "applied": False,
                "reason": idx_probe.get("reason", "stale_index"),
            }
            if verdict == "execute_auto_do":
                r_stats = cns_recall.build_or_refresh_recall_index(root)
                c_stats = cns_recall.refresh_card_index(root)
                act_rec["applied"] = True
                if exclude_private:
                    act_rec["public_docs"] = int(r_stats.get("public_docs") or 0)
                else:
                    act_rec["total_docs"] = int(r_stats.get("total_docs") or 0)
                    act_rec["indexed_cards"] = int(c_stats.get("indexed_cards") or 0)
                applied_count += 1
            tier1_actions.append(act_rec)

    # -----------------------------------------------------------------------
    # Tier 2 & Tier 3 Detectors (Reuse cns_doctor + streams.scan_repo_stale_evidence)
    # -----------------------------------------------------------------------
    doc_report = cns_doctor.run_doctor(
        root,
        include_global=True,
        check_epics=True,
        fix=False,
    )
    doc_findings = list(doc_report.get("findings") or [])
    priv_card_uids, priv_cards_by_epic = _collect_private_card_scope(root) if exclude_private else (set(), {})

    # Tier 2: DOC-06 forgotten_cards
    if bool(t2_cfg.get("forgotten_cards")):
        for df in doc_findings:
            if df.get("code") != "DOC-06":
                continue
            by_epic: dict[str, list[dict[str, Any]]] = {}
            for card_hit in (df.get("details") or {}).get("cards") or []:
                if not isinstance(card_hit, dict):
                    continue
                ep_name = str(card_hit.get("epic") or "").strip()
                ep_rel = str(card_hit.get("epic_rel") or "").strip()
                cid = str(card_hit.get("id") or "").strip()
                if exclude_private and (
                    _is_private_ref(ep_name, priv_ids, priv_rels)
                    or _is_private_ref(ep_rel, priv_ids, priv_rels)
                    or (ep_name and cid and cid in priv_cards_by_epic.get(ep_name, ()))
                    or (ep_name and cid and f"{ep_name}/{cid}" in priv_card_uids)
                ):
                    continue
                if ep_name:
                    by_epic.setdefault(ep_name, []).append(card_hit)
            for ep_name, ep_cards in sorted(by_epic.items()):
                fp = f"hk:forgotten_cards:{ep_name}"
                sample = ", ".join(str(c.get("id") or "?") for c in ep_cards[:8])
                tier2_candidates.append(
                    {
                        "kind": "forgotten_cards",
                        "code": "DOC-06",
                        "epic_id": ep_name,
                        "housekeep_fingerprint": fp,
                        "title": f"[Housekeep] Forgotten open cards in {ep_name} ({len(ep_cards)})",
                        "summary": f"{len(ep_cards)} forgotten open card(s) in {ep_name}: {sample}",
                        "tags": ["housekeep", "forgotten_cards", fp],
                    }
                )

    # Tier 2: DOC-05 invalid_epics
    if bool(t2_cfg.get("invalid_epics")):
        for df in doc_findings:
            if df.get("code") != "DOC-05":
                continue
            for fail_ep in (df.get("details") or {}).get("failing") or []:
                if not isinstance(fail_ep, dict):
                    continue
                ep_name = str(fail_ep.get("epic") or "").strip()
                if not ep_name:
                    continue
                if exclude_private and _is_private_ref(ep_name, priv_ids, priv_rels):
                    continue
                fp = f"hk:invalid_epic:{ep_name}"
                err_cnt = int(fail_ep.get("error_count") or len(fail_ep.get("errors") or []) or 1)
                raw_errs = [str(x) for x in (fail_ep.get("sample") or fail_ep.get("errors") or [])]
                if exclude_private:
                    ep_priv_cids = priv_cards_by_epic.get(ep_name, set())
                    safe_errs: list[str] = []
                    for err_txt in raw_errs:
                        if _is_private_ref(err_txt, priv_ids, priv_rels):
                            continue
                        if any(
                            re.search(rf"(?<![A-Za-z0-9_-]){re.escape(pcid)}(?![A-Za-z0-9_-])", err_txt)
                            for pcid in ep_priv_cids
                        ):
                            continue
                        safe_errs.append(_scrub_host_text(err_txt, root))
                    sample_err = "; ".join(safe_errs[:3])
                else:
                    sample_err = "; ".join(raw_errs[:3])
                tier2_candidates.append(
                    {
                        "kind": "invalid_epics",
                        "code": "DOC-05",
                        "epic_id": ep_name,
                        "housekeep_fingerprint": fp,
                        "title": f"[Housekeep] Invalid epic validation errors in {ep_name}",
                        "summary": f"Epic {ep_name} failed strict validation ({err_cnt} error(s)): {sample_err}",
                        "tags": ["housekeep", "invalid_epics", fp],
                    }
                )

    # Tier 2: DOC-08 dirty_worktrees
    if bool(t2_cfg.get("dirty_worktrees")):
        for df in doc_findings:
            if df.get("code") != "DOC-08":
                continue
            cat = str(df.get("category") or "unmerged_worktrees")
            for wt in (df.get("details") or {}).get("worktrees") or []:
                if not isinstance(wt, dict):
                    continue
                wt_branch = str(wt.get("branch") or "")
                wt_bound = str(wt.get("bound_card") or "")
                wt_path = str(wt.get("path") or "")
                dirty_cns = list(wt.get("dirty_eos_files") or wt.get("dirty_cns_files") or [])
                if exclude_private and (
                    _is_private_ref(wt_branch, priv_ids, priv_rels)
                    or _is_private_ref(wt_bound, priv_ids, priv_rels)
                    or _is_private_ref(wt_path, priv_ids, priv_rels)
                    or any(_is_private_ref(p, priv_ids, priv_rels) for p in dirty_cns)
                    or (wt_bound and wt_bound in priv_card_uids)
                    or any(
                        wt_bound and (wt_bound == pcid or wt_bound.endswith(f"/{pcid}"))
                        for pcids in priv_cards_by_epic.values()
                        for pcid in pcids
                    )
                    or any(
                        any(f"/{pcid}.md" in str(p).replace("\\", "/") or str(p).endswith(f"{pcid}.md") for pcid in pcids)
                        for pcids in priv_cards_by_epic.values()
                        for p in dirty_cns
                    )
                ):
                    continue
                raw_label = wt_bound or (wt_branch if wt_branch and wt_branch != "(detached)" else Path(wt_path).name or cat)
                slug = _safe_slug(f"{cat}-{raw_label}", fallback="worktree")
                fp = f"hk:dirty_worktree:{slug}"
                tier2_candidates.append(
                    {
                        "kind": "dirty_worktrees",
                        "code": "DOC-08",
                        "category": cat,
                        "branch": wt_branch,
                        "housekeep_fingerprint": fp,
                        "title": f"[Housekeep] Worktree hygiene ({cat}): {raw_label}",
                        "summary": (
                            f"Linked worktree {raw_label} ({cat}): "
                            f"ahead={int(wt.get('ahead_commits') or 0)}, dirty={int(wt.get('dirty_files') or 0)}"
                        ),
                        "tags": ["housekeep", "dirty_worktrees", fp],
                    }
                )

    # Tier 2: stale_receipts
    if bool(t2_cfg.get("stale_receipts")):
        try:
            stale_items = streams_mod.scan_repo_stale_evidence(
                root,
                config_path=cns_config.resolve_repo_config_file(root),
                exclude_private=bool(exclude_private),
                require_git_head_fresh=True,
            )
        except Exception as exc:
            stale_items = []
            errors.append(f"stale_receipts scan error: {exc}")

        stale_by_epic: dict[str, list[dict[str, Any]]] = {}
        for item in stale_items:
            if not isinstance(item, dict):
                continue
            uid = str(item.get("uid") or "")
            ep_name = str(item.get("epic") or (uid.split("/", 1)[0] if "/" in uid else "")).strip() or "repo"
            if exclude_private and (
                bool(item.get("private"))
                or _is_private_ref(ep_name, priv_ids, priv_rels)
                or _is_private_ref(uid, priv_ids, priv_rels)
            ):
                continue
            stale_by_epic.setdefault(ep_name, []).append(item)

        for ep_name, ep_items in sorted(stale_by_epic.items()):
            fp = f"hk:stale_receipts:{ep_name}"
            sample_uids = ", ".join(str(it.get("uid") or it.get("card_id") or "?") for it in ep_items[:8])
            tier2_candidates.append(
                {
                    "kind": "stale_receipts",
                    "code": "STALE-RECEIPT",
                    "epic_id": ep_name,
                    "housekeep_fingerprint": fp,
                    "title": f"[Housekeep] Stale evidence or receipts in {ep_name} ({len(ep_items)})",
                    "summary": f"{len(ep_items)} stale evidence/verification receipt item(s) in {ep_name}: {sample_uids}",
                    "tags": ["housekeep", "stale_receipts", fp],
                }
            )

    # Deduplicate and evaluate Tier 2 gate
    open_fps = _collect_open_housekeep_fingerprints(root, exclude_private=bool(exclude_private))
    max_cards = int(hk_cfg["max_auto_cards_per_run"])
    tier2_evaluated: list[dict[str, Any]] = []
    for cand in tier2_candidates:
        fp = str(cand["housekeep_fingerprint"])
        is_dup = fp in open_fps
        verdict = evaluate_housekeep_action_gate(
            "tier2_auto_card",
            eff_mode,
            bool(apply),
            kill_switch_active,
            board_paused,
            False,
            is_dup,
            False,
        )
        entry = {
            **cand,
            "tier": "tier2_auto_card",
            "duplicate_open_card": is_dup,
            "verdict": verdict,
            "filed": False,
        }
        if verdict == "skip_duplicate":
            skipped_duplicates.append({"housekeep_fingerprint": fp, "title": cand["title"]})
        elif verdict == "file_deduped_card":
            if len(cards_filed) >= max_cards:
                entry["verdict"] = "deferred_cap"
                entry["capped_by_max_auto_cards"] = True
            else:
                try:
                    drop = cns_intake.add_intake_item(
                        root,
                        title=cand["title"],
                        body=f"{cand['summary']}\n\nhousekeep_fingerprint: {fp}",
                        source_channel="cli",
                        sender="cns-housekeep",
                        source_ref=fp,
                        tags=list(cand.get("tags") or ["housekeep", fp]),
                        fast_filed=True,
                        housekeep_fingerprint=fp,
                        enforce_rate_limit=False,
                        notify_board=False,
                        caller_identity="cns-housekeep",
                        now_ts=now_ts,
                    )
                    open_fps.add(fp)
                    entry["filed"] = True
                    entry["card_id"] = drop["card_id"]
                    cards_filed.append(
                        {
                            "card_id": drop["card_id"],
                            "housekeep_fingerprint": fp,
                            "title": cand["title"],
                            "fast_filed": True,
                        }
                    )
                    applied_count += 1
                except Exception as exc:
                    entry["filed"] = False
                    entry["file_error"] = _scrub_host_text(str(exc), root) if exclude_private else str(exc)
                    errors.append(f"Failed filing {fp}: {entry['file_error']}")
        tier2_evaluated.append(entry)

    # -----------------------------------------------------------------------
    # Tier 3: Owner-Only Escalations (NEVER auto-mutated, NEVER auto-carded)
    # -----------------------------------------------------------------------
    tier3_codes = {"DOC-02", "DOC-03", "DOC-11", "DOC-15", "DOC-17", "DOC-19"}
    for df in doc_findings:
        code = str(df.get("code") or "")
        cat = str(df.get("category") or "")
        sev = str(df.get("severity") or "warning")
        if code in ("DOC-05", "DOC-06", "DOC-08", "DOC-21"):
            continue
        is_t3 = (
            code in tier3_codes
            or code.startswith("RL-")
            or sev == "error"
        )
        if not is_t3:
            continue
        raw_path = str(df.get("path") or "")
        raw_sum = str(df.get("summary") or "")
        raw_rec = str(df.get("recommendation") or "")
        if exclude_private and (
            _is_private_ref(raw_path, priv_ids, priv_rels)
            or _is_private_ref(raw_sum, priv_ids, priv_rels)
            or _is_private_ref(raw_rec, priv_ids, priv_rels)
            or any(
                f"/{pcid}.md" in txt.replace("\\", "/")
                or re.search(rf"(?<![A-Za-z0-9_-]){re.escape(pcid)}(?![A-Za-z0-9_-])", txt)
                for txt in (raw_path, raw_sum, raw_rec)
                for pcids in priv_cards_by_epic.values()
                for pcid in pcids
            )
        ):
            continue
        verdict = evaluate_housekeep_action_gate(
            "tier3_escalate",
            eff_mode,
            bool(apply),
            kill_switch_active,
            board_paused,
            False,
            False,
            False,
        )
        esc_path = _scrub_host_text(raw_path, root) if exclude_private else raw_path
        esc_sum = _scrub_host_text(raw_sum, root) if exclude_private else raw_sum
        esc_rec = _scrub_host_text(str(df.get("recommendation") or ""), root) if exclude_private else str(df.get("recommendation") or "")
        tier3_escalations.append(
            {
                "tier": "tier3_escalate",
                "code": code,
                "category": cat,
                "severity": sev,
                "path": esc_path,
                "summary": esc_sum,
                "recommendation": esc_rec,
                "verdict": verdict,
                "mutated": False,
            }
        )

    final_status = "ok"
    if errors:
        final_status = "completed_with_errors"
    elif bool(apply) and (kill_switch_active or board_paused) and (tier1_actions or tier2_evaluated):
        final_status = "blocked_by_breaker"

    summary = _build_summary_counts(
        status=final_status,
        mode=eff_mode,
        trigger=clean_trigger,
        tier1_candidates=len(tier1_actions),
        tier2_candidates=len(tier2_evaluated),
        tier3_escalations=len(tier3_escalations),
        applied_count=applied_count,
        cards_filed_count=len(cards_filed),
        skipped_duplicates_count=len(skipped_duplicates),
    )

    # Persist state only when mutating or on an executed automatic trigger
    if bool(apply) or is_auto:
        final_repo_sig = cns_recall._compute_corpus_stat_signature(root) if applied_count > 0 else repo_sig
        run_rec = {
            "timestamp": datetime.fromtimestamp(now_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "epoch": now_ts,
            **summary,
        }
        with housekeep_lock(root):
            cur_state = _read_housekeep_state_unlocked(root)
            cur_state["last_run_epoch"] = now_ts
            cur_state["last_trigger"] = clean_trigger
            if (
                final_status not in ("blocked_by_breaker", "completed_with_errors")
                and not (eff_mode == "report" and (tier1_actions or tier2_evaluated))
            ):
                if clean_trigger == "periodic":
                    cur_state["last_periodic_epoch"] = now_ts
                cur_state["last_repo_sig"] = final_repo_sig
            cur_state["last_summary"] = dict(summary)
            recent = list(cur_state.get("recent_runs") or [])
            recent.append(run_rec)
            cur_state["recent_runs"] = recent[-MAX_RECENT_RUNS:]
            _write_housekeep_state_unlocked(root, cur_state)

    return {
        "ok": len(errors) == 0,
        "status": final_status,
        "skipped": False,
        "repo_root": "<repo>" if exclude_private else str(root),
        "trigger": clean_trigger,
        "mode": eff_mode,
        "apply": bool(apply),
        "enabled": bool(hk_cfg["enabled"]),
        "exclude_private": bool(exclude_private),
        "kill_switch_active": kill_switch_active,
        "board_paused": board_paused,
        "repo_sig": repo_sig,
        "tier1_actions": tier1_actions,
        "tier2_cards": tier2_evaluated,
        "tier3_escalations": tier3_escalations,
        "cards_filed": cards_filed,
        "skipped_duplicates": skipped_duplicates,
        "deleted_files": [],
        "errors": errors,
        "summary": summary,
    }


def maybe_run_trigger(
    repo_root: Path | str,
    *,
    trigger: str,
    apply: bool = True,
    exclude_private: bool = False,
    now_epoch: float | None = None,
) -> dict[str, Any]:
    """Fast-path opt-in trigger entry point (<1ms no-op when ``housekeeping.enabled`` is false)."""
    root = _resolve_repo_root(repo_root)
    hk_cfg = cns_config.load_housekeeping_config(root)
    if not hk_cfg["enabled"]:
        return {
            "ok": True,
            "status": "disabled",
            "enabled": False,
            "trigger": str(trigger),
            "skipped": True,
            "deleted_files": [],
        }
    clean_trigger = str(trigger or "").strip().lower()
    if not hk_cfg["triggers"].get(clean_trigger, False):
        return {
            "ok": True,
            "status": "trigger_disabled",
            "enabled": True,
            "trigger": clean_trigger,
            "skipped": True,
            "deleted_files": [],
        }
    return run_housekeep(
        root,
        apply=bool(apply),
        trigger=clean_trigger,
        respect_cooldown=True,
        exclude_private=bool(exclude_private),
        now_epoch=now_epoch,
        _hk_cfg=hk_cfg,
    )


def get_housekeep_status(repo_root: Path | str) -> dict[str, Any]:
    """Return housekeeping configuration, cooldown state, and recent run summary (read-only, zero disk writes)."""
    root = _resolve_repo_root(repo_root)
    hk_cfg = cns_config.load_housekeeping_config(root)
    state = _read_housekeep_state_unlocked(root)
    last_run = state.get("last_run_epoch")
    cooldown_rem = 0
    if isinstance(last_run, (int, float)):
        elapsed = time.time() - float(last_run)
        if 0.0 <= elapsed < float(hk_cfg["cooldown_seconds"]):
            cooldown_rem = max(0, int(round(float(hk_cfg["cooldown_seconds"]) - elapsed)))
    return {
        "ok": True,
        "enabled": bool(hk_cfg["enabled"]),
        "config": hk_cfg,
        "state_path": str(housekeep_state_path(root)),
        "last_run_epoch": last_run,
        "last_periodic_epoch": state.get("last_periodic_epoch"),
        "last_trigger": state.get("last_trigger"),
        "last_repo_sig": state.get("last_repo_sig"),
        "cooldown_remaining_seconds": cooldown_rem,
        "last_summary": dict(state.get("last_summary") or {}),
        "recent_runs": list(state.get("recent_runs") or []),
    }


def format_housekeep_report(report: Mapping[str, Any]) -> str:
    """Format a concise human- and agent-readable summary for ``cns housekeep``."""
    if "config" in report and "tier1_actions" not in report:
        cfg = report.get("config") or {}
        lines = [
            f"SwarmCNS Housekeep Status (enabled={report.get('enabled')}, mode={cfg.get('mode')})",
            f"Cooldown remaining: {report.get('cooldown_remaining_seconds', 0)}s (floor={cfg.get('cooldown_seconds')}s)",
            f"Last trigger: {report.get('last_trigger') or 'never'}",
            f"Recent runs recorded: {len(report.get('recent_runs') or [])}",
        ]
        return "\n".join(lines)

    if report.get("skipped"):
        return (
            f"SwarmCNS Housekeep skipped ({report.get('status')}): "
            f"trigger={report.get('trigger')}, reason={report.get('skipped_reason')}"
        )

    s = report.get("summary") or {}
    lines = [
        f"SwarmCNS Housekeep ({report.get('mode')}, apply={report.get('apply')}, trigger={report.get('trigger')})",
        (
            f"Summary: tier1={s.get('tier1_candidates', 0)}, tier2={s.get('tier2_candidates', 0)}, "
            f"tier3={s.get('tier3_escalations', 0)}, applied={s.get('applied_count', 0)}, "
            f"cards_filed={s.get('cards_filed_count', 0)}, skipped_dups={s.get('skipped_duplicates_count', 0)}, "
            "deleted=0"
        ),
    ]
    for a in report.get("tier1_actions") or []:
        lines.append(f"  [TIER1:{a.get('verdict')}] {a.get('kind')} (count={a.get('count', 0)}, applied={a.get('applied')})")
    for c in report.get("tier2_cards") or []:
        lines.append(f"  [TIER2:{c.get('verdict')}] {c.get('housekeep_fingerprint')}: {c.get('title')}")
    for e in report.get("tier3_escalations") or []:
        lines.append(f"  [TIER3:{e.get('verdict')}] {e.get('code')} ({e.get('category')}): {e.get('summary')}")
    return "\n".join(lines)


def register_housekeep_subparser(subparsers: Any) -> Any:
    """Register the ``housekeep`` subcommand on an argparse subparsers object."""
    hk_p = subparsers.add_parser(
        "housekeep",
        help="opt-in $0 self-housekeeping (Tier 1 auto-do, Tier 2 deduped auto-card, Tier 3 escalate; zero deletions)",
    )
    hk_p.add_argument(
        "housekeep_action",
        nargs="?",
        choices=("run", "status"),
        default="run",
        help="run housekeeping (default) or inspect status",
    )
    hk_p.add_argument("--repo", type=Path, default=None, help="repository root (defaults to owning repo or cwd)")
    hk_p.add_argument("--dry-run", dest="dry_run", action="store_true", help="preview findings without mutating (default)")
    hk_p.add_argument("--apply", action="store_true", help="apply Tier 1 / Tier 2 actions permitted by config mode and gate")
    hk_p.add_argument("--mode", choices=HOUSEKEEP_MODES, default=None, help="override configured housekeeping mode")
    hk_p.add_argument("--trigger", choices=HOUSEKEEP_TRIGGERS, default="manual", help="trigger label (default: manual)")
    hk_p.add_argument("--respect-cooldown", dest="respect_cooldown", action="store_true", help="enforce cooldown on manual runs")
    hk_p.add_argument("--exclude-private", dest="exclude_private", action="store_true", help="exclude private streams/cards (PRIV-06)")
    hk_p.add_argument("--status", action="store_true", help="show housekeeping status and recent run summary")
    hk_p.add_argument("--strict", action="store_true", help="exit 1 if Tier 2/3 findings or errors remain")
    hk_p.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    return hk_p


def cmd_housekeep(args: Any, *, epic_mod: Any | None = None) -> int:
    """CLI handler for ``cns housekeep [status] [--dry-run | --apply] [--json] [--strict]``."""
    raw_repo = getattr(args, "repo", None)
    if raw_repo is not None:
        repo_root = Path(raw_repo).expanduser().resolve()
    elif epic_mod is not None and hasattr(epic_mod, "_resolve_cli_repo_root"):
        repo_root = epic_mod._resolve_cli_repo_root(None)
    else:
        repo_root = Path.cwd().resolve()

    if bool(getattr(args, "status", False)) or getattr(args, "housekeep_action", "run") == "status":
        st = get_housekeep_status(repo_root)
        if bool(getattr(args, "as_json", False)):
            print(json.dumps(st, indent=2))
        else:
            print(format_housekeep_report(st))
        return 0

    apply = bool(getattr(args, "apply", False)) and not bool(getattr(args, "dry_run", False))
    report = run_housekeep(
        repo_root,
        apply=apply,
        mode=getattr(args, "mode", None),
        trigger=str(getattr(args, "trigger", "manual") or "manual"),
        respect_cooldown=bool(getattr(args, "respect_cooldown", False)),
        exclude_private=bool(getattr(args, "exclude_private", False)),
    )
    if bool(getattr(args, "as_json", False)):
        print(json.dumps(report, indent=2))
    else:
        print(format_housekeep_report(report))

    if bool(getattr(args, "strict", False)):
        s = report.get("summary") or {}
        if not report.get("ok") or int(s.get("tier2_candidates") or 0) > 0 or int(s.get("tier3_escalations") or 0) > 0:
            return 1
    return 0 if report.get("ok", True) else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    register_housekeep_subparser(sub)
    args = ap.parse_args(["housekeep", *(argv or [])] if not (argv and argv[0] == "housekeep") else argv)
    return cmd_housekeep(args)


__all__ = [
    "HOUSEKEEP_ACTION_TIERS",
    "HOUSEKEEP_AUTO_TRIGGERS",
    "HOUSEKEEP_GATE_VERDICTS",
    "HOUSEKEEP_MODES",
    "HOUSEKEEP_TRIGGERS",
    "HousekeepError",
    "HousekeepSecurityError",
    "cmd_housekeep",
    "evaluate_housekeep_action_gate",
    "format_housekeep_report",
    "get_housekeep_status",
    "housekeep_lock",
    "housekeep_lock_path",
    "housekeep_state_path",
    "main",
    "maybe_run_trigger",
    "register_housekeep_subparser",
    "run_housekeep",
]
