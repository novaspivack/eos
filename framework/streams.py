"""Multi-stream EOS discovery, snapshot aggregation, DAG layering, and knowledge graph builder.

Reads Git-native EOS epics, cards, specs, decisions, notes, Markdown tables
(watchlists/catalogs), CRM/Ideas/Advisory streams, and optional ``knowledge.py``
inventories into a single deterministic JSON-serializable snapshot for the EOS
Dashboard & Site generator.

Stdlib + PyYAML only; never mutates repository files.
"""

from __future__ import annotations

import collections
import contextlib
import copy
import hashlib
import json
import math
import os
import re
import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterator
from zoneinfo import ZoneInfo

import yaml


def _compute_knowledge_coverage(root: Path, *, exclude_private: bool = False) -> dict[str, Any]:
    try:
        import knowledge as _kg_mod
    except ImportError:
        from . import knowledge as _kg_mod
    return _kg_mod.compute_provenance_coverage(root, exclude_private=exclude_private, limit=20)


def _module_hooks_by_name_or_empty(repo_root: Path | None = None) -> list[tuple[str, Any]]:
    """``[(name, hooks_mod), ...]`` of enabled optional modules; [] when none is enabled or unreadable."""
    try:
        import cns_config as _cfg
        return _cfg.module_hooks_by_name(repo_root=repo_root)
    except Exception:  # noqa: BLE001 — the dashboard must still build; `validate` reports module problems
        return []


def _module_hooks_or_empty(repo_root: Path | None = None) -> list[Any]:
    """Hooks of optional modules enabled in the repo config; [] when none is enabled or the config is unreadable."""
    return [mod for _name, mod in _module_hooks_by_name_or_empty(repo_root=repo_root)]


def card_id_ref_re(
    repo_root: Path | None = None,
    *,
    include_local: bool = False,
    epic_root: Path | None = None,
) -> re.Pattern[str]:
    """Return CARD_ID_REF_RE dynamically unioned with enabled modules' EXTRA_STAGES and custom prefixes."""
    try:
        return cns_config.card_id_ref_re(
            repo_root=repo_root,
            include_modules=True,
            include_local=include_local,
            epic_root=epic_root,
        )
    except Exception:
        return CARD_ID_REF_RE

import cns_config
from cns_version import CNS_VERSION

try:
    import audit_state as _audit_state
except Exception:  # pragma: no cover - optional sibling module
    _audit_state = None

try:
    import cns_device as _eos_device
except Exception:  # pragma: no cover - optional sibling module
    _eos_device = None

try:
    import cns_sentinel as _eos_sentinel
except Exception:  # pragma: no cover - optional sibling module
    _eos_sentinel = None

try:
    import cns_orchestrator as _eos_orchestrator
except Exception:  # pragma: no cover - optional sibling module
    _eos_orchestrator = None

try:
    import cns_community as _eos_community
except Exception:  # pragma: no cover - optional sibling module
    _eos_community = None

try:
    import cns_mandates as _eos_mandates
except Exception:  # pragma: no cover - optional sibling module
    _eos_mandates = None

_STANDING_STREAM_KINDS: frozenset[str] = frozenset({
    "triage_inbox",
    "markdown_table",
    "markdown_dir",
    "knowledge_index",
})
_STANDING_STREAM_CATEGORIES: frozenset[str] = frozenset({
    "inbox",
    "ideas",
    "crm",
    "watchlist",
    "notes",
    "advisory",
    "marketing",
    "knowledge",
    "support",
    "community",
})


def classify_stream_kind(raw_stream: dict[str, Any]) -> str:
    """Classify a stream entry as ``delivery_epic`` vs ``standing_stream`` for Dashboard filtering."""
    explicit = str(raw_stream.get("stream_kind") or "").strip().lower()
    if explicit in ("delivery_epic", "standing_stream"):
        return explicit
    kind = str(raw_stream.get("kind") or "epics_dir").strip().lower()
    sid = str(raw_stream.get("id") or "").strip().lower()
    cat = str(raw_stream.get("category") or "").strip().lower()
    if kind in _STANDING_STREAM_KINDS:
        return "standing_stream"
    if cat in _STANDING_STREAM_CATEGORIES or sid in _STANDING_STREAM_CATEGORIES or sid == "bugs":
        return "standing_stream"
    return "delivery_epic"


def is_card_stall_exempt(
    card_or_record: Any,
    *,
    blocking_decisions: list[Any] | tuple[Any, ...] = (),
) -> tuple[bool, list[str]]:
    """Return ``(exempt, reasons)`` for cards on hold, awaiting:* human input, or DEC-* blocked."""
    reasons: list[str] = []
    if isinstance(card_or_record, dict):
        is_held = bool(card_or_record.get("hold"))
        awaiting_val = str(card_or_record.get("awaiting") or "").strip()
        aw_dec = str(card_or_record.get("awaiting_decision") or "").strip()
        dep_decs = card_or_record.get("depends_on_decision") or []
        dec_blocked = bool(blocking_decisions) or bool(card_or_record.get("decision_blocked")) or bool(aw_dec) or bool(dep_decs)
    else:
        meta = getattr(card_or_record, "meta", {}) or {}
        is_held = bool(meta.get("hold"))
        opt_fn = getattr(card_or_record, "opt", None)
        awaiting_val = str((opt_fn("awaiting") if callable(opt_fn) else meta.get("awaiting")) or "").strip()
        aw_dec = str((opt_fn("awaiting_decision") if callable(opt_fn) else meta.get("awaiting_decision")) or "").strip()
        dec_blocked = bool(blocking_decisions) or bool(aw_dec)

    if is_held:
        reasons.append("hold")
    if awaiting_val:
        reasons.append(f"awaiting:{awaiting_val}")
    if dec_blocked:
        reasons.append("decision_blocked")
    return (bool(reasons), reasons)


def classify_card_stalled(
    card_or_record: Any,
    *,
    raw_stalled: bool = False,
    blocking_decisions: list[Any] | tuple[Any, ...] = (),
) -> tuple[bool, list[str]]:
    """Classify card stalled state while exempting hold, awaiting:*, and DEC-*-blocked cards."""
    exempt, reasons = is_card_stall_exempt(card_or_record, blocking_decisions=blocking_decisions)
    if exempt:
        return (False, reasons)
    return (bool(raw_stalled), [])

SKIP_DIRS = frozenset({
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".lake",
    ".cns-site",
    ".cns-local",
    ".cns-board",
    ".cns-chat",
    ".eos-site",
    ".eos-local",
    ".eos-board",
    ".eos-chat",
    ".private-provenance",
    "_build",
    "build",
    "dist",
    "backups",
    "screenshots",
    "logs",
})

BUILTIN_STREAM_IDS: frozenset[str] = cns_config.BUILTIN_STREAM_IDS | frozenset({"inbox"})
EPIC_BACKED_REASSIGN_STREAM_KINDS: frozenset[str] = frozenset({
    "epics_dir",
    "epics_list",
    "epic_stream",
    "cns_epics",
})

STREAM_PALETTE: dict[str, str] = {
    "inbox": "#0284c7",
    "epics": "#2563eb",
    "ideas": "#9333ea",
    "crm": "#0d9488",
    "watchlist": "#d97706",
    "notes": "#4f46e5",
    "advisory": "#0891b2",
    "marketing": "#db2777",
    "knowledge": "#059669",
    "other": "#64748b",
}

CARD_ID_REF_RE = re.compile(
    r"\b(?:(EPIC_\d+_[A-Z0-9]{3})/)?((?:S[1-9][0-9]*|X|Z|D|COND|BUG|PAP|CRM|IDE|WCH|NOT|INB)-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)\b"
)
DECISION_REF_RE = re.compile(r"\bD-\d{8}-\d{2,}\b")
URL_RE = re.compile(r"https?://[^\s)\]>\"'`]+")
TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)*\|?\s*$")
MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
MAX_EMBEDDED_MD_BYTES = 180_000
ET_ZONE = ZoneInfo("America/New_York")

_STREAM_CACHE_LOCK = threading.Lock()
_TEXT_CACHE: dict[tuple[str, int], tuple[tuple[int, int, int], str, bool]] = {}
_SPEC_CACHE: dict[str, tuple[tuple[int, int, int], dict[str, Any]]] = {}
_CARD_CACHE: dict[str, tuple[tuple[int, int, int], Any, list[dict[str, Any]], list[dict[str, str]], str]] = {}
_DECISIONS_CACHE: dict[str, tuple[tuple[int, int, int], list[Any], list[str]]] = {}
_EPIC_INGEST_CACHE: dict[tuple[Any, ...], tuple[Any, ...]] = {}
_MAX_STREAM_CACHE = 4096

_SNAPSHOT_TLS = threading.local()
_SNAPSHOT_PATCH_LOCK = threading.RLock()
_SNAPSHOT_PATCH_DEPTH = 0
_SNAPSHOT_PATCH_ORIGS: dict[tuple[Any, str], Any] = {}


def _repo_config_stat_sig(
    path: Path | None = None,
    repo_root: Path | None = None,
) -> Any:
    if path is not None:
        p = Path(path)
        return (
            "path",
            _stat_sig(p),
            _stat_sig(p.parent / "cns_local_streams.yaml"),
            _stat_sig(p.parent / "eos_local_streams.yaml"),
            _stat_sig(p.parent.parent / ".cns-local" / "cns_local_streams.yaml"),
            _stat_sig(p.parent.parent / ".eos-local" / "cns_local_streams.yaml"),
        )
    if repo_root is not None:
        rr = Path(repo_root)
        return (
            "root",
            _stat_sig(rr / "cns" / "cns_repo_config.yaml"),
            _stat_sig(rr / "eos" / "cns_repo_config.yaml"),
            _stat_sig(rr / "eos" / "eos_repo_config.yaml"),
            _stat_sig(rr / "framework" / "cns_repo_config.yaml"),
            _stat_sig(rr / "cns" / "cns_local_streams.yaml"),
            _stat_sig(rr / "eos" / "cns_local_streams.yaml"),
            _stat_sig(rr / ".cns-local" / "cns_local_streams.yaml"),
            _stat_sig(rr / ".eos-local" / "cns_local_streams.yaml"),
        )
    return ("none", None)


@contextlib.contextmanager
def _snapshot_scoped_caches(
    epic_mod: Any,
) -> Iterator[None]:
    """Memoize repeated read-only config/module/root/mandate lookups within one snapshot pass.

    Thread-safe via ``threading.local()``: concurrent threads keep isolated
    caches, disk-backed lookups validate ``_stat_sig`` on every hit, and zero
    cross-call state survives after exiting the context manager.
    """
    global _SNAPSHOT_PATCH_DEPTH
    prev_cache = getattr(_SNAPSHOT_TLS, "cache", None)
    local_cache: dict[Any, Any] = {} if prev_cache is None else prev_cache
    _SNAPSHOT_TLS.cache = local_cache

    with _SNAPSHOT_PATCH_LOCK:
        if _SNAPSHOT_PATCH_DEPTH == 0:
            orig_load_repo_config = cns_config.load_repo_config
            orig_enabled_modules = cns_config.enabled_modules
            orig_module_hooks_by_name = cns_config.module_hooks_by_name
            orig_all_stages = cns_config.all_stages
            orig_all_ledger_stages = cns_config.all_ledger_stages
            _SNAPSHOT_PATCH_ORIGS[(cns_config, "load_repo_config")] = orig_load_repo_config
            _SNAPSHOT_PATCH_ORIGS[(cns_config, "enabled_modules")] = orig_enabled_modules
            _SNAPSHOT_PATCH_ORIGS[(cns_config, "module_hooks_by_name")] = orig_module_hooks_by_name
            _SNAPSHOT_PATCH_ORIGS[(cns_config, "all_stages")] = orig_all_stages
            _SNAPSHOT_PATCH_ORIGS[(cns_config, "all_ledger_stages")] = orig_all_ledger_stages

            def _cached_load_repo_config(
                path: Path | None = None,
                *,
                repo_root: Path | None = None,
            ) -> dict[str, Any]:
                c = getattr(_SNAPSHOT_TLS, "cache", None)
                if c is None:
                    return orig_load_repo_config(path, repo_root=repo_root)
                sig = _repo_config_stat_sig(path, repo_root)
                key = ("load_repo_config", str(path) if path is not None else "", str(repo_root) if repo_root is not None else "")
                hit = c.get(key)
                if hit is not None and hit[0] == sig:
                    return dict(hit[1])
                res = orig_load_repo_config(path, repo_root=repo_root)
                c[key] = (sig, res)
                return dict(res) if isinstance(res, dict) else res

            def _cached_enabled_modules(
                *,
                repo_root: Path | None = None,
                config: dict[str, Any] | None = None,
            ) -> list[str]:
                c = getattr(_SNAPSHOT_TLS, "cache", None)
                if c is None or config is not None:
                    return orig_enabled_modules(repo_root=repo_root, config=config)
                sig = _repo_config_stat_sig(None, repo_root)
                key = ("enabled_modules", str(repo_root) if repo_root is not None else "")
                hit = c.get(key)
                if hit is not None and hit[0] == sig:
                    return list(hit[1])
                res = orig_enabled_modules(repo_root=repo_root, config=config)
                c[key] = (sig, tuple(res))
                return list(res)

            def _cached_module_hooks_by_name(
                *,
                repo_root: Path | None = None,
                config: dict[str, Any] | None = None,
            ) -> list[tuple[str, Any]]:
                c = getattr(_SNAPSHOT_TLS, "cache", None)
                if c is None or config is not None:
                    return orig_module_hooks_by_name(repo_root=repo_root, config=config)
                sig = _repo_config_stat_sig(None, repo_root)
                key = ("module_hooks_by_name", str(repo_root) if repo_root is not None else "")
                hit = c.get(key)
                if hit is not None and hit[0] == sig:
                    return list(hit[1])
                res = orig_module_hooks_by_name(repo_root=repo_root, config=config)
                c[key] = (sig, tuple(res))
                return list(res)

            def _cached_all_stages(
                *,
                repo_root: Path | None = None,
                config: dict[str, Any] | None = None,
                include_local: bool = False,
                epic_root: Path | None = None,
            ) -> tuple[str, ...]:
                c = getattr(_SNAPSHOT_TLS, "cache", None)
                if c is None or config is not None or epic_root is not None:
                    return orig_all_stages(
                        repo_root=repo_root,
                        config=config,
                        include_local=include_local,
                        epic_root=epic_root,
                    )
                sig = _repo_config_stat_sig(None, repo_root)
                key = ("all_stages", str(repo_root) if repo_root is not None else "", bool(include_local))
                hit = c.get(key)
                if hit is not None and hit[0] == sig:
                    return hit[1]
                res = orig_all_stages(
                    repo_root=repo_root,
                    config=config,
                    include_local=include_local,
                    epic_root=epic_root,
                )
                c[key] = (sig, res)
                return res

            def _cached_all_ledger_stages(
                *,
                repo_root: Path | None = None,
                config: dict[str, Any] | None = None,
            ) -> frozenset[str]:
                c = getattr(_SNAPSHOT_TLS, "cache", None)
                if c is None or config is not None:
                    return orig_all_ledger_stages(repo_root=repo_root, config=config)
                sig = _repo_config_stat_sig(None, repo_root)
                key = ("all_ledger_stages", str(repo_root) if repo_root is not None else "")
                hit = c.get(key)
                if hit is not None and hit[0] == sig:
                    return hit[1]
                res = orig_all_ledger_stages(repo_root=repo_root, config=config)
                c[key] = (sig, res)
                return res

            cns_config.load_repo_config = _cached_load_repo_config  # type: ignore[assignment]
            cns_config.enabled_modules = _cached_enabled_modules  # type: ignore[assignment]
            cns_config.module_hooks_by_name = _cached_module_hooks_by_name  # type: ignore[assignment]
            cns_config.all_stages = _cached_all_stages  # type: ignore[assignment]
            cns_config.all_ledger_stages = _cached_all_ledger_stages  # type: ignore[assignment]

            if getattr(getattr(epic_mod, "find_repo_root", None), "__module__", "") == "epic":
                orig_find_repo_root = epic_mod.find_repo_root
                _SNAPSHOT_PATCH_ORIGS[(epic_mod, "find_repo_root")] = orig_find_repo_root

                def _cached_find_repo_root(start: Path) -> Path | None:
                    c = getattr(_SNAPSHOT_TLS, "cache", None)
                    if c is None:
                        return orig_find_repo_root(start)
                    lookup = start.parent if (isinstance(start, Path) and start.suffix == ".md") else start
                    key = ("find_repo_root", str(lookup))
                    if key in c:
                        return c[key]
                    res = orig_find_repo_root(start)
                    c[key] = res
                    return res

                epic_mod.find_repo_root = _cached_find_repo_root

            if _eos_mandates is not None:
                if getattr(getattr(_eos_mandates, "_resolve_primary_root", None), "__module__", "") == "cns_mandates":
                    orig_resolve_primary_root = _eos_mandates._resolve_primary_root
                    _SNAPSHOT_PATCH_ORIGS[(_eos_mandates, "_resolve_primary_root")] = orig_resolve_primary_root

                    def _cached_resolve_primary_root(repo_root: Path | str) -> Path:
                        c = getattr(_SNAPSHOT_TLS, "cache", None)
                        if c is None:
                            return orig_resolve_primary_root(repo_root)
                        key = ("resolve_primary_root", str(repo_root))
                        if key in c:
                            return c[key]
                        res = orig_resolve_primary_root(repo_root)
                        c[key] = res
                        return res

                    _eos_mandates._resolve_primary_root = _cached_resolve_primary_root  # type: ignore[assignment]

                if getattr(getattr(_eos_mandates, "_load_private_json_doc", None), "__module__", "") == "cns_mandates":
                    orig_load_priv_json = _eos_mandates._load_private_json_doc
                    _SNAPSHOT_PATCH_ORIGS[(_eos_mandates, "_load_private_json_doc")] = orig_load_priv_json

                    def _cached_load_priv_json(
                        r_root: Path,
                        rel_path: str,
                        default: dict[str, Any],
                    ) -> dict[str, Any]:
                        c = getattr(_SNAPSHOT_TLS, "cache", None)
                        if c is None:
                            return orig_load_priv_json(r_root, rel_path, default)
                        target = Path(r_root) / rel_path
                        sig = _stat_sig(target)
                        key = ("mandate_json", str(r_root), rel_path)
                        hit = c.get(key)
                        if hit is not None and hit[0] == sig:
                            return copy.deepcopy(hit[1])
                        res = orig_load_priv_json(r_root, rel_path, default)
                        c[key] = (sig, copy.deepcopy(res))
                        return copy.deepcopy(res)

                    _eos_mandates._load_private_json_doc = _cached_load_priv_json  # type: ignore[assignment]

        _SNAPSHOT_PATCH_DEPTH += 1
    try:
        yield
    finally:
        if prev_cache is None:
            _SNAPSHOT_TLS.cache = None
        else:
            _SNAPSHOT_TLS.cache = prev_cache
        with _SNAPSHOT_PATCH_LOCK:
            _SNAPSHOT_PATCH_DEPTH -= 1
            if _SNAPSHOT_PATCH_DEPTH == 0:
                for (mod_obj, attr_name), orig_fn in list(_SNAPSHOT_PATCH_ORIGS.items()):
                    setattr(mod_obj, attr_name, orig_fn)
                _SNAPSHOT_PATCH_ORIGS.clear()


def clear_caches() -> None:
    """Clear per-file in-memory stream caches (used in tests or forced rebuilds)."""
    with _STREAM_CACHE_LOCK:
        _TEXT_CACHE.clear()
        _SPEC_CACHE.clear()
        _CARD_CACHE.clear()
        _DECISIONS_CACHE.clear()
        _EPIC_INGEST_CACHE.clear()


def _stat_sig(path: Path) -> tuple[int, int, int] | None:
    try:
        st = path.stat()
        return (st.st_mtime_ns, st.st_size, st.st_ino)
    except OSError:
        return None


def _trim_cache(cache: dict[Any, Any]) -> None:
    while len(cache) >= _MAX_STREAM_CACHE:
        cache.pop(next(iter(cache)), None)


def normalize_et_to_utc(raw: Any, *, assume_et: bool = True) -> str:
    """Normalize an ET or ISO-8601 timestamp into ISO-8601 UTC (``YYYY-MM-DDTHH:MM:SSZ``)."""
    s = str(raw or "").strip()
    if not s:
        return ""

    # Already ISO-8601 with explicit Z or numeric offset
    iso_match = re.match(
        r"^(\d{4}-\d{2}-\d{2})[T\s](\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?)(Z|[+-]\d{2}:?\d{2})$",
        s,
        re.IGNORECASE,
    )
    if iso_match:
        iso_cand = f"{iso_match.group(1)}T{iso_match.group(2)}{'+00:00' if iso_match.group(3).upper() == 'Z' else iso_match.group(3)}"
        try:
            dt = datetime.fromisoformat(iso_cand)
            return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        except ValueError:
            pass

    # Explicit ET / EST / EDT or naive YYYY-MM-DD HH:MM[:SS]
    et_match = re.match(
        r"^(\d{4}-\d{2}-\d{2})[T\s](\d{1,2}):(\d{2})(?::(\d{2}))?(?:\s*(ET|EST|EDT|UTC))?$",
        s,
        re.IGNORECASE,
    )
    if et_match:
        day_s = et_match.group(1)
        hh = int(et_match.group(2))
        mm = int(et_match.group(3))
        ss = int(et_match.group(4) or 0)
        tz_tok = (et_match.group(5) or "").upper()
        try:
            naive = datetime.strptime(f"{day_s} {hh:02d}:{mm:02d}:{ss:02d}", "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return ""
        if tz_tok == "UTC":
            dt = naive.replace(tzinfo=timezone.utc)
        elif tz_tok == "EST":
            dt = naive.replace(tzinfo=timezone(timedelta(hours=-5)))
        elif tz_tok == "EDT":
            dt = naive.replace(tzinfo=timezone(timedelta(hours=-4)))
        elif tz_tok == "ET" or assume_et:
            dt = naive.replace(tzinfo=ET_ZONE)
        else:
            dt = naive.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    # Date only YYYY-MM-DD
    d_match = re.match(r"^(\d{4}-\d{2}-\d{2})$", s)
    if d_match:
        try:
            naive = datetime.strptime(d_match.group(1), "%Y-%m-%d")
        except ValueError:
            return ""
        tz = ET_ZONE if assume_et else timezone.utc
        dt = naive.replace(tzinfo=tz)
        return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    # Owner Inbox ID OI-YYYYMMDD-HHMMSS-NNN
    oi_match = re.match(r"^OI-(\d{8})-(\d{6})-\d+$", s)
    if oi_match:
        try:
            naive = datetime.strptime(f"{oi_match.group(1)}-{oi_match.group(2)}", "%Y%m%d-%H%M%S")
            return naive.replace(tzinfo=ET_ZONE).astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        except ValueError:
            pass

    # Decision ID D-YYYYMMDD-NN
    dec_match = re.match(r"^D-(\d{4})(\d{2})(\d{2})-\d+$", s)
    if dec_match:
        try:
            naive = datetime.strptime(f"{dec_match.group(1)}-{dec_match.group(2)}-{dec_match.group(3)}", "%Y-%m-%d")
            return naive.replace(tzinfo=ET_ZONE).astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        except ValueError:
            pass

    return ""


_COMMENT_LINE_RE = re.compile(
    r"^\s*[-*]\s+(\d{4}-\d{2}-\d{2}[T\s]\d{1,2}:\d{2}(?::\d{2})?(?:\s*(?:ET|EST|EDT|UTC|Z))?)\s+\(@?([^)]+)\)\s*:\s*(.+?)\s*$"
)
_HISTORY_LINE_RE = re.compile(
    r"^\s*[-*]\s+(\d{4}-\d{2}-\d{2}[T\s]\d{1,2}:\d{2}(?::\d{2})?(?:\s*(?:ET|EST|EDT|UTC|Z))?)\s*(?:—|--|-|:)\s*(.+?)\s*$"
)
_HISTORY_ACTOR_RE = re.compile(
    r"(?:claimed|released|edited|reclaimed|approved|rejected|acked)\s+by\s+@?([A-Za-z0-9_.:/@-]+)",
    re.IGNORECASE,
)


def _extract_section_lines(body: str, heading: str) -> list[str]:
    lines = str(body or "").splitlines()
    pat = re.compile(rf"^##\s+{re.escape(heading)}\s*$", re.IGNORECASE)
    start = next((i for i, ln in enumerate(lines) if pat.match(ln.strip())), None)
    if start is None:
        return []
    out: list[str] = []
    for ln in lines[start + 1 :]:
        if re.match(r"^#{1,2}\s", ln):
            break
        out.append(ln)
    return out


def parse_card_comments(body: str) -> list[dict[str, Any]]:
    """Parse ``## Comments`` entries (``- YYYY-MM-DD HH:MM ET (@author): ...``) into structured dicts."""
    comments: list[dict[str, Any]] = []
    for ln in _extract_section_lines(body, "Comments"):
        m = _COMMENT_LINE_RE.match(ln)
        if not m:
            continue
        ts_raw = m.group(1).strip()
        author = m.group(2).strip().lstrip("@")
        text = m.group(3).strip()
        comments.append({
            "ts": ts_raw,
            "ts_utc": normalize_et_to_utc(ts_raw),
            "author": author,
            "text": text,
        })
    return comments


def _parse_card_history(body: str) -> list[dict[str, str]]:
    entries: list[dict[str, str]] = []
    for ln in _extract_section_lines(body, "History"):
        m = _HISTORY_LINE_RE.match(ln)
        if not m:
            continue
        ts_raw = m.group(1).strip()
        note = m.group(2).strip()
        actor_m = _HISTORY_ACTOR_RE.search(note)
        actor = actor_m.group(1).strip().rstrip(".,;]") if actor_m else ""
        entries.append({
            "ts": ts_raw,
            "ts_utc": normalize_et_to_utc(ts_raw),
            "actor": actor,
            "text": note,
        })
    return entries


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "stream"


def _nonneg_int(val: Any) -> int:
    if isinstance(val, bool) or val is None:
        return 0
    try:
        num = int(val)
    except (TypeError, ValueError):
        return 0
    return num if num > 0 else 0


def _nonneg_float(val: Any) -> float:
    if isinstance(val, bool) or val is None:
        return 0.0
    try:
        num = float(val)
    except (TypeError, ValueError):
        return 0.0
    return num if (math.isfinite(num) and num > 0.0) else 0.0


def _parse_utc_epoch(ts_utc: str) -> float | None:
    s = str(ts_utc or "").strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except ValueError:
        return None


def _rel_display(path: Path, repo_root: Path) -> str:
    # Fast zero-syscall string-prefix path when both paths share resolved repo_root
    p_str = str(path)
    r_str = str(repo_root)
    if p_str == r_str:
        return "."
    prefix = r_str if r_str.endswith(os.sep) else r_str + os.sep
    if p_str.startswith(prefix):
        rel = p_str[len(prefix):]
        return rel.replace("\\", "/") if os.sep == "\\" else rel
    try:
        return path.relative_to(repo_root).as_posix()
    except ValueError:
        pass
    try:
        return path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _dir_entries_sig(directory: Path, *, suffix: str = ".md") -> tuple[tuple[str, int, int, int], ...]:
    try:
        entries: list[tuple[str, int, int, int]] = []
        with os.scandir(directory) as it:
            for e in it:
                if suffix and not e.name.endswith(suffix):
                    continue
                try:
                    st = e.stat(follow_symlinks=False)
                    entries.append((e.name, st.st_mtime_ns, st.st_size, st.st_ino))
                except OSError:
                    continue
        entries.sort()
        return tuple(entries)
    except OSError:
        return ()


def _recursive_md_sig(directory: Path) -> tuple[tuple[str, int, int, int], ...]:
    if not directory.is_dir():
        return ()
    entries: list[tuple[str, int, int, int]] = []
    base_str = str(directory)
    for dirpath, dirnames, filenames in os.walk(directory, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for fn in filenames:
            if not fn.endswith(".md"):
                continue
            full = os.path.join(dirpath, fn)
            try:
                st = os.lstat(full)
                rel = full[len(base_str) + 1:] if full.startswith(base_str + os.sep) else fn
                entries.append((rel, st.st_mtime_ns, st.st_size, st.st_ino))
            except OSError:
                continue
    entries.sort()
    return tuple(entries)


def _epic_fingerprint(ep_dir: Path, root: Path, today_str: str) -> tuple[Any, ...]:
    cns_dir = cns_config.resolve_epic_meta_dir(ep_dir)
    local_dir = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local")
    return (
        today_str,
        _dir_entries_sig(ep_dir),
        _dir_entries_sig(cns_dir / "work"),
        _recursive_md_sig(ep_dir / "specs"),
        _recursive_md_sig(ep_dir / "evidence"),
        _dir_entries_sig(cns_dir / "audit", suffix=""),
        _stat_sig(cns_dir / "EPIC.md"),
        _stat_sig(cns_dir / "DECISIONS.md"),
        _stat_sig(cns_dir / "STATE.md"),
        _stat_sig(cns_dir / "OWNER_INBOX.md"),
        _stat_sig(cns_dir / "INVENTORY.json"),
        _stat_sig(local_dir / "owner_inbox.md"),
        _stat_sig(local_dir / "decision_ledger.json"),
        _stat_sig(local_dir / "rollback_fence.json"),
    )


def _safe_read_text(path: Path, max_bytes: int = MAX_EMBEDDED_MD_BYTES) -> tuple[str, bool]:
    sig = _stat_sig(path)
    cache_key = (str(path), max_bytes)
    if sig is not None:
        with _STREAM_CACHE_LOCK:
            hit = _TEXT_CACHE.get(cache_key)
            if hit is not None and hit[0] == sig:
                return hit[1], hit[2]
    raw = path.read_bytes()
    truncated = len(raw) > max_bytes
    if truncated:
        raw = raw[:max_bytes]
    text = raw.decode("utf-8", errors="replace")
    if truncated:
        text += "\n\n_(Truncated for site preview; open source file for full content.)_"
    if sig is not None:
        with _STREAM_CACHE_LOCK:
            _trim_cache(_TEXT_CACHE)
            _TEXT_CACHE[cache_key] = (sig, text, truncated)
    return text, truncated


def _strip_md_inline(text: str) -> str:
    s = MD_LINK_RE.sub(r"\1", text)
    s = re.sub(r"[`*~]+", "", s)
    # Strip Markdown italic _word_ only at non-identifier boundaries, preserving snake_case / IDs like EPIC_001_P0V
    s = re.sub(r"(?<![A-Za-z0-9])_([^_\n]+)_(?![A-Za-z0-9])", r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


def _extract_title_and_headings(text: str, fallback: str) -> tuple[str, list[dict[str, Any]], str]:
    lines = text.splitlines()
    idx = 0
    if lines and lines[0].strip() == "---":
        idx = 1
        while idx < len(lines) and lines[idx].strip() != "---":
            idx += 1
        idx += 1
    title = fallback
    headings: list[dict[str, Any]] = []
    excerpt_lines: list[str] = []
    in_fence = False
    for line_no, raw in enumerate(lines[idx:], start=idx + 1):
        stripped = raw.strip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = re.match(r"^(#{1,4})\s+(.+?)\s*$", raw)
        if m:
            level = len(m.group(1))
            clean = _strip_md_inline(m.group(2))
            if level == 1 and title == fallback:
                title = clean
            headings.append({"level": level, "text": clean, "line": line_no})
            continue
        if stripped and not stripped.startswith(("|", "---", "<!--")) and len(excerpt_lines) < 3:
            excerpt_lines.append(_strip_md_inline(stripped))
    excerpt = " ".join(excerpt_lines)[:260]
    return title, headings, excerpt


def _split_front_matter(text: str) -> tuple[dict[str, Any], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            raw_fm = "\n".join(lines[1:i])
            body = "\n".join(lines[i + 1 :]).lstrip("\n")
            try:
                parsed = cns_config.yaml_safe_load(raw_fm) or {}
                if isinstance(parsed, dict):
                    return {str(k): v for k, v in parsed.items()}, body
            except yaml.YAMLError:
                return {}, body
            return {}, body
    return {}, text


def _split_table_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith(r"\|"):
        s = s[:-1]
    cells: list[str] = []
    buf: list[str] = []
    escaped = False
    for ch in s:
        if escaped:
            buf.append(ch)
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch == "|":
            cells.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    if escaped:
        buf.append("\\")
    cells.append("".join(buf).strip())
    return cells


def parse_markdown_tables(text: str) -> list[dict[str, Any]]:
    """Extract all GFM Markdown tables (with nearest section heading) from ``text``."""
    lines = text.splitlines()
    tables: list[dict[str, Any]] = []
    current_section = ""
    in_fence = False
    i = 0
    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            i += 1
            continue
        if in_fence:
            i += 1
            continue
        hm = re.match(r"^#{1,4}\s+(.+?)\s*$", raw)
        if hm:
            current_section = _strip_md_inline(hm.group(1))
            i += 1
            continue
        if "|" in raw and i + 1 < len(lines) and TABLE_SEP_RE.match(lines[i + 1]):
            headers = [_strip_md_inline(h) for h in _split_table_row(raw)]
            i += 2
            rows: list[dict[str, str]] = []
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                if TABLE_SEP_RE.match(lines[i]):
                    i += 1
                    continue
                vals = _split_table_row(lines[i])
                row: dict[str, str] = {}
                for idx, h in enumerate(headers):
                    key = h or f"Col {idx + 1}"
                    row[key] = vals[idx] if idx < len(vals) else ""
                if any(v.strip() for v in row.values()):
                    rows.append(row)
                i += 1
            if headers and rows:
                tables.append({"section": current_section, "headers": headers, "rows": rows})
            continue
        i += 1
    return tables


def _infer_epic_category(epic_id: str, rel_path: str) -> str:
    upper_id = epic_id.upper()
    upper_path = rel_path.upper()
    if "_CRM" in upper_id or "/CRM/" in upper_path:
        return "crm"
    if "_IDE" in upper_id:
        return "ideas"
    if "_WCH" in upper_id:
        return "watchlist"
    if "_NOT" in upper_id:
        return "notes"
    if "_MKT" in upper_id:
        return "marketing"
    if "_TIM" in upper_id or "ADVISORY" in upper_path:
        return "advisory"
    return "epics"


AUTO_DISCOVER_PRUNE_DIRS = frozenset({"examples", "fixtures", "test_fixtures"})


def _is_nested_eos_or_git_project(directory: Path) -> bool:
    """Return True when ``directory`` is an independent nested Git or EOS project root."""
    try:
        git_entry = directory / ".git"
        if git_entry.is_symlink() or git_entry.exists():
            return True
    except OSError:
        return True
    return (
        (directory / "cns" / "cns_repo_config.yaml").is_file()
        or (directory / "eos" / "cns_repo_config.yaml").is_file()
        or (directory / "eos" / "eos_repo_config.yaml").is_file()
        or (directory / "framework" / "cns_repo_config.yaml").is_file()
    )


def _discover_epic_dirs(
    base_dir: Path,
    *,
    max_depth: int = 5,
    prune_nested_projects: bool = True,
) -> list[Path]:
    """Find all directories under ``base_dir`` containing ``_cns/EPIC.md`` or ``_eos/EPIC.md``."""
    found: list[Path] = []
    if not base_dir.is_dir():
        return found
    base_depth = len(base_dir.resolve().parts)
    for dirpath, dirnames, _filenames in os.walk(base_dir, followlinks=False):
        current = Path(dirpath)
        depth = len(current.resolve().parts) - base_depth
        is_epic_dir = (current / "_cns" / "EPIC.md").is_file() or (current / "_eos" / "EPIC.md").is_file()
        if is_epic_dir:
            found.append(current)
        if not is_epic_dir and depth >= max_depth:
            dirnames[:] = []
            continue
        kept_dirs: list[str] = []
        for d in sorted(dirnames):
            if d in SKIP_DIRS:
                continue
            if is_epic_dir and d in ("_cns", "_eos"):
                continue
            child = current / d
            if child.is_symlink():
                continue
            if prune_nested_projects and (
                d in AUTO_DISCOVER_PRUNE_DIRS or _is_nested_eos_or_git_project(child)
            ):
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs
    return sorted(found, key=lambda p: p.as_posix())


def _is_custom_stream_storage_path(
    ep_dir: Path,
    repo_root: Path,
    *,
    resolved_bases: tuple[Path, ...] | None = None,
) -> bool:
    """Return True when ``ep_dir`` lives under dedicated custom-stream storage (``specs/STREAMS/`` or ``.eos-local/streams/``)."""
    try:
        resolved = ep_dir if ep_dir.is_absolute() else ep_dir.resolve()
        if resolved_bases is None:
            root = repo_root if repo_root.is_absolute() else repo_root.resolve()
            bases = (
                (root / "specs" / "STREAMS").resolve(),
                (root / ".cns-local" / "streams").resolve(),
                (root / ".eos-local" / "streams").resolve(),
            )
        else:
            bases = resolved_bases
    except OSError:
        return False
    for base in bases:
        try:
            if resolved.is_relative_to(base):
                return True
        except OSError:
            continue
    return False


def _collect_claimed_epic_dirs(configured_streams: list[dict[str, Any]], root: Path) -> set[Path]:
    """Return resolved epic directories explicitly claimed by single-epic or custom streams."""
    claimed: set[Path] = set()
    for s in configured_streams:
        kind = str(s.get("kind") or "")
        raw_path = str(s.get("path") or "").strip()
        if not raw_path:
            continue
        if kind in ("epic_stream", "cns_epics") or bool(s.get("custom")):
            try:
                target = (root / raw_path).resolve()
            except OSError:
                continue
            if not target.is_relative_to(root):
                continue
            if (target / "_cns" / "EPIC.md").is_file() or (target / "_eos" / "EPIC.md").is_file():
                claimed.add(target)
            elif target.is_dir():
                for ep_dir in _discover_epic_dirs(target, max_depth=4, prune_nested_projects=False):
                    claimed.add(ep_dir.resolve())
    return claimed


def _auto_discover_streams(
    repo_root: Path,
    *,
    exclude_dirs: set[Path] | None = None,
) -> list[dict[str, Any]]:
    """Zero-config stream discovery when ``cns_repo_config.yaml`` defines no streams."""
    streams: list[dict[str, Any]] = []
    epics = _discover_epic_dirs(repo_root, max_depth=5)
    excluded = {p.resolve() for p in (exclude_dirs or set())}

    grouped: dict[str, list[Path]] = collections.defaultdict(list)
    custom_bases = (
        (repo_root / "specs" / "STREAMS").resolve(),
        (repo_root / ".cns-local" / "streams").resolve(),
        (repo_root / ".eos-local" / "streams").resolve(),
    )
    for ep_dir in epics:
        resolved_ep = ep_dir.resolve()
        if resolved_ep in excluded or _is_custom_stream_storage_path(resolved_ep, repo_root, resolved_bases=custom_bases):
            continue
        rel = _rel_display(ep_dir, repo_root)
        cat = _infer_epic_category(ep_dir.name, rel)
        grouped[cat].append(ep_dir)

    if grouped["epics"]:
        streams.append({
            "id": "epics",
            "title": "Epics",
            "kind": "epics_list",
            "category": "epics",
            "paths": [_rel_display(p, repo_root) for p in grouped["epics"]],
            "private": False,
            "description": "Auto-discovered SwarmCNS build and research epics.",
        })

    cat_meta = [
        ("ideas", "Ideas Backlog", "Deferred ideas and future evaluations."),
        ("crm", "CRM", "Contacts, partners, investors, and outreach ledger."),
        ("watchlist", "Watchlist", "External tools, protocols, and standards watchlist."),
        ("notes", "Notes", "Living notes and structured registries."),
        ("advisory", "Advisory", "Advisory and strategic partner streams."),
        ("marketing", "Marketing", "Narrative, launch copy, and positioning streams."),
    ]
    for cat_key, title, desc in cat_meta:
        for idx, ep_dir in enumerate(grouped.get(cat_key, [])):
            rel = _rel_display(ep_dir, repo_root)
            is_priv = "founder-private" in rel.lower() or "private" in rel.lower()
            sid = cat_key if idx == 0 else f"{cat_key}-{idx + 1}"
            streams.append({
                "id": sid,
                "title": title if idx == 0 else f"{title} ({ep_dir.name})",
                "kind": "epic_stream",
                "category": cat_key,
                "path": rel,
                "private": is_priv,
                "description": desc,
            })

    # Discover common watchlist & notes Markdown files if not already captured
    watchlist_candidates = [
        "internal/notes/STANDARDS_AND_TECH_WATCHLIST.md",
        "notes/WATCHLIST.md",
        "WATCHLIST.md",
    ]
    for rel_w in watchlist_candidates:
        if (repo_root / rel_w).is_file():
            streams.append({
                "id": "tech-watchlist",
                "title": "Watchlist",
                "kind": "markdown_table",
                "category": "watchlist",
                "path": rel_w,
                "private": False,
                "description": "Tracked standards, tools, and protocols watchlist.",
            })
            break

    for rel_n in ("internal/notes", "notes"):
        note_dir = repo_root / rel_n
        if note_dir.is_dir() and any(note_dir.glob("*.md")):
            streams.append({
                "id": "repo-notes",
                "title": "Notes",
                "kind": "markdown_dir",
                "category": "notes",
                "path": rel_n,
                "private": False,
                "description": "Repository notes and reference ledgers.",
            })
            break

    return streams


def _build_spec_doc_cached(
    p: Path,
    repo_root: Path,
    *,
    folder: str | None = None,
    is_master: bool = False,
    lite: bool = False,
) -> dict[str, Any]:
    sig = _stat_sig(p)
    key = str(p.resolve())
    cached_doc: dict[str, Any] | None = None
    if sig is not None:
        with _STREAM_CACHE_LOCK:
            hit = _SPEC_CACHE.get(key)
            if hit is not None and hit[0] == sig:
                cached_doc = hit[1]
    if cached_doc is None:
        text, truncated = _safe_read_text(p)
        title, headings, excerpt = _extract_title_and_headings(text, p.stem)
        cached_doc = {
            "id": p.stem,
            "title": title,
            "path": key,
            "rel_path": _rel_display(p, repo_root),
            "headings": headings,
            "excerpt": excerpt,
            "markdown": text,
            "truncated": truncated,
            "is_master": is_master,
        }
        if folder:
            cached_doc["folder"] = folder
        if sig is not None:
            with _STREAM_CACHE_LOCK:
                _trim_cache(_SPEC_CACHE)
                _SPEC_CACHE[key] = (sig, cached_doc)
    doc = dict(cached_doc)
    doc["is_master"] = is_master
    if folder:
        doc["folder"] = folder
    if lite:
        doc.pop("markdown", None)
    return doc


def _find_epic_specs(
    epic_root: Path,
    repo_root: Path,
    *,
    lite: bool = False,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    master_doc: dict[str, Any] | None = None
    specs: list[dict[str, Any]] = []

    top_mds = sorted(
        p for p in epic_root.glob("*.md")
        if p.is_file() and not p.is_symlink()
    )
    for p in top_mds:
        upper = p.name.upper()
        is_master = ("MASTER_ORCHESTRATION" in upper or "INDEX" in upper or len(top_mds) == 1)
        doc = _build_spec_doc_cached(p, repo_root, is_master=is_master, lite=lite)
        if master_doc is None and doc["is_master"]:
            master_doc = doc
        else:
            specs.append(doc)

    for subdir_name in ("specs", "evidence"):
        sub = epic_root / subdir_name
        if not sub.is_dir() or sub.is_symlink():
            continue
        for p in sorted(sub.rglob("*.md")):
            if not p.is_file() or p.is_symlink():
                continue
            specs.append(_build_spec_doc_cached(p, repo_root, folder=subdir_name, is_master=False, lite=lite))

    return master_doc, specs


def _extract_last_checkpoint(state_path: Path) -> str | None:
    if not state_path.is_file():
        return None
    text, _ = _safe_read_text(state_path)
    m = re.search(r"Last checkpoint:\s*\*\*([^*]+)\*\*", text)
    return m.group(1).strip() if m else None


def _load_cards_cached(
    ep: Any,
    epic_mod: Any,
) -> tuple[dict[str, Any], list[str], dict[str, tuple[list[dict[str, Any]], list[dict[str, str]], str]]]:
    """Load epic cards using per-file ``(mtime_ns, size, ino)`` cache when standard ``epic`` parser is used."""
    can_cache = (
        getattr(getattr(epic_mod, "load_cards", None), "__module__", "") == "epic"
        and getattr(getattr(epic_mod, "parse_card", None), "__module__", "") == "epic"
    )
    extras: dict[str, tuple[list[dict[str, Any]], list[dict[str, str]], str]] = {}
    if not can_cache:
        cards, errs = epic_mod.load_cards(ep)
        for cid, card in cards.items():
            if not card.error:
                comments = parse_card_comments(card.body)
                history = _parse_card_history(card.body)
                full_md, _ = _safe_read_text(card.path)
                extras[cid] = (comments, history, full_md)
        return cards, errs, extras

    errors: list[str] = []
    cards: dict[str, Any] = {}
    if not ep.work.is_dir():
        return cards, errors, extras

    for path in sorted(ep.work.glob("*.md"), key=lambda p: epic_mod.natural_key(p.stem)):
        sig = _stat_sig(path)
        key = str(path) if path.is_absolute() else str(path.resolve())
        cached_entry = None
        if sig is not None:
            with _STREAM_CACHE_LOCK:
                hit = _CARD_CACHE.get(key)
                if hit is not None and hit[0] == sig:
                    cached_entry = hit
        if cached_entry is not None:
            _, card, comments, history, full_md = cached_entry
        else:
            card = epic_mod.parse_card(path)
            comments = parse_card_comments(card.body) if not card.error else []
            history = _parse_card_history(card.body) if not card.error else []
            full_md, _ = _safe_read_text(path)
            if sig is not None:
                with _STREAM_CACHE_LOCK:
                    _trim_cache(_CARD_CACHE)
                    _CARD_CACHE[key] = (sig, card, comments, history, full_md)
        if card.id in cards:
            errors.append(f"duplicate card id {card.id}: {path.name} and {cards[card.id].path.name}")
            continue
        cards[card.id] = card
        if not card.error:
            extras[card.id] = (comments, history, full_md)
    if getattr(getattr(epic_mod, "card_sort_key", None), "__module__", "") == "epic":
        eff_stages = epic_mod._effective_stages(None)
        stage_rank = {st: idx for idx, st in enumerate(eff_stages)}
        n_stages = len(eff_stages)
        sorted_cards = dict(
            sorted(
                cards.items(),
                key=lambda kv: (
                    stage_rank.get(
                        kv[1].stage if kv[1].stage in stage_rank else kv[0].split("-", 1)[0],
                        n_stages,
                    ),
                    epic_mod.natural_key(kv[0]),
                ),
            )
        )
    else:
        sorted_cards = dict(sorted(cards.items(), key=lambda kv: epic_mod.card_sort_key(kv[0], kv[1].stage)))
    return sorted_cards, errors, extras


def _load_decisions_cached(ep: Any, epic_mod: Any) -> tuple[list[Any], list[str]]:
    can_cache = getattr(getattr(epic_mod, "load_decisions", None), "__module__", "") == "epic"
    dec_path = ep.eos / "DECISIONS.md"
    if not can_cache:
        return epic_mod.load_decisions(ep)
    sig = _stat_sig(dec_path)
    key = str(dec_path.resolve())
    if sig is not None:
        with _STREAM_CACHE_LOCK:
            hit = _DECISIONS_CACHE.get(key)
            if hit is not None and hit[0] == sig:
                return list(hit[1]), list(hit[2])
    decisions, dec_errs = epic_mod.load_decisions(ep)
    if sig is not None:
        with _STREAM_CACHE_LOCK:
            _trim_cache(_DECISIONS_CACHE)
            _DECISIONS_CACHE[key] = (sig, list(decisions), list(dec_errs))
    return decisions, dec_errs


_EVIDENCE_LABEL_RE = re.compile(
    r"^(?:rule|findings|spec|doc|report|test|file|deck|migration|log|artifact|proof|commit|pr|issue|url):",
    re.IGNORECASE,
)


def _is_gitignored(repo_root: Path, rel_path: str) -> bool:
    """Return True if ``rel_path`` is matched by ``.gitignore`` inside ``repo_root``."""
    import subprocess

    try:
        res = subprocess.run(
            ["git", "-C", str(repo_root), "check-ignore", "-q", "--", rel_path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
            check=False,
        )
        return res.returncode == 0
    except Exception:
        return False


def _batch_gitignored(repo_root: Path, rel_paths: list[str]) -> set[str]:
    """Return the subset of ``rel_paths`` matched by ``.gitignore`` in a single git invocation."""
    import subprocess

    unique = list(dict.fromkeys(p for p in rel_paths if p))
    if not unique:
        return set()
    try:
        res = subprocess.run(
            ["git", "-C", str(repo_root), "check-ignore", "--stdin", "-z"],
            input=b"\0".join(p.encode("utf-8") for p in unique) + b"\0",
            capture_output=True,
            timeout=10,
            check=False,
        )
        if res.returncode not in (0, 1):
            return set()
        return {tok.decode("utf-8", errors="replace") for tok in res.stdout.split(b"\0") if tok}
    except Exception:
        return set()


def _is_epic_closed(epic_obj: Any) -> bool:
    """Return True when ``EPIC.md`` explicitly marks the epic ``complete`` or ``superseded``."""
    try:
        epic_md = epic_obj.eos / "EPIC.md"
        if not epic_md.is_file():
            return False
        head = epic_md.read_text(encoding="utf-8", errors="replace")[:2048]
        return re.search(r"(?m)^status\s*:\s*['\"]?(complete|superseded)['\"]?\s*$", head) is not None
    except Exception:  # noqa: BLE001
        return False


_VERIFY_RECEIPT_NAME_RE = re.compile(r"^verify-.+\.log$", re.IGNORECASE)


def _evidence_candidate_token(raw_ref: Any) -> str | None:
    """Extract normalized repo/epic-relative file token from an evidence entry, or None."""
    raw = str(raw_ref or "").strip()
    if not raw or raw.startswith(("http://", "https://")):
        return None
    token = raw.split(" ", 1)[0].split("#", 1)[0].strip("`[]()")
    if _EVIDENCE_LABEL_RE.match(token):
        prefix, rest = token.split(":", 1)
        if prefix.lower() in ("commit", "pr", "issue", "url"):
            return None
        token = rest.strip()
    if not token or (
        "/" not in token
        and not token.endswith((".md", ".json", ".py", ".txt", ".html", ".csv", ".yaml", ".yml", ".log"))
    ):
        return None
    return token


def _is_epic_meta_private(epic_meta: Any) -> bool:
    """Return True if EPIC.md front matter declares ``private: true`` or local-private visibility."""
    if not isinstance(epic_meta, dict):
        return False
    raw_priv = epic_meta.get("private")
    if raw_priv is True or str(raw_priv or "").strip().lower() in ("true", "yes", "1"):
        return True
    return str(epic_meta.get("visibility") or "").strip().lower() in ("private", "local_private")


def _card_matches_private_policy(
    card: Any,
    policy: dict[str, Any] | None,
    repo_root: Path,
    *,
    cns_priv_mod: Any = None,
) -> bool:
    """Route card-level privacy checks through ``cns_privacy.card_matches_private_policy``."""
    if cns_priv_mod is None:
        import cns_privacy as cns_priv_mod
    return bool(
        cns_priv_mod.card_matches_private_policy(
            visibility=card.opt("visibility"),
            stream_id=card.opt("stream"),
            tags=card.lst("tags"),
            card_meta=getattr(card, "meta", None),
            policy=policy,
            repo_root=repo_root,
        )
    )


def _private_epic_matchers(repo_root: Path | str) -> tuple[set[str], set[str], set[str], list[re.Pattern[str]]]:
    scope = collect_private_board_scope(repo_root)
    priv_epics = {str(e).strip().casefold() for e in (scope.get("priv_epic_names") or ()) if str(e).strip()}
    priv_uids = {str(u).strip().casefold() for u in (scope.get("priv_card_uids") or ()) if str(u).strip()}
    priv_cids = {str(c).strip().casefold() for c in (scope.get("priv_card_ids") or ()) if str(c).strip()}
    pats: list[re.Pattern[str]] = []
    for ep in sorted(priv_epics):
        pats.append(re.compile(rf"(?<![A-Za-z0-9_]){re.escape(ep)}(?![A-Za-z0-9_])", re.IGNORECASE))
    return priv_epics, priv_uids, priv_cids, pats


def filter_sentinels_for_private(
    repo_root: Path | str,
    sentinels: list[dict[str, Any]] | None,
    *,
    exclude_private: bool = True,
) -> list[dict[str, Any]]:
    """Drop or sanitize sentinel entries referencing private-stream epics when ``exclude_private=True``."""
    rows = [dict(s) for s in (sentinels or ()) if isinstance(s, dict)]
    if not exclude_private or not rows:
        return rows
    try:
        priv_epics, _priv_uids, _priv_cids, pats = _private_epic_matchers(repo_root)
    except Exception:  # noqa: BLE001 — fail closed on privacy scope errors
        return []
    if not priv_epics:
        return rows

    def _mentions_private(val: Any) -> bool:
        if val is None:
            return False
        s = str(val).strip()
        if not s:
            return False
        if s.casefold() in priv_epics:
            return True
        return any(p.search(s) for p in pats)

    filtered: list[dict[str, Any]] = []
    for item in rows:
        comp_eps = item.get("completed_epics") or []
        hwm = item.get("high_water_marks") or {}
        if any(_mentions_private(ep) for ep in comp_eps):
            continue
        if isinstance(hwm, dict) and any(_mentions_private(k) for k in hwm.keys()):
            continue
        if _mentions_private(item.get("slug")) or _mentions_private(item.get("next_series")):
            continue
        cleaned = dict(item)
        if _mentions_private(cleaned.get("notes")):
            cleaned["notes"] = "[redacted]"
        if _mentions_private(cleaned.get("error_summary")):
            cleaned["error_summary"] = "[redacted]"
        filtered.append(cleaned)
    return filtered


def filter_orchestrator_for_private(
    repo_root: Path | str,
    orchestrator: dict[str, Any] | None,
    *,
    exclude_private: bool = True,
) -> dict[str, Any]:
    """Filter private epic/card references out of an orchestrator status payload when ``exclude_private=True``."""
    out = dict(orchestrator or {})
    if not exclude_private or not out:
        return out
    try:
        priv_epics, priv_uids, priv_cids, pats = _private_epic_matchers(repo_root)
    except Exception:  # noqa: BLE001 — fail closed on privacy scope errors
        return {
            "ok": False,
            "enabled": bool(out.get("enabled", False)),
            "mode": str(out.get("mode") or "off"),
            "zero_overhead": bool(out.get("zero_overhead", True)),
            "effective_policy": {},
            "circuit_breaker": {},
            "recent_adjudications": [],
            "recent_skeptic_audits": [],
            "pending_escalations": [],
        }

    def _item_is_private(entry: Any) -> bool:
        if isinstance(entry, dict):
            ep_v = str(entry.get("epic") or entry.get("epic_id") or "").strip().casefold()
            uid_v = str(entry.get("uid") or "").strip().casefold()
            cid_v = str(entry.get("card") or entry.get("card_id") or "").strip().casefold()
            if ep_v and ep_v in priv_epics:
                return True
            if uid_v and uid_v in priv_uids:
                return True
            if ep_v and cid_v and f"{ep_v}/{cid_v}" in priv_uids:
                return True
            if not ep_v and cid_v and cid_v in priv_cids:
                return True
            blob = json.dumps(entry, ensure_ascii=False, default=str)
        else:
            blob = str(entry or "")
        return any(p.search(blob) for p in pats)

    for list_key in ("recent_adjudications", "recent_skeptic_audits", "pending_escalations", "collisions"):
        vals = out.get(list_key)
        if isinstance(vals, list):
            out[list_key] = [v for v in vals if not _item_is_private(v)]

    pr = str(out.get("pause_reason") or "")
    if pr and any(p.search(pr) for p in pats):
        out["pause_reason"] = "[redacted]"
    if "epics_count" in out and isinstance(out.get("epics_count"), int) and priv_epics:
        out["epics_count"] = max(0, int(out["epics_count"]) - len(priv_epics))
    return out


def collect_private_board_scope(
    repo_root: Path | str,
    *,
    config_path: Path | None = None,
    extra_streams_path: Path | None = None,
) -> dict[str, Any]:
    """Collect private epic names, card UIDs/IDs, and rel-paths for board/chat redaction."""
    import cns_privacy as _eos_priv

    root = Path(repo_root).expanduser().resolve()
    policy = _eos_priv.load_privacy_policy(root)
    all_cfg_streams: list[dict[str, Any]] = list(_eos_priv._load_all_configured_streams(root))
    if config_path is not None:
        cfg_p = Path(config_path)
        if cfg_p.is_file() and not cfg_p.is_symlink():
            cfg_doc = _eos_priv._load_yaml_mapping(cfg_p, label=cfg_p.name)
            for raw_st in cfg_doc.get("streams") or []:
                if isinstance(raw_st, dict):
                    all_cfg_streams.append(dict(raw_st))
    if extra_streams_path is not None:
        extra_p = Path(extra_streams_path)
        if extra_p.is_file() and not extra_p.is_symlink():
            extra_doc = _eos_priv._load_yaml_mapping(extra_p, label=extra_p.name)
            for raw_st in extra_doc.get("streams") or []:
                if isinstance(raw_st, dict):
                    item = dict(raw_st)
                    item.setdefault("private", True)
                    all_cfg_streams.append(item)

    priv_epic_names: set[str] = set()
    priv_epic_dirs: set[Path] = set()
    priv_rel_paths: set[str] = set()
    priv_card_uids: set[str] = set()
    priv_card_ids: set[str] = set()
    pub_card_ids: set[str] = set()

    def _register_priv_epic_dir(ep_path: Path) -> None:
        try:
            res_ep = ep_path.resolve()
        except OSError:
            return
        if not res_ep.is_relative_to(root):
            return
        priv_epic_dirs.add(res_ep)
        priv_epic_names.add(res_ep.name)
        rel_ep = _rel_display(res_ep, root)
        if rel_ep:
            priv_rel_paths.add(rel_ep)

    for s_def in all_cfg_streams:
        if not bool(s_def.get("private")):
            continue
        raw_cands = list(_eos_priv._stream_paths(s_def, root))
        if s_def.get("epic_dir"):
            raw_cands.append(str(s_def["epic_dir"]))
        for rel_s in raw_cands:
            sp = (root / str(rel_s)).resolve()
            if not sp.is_relative_to(root) or sp.is_symlink():
                continue
            rel_sp = _rel_display(sp, root)
            if rel_sp:
                priv_rel_paths.add(rel_sp)
            if (sp / "_cns" / "EPIC.md").is_file() or (sp / "_eos" / "EPIC.md").is_file():
                _register_priv_epic_dir(sp)
            elif sp.is_dir():
                try:
                    for child in sp.iterdir():
                        if child.is_dir() and not child.is_symlink() and (
                            (child / "_cns" / "EPIC.md").is_file() or (child / "_eos" / "EPIC.md").is_file()
                        ):
                            _register_priv_epic_dir(child)
                except OSError:
                    pass

    for ps in _eos_priv.list_private_streams(root):
        for rel_p in list(ps.get("paths") or []) + ([ps["epic_dir"]] if ps.get("epic_dir") else []):
            rp = str(rel_p or "").strip()
            if not rp:
                continue
            sp = (root / rp).resolve()
            if not sp.is_relative_to(root) or sp.is_symlink():
                continue
            rel_sp = _rel_display(sp, root)
            if rel_sp:
                priv_rel_paths.add(rel_sp)
            if (sp / "_cns" / "EPIC.md").is_file() or (sp / "_eos" / "EPIC.md").is_file():
                _register_priv_epic_dir(sp)

    discovered_epics = _eos_priv._discover_epic_dirs_for_privacy(root, all_cfg_streams, policy)
    for ep_dir in discovered_epics:
        ep_res = ep_dir.resolve()
        if not ep_res.is_relative_to(root):
            continue
        ep_meta_dir = cns_config.resolve_epic_meta_dir(ep_res)
        epic_md = ep_meta_dir / "EPIC.md"
        ep_fm, _ = _eos_priv._split_card_front_matter(epic_md) if epic_md.is_file() else ({}, "")
        ep_private = (
            ep_res in priv_epic_dirs
            or _eos_priv.is_epic_in_private_stream(root, ep_res)
            or _is_epic_meta_private(ep_fm)
        )
        if ep_private:
            _register_priv_epic_dir(ep_res)
        work_dir = ep_meta_dir / "work"
        if not work_dir.is_dir():
            continue
        try:
            card_files = sorted(work_dir.glob("*.md"))
        except OSError:
            card_files = []
        for cf in card_files:
            if not cf.is_file() or cf.is_symlink():
                continue
            cid = cf.stem
            uid = f"{ep_res.name}/{cid}"
            cfm, _ = _eos_priv._split_card_front_matter(cf)
            c_private = ep_private or _eos_priv.card_matches_private_policy(
                card_meta=cfm,
                policy=policy,
                repo_root=root,
            )
            if c_private:
                priv_card_uids.add(uid)
                priv_card_ids.add(cid)
                rel_cf = _rel_display(cf, root)
                if rel_cf:
                    priv_rel_paths.add(rel_cf)
            else:
                pub_card_ids.add(cid)

    unique_priv_cids = priv_card_ids - pub_card_ids
    token_alts = sorted(
        {t for t in (priv_epic_names | priv_card_uids | unique_priv_cids) if t},
        key=len,
        reverse=True,
    )
    token_re = (
        re.compile(r"(?<![A-Za-z0-9_/-])(?:" + "|".join(re.escape(t) for t in token_alts) + r")(?![A-Za-z0-9_/-])")
        if token_alts
        else None
    )
    return {
        "priv_epic_names": priv_epic_names,
        "priv_card_uids": priv_card_uids,
        "priv_card_ids": priv_card_ids,
        "unique_priv_cids": unique_priv_cids,
        "priv_rel_paths": priv_rel_paths,
        "token_re": token_re,
    }


def _path_matches_private_scope(raw_path: Any, scope: dict[str, Any]) -> bool:
    p_str = str(raw_path or "").strip().replace("\\", "/")
    if not p_str:
        return False
    p_norm = p_str.lstrip("/")
    while p_norm.startswith("./"):
        p_norm = p_norm[2:]
    p_norm = p_norm.rstrip("/")
    for rel_p in scope.get("priv_rel_paths") or ():
        rel_norm = str(rel_p).strip().replace("\\", "/").lstrip("/")
        while rel_norm.startswith("./"):
            rel_norm = rel_norm[2:]
        rel_norm = rel_norm.rstrip("/")
        if rel_norm and (p_norm == rel_norm or p_norm.startswith(rel_norm + "/")):
            return True
    parts = {seg for seg in p_norm.split("/") if seg}
    if parts & (scope.get("priv_epic_names") or set()):
        return True
    tok_re = scope.get("token_re")
    if tok_re is not None and tok_re.search(p_str):
        return True
    return False


def is_board_record_private(row: Any, scope: dict[str, Any]) -> bool:
    """Return True if a board presence/message/reservation/archive record touches private scope."""
    if not isinstance(row, dict):
        return False
    priv_epics: set[str] = scope.get("priv_epic_names") or set()
    priv_uids: set[str] = scope.get("priv_card_uids") or set()
    priv_cids: set[str] = scope.get("priv_card_ids") or set()
    tok_re = scope.get("token_re")

    epic_vals = [
        str(row.get(k) or "").strip()
        for k in ("epic", "from_epic", "to_epic", "epic_id")
    ]
    non_empty_epics = [ev for ev in epic_vals if ev]
    if any(ev in priv_epics for ev in non_empty_epics):
        return True

    for ck in ("card", "last_card", "card_id"):
        cv = str(row.get(ck) or "").strip()
        if not cv:
            continue
        if cv in priv_uids:
            return True
        if "/" in cv:
            c_ep, _ = cv.split("/", 1)
            if c_ep in priv_epics:
                return True
        elif non_empty_epics:
            if any(f"{ev}/{cv}" in priv_uids for ev in non_empty_epics):
                return True
        elif cv in priv_cids:
            return True

    for pk in ("owns_paths", "paths"):
        pval = row.get(pk)
        if isinstance(pval, (list, tuple)):
            if any(_path_matches_private_scope(p, scope) for p in pval):
                return True
        elif isinstance(pval, str) and _path_matches_private_scope(pval, scope):
            return True
    for spk in ("path", "resource", "file", "key"):
        if _path_matches_private_scope(row.get(spk), scope):
            return True

    for tk in ("message", "note", "reason", "resume_message", "summary", "title", "preview"):
        tv = str(row.get(tk) or "")
        if not tv:
            continue
        if tok_re is not None and tok_re.search(tv):
            return True
        for rel_p in scope.get("priv_rel_paths") or ():
            if rel_p and rel_p in tv:
                return True
    return False


def sanitize_archive_entry_for_private(
    repo_root: Path | str,
    arc: Any,
    scope: dict[str, Any],
) -> dict[str, Any] | None:
    """Return a sanitized archive metadata dict for ``exclude_private``, or ``None`` if purely private.

    Purely-private archives (private ``epic`` bucket, all-private ``epics`` list, or zero public
    messages in the underlying archive chunk) are dropped (returns ``None``). Mixed archives keep
    public visibility while stripping private epic names, redacting private reasons, and replacing
    any private preview with the last public message preview (or empty string).
    """
    if not isinstance(arc, dict):
        return None
    priv_epics: set[str] = scope.get("priv_epic_names") or set()
    priv_uids: set[str] = scope.get("priv_card_uids") or set()
    priv_cids: set[str] = scope.get("priv_card_ids") or set()
    priv_rel_paths: set[str] = scope.get("priv_rel_paths") or set()
    has_private_scope = bool(
        priv_epics or priv_uids or priv_cids or priv_rel_paths or scope.get("token_re") is not None
    )

    bucket = str(arc.get("epic") or "").strip()
    if bucket and bucket in priv_epics:
        return None

    raw_epics = arc.get("epics")
    epics_list = [str(e or "").strip() for e in raw_epics if str(e or "").strip()] if isinstance(raw_epics, (list, tuple)) else []
    if epics_list and all(e in priv_epics for e in epics_list):
        return None

    # Inspect the archive chunk file when private epics/cards exist so purely-private archives
    # (e.g. private card inside a public epic) are dropped and mixed previews are replaced cleanly.
    public_msgs: list[dict[str, Any]] | None = None
    total_chunk_msgs = 0
    if has_private_scope:
        rel_file = str(arc.get("file") or "").strip()
        if rel_file:
            try:
                import cns_board as _eos_board

                bdir = _eos_board.board_dir(Path(repo_root).expanduser().resolve()).resolve()
                apath = (bdir / rel_file).resolve()
                if apath.is_relative_to(bdir) and not apath.is_symlink() and apath.is_file():
                    raw_msgs = _eos_board._read_messages_readonly(apath)
                    total_chunk_msgs = len(raw_msgs)
                    public_msgs = [m for m in raw_msgs if not is_board_record_private(m, scope)]
                    if total_chunk_msgs > 0 and not public_msgs:
                        return None
            except Exception:  # noqa: BLE001
                public_msgs = None

    cleaned = dict(arc)
    if isinstance(raw_epics, (list, tuple)):
        cleaned["epics"] = [e for e in epics_list if e not in priv_epics]
    if cleaned.get("reason") and is_board_record_private({"message": cleaned.get("reason")}, scope):
        cleaned["reason"] = "[redacted private archive reason]"
    if cleaned.get("archived_by") and is_board_record_private({"message": cleaned.get("archived_by")}, scope):
        cleaned["archived_by"] = "[redacted]"

    # Determine whether preview is private via explicit preview_epic/preview_card, text match, or chunk check
    preview_probe = {
        "epic": cleaned.get("preview_epic") or (bucket if bucket != "general" else ""),
        "card": cleaned.get("preview_card") or "",
        "preview": cleaned.get("preview") or "",
    }
    preview_is_private = is_board_record_private(preview_probe, scope)
    if public_msgs is not None:
        if len(public_msgs) != total_chunk_msgs:
            cleaned["count"] = len(public_msgs)
            if public_msgs:
                last_pub = public_msgs[-1]
                cleaned["preview"] = str(last_pub.get("message") or "")[:140]
                cleaned["preview_epic"] = str(last_pub.get("epic") or "")
                cleaned["preview_card"] = str(last_pub.get("card") or "")
                cleaned["agents"] = sorted(
                    {str(m.get("from_agent") or "").strip() for m in public_msgs if m.get("from_agent")}
                )[:12]
                cleaned["first_ts"] = str(public_msgs[0].get("ts") or "")
                cleaned["last_ts"] = str(last_pub.get("ts") or "")
            else:
                cleaned["preview"] = ""
                cleaned["preview_epic"] = ""
                cleaned["preview_card"] = ""
                cleaned["agents"] = []
                cleaned["first_ts"] = ""
                cleaned["last_ts"] = ""
        elif preview_is_private:
            cleaned["preview"] = ""
            cleaned["preview_epic"] = ""
            cleaned["preview_card"] = ""
    elif preview_is_private:
        cleaned["preview"] = ""
        cleaned["preview_epic"] = ""
        cleaned["preview_card"] = ""
    return cleaned


def filter_board_records_for_private(
    repo_root: Path | str,
    records: list[dict[str, Any]],
    *,
    config_path: Path | None = None,
    extra_streams_path: Path | None = None,
    scope: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Filter a list of board messages, search hits, or archive metadata dicts for ``exclude_private``."""
    eff_scope = scope if scope is not None else collect_private_board_scope(
        repo_root,
        config_path=config_path,
        extra_streams_path=extra_streams_path,
    )
    return [r for r in records if not is_board_record_private(r, eff_scope)]


def redact_board_snapshot_for_private(
    repo_root: Path | str,
    board_snap: dict[str, Any],
    *,
    config_path: Path | None = None,
    extra_streams_path: Path | None = None,
) -> dict[str, Any]:
    """Redact private epic and private card activity from a board snapshot."""
    if not isinstance(board_snap, dict):
        return board_snap
    scope = collect_private_board_scope(
        repo_root,
        config_path=config_path,
        extra_streams_path=extra_streams_path,
    )
    redacted = dict(board_snap)
    for bkey in ("presence", "recently_completed", "reservations", "human_attention_items", "moderation_queue"):
        rows_b = redacted.get(bkey)
        if isinstance(rows_b, list):
            redacted[bkey] = [
                row for row in rows_b
                if not is_board_record_private(row, scope)
            ]
    if isinstance(redacted.get("moderation_queue"), list):
        redacted["moderation_queue_count"] = sum(
            1 for row in redacted["moderation_queue"]
            if isinstance(row, dict)
            and str(row.get("approval_state") or "pending_moderation").strip().lower() == "pending_moderation"
        )
    if isinstance(redacted.get("human_attention_items"), list):
        redacted["unread_human_count"] = sum(
            1 for row in redacted["human_attention_items"]
            if isinstance(row, dict)
            and (bool(row.get("unread")) if "unread" in row else not bool(row.get("read", False)))
        )
    if isinstance(redacted.get("presence"), list):
        redacted["active_count"] = sum(
            1 for row in redacted["presence"]
            if isinstance(row, dict)
            and bool(row.get("is_active", row.get("status") in ("active", "paused")))
        )
    ctrl_b = redacted.get("control")
    if isinstance(ctrl_b, dict):
        ctrl_copy = dict(ctrl_b)
        if ctrl_copy.get("reason") and is_board_record_private({"message": ctrl_copy.get("reason")}, scope):
            ctrl_copy["reason"] = "[redacted private pause reason]"
        if ctrl_copy.get("resume_message") and is_board_record_private({"message": ctrl_copy.get("resume_message")}, scope):
            ctrl_copy["resume_message"] = "[redacted private resume message]"
        if ctrl_copy.get("paused_by") and is_board_record_private({"message": ctrl_copy.get("paused_by")}, scope):
            ctrl_copy["paused_by"] = "[redacted]"
        if ctrl_copy.get("resumed_by") and is_board_record_private({"message": ctrl_copy.get("resumed_by")}, scope):
            ctrl_copy["resumed_by"] = "[redacted]"
        raw_ck = ctrl_copy.get("checkins")
        if isinstance(raw_ck, dict):
            ctrl_copy["checkins"] = {
                k: v for k, v in raw_ck.items()
                if isinstance(v, dict)
                and not is_board_record_private(v, scope)
                and not is_board_record_private({"message": str(k)}, scope)
            }
        redacted["control"] = ctrl_copy
    top_ck = redacted.get("checkins")
    if isinstance(top_ck, dict):
        redacted["checkins"] = {
            k: v for k, v in top_ck.items()
            if isinstance(v, dict)
            and not is_board_record_private(v, scope)
            and not is_board_record_private({"message": str(k)}, scope)
        }
    msgs_b = redacted.get("messages")
    if isinstance(msgs_b, list):
        kept_msgs = [row for row in msgs_b if not is_board_record_private(row, scope)]
        removed_msgs = len(msgs_b) - len(kept_msgs)
        redacted["messages"] = kept_msgs
        if removed_msgs > 0 and isinstance(redacted.get("total_messages"), int):
            redacted["total_messages"] = max(len(kept_msgs), redacted["total_messages"] - removed_msgs)
    arcs_b = redacted.get("archives")
    if isinstance(arcs_b, list):
        kept_arcs: list[Any] = []
        removed_arc_msgs = 0
        for row in arcs_b:
            orig_cnt = int(row.get("count") or 0) if isinstance(row, dict) else 0
            sanitized_arc = sanitize_archive_entry_for_private(repo_root, row, scope)
            if sanitized_arc is None:
                removed_arc_msgs += orig_cnt
                continue
            new_cnt = int(sanitized_arc.get("count") or 0)
            if orig_cnt > new_cnt:
                removed_arc_msgs += (orig_cnt - new_cnt)
            kept_arcs.append(sanitized_arc)
        redacted["archives"] = kept_arcs
        if removed_arc_msgs > 0 and isinstance(redacted.get("archived_messages_count"), int):
            redacted["archived_messages_count"] = max(0, redacted["archived_messages_count"] - removed_arc_msgs)
    return redacted


def _repo_rel_evidence_candidate(epic_obj: Any, repo_root: Path | None, candidate: str) -> str | None:
    if repo_root is None:
        return None
    try:
        cand_ep = (epic_obj.root / candidate).resolve()
        if cand_ep.is_relative_to(repo_root.resolve()):
            return cand_ep.relative_to(repo_root.resolve()).as_posix()
    except Exception:  # noqa: BLE001
        pass
    return None


def _is_git_untracked_or_ignored(repo_root: Path, rel_paths: list[str]) -> bool:
    """Return True if none of ``rel_paths`` is tracked in git index (or any is gitignored)."""
    import subprocess

    cands = [p for p in rel_paths if p]
    if not cands:
        return False
    if any(_is_gitignored(repo_root, p) for p in cands):
        return True
    try:
        git_dir_chk = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if git_dir_chk.returncode != 0 or git_dir_chk.stdout.strip().lower() != "true":
            return False
        for rel_p in cands:
            ls_proc = subprocess.run(
                ["git", "-C", str(repo_root), "ls-files", "--error-unmatch", "--", rel_p],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )
            if ls_proc.returncode == 0:
                return False
        return True
    except Exception:  # noqa: BLE001
        return False


def _legacy_evidence_path_aliases(candidate: str) -> list[str]:
    """Return canonical SwarmCNS path aliases for legacy EOS evidence references in historical epics."""
    norm = candidate.replace("\\", "/")
    aliases: list[str] = []

    def _add(val: str) -> None:
        if val and val != norm and val not in aliases:
            aliases.append(val)

    # Exact historical top-level renames
    exact_map = {
        "specs/EOS_HOME.md": "specs/CNS_HOME.md",
        "framework/EOS_ASSISTANT_KNOWLEDGE.md": "framework/CNS_ASSISTANT_KNOWLEDGE.md",
        "framework/site_assets/eos-widget.js": "framework/site_assets/cns-widget.js",
        "scripts/check_eos_invariants.py": "scripts/check_cns_invariants.py",
        "scripts/export_eos_tables_to_lean.py": "scripts/export_cns_tables_to_lean.py",
        "formal/lean/EOSFormal.lean": "formal/lean/CnsFormal.lean",
        "eos/eos_repo_config.yaml": "cns/cns_repo_config.yaml",
        "eos/cns_repo_config.yaml": "cns/cns_repo_config.yaml",
    }
    if norm in exact_map:
        _add(exact_map[norm])

    # Prefix/pattern renames across framework/, instructions/, formal/, tests/, examples/, plugins/, actions/
    replacements = [
        (r"^framework/eos_templates/constitution/EOS_AI_CONSTITUTION\.md$", "framework/cns_templates/constitution/CNS_AI_CONSTITUTION.md"),
        (r"^framework/eos_templates/constitution/eos_ai_constitution\.yaml$", "framework/cns_templates/constitution/cns_ai_constitution.yaml"),
        (r"^framework/eos_templates/", "framework/cns_templates/"),
        (r"^framework/eos_([a-z0-9_]+\.py)$", r"framework/cns_\1"),
        (r"^instructions/EOS_([A-Z0-9_]+\.md)$", r"instructions/CNS_\1"),
        (r"^examples/ci/eos-([a-z0-9_.-]+)$", r"examples/ci/cns-\1"),
        (r"^tests/test_eos_([a-z0-9_]+\.py)$", r"tests/test_cns_\1"),
        (r"^formal/lean/EOSFormal/", "formal/lean/CnsFormal/"),
        (r"^formal/tla/EOS([A-Za-z0-9_.-]+)$", r"formal/tla/Cns\1"),
        (r"^eos_pkg/", "swarmcns_pkg/"),
        (r"^actions/eos-proof-check/", "actions/cns-proof-check/"),
        (r"^plugins/antigravity-eos/", "plugins/antigravity-swarmcns/"),
        (r"^plugins/claude-eos/", "plugins/claude-swarmcns/"),
        (r"^plugins/hermes-eos/", "plugins/hermes-swarmcns/"),
        (r"^_eos/", "_cns/"),
        (r"^_cns/", "_eos/"),
    ]
    for pat, repl in replacements:
        cand = re.sub(pat, repl, norm)
        _add(cand)
    return aliases


def _check_card_evidence(
    epic_mod: Any,
    epic_obj: Any,
    card: Any,
    *,
    tracked_only: bool = False,
    repo_root: Path | None = None,
    ignored_paths: set[str] | None = None,
    require_hashes: bool = False,
    require_committed_receipts: bool = False,
    unhashed_out: list[str] | None = None,
    epic_closed: bool | None = None,
) -> tuple[bool, list[str]]:
    evidence_refs = card.lst("evidence")
    if not evidence_refs:
        return (False, [])
    reasons: list[str] = []
    recorded_map = card.meta.get("evidence_hashes") if isinstance(getattr(card, "meta", None), dict) else None
    recorded_hashes: dict[str, str] = (
        {str(k): str(v) for k, v in recorded_map.items() if k is not None and v is not None}
        if isinstance(recorded_map, dict)
        else {}
    )
    is_done_card = getattr(card, "status", "") == "done"
    closed_flag = _is_epic_closed(epic_obj) if epic_closed is None else bool(epic_closed)
    epic_root_resolved = epic_obj.root.resolve()
    verify_receipt_refs: list[str] = []
    present_verify_receipts: list[str] = []
    ignored_verify_receipts: list[str] = []
    untracked_verify_receipts: list[str] = []

    def _verify_hash(raw_ref: str, cand_token: str, resolved_path: Path) -> None:
        if not is_done_card:
            return
        # On explicitly closed/complete epics, epic-local artifacts (evidence/, snapshots/, specs/)
        # stay hash-locked forever, while shared living repo files outside the epic (e.g. README.md,
        # CHANGELOG.md, src/) are allowed to evolve in later epics without breaking CI.
        try:
            is_epic_local = resolved_path.resolve().is_relative_to(epic_root_resolved)
        except Exception:  # noqa: BLE001
            is_epic_local = False
        if closed_flag and not is_epic_local:
            return
        expected_raw = recorded_hashes.get(cand_token) or recorded_hashes.get(raw_ref)
        if expected_raw is None:
            msg = f"unhashed legacy evidence path: {cand_token}"
            if unhashed_out is not None:
                unhashed_out.append(cand_token)
            if require_hashes:
                reasons.append(msg)
            return
        try:
            actual_raw = epic_mod.hash_evidence_target(resolved_path)
            norm_expected = epic_mod.normalize_evidence_digest(expected_raw)
            norm_actual = epic_mod.normalize_evidence_digest(actual_raw)
        except Exception as exc:  # noqa: BLE001
            reasons.append(f"unreadable evidence path: {cand_token} ({exc})")
            return
        if norm_actual != norm_expected:
            reasons.append(
                f"modified evidence file (hash mismatch): {cand_token} "
                f"(recorded {norm_expected[:12]}, current {norm_actual[:12]})"
            )

    for ref in evidence_refs:
        raw = ref.strip()
        candidate = _evidence_candidate_token(raw)
        if candidate is None:
            continue
        is_verify_log = bool(_VERIFY_RECEIPT_NAME_RE.match(Path(candidate).name))
        if is_verify_log:
            verify_receipt_refs.append(candidate)
        # External user-config paths (e.g. ~/.gemini/...) are outside the repo; skip in CI tracked-only mode.
        cand_path = Path(candidate).expanduser()
        if cand_path.is_absolute():
            if tracked_only:
                continue
            if not cand_path.exists():
                reasons.append(f"missing evidence path: {candidate}")
            else:
                _verify_hash(raw, candidate, cand_path)
            continue
        checks = [
            epic_obj.root / candidate,
            epic_obj.root / "specs" / candidate,
            epic_obj.root / "evidence" / candidate,
        ]
        if repo_root is not None:
            checks.append(repo_root / candidate)
        else:
            checks.append(epic_obj.resolve_stored(candidate))
        found_path: Path | None = next((p for p in checks if p.exists()), None)
        if found_path is None and repo_root is not None:
            fallback_p = epic_obj.resolve_stored(candidate)
            if fallback_p.exists():
                found_path = fallback_p
        if found_path is None:
            for alias_cand in _legacy_evidence_path_aliases(candidate):
                alias_checks = [
                    epic_obj.root / alias_cand,
                    epic_obj.root / "specs" / alias_cand,
                    epic_obj.root / "evidence" / alias_cand,
                ]
                if repo_root is not None:
                    alias_checks.append(repo_root / alias_cand)
                else:
                    alias_checks.append(epic_obj.resolve_stored(alias_cand))
                alias_found = next((p for p in alias_checks if p.exists()), None)
                if alias_found is not None:
                    found_path = alias_found
                    break
        if found_path is None:
            if tracked_only and repo_root is not None:
                repo_rel_cand = _repo_rel_evidence_candidate(epic_obj, repo_root, candidate)
                if ignored_paths is not None:
                    is_ignored = candidate in ignored_paths or (repo_rel_cand is not None and repo_rel_cand in ignored_paths)
                else:
                    is_ignored = _is_gitignored(repo_root, candidate) or (
                        repo_rel_cand is not None and _is_gitignored(repo_root, repo_rel_cand)
                    )
                if is_ignored:
                    if is_verify_log:
                        ignored_verify_receipts.append(candidate)
                    continue
            hint = ""
            if candidate.endswith(".py"):
                pkg_init = candidate[:-3] + "/__init__.py"
                if any((base / pkg_init).exists() for base in (epic_obj.root, epic_obj.resolve_stored("."))):
                    hint = f" (package split? found {pkg_init})"
            reasons.append(f"missing evidence path: {candidate}{hint}")
        else:
            if is_verify_log:
                present_verify_receipts.append(candidate)
                if require_committed_receipts and repo_root is not None:
                    rel_cands: list[str] = []
                    try:
                        res_f = found_path.resolve()
                        res_r = repo_root.resolve()
                        if res_f.is_relative_to(res_r):
                            rel_cands.append(res_f.relative_to(res_r).as_posix())
                    except Exception:  # noqa: BLE001
                        pass
                    if candidate not in rel_cands:
                        rel_cands.append(candidate)
                    if _is_git_untracked_or_ignored(repo_root, rel_cands):
                        untracked_verify_receipts.append(candidate)
            _verify_hash(raw, candidate, found_path)

    if is_done_card and (require_hashes or require_committed_receipts) and verify_receipt_refs:
        if tracked_only and ignored_verify_receipts and not present_verify_receipts:
            reasons.append(
                f"gitignored/untracked verification receipt(s) absent in tracked-only mode: "
                f"{', '.join(ignored_verify_receipts)}"
            )
        elif (
            require_committed_receipts
            and untracked_verify_receipts
            and len(untracked_verify_receipts) == len(present_verify_receipts)
            and not ignored_verify_receipts
        ):
            reasons.append(
                f"uncommitted/gitignored verification receipt(s) require committed proof: "
                f"{', '.join(untracked_verify_receipts)}"
            )
    return bool(reasons), reasons


def _compute_dag_layout(
    nodes: list[dict[str, Any]],
    edges: list[dict[str, Any]],
) -> None:
    """Annotate DAG nodes in place with topological ``depth`` and ``critical_path``."""
    by_uid = {n["uid"]: n for n in nodes}
    dep_edges = [
        e for e in edges
        if e["rel"] in ("depends_on", "moved_to")
        and e["from"] in by_uid
        and e["to"] in by_uid
        and e["from"] != e["to"]
    ]

    # Edge convention in EOS: card A depends_on B -> B must finish before A.
    # For left-to-right flow, prereq (to) -> dependent (from).
    prereqs: dict[str, list[str]] = collections.defaultdict(list)
    dependents: dict[str, list[str]] = collections.defaultdict(list)
    for e in dep_edges:
        prereq = e["to"]
        dep = e["from"]
        prereqs[dep].append(prereq)
        dependents[prereq].append(dep)

    for n in nodes:
        uid = n["uid"]
        n["in_degree"] = len(prereqs.get(uid, []))
        n["out_degree"] = len(dependents.get(uid, []))
        n["depth"] = 0
        n["critical_path"] = False

    # Kahn topological order (cycle-safe)
    indeg = {uid: len(prereqs.get(uid, [])) for uid in by_uid}
    q: collections.deque[str] = collections.deque(sorted(uid for uid, d in indeg.items() if d == 0))
    order: list[str] = []
    while q:
        u = q.popleft()
        order.append(u)
        for v in dependents.get(u, []):
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)

    for u in order:
        p_list = prereqs.get(u, [])
        if p_list:
            by_uid[u]["depth"] = max(by_uid[p]["depth"] + 1 for p in p_list)

    # Longest open path per epic -> critical_path
    open_set = {
        uid for uid, n in by_uid.items()
        if n.get("status") in ("todo", "in_progress", "blocked")
    }
    by_epic: dict[str, list[str]] = collections.defaultdict(list)
    for uid in order:
        if uid in open_set:
            by_epic[by_uid[uid]["epic_id"]].append(uid)

    for _epic_id, epic_uids in by_epic.items():
        if not epic_uids:
            continue
        epic_set = set(epic_uids)
        best_len: dict[str, int] = {}
        best_prev: dict[str, str | None] = {}
        for uid in epic_uids:
            open_ps = [p for p in prereqs.get(uid, []) if p in epic_set]
            if not open_ps:
                best_len[uid] = 1
                best_prev[uid] = None
            else:
                winner = max(open_ps, key=lambda p: best_len.get(p, 0))
                best_len[uid] = best_len[winner] + 1
                best_prev[uid] = winner
        end_uid = max(epic_uids, key=lambda u: best_len[u])
        if best_len[end_uid] >= 2 or len(epic_uids) == 1:
            cur: str | None = end_uid
            while cur is not None:
                by_uid[cur]["critical_path"] = True
                cur = best_prev.get(cur)


def _load_knowledge_index(
    stream_cfg: dict[str, Any],
    repo_root: Path,
    stream_id: str,
    is_private: bool,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """Read optional ``knowledge.py`` sharded inventory (``CURRENT.json``)."""
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    stale: list[dict[str, Any]] = []
    errors: list[str] = []

    raw_path = str(stream_cfg.get("path") or "").strip()
    if not raw_path:
        return nodes, edges, stale, errors
    base = (repo_root / raw_path).resolve()
    manifest_path = base / "CURRENT.json" if base.is_dir() else base
    if not manifest_path.is_file():
        return nodes, edges, stale, errors

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"knowledge index {manifest_path}: {exc}")
        return nodes, edges, stale, errors

    inv_dir = manifest_path.parent
    max_nodes = int(stream_cfg.get("max_nodes", 400))
    for shard in manifest.get("shards", []):
        shard_rel = shard.get("path", "")
        shard_file = (inv_dir / shard_rel).resolve()
        if not shard_file.is_file():
            errors.append(f"knowledge shard missing: {shard_rel}")
            continue
        if "/nodes-" in shard_rel or shard_file.name.startswith("nodes-"):
            for line in shard_file.read_text(encoding="utf-8", errors="replace").splitlines():
                if not line.strip() or len(nodes) >= max_nodes:
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                nid = f"kg/{stream_id}/{row.get('id', '')}"
                label = row.get("name") or row.get("path") or row.get("id") or nid
                nodes.append({
                    "id": nid,
                    "label": str(label),
                    "kind": str(row.get("kind") or "knowledge"),
                    "stream_id": stream_id,
                    "status": str(row.get("coverage") or "indexed"),
                    "tags": [str(row.get("declaration_kind"))] if row.get("declaration_kind") else [],
                    "path": str((repo_root / row["path"]).resolve()) if row.get("path") else "",
                    "rel_path": str(row.get("path") or ""),
                    "stale": False,
                    "summary": f"{row.get('kind', 'node')} ({row.get('coverage', 'indexed')})",
                    "private": is_private,
                })
        elif "/edges-" in shard_rel or shard_file.name.startswith("edges-"):
            for line in shard_file.read_text(encoding="utf-8", errors="replace").splitlines():
                if not line.strip() or len(edges) >= max_nodes * 2:
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                edges.append({
                    "from": f"kg/{stream_id}/{row.get('from', '')}",
                    "to": f"kg/{stream_id}/ref/{row.get('target_text', '')}",
                    "rel": str(row.get("rel") or "reference"),
                })
    return nodes, edges, stale, errors


def is_reassign_target_stream(stream: dict[str, Any] | Any) -> bool:
    """Return True iff ``stream`` is eligible as a custom-stream deletion reassign target.

    Built-in ``inbox`` and any ``triage_inbox`` stream are strictly excluded so
    custom-stream card deletion can never move coding cards into quarantine.
    """
    if not isinstance(stream, dict):
        return False
    sid = str(stream.get("id") or "").strip().lower()
    kind = str(stream.get("kind") or "").strip().lower()
    if sid == "inbox" or kind == "triage_inbox":
        return False
    return kind in EPIC_BACKED_REASSIGN_STREAM_KINDS


def eligible_reassign_target_streams(
    streams_list: list[dict[str, Any]],
    *,
    source_stream_id: str | None = None,
) -> list[dict[str, Any]]:
    """Return epic-backed streams eligible as reassign targets, excluding ``inbox``/``triage_inbox``."""
    src_id = str(source_stream_id or "").strip()
    targets = [
        s for s in streams_list
        if isinstance(s, dict)
        and str(s.get("id") or "").strip() != src_id
        and is_reassign_target_stream(s)
    ]
    targets.sort(key=lambda s: (0 if str(s.get("id") or "") == "epics" else 1))
    return targets


def _resolve_triage_inbox_rel_path(root: Path) -> str:
    """Resolve relative repository path for the built-in ``triage_inbox`` stream."""
    try:
        import cns_intake as _eos_intake
        inbox_dir = _eos_intake.resolve_triage_inbox_epic_dir(root)
        return _rel_display(inbox_dir, root)
    except Exception:
        return ".eos-local/streams/inbox"


def _ensure_builtin_inbox_stream_first(
    configured_streams: list[dict[str, Any]],
    root: Path,
) -> list[dict[str, Any]]:
    """Pin built-in quarantined ``inbox`` (``kind: triage_inbox``) at index 0 (Stream #1)."""
    inbox_entry: dict[str, Any] | None = None
    others: list[dict[str, Any]] = []
    for item in configured_streams:
        if not isinstance(item, dict):
            continue
        sid = str(item.get("id") or "").strip().lower()
        kind = str(item.get("kind") or "").strip().lower()
        if (sid == "inbox" or kind == "triage_inbox") and inbox_entry is None:
            norm = dict(item)
            norm["id"] = sid or "inbox"
            norm["title"] = str(item.get("title") or item.get("name") or "Inbox")
            norm["name"] = norm["title"]
            norm["kind"] = "triage_inbox"
            norm["category"] = "inbox"
            norm["color"] = str(item.get("color") or STREAM_PALETTE["inbox"])
            norm["path"] = str(item.get("path") or _resolve_triage_inbox_rel_path(root))
            norm["private"] = bool(item.get("private", True))
            norm["custom"] = False
            norm["deletable"] = False
            norm["auto_dispatch"] = False
            inbox_entry = norm
        else:
            others.append(item)

    if inbox_entry is None:
        inbox_entry = {
            "id": "inbox",
            "title": "Inbox",
            "name": "Inbox",
            "kind": "triage_inbox",
            "category": "inbox",
            "color": STREAM_PALETTE["inbox"],
            "path": _resolve_triage_inbox_rel_path(root),
            "private": True,
            "custom": False,
            "deletable": False,
            "auto_dispatch": False,
            "description": "Quarantined untrusted intake drops awaiting human triage.",
            "_builtin_synthetic": True,
        }
    return [inbox_entry, *others]


def _resolve_configured_streams(
    root: Path,
    *,
    config_path: Path | None = None,
    extra_streams_path: Path | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Load streams config and merge auto-discovered streams when enabled."""
    cfg = cns_config.load_streams_config(
        base_config_path=config_path,
        extra_config_path=extra_streams_path,
        repo_root=root,
    )
    configured_streams: list[dict[str, Any]] = list(cfg.get("streams") or [])
    configured_streams = _ensure_builtin_inbox_stream_first(configured_streams, root.resolve())
    auto_discover = cfg.get("auto_discover")
    has_primary = bool(cfg.get("has_primary_streams", any(not s.get("_builtin_synthetic") for s in configured_streams)))
    if auto_discover is True or (auto_discover is not False and not has_primary):
        claimed = _collect_claimed_epic_dirs(configured_streams, root.resolve())
        discovered = _auto_discover_streams(root, exclude_dirs=claimed)
        existing_paths = {str(s.get("path") or "").strip("/") for s in configured_streams if s.get("path")}
        existing_ids = {str(s.get("id") or "").strip() for s in configured_streams}
        for ds in discovered:
            dpath = str(ds.get("path") or "").strip("/")
            if ds["id"] in existing_ids or (dpath and dpath in existing_paths):
                continue
            configured_streams.append(ds)
    return cfg, configured_streams


def collect_repo_snapshot(
    repo_root: Path | str,
    *,
    config_path: Path | None = None,
    extra_streams_path: Path | None = None,
    exclude_private: bool = False,
    tracked_only: bool = False,
    epic_mod: Any | None = None,
    today: date | None = None,
    lite: bool = False,
    include_post_upgrade_notice: bool = True,
) -> dict[str, Any]:
    """Scan all configured or auto-discovered EOS streams and return a unified snapshot.

    ``include_post_upgrade_notice=False`` skips the (potentially slow) synchronous
    post-upgrade hygiene scan; long-lived servers such as ``site serve`` compute it
    off the request path and expose it via ``GET /api/doctor/notice``.
    """
    if epic_mod is None:
        import epic as epic_mod  # local import avoids circular startup import

    with _snapshot_scoped_caches(epic_mod):
        return _collect_repo_snapshot_impl(
            repo_root,
            config_path=config_path,
            extra_streams_path=extra_streams_path,
            exclude_private=exclude_private,
            tracked_only=tracked_only,
            epic_mod=epic_mod,
            today=today,
            lite=lite,
            include_post_upgrade_notice=include_post_upgrade_notice,
        )


def _collect_repo_snapshot_impl(
    repo_root: Path | str,
    *,
    config_path: Path | None = None,
    extra_streams_path: Path | None = None,
    exclude_private: bool = False,
    tracked_only: bool = False,
    epic_mod: Any,
    today: date | None = None,
    lite: bool = False,
    include_post_upgrade_notice: bool = True,
) -> dict[str, Any]:

    root = Path(repo_root).expanduser().resolve()
    today_date = today or date.today()
    cfg, configured_streams = _resolve_configured_streams(
        root,
        config_path=config_path,
        extra_streams_path=extra_streams_path,
    )
    import cns_security as _eos_security
    import cns_privacy as _eos_priv

    repo_full_cfg = cns_config.load_repo_config(config_path, repo_root=root)
    privacy_policy = _eos_priv.load_privacy_policy(root)
    team_cfg = cns_config.load_team_config(repo_full_cfg)
    local_identity = cns_config.resolve_local_identity(root, repo_full_cfg)
    local_handle = str(local_identity.get("handle") or "").strip()

    today_str = today_date.isoformat()
    cfg_sig = json.dumps(
        {
            "local_handle": local_handle,
            "team": repo_full_cfg.get("team") if isinstance(repo_full_cfg, dict) else None,
            "privacy_policy": privacy_policy,
        },
        sort_keys=True,
        default=str,
    )
    cfg_for_mods = repo_full_cfg if repo_full_cfg else None
    try:
        snapshot_card_ref_re = cns_config.card_id_ref_re(
            repo_root=root,
            config=cfg_for_mods,
            include_modules=True,
            include_local=not exclude_private,
        )
    except Exception:
        snapshot_card_ref_re = CARD_ID_REF_RE
    try:
        snapshot_mod_hooks = cns_config.module_hooks(repo_root=root, config=cfg_for_mods)
    except Exception:  # noqa: BLE001
        snapshot_mod_hooks = []

    custom_storage_bases = (
        (root / "specs" / "STREAMS").resolve(),
        (root / ".cns-local" / "streams").resolve(),
        (root / ".eos-local" / "streams").resolve(),
    )
    priv_stream_fast_path = (
        getattr(getattr(_eos_priv, "is_epic_in_private_stream", None), "__module__", "") == "cns_privacy"
        and hasattr(_eos_priv, "_load_all_configured_streams")
        and hasattr(_eos_priv, "_stream_paths")
        and hasattr(_eos_priv, "DEFAULT_PRIVATE_STORAGE_ROOT")
    )
    priv_stream_targets: list[tuple[Path, tuple[int, int], bool]] = []
    priv_storage_bases: tuple[Path, ...] = ()
    if priv_stream_fast_path:
        for ps in _eos_priv._load_all_configured_streams(root):
            ps_priv = bool(ps.get("private", False))
            for rel_p in _eos_priv._stream_paths(ps, root):
                try:
                    t_res = (root / rel_p).resolve()
                except OSError:
                    continue
                priv_stream_targets.append((t_res, (len(t_res.parts), 1 if ps_priv else 0), ps_priv))
        priv_root_rel = str(privacy_policy.get("private_storage_root") or _eos_priv.DEFAULT_PRIVATE_STORAGE_ROOT)
        priv_storage_bases = tuple(
            b.resolve()
            for b in (
                root / ".cns-local" / "streams",
                root / ".eos-local" / "streams",
                root / priv_root_rel,
                root / "internal" / "founder-private",
            )
        )

    streams_out: list[dict[str, Any]] = []
    epics_out: list[dict[str, Any]] = []
    items_out: list[dict[str, Any]] = []
    decisions_out: list[dict[str, Any]] = []
    dag_nodes: list[dict[str, Any]] = []
    dag_edges: list[dict[str, Any]] = []
    kg_nodes: dict[str, dict[str, Any]] = {}
    kg_edges: list[dict[str, Any]] = []
    stale_evidence_out: list[dict[str, Any]] = []
    awaiting_owner_out: list[dict[str, Any]] = []
    overdue_ledger_out: list[dict[str, Any]] = []
    owner_inbox_out: list[dict[str, Any]] = []
    chronology_static_out: list[dict[str, Any]] = []
    parse_errors: list[str] = []

    seen_epic_dirs: set[Path] = set()
    claimed_epic_dirs: set[Path] = _collect_claimed_epic_dirs(configured_streams, root)
    private_streams_omitted = 0

    def _file_iso_date(path_val: Any) -> str:
        if not path_val:
            return ""
        try:
            st = Path(str(path_val)).stat()
            return datetime.fromtimestamp(st.st_mtime).astimezone().strftime("%Y-%m-%d %H:%M")
        except OSError:
            return ""

    def _norm_sort_date(raw: Any) -> str:
        s = str(raw or "").strip()
        if not s:
            return ""
        m = re.search(r"(\d{4}-\d{2}-\d{2})(?:[T\s]+(\d{1,2}:\d{2}))?", s)
        if m:
            day = m.group(1)
            tm = m.group(2)
            if tm:
                hh, mm = tm.split(":")
                return f"{day} {int(hh):02d}:{mm}"
            return f"{day} 00:00"
        m_dec = re.match(r"^D-(\d{4})(\d{2})(\d{2})-", s)
        if m_dec:
            return f"{m_dec.group(1)}-{m_dec.group(2)}-{m_dec.group(3)} 00:00"
        return ""

    def _fuse_date_and_mtime(declared_raw: Any, path_val: Any) -> str:
        """Prefer declared semantic date, fusing local HH:MM from mtime when on the same day.

        Prevents git-checkout mtimes from making old untouched cards look brand-new, while
        still preserving exact minute ordering for cards/files updated today.
        """
        declared = _norm_sort_date(declared_raw)
        mtime = _file_iso_date(path_val)
        if declared:
            if not declared.endswith(" 00:00"):
                return declared
            if mtime and mtime[:10] == declared[:10]:
                return mtime
            return declared
        return mtime

    def _epic_num(epic_id: str) -> int:
        m = re.search(r"EPIC_(\d+)", str(epic_id or ""), re.IGNORECASE)
        return int(m.group(1)) if m else 0

    def _add_kg_node(node: dict[str, Any]) -> None:
        if not node.get("updated_at"):
            node["updated_at"] = _file_iso_date(node.get("path"))
        kg_nodes.setdefault(node["id"], node)

    def _ingest_epic(
        ep_dir: Path,
        *,
        stream_id: str,
        stream_title: str,
        category: str,
        is_private: bool,
        stream_kind: str = "delivery_epic",
        stream_visibility: str = "public",
    ) -> int:
        resolved = ep_dir if ep_dir.is_absolute() else ep_dir.resolve()
        if resolved in seen_epic_dirs:
            return 0
        seen_epic_dirs.add(resolved)

        ep_meta_dir = cns_config.resolve_epic_meta_dir(resolved)
        has_audit_claims = any(
            ((resolved / m / "audit" / "claims.yaml").is_file() or (resolved / m / "audit" / "AUTHORITY.json").is_file())
            for m in ("_cns", "_eos")
        )
        ep_fp = _epic_fingerprint(resolved, root, today_str)
        ingest_key = (
            str(root),
            str(resolved),
            stream_id,
            stream_title,
            category,
            stream_kind,
            is_private,
            bool(exclude_private),
            lite,
            tracked_only,
            cfg_sig,
        )
        cached_ing = None
        if not has_audit_claims:
            with _STREAM_CACHE_LOCK:
                cached_ing = _EPIC_INGEST_CACHE.get(ingest_key)
        if cached_ing is not None and cached_ing[0] == ep_fp:
            ev_sigs: tuple[tuple[str, tuple[int, int, int] | None], ...] = cached_ing[1]
            if all(_stat_sig(Path(p)) == sig for p, sig in ev_sigs):
                (
                    _fp,
                    _ev,
                    c_count,
                    c_epics,
                    c_items,
                    c_decs,
                    c_dnodes,
                    c_dedges,
                    c_kgnodes,
                    c_kgedges,
                    c_stale,
                    c_await,
                    c_overdue,
                    c_errs,
                    c_inbox,
                    c_chron,
                ) = cached_ing
                epics_out.extend(dict(e) for e in c_epics)
                items_out.extend(dict(it) for it in c_items)
                decisions_out.extend(dict(d) for d in c_decs)
                dag_nodes.extend(dict(dn) for dn in c_dnodes)
                dag_edges.extend(dict(de) for de in c_dedges)
                for kn_id, kn_val in c_kgnodes:
                    kg_nodes.setdefault(kn_id, dict(kn_val))
                kg_edges.extend(dict(ke) for ke in c_kgedges)
                stale_evidence_out.extend(dict(se) for se in c_stale)
                awaiting_owner_out.extend(dict(aw) for aw in c_await)
                overdue_ledger_out.extend(dict(ov) for ov in c_overdue)
                parse_errors.extend(c_errs)
                owner_inbox_out.extend(dict(oi) for oi in c_inbox)
                chronology_static_out.extend(dict(ch) for ch in c_chron)
                return c_count

        snap_idx = (
            len(epics_out),
            len(items_out),
            len(decisions_out),
            len(dag_nodes),
            len(dag_edges),
            len(kg_edges),
            len(stale_evidence_out),
            len(awaiting_owner_out),
            len(overdue_ledger_out),
            len(parse_errors),
            len(owner_inbox_out),
            len(chronology_static_out),
        )
        kg_keys_before = set(kg_nodes.keys())

        try:
            ep = epic_mod.load_epic(resolved)
        except Exception as exc:
            parse_errors.append(f"{_rel_display(resolved, root)}: {exc}")
            return 0

        epic_md = ep.eos / "EPIC.md"
        epic_meta: dict[str, Any] = {}
        epic_title = ep.name
        epic_scope = ""
        epic_closed_flag = False
        if epic_md.is_file():
            raw_epic, _ = _safe_read_text(epic_md)
            epic_meta, epic_body = _split_front_matter(raw_epic)
            t_fallback, _h, exc_txt = _extract_title_and_headings(epic_body, ep.name)
            epic_title = str(epic_meta.get("title") or t_fallback or ep.name)
            epic_scope = str(epic_meta.get("scope") or exc_txt or "")
            epic_closed_flag = re.search(
                r"(?m)^status\s*:\s*['\"]?(complete|superseded)['\"]?\s*$",
                raw_epic[:2048],
            ) is not None

        if priv_stream_fast_path:
            best_key = (-1, -1)
            owning_private = False
            for t_res, cand_key, ps_priv in priv_stream_targets:
                if resolved == t_res or resolved.is_relative_to(t_res):
                    if cand_key > best_key:
                        best_key = cand_key
                        owning_private = ps_priv
            under_priv_storage = any(resolved.is_relative_to(b) for b in priv_storage_bases)
            eff_is_private = (
                bool(is_private)
                or _is_epic_meta_private(epic_meta)
                or owning_private
                or under_priv_storage
            )
        else:
            eff_is_private = (
                bool(is_private)
                or _is_epic_meta_private(epic_meta)
                or _eos_priv.is_epic_in_private_stream(root, resolved)
            )
        if exclude_private and eff_is_private:
            return 0

        cards, card_errs, card_extras = _load_cards_cached(ep, epic_mod)
        for err in card_errs:
            parse_errors.append(f"{ep.name}: {err}")

        valid_cards = {cid: c for cid, c in cards.items() if not c.error}
        excluded_private_cids: set[str] = set()
        if exclude_private:
            excluded_private_cids = {
                cid
                for cid, c in valid_cards.items()
                if bool(eff_is_private) or _card_matches_private_policy(
                    c, privacy_policy, root, cns_priv_mod=_eos_priv
                )
            }
            if excluded_private_cids:
                valid_cards = {
                    cid: c for cid, c in valid_cards.items() if cid not in excluded_private_cids
                }
        for cid, c in cards.items():
            if c.error:
                if exclude_private and (
                    bool(eff_is_private) or _card_matches_private_policy(
                        c, privacy_policy, root, cns_priv_mod=_eos_priv
                    )
                ):
                    continue
                parse_errors.append(f"{ep.name}/{cid}: {c.error}")

        try:
            moved_map = epic_mod.moved_follow(ep, valid_cards)
        except Exception:
            moved_map = {}

        ready_list = epic_mod.ready_cards(valid_cards, None, None, moved_map)
        ready_ids = {c.id for c in ready_list}

        decisions, dec_errs = _load_decisions_cached(ep, epic_mod)
        for err in dec_errs:
            parse_errors.append(f"{ep.name}: {err}")

        master_doc, specs = _find_epic_specs(resolved, root, lite=lite)
        last_cp = _extract_last_checkpoint(ep.eos / "STATE.md")
        epic_num_val = _epic_num(ep.name)
        if last_cp:
            cp_utc = normalize_et_to_utc(last_cp)
            if cp_utc:
                chronology_static_out.append({
                    "id": f"checkpoint:{ep.name}:{cp_utc}",
                    "ts_raw": last_cp,
                    "ts_utc": cp_utc,
                    "kind": "checkpoint",
                    "group": "checkpoints",
                    "epic_id": ep.name,
                    "epic_title": epic_title,
                    "stream_id": stream_id,
                    "card_id": "",
                    "uid": f"checkpoint/{ep.name}",
                    "actor": "",
                    "title": f"{ep.name} Checkpoint",
                    "summary": f"Last checkpoint: {last_cp}",
                    "status": "checkpoint",
                    "rel_path": _rel_display(ep.eos / "STATE.md", root),
                    "private": eff_is_private,
                })

        # Audit claims (if _cns/audit or _eos/audit registry exists)
        epic_stale_claims = 0
        audit_dir = (
            _audit_state._resolve_audit_dir(ep.root)
            if _audit_state is not None
            else (ep.eos / "audit")
        )
        has_audit_registry = (audit_dir / "claims.yaml").is_file() or (audit_dir / "AUTHORITY.json").is_file()
        if _audit_state is not None and has_audit_registry:
            try:
                claims_eval = _audit_state.evaluate_epic(ep.root, cards=valid_cards)
                for claim in claims_eval:
                    cid_str = str(claim.get("id") or "")
                    c_stale = str(claim.get("binding_status") or "") == "NEEDS_REVIEW"
                    c_problems = list(claim.get("binding_problems") or claim.get("problems") or [])
                    if c_stale:
                        epic_stale_claims += 1
                        stale_evidence_out.append({
                            "uid": f"{ep.name}/claim/{cid_str}",
                            "kind": "claim",
                            "epic_id": ep.name,
                            "stream_id": stream_id,
                            "title": str(claim.get("title") or cid_str),
                            "reasons": c_problems or ["stale claim hash"],
                            "rel_path": _rel_display(audit_dir, root),
                        })
                    claim_node_id = f"claim/{ep.name}/{cid_str}"
                    _add_kg_node({
                        "id": claim_node_id,
                        "label": f"{cid_str}: {claim.get('title', '')}",
                        "kind": "claim",
                        "epic_num": epic_num_val,
                        "stream_id": stream_id,
                        "status": str(claim.get("current_verdict") or claim.get("verdict") or "NEEDS_REVIEW"),
                        "tags": [ep.name, "claim"],
                        "path": str(audit_dir),
                        "rel_path": _rel_display(audit_dir, root),
                        "stale": c_stale,
                        "summary": str(claim.get("summary") or ""),
                        "private": eff_is_private,
                    })
                    kg_edges.append({"from": claim_node_id, "to": f"epic/{ep.name}", "rel": "belongs_to"})
                    for owner_cid in claim.get("owners") or []:
                        kg_edges.append({"from": claim_node_id, "to": f"card/{ep.name}/{owner_cid}", "rel": "owned_by"})
                    for dep_claim in claim.get("depends_on") or []:
                        kg_edges.append({"from": claim_node_id, "to": f"claim/{ep.name}/{dep_claim}", "rel": "depends_on"})
                    for _hooks in snapshot_mod_hooks:
                        if hasattr(_hooks, "claim_kg_edges"):
                            kg_edges.extend(_hooks.claim_kg_edges(ep.name, claim))
            except Exception as exc:
                parse_errors.append(f"{ep.name} audit: {exc}")

        # Status counts
        counts = {s: 0 for s in epic_mod.STATUSES}
        for c in valid_cards.values():
            if c.status in counts:
                counts[c.status] += 1
        counts["total"] = len(valid_cards)
        counts["ready"] = len(ready_ids)
        counts["open_bugs"] = sum(
            1 for c in valid_cards.values()
            if epic_mod.is_bug_card(c) and c.status in epic_mod.OPEN_STATUSES
        )
        counts["total_bugs"] = sum(1 for c in valid_cards.values() if epic_mod.is_bug_card(c))

        # Compute epic recency timestamp on a single consistent local clock from checkpoint, cards, and decisions
        card_updated_map: dict[str, str] = {}
        cand_dates = [_fuse_date_and_mtime(last_cp, ep.eos / "STATE.md")]
        for _cid, _c in valid_cards.items():
            _cu = _fuse_date_and_mtime(_c.opt("updated") or _c.opt("created"), _c.path)
            card_updated_map[_cid] = _cu
            cand_dates.append(_cu)
        for _d in decisions:
            cand_dates.append(_norm_sort_date(_d.fields.get("date/time (et)") or _d.fields.get("date") or _d.id))
        epic_updated_at = max((d for d in cand_dates if d), default="")

        # Epic KG node + spec KG nodes
        epic_node_id = f"epic/{ep.name}"
        _add_kg_node({
            "id": epic_node_id,
            "label": f"{ep.name} — {epic_title}",
            "kind": "epic",
            "epic_num": epic_num_val,
            "stream_id": stream_id,
            "status": (
                "blocked" if counts["blocked"] > 0 else
                "in_progress" if counts["in_progress"] > 0 else
                "todo" if counts["todo"] > 0 else
                "done" if counts["done"] > 0 and counts["deferred"] == 0 else
                "deferred" if counts["deferred"] > 0 else "empty"
            ),
            "tags": [category, stream_id],
            "path": str(resolved),
            "rel_path": _rel_display(resolved, root),
            "updated_at": epic_updated_at,
            "stale": epic_stale_claims > 0,
            "summary": epic_scope,
            "private": eff_is_private,
        })

        all_epic_specs = ([master_doc] if master_doc else []) + specs
        for sp in all_epic_specs:
            sp_node_id = f"spec/{ep.name}/{sp['id']}"
            _add_kg_node({
                "id": sp_node_id,
                "label": sp["title"],
                "kind": "spec",
                "epic_num": epic_num_val,
                "stream_id": stream_id,
                "status": "master" if sp.get("is_master") else "spec",
                "tags": [ep.name, category],
                "path": sp["path"],
                "rel_path": sp["rel_path"],
                "stale": False,
                "summary": sp.get("excerpt", ""),
                "private": eff_is_private,
            })
            kg_edges.append({"from": sp_node_id, "to": epic_node_id, "rel": "spec_of"})

        # Track decision citations from cards
        dec_cited_by: dict[str, list[str]] = collections.defaultdict(list)
        epic_stale_cards = 0

        for cid, card in valid_cards.items():
            uid = f"{ep.name}/{cid}"
            card_visibility = str(card.opt("visibility") or "").strip().lower()
            item_private = bool(eff_is_private) or _card_matches_private_policy(
                card, privacy_policy, root, cns_priv_mod=_eos_priv
            )
            is_claimed = bool(epic_mod.is_card_claimed(card))
            if is_claimed and getattr(getattr(epic_mod, "claimed_by", None), "__module__", "") == "epic":
                claimer = card.opt("agent") or card.opt("owner") or "active worker"
            else:
                claimer = (epic_mod.claimed_by(card) or "") if is_claimed else ""
            prio = epic_mod.card_priority(card)
            is_held = bool(epic_mod.is_card_held(card))
            hold_reason = card.opt("hold_reason") or ""
            awaiting_who = card.opt("awaiting")
            blocking_decs: list[dict[str, Any]] = []
            if _eos_mandates is not None:
                try:
                    blocking_decs = _eos_mandates.resolve_blocking_decisions(
                        root,
                        ep.root,
                        card,
                        all_cards=valid_cards,
                    )
                except Exception:  # noqa: BLE001
                    blocking_decs = []
            blocking_dec_ids = [
                str(b.get("decision_id") or "").strip()
                for b in blocking_decs
                if isinstance(b, dict) and str(b.get("decision_id") or "").strip()
            ]
            is_dec_blocked = bool(blocking_dec_ids)
            stall_exempt, stall_exempt_reasons = is_card_stall_exempt(
                card,
                blocking_decisions=blocking_decs,
            )
            if is_claimed:
                effective_status = "claimed"
            elif card.status == "todo" and is_held:
                effective_status = "held"
            elif card.status == "todo":
                effective_status = "ready" if (cid in ready_ids and not is_dec_blocked) else "waiting_deps"
            else:
                effective_status = card.status

            is_stale, stale_reasons = _check_card_evidence(
                epic_mod,
                ep,
                card,
                tracked_only=tracked_only,
                repo_root=root,
                epic_closed=epic_closed_flag,
            )
            if is_stale:
                epic_stale_cards += 1
                stale_evidence_out.append({
                    "uid": uid,
                    "kind": "card",
                    "epic_id": ep.name,
                    "stream_id": stream_id,
                    "title": card.title,
                    "reasons": stale_reasons,
                    "rel_path": _rel_display(card.path, root),
                })

            awaiting_who = card.opt("awaiting")
            question_txt = card.opt("question")
            if awaiting_who:
                awaiting_owner_out.append({
                    "uid": uid,
                    "id": cid,
                    "epic_id": ep.name,
                    "stream_id": stream_id,
                    "title": card.title,
                    "awaiting": awaiting_who,
                    "question": question_txt or "",
                    "rel_path": _rel_display(card.path, root),
                })

            next_due = card.opt("next_due")
            if next_due and card.status in ("todo", "in_progress", "blocked", "deferred"):
                m_due = re.match(r"^(\d{4}-\d{2}-\d{2})", next_due)
                if m_due:
                    try:
                        due_d = date.fromisoformat(m_due.group(1))
                        if due_d <= today_date + timedelta(days=7):
                            overdue_ledger_out.append({
                                "uid": uid,
                                "id": cid,
                                "epic_id": ep.name,
                                "stream_id": stream_id,
                                "title": card.title,
                                "next_due": next_due,
                                "overdue": due_d < today_date,
                                "pipeline_stage": card.opt("pipeline_stage") or "",
                                "org": card.opt("org") or "",
                                "contact": card.opt("contact") or "",
                                "rel_path": _rel_display(card.path, root),
                            })
                    except ValueError:
                        pass

            # Extract Scope excerpt
            scope_excerpt = ""
            m_scope = re.search(r"##\s+Scope\s*\n+(.+?)(?:\n##\s+|\Z)", card.body, re.S)
            if m_scope:
                scope_excerpt = _strip_md_inline(m_scope.group(1))[:260]
            else:
                scope_excerpt = _strip_md_inline(card.body)[:220]

            raw_deps = card.deps
            resolved_deps: list[str] = []
            for d in raw_deps:
                target_uid = d if "/" in d else f"{ep.name}/{d}"
                resolved_deps.append(target_uid)
                dag_edges.append({
                    "from": uid,
                    "to": target_uid,
                    "rel": "depends_on",
                    "cross_epic": target_uid.split("/", 1)[0] != ep.name,
                })
                kg_edges.append({"from": f"card/{uid}", "to": f"card/{target_uid}", "rel": "depends_on"})

            moved_to = card.opt("moved_to")
            if moved_to:
                dag_edges.append({
                    "from": uid,
                    "to": moved_to,
                    "rel": "moved_to",
                    "cross_epic": True,
                })
                kg_edges.append({"from": f"card/{uid}", "to": f"card/{moved_to}", "rel": "moved_to"})

            related_links = card.lst("related")
            for rel_ref in related_links:
                for m_ref in snapshot_card_ref_re.finditer(rel_ref):
                    r_ep = m_ref.group(1) or ep.name
                    r_cid = m_ref.group(2)
                    r_uid = f"{r_ep}/{r_cid}"
                    if r_uid != uid:
                        dag_edges.append({
                            "from": uid,
                            "to": r_uid,
                            "rel": "related",
                            "cross_epic": r_ep != ep.name,
                        })
                        kg_edges.append({"from": f"card/{uid}", "to": f"card/{r_uid}", "rel": "related"})

            for _hooks in snapshot_mod_hooks:
                if hasattr(_hooks, "card_kg_edges"):
                    kg_edges.extend(_hooks.card_kg_edges(ep.name, card.id, card.meta))

            card_decisions = card.lst("decisions")
            for did in card_decisions:
                dec_cited_by[did].append(uid)
                kg_edges.append({"from": f"card/{uid}", "to": f"decision/{ep.name}/{did}", "rel": "cites_decision"})

            card_specs = card.lst("spec")
            for sp_ref in card_specs:
                for sp in all_epic_specs:
                    if sp["id"] in sp_ref or sp["rel_path"].endswith(sp_ref.split(" ", 1)[0]):
                        kg_edges.append({"from": f"card/{uid}", "to": f"spec/{ep.name}/{sp['id']}", "rel": "implements_spec"})

            card_comments, card_history, full_card_md = card_extras.get(cid) or ([], [], "")
            if cid not in card_extras:
                card_comments = parse_card_comments(card.body)
                card_history = _parse_card_history(card.body)
                if not lite:
                    full_card_md, _ = _safe_read_text(card.path)
            for h_idx, h_entry in enumerate(card_history):
                if not h_entry.get("ts_utc"):
                    continue
                chronology_static_out.append({
                    "id": f"hist:{uid}:{h_idx}",
                    "ts_raw": h_entry.get("ts", ""),
                    "ts_utc": h_entry["ts_utc"],
                    "kind": "card_history",
                    "group": "cards",
                    "epic_id": ep.name,
                    "epic_title": epic_title,
                    "stream_id": stream_id,
                    "card_id": cid,
                    "uid": uid,
                    "actor": h_entry.get("actor") or claimer or card.opt("created_by") or "",
                    "title": f"{cid}: {card.title}",
                    "summary": h_entry.get("text", ""),
                    "status": card.status,
                    "rel_path": _rel_display(card.path, root),
                    "private": item_private,
                })
            card_is_bug = bool(epic_mod.is_bug_card(card))
            card_kind = (card.opt("kind") or ("bug" if card_is_bug else "task")).strip().lower()
            card_severity = epic_mod.bug_severity(card) or ""
            card_created_by = (card.opt("created_by") or "").strip()
            card_created_at = normalize_et_to_utc(card.opt("created_at") or card.opt("created"))
            card_claimed_at = normalize_et_to_utc(card.opt("claimed_at"))
            card_declared_updated_at = normalize_et_to_utc(card.opt("updated_at") or card.opt("updated"))
            card_started_at = normalize_et_to_utc(card.opt("started_at") or card.opt("started"))
            raw_completed = card.opt("completed_at") or card.opt("completed") or card.opt("done_at")
            card_completed_at = normalize_et_to_utc(raw_completed) if raw_completed else ""
            if not card_completed_at and card.status == "done":
                for h_entry in reversed(card_history):
                    h_txt = str(h_entry.get("text") or "")
                    if re.search(r"(?:→|->)\s*done\b", h_txt, re.IGNORECASE) and h_entry.get("ts_utc"):
                        card_completed_at = str(h_entry["ts_utc"])
                        break
            raw_tel = card.meta.get("telemetry") if isinstance(card.meta.get("telemetry"), dict) else {}
            yaml_tokens = _nonneg_int(raw_tel.get("tokens") if "tokens" in raw_tel else card.meta.get("tokens"))
            yaml_cost = _nonneg_float(raw_tel.get("cost_usd") if "cost_usd" in raw_tel else card.meta.get("cost_usd"))
            yaml_wall = _nonneg_float(
                raw_tel.get("wall_clock_seconds")
                if "wall_clock_seconds" in raw_tel
                else card.meta.get("wall_clock_seconds")
            )
            if yaml_wall <= 0.0:
                start_ts = card_claimed_at or card_started_at or (card_created_at if card_completed_at else "")
                end_ts = card_completed_at or (card_declared_updated_at if card.status in ("done", "moved") else "")
                start_ep = _parse_utc_epoch(start_ts)
                end_ep = _parse_utc_epoch(end_ts)
                if start_ep is not None and end_ep is not None and end_ep > start_ep:
                    yaml_wall = round(end_ep - start_ep, 2)
            explicit_tier = str(card.opt("trust_tier") or "").strip().lower()
            is_intake_or_quarantined = (
                stream_id == "inbox"
                or cid.upper().startswith("INB-")
                or card.stage.upper() == "INB"
                or bool(card.meta.get("quarantine") is True)
                or bool(card.opt("source_channel"))
            )
            if is_intake_or_quarantined:
                if explicit_tier in ("local_self", "verified_peer", "untrusted_external", "unverified_peer") and not (
                    stream_id == "inbox" or cid.upper().startswith("INB-") or bool(card.meta.get("quarantine") is True)
                ):
                    card_trust_tier = explicit_tier
                else:
                    card_trust_tier = "untrusted_external"
            elif explicit_tier:
                card_trust_tier = explicit_tier
            else:
                card_trust_tier = _eos_security.compute_trust_tier(
                    card_created_by or None,
                    local_handle or None,
                    team_cfg,
                )
            card_quarantined = bool(
                stream_id == "inbox"
                or cid.upper().startswith("INB-")
                or card.meta.get("quarantine") is True
            )
            card_auto_dispatch = False if (stream_id == "inbox" or card_quarantined) else bool(card.meta.get("auto_dispatch", True))
            card_path_str = str(card.path) if card.path.is_absolute() else str(card.path.resolve())
            card_rel_path = _rel_display(card.path, root)
            item_record = {
                "uid": uid,
                "id": cid,
                "item_kind": "card",
                "card_kind": card_kind,
                "is_bug": card_is_bug,
                "severity": card_severity,
                "created_by": card_created_by,
                "trust_tier": card_trust_tier,
                "quarantine": card_quarantined,
                "auto_dispatch": card_auto_dispatch,
                "source_channel": card.opt("source_channel") or "",
                "suggested_stream": card.opt("suggested_stream") or "",
                "fast_filed": card.meta.get("fast_filed") is True,
                "source_repo": card.opt("source_repo") or "",
                "epic_id": ep.name,
                "epic_title": epic_title,
                "stream_id": stream_id,
                "stream_title": stream_title,
                "stream_kind": stream_kind,
                "category": category,
                "visibility": card_visibility,
                "private": item_private,
                "title": card.title,
                "status": card.status,
                "effective_status": effective_status,
                "claimed": is_claimed,
                "claimed_by": claimer,
                "priority": prio,
                "hold": is_held,
                "hold_reason": hold_reason,
                "stalled": False,
                "stall_exempt": stall_exempt,
                "stall_exempt_reasons": stall_exempt_reasons,
                "decision_blocked": is_dec_blocked,
                "blocking_decisions": blocking_dec_ids,
                "depends_on_decision": card.lst("depends_on_decision"),
                "awaiting_decision": card.opt("awaiting_decision") or "",
                "stage": card.stage,
                "lane": card.opt("lane") or "",
                "substream": card.opt("stream") or "",
                "gate": card.opt("gate") or "",
                "owner": card.opt("owner") or "",
                "agent": card.opt("agent") or "",
                "session_tool": card.opt("session_tool") or "",
                "session_id": card.opt("session_id") or "",
                "chat_title": card.opt("chat_title") or "",
                "awaiting": awaiting_who or "",
                "question": question_txt or "",
                "tags": card.lst("tags"),
                "depends_on": resolved_deps,
                "depends_on_raw": raw_deps,
                "moved_to": moved_to or "",
                "related": related_links,
                "decisions": card_decisions,
                "specs": card_specs,
                "evidence": card.lst("evidence"),
                "stale_evidence": is_stale,
                "stale_reasons": stale_reasons,
                "entity_type": card.opt("entity_type") or "",
                "contact": card.opt("contact") or "",
                "org": card.opt("org") or "",
                "account": card.opt("account") or "",
                "pipeline_stage": card.opt("pipeline_stage") or "",
                "last_touch": card.opt("last_touch") or "",
                "next_due": next_due or "",
                "external_refs": card.lst("external_refs"),
                "epic_num": epic_num_val,
                "updated_at": card_updated_map.get(cid) or _fuse_date_and_mtime(card.opt("updated") or card.opt("created"), card.path),
                "created_at": card_created_at,
                "claimed_at": card_claimed_at,
                "declared_updated_at": card_declared_updated_at,
                "started_at": card_started_at,
                "completed_at": card_completed_at,
                "telemetry": {
                    "tokens": yaml_tokens,
                    "cost_usd": round(yaml_cost, 6),
                    "wall_clock_seconds": round(yaml_wall, 2),
                },
                "budget": dict(card.budget) if isinstance(card.budget, dict) else None,
                "path": card_path_str,
                "rel_path": card_rel_path,
                "excerpt": scope_excerpt,
                "comments": [dict(c) for c in card_comments],
                "comment_count": len(card_comments),
            }
            if not lite:
                item_record["markdown"] = full_card_md
            items_out.append(item_record)

            dag_nodes.append({
                "uid": uid,
                "id": cid,
                "epic_id": ep.name,
                "epic_num": epic_num_val,
                "epic_title": epic_title,
                "stream_id": stream_id,
                "category": category,
                "title": card.title,
                "card_kind": card_kind,
                "is_bug": card_is_bug,
                "severity": card_severity,
                "status": card.status,
                "effective_status": effective_status,
                "claimed": is_claimed,
                "claimed_by": claimer,
                "priority": prio,
                "hold": is_held,
                "hold_reason": hold_reason,
                "stalled": False,
                "stall_exempt": stall_exempt,
                "stall_exempt_reasons": stall_exempt_reasons,
                "decision_blocked": is_dec_blocked,
                "blocking_decisions": blocking_dec_ids,
                "depends_on_decision": card.lst("depends_on_decision"),
                "awaiting_decision": card.opt("awaiting_decision") or "",
                "stage": card.stage,
                "owner": card.opt("owner") or "",
                "awaiting": awaiting_who or "",
                "stall_exempt": stall_exempt,
                "stall_exempt_reasons": stall_exempt_reasons,
                "decision_blocked": is_dec_blocked,
                "blocking_decisions": blocking_dec_ids,
                "stale_evidence": is_stale,
                "visibility": card_visibility,
                "private": item_private,
            })

            card_updated_at = item_record["updated_at"]
            _add_kg_node({
                "id": f"card/{uid}",
                "label": f"{cid}: {card.title}",
                "kind": "card",
                "epic_num": epic_num_val,
                "stream_id": stream_id,
                "status": effective_status,
                "tags": list(dict.fromkeys([ep.name, category, card.stage, *card.lst("tags")])),
                "path": card_path_str,
                "rel_path": card_rel_path,
                "updated_at": card_updated_at,
                "stale": is_stale,
                "summary": scope_excerpt,
                "private": item_private,
                "item_uid": uid,
            })
            kg_edges.append({"from": f"card/{uid}", "to": epic_node_id, "rel": "card_of"})

        # Effective Owner Inbox entries (merges .eos-local/owner_inbox.md + _eos/OWNER_INBOX.md in multi_user mode)
        load_eff_inbox = getattr(epic_mod, "load_effective_owner_inbox", None)
        inbox_entries = (
            load_eff_inbox(ep, repo_root=root, cfg=repo_full_cfg)
            if callable(load_eff_inbox)
            else epic_mod.load_owner_inbox(ep)
        )
        for ib in inbox_entries:
            ib_card = str(ib.get("card") or "").strip()
            if exclude_private and ib_card and ib_card in excluded_private_cids:
                continue
            ib_src = ib.get("source") or "shared"
            ib_path = (
                epic_mod.local_owner_inbox_path(root)
                if ib_src == "local" and hasattr(epic_mod, "local_owner_inbox_path")
                else epic_mod.owner_inbox_path(ep)
            )
            ib_rel = _rel_display(ib_path, root)
            ib_ts_raw = str(ib.get("created") or ib.get("id") or "")
            ib_ts_utc = normalize_et_to_utc(ib_ts_raw)
            owner_inbox_out.append({
                **ib,
                "ts_utc": ib_ts_utc,
                "epic_id": ep.name,
                "epic_title": epic_title,
                "stream_id": stream_id,
                "private": eff_is_private,
                "rel_path": ib_rel,
            })
            if ib_ts_utc:
                chronology_static_out.append({
                    "id": f"inbox:{ep.name}:{ib.get('id', '')}",
                    "ts_raw": ib.get("created") or "",
                    "ts_utc": ib_ts_utc,
                    "kind": "owner_inbox",
                    "group": "owner_inbox",
                    "epic_id": ep.name,
                    "epic_title": epic_title,
                    "stream_id": stream_id,
                    "card_id": str(ib.get("card") or ""),
                    "uid": f"{ep.name}/{ib.get('card')}" if ib.get("card") else "",
                    "actor": str(ib.get("author") or ""),
                    "title": f"{ib.get('id', '')} ({ib.get('kind', 'directive')})",
                    "summary": str(ib.get("message") or ""),
                    "status": str(ib.get("status") or "pending"),
                    "rel_path": ib_rel,
                    "private": eff_is_private,
                })

        dec_path = ep.eos / "DECISIONS.md"
        dec_path_resolved = str(dec_path.resolve()) if decisions else ""
        for dec in decisions:
            d_uid = f"{ep.name}/{dec.id}"
            d_date_m = re.match(r"^D-(\d{4})(\d{2})(\d{2})-", dec.id)
            d_date = f"{d_date_m.group(1)}-{d_date_m.group(2)}-{d_date_m.group(3)}" if d_date_m else ""
            d_raw_ts = dec.fields.get("date/time (et)") or dec.fields.get("date") or d_date or dec.id
            d_sort_date = _norm_sort_date(d_raw_ts)
            d_ts_utc = normalize_et_to_utc(d_raw_ts)
            d_by = dec.fields.get("by", "")
            dec_vis_raw = str(dec.fields.get("visibility") or "").strip().lower()
            if dec_vis_raw:
                try:
                    dec_vis_norm = _eos_priv.normalize_visibility(dec_vis_raw)
                except ValueError:
                    dec_vis_norm = "local_private"
            else:
                dec_vis_norm = "local_private" if eff_is_private else (stream_visibility or "public")
            dec_priv_flag = str(dec.fields.get("private") or "").strip().lower() in ("true", "yes", "1")
            dec_is_private = bool(eff_is_private or dec_priv_flag or dec_vis_norm == "local_private")
            if exclude_private and dec_is_private:
                continue
            supersedes = dec.supersedes()
            amends = dec.amends()
            clean_dec_title = _strip_md_inline(dec.title)
            summary = dec.fields.get("decision") or dec.fields.get("ruling") or dec.fields.get("summary") or clean_dec_title
            clean_summary = _strip_md_inline(summary)[:320]
            decisions_out.append({
                "uid": d_uid,
                "id": dec.id,
                "epic_id": ep.name,
                "epic_num": epic_num_val,
                "epic_title": epic_title,
                "stream_id": stream_id,
                "visibility": dec_vis_norm,
                "private": dec_is_private,
                "title": clean_dec_title,
                "by": d_by,
                "date": d_date,
                "sort_date": d_sort_date,
                "ts_utc": d_ts_utc,
                "status": dec.fields.get("status", "active"),
                "standing": dec.flag("standing"),
                "reviewed_by_owner": dec.flag("reviewed_by_owner"),
                "supersedes": supersedes,
                "amends": amends,
                "summary": clean_summary,
                "markdown": dec.text,
                "cited_by": dec_cited_by.get(dec.id, []),
                "path": dec_path_resolved,
                "rel_path": _rel_display(dec_path, root),
            })
            if d_ts_utc:
                chronology_static_out.append({
                    "id": f"decision:{d_uid}",
                    "ts_raw": str(dec.fields.get("date/time (et)") or dec.fields.get("date") or d_date),
                    "ts_utc": d_ts_utc,
                    "kind": "decision",
                    "group": "decisions",
                    "epic_id": ep.name,
                    "epic_title": epic_title,
                    "stream_id": stream_id,
                    "card_id": "",
                    "uid": d_uid,
                    "actor": d_by,
                    "title": f"{dec.id}: {clean_dec_title}",
                    "summary": clean_summary,
                    "status": dec.fields.get("status", "active"),
                    "rel_path": _rel_display(dec_path, root),
                    "private": eff_is_private,
                })
            d_node = f"decision/{d_uid}"
            _add_kg_node({
                "id": d_node,
                "label": f"{dec.id}: {clean_dec_title}",
                "kind": "decision",
                "epic_num": epic_num_val,
                "stream_id": stream_id,
                "status": "standing" if dec.flag("standing") else dec.fields.get("status", "active"),
                "tags": [ep.name, "decision"],
                "path": dec_path_resolved,
                "rel_path": _rel_display(dec_path, root),
                "updated_at": d_sort_date,
                "stale": False,
                "summary": _strip_md_inline(summary)[:260],
                "private": eff_is_private,
            })
            kg_edges.append({"from": d_node, "to": epic_node_id, "rel": "decision_of"})
            for sup in supersedes:
                kg_edges.append({"from": d_node, "to": f"decision/{ep.name}/{sup}", "rel": "supersedes"})

        health = (
            "attention" if (epic_stale_cards + epic_stale_claims > 0 or counts["blocked"] > 0) else
            "active" if (counts["in_progress"] > 0 or counts["ready"] > 0) else
            "complete" if (counts["total"] > 0 and counts["done"] + counts["moved"] + counts["dropped"] == counts["total"]) else
            "deferred" if counts["deferred"] > 0 else
            "todo"
        )

        compute_qrev_fn = getattr(epic_mod, "compute_queue_rev", None)
        queue_rev = (
            compute_qrev_fn(ep, valid_cards, repo_root=root)
            if callable(compute_qrev_fn)
            else ""
        )

        raw_ep_vis = str(epic_meta.get("visibility") or "").strip().lower()
        if raw_ep_vis:
            try:
                epic_visibility = _eos_priv.normalize_visibility(raw_ep_vis)
            except ValueError:
                epic_visibility = "local_private"
        else:
            epic_visibility = "local_private" if eff_is_private else (stream_visibility or "public")

        epics_out.append({
            "id": ep.name,
            "epic_num": _epic_num(ep.name),
            "folder_name": resolved.name,
            "title": epic_title,
            "scope": epic_scope,
            "stream_id": stream_id,
            "stream_title": stream_title,
            "stream_kind": stream_kind,
            "category": category,
            "visibility": epic_visibility,
            "private": eff_is_private,
            "path": str(resolved),
            "rel_path": _rel_display(resolved, root),
            "last_checkpoint": last_cp,
            "updated_at": epic_updated_at,
            "queue_rev": queue_rev,
            "status_summary": counts,
            "master_doc": master_doc,
            "specs": specs,
            "decisions_count": len(decisions),
            "cards_count": len(valid_cards),
            "stale_evidence_count": epic_stale_cards + epic_stale_claims,
            "health": health,
        })
        if not has_audit_claims and not moved_map:
            ev_paths_seen: set[str] = set()
            for c in valid_cards.values():
                for ev_ref in c.lst("evidence"):
                    cand_tok = _evidence_candidate_token(ev_ref)
                    if not cand_tok:
                        continue
                    cands_for_ref = [cand_tok]
                    if "@" in cand_tok:
                        cands_for_ref.append(cand_tok.split("@", 1)[0].strip())
                    for raw_ev in cands_for_ref:
                        if not raw_ev:
                            continue
                        cand_p = Path(raw_ev).expanduser()
                        if cand_p.is_absolute():
                            ev_paths_seen.add(str(cand_p))
                        else:
                            ev_paths_seen.add(str(resolved / raw_ev))
                            ev_paths_seen.add(str(resolved / "specs" / raw_ev))
                            ev_paths_seen.add(str(resolved / "evidence" / raw_ev))
                            ev_paths_seen.add(str(root / raw_ev))
            ev_sigs_tuple = tuple((p, _stat_sig(Path(p))) for p in sorted(ev_paths_seen))
            new_kg_nodes = [(k, kg_nodes[k]) for k in kg_nodes if k not in kg_keys_before]
            with _STREAM_CACHE_LOCK:
                _trim_cache(_EPIC_INGEST_CACHE)
                _EPIC_INGEST_CACHE[ingest_key] = (
                    ep_fp,
                    ev_sigs_tuple,
                    len(valid_cards),
                    list(epics_out[snap_idx[0]:]),
                    list(items_out[snap_idx[1]:]),
                    list(decisions_out[snap_idx[2]:]),
                    list(dag_nodes[snap_idx[3]:]),
                    list(dag_edges[snap_idx[4]:]),
                    new_kg_nodes,
                    list(kg_edges[snap_idx[5]:]),
                    list(stale_evidence_out[snap_idx[6]:]),
                    list(awaiting_owner_out[snap_idx[7]:]),
                    list(overdue_ledger_out[snap_idx[8]:]),
                    list(parse_errors[snap_idx[9]:]),
                    list(owner_inbox_out[snap_idx[10]:]),
                    list(chronology_static_out[snap_idx[11]:]),
                )
        return len(valid_cards)

    # Process each configured/discovered stream
    for raw_stream in configured_streams:
        raw_s_vis = raw_stream.get("visibility")
        if raw_s_vis is not None and str(raw_s_vis).strip():
            try:
                stream_visibility = _eos_priv.normalize_visibility(raw_s_vis)
            except ValueError:
                stream_visibility = "local_private"
        else:
            stream_visibility = "local_private" if bool(raw_stream.get("private", False)) else "public"
        is_private = bool(raw_stream.get("private", False)) or stream_visibility == "local_private"
        if exclude_private and is_private:
            if raw_stream.get("_builtin_synthetic"):
                syn_rel = str(raw_stream.get("path") or "").strip()
                syn_target = (root / syn_rel).resolve() if syn_rel else None
                if syn_target is not None and (syn_target / "_eos" / "EPIC.md").is_file():
                    private_streams_omitted += 1
            else:
                private_streams_omitted += 1
            continue

        title = str(raw_stream.get("title") or raw_stream.get("name") or raw_stream.get("id") or "Stream")
        sid = str(raw_stream.get("id") or _slugify(title))
        kind = str(raw_stream.get("kind") or "epics_dir")
        stream_kind_val = classify_stream_kind(raw_stream)
        category = str(raw_stream.get("category") or (sid if sid in STREAM_PALETTE else "other"))
        color = str(raw_stream.get("color") or STREAM_PALETTE.get(category, STREAM_PALETTE["other"]))
        desc = str(raw_stream.get("description") or "")
        rel_path_str = str(raw_stream.get("path") or "")
        item_count = 0
        source_missing = False

        if kind == "triage_inbox":
            target = (root / rel_path_str).resolve() if rel_path_str else (root / ".eos-local" / "streams" / "inbox").resolve()
            if (target / "_cns" / "EPIC.md").is_file() or (target / "_eos" / "EPIC.md").is_file():
                item_count += _ingest_epic(
                    target, stream_id=sid, stream_title=title, category=category, is_private=is_private, stream_kind=stream_kind_val, stream_visibility=stream_visibility
                )
            source_missing = False
        elif kind == "epics_list":
            for ep_rel in raw_stream.get("paths") or []:
                ep_dir = (root / str(ep_rel)).resolve()
                if ep_dir.is_dir():
                    item_count += _ingest_epic(
                        ep_dir, stream_id=sid, stream_title=title, category=category, is_private=is_private, stream_kind=stream_kind_val, stream_visibility=stream_visibility
                    )
        elif kind == "epics_dir":
            base_paths = raw_stream.get("paths") or ([rel_path_str] if rel_path_str else [])
            any_exists = False
            is_custom_stream = bool(raw_stream.get("custom", False))
            for bp in base_paths:
                target = (root / str(bp)).resolve()
                if not target.is_dir():
                    continue
                any_exists = True
                target_in_custom_storage = _is_custom_stream_storage_path(target, root, resolved_bases=custom_storage_bases)
                for ep_dir in _discover_epic_dirs(
                    target,
                    max_depth=int(raw_stream.get("max_depth", 4)),
                    prune_nested_projects=False,
                ):
                    resolved_ep = ep_dir.resolve()
                    if resolved_ep in claimed_epic_dirs:
                        continue
                    if not is_custom_stream and not target_in_custom_storage and _is_custom_stream_storage_path(resolved_ep, root, resolved_bases=custom_storage_bases):
                        continue
                    item_count += _ingest_epic(
                        ep_dir, stream_id=sid, stream_title=title, category=category, is_private=is_private, stream_kind=stream_kind_val, stream_visibility=stream_visibility
                    )
            source_missing = not any_exists
        elif kind in ("epic_stream", "cns_epics"):
            target = (root / rel_path_str).resolve() if rel_path_str else root
            if (target / "_cns" / "EPIC.md").is_file() or (target / "_eos" / "EPIC.md").is_file():
                item_count += _ingest_epic(
                    target, stream_id=sid, stream_title=title, category=category, is_private=is_private, stream_kind=stream_kind_val, stream_visibility=stream_visibility
                )
            elif kind == "cns_epics" and target.is_dir():
                for ep_dir in _discover_epic_dirs(
                    target,
                    max_depth=int(raw_stream.get("max_depth", 4)),
                    prune_nested_projects=False,
                ):
                    item_count += _ingest_epic(
                        ep_dir, stream_id=sid, stream_title=title, category=category, is_private=is_private, stream_kind=stream_kind_val, stream_visibility=stream_visibility
                    )
            else:
                source_missing = True
        elif kind == "markdown_table":
            target = (root / rel_path_str).resolve() if rel_path_str else None
            if target is None or not target.is_file():
                source_missing = True
            else:
                text, _ = _safe_read_text(target)
                tables = parse_markdown_tables(text)
                row_idx = 0
                for tbl in tables:
                    for row in tbl["rows"]:
                        row_idx += 1
                        values = list(row.values())
                        headers = list(row.keys())
                        first_val = _strip_md_inline(values[0]) if values else f"Row {row_idx}"
                        status_val = ""
                        tags_val: list[str] = [category]
                        url_val = ""
                        linked_cards: list[str] = []
                        for h, v in row.items():
                            hl = h.lower()
                            if not status_val and any(k in hl for k in ("status", "verdict", "stage", "state")):
                                status_val = _strip_md_inline(v)
                            if any(k in hl for k in ("tag", "category")):
                                for tok in re.split(r"[,;/]+", _strip_md_inline(v)):
                                    t_clean = tok.strip()
                                    if t_clean:
                                        tags_val.append(t_clean)
                            if not url_val:
                                um = URL_RE.search(v)
                                if um:
                                    url_val = um.group(0).rstrip(".,;)")
                            for cm in snapshot_card_ref_re.finditer(v):
                                linked_cards.append(cm.group(0))
                        row_id = f"{sid.upper()}-{row_idx:02d}"
                        uid = f"{sid}/{row_id}"
                        md_lines = [f"# {first_val}", ""]
                        if tbl["section"]:
                            md_lines.append(f"**Section:** {tbl['section']}")
                        for h, v in row.items():
                            if v.strip():
                                md_lines.append(f"- **{h}:** {v}")
                        md_body = "\n".join(md_lines)
                        summary = _strip_md_inline(values[1]) if len(values) > 1 else ""
                        if not summary and len(values) > 2:
                            summary = _strip_md_inline(values[2])
                        table_rec: dict[str, Any] = {
                            "uid": uid,
                            "id": row_id,
                            "item_kind": "table_row",
                            "epic_id": "",
                            "epic_title": tbl["section"] or title,
                            "stream_id": sid,
                            "stream_title": title,
                            "category": category,
                            "private": is_private,
                            "title": first_val,
                            "status": status_val or "active",
                            "effective_status": "deferred" if "defer" in status_val.lower() else "active",
                            "stage": tbl["section"] or "",
                            "lane": "",
                            "substream": "",
                            "gate": "",
                            "owner": "",
                            "agent": "",
                            "awaiting": "",
                            "question": "",
                            "tags": list(dict.fromkeys(tags_val)),
                            "depends_on": [],
                            "depends_on_raw": [],
                            "moved_to": "",
                            "related": list(dict.fromkeys(linked_cards)),
                            "decisions": DECISION_REF_RE.findall(md_body),
                            "specs": [],
                            "evidence": [],
                            "stale_evidence": False,
                            "stale_reasons": [],
                            "entity_type": "",
                            "contact": "",
                            "org": "",
                            "account": "",
                            "pipeline_stage": status_val,
                            "last_touch": "",
                            "next_due": "",
                            "external_refs": [url_val] if url_val else [],
                            "columns": row,
                            "path": str(target),
                            "rel_path": _rel_display(target, root),
                            "excerpt": summary[:240],
                        }
                        if not lite:
                            table_rec["markdown"] = md_body
                        items_out.append(table_rec)
                        _add_kg_node({
                            "id": f"item/{uid}",
                            "label": first_val,
                            "kind": category,
                            "stream_id": sid,
                            "status": status_val or "active",
                            "tags": list(dict.fromkeys(tags_val)),
                            "path": str(target),
                            "rel_path": _rel_display(target, root),
                            "stale": False,
                            "summary": summary[:240],
                            "private": is_private,
                            "item_uid": uid,
                        })
                        item_count += 1
        elif kind == "markdown_dir":
            target = (root / rel_path_str).resolve() if rel_path_str else None
            if target is None or not target.is_dir():
                source_missing = True
            else:
                glob_pat = str(raw_stream.get("glob") or "*.md")
                md_files = sorted(
                    p for p in target.glob(glob_pat)
                    if p.is_file() and not p.is_symlink()
                )
                for idx, md_file in enumerate(md_files, start=1):
                    text, _ = _safe_read_text(md_file)
                    fm, body = _split_front_matter(text)
                    note_vis = str(fm.get("visibility") or "").strip().lower()
                    note_private = bool(is_private) or _eos_priv.card_matches_private_policy(
                        card_meta=fm,
                        policy=privacy_policy,
                        repo_root=root,
                    )
                    if exclude_private and note_private:
                        continue
                    doc_title, headings, excerpt = _extract_title_and_headings(body, md_file.stem)
                    doc_title = str(fm.get("title") or doc_title)
                    raw_tags = fm.get("tags")
                    tags = [str(t) for t in raw_tags] if isinstance(raw_tags, list) else []
                    tags = list(dict.fromkeys([category, *tags]))
                    status_val = str(fm.get("status") or "active")
                    row_id = md_file.stem
                    uid = f"{sid}/{row_id}"
                    note_rec: dict[str, Any] = {
                        "uid": uid,
                        "id": row_id,
                        "item_kind": "note",
                        "epic_id": "",
                        "epic_title": title,
                        "stream_id": sid,
                        "stream_title": title,
                        "category": category,
                        "visibility": note_vis,
                        "private": note_private,
                        "title": doc_title,
                        "status": status_val,
                        "effective_status": status_val,
                        "stage": "",
                        "lane": "",
                        "substream": "",
                        "gate": "",
                        "owner": str(fm.get("owner") or ""),
                        "agent": "",
                        "awaiting": "",
                        "question": "",
                        "tags": tags,
                        "depends_on": [],
                        "depends_on_raw": [],
                        "moved_to": "",
                        "related": list(dict.fromkeys(m.group(0) for m in snapshot_card_ref_re.finditer(text)))[:20],
                        "decisions": list(dict.fromkeys(DECISION_REF_RE.findall(text)))[:20],
                        "specs": [],
                        "evidence": [],
                        "stale_evidence": False,
                        "stale_reasons": [],
                        "entity_type": "",
                        "contact": "",
                        "org": "",
                        "account": "",
                        "pipeline_stage": "",
                        "last_touch": "",
                        "next_due": "",
                        "external_refs": [],
                        "headings": headings,
                        "path": (md_resolved_str := str(md_file.resolve())),
                        "rel_path": _rel_display(md_file, root),
                        "excerpt": excerpt,
                    }
                    if not lite:
                        note_rec["markdown"] = text
                    items_out.append(note_rec)
                    _add_kg_node({
                        "id": f"note/{uid}",
                        "label": doc_title,
                        "kind": "note",
                        "stream_id": sid,
                        "status": status_val,
                        "tags": tags,
                        "path": md_resolved_str,
                        "rel_path": _rel_display(md_file, root),
                        "stale": False,
                        "summary": excerpt,
                        "private": note_private,
                        "item_uid": uid,
                    })
                    item_count += 1
        elif kind == "knowledge_index":
            kn, ke, ks, kerr = _load_knowledge_index(raw_stream, root, sid, is_private)
            if not kn and not kerr:
                source_missing = True
            for node in kn:
                _add_kg_node(node)
            kg_edges.extend(ke)
            stale_evidence_out.extend(ks)
            parse_errors.extend(kerr)
            item_count = len(kn)
        else:
            parse_errors.append(f"unknown stream kind {kind!r} for stream {sid!r}")

        is_custom = bool(raw_stream.get("custom", False))
        is_triage_inbox = (kind == "triage_inbox" or sid == "inbox")
        is_deletable = False if is_triage_inbox else bool(is_custom and sid not in BUILTIN_STREAM_IDS)
        resolved_settings = cns_config.resolve_stream_settings(
            raw_stream,
            repo_root=root,
            base_config_path=config_path,
            extra_config_path=extra_streams_path,
        )
        auto_dispatch_val = False if is_triage_inbox else bool(resolved_settings.get("auto_dispatch", True))
        stream_out_rec = {
            "id": sid,
            "name": title,
            "title": title,
            "kind": kind,
            "stream_kind": stream_kind_val,
            "category": category,
            "color": color,
            "visibility": stream_visibility,
            "private": is_private,
            "custom": is_custom,
            "deletable": is_deletable,
            "auto_dispatch": auto_dispatch_val,
            "card_id_prefix": resolved_settings.get("card_id_prefix"),
            "skeptic_policy": resolved_settings.get("skeptic_policy"),
            "human_fast_trash": bool(resolved_settings.get("human_fast_trash", False)),
            "settings": resolved_settings,
            "reassign_target": False if is_triage_inbox else (kind in EPIC_BACKED_REASSIGN_STREAM_KINDS),
            "path": rel_path_str,
            "description": desc,
            "item_count": item_count,
            "source_missing": source_missing,
        }
        streams_out.append(stream_out_rec)

    # Compute DAG topological layers and critical paths
    _compute_dag_layout(dag_nodes, dag_edges)

    # Deduplicate KG edges and keep only edges with valid endpoints (or resolve short IDs)
    dedup_kg_edges: list[dict[str, Any]] = []
    seen_edges: set[tuple[str, str, str]] = set()
    for e in kg_edges:
        key = (e["from"], e["to"], e["rel"])
        if key not in seen_edges and e["from"] in kg_nodes and e["to"] in kg_nodes:
            seen_edges.add(key)
            dedup_kg_edges.append(e)

    # Sort decisions newest first
    decisions_out.sort(key=lambda d: (d.get("date", ""), d.get("id", "")), reverse=True)
    overdue_ledger_out.sort(key=lambda r: r.get("next_due", ""))
    chronology_static_out.sort(key=lambda e: (e.get("ts_utc", ""), e.get("id", "")), reverse=True)

    card_items = [it for it in items_out if it["item_kind"] == "card"]
    card_by_uid = {it["uid"]: it for it in card_items}

    # Build progress_map matching export_public_progress schema + non-fabricated timestamps
    progress_nodes: list[dict[str, Any]] = []
    for dn in dag_nodes:
        uid = str(dn.get("uid") or "")
        card_it = card_by_uid.get(uid) or {}
        actor_val = str(dn.get("claimed_by") or card_it.get("agent") or "").strip()
        progress_nodes.append({
            "uid": uid,
            "id": str(dn.get("id") or ""),
            "epic_id": str(dn.get("epic_id") or ""),
            "epic_num": int(dn.get("epic_num") or 0),
            "epic_title": str(dn.get("epic_title") or ""),
            "title": str(dn.get("title") or ""),
            "status": str(dn.get("status") or "todo"),
            "effective_status": str(dn.get("effective_status") or dn.get("status") or "todo"),
            "stage": str(dn.get("stage") or ""),
            "priority": int(dn.get("priority") or 0),
            "is_bug": bool(dn.get("is_bug", False)),
            "depth": int(dn.get("depth") or 0),
            "in_degree": int(dn.get("in_degree") or 0),
            "out_degree": int(dn.get("out_degree") or 0),
            "critical_path": bool(dn.get("critical_path", False)),
            "actor": actor_val,
            "created_at": str(card_it.get("created_at") or ""),
            "claimed_at": str(card_it.get("claimed_at") or ""),
            "updated_at": str(card_it.get("declared_updated_at") or ""),
            "started_at": str(card_it.get("started_at") or ""),
            "completed_at": str(card_it.get("completed_at") or ""),
        })
    progress_edges = [
        {
            "from": str(e.get("from") or ""),
            "to": str(e.get("to") or ""),
            "rel": str(e.get("rel") or "depends_on"),
            "cross_epic": bool(e.get("cross_epic", False)),
        }
        for e in dag_edges
        if isinstance(e, dict)
    ]

    # Aggregate cost, tokens, and wall-clock telemetry from .eos-local/usage_ledger.json + card YAML
    ledger_by_card: dict[str, dict[str, Any]] = {}
    ledger_total_tokens = 0
    ledger_total_cost = 0.0
    usage_24h: dict[str, Any] = {"tokens_24h": 0, "cost_usd_24h": 0.0}
    if _eos_device is not None:
        try:
            ledger_data = _eos_device.load_usage_ledger(root)
            for ev in ledger_data.get("events") or []:
                if not isinstance(ev, dict):
                    continue
                ev_tok = _nonneg_int(ev.get("tokens"))
                ev_cost = _nonneg_float(ev.get("cost_usd"))
                ledger_total_tokens += ev_tok
                ledger_total_cost += ev_cost
                ev_uid = str(ev.get("card_uid") or "").strip()
                if ev_uid:
                    slot = ledger_by_card.setdefault(ev_uid, {"tokens": 0, "cost_usd": 0.0})
                    slot["tokens"] += ev_tok
                    slot["cost_usd"] += ev_cost
        except Exception:  # noqa: BLE001
            pass
        try:
            u24 = _eos_device.summarize_rolling_24h_usage(root)
            if isinstance(u24, dict):
                usage_24h = u24
        except Exception:  # noqa: BLE001
            pass

    telemetry_by_card: dict[str, dict[str, Any]] = {}
    telemetry_by_epic: dict[str, dict[str, Any]] = {}
    yaml_total_tokens = 0
    yaml_total_cost = 0.0
    total_wall_clock = 0.0
    cards_with_telemetry = 0
    budget_dev_profile: dict[str, Any] | None = None
    budget_repo_quotas: dict[str, Any] | None = (
        repo_full_cfg.get("quotas") if isinstance(repo_full_cfg.get("quotas"), dict) else None
    )
    if _eos_device is not None:
        try:
            budget_dev_profile = _eos_device.load_effective_device_profile(root, allow_detect=False)
        except Exception:  # noqa: BLE001
            budget_dev_profile = None
    has_global_card_cap = bool(
        budget_repo_quotas
        or (
            isinstance(budget_dev_profile, dict)
            and any(
                budget_dev_profile.get(k) is not None
                for k in ("max_tokens_per_card", "max_cost_usd_per_card", "max_wall_minutes_per_card")
            )
        )
    )
    for card_it in card_items:
        uid = str(card_it.get("uid") or "")
        ep_id = str(card_it.get("epic_id") or "")
        base_tel = card_it.get("telemetry") if isinstance(card_it.get("telemetry"), dict) else {}
        y_tok = _nonneg_int(base_tel.get("tokens"))
        y_cost = _nonneg_float(base_tel.get("cost_usd"))
        c_wall = round(_nonneg_float(base_tel.get("wall_clock_seconds")), 2)
        yaml_total_tokens += y_tok
        yaml_total_cost += y_cost
        total_wall_clock += c_wall

        led_slot = ledger_by_card.get(uid) or {}
        c_tok = y_tok + _nonneg_int(led_slot.get("tokens"))
        c_cost = round(y_cost + _nonneg_float(led_slot.get("cost_usd")), 6)
        card_it["telemetry"] = {
            "tokens": c_tok,
            "cost_usd": c_cost,
            "wall_clock_seconds": c_wall,
        }
        c_budget_raw = card_it.get("budget") if isinstance(card_it.get("budget"), dict) else None
        if _eos_device is not None and (c_budget_raw or has_global_card_cap):
            try:
                b_eval = _eos_device.evaluate_card_budget(
                    root,
                    uid,
                    card_budget=c_budget_raw,
                    profile=budget_dev_profile,
                    repo_quotas=budget_repo_quotas,
                    card_id=str(card_it.get("id") or ""),
                    claimed_at=str(card_it.get("claimed_at") or "") or None,
                    wall_clock_seconds=c_wall if c_wall > 0.0 else None,
                    yaml_tokens=y_tok,
                    yaml_cost_usd=y_cost,
                )
                card_it["budget_status"] = b_eval if b_eval.get("has_budget") else None
            except Exception:  # noqa: BLE001
                card_it["budget_status"] = None
        else:
            card_it["budget_status"] = None
        has_tel = bool(c_tok > 0 or c_cost > 0.0 or c_wall > 0.0)
        if has_tel:
            cards_with_telemetry += 1
        telemetry_by_card[uid] = {
            "tokens": c_tok,
            "cost_usd": c_cost,
            "wall_clock_seconds": c_wall,
            "created_at": str(card_it.get("created_at") or ""),
            "claimed_at": str(card_it.get("claimed_at") or ""),
            "updated_at": str(card_it.get("declared_updated_at") or ""),
        }
        if ep_id:
            ep_slot = telemetry_by_epic.setdefault(
                ep_id,
                {"tokens": 0, "cost_usd": 0.0, "wall_clock_seconds": 0.0, "cards_counted": 0},
            )
            ep_slot["tokens"] += c_tok
            ep_slot["cost_usd"] += c_cost
            ep_slot["wall_clock_seconds"] += c_wall
            if has_tel:
                ep_slot["cards_counted"] += 1

    for ep_rec in epics_out:
        ep_id = str(ep_rec.get("id") or "")
        ep_slot = telemetry_by_epic.setdefault(
            ep_id,
            {"tokens": 0, "cost_usd": 0.0, "wall_clock_seconds": 0.0, "cards_counted": 0},
        )
        ep_slot["cost_usd"] = round(float(ep_slot["cost_usd"]), 6)
        ep_slot["wall_clock_seconds"] = round(float(ep_slot["wall_clock_seconds"]), 2)
        ep_rec["telemetry"] = {
            "tokens": int(ep_slot["tokens"]),
            "cost_usd": ep_slot["cost_usd"],
            "wall_clock_seconds": ep_slot["wall_clock_seconds"],
        }

    telemetry_out: dict[str, Any] = {
        "total_tokens": ledger_total_tokens + yaml_total_tokens,
        "total_cost_usd": round(ledger_total_cost + yaml_total_cost, 6),
        "wall_clock_seconds": round(total_wall_clock, 2),
        "cards_with_telemetry": cards_with_telemetry,
        "tokens_24h": _nonneg_int(usage_24h.get("tokens_24h")),
        "cost_usd_24h": round(_nonneg_float(usage_24h.get("cost_usd_24h")), 6),
        "by_epic": telemetry_by_epic,
        "by_card": telemetry_by_card,
    }

    # Enabled optional modules
    try:
        enabled_mods = sorted({
            str(m).strip()
            for m in cns_config.enabled_modules(
                repo_root=root,
                config=repo_full_cfg if repo_full_cfg else None,
            )
            if str(m).strip()
        })
    except Exception:  # noqa: BLE001
        enabled_mods = sorted({
            str(n).strip()
            for n, _ in _module_hooks_by_name_or_empty(root)
            if str(n).strip()
        })

    # Sentinels, Orchestrator, and Community counts (zero PII)
    sentinels_out: list[dict[str, Any]] = []
    if _eos_sentinel is not None:
        try:
            raw_sents = _eos_sentinel.list_sentinels(root)
            sentinels_out = filter_sentinels_for_private(root, raw_sents, exclude_private=exclude_private)
        except Exception:  # noqa: BLE001
            sentinels_out = []

    orchestrator_out: dict[str, Any] = {
        "ok": False,
        "enabled": False,
        "mode": "off",
        "zero_overhead": True,
        "effective_policy": {},
        "circuit_breaker": {},
        "recent_adjudications": [],
        "recent_skeptic_audits": [],
        "pending_escalations": [],
    }
    if _eos_orchestrator is not None:
        try:
            raw_orch = _eos_orchestrator.orchestrator_status(root)
            if isinstance(raw_orch, dict):
                orchestrator_out = dict(raw_orch)
                pol_obj = orchestrator_out.get("policy") if isinstance(orchestrator_out.get("policy"), dict) else {}
                orchestrator_out.setdefault("effective_policy", pol_obj)
                orchestrator_out.setdefault("circuit_breaker", pol_obj.get("circuit_breaker") if isinstance(pol_obj.get("circuit_breaker"), dict) else {})
                orchestrator_out.setdefault("recent_adjudications", [])
                orchestrator_out.setdefault("recent_skeptic_audits", [])
                orchestrator_out.setdefault("pending_escalations", [])
                orchestrator_out = filter_orchestrator_for_private(root, orchestrator_out, exclude_private=exclude_private)
        except Exception:  # noqa: BLE001
            pass

    community_out: dict[str, Any] = {
        "applications_enabled": False,
        "pending_applications": 0,
        "total_applications": 0,
    }
    if _eos_community is not None:
        try:
            comm_cfg = _eos_community.load_community_config(root)
            apps_enabled = bool(comm_cfg.get("applications_enabled", False))
            community_out["applications_enabled"] = apps_enabled
            if apps_enabled:
                all_apps = _eos_community.list_applications(root, status=None)
                community_out["total_applications"] = len(all_apps)
                community_out["pending_applications"] = sum(
                    1
                    for a in all_apps
                    if str(a.get("status") or "pending").strip().lower() == "pending"
                )
        except Exception:  # noqa: BLE001
            pass

    specs_count = sum(
        (1 if e.get("master_doc") else 0) + len(e.get("specs") or [])
        for e in epics_out
    )

    counts_summary = {
        "streams": len(streams_out),
        "epics": len(epics_out),
        "items": len(items_out),
        "cards": len(card_items),
        "specs": specs_count,
        "decisions": len(decisions_out),
        "chronology": len(chronology_static_out),
        "ready_now": sum(1 for c in card_items if c["effective_status"] == "ready"),
        "claimed": sum(1 for c in card_items if c.get("claimed")),
        "held": sum(1 for c in card_items if c.get("hold")),
        "in_progress": sum(1 for c in card_items if c["status"] == "in_progress"),
        "blocked": sum(1 for c in card_items if c["status"] == "blocked"),
        "done": sum(1 for c in card_items if c["status"] == "done"),
        "deferred": sum(1 for c in card_items if c["status"] == "deferred"),
        "open_bugs": sum(1 for c in card_items if c.get("is_bug") and c["status"] not in ("done", "moved", "dropped")),
        "total_bugs": sum(1 for c in card_items if c.get("is_bug")),
        "awaiting_owner": len(awaiting_owner_out),
        "owner_inbox_pending": sum(1 for e in owner_inbox_out if e.get("status") == "pending"),
        "stale_evidence": len(stale_evidence_out),
        "overdue_ledger": len(overdue_ledger_out),
        "knowledge_nodes": len(kg_nodes),
        "knowledge_edges": len(dedup_kg_edges),
        "parse_errors": len(parse_errors),
    }

    try:
        import cns_board as _eos_board

        board_seed = (cfg.get("board") or {}).get("seed_file")
        board_snap = _eos_board.collect_board_snapshot(root, seed_file=board_seed)
        if exclude_private and isinstance(board_snap, dict):
            board_snap = redact_board_snapshot_for_private(
                root,
                board_snap,
                config_path=config_path,
                extra_streams_path=extra_streams_path,
            )
    except Exception:  # noqa: BLE001
        board_snap = {
            "active_count": 0,
            "presence": [],
            "recently_completed": [],
            "messages": [],
            "total_messages": 0,
            "has_more_active": False,
            "reservations": [],
            "control": {"paused": False, "reason": ""},
            "archives": [],
            "archived_messages_count": 0,
            "archive_index_path": ".eos-board/archive/index.json",
            "board_hash": "",
        }

    # Compute stalled flag on claimed cards while strictly exempting hold:true, awaiting:*, and DEC-*-blocked cards.
    _pres_list = [p for p in (board_snap.get("presence") or []) if isinstance(p, dict)]
    _reclaim_cfg = board_snap.get("reclaim_config") if isinstance(board_snap.get("reclaim_config"), dict) else {}
    _idle_min = float(_reclaim_cfg.get("idle_timeout_minutes") or 60)
    _local_stall_min = float(_reclaim_cfg.get("local_stall_minutes") or 20)
    _now_epoch = datetime.now(timezone.utc).timestamp()
    for _cit in card_items:
        if not _cit.get("claimed"):
            _cit["stalled"] = False
            continue
        _exempt, _ = is_card_stall_exempt(_cit)
        if _exempt:
            _cit["stalled"] = False
            continue
        _cid = str(_cit.get("id") or "")
        _eid = str(_cit.get("epic_id") or "")
        _agent = str(_cit.get("claimed_by") or _cit.get("agent") or "")
        _pres = next(
            (
                p for p in _pres_list
                if (p.get("card") == _cid and (not p.get("epic") or p.get("epic") == _eid))
                or (p.get("agent") and _agent and p.get("agent") == _agent and (not p.get("card") or p.get("card") == _cid))
            ),
            None,
        )
        _raw_stalled = False
        if _pres is not None and isinstance(_pres.get("age_seconds"), (int, float)):
            _raw_stalled = (float(_pres["age_seconds"]) / 60.0) >= _local_stall_min
        elif _pres is None:
            _claimed_ep = _parse_utc_epoch(str(_cit.get("claimed_at") or ""))
            if _claimed_ep is not None:
                _raw_stalled = ((_now_epoch - _claimed_ep) / 60.0) >= _idle_min
        _stalled_val, _ = classify_card_stalled(_cit, raw_stalled=_raw_stalled)
        _cit["stalled"] = _stalled_val

    owner_inbox_out.sort(key=lambda e: (e.get("status") != "pending", e.get("id", "")), reverse=False)
    digest_payload = json.dumps(
        {
            "counts": counts_summary,
            "epics": [e["id"] for e in epics_out],
            "items": [
                (
                    i["uid"],
                    i.get("status"),
                    i.get("priority"),
                    i.get("hold"),
                    i.get("claimed"),
                    i.get("title"),
                    i.get("comment_count", 0),
                    i.get("updated_at", ""),
                )
                for i in items_out
            ],
            "inbox": [(e["id"], e["status"]) for e in owner_inbox_out],
        },
        sort_keys=True,
    ).encode("utf-8")
    snapshot_hash = hashlib.sha256(digest_payload).hexdigest()[:12]

    post_upgrade_notice = None
    if include_post_upgrade_notice:
        try:
            import cns_doctor as _eos_doctor

            post_upgrade_notice = _eos_doctor.check_post_upgrade_notice(root, auto_ack_if_clean=False)
        except Exception:  # noqa: BLE001
            post_upgrade_notice = None

    _placeholder_rids = {"example-project", "your-repo", "my-repo"}
    _cfg_rid = str(cfg.get("repo_id") or "").strip()
    _effective_rid = (
        root.name
        if (not _cfg_rid or _cfg_rid.lower() in _placeholder_rids) and root.name
        else (_cfg_rid or root.name)
    )
    _repo_posture_val = str(privacy_policy.get("repo_posture") or "private_may_publish").strip().lower()
    try:
        _pin_res = _eos_priv.verify_repo_privacy_pin(root, privacy_policy)
        _pin_valid = bool(_pin_res.get("valid", True))
    except Exception:  # noqa: BLE001
        _pin_valid = False
    if exclude_private:
        _priv_banner = f"SwarmCNS Privacy Posture: {_repo_posture_val}"
    else:
        try:
            _priv_banner = _eos_priv.format_posture_banner(root, privacy_policy)
        except Exception:  # noqa: BLE001
            _priv_banner = f"SwarmCNS Privacy Posture: {_repo_posture_val}"

    snapshot_out: dict[str, Any] = {
        "schema_version": 1,
        "meta": {
            "cns_version": CNS_VERSION,
            "repo_id": _effective_rid,
            "repo_name": str((cfg.get("site") or {}).get("title") or _effective_rid or root.name),
            "approval_authority": cfg.get("approval_authority") or "Project Owner",
            "repo_root": str(root),
            "post_upgrade_notice": post_upgrade_notice,
            "post_upgrade_notice_deferred": not include_post_upgrade_notice,
            "generated_at": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z"),
            "exclude_private": exclude_private,
            "private_streams_omitted": private_streams_omitted,
            "repo_posture": _repo_posture_val,
            "privacy_pin_valid": _pin_valid,
            "privacy_banner": _priv_banner,
            "private": _repo_posture_val != "public",
            "lite": bool(lite),
            "snapshot_hash": snapshot_hash,
            "enabled_modules": enabled_mods,
            "untrusted_forced_readonly": False,
            "trust_warnings": [],
            "counts": counts_summary,
        },
        "streams": streams_out,
        "epics": epics_out,
        "items": items_out,
        "decisions": decisions_out,
        "owner_inbox": owner_inbox_out,
        "chronology_count": len(chronology_static_out),
        "board": board_snap,
        "progress_map": {
            "nodes": progress_nodes,
            "edges": progress_edges,
        },
        "telemetry": telemetry_out,
        "sentinels": sentinels_out,
        "orchestrator": orchestrator_out,
        "community": community_out,
        "dag": {
            "nodes": dag_nodes,
            "edges": dag_edges,
        },
        "knowledge": {
            "nodes": list(kg_nodes.values()),
            "edges": dedup_kg_edges,
            "coverage": _compute_knowledge_coverage(root, exclude_private=exclude_private),
        },
        "audit": {
            "stale_evidence": stale_evidence_out,
            "awaiting_owner": awaiting_owner_out,
            "overdue_ledger": overdue_ledger_out,
            "parse_errors": parse_errors,
        },
    }
    if not lite:
        snapshot_out["chronology_static"] = chronology_static_out
    # Optional modules project under snapshot["modules"][name] (with legacy "reasoning" alias for theory).
    module_snapshots: dict[str, Any] = {}
    for _mod_name, _hooks in _module_hooks_by_name_or_empty(root):
        if hasattr(_hooks, "site_snapshot"):
            try:
                import inspect as _inspect

                _sig = _inspect.signature(_hooks.site_snapshot)
                if "exclude_private" in _sig.parameters:
                    proj = _hooks.site_snapshot(root, exclude_private=exclude_private)
                else:
                    proj = _hooks.site_snapshot(root)
                module_snapshots[_mod_name] = proj
                if _mod_name == "theory":
                    snapshot_out["reasoning"] = proj
            except Exception as exc:  # noqa: BLE001 — keep the dashboard building; validate reports the cause
                parse_errors.append(f"{_mod_name} view: {exc}")
    if module_snapshots:
        snapshot_out["modules"] = module_snapshots
    return snapshot_out


def collect_chronology(
    repo_root: Path | str,
    *,
    config_path: Path | None = None,
    extra_streams_path: Path | None = None,
    exclude_private: bool = False,
    epic_mod: Any | None = None,
    include_board: bool = True,
) -> dict[str, Any]:
    """Return merged newest-first UTC chronology combining static repo events and live board/pause events."""
    snap = collect_repo_snapshot(
        repo_root,
        config_path=config_path,
        extra_streams_path=extra_streams_path,
        exclude_private=exclude_private,
        epic_mod=epic_mod,
        lite=False,
    )
    static_events = list(snap.get("chronology_static") or [])
    board_events: list[dict[str, Any]] = []

    if include_board:
        root = Path(repo_root).expanduser().resolve()
        board = snap.get("board") if isinstance(snap.get("board"), dict) else {}
        msgs: list[dict[str, Any]] = []
        try:
            import cns_board as _eos_board

            bdir = _eos_board.board_dir(root)
            mpath = bdir / "messages.jsonl"
            if mpath.is_file():
                msgs = _eos_board._read_messages_readonly(mpath)
            else:
                msgs = list(board.get("messages") or [])
        except Exception:  # noqa: BLE001
            msgs = list(board.get("messages") or [])
        if exclude_private:
            msgs = filter_board_records_for_private(
                root,
                msgs,
                config_path=config_path,
                extra_streams_path=extra_streams_path,
            )

        for msg in msgs:
            ts_raw = str(msg.get("ts") or "")
            ts_utc = normalize_et_to_utc(ts_raw, assume_et=False)
            if not ts_utc:
                continue
            kind = str(msg.get("kind") or "note").strip().lower()
            board_events.append({
                "id": f"board:{msg.get('id', '')}",
                "ts_raw": ts_raw,
                "ts_utc": ts_utc,
                "kind": f"board_{kind}",
                "group": "pause" if kind == "checkin" else "board",
                "epic_id": str(msg.get("epic") or ""),
                "epic_title": "",
                "stream_id": "",
                "card_id": str(msg.get("card") or ""),
                "uid": f"{msg.get('epic')}/{msg.get('card')}" if msg.get("epic") and msg.get("card") else "",
                "actor": str(msg.get("from_user") or msg.get("from_agent") or ""),
                "title": f"[{kind}] {msg.get('from_agent', '')} -> {msg.get('to', '@all')}",
                "summary": str(msg.get("message") or ""),
                "status": str(msg.get("approval_state") or "approved"),
                "rel_path": ".eos-board/messages.jsonl",
                "private": False,
            })

        ctrl = board.get("control") if isinstance(board.get("control"), dict) else {}
        if ctrl.get("paused_at"):
            p_utc = normalize_et_to_utc(ctrl.get("paused_at"), assume_et=False)
            if p_utc:
                board_events.append({
                    "id": f"control:pause:{ctrl.get('control_id') or p_utc}",
                    "ts_raw": str(ctrl.get("paused_at")),
                    "ts_utc": p_utc,
                    "kind": "pause",
                    "group": "pause",
                    "epic_id": "",
                    "epic_title": "",
                    "stream_id": "",
                    "card_id": "",
                    "uid": "",
                    "actor": str(ctrl.get("paused_by") or ""),
                    "title": f"Swarms Paused (epoch {ctrl.get('pause_epoch', 0)})",
                    "summary": str(ctrl.get("reason") or ""),
                    "status": "paused",
                    "rel_path": ".eos-board/control.json",
                    "private": False,
                })
        if ctrl.get("resumed_at"):
            r_utc = normalize_et_to_utc(ctrl.get("resumed_at"), assume_et=False)
            if r_utc:
                board_events.append({
                    "id": f"control:resume:{ctrl.get('control_id') or r_utc}",
                    "ts_raw": str(ctrl.get("resumed_at")),
                    "ts_utc": r_utc,
                    "kind": "resume",
                    "group": "pause",
                    "epic_id": "",
                    "epic_title": "",
                    "stream_id": "",
                    "card_id": "",
                    "uid": "",
                    "actor": str(ctrl.get("resumed_by") or ""),
                    "title": f"Swarms Resumed (epoch {ctrl.get('pause_epoch', 0)})",
                    "summary": str(ctrl.get("resume_message") or ""),
                    "status": "resumed",
                    "rel_path": ".eos-board/control.json",
                    "private": False,
                })

        for arc in (board.get("archives") or []):
            if not isinstance(arc, dict):
                continue
            a_raw = str(arc.get("created_at") or arc.get("last_ts") or "")
            a_utc = normalize_et_to_utc(a_raw, assume_et=False)
            if a_utc:
                board_events.append({
                    "id": f"archive:{arc.get('id', '')}",
                    "ts_raw": a_raw,
                    "ts_utc": a_utc,
                    "kind": "board_archive",
                    "group": "checkpoints",
                    "epic_id": str(arc.get("epic") or ""),
                    "epic_title": "",
                    "stream_id": "",
                    "card_id": "",
                    "uid": "",
                    "actor": str(arc.get("archived_by") or ""),
                    "title": f"Board Archive {arc.get('id', '')} ({arc.get('count', 0)} messages)",
                    "summary": str(arc.get("reason") or ""),
                    "status": "archived",
                    "rel_path": f".eos-board/{arc.get('file') or 'archive/index.json'}",
                    "private": False,
                })

    merged = static_events + board_events
    merged.sort(key=lambda e: (e.get("ts_utc", ""), e.get("id", "")), reverse=True)
    return {
        "events": merged,
        "total": len(merged),
        "static_count": len(static_events),
        "board_count": len(board_events),
    }


def scan_repo_stale_evidence(
    repo_root: Path,
    *,
    config_path: Path | None = None,
    extra_streams_path: Path | None = None,
    exclude_private: bool = False,
    tracked_only: bool = False,
    require_hashes: bool = False,
    require_committed_receipts: bool = False,
    require_git_head_fresh: bool = False,
    strict: bool = False,
    base_ref: str | None = None,
    head_ref: str | None = None,
    check_mirror: bool = False,
    warnings_out: list[dict[str, Any]] | None = None,
    epic_mod: Any = None,
) -> list[dict[str, Any]]:
    """Fast repo-wide cross-epic scan returning all stale evidence & claim entries.

    Reads only each epic's ``_eos/work/*.md`` card ``evidence:`` fields and optional
    ``_eos/audit/`` claims, skipping specs, decisions, Knowledge Graph, DAG, owner
    inbox, and board snapshots.
    """
    if epic_mod is None:
        import epic as epic_mod
    import cns_privacy as _eos_priv

    root = Path(repo_root).expanduser().resolve()
    privacy_policy = _eos_priv.load_privacy_policy(root)
    _cfg, configured_streams = _resolve_configured_streams(
        root,
        config_path=config_path,
        extra_streams_path=extra_streams_path,
    )

    claimed_epic_dirs: set[Path] = _collect_claimed_epic_dirs(configured_streams, root)
    seen_epic_dirs: set[Path] = set()
    epic_targets: list[tuple[str, Path]] = []

    for raw_stream in configured_streams:
        if exclude_private and bool(raw_stream.get("private", False)):
            continue
        title = str(raw_stream.get("title") or raw_stream.get("id") or "Stream")
        sid = str(raw_stream.get("id") or _slugify(title))
        kind = str(raw_stream.get("kind") or "epics_dir")
        rel_path_str = str(raw_stream.get("path") or "")
        is_custom_stream = bool(raw_stream.get("custom", False))

        if kind == "epics_list":
            for ep_rel in raw_stream.get("paths") or []:
                ep_dir = (root / str(ep_rel)).resolve()
                if ep_dir.is_dir() and ep_dir not in seen_epic_dirs:
                    seen_epic_dirs.add(ep_dir)
                    epic_targets.append((sid, ep_dir))
        elif kind == "epics_dir":
            base_paths = raw_stream.get("paths") or ([rel_path_str] if rel_path_str else [])
            for bp in base_paths:
                target = (root / str(bp)).resolve()
                if not target.is_dir():
                    continue
                target_in_custom_storage = _is_custom_stream_storage_path(target, root)
                for ep_dir in _discover_epic_dirs(
                    target,
                    max_depth=int(raw_stream.get("max_depth", 4)),
                    prune_nested_projects=False,
                ):
                    resolved = ep_dir.resolve()
                    if resolved in claimed_epic_dirs or resolved in seen_epic_dirs:
                        continue
                    if not is_custom_stream and not target_in_custom_storage and _is_custom_stream_storage_path(resolved, root):
                        continue
                    seen_epic_dirs.add(resolved)
                    epic_targets.append((sid, resolved))
        elif kind in ("epic_stream", "cns_epics"):
            target = (root / rel_path_str).resolve() if rel_path_str else root
            if (cns_config.resolve_epic_meta_dir(target) / "EPIC.md").is_file() and target not in seen_epic_dirs:
                seen_epic_dirs.add(target)
                epic_targets.append((sid, target))
            elif kind == "cns_epics" and target.is_dir():
                for ep_dir in _discover_epic_dirs(
                    target,
                    max_depth=int(raw_stream.get("max_depth", 4)),
                    prune_nested_projects=False,
                ):
                    resolved = ep_dir.resolve()
                    if resolved not in seen_epic_dirs:
                        seen_epic_dirs.add(resolved)
                        epic_targets.append((sid, resolved))

    # First pass checks card evidence without spawning per-file git subprocesses.
    # If tracked_only=True, batch any missing relative candidates through a single git check-ignore --stdin,
    # preserving exact epic-by-epic claim/card ordering.
    stale_evidence_out: list[dict[str, Any]] = []
    ordered_entries: list[tuple[str, Any]] = []
    missing_rel_candidates: list[str] = []
    loaded_epics: list[tuple[str, Any, dict[str, Any]]] = []

    for stream_id, ep_dir in epic_targets:
        if exclude_private:
            ep_md = cns_config.resolve_epic_meta_dir(ep_dir) / "EPIC.md"
            ep_fm, _ = _eos_priv._split_card_front_matter(ep_md) if ep_md.is_file() else ({}, "")
            if _is_epic_meta_private(ep_fm) or _eos_priv.is_epic_in_private_stream(root, ep_dir):
                continue
        try:
            ep = epic_mod.load_epic(ep_dir)
        except Exception:
            continue

        cards, _card_errs = epic_mod.load_cards(ep)
        valid_cards = {cid: c for cid, c in cards.items() if not c.error}
        loaded_epics.append((stream_id, ep, valid_cards))

        audit_dir = (
            _audit_state._resolve_audit_dir(ep.root)
            if _audit_state is not None
            else (ep.eos / "audit")
        )
        has_audit_registry = (audit_dir / "claims.yaml").is_file() or (audit_dir / "AUTHORITY.json").is_file()
        if _audit_state is not None and has_audit_registry:
            try:
                claims_eval = _audit_state.evaluate_epic(ep.root, cards=valid_cards)
                for claim in claims_eval:
                    cid_str = str(claim.get("id") or "")
                    c_stale = str(claim.get("binding_status") or "") == "NEEDS_REVIEW"
                    c_problems = list(claim.get("binding_problems") or claim.get("problems") or [])
                    if c_stale:
                        entry = {
                            "uid": f"{ep.name}/claim/{cid_str}",
                            "kind": "claim",
                            "epic_id": ep.name,
                            "stream_id": stream_id,
                            "title": str(claim.get("title") or cid_str),
                            "reasons": c_problems or ["stale claim hash"],
                            "rel_path": _rel_display(audit_dir, root),
                        }
                        if tracked_only:
                            ordered_entries.append(("claim", entry))
                        else:
                            stale_evidence_out.append(entry)
            except Exception:
                pass

        for cid, card in valid_cards.items():
            if exclude_private and _card_matches_private_policy(
                card, privacy_policy, root, cns_priv_mod=_eos_priv
            ):
                continue
            if not card.lst("evidence"):
                continue
            if not tracked_only:
                unhashed_refs: list[str] = []
                is_stale, stale_reasons = _check_card_evidence(
                    epic_mod,
                    ep,
                    card,
                    tracked_only=False,
                    repo_root=root,
                    require_hashes=require_hashes,
                    require_committed_receipts=require_committed_receipts,
                    unhashed_out=unhashed_refs,
                )
                if unhashed_refs and warnings_out is not None:
                    warnings_out.append({
                        "uid": f"{ep.name}/{cid}",
                        "kind": "unhashed_evidence",
                        "epic_id": ep.name,
                        "stream_id": stream_id,
                        "title": card.title,
                        "paths": unhashed_refs,
                        "rel_path": _rel_display(card.path, root),
                    })
                if is_stale:
                    stale_evidence_out.append({
                        "uid": f"{ep.name}/{cid}",
                        "kind": "card",
                        "epic_id": ep.name,
                        "stream_id": stream_id,
                        "title": card.title,
                        "reasons": stale_reasons,
                        "rel_path": _rel_display(card.path, root),
                    })
            else:
                unhashed_raw: list[str] = []
                is_stale_raw, stale_reasons_raw = _check_card_evidence(
                    epic_mod,
                    ep,
                    card,
                    tracked_only=True,
                    repo_root=root,
                    ignored_paths=set(),
                    require_hashes=require_hashes,
                    require_committed_receipts=require_committed_receipts,
                    unhashed_out=unhashed_raw,
                )
                if is_stale_raw or unhashed_raw:
                    for reason in stale_reasons_raw:
                        if reason.startswith("missing evidence path: "):
                            cand = reason[len("missing evidence path: "):].split(" (package split?", 1)[0]
                            missing_rel_candidates.append(cand)
                            repo_rel = _repo_rel_evidence_candidate(ep, root, cand)
                            if repo_rel:
                                missing_rel_candidates.append(repo_rel)
                    ordered_entries.append(("card", (stream_id, ep, card)))

    ignored: set[str] = set()
    if tracked_only:
        ignored = _batch_gitignored(root, missing_rel_candidates) if missing_rel_candidates else set()
        for kind_tag, payload in ordered_entries:
            if kind_tag == "claim":
                stale_evidence_out.append(payload)
            else:
                stream_id, ep, card = payload
                unhashed_refs_t: list[str] = []
                is_stale, stale_reasons = _check_card_evidence(
                    epic_mod,
                    ep,
                    card,
                    tracked_only=True,
                    repo_root=root,
                    ignored_paths=ignored,
                    require_hashes=require_hashes,
                    require_committed_receipts=require_committed_receipts,
                    unhashed_out=unhashed_refs_t,
                )
                if unhashed_refs_t and warnings_out is not None:
                    warnings_out.append({
                        "uid": f"{ep.name}/{card.id}",
                        "kind": "unhashed_evidence",
                        "epic_id": ep.name,
                        "stream_id": stream_id,
                        "title": card.title,
                        "paths": unhashed_refs_t,
                        "rel_path": _rel_display(card.path, root),
                    })
                if is_stale:
                    stale_evidence_out.append({
                        "uid": f"{ep.name}/{card.id}",
                        "kind": "card",
                        "epic_id": ep.name,
                        "stream_id": stream_id,
                        "title": card.title,
                        "reasons": stale_reasons,
                        "rel_path": _rel_display(card.path, root),
                    })

    # Unified verify-receipt integrity check (cns_proof.check_receipt_integrity):
    # validates receipt headers/binding/PASS/0/SHA-256, optional Git HEAD & owned_files_sha256,
    # optional mirror cross-check, and optional base-branch forged/mutated receipt detection.
    import cns_proof as _cns_proof

    by_uid = {item["uid"]: item for item in stale_evidence_out if isinstance(item, dict) and item.get("uid")}
    for stream_id, ep, valid_cards in loaded_epics:
        for cid, card in valid_cards.items():
            if card.status != "done":
                continue
            if exclude_private and _card_matches_private_policy(
                card, privacy_policy, root, cns_priv_mod=_eos_priv
            ):
                continue
            ev_list = card.lst("evidence")
            if not ev_list:
                continue
            has_verify_ref = any(
                bool(_VERIFY_RECEIPT_NAME_RE.match(Path(cand).name))
                for raw_r in ev_list
                for cand in (_evidence_candidate_token(raw_r.strip()),)
                if cand is not None
            )
            if not has_verify_ref:
                continue
            integrity = _cns_proof.check_receipt_integrity(
                root,
                ep,
                card,
                base_ref=base_ref,
                head_ref=head_ref,
                strict=bool(strict or require_git_head_fresh or base_ref),
                require_hashes=require_hashes,
                require_committed_receipts=require_committed_receipts,
                require_head_match=bool(require_git_head_fresh),
                check_mirror=check_mirror,
                tracked_only=tracked_only,
                ignored_paths=ignored,
                epic_mod=epic_mod,
            )
            # In tracked_only mode without require_hashes/require_committed_receipts, gitignored
            # receipts are intentionally ignored by _check_card_evidence above.
            if tracked_only and not require_hashes and not require_committed_receipts:
                if integrity.get("missing_evidence") and not integrity.get("receipts"):
                    continue
            receipt_reasons = [
                r
                for r in (integrity.get("reasons") or [])
                if r and not (
                    tracked_only
                    and not require_hashes
                    and not require_committed_receipts
                    and "references missing evidence file(s)" in r
                )
            ]
            if not integrity.get("ok") and receipt_reasons:
                uid = f"{ep.name}/{cid}"
                if uid in by_uid:
                    existing_reasons = list(by_uid[uid].get("reasons") or [])
                    for r in receipt_reasons:
                        if r not in existing_reasons:
                            existing_reasons.append(r)
                    by_uid[uid]["reasons"] = existing_reasons
                else:
                    entry = {
                        "uid": uid,
                        "kind": "card",
                        "epic_id": ep.name,
                        "stream_id": stream_id,
                        "title": card.title,
                        "reasons": receipt_reasons,
                        "rel_path": _rel_display(card.path, root),
                    }
                    stale_evidence_out.append(entry)
                    by_uid[uid] = entry

    return stale_evidence_out
