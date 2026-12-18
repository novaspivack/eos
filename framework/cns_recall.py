"""O(N) Large-Graph Weighted Semantic GraphRAG & Hybrid Local Recall Engine (v1.9.0).

Pure Python 3.9+/3.10+ stdlib + PyYAML + sibling EOS modules (zero third-party
vector/HTTP dependencies, zero ``modules/*`` imports, zero ``shell=True``, zero
nested ``epic_lock``, ``board_lock``, or ``results_ledger_lock``).

Security & privacy invariants:
- Index lives strictly in gitignored ``.eos-local/recall_index.sqlite`` (``0o600``)
  guarded by a dedicated ``.eos-local/recall_index.lock`` (``fcntl.flock``).
- Pre-open symlink and containment validation on ``.eos-local/``, DB, ``-wal``,
  ``-shm``, ``-journal``, and ``results_ledger.json*`` files; opened via
  ``os.open(..., O_NOFOLLOW, 0o600)`` with ``enable_load_extension(False)``.
- Dual-table FTS5 partitioning (``fts_public``/``doc_chunks`` vs
  ``fts_private``/``doc_chunks_private``) eliminates BM25 IDF and ``snippet()``
  leakage when ``exclude_private=True``.
- Live privacy policy re-evaluation at query time enforces newly added
  ``privacy_policy.yaml`` rules and ``visibility: private`` edits immediately.
- Pre-redirection ``is_private = 0`` vertex and edge stripping removes all
  private nodes and incident edges BEFORE chunk FTS, BEFORE weighted bounded PPR,
  BEFORE ``supersedes`` live terminal-head redirection, and BEFORE 2-hop BFS
  bridges so ``A(pub) -> B(priv) -> C(pub)`` never emits ``B``, never jumps
  through ``B`` to ``C``, and never redirects a public card onto a private head.
- Optional Tier-2 local embeddings are OFF by default, configured strictly in
  ``.eos-local/recall.yaml``, and gated to loopback-only direct-IP connections
  with zero HTTP redirects, ``timeout <= 5.0s``, and ``<= 2 MiB`` body cap.
"""

from __future__ import annotations

from array import array
from collections import deque
from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
import hashlib
import http.client
import json
import logging
import math
import os
from pathlib import Path
import re
import socket
import sqlite3
import stat
import sys
import time
from typing import Any, Iterator
import urllib.parse
from zoneinfo import ZoneInfo

import yaml

try:
    import fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback
    fcntl = None  # type: ignore[assignment]

try:
    import cns_board
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_board

try:
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config

try:
    import cns_mcp
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_mcp

try:
    import cns_privacy
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_privacy

try:
    import cns_review
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_review

try:
    import cns_security
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_security

try:
    import cns_site
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_site

try:
    import cns_webhooks
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_webhooks

_LOGGER = logging.getLogger(__name__)

try:
    import epic as epic_mod
except ImportError:  # pragma: no cover - package-relative fallback
    from . import epic as epic_mod

try:
    import streams as streams_mod
except ImportError:  # pragma: no cover - package-relative fallback
    from . import streams as streams_mod

try:
    import cns_worktree
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from . import cns_worktree  # type: ignore[no-redef]
    except ImportError:
        cns_worktree = None  # type: ignore[assignment]


_ET_TZ = ZoneInfo("America/New_York")
SCHEMA_VERSION = 2
RECALL_SCHEMA_VERSION = SCHEMA_VERSION
CONTEXTUAL_CHUNK_HEADER_VERSION = "1"
REVIEW_STATUS_SCHEMA_MARKER = "1"
PROVENANCE_TIER_SCHEMA_MARKER = "1"
PROVENANCE_TIERS: tuple[str, ...] = (
    "verified_by_receipt",
    "human_reviewed",
    "unverified_claim",
    "draft_note",
)
PROVENANCE_TIER_MULTIPLIERS: dict[str, float] = {
    "verified_by_receipt": 1.25,
    "verified_by_receipt_reviewed": 1.30,
    "human_reviewed": 1.15,
    "unverified_claim": 1.0,
    "draft_note": 0.75,
}
_SHA256_HEX_RE = re.compile(r"^(?:sha256:)?([0-9a-fA-F]{64})$")
_VERIFY_RECEIPT_NAME_RE = re.compile(r"(?:^|/)verify-[^/]+\.log$", re.IGNORECASE)
_SINCE_REL_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*([smhdw])\s*$", re.IGNORECASE)
DEFAULT_HALF_LIFE_DAYS = 45.0
DEFAULT_DECAY_FLOOR: float = 0.20
DEFAULT_HEBBIAN_HALF_LIFE_DAYS: float = 90.0
DEFAULT_HEBBIAN_GAIN: float = 0.25
DEFAULT_HEBBIAN_MAX_BOOST: float = 2.0
DEFAULT_HEBBIAN_FOLLOWUP_TTL_SECONDS: float = 900.0
MAX_HEBBIAN_EXPOSURE_ROWS: int = 256
DEFAULT_BRIDGE_MAX_HOPS = 2
DEFAULT_BRIDGE_MAX_FANOUT = 24
DEFAULT_BRIDGE_MAX_RESULTS = 12
DEFAULT_ANCHOR_TOP_K = 6
DEFAULT_RRF_K = 60
DEFAULT_GRAPH_WEIGHT = 0.35
DEFAULT_PPR_ALPHA = 0.85
DEFAULT_PPR_MAX_ITERS = 15
MAX_PATH_BUCKET_DEGREE = 16
MAX_DOC_CHUNKS = 64
CHUNK_TARGET_CHARS = 900
MAX_QUERY_TOKENS = 32
MAX_EMBED_TIMEOUT_SECONDS = 5.0
MAX_EMBED_RESPONSE_BYTES = 2 * 1024 * 1024
BRIEF_FOOTER_MAX_ANCHORS = 3
BRIEF_FOOTER_MAX_BRIDGES = 1
BRIEF_FOOTER_MAX_CHARS = 600
BRIEF_FOOTER_MAX_LINES = 8
BRIEF_FOOTER_HEADER = "## Related Memory (Top 3 · via cns recall)"

CARD_RELATION_FIELDS: tuple[str, ...] = (
    "supersedes",
    "supports",
    "derives_from",
    "refutes",
    "contradicts",
    "governs",
    "depends_on",
    "superseded_by",
)

RELATION_WEIGHTS: dict[str, float] = {
    "supersedes": 1.0,
    "governs": 1.0,
    "supports": 0.85,
    "derives_from": 0.85,
    "depends_on": 0.85,
    "promoted_from": 0.85,
    "decisions": 0.85,
    "amends": 0.80,
    "spec": 0.75,
    "refutes": 0.55,
    "contradicts": 0.55,
    "owns_paths": 0.45,
}

_RECALL_RELATION_KEYS_NOT_IN_PRIVACY_REGISTRY: frozenset[str] = frozenset(
    (set(CARD_RELATION_FIELDS) | set(RELATION_WEIGHTS) | {"moved_to"})
    - {"owns_paths"}
    - set(cns_config.CARD_RELATION_METADATA_KEYS)
)
if _RECALL_RELATION_KEYS_NOT_IN_PRIVACY_REGISTRY:
    raise RuntimeError(
        "cns_recall relation keys missing from cns_config.CARD_RELATION_METADATA_KEYS "
        f"(PRIV-06 would not scan them): {sorted(_RECALL_RELATION_KEYS_NOT_IN_PRIVACY_REGISTRY)}"
    )

_DIRECTED_RELATIONS: frozenset[str] = frozenset({
    "supersedes",
    "governs",
    "supports",
    "derives_from",
    "depends_on",
    "promoted_from",
    "decisions",
    "amends",
    "spec",
    "refutes",
})
_SYMMETRIC_RELATIONS: frozenset[str] = frozenset({
    "owns_paths",
    "contradicts",
})

_EXEMPT_ACTIVE_CARD_STATUSES: frozenset[str] = frozenset({"todo", "in_progress", "blocked"})
_SHIPPED_STATUSES: frozenset[str] = frozenset({"done", "complete", "shipped", "adopted", "moved"})
_WAITING_STATUSES: frozenset[str] = frozenset({"blocked", "deferred", "waiting", "hold"})
_REJECTED_STATUSES: frozenset[str] = frozenset({"dropped", "rejected", "superseded", "failed", "deprecated", "withdrawn"})
_GROUP_KEYS: tuple[str, ...] = (
    "shipped",
    "active",
    "waiting",
    "standing_decisions",
    "rejected_negative_memory",
)
_GROUP_LABELS: dict[str, str] = {
    "shipped": "Shipped",
    "active": "Active",
    "waiting": "Waiting",
    "standing_decisions": "Standing Decisions",
    "rejected_negative_memory": "Rejected / Negative Memory",
}

_FORBIDDEN_EOS_LOCAL_SUBDIRS: frozenset[str] = frozenset({
    "attempts",
    "bakeoffs",
    "reclaim-diffs",
    "otlp",
})

_SIDECAR_SUFFIXES: tuple[str, ...] = ("", "-wal", "-shm", "-journal")

RECALL_VISIBILITY_DECISIONS: tuple[str, ...] = (
    "allow_public",
    "allow_private_local",
    "deny_static_export",
    "deny_private_doc",
    "deny_private_bridge_hop",
)

RECALL_EMBEDDING_SSRF_DECISIONS: tuple[str, ...] = (
    "allow_loopback_embed",
    "deny_invalid_scheme",
    "deny_embedded_credentials",
    "deny_non_loopback_host",
    "deny_redirects_enabled",
    "deny_private_doc_non_loopback",
)

HEBBIAN_REINFORCEMENT_DECISIONS: tuple[str, ...] = (
    "deny_static_export",
    "deny_disabled",
    "deny_readonly_db",
    "deny_private_under_public_query",
    "write_private_table",
    "write_public_table",
)

HEBBIAN_SIGNAL_KINDS: tuple[str, ...] = (
    "anchor_coactivation",
    "neighbor_exposure",
    "followup_open",
    "verified_citation",
)

HEBBIAN_SIGNAL_DECISIONS: tuple[str, ...] = (
    "deny_internal_caller",
    "deny_unconfirmed_neighbor",
    "deny_outside_recall_window",
    "deny_private_under_public_context",
    "reinforce_private",
    "reinforce_public",
)


class RecallError(RuntimeError):
    """Base error for EOS Recall operations."""


class RecallSecurityError(ValueError, RecallError):
    """Raised when symlink, path-escape, or SSRF policy validation fails."""


def evaluate_recall_visibility_gate(
    *,
    is_static_export: bool,
    exclude_private: bool,
    doc_is_private: bool,
    bridge_has_private_hop: bool,
) -> str:
    """Pure finite visibility gate for recall hits and bridge paths (16 states -> 5 decisions)."""
    if is_static_export:
        return "deny_static_export"
    if exclude_private and doc_is_private:
        return "deny_private_doc"
    if exclude_private and bridge_has_private_hop:
        return "deny_private_bridge_hop"
    if doc_is_private:
        return "allow_private_local"
    return "allow_public"


def evaluate_recall_embedding_endpoint_gate(
    *,
    scheme_http_or_https: bool,
    has_credentials: bool,
    resolves_loopback_only: bool,
    redirects_disabled: bool,
    doc_is_private: bool,
) -> str:
    """Pure finite SSRF gate for optional Tier-2 local embedding endpoints (32 states -> 6 decisions)."""
    if not scheme_http_or_https:
        return "deny_invalid_scheme"
    if has_credentials:
        return "deny_embedded_credentials"
    if doc_is_private and not resolves_loopback_only:
        return "deny_private_doc_non_loopback"
    if not resolves_loopback_only:
        return "deny_non_loopback_host"
    if not redirects_disabled:
        return "deny_redirects_enabled"
    return "allow_loopback_embed"


def evaluate_hebbian_reinforcement_gate(
    is_static_export: bool,
    reinforce_enabled: bool,
    exclude_private: bool,
    edge_touches_private: bool,
    db_writable: bool,
) -> str:
    """Pure finite gate for privacy-partitioned Hebbian edge updates (32 states -> 6 decisions)."""
    if is_static_export:
        return "deny_static_export"
    if not reinforce_enabled:
        return "deny_disabled"
    if not db_writable:
        return "deny_readonly_db"
    if exclude_private and edge_touches_private:
        return "deny_private_under_public_query"
    if edge_touches_private:
        return "write_private_table"
    return "write_public_table"


def evaluate_hebbian_signal_gate(
    signal_kind: str,
    is_internal_anchor_only: bool,
    within_recall_window: bool,
    touches_private: bool,
    exclude_private: bool,
) -> str:
    """Pure finite gate for utility-confirmed Hebbian traversal signals (64 states -> 6 decisions).

    - Internal anchor-only callers (which discard bridges) NEVER reinforce.
    - Unconfirmed neighbor exposures at query time NEVER self-reinforce (they are only recorded
      in the bounded privacy-partitioned exposure window until confirmed by a follow-up open or
      verified citation within the recall TTL).
    - Follow-up opens and verified citations outside the active recall window NEVER reinforce.
    - Private signals under public context are denied; private signals NEVER write public weights.
    """
    if is_internal_anchor_only:
        return "deny_internal_caller"
    kind = str(signal_kind or "").strip().lower()
    if kind == "neighbor_exposure":
        return "deny_unconfirmed_neighbor"
    if kind in ("followup_open", "verified_citation"):
        if not within_recall_window:
            return "deny_outside_recall_window"
    elif kind != "anchor_coactivation":
        return "deny_unconfirmed_neighbor"
    if exclude_private and touches_private:
        return "deny_private_under_public_context"
    if touches_private:
        return "reinforce_private"
    return "reinforce_public"


def compute_hebbian_edge_boost(
    hits: float,
    *,
    last_traversed_epoch: float,
    now_epoch: float,
    half_life_days: float = DEFAULT_HEBBIAN_HALF_LIFE_DAYS,
    gain: float = DEFAULT_HEBBIAN_GAIN,
    max_boost: float = DEFAULT_HEBBIAN_MAX_BOOST,
) -> tuple[float, float]:
    """Compute time-relaxed traversal hits and bounded logarithmic boost in [1.0, max_boost]."""
    dt_days = max(0.0, (float(now_epoch) - float(last_traversed_epoch)) / 86400.0)
    eff_hits = max(0.0, float(hits))
    if float(half_life_days) > 0.0:
        decayed_hits = eff_hits * math.exp(-math.log(2.0) * dt_days / float(half_life_days))
    else:
        decayed_hits = eff_hits
    boost = min(float(max_boost), 1.0 + float(gain) * math.log1p(decayed_hits))
    return decayed_hits, boost


def _resolve_repo_root(repo_root: Path | str) -> Path:
    return Path(repo_root).expanduser().resolve()


def recall_local_dir(repo_root: Path | str) -> Path:
    root = _resolve_repo_root(repo_root)
    return cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local")


def recall_index_path(repo_root: Path | str) -> Path:
    return recall_local_dir(repo_root) / "recall_index.sqlite"


def recall_lock_path(repo_root: Path | str) -> Path:
    return recall_local_dir(repo_root) / "recall_index.lock"


def recall_config_path(repo_root: Path | str) -> Path:
    return recall_local_dir(repo_root) / "recall.yaml"


def _assert_no_symlink_or_escape(candidate: Path, *, boundary_root: Path, label: str) -> Path:
    """Verify ``candidate`` and all ancestors up to ``boundary_root`` are non-symlinks contained in ``boundary_root``."""
    try:
        real_boundary = Path(os.path.realpath(str(boundary_root)))
    except OSError as exc:
        raise RecallSecurityError(f"Failed to resolve boundary root for {label}: {exc}") from exc

    cur = candidate
    for _ in range(64):
        try:
            if os.path.islink(str(cur)) or cur.is_symlink():
                raise RecallSecurityError(f"Refusing symlinked {label} path: {cur}")
        except OSError as exc:
            raise RecallSecurityError(f"Failed to stat {label} path {cur}: {exc}") from exc
        if cur == boundary_root:
            break
        try:
            real_cur = Path(os.path.realpath(str(cur)))
        except OSError as exc:
            raise RecallSecurityError(f"Failed to resolve {label} path {cur}: {exc}") from exc
        if not (real_cur == real_boundary or real_cur.is_relative_to(real_boundary)):
            raise RecallSecurityError(f"Refusing {label} path escaping repository boundary: {candidate}")
        parent = cur.parent
        if parent == cur:
            break
        cur = parent

    try:
        real_cand = Path(os.path.realpath(str(candidate)))
    except OSError as exc:
        raise RecallSecurityError(f"Failed to resolve {label} path {candidate}: {exc}") from exc
    if not (real_cand == real_boundary or real_cand.is_relative_to(real_boundary)):
        raise RecallSecurityError(f"Refusing {label} path escaping repository boundary: {candidate}")
    return real_cand


def _ensure_safe_local_dir(repo_root: Path, *, create: bool = True) -> Path:
    root = _resolve_repo_root(repo_root)
    for cand_name in (".cns-local", ".eos-local"):
        cand = root / cand_name
        if os.path.islink(str(cand)) or cand.is_symlink():
            raise RecallSecurityError(f"Refusing symlinked {cand_name} directory: {cand}")
    local_dir = recall_local_dir(root)
    if local_dir.exists():
        if not local_dir.is_dir():
            raise RecallSecurityError(f"Expected directory at {local_dir}, found non-directory")
    elif create:
        local_dir.mkdir(parents=True, exist_ok=True)
    _assert_no_symlink_or_escape(local_dir, boundary_root=root, label=local_dir.name)
    return local_dir


def _validate_recall_db_paths(repo_root: Path, *, create_dir: bool = True) -> tuple[Path, Path, tuple[Path, ...]]:
    """Validate ``.eos-local/`` and all SQLite DB/WAL/SHM/journal paths prior to opening."""
    local_dir = _ensure_safe_local_dir(repo_root, create=create_dir)
    real_local = Path(os.path.realpath(str(local_dir)))
    db_path = local_dir / "recall_index.sqlite"
    sidecars = tuple(local_dir / f"recall_index.sqlite{suffix}" for suffix in _SIDECAR_SUFFIXES)
    for target in sidecars:
        if os.path.islink(str(target)) or target.is_symlink():
            raise RecallSecurityError(f"Refusing symlinked recall index file: {target}")
        if target.exists() and target.is_dir():
            raise RecallSecurityError(f"Refusing directory at recall index path: {target}")
        _assert_no_symlink_or_escape(target, boundary_root=local_dir, label=target.name)
        real_target = Path(os.path.realpath(str(target)))
        if not real_target.is_relative_to(real_local):
            raise RecallSecurityError(f"Recall index path escapes .eos-local: {target}")
    return local_dir, db_path, sidecars


def _chmod_0600_safe(path: Path) -> None:
    if not path.exists() or os.path.islink(str(path)) or path.is_symlink():
        return
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


@contextmanager
def recall_index_lock(repo_root: Path | str) -> Iterator[None]:
    """Acquire dedicated ``.eos-local/recall_index.lock`` via ``fcntl.flock`` (never nested with epic/board locks)."""
    root = _resolve_repo_root(repo_root)
    local_dir = _ensure_safe_local_dir(root, create=True)
    lock_path = local_dir / "recall_index.lock"
    if os.path.islink(str(lock_path)) or lock_path.is_symlink():
        raise RecallSecurityError(f"Refusing symlinked recall lock file: {lock_path}")
    if lock_path.exists() and lock_path.is_dir():
        raise RecallSecurityError(f"Refusing directory at recall lock path: {lock_path}")
    _assert_no_symlink_or_escape(lock_path, boundary_root=local_dir, label="recall_index.lock")

    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(lock_path), flags, 0o600)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise RecallSecurityError(f"Recall lock target is not a regular file: {lock_path}")
        try:
            os.fchmod(fd, 0o600)
        except OSError:
            pass
        if fcntl is not None:
            fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            yield
        finally:
            if fcntl is not None:
                fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def _get_existing_tables(conn: sqlite3.Connection) -> set[str]:
    return {
        str(row[0])
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'index')").fetchall()
    }


def _get_db_schema_version(conn: sqlite3.Connection, existing_objects: set[str] | None = None) -> int | None:
    objs = existing_objects if existing_objects is not None else _get_existing_tables(conn)
    if "recall_meta" not in objs:
        return 1 if "docs" in objs else None
    row = conn.execute("SELECT value FROM recall_meta WHERE key = 'schema_version'").fetchone()
    if row is None:
        return 1 if "docs" in objs else None
    try:
        return int(str(row[0]).strip())
    except (TypeError, ValueError):
        return 1


def _docs_has_review_columns(conn: sqlite3.Connection) -> bool:
    cols = {str(row[1]) for row in conn.execute("PRAGMA table_info(docs)").fetchall()}
    return {"review_status", "reviewed_by", "reviewed_at"}.issubset(cols)


def _docs_has_provenance_columns(conn: sqlite3.Connection) -> bool:
    cols = {str(row[1]) for row in conn.execute("PRAGMA table_info(docs)").fetchall()}
    return {"author", "provenance_tier", "has_receipt", "receipt_sha_valid"}.issubset(cols)


def _ensure_docs_review_columns(conn: sqlite3.Connection) -> bool:
    """Add review_status provenance columns to existing ``docs`` tables via ``ALTER TABLE``."""
    cols = {str(row[1]) for row in conn.execute("PRAGMA table_info(docs)").fetchall()}
    added = False
    for col_name, col_ddl in (
        ("review_status", "TEXT NOT NULL DEFAULT 'unreviewed'"),
        ("reviewed_by", "TEXT NOT NULL DEFAULT ''"),
        ("reviewed_at", "TEXT NOT NULL DEFAULT ''"),
    ):
        if col_name not in cols:
            conn.execute(f"ALTER TABLE docs ADD COLUMN {col_name} {col_ddl}")
            added = True
    return added


def _ensure_docs_provenance_columns(conn: sqlite3.Connection) -> bool:
    """Add v2.4.0 author and provenance_tier columns to existing ``docs`` tables via ``ALTER TABLE``."""
    cols = {str(row[1]) for row in conn.execute("PRAGMA table_info(docs)").fetchall()}
    added = False
    for col_name, col_ddl in (
        ("author", "TEXT NOT NULL DEFAULT ''"),
        ("provenance_tier", "TEXT NOT NULL DEFAULT 'unverified_claim'"),
        ("has_receipt", "INTEGER NOT NULL DEFAULT 0"),
        ("receipt_sha_valid", "INTEGER NOT NULL DEFAULT 0"),
    ):
        if col_name not in cols:
            conn.execute(f"ALTER TABLE docs ADD COLUMN {col_name} {col_ddl}")
            added = True
    return added


def _db_needs_migration(conn: sqlite3.Connection) -> bool:
    objs = _get_existing_tables(conn)
    if not objs or "docs" not in objs:
        return True
    ver = _get_db_schema_version(conn, objs)
    if ver != SCHEMA_VERSION:
        return True
    required = {"doc_chunks", "doc_chunks_private", "idx_edges_src", "idx_edges_dst"}
    if not required.issubset(objs):
        return True
    if not _docs_has_review_columns(conn) or not _docs_has_provenance_columns(conn):
        return True
    if "recall_meta" not in objs:
        return True
    prov_row = conn.execute(
        "SELECT value FROM recall_meta WHERE key = 'provenance_tier_v'"
    ).fetchone()
    return prov_row is None or str(prov_row[0]) != PROVENANCE_TIER_SCHEMA_MARKER


def _drop_recall_tables_for_migration(conn: sqlite3.Connection) -> None:
    for tbl in (
        "doc_chunks",
        "doc_chunks_private",
        "fts_public",
        "fts_private",
        "doc_meta",
        "edges",
        "docs",
        "recall_meta",
    ):
        conn.execute(f"DROP TABLE IF EXISTS {tbl}")


def _create_chunk_tables(conn: sqlite3.Connection) -> str:
    try:
        conn.executescript(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS doc_chunks USING fts5(
                doc_id UNINDEXED,
                chunk_idx UNINDEXED,
                title,
                body,
                tokens_meta,
                tokenize='porter unicode61'
            );

            CREATE VIRTUAL TABLE IF NOT EXISTS doc_chunks_private USING fts5(
                doc_id UNINDEXED,
                chunk_idx UNINDEXED,
                title,
                body,
                tokens_meta,
                tokenize='porter unicode61'
            );
            """
        )
        return "fts5"
    except sqlite3.OperationalError:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS doc_chunks (
                doc_id TEXT NOT NULL,
                chunk_idx INTEGER NOT NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                tokens_meta TEXT NOT NULL,
                PRIMARY KEY (doc_id, chunk_idx)
            );

            CREATE TABLE IF NOT EXISTS doc_chunks_private (
                doc_id TEXT NOT NULL,
                chunk_idx INTEGER NOT NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                tokens_meta TEXT NOT NULL,
                PRIMARY KEY (doc_id, chunk_idx)
            );
            """
        )
        return "table"


def _init_recall_schema(conn: sqlite3.Connection) -> None:
    objs = _get_existing_tables(conn)
    if "docs" in objs:
        cur_ver = _get_db_schema_version(conn, objs)
        if cur_ver != SCHEMA_VERSION or not {"doc_chunks", "doc_chunks_private", "idx_edges_src"}.issubset(objs):
            _drop_recall_tables_for_migration(conn)

    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS docs (
            doc_id TEXT PRIMARY KEY,
            kind TEXT NOT NULL,
            epic_id TEXT NOT NULL,
            card_id TEXT NOT NULL,
            status TEXT NOT NULL,
            visibility TEXT NOT NULL,
            is_private INTEGER NOT NULL,
            standing INTEGER NOT NULL,
            updated_epoch REAL NOT NULL,
            rel_path TEXT NOT NULL,
            mtime_ns INTEGER NOT NULL,
            sha256 TEXT NOT NULL,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            tokens_meta TEXT NOT NULL,
            review_status TEXT NOT NULL DEFAULT 'unreviewed',
            reviewed_by TEXT NOT NULL DEFAULT '',
            reviewed_at TEXT NOT NULL DEFAULT '',
            author TEXT NOT NULL DEFAULT '',
            provenance_tier TEXT NOT NULL DEFAULT 'unverified_claim',
            has_receipt INTEGER NOT NULL DEFAULT 0,
            receipt_sha_valid INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS doc_meta (
            doc_id TEXT PRIMARY KEY,
            meta_json TEXT NOT NULL
        );

        CREATE VIRTUAL TABLE IF NOT EXISTS fts_public USING fts5(
            doc_id UNINDEXED,
            title,
            body,
            tokens_meta,
            tokenize='porter unicode61'
        );

        CREATE VIRTUAL TABLE IF NOT EXISTS fts_private USING fts5(
            doc_id UNINDEXED,
            title,
            body,
            tokens_meta,
            tokenize='porter unicode61'
        );

        CREATE TABLE IF NOT EXISTS edges (
            src_id TEXT NOT NULL,
            dst_id TEXT NOT NULL,
            rel TEXT NOT NULL,
            weight REAL NOT NULL,
            PRIMARY KEY (src_id, dst_id, rel)
        );

        CREATE INDEX IF NOT EXISTS idx_edges_src ON edges(src_id, dst_id);
        CREATE INDEX IF NOT EXISTS idx_edges_dst ON edges(dst_id, src_id);
        CREATE INDEX IF NOT EXISTS idx_edges_rel ON edges(rel, src_id, dst_id);

        CREATE TABLE IF NOT EXISTS doc_vectors (
            doc_id TEXT NOT NULL,
            model TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            vec BLOB NOT NULL,
            PRIMARY KEY (doc_id, model)
        );

        CREATE TABLE IF NOT EXISTS recall_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS edge_reinforcement_public (
            src_id TEXT NOT NULL,
            dst_id TEXT NOT NULL,
            rel TEXT NOT NULL,
            hits REAL NOT NULL,
            weight_boost REAL NOT NULL,
            last_traversed_epoch REAL NOT NULL,
            PRIMARY KEY (src_id, dst_id, rel)
        );

        CREATE TABLE IF NOT EXISTS edge_reinforcement_private (
            src_id TEXT NOT NULL,
            dst_id TEXT NOT NULL,
            rel TEXT NOT NULL,
            hits REAL NOT NULL,
            weight_boost REAL NOT NULL,
            last_traversed_epoch REAL NOT NULL,
            PRIMARY KEY (src_id, dst_id, rel)
        );

        CREATE TABLE IF NOT EXISTS recall_recent_exposures_public (
            target_doc_id TEXT NOT NULL,
            src_id TEXT NOT NULL,
            dst_id TEXT NOT NULL,
            rel TEXT NOT NULL,
            exposed_epoch REAL NOT NULL,
            PRIMARY KEY (target_doc_id, src_id, dst_id, rel)
        );

        CREATE TABLE IF NOT EXISTS recall_recent_exposures_private (
            target_doc_id TEXT NOT NULL,
            src_id TEXT NOT NULL,
            dst_id TEXT NOT NULL,
            rel TEXT NOT NULL,
            exposed_epoch REAL NOT NULL,
            PRIMARY KEY (target_doc_id, src_id, dst_id, rel)
        );
        """
    )
    _ensure_docs_review_columns(conn)
    _ensure_docs_provenance_columns(conn)
    chunk_mode = _create_chunk_tables(conn)
    conn.execute(
        "INSERT OR REPLACE INTO recall_meta(key, value) VALUES (?, ?)",
        ("schema_version", str(SCHEMA_VERSION)),
    )
    conn.execute(
        "INSERT OR REPLACE INTO recall_meta(key, value) VALUES (?, ?)",
        ("doc_chunks_mode", chunk_mode),
    )


def _open_recall_db(
    repo_root: Path,
    *,
    create: bool = True,
    init_schema: bool = True,
) -> sqlite3.Connection | None:
    """Safely open ``.eos-local/recall_index.sqlite`` with ``O_NOFOLLOW``, ``0o600``, WAL, and no extensions.

    ``init_schema=False`` skips the recall-corpus schema init/migration (the card index owns its own tables).
    """
    root = _resolve_repo_root(repo_root)
    local_dir = recall_local_dir(root)
    if not create and not local_dir.exists() and not any(os.path.islink(str(root / c)) or (root / c).is_symlink() for c in (".cns-local", ".eos-local")):
        return None
    _local_dir, db_path, sidecars = _validate_recall_db_paths(root, create_dir=create)
    if not create and not db_path.exists() and not os.path.islink(str(db_path)) and not db_path.is_symlink():
        return None

    open_flags = os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    if create:
        open_flags |= os.O_CREAT
    opened_readonly = False
    try:
        fd = os.open(str(db_path), open_flags, 0o600)
    except PermissionError:
        if create:
            raise
        ro_flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(db_path), ro_flags)
        opened_readonly = True
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise RecallSecurityError(f"Recall DB path is not a regular file: {db_path}")
        if not opened_readonly:
            try:
                os.fchmod(fd, 0o600)
            except OSError:
                pass
    finally:
        os.close(fd)

    if os.path.islink(str(db_path)) or db_path.is_symlink():
        raise RecallSecurityError(f"Refusing symlinked recall DB path: {db_path}")

    if opened_readonly:
        wal_path = db_path.parent / f"{db_path.name}-wal"
        has_active_wal = wal_path.exists() and wal_path.stat().st_size > 0
        ro_params = "mode=ro" if has_active_wal else "mode=ro&immutable=1"
        uri = f"file:{urllib.parse.quote(str(db_path))}?{ro_params}"
        conn = sqlite3.connect(uri, uri=True, timeout=5.0)
    else:
        conn = sqlite3.connect(str(db_path), timeout=5.0)
    conn.row_factory = sqlite3.Row
    if hasattr(conn, "enable_load_extension"):
        conn.enable_load_extension(False)

    if opened_readonly:
        conn.execute("PRAGMA busy_timeout=5000;")
        conn.execute("PRAGMA query_only=ON;")
    else:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA busy_timeout=5000;")

    for sc in sidecars:
        if os.path.islink(str(sc)) or sc.is_symlink():
            conn.close()
            raise RecallSecurityError(f"Refusing symlinked recall sidecar file: {sc}")
        if not opened_readonly:
            _chmod_0600_safe(sc)

    if create and init_schema and not opened_readonly:
        _init_recall_schema(conn)
        conn.commit()
    return conn


def _parse_epoch(raw: Any, *, fallback_epoch: float) -> float:
    if raw is None:
        return fallback_epoch
    s = str(raw).strip().strip("*_`")
    if not s:
        return fallback_epoch
    # Handle trailing TZ markers like "2026-12-09 08:39 ET" or ISO Z
    s_norm = re.sub(r"\s+(?:ET|EST|EDT|UTC)$", "", s, flags=re.IGNORECASE).strip()
    if s_norm.endswith("Z"):
        s_norm = s_norm[:-1] + "+00:00"
    for candidate in (s_norm, s_norm[:19], s_norm[:16], s_norm[:10]):
        if not candidate:
            continue
        try:
            dt = datetime.fromisoformat(candidate)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.timestamp()
        except ValueError:
            pass
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(s_norm[:19], fmt).replace(tzinfo=timezone.utc)
            return dt.timestamp()
        except ValueError:
            continue
    return fallback_epoch


def midnight_et_epoch(*, now_epoch: float | None = None) -> float:
    """Return the Unix epoch of midnight (00:00:00) today in ``America/New_York``."""
    now_ts = time.time() if now_epoch is None else float(now_epoch)
    dt_et = datetime.fromtimestamp(now_ts, tz=_ET_TZ)
    return datetime(dt_et.year, dt_et.month, dt_et.day, 0, 0, 0, tzinfo=_ET_TZ).timestamp()


def parse_since_cutoff_epoch(since: str, *, now_epoch: float | None = None) -> float:
    """Parse ``<N><s|m|h|d|w>``, ``YYYY-MM-DD``, or ``ISO8601`` into a Unix cutoff epoch."""
    raw = str(since or "").strip()
    if not raw:
        raise ValueError("since filter cannot be empty")
    now_ts = time.time() if now_epoch is None else float(now_epoch)
    m_rel = _SINCE_REL_RE.fullmatch(raw)
    if m_rel:
        amount = float(m_rel.group(1))
        unit = m_rel.group(2).lower()
        mult = {"s": 1.0, "m": 60.0, "h": 3600.0, "d": 86400.0, "w": 604800.0}[unit]
        return now_ts - amount * mult

    tz_match = re.search(r"\s+(ET|EST|EDT|UTC)$", raw, flags=re.IGNORECASE)
    tz_tag = tz_match.group(1).upper() if tz_match else ""
    s_norm = raw[: tz_match.start()].strip() if tz_match else raw
    if s_norm.endswith("Z"):
        s_norm = s_norm[:-1] + "+00:00"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s_norm):
        try:
            d = datetime.strptime(s_norm, "%Y-%m-%d")
            return datetime(d.year, d.month, d.day, 0, 0, 0, tzinfo=_ET_TZ).timestamp()
        except ValueError as exc:
            raise ValueError(f"invalid since date {since!r}") from exc
    try:
        dt = datetime.fromisoformat(s_norm)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc if tz_tag == "UTC" else _ET_TZ)
        return dt.timestamp()
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            dt = datetime.strptime(s_norm, fmt)
            dt = dt.replace(tzinfo=timezone.utc if tz_tag == "UTC" else _ET_TZ)
            return dt.timestamp()
        except ValueError:
            continue
    raise ValueError(
        f"invalid since filter {since!r}; use <N><m|h|d|w>, YYYY-MM-DD, or ISO8601"
    )


def _parse_card_updated_epoch(card: Any) -> float:
    """Parse card frontmatter timestamp (0.0 when absent so SQLite falls back to mtime)."""
    upd_raw = str(card.opt("updated") or "").strip()
    upd_ep = _parse_epoch_et_aware(upd_raw, fallback=0.0) if upd_raw else 0.0
    if upd_ep > 0.0 and re.fullmatch(r"\d{4}-\d{2}-\d{2}", upd_raw):
        upd_date = datetime.fromtimestamp(upd_ep, tz=_ET_TZ).date()
        for alt_key in ("completed", "claimed_at", "started"):
            alt_raw = str(card.opt(alt_key) or "").strip()
            if not alt_raw:
                continue
            alt_ep = _parse_epoch_et_aware(alt_raw, fallback=0.0)
            if alt_ep > upd_ep and datetime.fromtimestamp(alt_ep, tz=_ET_TZ).date() == upd_date:
                upd_ep = alt_ep
        return upd_ep
    if upd_ep > 0.0:
        return upd_ep
    for key in ("completed", "claimed_at", "started", "created"):
        raw_val = str(card.opt(key) or "").strip()
        if raw_val:
            ep = _parse_epoch_et_aware(raw_val, fallback=0.0)
            if ep > 0.0:
                return ep
    return 0.0


def _parse_epoch_et_aware(raw: Any, *, fallback: float = 0.0) -> float:
    s = str(raw or "").strip().strip("*_`")
    if not s:
        return fallback
    tz_match = re.search(r"\s+(ET|EST|EDT|UTC)$", s, flags=re.IGNORECASE)
    tz_tag = tz_match.group(1).upper() if tz_match else ""
    s_norm = s[: tz_match.start()].strip() if tz_match else s
    if s_norm.endswith("Z"):
        s_norm = s_norm[:-1] + "+00:00"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s_norm):
        try:
            d = datetime.strptime(s_norm, "%Y-%m-%d")
            return datetime(d.year, d.month, d.day, 0, 0, 0, tzinfo=_ET_TZ).timestamp()
        except ValueError:
            return fallback
    for candidate in (s_norm, s_norm[:19], s_norm[:16]):
        if not candidate:
            continue
        try:
            dt = datetime.fromisoformat(candidate)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc if tz_tag == "UTC" else _ET_TZ)
            return dt.timestamp()
        except ValueError:
            pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            dt = datetime.strptime(s_norm[:19], fmt)
            dt = dt.replace(tzinfo=timezone.utc if tz_tag == "UTC" else _ET_TZ)
            return dt.timestamp()
        except ValueError:
            continue
    return fallback


def _norm_sha256_prefixed(raw: Any) -> str:
    s = str(raw or "").strip()
    m = _SHA256_HEX_RE.fullmatch(s)
    return f"sha256:{m.group(1).lower()}" if m else ""


def _hash_regular_file_sha256_prefixed(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return f"sha256:{h.hexdigest()}"


def _load_verify_receipts_mirror_for_recall(
    repo_root: Path,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, list[dict[str, Any]]]]:
    """Safely load ``.cns-local/verify_receipts.jsonl`` (or ``.eos-local/...``) without following symlinks."""
    by_sha: dict[str, list[dict[str, Any]]] = {}
    by_uid: dict[str, list[dict[str, Any]]] = {}
    roots: list[Path] = [repo_root]
    if cns_worktree is not None:
        try:
            prim = Path(cns_worktree.resolve_primary_repo_root(repo_root))
            if prim != repo_root:
                roots.append(prim)
        except Exception:  # noqa: BLE001
            pass

    seen_files: set[Path] = set()
    for base_root in roots:
        for dir_name in (".cns-local", ".eos-local"):
            ldir = base_root / dir_name
            if not ldir.exists() or os.path.islink(str(ldir)) or ldir.is_symlink() or not ldir.is_dir():
                continue
            mirror_path = ldir / "verify_receipts.jsonl"
            if not mirror_path.exists() or os.path.islink(str(mirror_path)) or mirror_path.is_symlink() or not mirror_path.is_file():
                continue
            try:
                _assert_no_symlink_or_escape(mirror_path, boundary_root=base_root, label="verify_receipts.jsonl")
                res_m = Path(os.path.realpath(str(mirror_path)))
            except (OSError, RecallSecurityError):
                continue
            if res_m in seen_files:
                continue
            seen_files.add(res_m)
            try:
                raw_lines = res_m.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            for ln in raw_lines:
                s = ln.strip()
                if not s:
                    continue
                try:
                    row = json.loads(s)
                except ValueError:
                    continue
                if not isinstance(row, dict):
                    continue
                sha = _norm_sha256_prefixed(row.get("receipt_sha256"))
                if not sha:
                    continue
                norm_row = dict(row)
                norm_row["receipt_sha256"] = sha
                by_sha.setdefault(sha, []).append(norm_row)
                uid = str(norm_row.get("card_uid") or "").strip()
                if uid:
                    by_uid.setdefault(uid, []).append(norm_row)
    return by_sha, by_uid


def provenance_tier_multiplier(provenance_tier: Any, review_status: Any = "unreviewed") -> float:
    """Return deterministic recall ranking multiplier for ``provenance_tier`` + ``review_status``."""
    tier = str(provenance_tier or "").strip().lower()
    rs = str(review_status or "").strip().lower()
    if tier == "verified_by_receipt":
        return 1.30 if rs == "reviewed" else 1.25
    if tier == "human_reviewed":
        return 1.15
    if tier == "draft_note":
        return 0.75
    if tier == "unverified_claim":
        return 1.0
    return cns_review.provenance_ranking_multiplier(rs)


def _resolve_receipt_file_safe(root: Path, ep_root: Path | None, raw_ref: str) -> Path | None:
    clean = cns_board.normalize_owned_path(str(raw_ref or "").strip())
    if not clean or ".." in clean.split("/") or clean.startswith("/"):
        return None
    real_root = Path(os.path.realpath(str(root)))
    cands: list[Path] = []
    if ep_root is not None:
        cands.extend([ep_root / clean, ep_root / "evidence" / clean])
    cands.append(root / clean)
    for cand in cands:
        try:
            if not cand.exists() or os.path.islink(str(cand)) or cand.is_symlink() or not cand.is_file():
                continue
            _assert_no_symlink_or_escape(cand, boundary_root=root, label=cand.name)
            res = Path(os.path.realpath(str(cand)))
            if res.is_relative_to(real_root):
                return res
        except (OSError, RecallSecurityError):
            continue
    return None


def derive_provenance_tier(
    *,
    meta: dict[str, Any] | None,
    review_status: str,
    mirror_by_sha: dict[str, Any],
    mirror_by_uid: dict[str, list[dict[str, Any]]],
    uid: str,
    epic_id: str,
    card_id: str,
    root: Path,
    ep_root: Path | None = None,
) -> dict[str, Any]:
    """Derive ``provenance_tier`` strictly from structured ``evidence_hashes`` + ``verify_receipts.jsonl`` + ``review_status``."""
    m = meta if isinstance(meta, dict) else {}
    rs = str(review_status or "unreviewed").strip().lower()
    if rs not in cns_review.VALID_REVIEW_STATUSES:
        rs = "unreviewed"

    ev_hashes_raw = m.get("evidence_hashes")
    ev_hashes: dict[str, str] = {}
    if isinstance(ev_hashes_raw, dict):
        for k, v in ev_hashes_raw.items():
            norm_sha = _norm_sha256_prefixed(v)
            if k is not None and norm_sha:
                ev_hashes[cns_board.normalize_owned_path(str(k).strip())] = norm_sha

    raw_ev = m.get("evidence")
    ev_list = [str(x).strip() for x in raw_ev] if isinstance(raw_ev, list) else []

    has_receipt = bool(
        any(_VERIFY_RECEIPT_NAME_RE.search(k) for k in ev_hashes)
        or any(_VERIFY_RECEIPT_NAME_RE.search(e) for e in ev_list)
        or bool(mirror_by_uid.get(uid))
    )
    receipt_sha_valid = False

    for ref_key, expected_sha in ev_hashes.items():
        raw_entry = mirror_by_sha.get(expected_sha)
        if raw_entry is None:
            continue
        cand_rows = raw_entry if isinstance(raw_entry, list) else [raw_entry]
        for mrow in cand_rows:
            if not isinstance(mrow, dict):
                continue
            m_uid = str(mrow.get("card_uid") or "").strip()
            m_cid = str(mrow.get("card_id") or "").strip()
            m_epic = str(mrow.get("epic") or "").strip()
            uid_ok = (m_uid == uid) if m_uid else (m_cid == card_id and (not m_epic or m_epic == epic_id))
            if not uid_ok:
                continue
            m_status = str(mrow.get("status") or "").strip().upper()
            if m_status != "PASS":
                continue
            if mrow.get("exit_code") is not None:
                try:
                    if int(mrow["exit_code"]) != 0:
                        continue
                except (TypeError, ValueError):
                    continue
            # Verify on-disk receipt file digest if the receipt file is present on disk
            disk_path = _resolve_receipt_file_safe(root, ep_root, ref_key)
            if disk_path is None and mrow.get("receipt_path"):
                disk_path = _resolve_receipt_file_safe(root, ep_root, str(mrow["receipt_path"]))
            if disk_path is not None:
                try:
                    if _hash_regular_file_sha256_prefixed(disk_path) != expected_sha:
                        continue
                except OSError:
                    continue
            receipt_sha_valid = True
            has_receipt = True
            break
        if receipt_sha_valid:
            break

    if rs == "draft":
        tier = "draft_note"
    elif receipt_sha_valid:
        tier = "verified_by_receipt"
    elif rs == "reviewed":
        tier = "human_reviewed"
    else:
        tier = "unverified_claim"

    mult = provenance_tier_multiplier(tier, rs)
    return {
        "provenance_tier": tier,
        "provenance_tag": tier,
        "provenance_multiplier": mult,
        "has_receipt": has_receipt,
        "receipt_sha_valid": receipt_sha_valid,
    }


def _card_acceptance_present(card: Any) -> bool:
    """Return True when the card has a non-empty, non-placeholder ``## Acceptance`` section."""
    acc_raw = epic_mod.section_text(card.body or "", "Acceptance") or ""
    ph = getattr(epic_mod, "PLACEHOLDER_ACCEPTANCE", "<What 'done' means for this card, checkably.>")
    acc_clean = acc_raw.replace(ph, "").strip()
    for ln in acc_clean.splitlines():
        item = ln.lstrip("-* ").strip()
        if item and not (item.startswith("<") and item.endswith(">")):
            return True
    return False


def _is_forbidden_recall_rel(rel_path: str, *, allow_private_stream_md: bool = True) -> bool:
    norm = rel_path.replace("\\", "/").lstrip("/")
    if not norm:
        return True
    parts = tuple(p for p in norm.split("/") if p)
    if not parts:
        return True
    if cns_site._is_forbidden_doc_path(parts, allow_private_stream_md=allow_private_stream_md):
        return True
    if parts[0] in (".cns-local", ".eos-local"):
        if len(parts) < 3 or parts[1] not in ("streams", "private"):
            return True
        if len(parts) >= 3 and parts[1] in _FORBIDDEN_EOS_LOCAL_SUBDIRS:
            return True
        if parts[-1].startswith(("recall", "usage_ledger", "finops_", "otlp", "verify_receipts")):
            return True
    for meta_name in ("_cns", "_eos"):
        if meta_name in parts:
            cns_idx = parts.index(meta_name)
            if cns_idx + 1 < len(parts) and parts[cns_idx + 1] == "generated":
                return True
    return False


def _safe_rel_posix(
    path: Path,
    repo_root: Path,
    *,
    real_root: Path | None = None,
) -> str | None:
    try:
        rr = real_root if real_root is not None else Path(os.path.realpath(str(repo_root)))
        real_p = Path(os.path.realpath(str(path)))
        return real_p.relative_to(rr).as_posix()
    except (OSError, ValueError):
        return None


def _is_safe_indexable_file(
    path: Path,
    repo_root: Path,
    *,
    real_root: Path | None = None,
    verified_dirs: set[Path] | None = None,
) -> tuple[bool, str]:
    if os.path.islink(str(path)) or path.is_symlink() or not path.is_file():
        return False, ""
    parent = path.parent
    try:
        if verified_dirs is not None and parent in verified_dirs:
            rr = real_root if real_root is not None else Path(os.path.realpath(str(repo_root)))
            real_p = Path(os.path.realpath(str(path)))
            if not (real_p == rr or real_p.is_relative_to(rr)):
                return False, ""
            rel = real_p.relative_to(rr).as_posix()
        else:
            _assert_no_symlink_or_escape(path, boundary_root=repo_root, label=path.name)
            if verified_dirs is not None:
                verified_dirs.add(parent)
            rel = _safe_rel_posix(path, repo_root, real_root=real_root)
    except (RecallSecurityError, OSError, ValueError):
        return False, ""
    if not rel:
        return False, ""
    if _is_forbidden_recall_rel(rel, allow_private_stream_md=True):
        return False, ""
    return True, rel


def format_chunk_contextual_header(
    doc: dict[str, Any] | Any,
    *,
    chunk_title: str = "",
) -> str:
    """Build a deterministic `$0` contextual header ``[kind · epic/card · status · section]``.

    Strictly reads fields from ``doc`` alone (within its existing public/private
    partition) so private identifiers can never leak into public ``doc_chunks``.
    """
    if isinstance(doc, dict):
        kind_raw = str(doc.get("kind") or "doc").strip() or "doc"
        epic_id = str(doc.get("epic_id") or "").strip()
        card_id = str(doc.get("card_id") or "").strip()
        status_raw = str(doc.get("status") or "active").strip() or "active"
        doc_title = str(doc.get("title") or "").strip()
        rel_path = str(doc.get("rel_path") or doc.get("doc_id") or "").strip()
    else:
        kind_raw = str(getattr(doc, "kind", None) or "doc").strip() or "doc"
        epic_id = str(getattr(doc, "epic_id", None) or "").strip()
        card_id = str(getattr(doc, "card_id", None) or "").strip()
        status_raw = str(getattr(doc, "status", None) or "active").strip() or "active"
        doc_title = str(getattr(doc, "title", None) or "").strip()
        rel_path = str(getattr(doc, "rel_path", None) or getattr(doc, "doc_id", None) or "").strip()

    if epic_id and card_id:
        ref_part = f"{epic_id}/{card_id}"
    elif card_id:
        ref_part = card_id
    elif epic_id:
        ref_part = epic_id
    else:
        ref_part = rel_path or "doc"

    clean_chunk_title = str(chunk_title or "").strip()
    if " · " in clean_chunk_title:
        section_part = clean_chunk_title.split(" · ", 1)[1].strip() or clean_chunk_title
    elif clean_chunk_title and clean_chunk_title != doc_title:
        section_part = clean_chunk_title
    elif doc_title:
        section_part = doc_title
    else:
        section_part = "body"

    def _clean_part(val: str) -> str:
        return " ".join(val.replace("[", "(").replace("]", ")").split())[:120]

    return (
        f"[{_clean_part(kind_raw)} · {_clean_part(ref_part)} "
        f"· {_clean_part(status_raw)} · {_clean_part(section_part)}]"
    )


def _chunk_document_text(
    title: str,
    body: str,
    *,
    target_chars: int = CHUNK_TARGET_CHARS,
    max_chunks: int = MAX_DOC_CHUNKS,
) -> list[tuple[str, str]]:
    """Split markdown document body into bounded semantic chunks ``(chunk_title, chunk_body)``."""
    clean_title = str(title or "").strip()
    clean_body = str(body or "").strip()
    if not clean_body:
        return [(clean_title, clean_title)]

    sections: list[tuple[str, str]] = []
    cur_heading = clean_title
    cur_lines: list[str] = []
    for line in clean_body.splitlines():
        stripped = line.strip()
        if re.match(r"^#{1,6}\s+\S", stripped):
            if cur_lines:
                txt = "\n".join(cur_lines).strip()
                if txt:
                    sections.append((cur_heading, txt))
                cur_lines = []
            heading_txt = re.sub(r"^#{1,6}\s+", "", stripped).strip()
            cur_heading = f"{clean_title} · {heading_txt}" if clean_title and heading_txt != clean_title else (heading_txt or clean_title)
        else:
            cur_lines.append(line)
    if cur_lines:
        txt = "\n".join(cur_lines).strip()
        if txt:
            sections.append((cur_heading, txt))
    if not sections:
        sections = [(clean_title, clean_body)]

    chunks: list[tuple[str, str]] = []
    for sec_title, sec_text in sections:
        if len(sec_text) <= target_chars:
            chunks.append((sec_title, sec_text))
            if len(chunks) >= max_chunks:
                break
            continue
        paras = [p.strip() for p in re.split(r"\n\s*\n", sec_text) if p.strip()]
        buf = ""
        for para in paras:
            if len(para) > target_chars:
                if buf:
                    chunks.append((sec_title, buf))
                    buf = ""
                    if len(chunks) >= max_chunks:
                        break
                for start in range(0, len(para), target_chars):
                    chunks.append((sec_title, para[start : start + target_chars]))
                    if len(chunks) >= max_chunks:
                        break
                if len(chunks) >= max_chunks:
                    break
            elif not buf:
                buf = para
            elif len(buf) + 2 + len(para) <= target_chars:
                buf = f"{buf}\n\n{para}"
            else:
                chunks.append((sec_title, buf))
                buf = para
                if len(chunks) >= max_chunks:
                    break
        if buf and len(chunks) < max_chunks:
            chunks.append((sec_title, buf))
        if len(chunks) >= max_chunks:
            break

    return chunks or [(clean_title, clean_body[:target_chars])]


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()


def _discover_all_epics(repo_root: Path) -> list[epic_mod.Epic]:
    root = _resolve_repo_root(repo_root)
    epics: list[epic_mod.Epic] = []
    seen: set[Path] = set()

    def _try_add(ep_dir: Path) -> None:
        if os.path.islink(str(ep_dir)) or ep_dir.is_symlink() or not ep_dir.is_dir():
            return
        try:
            _assert_no_symlink_or_escape(ep_dir, boundary_root=root, label=ep_dir.name)
            res = Path(os.path.realpath(str(ep_dir)))
        except (OSError, RecallSecurityError):
            return
        if res in seen:
            return
        if not any((res / m / "work").is_dir() for m in ("_cns", "_eos")):
            return
        try:
            ep = epic_mod.load_epic(res)
            seen.add(res)
            epics.append(ep)
        except Exception:  # noqa: BLE001
            return

    if any((root / m / "work").is_dir() for m in ("_cns", "_eos")):
        _try_add(root)

    try:
        for ep in epic_mod._iter_repo_epics_for_board(root):
            _try_add(ep.root)
    except Exception:  # noqa: BLE001
        pass

    try:
        _priv_names, _priv_rels, priv_dirs = cns_mcp._collect_private_epic_scope(root)
        for pdir in priv_dirs:
            _try_add(pdir)
    except Exception:  # noqa: BLE001
        pass

    return epics


def _is_private_or_repo_private_visibility(vis_raw: Any) -> bool:
    """Return True for ``private``, ``local_private``, ``repo_private``, or ``tracked``."""
    return str(vis_raw or "").strip().lower() in ("private", "local_private", "repo_private", "tracked")


def _is_private_companion_ref(
    raw_ref: Any,
    *,
    priv_epics: set[str],
    priv_uids: set[str],
    priv_prefixes: list[str],
) -> bool:
    """Return True if ``raw_ref`` names a private epic, private card UID, or private path."""
    s = str(raw_ref or "").strip()
    if not s:
        return False
    norm = s.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    low = norm.lower()
    if (
        ".cns-local/" in low
        or low.startswith(".cns-local")
        or ".eos-local/" in low
        or low.startswith(".eos-local")
        or "internal/private/" in low
        or low.startswith("internal/private")
        or "internal/founder-private/" in low
        or low.startswith("internal/founder-private")
    ):
        return True
    for pfx in priv_prefixes:
        p = str(pfx or "").strip().replace("\\", "/").strip("/")
        if not p:
            continue
        if norm == p or norm.startswith(p + "/") or f"/{p}/" in f"/{norm}/":
            return True
    if s in priv_uids or s in priv_epics:
        return True
    if "/" in s:
        ep_part = s.split("/", 1)[0].strip()
        if ep_part in priv_epics:
            return True
    return False


def _collect_private_scope(repo_root: Path) -> tuple[dict[str, Any], set[str], list[str], set[Path], list[dict[str, Any]]]:
    root = _resolve_repo_root(repo_root)
    policy = cns_privacy.load_privacy_policy(root)
    all_streams = list(cns_privacy._load_all_configured_streams(root))
    try:
        priv_names, priv_rels, priv_dirs_list = cns_mcp._collect_private_epic_scope(root)
    except Exception:  # noqa: BLE001
        priv_names, priv_rels, priv_dirs_list = set(), [], []
    priv_dirs = {Path(os.path.realpath(str(p))) for p in priv_dirs_list}
    return policy, set(priv_names), list(priv_rels), priv_dirs, all_streams


def _rel_matches_private_prefixes(rel_path: str, priv_prefixes: list[str], policy: dict[str, Any]) -> bool:
    norm = cns_board.normalize_owned_path(rel_path)
    if not norm:
        return False
    priv_storage = cns_board.normalize_owned_path(
        str(policy.get("private_storage_root") or cns_privacy.DEFAULT_PRIVATE_STORAGE_ROOT)
    )
    all_prefixes = list(priv_prefixes) + [priv_storage, ".cns-local/streams", ".cns-local/private", ".eos-local/streams", ".eos-local/private", "internal/founder-private"]
    for pref in all_prefixes:
        p = cns_board.normalize_owned_path(pref)
        if not p:
            continue
        if norm == p or norm.startswith(p + "/"):
            return True
    return False


def _extract_md_frontmatter_and_heading(path: Path) -> tuple[dict[str, Any], str, str]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}, "", ""
    fm_text, body, _n = epic_mod.split_front_matter(text)
    meta: dict[str, Any] = {}
    if fm_text:
        try:
            loaded = cns_config.yaml_safe_load(fm_text)
            if isinstance(loaded, dict):
                meta = {str(k): epic_mod.norm_value(v) for k, v in loaded.items()}
        except Exception:  # noqa: BLE001
            meta = {}
    title = str(meta.get("title") or "").strip()
    if not title:
        for line in body.splitlines():
            s = line.strip()
            if s.startswith("# "):
                title = s[2:].strip()
                break
    return meta, title or path.stem, text


def _extract_rel_list(meta: dict[str, Any], key: str) -> list[str]:
    """Extract a list of non-empty string references from card/doc frontmatter."""
    val = meta.get(key)
    if isinstance(val, list):
        return [str(x).strip() for x in val if x is not None and str(x).strip()]
    if isinstance(val, str):
        clean = val.strip()
        if not clean:
            return []
        return [clean]
    return []


def _build_owns_paths_edges_bucketed(
    filtered_owns: list[tuple[str, list[str]]],
    add_edge: Any,
    *,
    max_bucket_degree: int = MAX_PATH_BUCKET_DEGREE,
) -> None:
    """Build ``owns_paths`` edges in O(N) time using inverted path & directory-prefix buckets."""
    if len(filtered_owns) < 2:
        return
    exact_buckets: dict[str, list[str]] = {}
    dir_owner_buckets: dict[str, list[tuple[str, str]]] = {}
    parent_dir_buckets: dict[str, list[str]] = {}
    doc_concrete_paths: list[tuple[str, str]] = []

    def _has_glob(pat: str) -> bool:
        return any(ch in pat for ch in ("*", "?", "[", "]"))

    def _static_prefix(pat: str) -> str:
        parts: list[str] = []
        for seg in pat.split("/"):
            if _has_glob(seg):
                break
            if seg:
                parts.append(seg)
        return "/".join(parts)

    ci = sys.platform == "darwin"
    for doc_id, opaths in filtered_owns:
        for raw_p in opaths:
            p = raw_p.lower() if ci else raw_p
            if not p or p in (".", "*", "**"):
                continue
            exact_buckets.setdefault(p, []).append(doc_id)
            is_glob = _has_glob(p)
            base_seg = p.rsplit("/", 1)[-1]
            is_dir_owner = is_glob or ("." not in base_seg)
            if is_dir_owner:
                pref = _static_prefix(p[:-3] if p.endswith("/**") else p)
                if pref:
                    dir_owner_buckets.setdefault(pref, []).append((doc_id, raw_p))
                target_for_parent = pref or p
                if "/" in target_for_parent:
                    parent = target_for_parent.rsplit("/", 1)[0]
                    if parent:
                        parent_dir_buckets.setdefault(parent, []).append(doc_id)
            else:
                doc_concrete_paths.append((doc_id, raw_p))
                if "/" in p:
                    parent = p.rsplit("/", 1)[0]
                    if parent:
                        parent_dir_buckets.setdefault(parent, []).append(doc_id)

    def _connect_bucket(doc_ids: list[str], weight: float) -> None:
        uniq = list(dict.fromkeys(doc_ids))
        n = len(uniq)
        if n < 2:
            return
        if n <= max_bucket_degree:
            for i in range(n):
                u = uniq[i]
                for j in range(i + 1, n):
                    add_edge(u, uniq[j], "owns_paths", weight)
            return
        # Cap large bucket degree so shared directories like tests/ remain strictly O(N).
        half_deg = max(1, min(max_bucket_degree // 2, 4))
        for i in range(n):
            u = uniq[i]
            for step in range(1, half_deg + 1):
                v = uniq[(i + step) % n]
                if u != v:
                    a, b = (u, v) if u < v else (v, u)
                    add_edge(a, b, "owns_paths", weight)

    exact_weight = RELATION_WEIGHTS["owns_paths"]
    parent_weight = round(exact_weight * 0.75, 4)
    for docs_in_bucket in exact_buckets.values():
        _connect_bucket(docs_in_bucket, exact_weight)

    owner_fanout: dict[str, int] = {}
    if dir_owner_buckets:
        for doc_id, raw_p in doc_concrete_paths:
            p = raw_p.lower() if ci else raw_p
            parts = p.split("/")
            for depth in range(len(parts) - 1, 0, -1):
                anc = "/".join(parts[:depth])
                owners = dir_owner_buckets.get(anc)
                if not owners:
                    continue
                for owner_doc, owner_pat in owners[:max_bucket_degree]:
                    if owner_doc == doc_id:
                        continue
                    cnt = owner_fanout.get(owner_doc, 0)
                    if cnt >= max_bucket_degree:
                        continue
                    if cns_board.paths_overlap(owner_pat, raw_p):
                        a, b = (owner_doc, doc_id) if owner_doc < doc_id else (doc_id, owner_doc)
                        add_edge(a, b, "owns_paths", exact_weight)
                        owner_fanout[owner_doc] = cnt + 1

    for docs_in_parent in parent_dir_buckets.values():
        _connect_bucket(docs_in_parent, parent_weight)


def _epic_private_flag(
    root: Path,
    ep_root: Path,
    epic_id: str,
    *,
    policy: dict[str, Any],
    all_streams: list[dict[str, Any]],
    priv_names: set[str],
    priv_dirs: set[Path],
) -> tuple[bool, dict[str, Any] | None]:
    """Return ``(is_private, owning_stream)`` for one epic (single source of truth for recall + card index)."""
    ep_real = Path(os.path.realpath(str(ep_root)))
    owning_stream = cns_privacy._resolve_stream_for_epic(ep_root, root, all_streams)
    owning_stream_vis = str(
        (owning_stream or {}).get("_normalized_visibility") or (owning_stream or {}).get("visibility") or ""
    ).strip().lower()
    is_private = bool(
        ep_real in priv_dirs
        or epic_id in priv_names
        or _is_private_or_repo_private_visibility(owning_stream_vis)
        or cns_privacy.is_epic_in_private_stream(
            root,
            ep_root,
            policy=policy,
            configured_streams=all_streams,
        )
    )
    return is_private, owning_stream


def _card_private_flag(
    root: Path,
    card: Any,
    rel_path: str,
    *,
    ep_is_private: bool,
    policy: dict[str, Any],
    priv_rels: list[str],
) -> tuple[bool, str]:
    """Return ``(is_private, visibility)`` for one card (single source of truth for recall + card index)."""
    vis_raw = str(card.opt("visibility") or ("private" if ep_is_private else "public")).strip().lower()
    is_priv = bool(
        ep_is_private
        or _is_private_or_repo_private_visibility(vis_raw)
        or _rel_matches_private_prefixes(rel_path, priv_rels, policy)
        or cns_privacy.card_matches_private_policy(
            visibility=card.opt("visibility"),
            stream_id=card.opt("stream"),
            tags=card.lst("tags"),
            card_meta=card.meta,
            policy=policy,
            repo_root=root,
        )
    )
    return is_priv, vis_raw


def _collect_repo_corpus(repo_root: Path) -> tuple[list[dict[str, Any]], list[tuple[str, str, str, float]]]:
    """Read cards, decisions, specs, watchlists, and ledgers outside any lock."""
    root = _resolve_repo_root(repo_root)
    real_root = Path(os.path.realpath(str(root)))
    verified_dirs: set[Path] = set()
    policy, priv_names, priv_rels, priv_dirs, all_streams = _collect_private_scope(root)
    epics = _discover_all_epics(root)
    mirror_by_sha, mirror_by_uid = _load_verify_receipts_mirror_for_recall(root)

    docs_by_id: dict[str, dict[str, Any]] = {}
    card_lookup: dict[tuple[str, str], str] = {}
    card_id_global: dict[str, list[str]] = {}
    decision_lookup: dict[tuple[str, str], str] = {}
    decision_id_global: dict[str, list[str]] = {}
    spec_lookup: dict[str, str] = {}
    card_edges_pending: list[tuple[str, str, dict[str, Any]]] = []
    decision_edges_pending: list[tuple[str, str, list[str], list[str]]] = []
    card_owns_paths: list[tuple[str, list[str]]] = []
    edges: dict[tuple[str, str, str], float] = {}

    def _add_edge(src: str, dst: str, rel: str, weight: float) -> None:
        if not src or not dst or src == dst:
            return
        key = (src, dst, rel)
        prev = edges.get(key)
        if prev is None or weight > prev:
            edges[key] = weight

    epic_by_rel: list[tuple[str, str, bool]] = []

    for ep in epics:
        ep_real = Path(os.path.realpath(str(ep.root)))
        epic_id = ep.name
        ep_is_private, _owning_stream = _epic_private_flag(
            root,
            ep.root,
            epic_id,
            policy=policy,
            all_streams=all_streams,
            priv_names=priv_names,
            priv_dirs=priv_dirs,
        )
        ep_rel = _safe_rel_posix(ep_real, root, real_root=real_root) or epic_id
        epic_by_rel.append((ep_rel, epic_id, ep_is_private))

        cards, _errs, extras = streams_mod._load_cards_cached(ep, epic_mod)
        for cid, card in cards.items():
            if getattr(card, "error", None):
                continue
            ok, rel_path = _is_safe_indexable_file(
                card.path,
                root,
                real_root=real_root,
                verified_dirs=verified_dirs,
            )
            if not ok:
                continue
            try:
                st = card.path.stat()
                mtime_ns = int(st.st_mtime_ns)
                fallback_epoch = st.st_mtime
            except OSError:
                continue
            raw_text = ""
            if cid in extras and isinstance(extras[cid], tuple) and len(extras[cid]) >= 3:
                raw_text = str(extras[cid][2] or "")
            if not raw_text:
                try:
                    raw_text = card.path.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue

            is_ledger = epic_mod.is_ledger_card(card, repo_root=root)
            kind = "ledger" if is_ledger else "card"
            doc_id = f"{kind}:{epic_id}/{card.id}"
            is_priv, vis_raw = _card_private_flag(
                root,
                card,
                rel_path,
                ep_is_private=ep_is_private,
                policy=policy,
                priv_rels=priv_rels,
            )
            standing_val = 1 if str(card.meta.get("standing") or "").strip().lower() in ("true", "yes", "1") else 0
            updated_raw = (
                card.opt("updated")
                or card.opt("completed")
                or card.opt("started")
                or card.opt("created")
            )
            updated_epoch = _parse_epoch(updated_raw, fallback_epoch=fallback_epoch)
            tags = card.lst("tags")
            owns_paths = cns_board.normalize_owned_paths(card.lst("owns_paths"))
            deps = _extract_rel_list(card.meta, "depends_on")
            dec_refs = _extract_rel_list(card.meta, "decisions")
            spec_refs = _extract_rel_list(card.meta, "spec")
            supersedes_refs = _extract_rel_list(card.meta, "supersedes")
            superseded_by_refs = _extract_rel_list(card.meta, "superseded_by")
            supports_refs = _extract_rel_list(card.meta, "supports")
            derives_from_refs = _extract_rel_list(card.meta, "derives_from")
            refutes_refs = _extract_rel_list(card.meta, "refutes")
            contradicts_refs = _extract_rel_list(card.meta, "contradicts")
            governs_refs = _extract_rel_list(card.meta, "governs")

            promoted_raw = card.meta.get("promoted_from")
            promoted_refs = (
                [str(x) for x in promoted_raw if x]
                if isinstance(promoted_raw, list)
                else ([str(promoted_raw)] if promoted_raw else [])
            )
            if card.opt("moved_to"):
                promoted_refs.append(str(card.opt("moved_to")))

            meta_tokens = " ".join(
                str(x)
                for x in [
                    epic_id,
                    card.id,
                    card.status,
                    card.stage,
                    card.opt("lane") or "",
                    card.opt("stream") or "",
                    card.opt("owner") or "",
                    card.opt("created_by") or "",
                    " ".join(tags),
                    " ".join(owns_paths),
                    " ".join(deps),
                    " ".join(dec_refs),
                    " ".join(spec_refs),
                    " ".join(promoted_refs),
                    " ".join(supersedes_refs),
                    " ".join(superseded_by_refs),
                    " ".join(supports_refs),
                    " ".join(derives_from_refs),
                    " ".join(refutes_refs),
                    " ".join(contradicts_refs),
                    " ".join(governs_refs),
                ]
                if x
            )
            card_norm_meta = dict(card.meta)
            card_norm_meta["status"] = card.status or card_norm_meta.get("status")
            card_review_status = cns_review.normalize_review_status(card_norm_meta)
            card_reviewed_by = (
                str(card.opt("reviewed_by") or "").strip() if card_review_status == "reviewed" else ""
            )
            card_reviewed_at = (
                str(card.opt("reviewed_at") or "").strip() if card_review_status == "reviewed" else ""
            )
            card_author = str(card.opt("author") or card.opt("created_by") or card.opt("owner") or "").strip()
            card_prov = derive_provenance_tier(
                meta=card.meta,
                review_status=card_review_status,
                mirror_by_sha=mirror_by_sha,
                mirror_by_uid=mirror_by_uid,
                uid=f"{epic_id}/{card.id}",
                epic_id=epic_id,
                card_id=card.id,
                root=root,
                ep_root=ep.root,
            )
            meta_dict = {
                "author": card_author,
                "stream": str(card.opt("stream") or "").strip(),
                "tags": tags,
                "stage": card.stage,
                "owns_paths": owns_paths,
                "depends_on": deps,
                "decisions": dec_refs,
                "specs": spec_refs,
                "promoted_from": promoted_refs,
                "supersedes": supersedes_refs,
                "superseded_by": superseded_by_refs,
                "supports": supports_refs,
                "derives_from": derives_from_refs,
                "refutes": refutes_refs,
                "contradicts": contradicts_refs,
                "governs": governs_refs,
                "short_label": card.id,
                "review_status": card_review_status,
                "reviewed_by": card_reviewed_by,
                "reviewed_at": card_reviewed_at,
                "provenance_tier": card_prov["provenance_tier"],
                "has_receipt": card_prov["has_receipt"],
                "receipt_sha_valid": card_prov["receipt_sha_valid"],
            }
            docs_by_id[doc_id] = {
                "doc_id": doc_id,
                "kind": kind,
                "epic_id": epic_id,
                "card_id": card.id,
                "status": card.status or "todo",
                "visibility": vis_raw or "public",
                "is_private": 1 if is_priv else 0,
                "standing": standing_val,
                "updated_epoch": float(updated_epoch),
                "rel_path": rel_path,
                "mtime_ns": mtime_ns,
                "sha256": _sha256_text(raw_text),
                "title": card.title or card.id,
                "body": card.body or "",
                "tokens_meta": meta_tokens,
                "review_status": card_review_status,
                "reviewed_by": card_reviewed_by,
                "reviewed_at": card_reviewed_at,
                "author": card_author,
                "provenance_tier": card_prov["provenance_tier"],
                "has_receipt": 1 if card_prov["has_receipt"] else 0,
                "receipt_sha_valid": 1 if card_prov["receipt_sha_valid"] else 0,
                "meta_dict": meta_dict,
            }
            card_lookup[(epic_id, card.id)] = doc_id
            card_id_global.setdefault(card.id, []).append(doc_id)
            card_edges_pending.append((doc_id, epic_id, meta_dict))
            if owns_paths:
                card_owns_paths.append((doc_id, owns_paths))

        # Decisions in DECISIONS.md
        dec_path = ep.eos / "DECISIONS.md"
        ok_dec, dec_rel = _is_safe_indexable_file(dec_path, root, real_root=real_root, verified_dirs=verified_dirs)
        if ok_dec:
            try:
                dec_stat = dec_path.stat()
                dec_mtime_ns = int(dec_stat.st_mtime_ns)
                dec_fallback_epoch = dec_stat.st_mtime
                dec_file_text = dec_path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                dec_mtime_ns = 0
                dec_fallback_epoch = 0.0
                dec_file_text = ""
            decisions, _dec_errs = streams_mod._load_decisions_cached(ep, epic_mod)
            superseded_ids: set[str] = set()
            for dec in decisions:
                for sid in dec.supersedes():
                    superseded_ids.add(sid)

            for dec in decisions:
                doc_id = f"decision:{epic_id}/{dec.id}"
                raw_status = dec.field_norm("status").strip().lower()
                if raw_status in _REJECTED_STATUSES:
                    status = raw_status
                elif dec.id in superseded_ids:
                    status = "superseded"
                elif dec.flag("standing"):
                    status = "standing"
                else:
                    status = "active"
                standing_val = 1 if dec.flag("standing") else 0
                vis_raw = dec.field_norm("visibility").strip().lower() or ("private" if ep_is_private else "public")
                dec_tags_raw = dec.field_norm("tags")
                dec_tags = [t.strip() for t in re.split(r"[,\s]+", dec_tags_raw.strip("[]")) if t.strip()]
                is_priv = bool(
                    ep_is_private
                    or vis_raw == "private"
                    or _rel_matches_private_prefixes(dec_rel, priv_rels, policy)
                    or cns_privacy.card_matches_private_policy(
                        visibility=vis_raw,
                        stream_id=dec.field_norm("stream") or None,
                        tags=dec_tags,
                        card_meta=None,
                        policy=policy,
                        repo_root=root,
                    )
                )
                date_raw = (
                    dec.field_norm("date/time (ET)")
                    or dec.field_norm("date/time")
                    or dec.field_norm("date")
                    or dec.field_norm("updated")
                    or dec.field_norm("created")
                )
                updated_epoch = _parse_epoch(date_raw, fallback_epoch=dec_fallback_epoch)
                author = dec.field_norm("by").strip()
                meta_tokens = " ".join(
                    str(x)
                    for x in [
                        epic_id,
                        dec.id,
                        status,
                        author,
                        dec.field_norm("scope"),
                        dec.field_norm("source"),
                        " ".join(dec_tags),
                        " ".join(dec.supersedes()),
                        " ".join(dec.amends()),
                    ]
                    if x
                )
                dec_rs_raw = dec.field_norm("review_status").strip().strip("*_`")
                dec_rev_by_raw = dec.field_norm("reviewed_by").strip().strip("*_`")
                dec_rev_at_raw = dec.field_norm("reviewed_at").strip().strip("*_`")
                if not dec_rs_raw and dec.flag("reviewed_by_owner"):
                    dec_rs_raw = "reviewed"
                    if not dec_rev_by_raw:
                        dec_rev_by_raw = "owner"
                dec_review_status = cns_review.normalize_review_status(
                    {
                        "review_status": dec_rs_raw or None,
                        "status": status,
                        "evidence": dec.field_norm("evidence").strip(),
                    }
                )
                dec_reviewed_by = dec_rev_by_raw if dec_review_status == "reviewed" else ""
                dec_reviewed_at = dec_rev_at_raw if dec_review_status == "reviewed" else ""
                dec_prov_tier = (
                    "draft_note"
                    if dec_review_status == "draft"
                    else ("human_reviewed" if dec_review_status == "reviewed" else "unverified_claim")
                )
                meta_dict = {
                    "author": author,
                    "stream": dec.field_norm("stream").strip(),
                    "tags": dec_tags,
                    "visibility": vis_raw,
                    "short_label": dec.id,
                    "review_status": dec_review_status,
                    "reviewed_by": dec_reviewed_by,
                    "reviewed_at": dec_reviewed_at,
                    "provenance_tier": dec_prov_tier,
                    "has_receipt": False,
                    "receipt_sha_valid": False,
                }
                docs_by_id[doc_id] = {
                    "doc_id": doc_id,
                    "kind": "decision",
                    "epic_id": epic_id,
                    "card_id": dec.id,
                    "status": status,
                    "visibility": vis_raw,
                    "is_private": 1 if is_priv else 0,
                    "standing": standing_val,
                    "updated_epoch": float(updated_epoch),
                    "rel_path": dec_rel,
                    "mtime_ns": dec_mtime_ns,
                    "sha256": _sha256_text(dec.text or dec_file_text),
                    "title": dec.title or dec.id,
                    "body": dec.text or "",
                    "tokens_meta": meta_tokens,
                    "review_status": dec_review_status,
                    "reviewed_by": dec_reviewed_by,
                    "reviewed_at": dec_reviewed_at,
                    "author": author,
                    "provenance_tier": dec_prov_tier,
                    "has_receipt": 0,
                    "receipt_sha_valid": 0,
                    "meta_dict": meta_dict,
                }
                decision_lookup[(epic_id, dec.id)] = doc_id
                decision_id_global.setdefault(dec.id, []).append(doc_id)
                decision_edges_pending.append((doc_id, epic_id, dec.supersedes(), dec.amends()))

    # Watchlists & non-epic markdown_dir ledgers
    watchlist_rels: set[str] = set()
    ledger_md_rels: set[str] = set()
    stream_privacy_by_rel: dict[str, bool] = {}

    for rel_w in (
        "specs/WATCHLIST.md",
        "notes/WATCHLIST.md",
        "WATCHLIST.md",
        "internal/notes/STANDARDS_AND_TECH_WATCHLIST.md",
    ):
        cand_w = root / rel_w
        ok_w, norm_w = _is_safe_indexable_file(cand_w, root, real_root=real_root, verified_dirs=verified_dirs)
        if ok_w:
            watchlist_rels.add(norm_w)

    for st_def in all_streams:
        s_kind = str(st_def.get("kind") or "").strip().lower()
        s_cat = str(st_def.get("category") or "").strip().lower()
        s_priv = bool(st_def.get("private", False))
        for rel_s in cns_privacy._stream_paths(st_def, root):
            sp = root / rel_s
            if os.path.islink(str(sp)) or sp.is_symlink():
                continue
            if s_kind == "markdown_table" or s_cat == "watchlist" or Path(rel_s).name.upper() == "WATCHLIST.MD":
                if sp.is_file():
                    ok_s, norm_s = _is_safe_indexable_file(sp, root, real_root=real_root, verified_dirs=verified_dirs)
                    if ok_s:
                        watchlist_rels.add(norm_s)
                        stream_privacy_by_rel[norm_s] = stream_privacy_by_rel.get(norm_s, False) or s_priv
            elif s_kind == "markdown_dir" and sp.is_dir():
                for dirpath, dirnames, filenames in os.walk(sp, followlinks=False):
                    cur = Path(dirpath)
                    dirnames[:] = [
                        d for d in sorted(dirnames)
                        if d not in (".git", "__pycache__", "_cns", "_eos") and not (cur / d).is_symlink()
                    ]
                    for fn in sorted(filenames):
                        if not fn.lower().endswith(".md"):
                            continue
                        fp = cur / fn
                        ok_f, norm_f = _is_safe_indexable_file(fp, root, real_root=real_root, verified_dirs=verified_dirs)
                        if ok_f:
                            if fn.upper() == "WATCHLIST.MD":
                                watchlist_rels.add(norm_f)
                            else:
                                ledger_md_rels.add(norm_f)
                            stream_privacy_by_rel[norm_f] = stream_privacy_by_rel.get(norm_f, False) or s_priv

    def _index_markdown_doc(path: Path, rel_path: str, *, kind: str) -> None:
        doc_id = f"{kind}:{rel_path}"
        if doc_id in docs_by_id:
            return
        try:
            st = path.stat()
            mtime_ns = int(st.st_mtime_ns)
            fallback_epoch = st.st_mtime
        except OSError:
            return
        fm_meta, title, full_text = _extract_md_frontmatter_and_heading(path)
        if not full_text and not title:
            return
        owning_epic = ""
        ep_priv_owner = False
        for ep_rel, ep_id, ep_priv in epic_by_rel:
            if rel_path == ep_rel or rel_path.startswith(ep_rel + "/"):
                owning_epic = ep_id
                ep_priv_owner = ep_priv
                break
        vis_raw = str(fm_meta.get("visibility") or "").strip().lower()
        if not vis_raw and (fm_meta.get("private") is True or str(fm_meta.get("private") or "").lower() in ("true", "yes", "1")):
            vis_raw = "private"
        if not vis_raw:
            vis_raw = "private" if (ep_priv_owner or stream_privacy_by_rel.get(rel_path, False)) else "public"
        raw_tags = fm_meta.get("tags")
        tags = [str(t) for t in raw_tags] if isinstance(raw_tags, list) else []
        is_priv = bool(
            ep_priv_owner
            or stream_privacy_by_rel.get(rel_path, False)
            or _is_private_or_repo_private_visibility(vis_raw)
            or _rel_matches_private_prefixes(rel_path, priv_rels, policy)
            or cns_privacy.card_matches_private_policy(
                visibility=vis_raw,
                stream_id=str(fm_meta.get("stream") or "") or None,
                tags=tags,
                card_meta=fm_meta,
                policy=policy,
                repo_root=root,
            )
        )
        raw_status = str(fm_meta.get("status") or "").strip().lower()
        rel_parts = Path(rel_path).parts
        if not raw_status:
            if "COMPLETE" in rel_parts:
                raw_status = "done"
            elif "DEFERRED" in rel_parts:
                raw_status = "deferred"
            elif kind == "watchlist":
                raw_status = "waiting"
            else:
                raw_status = "active"
        updated_epoch = _parse_epoch(
            fm_meta.get("updated") or fm_meta.get("date") or fm_meta.get("created"),
            fallback_epoch=fallback_epoch,
        )
        standing_val = 1 if str(fm_meta.get("standing") or "").strip().lower() in ("true", "yes", "1") else 0
        author = str(fm_meta.get("created_by") or fm_meta.get("author") or fm_meta.get("owner") or "").strip()
        md_rels: dict[str, list[str]] = {
            rel_key: _extract_rel_list(fm_meta, rel_key)
            for rel_key in CARD_RELATION_FIELDS
        }
        md_owns = cns_board.normalize_owned_paths(_extract_rel_list(fm_meta, "owns_paths"))
        md_norm_meta = dict(fm_meta)
        md_norm_meta["status"] = raw_status
        md_review_status = cns_review.normalize_review_status(md_norm_meta)
        md_reviewed_by = (
            str(fm_meta.get("reviewed_by") or "").strip() if md_review_status == "reviewed" else ""
        )
        md_reviewed_at = (
            str(fm_meta.get("reviewed_at") or "").strip() if md_review_status == "reviewed" else ""
        )
        md_prov = derive_provenance_tier(
            meta=fm_meta,
            review_status=md_review_status,
            mirror_by_sha=mirror_by_sha,
            mirror_by_uid=mirror_by_uid,
            uid=f"{owning_epic}/{path.stem}" if owning_epic else path.stem,
            epic_id=owning_epic,
            card_id=path.stem,
            root=root,
        )
        meta_dict = {
            "author": author,
            "stream": str(fm_meta.get("stream") or "").strip(),
            "tags": tags,
            "visibility": vis_raw,
            "owns_paths": md_owns,
            "short_label": path.stem,
            "review_status": md_review_status,
            "reviewed_by": md_reviewed_by,
            "reviewed_at": md_reviewed_at,
            "provenance_tier": md_prov["provenance_tier"],
            "has_receipt": md_prov["has_receipt"],
            "receipt_sha_valid": md_prov["receipt_sha_valid"],
            **md_rels,
        }
        meta_tokens = " ".join(
            str(x) for x in [owning_epic, path.stem, rel_path, raw_status, author, " ".join(tags)] if x
        )
        docs_by_id[doc_id] = {
            "doc_id": doc_id,
            "kind": kind,
            "epic_id": owning_epic,
            "card_id": path.stem,
            "status": raw_status,
            "visibility": vis_raw,
            "is_private": 1 if is_priv else 0,
            "standing": standing_val,
            "updated_epoch": float(updated_epoch),
            "rel_path": rel_path,
            "mtime_ns": mtime_ns,
            "sha256": _sha256_text(full_text),
            "title": title or path.stem,
            "body": full_text,
            "tokens_meta": meta_tokens,
            "review_status": md_review_status,
            "reviewed_by": md_reviewed_by,
            "reviewed_at": md_reviewed_at,
            "author": author,
            "provenance_tier": md_prov["provenance_tier"],
            "has_receipt": 1 if md_prov["has_receipt"] else 0,
            "receipt_sha_valid": 1 if md_prov["receipt_sha_valid"] else 0,
            "meta_dict": meta_dict,
        }
        if kind == "spec":
            spec_lookup[rel_path] = doc_id
            spec_lookup.setdefault(path.stem, doc_id)
        if any(md_rels.values()):
            card_edges_pending.append((doc_id, owning_epic, meta_dict))
        if md_owns:
            card_owns_paths.append((doc_id, md_owns))

    for rel_w in sorted(watchlist_rels):
        _index_markdown_doc(root / rel_w, rel_w, kind="watchlist")
    for rel_l in sorted(ledger_md_rels - watchlist_rels):
        _index_markdown_doc(root / rel_l, rel_l, kind="ledger")

    # Specs: scan specs/**/*.md (excluding _eos and watchlist) and epic-local spec markdowns
    spec_dirs: list[Path] = []
    if (root / "specs").is_dir() and not (root / "specs").is_symlink():
        spec_dirs.append(root / "specs")
    for ep in epics:
        for cand_dir in (ep.root, ep.root / "specs"):
            if cand_dir.is_dir() and not cand_dir.is_symlink():
                spec_dirs.append(cand_dir)

    seen_spec_rels: set[str] = set()
    for base_dir in spec_dirs:
        if base_dir == root:
            for fp in sorted(base_dir.glob("*.md")):
                ok_f, rel_f = _is_safe_indexable_file(fp, root, real_root=real_root, verified_dirs=verified_dirs)
                if ok_f and rel_f not in watchlist_rels and rel_f not in ledger_md_rels and rel_f not in seen_spec_rels:
                    seen_spec_rels.add(rel_f)
                    _index_markdown_doc(fp, rel_f, kind="spec")
            continue
        for dirpath, dirnames, filenames in os.walk(base_dir, followlinks=False):
            cur = Path(dirpath)
            dirnames[:] = [
                d for d in sorted(dirnames)
                if d not in (".git", "__pycache__", "_cns", "_eos", "evidence") and not (cur / d).is_symlink()
            ]
            for fn in sorted(filenames):
                if not fn.lower().endswith(".md"):
                    continue
                fp = cur / fn
                ok_f, rel_f = _is_safe_indexable_file(fp, root, real_root=real_root, verified_dirs=verified_dirs)
                if not ok_f or rel_f in watchlist_rels or rel_f in ledger_md_rels or rel_f in seen_spec_rels:
                    continue
                seen_spec_rels.add(rel_f)
                _index_markdown_doc(fp, rel_f, kind="spec")

    def _resolve_spec_ref(raw_ref: str, src_epic: str) -> str | None:
        doc_part, _sec = epic_mod.parse_spec_ref(str(raw_ref or "").strip())
        if not doc_part:
            return None
        norm_rel = cns_board.normalize_owned_path(doc_part)
        if norm_rel in spec_lookup:
            return spec_lookup[norm_rel]
        stem = Path(norm_rel).stem
        if stem in spec_lookup:
            return spec_lookup[stem]
        for k_rel, k_id in spec_lookup.items():
            if "/" in k_rel and (k_rel.endswith("/" + norm_rel) or Path(k_rel).stem.startswith(stem + "_")):
                if src_epic and src_epic in k_rel:
                    return k_id
        for k_rel, k_id in spec_lookup.items():
            if Path(k_rel).stem.startswith(stem + "_"):
                return k_id
        return None

    def _resolve_card_ref(ref: str, src_epic: str) -> str | None:
        clean = str(ref or "").strip()
        if not clean:
            return None
        ep_part = src_epic
        kind_part = ""
        if "/" in clean and not clean.lower().endswith(".md"):
            maybe_ep, rest = clean.split("/", 1)
            if (maybe_ep.strip(), rest.strip()) in card_lookup or ":" in rest or maybe_ep.strip().startswith("EPIC"):
                ep_part = maybe_ep.strip()
                clean = rest.strip()
        if ":" in clean:
            k_cand, id_cand = clean.split(":", 1)
            if k_cand.strip() in ("card", "claim", "decision", "spec", "ledger"):
                kind_part = k_cand.strip()
                clean = id_cand.strip()
        if kind_part == "decision" or re.match(r"^D-\d{8}-\d+$", clean):
            hit_dec = decision_lookup.get((ep_part, clean)) or decision_lookup.get((src_epic, clean))
            if hit_dec:
                return hit_dec
            dec_cands = decision_id_global.get(clean) or []
            if len(dec_cands) == 1:
                return dec_cands[0]
        if kind_part == "spec" or clean.lower().endswith(".md"):
            hit_spec = _resolve_spec_ref(clean, src_epic)
            if hit_spec:
                return hit_spec
        hit = card_lookup.get((ep_part, clean))
        if hit:
            return hit
        if ep_part != src_epic:
            hit = card_lookup.get((src_epic, clean))
            if hit:
                return hit
        cands = card_id_global.get(clean) or []
        return cands[0] if len(cands) == 1 else None

    # Strip private-companion metadata and references from public documents before FTS/edge indexing (PRIV-06).
    all_priv_epics: set[str] = set(priv_names)
    all_priv_uids: set[str] = set()
    for d in docs_by_id.values():
        if int(d.get("is_private", 0)) == 1:
            ep_v = str(d.get("epic_id") or "").strip()
            cid_v = str(d.get("card_id") or "").strip()
            if ep_v:
                all_priv_epics.add(ep_v)
            if ep_v and cid_v:
                all_priv_uids.add(f"{ep_v}/{cid_v}")

    _rel_list_keys = (
        "owns_paths",
        "depends_on",
        "decisions",
        "specs",
        "promoted_from",
        "supersedes",
        "superseded_by",
        "supports",
        "derives_from",
        "refutes",
        "contradicts",
        "governs",
    )
    for d in docs_by_id.values():
        if int(d.get("is_private", 0)) == 1:
            continue
        md = d.get("meta_dict")
        if not isinstance(md, dict):
            continue
        md.pop("public_ref", None)
        md.pop("has_private_companion", None)
        for rk in _rel_list_keys:
            vals = md.get(rk)
            if isinstance(vals, list):
                md[rk] = [
                    v
                    for v in vals
                    if not _is_private_companion_ref(
                        v,
                        priv_epics=all_priv_epics,
                        priv_uids=all_priv_uids,
                        priv_prefixes=priv_rels,
                    )
                ]
        if d.get("kind") in ("card", "ledger"):
            rebuilt_parts = [
                str(d.get("epic_id") or ""),
                str(d.get("card_id") or ""),
                str(d.get("status") or ""),
                str(md.get("stage") or ""),
                str(md.get("stream") or ""),
                str(md.get("author") or ""),
                " ".join(str(x) for x in (md.get("tags") or []) if x),
            ]
            for rk in _rel_list_keys:
                rebuilt_parts.append(" ".join(str(x) for x in (md.get(rk) or []) if x))
            d["tokens_meta"] = " ".join(p for p in rebuilt_parts if p)

    for src_doc_id, src_epic, mdict in card_edges_pending:
        for dep in mdict.get("depends_on") or []:
            dst = _resolve_card_ref(dep, src_epic)
            if dst:
                _add_edge(src_doc_id, dst, "depends_on", RELATION_WEIGHTS["depends_on"])
        for prom in mdict.get("promoted_from") or []:
            dst = _resolve_card_ref(prom, src_epic)
            if dst:
                _add_edge(src_doc_id, dst, "promoted_from", RELATION_WEIGHTS["promoted_from"])
        for did in mdict.get("decisions") or []:
            dst = decision_lookup.get((src_epic, str(did).strip()))
            if not dst:
                dec_cands = decision_id_global.get(str(did).strip()) or []
                dst = dec_cands[0] if len(dec_cands) == 1 else None
            if dst:
                _add_edge(src_doc_id, dst, "decisions", RELATION_WEIGHTS["decisions"])
        for sref in mdict.get("specs") or []:
            dst = _resolve_spec_ref(sref, src_epic)
            if dst:
                _add_edge(src_doc_id, dst, "spec", RELATION_WEIGHTS["spec"])
        for rel_name in ("supersedes", "supports", "derives_from", "refutes", "contradicts", "governs"):
            wt = RELATION_WEIGHTS[rel_name]
            for target_ref in mdict.get(rel_name) or []:
                dst = _resolve_card_ref(target_ref, src_epic)
                if dst:
                    _add_edge(src_doc_id, dst, rel_name, wt)
        for sup_by_ref in mdict.get("superseded_by") or []:
            superseder = _resolve_card_ref(sup_by_ref, src_epic)
            if superseder:
                _add_edge(superseder, src_doc_id, "supersedes", RELATION_WEIGHTS["supersedes"])

    for src_dec_id, src_epic, sup_ids, amend_ids in decision_edges_pending:
        for sid in sup_ids:
            dst = decision_lookup.get((src_epic, sid))
            if dst:
                _add_edge(src_dec_id, dst, "supersedes", RELATION_WEIGHTS["supersedes"])
        for aid in amend_ids:
            dst = decision_lookup.get((src_epic, aid))
            if dst:
                _add_edge(src_dec_id, dst, "amends", RELATION_WEIGHTS["amends"])

    # O(N) inverted path & directory-prefix bucket index for owns_paths
    filtered_owns: list[tuple[str, list[str]]] = []
    for doc_id, opaths in card_owns_paths:
        clean_paths = [p for p in opaths if p not in (".", "*", "**")]
        if clean_paths:
            filtered_owns.append((doc_id, clean_paths))
    _build_owns_paths_edges_bucketed(filtered_owns, _add_edge)

    docs_list = [docs_by_id[k] for k in sorted(docs_by_id)]
    edge_list = [(s, d, r, w) for (s, d, r), w in sorted(edges.items())]
    return docs_list, edge_list


_CORPUS_CONFIG_RELS: tuple[str, ...] = (
    "cns/cns_repo_config.yaml",
    "eos/cns_repo_config.yaml",
    "framework/cns_repo_config.yaml",
    "cns_repo_config.yaml",
    ".cns-local/cns_repo_config.yaml",
    ".eos-local/cns_repo_config.yaml",
    # Dual-read legacy v1.x config paths
    "cns/eos_repo_config.yaml",
    "eos/eos_repo_config.yaml",
    "framework/eos_repo_config.yaml",
    "eos_repo_config.yaml",
    ".cns-local/eos_repo_config.yaml",
    ".eos-local/eos_repo_config.yaml",
    "streams.yaml",
    "cns/cns_local_streams.yaml",
    "eos/cns_local_streams.yaml",
    ".cns-local/cns_local_streams.yaml",
    ".eos-local/cns_local_streams.yaml",
    # Dual-read legacy v1.x local stream paths
    "cns/eos_local_streams.yaml",
    "eos/eos_local_streams.yaml",
    ".cns-local/eos_local_streams.yaml",
    ".eos-local/eos_local_streams.yaml",
    ".cns-local/privacy_policy.yaml",
    ".eos-local/privacy_policy.yaml",
)

_CORPUS_WELL_KNOWN_FILES: tuple[str, ...] = (
    "DECISIONS.md",
    "README.md",
    "PROVENANCE.md",
    "specs/WATCHLIST.md",
    "notes/WATCHLIST.md",
    "WATCHLIST.md",
    "internal/notes/STANDARDS_AND_TECH_WATCHLIST.md",
)


def _compute_corpus_stat_signature(repo_root: Path) -> str:
    """Compute a fast stat-only SHA-256 signature of all SwarmCNS corpus/policy files without reading contents."""
    root = _resolve_repo_root(repo_root)
    real_root = Path(os.path.realpath(str(root)))
    entries: list[str] = []
    seen_paths: set[str] = set()
    skip_dirs = {".git", ".hg", ".svn", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "node_modules", ".venv", "venv", "dist", "build"}
    doc_suffixes = (".md", ".yaml", ".yml", ".json", ".jsonl")

    def _record_file(fp: Path) -> None:
        try:
            st = os.lstat(str(fp))
        except OSError:
            return
        if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
            return
        rel = _safe_rel_posix(fp, root, real_root=real_root)
        if not rel or rel in seen_paths:
            return
        seen_paths.add(rel)
        entries.append(f"{rel}:{int(st.st_mtime_ns)}:{int(st.st_ctime_ns)}:{int(st.st_size)}")

    def _walk_dir(base: Path) -> None:
        if base.is_symlink() or not base.is_dir():
            return
        for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
            dp = Path(dirpath)
            dirnames[:] = sorted(
                d for d in dirnames
                if d not in skip_dirs and not (dp / d).is_symlink()
            )
            for fn in sorted(filenames):
                if fn.lower().endswith(doc_suffixes):
                    _record_file(dp / fn)

    for fn in (*_CORPUS_CONFIG_RELS, *_CORPUS_WELL_KNOWN_FILES):
        _record_file(root / fn)
    try:
        with os.scandir(root) as it:
            for de in it:
                if de.name.lower().endswith(".md") and not de.is_symlink() and de.is_file(follow_symlinks=False):
                    _record_file(Path(de.path))
    except OSError:
        pass

    seen_local_dirs: set[Path] = set()
    for local_dir in (recall_local_dir(root), root / ".cns-local", root / ".eos-local"):
        if local_dir in seen_local_dirs or local_dir.is_symlink() or not local_dir.is_dir():
            continue
        seen_local_dirs.add(local_dir)
        try:
            with os.scandir(local_dir) as it:
                for de in it:
                    name_low = de.name.lower()
                    if name_low == "verify_receipts.jsonl" and not de.is_symlink():
                        _record_file(Path(de.path))
                        continue
                    if (
                        name_low.startswith(("recall_index", "usage_ledger", "finops_", "otlp", "verify_receipts", "housekeep_state"))
                        or name_low.endswith((".sqlite", ".sqlite-wal", ".sqlite-shm", ".sqlite-journal", ".lock"))
                    ):
                        continue
                    p = Path(de.path)
                    if de.is_dir(follow_symlinks=False) and not de.is_symlink():
                        _walk_dir(p)
                    elif name_low.endswith(doc_suffixes):
                        _record_file(p)
        except OSError:
            pass

    _walk_dir(root / "specs")
    for ep in _discover_all_epics(root):
        try:
            ep_real = Path(os.path.realpath(str(ep.root)))
        except OSError:
            ep_real = ep.root
        if ep_real == real_root:
            _walk_dir(ep.eos)
            _walk_dir(ep.root / "specs")
        else:
            _walk_dir(ep.root)
    try:
        for st_def in cns_privacy._load_all_configured_streams(root):
            for rel_s in cns_privacy._stream_paths(st_def, root):
                cand = root / rel_s
                if cand.is_dir() and not cand.is_symlink():
                    _walk_dir(cand)
                elif cand.is_file() and not cand.is_symlink():
                    _record_file(cand)
    except Exception:
        pass

    entries.sort()
    h = hashlib.sha256()
    for line in entries:
        h.update(line.encode("utf-8", errors="replace"))
        h.update(b"\n")
    return h.hexdigest()


def build_or_refresh_recall_index(repo_root: Path | str, *, force: bool = False) -> dict[str, Any]:
    """Incrementally build or refresh ``.eos-local/recall_index.sqlite`` from live EOS repo artifacts."""
    root = _resolve_repo_root(repo_root)
    stat_sig = _compute_corpus_stat_signature(root)
    if not force:
        with recall_index_lock(root):
            conn = _open_recall_db(root, create=False)
            if conn is not None:
                try:
                    meta_rows = {
                        str(r[0]): str(r[1])
                        for r in conn.execute(
                            "SELECT key, value FROM recall_meta WHERE key IN ('schema_version', 'corpus_stat_sig', 'contextual_chunk_headers_v', 'review_status_v', 'provenance_tier_v')"
                        ).fetchall()
                    }
                    if (
                        meta_rows.get("schema_version") == str(SCHEMA_VERSION)
                        and meta_rows.get("corpus_stat_sig") == stat_sig
                        and meta_rows.get("contextual_chunk_headers_v") == CONTEXTUAL_CHUNK_HEADER_VERSION
                        and meta_rows.get("review_status_v") == REVIEW_STATUS_SCHEMA_MARKER
                        and meta_rows.get("provenance_tier_v") == PROVENANCE_TIER_SCHEMA_MARKER
                        and _docs_has_review_columns(conn)
                        and _docs_has_provenance_columns(conn)
                    ):
                        total_docs = int(conn.execute("SELECT COUNT(*) FROM docs").fetchone()[0])
                        public_docs = int(conn.execute("SELECT COUNT(*) FROM fts_public").fetchone()[0])
                        private_docs = int(conn.execute("SELECT COUNT(*) FROM fts_private").fetchone()[0])
                        public_chunks = int(conn.execute("SELECT COUNT(*) FROM doc_chunks").fetchone()[0])
                        private_chunks = int(conn.execute("SELECT COUNT(*) FROM doc_chunks_private").fetchone()[0])
                        edge_count = int(conn.execute("SELECT COUNT(*) FROM edges").fetchone()[0])
                        return {
                            "db_path": str(recall_index_path(root)),
                            "schema_version": SCHEMA_VERSION,
                            "indexed": 0,
                            "updated": 0,
                            "removed": 0,
                            "total_docs": total_docs,
                            "public_docs": public_docs,
                            "private_docs": private_docs,
                            "chunk_count": public_chunks + private_chunks,
                            "public_chunks": public_chunks,
                            "private_chunks": private_chunks,
                            "edge_count": edge_count,
                        }
                except sqlite3.OperationalError:
                    # DB may contain only card_index tables prior to recall schema creation.
                    pass
                finally:
                    conn.close()
                    for sc in (
                        recall_index_path(root),
                        recall_local_dir(root) / "recall_index.sqlite-wal",
                        recall_local_dir(root) / "recall_index.sqlite-shm",
                        recall_local_dir(root) / "recall_index.sqlite-journal",
                    ):
                        _chmod_0600_safe(sc)

    # Read all cards/decisions/specs/watchlists/ledgers OUTSIDE recall_index_lock
    docs_list, edge_list = _collect_repo_corpus(root)

    indexed = 0
    updated = 0
    removed = 0

    with recall_index_lock(root):
        conn = _open_recall_db(root, create=True)
        assert conn is not None
        try:
            if not force:
                hdr_row = conn.execute(
                    "SELECT value FROM recall_meta WHERE key = 'contextual_chunk_headers_v'"
                ).fetchone()
                rev_row = conn.execute(
                    "SELECT value FROM recall_meta WHERE key = 'review_status_v'"
                ).fetchone()
                prov_row = conn.execute(
                    "SELECT value FROM recall_meta WHERE key = 'provenance_tier_v'"
                ).fetchone()
                if (
                    hdr_row is None
                    or str(hdr_row[0]) != CONTEXTUAL_CHUNK_HEADER_VERSION
                    or rev_row is None
                    or str(rev_row[0]) != REVIEW_STATUS_SCHEMA_MARKER
                    or prov_row is None
                    or str(prov_row[0]) != PROVENANCE_TIER_SCHEMA_MARKER
                ):
                    force = True
            existing_rows = {
                str(row["doc_id"]): (
                    int(row["mtime_ns"]),
                    str(row["sha256"]),
                    int(row["is_private"]),
                    str(row["status"]),
                    int(row["standing"]),
                    str(row["rel_path"]),
                    float(row["updated_epoch"]),
                    str(row["review_status"]),
                    str(row["reviewed_by"]),
                    str(row["reviewed_at"]),
                    str(row["author"]),
                    str(row["provenance_tier"]),
                    int(row["has_receipt"]),
                    int(row["receipt_sha_valid"]),
                )
                for row in conn.execute(
                    "SELECT doc_id, mtime_ns, sha256, is_private, status, standing, rel_path, updated_epoch, "
                    "review_status, reviewed_by, reviewed_at, author, provenance_tier, has_receipt, receipt_sha_valid FROM docs"
                ).fetchall()
            }
            desired_ids = {d["doc_id"] for d in docs_list}
            removed_ids = sorted(set(existing_rows) - desired_ids)

            if force:
                conn.execute("DELETE FROM docs")
                conn.execute("DELETE FROM doc_meta")
                conn.execute("DELETE FROM fts_public")
                conn.execute("DELETE FROM fts_private")
                conn.execute("DELETE FROM doc_chunks")
                conn.execute("DELETE FROM doc_chunks_private")
                existing_rows.clear()
                removed = 0
            elif removed_ids:
                rem_params = [(rid,) for rid in removed_ids]
                conn.executemany("DELETE FROM docs WHERE doc_id = ?", rem_params)
                conn.executemany("DELETE FROM doc_meta WHERE doc_id = ?", rem_params)
                conn.executemany("DELETE FROM fts_public WHERE doc_id = ?", rem_params)
                conn.executemany("DELETE FROM fts_private WHERE doc_id = ?", rem_params)
                conn.executemany("DELETE FROM doc_chunks WHERE doc_id = ?", rem_params)
                conn.executemany("DELETE FROM doc_chunks_private WHERE doc_id = ?", rem_params)
                conn.executemany("DELETE FROM doc_vectors WHERE doc_id = ?", rem_params)
                removed = len(removed_ids)

            changed_any = bool(force or removed > 0)
            docs_rows: list[tuple[Any, ...]] = []
            meta_rows: list[tuple[str, str]] = []
            fts_pub_rows: list[tuple[str, str, str, str]] = []
            fts_priv_rows: list[tuple[str, str, str, str]] = []
            chunk_pub_rows: list[tuple[str, int, str, str, str]] = []
            chunk_priv_rows: list[tuple[str, int, str, str, str]] = []
            updated_ids: list[tuple[str]] = []
            vec_invalidate_ids: list[tuple[str]] = []

            for doc in docs_list:
                did = doc["doc_id"]
                sig = (
                    int(doc["mtime_ns"]),
                    str(doc["sha256"]),
                    int(doc["is_private"]),
                    str(doc["status"]),
                    int(doc["standing"]),
                    str(doc["rel_path"]),
                    float(doc["updated_epoch"]),
                    str(doc.get("review_status") or "unreviewed"),
                    str(doc.get("reviewed_by") or ""),
                    str(doc.get("reviewed_at") or ""),
                    str(doc.get("author") or ""),
                    str(doc.get("provenance_tier") or "unverified_claim"),
                    int(doc.get("has_receipt") or 0),
                    int(doc.get("receipt_sha_valid") or 0),
                )
                prev = existing_rows.get(did)
                if prev == sig:
                    continue
                changed_any = True
                if prev is None:
                    indexed += 1
                else:
                    updated += 1
                    updated_ids.append((did,))
                    if prev[1] != sig[1]:
                        vec_invalidate_ids.append((did,))

                docs_rows.append(
                    (
                        did,
                        doc["kind"],
                        doc["epic_id"],
                        doc["card_id"],
                        doc["status"],
                        doc["visibility"],
                        int(doc["is_private"]),
                        int(doc["standing"]),
                        float(doc["updated_epoch"]),
                        doc["rel_path"],
                        int(doc["mtime_ns"]),
                        doc["sha256"],
                        doc["title"],
                        doc["body"],
                        doc["tokens_meta"],
                        str(doc.get("review_status") or "unreviewed"),
                        str(doc.get("reviewed_by") or ""),
                        str(doc.get("reviewed_at") or ""),
                        str(doc.get("author") or ""),
                        str(doc.get("provenance_tier") or "unverified_claim"),
                        int(doc.get("has_receipt") or 0),
                        int(doc.get("receipt_sha_valid") or 0),
                    )
                )
                meta_rows.append(
                    (did, json.dumps(doc.get("meta_dict") or {}, sort_keys=True, ensure_ascii=False))
                )
                if int(doc["is_private"]) == 1:
                    fts_priv_rows.append((did, doc["title"], doc["body"], doc["tokens_meta"]))
                else:
                    fts_pub_rows.append((did, doc["title"], doc["body"], doc["tokens_meta"]))

                chunks = _chunk_document_text(doc["title"], doc["body"])
                target_chunk_list = chunk_priv_rows if int(doc["is_private"]) == 1 else chunk_pub_rows
                for c_idx, (c_title, c_body) in enumerate(chunks):
                    ctx_header = format_chunk_contextual_header(doc, chunk_title=c_title)
                    contextual_body = f"{ctx_header}\n{c_body}" if c_body else ctx_header
                    target_chunk_list.append((did, c_idx, c_title, contextual_body, doc["tokens_meta"]))

            if updated_ids:
                conn.executemany("DELETE FROM fts_public WHERE doc_id = ?", updated_ids)
                conn.executemany("DELETE FROM fts_private WHERE doc_id = ?", updated_ids)
                conn.executemany("DELETE FROM doc_chunks WHERE doc_id = ?", updated_ids)
                conn.executemany("DELETE FROM doc_chunks_private WHERE doc_id = ?", updated_ids)
            if vec_invalidate_ids:
                conn.executemany("DELETE FROM doc_vectors WHERE doc_id = ?", vec_invalidate_ids)

            if docs_rows:
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO docs (
                        doc_id, kind, epic_id, card_id, status, visibility,
                        is_private, standing, updated_epoch, rel_path,
                        mtime_ns, sha256, title, body, tokens_meta,
                        review_status, reviewed_by, reviewed_at,
                        author, provenance_tier, has_receipt, receipt_sha_valid
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    docs_rows,
                )
            if meta_rows:
                conn.executemany("INSERT OR REPLACE INTO doc_meta(doc_id, meta_json) VALUES (?, ?)", meta_rows)
            if fts_pub_rows:
                conn.executemany(
                    "INSERT INTO fts_public(doc_id, title, body, tokens_meta) VALUES (?, ?, ?, ?)",
                    fts_pub_rows,
                )
            if fts_priv_rows:
                conn.executemany(
                    "INSERT INTO fts_private(doc_id, title, body, tokens_meta) VALUES (?, ?, ?, ?)",
                    fts_priv_rows,
                )
            if chunk_pub_rows:
                conn.executemany(
                    "INSERT INTO doc_chunks(doc_id, chunk_idx, title, body, tokens_meta) VALUES (?, ?, ?, ?, ?)",
                    chunk_pub_rows,
                )
            if chunk_priv_rows:
                conn.executemany(
                    "INSERT INTO doc_chunks_private(doc_id, chunk_idx, title, body, tokens_meta) VALUES (?, ?, ?, ?, ?)",
                    chunk_priv_rows,
                )

            existing_edge_count = int(conn.execute("SELECT COUNT(*) FROM edges").fetchone()[0])
            if changed_any or existing_edge_count != len(edge_list):
                conn.execute("DELETE FROM edges")
                if edge_list:
                    conn.executemany(
                        "INSERT OR REPLACE INTO edges(src_id, dst_id, rel, weight) VALUES (?, ?, ?, ?)",
                        edge_list,
                    )

            conn.execute(
                "INSERT OR REPLACE INTO recall_meta(key, value) VALUES (?, ?)",
                ("corpus_stat_sig", stat_sig),
            )
            conn.execute(
                "INSERT OR REPLACE INTO recall_meta(key, value) VALUES (?, ?)",
                ("contextual_chunk_headers_v", CONTEXTUAL_CHUNK_HEADER_VERSION),
            )
            conn.execute(
                "INSERT OR REPLACE INTO recall_meta(key, value) VALUES (?, ?)",
                ("review_status_v", REVIEW_STATUS_SCHEMA_MARKER),
            )
            conn.execute(
                "INSERT OR REPLACE INTO recall_meta(key, value) VALUES (?, ?)",
                ("provenance_tier_v", PROVENANCE_TIER_SCHEMA_MARKER),
            )
            conn.commit()
            total_docs = int(conn.execute("SELECT COUNT(*) FROM docs").fetchone()[0])
            public_docs = int(conn.execute("SELECT COUNT(*) FROM fts_public").fetchone()[0])
            private_docs = int(conn.execute("SELECT COUNT(*) FROM fts_private").fetchone()[0])
            public_chunks = int(conn.execute("SELECT COUNT(*) FROM doc_chunks").fetchone()[0])
            private_chunks = int(conn.execute("SELECT COUNT(*) FROM doc_chunks_private").fetchone()[0])
            edge_count = int(conn.execute("SELECT COUNT(*) FROM edges").fetchone()[0])
        finally:
            conn.close()
            for sc in (
                recall_index_path(root),
                recall_local_dir(root) / "recall_index.sqlite-wal",
                recall_local_dir(root) / "recall_index.sqlite-shm",
                recall_local_dir(root) / "recall_index.sqlite-journal",
            ):
                _chmod_0600_safe(sc)

    return {
        "db_path": str(recall_index_path(root)),
        "schema_version": SCHEMA_VERSION,
        "indexed": indexed,
        "updated": updated,
        "removed": removed,
        "total_docs": total_docs,
        "public_docs": public_docs,
        "private_docs": private_docs,
        "chunk_count": public_chunks + private_chunks,
        "public_chunks": public_chunks,
        "private_chunks": private_chunks,
        "edge_count": edge_count,
    }


def _tokenize_fts5_query(query: str) -> str:
    """Escape hostile FTS5 syntax into safe quoted OR terms (never raises OperationalError)."""
    raw = str(query or "").strip()
    if not raw:
        return ""
    tokens: list[str] = []
    seen: set[str] = set()
    for part in re.split(r"\s+", raw):
        cleaned = part.strip("\"'()[]{}*^+:")
        if not cleaned or not re.search(r"\w", cleaned, re.UNICODE):
            continue
        key = cleaned.lower()
        if key in seen:
            continue
        seen.add(key)
        escaped = cleaned.replace('"', '""')
        tokens.append(f'"{escaped}"')
        if len(tokens) >= MAX_QUERY_TOKENS:
            break
    return " OR ".join(tokens)


def _ensure_hebbian_tables(conn: sqlite3.Connection) -> bool:
    """Create additive Hebbian reinforcement tables if absent; return False if DB is read-only."""
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS edge_reinforcement_public (
                src_id TEXT NOT NULL,
                dst_id TEXT NOT NULL,
                rel TEXT NOT NULL,
                hits REAL NOT NULL,
                weight_boost REAL NOT NULL,
                last_traversed_epoch REAL NOT NULL,
                PRIMARY KEY (src_id, dst_id, rel)
            );

            CREATE TABLE IF NOT EXISTS edge_reinforcement_private (
                src_id TEXT NOT NULL,
                dst_id TEXT NOT NULL,
                rel TEXT NOT NULL,
                hits REAL NOT NULL,
                weight_boost REAL NOT NULL,
                last_traversed_epoch REAL NOT NULL,
                PRIMARY KEY (src_id, dst_id, rel)
            );

            CREATE TABLE IF NOT EXISTS recall_recent_exposures_public (
                target_doc_id TEXT NOT NULL,
                src_id TEXT NOT NULL,
                dst_id TEXT NOT NULL,
                rel TEXT NOT NULL,
                exposed_epoch REAL NOT NULL,
                PRIMARY KEY (target_doc_id, src_id, dst_id, rel)
            );

            CREATE TABLE IF NOT EXISTS recall_recent_exposures_private (
                target_doc_id TEXT NOT NULL,
                src_id TEXT NOT NULL,
                dst_id TEXT NOT NULL,
                rel TEXT NOT NULL,
                exposed_epoch REAL NOT NULL,
                PRIMARY KEY (target_doc_id, src_id, dst_id, rel)
            );
            """
        )
        return True
    except sqlite3.OperationalError as exc:
        _LOGGER.warning("Unable to initialize Hebbian reinforcement tables: %s", exc)
        return False


def _is_sqlite_writable(conn: sqlite3.Connection) -> bool:
    try:
        qo_row = conn.execute("PRAGMA query_only").fetchone()
        if qo_row is not None and int(qo_row[0]) == 1:
            return False
        return True
    except sqlite3.OperationalError:
        return False


def _upsert_hebbian_edges(
    conn: sqlite3.Connection,
    edge_privacy_map: dict[tuple[str, str, str], bool],
    *,
    signal_kind: str,
    is_internal_anchor_only: bool,
    within_recall_window: bool,
    is_static_export: bool,
    reinforce_enabled: bool,
    exclude_private: bool,
    db_writable: bool,
    now_epoch: float,
) -> int:
    """Apply bounded logarithmic Hebbian reinforcement for gated edges."""
    wrote_count = 0
    for (canon_src, canon_dst, rel), edge_priv in edge_privacy_map.items():
        sig_dec = evaluate_hebbian_signal_gate(
            signal_kind,
            is_internal_anchor_only,
            within_recall_window,
            edge_priv,
            exclude_private,
        )
        if sig_dec not in ("reinforce_public", "reinforce_private"):
            continue
        gate_dec = evaluate_hebbian_reinforcement_gate(
            is_static_export=is_static_export,
            reinforce_enabled=reinforce_enabled,
            exclude_private=exclude_private,
            edge_touches_private=edge_priv,
            db_writable=db_writable,
        )
        if gate_dec == "write_private_table" and sig_dec == "reinforce_private":
            target_tbl = "edge_reinforcement_private"
        elif gate_dec == "write_public_table" and sig_dec == "reinforce_public":
            target_tbl = "edge_reinforcement_public"
        else:
            continue

        prev_row = conn.execute(
            f"SELECT hits, last_traversed_epoch FROM {target_tbl} "
            "WHERE src_id = ? AND dst_id = ? AND rel = ?",
            (canon_src, canon_dst, rel),
        ).fetchone()
        if prev_row is not None:
            decayed_hits, _ = compute_hebbian_edge_boost(
                float(prev_row["hits"]),
                last_traversed_epoch=float(prev_row["last_traversed_epoch"]),
                now_epoch=now_epoch,
            )
        else:
            decayed_hits = 0.0
        new_hits = decayed_hits + 1.0
        _dec_after, new_boost = compute_hebbian_edge_boost(
            new_hits,
            last_traversed_epoch=now_epoch,
            now_epoch=now_epoch,
        )
        conn.execute(
            f"INSERT OR REPLACE INTO {target_tbl}"
            "(src_id, dst_id, rel, hits, weight_boost, last_traversed_epoch) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (canon_src, canon_dst, rel, new_hits, new_boost, now_epoch),
        )
        wrote_count += 1
    return wrote_count


def _prune_exposure_table(
    conn: sqlite3.Connection,
    table_name: str,
    *,
    now_epoch: float,
    ttl_seconds: float,
    max_rows: int = MAX_HEBBIAN_EXPOSURE_ROWS,
) -> None:
    if table_name not in ("recall_recent_exposures_public", "recall_recent_exposures_private"):
        return
    cutoff = float(now_epoch) - max(0.0, float(ttl_seconds))
    conn.execute(f"DELETE FROM {table_name} WHERE exposed_epoch < ?", (cutoff,))
    cap = max(1, int(max_rows))
    conn.execute(
        f"DELETE FROM {table_name} WHERE rowid NOT IN ("
        f"SELECT rowid FROM {table_name} ORDER BY exposed_epoch DESC, rowid DESC LIMIT ?)",
        (cap,),
    )


def _compute_decay(
    *,
    kind: str,
    status: str,
    standing: int,
    updated_epoch: float,
    now_epoch: float,
    half_life_days: float,
    no_decay: bool,
    decay_floor: float = DEFAULT_DECAY_FLOOR,
) -> float:
    if no_decay:
        return 1.0
    if int(standing) == 1:
        return 1.0
    if kind in ("card", "ledger") and status in _EXEMPT_ACTIVE_CARD_STATUSES:
        return 1.0
    if half_life_days <= 0.0:
        return 1.0
    eff_floor = max(0.0, min(1.0, float(decay_floor)))
    age_days = max(0.0, (now_epoch - float(updated_epoch)) / 86400.0)
    return max(eff_floor, math.exp(-math.log(2.0) * age_days / float(half_life_days)))


def _classify_doc_group(*, kind: str, status: str, standing: int) -> str:
    low = str(status or "").strip().lower()
    if low in _REJECTED_STATUSES:
        return "rejected_negative_memory"
    if kind == "decision" or int(standing) == 1:
        return "standing_decisions"
    if low in _SHIPPED_STATUSES:
        return "shipped"
    if low in _WAITING_STATUSES:
        return "waiting"
    return "active"


def _build_live_privacy_checker(repo_root: Path):
    """Build a query-time live privacy evaluator from current repo files outside recall_index_lock."""
    root = _resolve_repo_root(repo_root)
    policy, priv_names, priv_rels, priv_dirs, all_streams = _collect_private_scope(root)
    epic_meta_private_cache: dict[str, bool] = {}

    def _is_epic_dir_currently_private(epic_id: str, rel_path: str) -> bool:
        if not epic_id:
            return False
        if epic_id in epic_meta_private_cache:
            return epic_meta_private_cache[epic_id]
        is_priv = epic_id in priv_names
        if not is_priv and rel_path:
            # Infer epic root from rel_path (e.g., specs/EPIC_FOO/_eos/work/C1.md -> specs/EPIC_FOO)
            parts = Path(rel_path).parts
            meta_hit = next((m for m in ("_cns", "_eos") if m in parts), None)
            if meta_hit is not None:
                idx = parts.index(meta_hit)
                cand = root.joinpath(*parts[:idx]) if idx > 0 else root
                if not cand.is_symlink() and cand.is_dir():
                    is_priv = cns_privacy.is_epic_in_private_stream(
                        root,
                        cand,
                        policy=policy,
                        configured_streams=all_streams,
                    )
            elif len(parts) >= 2 and parts[1] == epic_id:
                cand = root / parts[0] / parts[1]
                if not cand.is_symlink() and cand.is_dir():
                    is_priv = cns_privacy.is_epic_in_private_stream(
                        root,
                        cand,
                        policy=policy,
                        configured_streams=all_streams,
                    )
        epic_meta_private_cache[epic_id] = is_priv
        return is_priv

    def _is_doc_live_private(
        doc_row: sqlite3.Row | dict[str, Any],
        meta_dict: dict[str, Any],
        *,
        force_disk_check: bool = False,
    ) -> bool:
        if int(doc_row["is_private"]) == 1:
            return True
        if _is_private_or_repo_private_visibility(doc_row["visibility"]):
            return True
        epic_id = str(doc_row["epic_id"] or "")
        rel_path = str(doc_row["rel_path"] or "")
        if _is_epic_dir_currently_private(epic_id, rel_path):
            return True
        if rel_path and _rel_matches_private_prefixes(rel_path, priv_rels, policy):
            return True
        if cns_privacy.card_matches_private_policy(
            visibility=str(meta_dict.get("visibility") or doc_row["visibility"] or ""),
            stream_id=str(meta_dict.get("stream") or "") or None,
            tags=list(meta_dict.get("tags") or []),
            card_meta=None,
            policy=policy,
            repo_root=root,
        ):
            return True
        # Live disk frontmatter check when visibility: private was edited without reindexing
        if rel_path and rel_path.lower().endswith(".md"):
            disk_path = root / rel_path
            try:
                if disk_path.is_file() and not disk_path.is_symlink():
                    if not force_disk_check:
                        st = disk_path.stat()
                        if int(st.st_mtime_ns) == int(doc_row["mtime_ns"]):
                            return False
                    real_d = Path(os.path.realpath(str(disk_path)))
                    if real_d.is_relative_to(root):
                        if cns_site._is_private_visibility_card_file(disk_path, include_repo_private=True):
                            return True
                        fm, _title, _txt = _extract_md_frontmatter_and_heading(disk_path)
                        if fm and cns_privacy.card_matches_private_policy(
                            visibility=str(fm.get("visibility") or "") or None,
                            stream_id=str(fm.get("stream") or "") or None,
                            tags=[str(t) for t in (fm.get("tags") or [])] if isinstance(fm.get("tags"), list) else [],
                            card_meta=fm,
                            policy=policy,
                            repo_root=root,
                        ):
                            return True
            except OSError:
                pass
        return False

    return _is_doc_live_private


def _load_results_ledger_entries_safe(repo_root: Path) -> list[dict[str, Any]]:
    """Safely read ``.cns-local/results_ledger.json`` (or ``.eos-local/...``) and ``results_ledger.jsonl`` lock-free."""
    root = _resolve_repo_root(repo_root)
    local_dir = recall_local_dir(root)
    if not local_dir.exists():
        return []
    if os.path.islink(str(local_dir)) or local_dir.is_symlink():
        raise RecallSecurityError(f"Refusing symlinked {local_dir.name} directory: {local_dir}")
    _assert_no_symlink_or_escape(local_dir, boundary_root=root, label=local_dir.name)

    entries: list[dict[str, Any]] = []
    json_path = local_dir / "results_ledger.json"
    if os.path.islink(str(json_path)) or json_path.is_symlink():
        raise RecallSecurityError(f"Refusing symlinked results_ledger.json: {json_path}")
    if json_path.is_file():
        _assert_no_symlink_or_escape(json_path, boundary_root=local_dir, label="results_ledger.json")
        try:
            raw = json_path.read_text(encoding="utf-8", errors="replace").strip()
            if raw:
                loaded = json.loads(raw)
                if isinstance(loaded, dict) and isinstance(loaded.get("entries"), list):
                    entries.extend(dict(e) for e in loaded["entries"] if isinstance(e, dict))
                elif isinstance(loaded, list):
                    entries.extend(dict(e) for e in loaded if isinstance(e, dict))
        except (OSError, json.JSONDecodeError):
            pass

    jsonl_path = local_dir / "results_ledger.jsonl"
    if os.path.islink(str(jsonl_path)) or jsonl_path.is_symlink():
        raise RecallSecurityError(f"Refusing symlinked results_ledger.jsonl: {jsonl_path}")
    if jsonl_path.is_file():
        _assert_no_symlink_or_escape(jsonl_path, boundary_root=local_dir, label="results_ledger.jsonl")
        try:
            for line in jsonl_path.read_text(encoding="utf-8", errors="replace").splitlines():
                s = line.strip()
                if not s:
                    continue
                try:
                    obj = json.loads(s)
                except json.JSONDecodeError:
                    continue
                if isinstance(obj, dict):
                    entries.append(obj)
        except OSError:
            pass

    return entries


def _compute_doc_salience(
    *,
    ledger_entries: list[dict[str, Any]],
    doc_records: dict[str, sqlite3.Row],
    allowed_nodes: set[str],
    exclude_private: bool,
) -> dict[str, dict[str, Any]]:
    """Aggregate positive/negative/rollback-tombstone salience per allowed ``doc_id``."""
    if not ledger_entries:
        return {}

    uid_to_docs: dict[str, list[str]] = {}
    card_to_docs: dict[str, list[str]] = {}
    for did, row in doc_records.items():
        if did not in allowed_nodes:
            continue
        eid = str(row["epic_id"] or "").strip()
        cid = str(row["card_id"] or "").strip()
        if eid and cid:
            uid_to_docs.setdefault(f"{eid}/{cid}", []).append(did)
        if cid:
            card_to_docs.setdefault(cid, []).append(did)

    stats: dict[str, dict[str, Any]] = {}
    for entry in ledger_entries:
        if exclude_private and bool(entry.get("is_private", False)):
            continue
        matched_docs: list[str] = []
        raw_doc_id = str(entry.get("doc_id") or "").strip()
        raw_uid = str(entry.get("card_uid") or "").strip()
        raw_epic = str(entry.get("epic_id") or "").strip()
        raw_card = str(entry.get("card_id") or "").strip()
        if raw_doc_id and raw_doc_id in allowed_nodes:
            matched_docs = [raw_doc_id]
        elif raw_uid and raw_uid in uid_to_docs:
            matched_docs = uid_to_docs[raw_uid]
        elif raw_epic and raw_card and f"{raw_epic}/{raw_card}" in uid_to_docs:
            matched_docs = uid_to_docs[f"{raw_epic}/{raw_card}"]
        elif raw_card and not raw_epic:
            cands = card_to_docs.get(raw_card) or []
            if len(cands) == 1:
                matched_docs = cands
        if not matched_docs:
            continue

        status = str(entry.get("status") or "").strip().lower()
        outcome = str(entry.get("outcome") or "").strip().lower()
        tags = {str(t).strip().lower() for t in (entry.get("tags") or []) if t}
        is_tombstone = status == "tombstoned_by_rollback" or "tombstoned_by_rollback" in tags

        for did in matched_docs:
            st = stats.setdefault(did, {"wins": 0, "losses": 0, "tombstones": 0, "raw": 0.0})
            if is_tombstone:
                st["tombstones"] += 1
                st["raw"] -= 1.0
            elif outcome in ("loss", "fail", "failed", "rewound", "error", "rolled_back") or status in (
                "failed",
                "rewound",
                "rolled_back",
                "rejected",
            ):
                st["losses"] += 1
                st["raw"] -= 0.45
            elif outcome in ("win", "pass", "passed", "success", "verified") or status in (
                "verified",
                "done",
                "complete",
                "completed",
            ):
                st["wins"] += 1
                st["raw"] += 0.35

    out: dict[str, dict[str, Any]] = {}
    for did, st in stats.items():
        mult = max(0.15, min(1.50, 1.0 + float(st["raw"])))
        out[did] = {
            "wins": st["wins"],
            "losses": st["losses"],
            "tombstones": st["tombstones"],
            "tombstoned": st["tombstones"] > 0,
            "raw": float(st["raw"]),
            "multiplier": mult,
        }
    return out


def _run_weighted_ppr(
    *,
    seeds: dict[str, float],
    allowed_edges: list[tuple[str, str, str, float]],
    alpha: float = DEFAULT_PPR_ALPHA,
    max_iters: int = DEFAULT_PPR_MAX_ITERS,
    tol: float = 1e-6,
) -> tuple[dict[str, float], int]:
    """Run pure-stdlib sparse bounded power-iteration Personalized PageRank over allowed edges."""
    total_seed = sum(max(0.0, float(v)) for v in seeds.values())
    if total_seed <= 0.0:
        return {}, 0
    personalization = {k: max(0.0, float(v)) / total_seed for k, v in seeds.items() if float(v) > 0.0}
    if not allowed_edges:
        return personalization, 0

    eff_alpha = max(0.0, min(0.99, float(alpha)))
    eff_iters = max(1, min(DEFAULT_PPR_MAX_ITERS, int(max_iters)))

    raw_adj: dict[str, dict[str, float]] = {}
    for src, dst, rel, weight in allowed_edges:
        w = max(0.0, float(weight))
        if w <= 0.0 or src == dst:
            continue
        fwd = raw_adj.setdefault(src, {})
        if w > fwd.get(dst, 0.0):
            fwd[dst] = w
        rev = raw_adj.setdefault(dst, {})
        rev_w = w if rel in _SYMMETRIC_RELATIONS else (w * 0.75)
        if rev_w > rev.get(src, 0.0):
            rev[src] = rev_w

    out_adj: dict[str, list[tuple[str, float]]] = {}
    for u, nbrs in raw_adj.items():
        tot = sum(nbrs.values())
        if tot > 0.0:
            out_adj[u] = sorted(((v, w / tot) for v, w in nbrs.items()), key=lambda item: item[0])

    rank = dict(personalization)
    iters_run = 0
    for it in range(1, eff_iters + 1):
        iters_run = it
        next_rank: dict[str, float] = {u: (1.0 - eff_alpha) * p_u for u, p_u in personalization.items()}
        dangling = 0.0
        for u, r_u in rank.items():
            if r_u <= 1e-12:
                continue
            nbrs = out_adj.get(u)
            if not nbrs:
                dangling += r_u
                continue
            push = eff_alpha * r_u
            for v, prob in nbrs:
                next_rank[v] = next_rank.get(v, 0.0) + push * prob
        if dangling > 0.0:
            d_push = eff_alpha * dangling
            for u, p_u in personalization.items():
                next_rank[u] = next_rank.get(u, 0.0) + d_push * p_u
        diff = 0.0
        for k in set(rank) | set(next_rank):
            diff += abs(next_rank.get(k, 0.0) - rank.get(k, 0.0))
        rank = next_rank
        if diff < tol:
            break

    return rank, iters_run


def _resolve_live_terminal_head(
    doc_id: str,
    *,
    superseded_by_map: dict[str, list[str]],
    doc_records: dict[str, sqlite3.Row],
    allowed_nodes: set[str],
    max_hops: int = 64,
) -> tuple[str, list[str], bool]:
    """Follow ``supersedes`` edges within ``allowed_nodes`` to the live terminal head (cycle-safe)."""
    if doc_id not in allowed_nodes:
        return doc_id, [doc_id], False
    cur = doc_id
    path = [cur]
    visited = {cur}
    for _ in range(max_hops):
        cands = [
            nxt
            for nxt in superseded_by_map.get(cur, ())
            if nxt in allowed_nodes and nxt not in visited
        ]
        if not cands:
            has_cycle = any(nxt in visited for nxt in superseded_by_map.get(cur, ()) if nxt in allowed_nodes)
            return cur, path, has_cycle
        cands.sort(
            key=lambda nid: (
                1 if str(doc_records[nid]["status"] or "").strip().lower() in _REJECTED_STATUSES else 0,
                -float(doc_records[nid]["updated_epoch"]),
                nid,
            )
        )
        nxt = cands[0]
        visited.add(nxt)
        path.append(nxt)
        cur = nxt
    return cur, path, False


def _load_recall_yaml_config(repo_root: Path) -> dict[str, Any]:
    """Read optional Tier-2 config strictly from ``.cns-local/recall.yaml`` (or ``.eos-local/...``)."""
    root = _resolve_repo_root(repo_root)
    local_dir = recall_local_dir(root)
    cfg_path = local_dir / "recall.yaml"
    if (
        not cfg_path.exists()
        and not cfg_path.is_symlink()
        and local_dir.name == ".cns-local"
    ):
        legacy_dir = root / ".eos-local"
        legacy_cfg = legacy_dir / "recall.yaml"
        if legacy_cfg.exists() or legacy_cfg.is_symlink():
            local_dir = legacy_dir
            cfg_path = legacy_cfg
    if not local_dir.exists() or os.path.islink(str(local_dir)) or local_dir.is_symlink():
        return {}
    if os.path.islink(str(cfg_path)) or cfg_path.is_symlink():
        raise RecallSecurityError(f"Refusing symlinked recall config: {cfg_path}")
    if not cfg_path.is_file():
        return {}
    _assert_no_symlink_or_escape(cfg_path, boundary_root=local_dir, label="recall.yaml")
    try:
        raw = cfg_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise RecallError(f"Failed to read {cfg_path}: {exc}") from exc
    if not raw.strip():
        return {}
    try:
        loaded = cns_config.yaml_safe_load(raw)
    except yaml.YAMLError as exc:
        raise RecallError(f"Invalid YAML in {cfg_path}: {exc}") from exc
    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise RecallError(f"{cfg_path} must be a YAML mapping")
    return dict(loaded)


def _validate_embedding_endpoint(
    raw_url: str,
    *,
    doc_is_private: bool = False,
) -> tuple[str, str, int, str, str]:
    """Validate Tier-2 embedding URL via ``evaluate_recall_embedding_endpoint_gate`` + DNS/IP check.

    Returns ``(scheme, resolved_ip, port, host_header, path_and_query)``.
    """
    if not isinstance(raw_url, str) or not raw_url.strip():
        decision = evaluate_recall_embedding_endpoint_gate(
            scheme_http_or_https=False,
            has_credentials=False,
            resolves_loopback_only=False,
            redirects_disabled=True,
            doc_is_private=doc_is_private,
        )
        raise RecallSecurityError(f"Blocked empty embedding endpoint ({decision})")

    cleaned = raw_url.strip()
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F or ch.isspace() for ch in cleaned):
        raise RecallSecurityError("Embedding endpoint URL must not contain whitespace or control characters")

    parsed = urllib.parse.urlsplit(cleaned)
    scheme = parsed.scheme.lower()
    scheme_ok = scheme in ("http", "https")
    has_creds = parsed.username is not None or parsed.password is not None

    if not scheme_ok or has_creds:
        decision = evaluate_recall_embedding_endpoint_gate(
            scheme_http_or_https=scheme_ok,
            has_credentials=has_creds,
            resolves_loopback_only=False,
            redirects_disabled=True,
            doc_is_private=doc_is_private,
        )
        raise RecallSecurityError(f"Blocked embedding endpoint ({decision})")

    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        raise RecallSecurityError("Embedding endpoint URL is missing a valid host")
    try:
        port = parsed.port or (443 if scheme == "https" else 80)
    except ValueError as exc:
        raise RecallSecurityError(f"Invalid port in embedding endpoint URL: {exc}") from exc

    unquoted_host = urllib.parse.unquote(hostname)
    resolved_ips: list[str] = []
    resolves_loopback_only = True

    parsed_lit = cns_webhooks._parse_ip_with_optional_scope(unquoted_host)
    if parsed_lit is not None:
        ip_obj, scope = parsed_lit
        if scope or cns_webhooks._classify_ip_class(ip_obj) != "loopback":
            resolves_loopback_only = False
        else:
            resolved_ips.append(str(ip_obj))
    else:
        try:
            addr_infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
        except OSError:
            addr_infos = []
        if not addr_infos:
            resolves_loopback_only = False
        else:
            for info in addr_infos:
                sockaddr = info[4]
                if not sockaddr:
                    continue
                raw_ip = str(sockaddr[0])
                parsed_res = cns_webhooks._parse_ip_with_optional_scope(raw_ip)
                if parsed_res is None:
                    resolves_loopback_only = False
                    break
                ip_obj, scope = parsed_res
                if scope or cns_webhooks._classify_ip_class(ip_obj) != "loopback":
                    resolves_loopback_only = False
                    break
                if str(ip_obj) not in resolved_ips:
                    resolved_ips.append(str(ip_obj))
            if not resolved_ips:
                resolves_loopback_only = False

    decision = evaluate_recall_embedding_endpoint_gate(
        scheme_http_or_https=scheme_ok,
        has_credentials=has_creds,
        resolves_loopback_only=resolves_loopback_only,
        redirects_disabled=True,
        doc_is_private=doc_is_private,
    )
    if decision != "allow_loopback_embed":
        raise RecallSecurityError(f"Blocked embedding endpoint ({decision})")

    host_part = f"[{hostname}]" if ":" in hostname else hostname
    host_header = f"{host_part}:{port}" if parsed.port is not None else host_part
    path_and_query = parsed.path or "/v1/embeddings"
    if parsed.query:
        path_and_query = f"{path_and_query}?{parsed.query}"
    return scheme, resolved_ips[0], int(port), host_header, path_and_query


def _request_loopback_embeddings(
    *,
    scheme: str,
    resolved_ip: str,
    port: int,
    host_header: str,
    path_and_query: str,
    model: str,
    texts: list[str],
    timeout_seconds: float,
) -> list[list[float]]:
    """POST texts directly to a validated loopback IP via ``http.client`` (zero redirects, bounded body)."""
    eff_timeout = max(0.2, min(float(timeout_seconds), MAX_EMBED_TIMEOUT_SECONDS))
    payload = json.dumps({"model": model, "input": texts}).encode("utf-8")
    conn_cls = http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection
    http_conn = conn_cls(resolved_ip, port=port, timeout=eff_timeout)
    try:
        http_conn.request(
            "POST",
            path_and_query,
            body=payload,
            headers={
                "Host": host_header,
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "eos-recall/1.6.0",
            },
        )
        resp = http_conn.getresponse()
        if 300 <= resp.status < 400:
            raise RecallSecurityError(f"Blocked HTTP {resp.status} redirect from local embedding endpoint")
        raw = resp.read(MAX_EMBED_RESPONSE_BYTES + 1)
        if len(raw) > MAX_EMBED_RESPONSE_BYTES:
            raise RecallError("Embedding endpoint response exceeded 2 MiB safety limit")
        if resp.status < 200 or resp.status >= 300:
            raise RecallError(f"Embedding endpoint returned HTTP {resp.status}")
    finally:
        http_conn.close()

    data = json.loads(raw.decode("utf-8"))
    vectors: list[list[float]] = []
    if isinstance(data, dict) and isinstance(data.get("data"), list):
        for item in data["data"]:
            if isinstance(item, dict) and isinstance(item.get("embedding"), list):
                vectors.append([float(x) for x in item["embedding"]])
    elif isinstance(data, dict) and isinstance(data.get("embeddings"), list):
        for item in data["embeddings"]:
            if isinstance(item, list):
                vectors.append([float(x) for x in item])
    elif isinstance(data, dict) and isinstance(data.get("embedding"), list) and len(texts) == 1:
        vectors.append([float(x) for x in data["embedding"]])

    if len(vectors) != len(texts):
        raise RecallError(f"Embedding count mismatch: expected {len(texts)}, got {len(vectors)}")
    return vectors


def _cosine_similarity(vec_a: array[float], vec_b: array[float]) -> float:
    if len(vec_a) != len(vec_b) or not vec_a:
        return 0.0
    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for a, b in zip(vec_a, vec_b):
        dot += a * b
        norm_a += a * a
        norm_b += b * b
    denom = math.sqrt(norm_a) * math.sqrt(norm_b)
    if denom <= 0.0:
        return 0.0
    return dot / denom


def _build_fenced_hit(
    *,
    doc: dict[str, Any],
    author: str,
    local_handle: str,
    team_cfg: dict[str, Any] | None,
) -> dict[str, Any]:
    trust_tier = cns_security.compute_trust_tier(
        author or None,
        local_handle or None,
        team_cfg,
    )
    raw_summary = f"[{doc['kind']}:{doc['card_id']}] {doc['title']} — {doc['snippet']}".strip()
    single_line = " ".join(raw_summary.splitlines())
    fenced = cns_security.fence_untrusted(
        single_line,
        kind="recall_hit",
        author=author,
        trust_tier=trust_tier,
    )
    return {
        "doc_id": doc["doc_id"],
        "card_id": doc["card_id"],
        "epic_id": doc["epic_id"],
        "trust_tier": trust_tier,
        "author": author,
        "review_status": str(doc.get("review_status") or "unreviewed"),
        "reviewed_by": str(doc.get("reviewed_by") or ""),
        "reviewed_at": str(doc.get("reviewed_at") or ""),
        "provenance_tier": str(doc.get("provenance_tier") or "unverified_claim"),
        "provenance_tag": str(doc.get("provenance_tag") or doc.get("provenance_tier") or "unverified_claim"),
        "provenance_multiplier": float(doc.get("provenance_multiplier") or 1.0),
        "fenced_text": fenced,
    }


def _extract_semantic_cfg(raw_cfg: dict[str, Any]) -> tuple[bool, str, str, float]:
    sem = raw_cfg.get("semantic") if isinstance(raw_cfg.get("semantic"), dict) else raw_cfg
    if not isinstance(sem, dict):
        return False, "", "", MAX_EMBED_TIMEOUT_SECONDS
    endpoint = str(sem.get("endpoint") or sem.get("url") or "").strip()
    model = str(sem.get("model") or "nomic-embed-text").strip()
    timeout = float(sem.get("timeout_seconds") or sem.get("timeout") or 3.0)
    explicit_enabled = sem.get("enabled")
    if explicit_enabled is False:
        return False, endpoint, model, timeout
    return bool(endpoint), endpoint, model, timeout


def _search_bridges_pre_bfs_stripped(
    *,
    conn: sqlite3.Connection,
    anchor_ids: list[str],
    doc_records: dict[str, sqlite3.Row],
    meta_by_id: dict[str, dict[str, Any]],
    is_doc_live_private: Any,
    exclude_private: bool,
    is_static_export: bool,
    max_hops: int = DEFAULT_BRIDGE_MAX_HOPS,
    max_fanout: int = DEFAULT_BRIDGE_MAX_FANOUT,
    max_bridges: int = DEFAULT_BRIDGE_MAX_RESULTS,
    precomputed_allowed: set[str] | None = None,
    precomputed_private: dict[str, bool] | None = None,
    precomputed_edges: list[tuple[str, str, str, float]] | None = None,
) -> list[dict[str, Any]]:
    """Run bounded bidirectional BFS after stripping ALL private vertices and edges upfront."""
    if not anchor_ids or is_static_export:
        return []

    eff_max_hops = max(1, min(int(max_hops), DEFAULT_BRIDGE_MAX_HOPS))
    eff_max_fanout = max(1, int(max_fanout))
    eff_max_bridges = max(1, int(max_bridges))

    # Pre-BFS private vertex & edge stripping
    if precomputed_allowed is not None and precomputed_private is not None:
        allowed_nodes = precomputed_allowed
        private_flags = precomputed_private
    else:
        allowed_nodes = set()
        private_flags = {}
        for did, row in doc_records.items():
            priv = bool(is_doc_live_private(row, meta_by_id.get(did) or {}))
            private_flags[did] = priv
            if not (exclude_private and priv):
                allowed_nodes.add(did)

    adj: dict[str, list[tuple[str, str, str, float]]] = {}
    if precomputed_edges is not None:
        for src, dst, rel, wt in precomputed_edges:
            if src not in allowed_nodes or dst not in allowed_nodes:
                continue
            adj.setdefault(src, []).append((dst, rel, "out", wt))
            adj.setdefault(dst, []).append((src, rel, "in", wt))
    else:
        for edge_row in conn.execute("SELECT src_id, dst_id, rel, weight FROM edges").fetchall():
            src = str(edge_row["src_id"])
            dst = str(edge_row["dst_id"])
            rel = str(edge_row["rel"])
            wt = float(edge_row["weight"])
            if src not in allowed_nodes or dst not in allowed_nodes:
                continue
            adj.setdefault(src, []).append((dst, rel, "out", wt))
            adj.setdefault(dst, []).append((src, rel, "in", wt))

    for nid, nbrs in adj.items():
        nbrs.sort(key=lambda item: (-item[3], item[1], item[2], item[0]))
        if len(nbrs) > eff_max_fanout:
            adj[nid] = nbrs[:eff_max_fanout]

    def _short_label(did: str) -> str:
        row = doc_records.get(did)
        if row is not None and row["card_id"]:
            return str(row["card_id"])
        return did.split("/")[-1]

    def _render_path(nodes: list[str], steps: list[tuple[str, str, str, str]]) -> str:
        parts = [_short_label(nodes[0])]
        for _u, v, rel, direction in steps:
            arrow = f"--[{rel}]-->" if direction == "out" else f"<--[{rel}]--"
            parts.append(arrow)
            parts.append(_short_label(v))
        return " ".join(parts)

    anchor_set = [aid for aid in anchor_ids[:DEFAULT_ANCHOR_TOP_K] if aid in allowed_nodes]
    anchor_lookup = set(anchor_set)
    anchor_paths: list[dict[str, Any]] = []
    neighbor_paths: list[dict[str, Any]] = []
    seen_keys: set[tuple[Any, ...]] = set()

    for idx, start in enumerate(anchor_set):
        queue: deque[tuple[str, list[str], list[tuple[str, str, str, str]]]] = deque([(start, [start], [])])
        visited_at_depth: dict[str, int] = {start: 0}
        while queue:
            cur, nodes, steps = queue.popleft()
            if len(steps) >= eff_max_hops:
                continue
            for nxt, rel, direction, _wt in adj.get(cur, ()):
                if nxt in nodes:
                    continue
                next_depth = len(steps) + 1
                prev_depth = visited_at_depth.get(nxt)
                if prev_depth is not None and prev_depth < next_depth:
                    continue
                visited_at_depth[nxt] = next_depth
                new_nodes = nodes + [nxt]
                new_steps = steps + [(cur, nxt, rel, direction)]
                if next_depth < eff_max_hops:
                    queue.append((nxt, new_nodes, new_steps))

                # Deduplicate symmetric 1-hop or identical node-pair bridges
                if next_depth == 1:
                    canon_key: tuple[Any, ...] = ("1", tuple(sorted((start, nxt))), rel)
                else:
                    canon_key = ("2", tuple(sorted((start, nxt))), new_nodes[1])
                if canon_key in seen_keys:
                    continue

                any_priv_node = any(private_flags.get(n, False) for n in new_nodes)
                any_priv_hop = any(private_flags.get(n, False) for n in new_nodes[1:-1]) or any_priv_node
                gate_dec = evaluate_recall_visibility_gate(
                    is_static_export=is_static_export,
                    exclude_private=exclude_private,
                    doc_is_private=any_priv_node,
                    bridge_has_private_hop=any_priv_hop,
                )
                if gate_dec not in ("allow_public", "allow_private_local"):
                    continue

                seen_keys.add(canon_key)
                bridge_obj = {
                    "src_id": start,
                    "dst_id": nxt,
                    "src_label": _short_label(start),
                    "dst_label": _short_label(nxt),
                    "hops": next_depth,
                    "nodes": new_nodes,
                    "edges": [
                        {"src_id": u, "dst_id": v, "rel": r, "direction": d}
                        for u, v, r, d in new_steps
                    ],
                    "path_text": _render_path(new_nodes, new_steps),
                    "visibility_decision": gate_dec,
                    "connects_anchors": nxt in anchor_lookup and nxt != start,
                    "anchor_rank": idx,
                }
                if bridge_obj["connects_anchors"]:
                    anchor_paths.append(bridge_obj)
                else:
                    neighbor_paths.append(bridge_obj)

    anchor_paths.sort(key=lambda b: (b["hops"], b["anchor_rank"], b["path_text"]))
    neighbor_paths.sort(key=lambda b: (b["hops"], b["anchor_rank"], b["path_text"]))
    combined = (anchor_paths + neighbor_paths)[:eff_max_bridges]
    return combined


def _row_review_metadata(drow: sqlite3.Row, mdict: dict[str, Any]) -> tuple[str, str, str]:
    """Read ``(review_status, reviewed_by, reviewed_at)`` safely from ``docs`` row or ``meta_json``."""
    try:
        keys = set(drow.keys())
    except Exception:  # noqa: BLE001
        keys = set()
    raw_rs = str(drow["review_status"]).strip().lower() if "review_status" in keys else ""
    if not raw_rs:
        raw_rs = str(mdict.get("review_status") or "").strip().lower()
    if raw_rs in cns_review.VALID_REVIEW_STATUSES:
        rs = raw_rs
    else:
        rs = cns_review.normalize_review_status(
            {
                "review_status": raw_rs or None,
                "status": str(drow["status"]) if "status" in keys else "",
                "evidence": mdict.get("evidence"),
                "evidence_hashes": mdict.get("evidence_hashes"),
            }
        )
    rev_by = (
        str(drow["reviewed_by"] or "").strip()
        if "reviewed_by" in keys
        else str(mdict.get("reviewed_by") or "").strip()
    )
    rev_at = (
        str(drow["reviewed_at"] or "").strip()
        if "reviewed_at" in keys
        else str(mdict.get("reviewed_at") or "").strip()
    )
    if rs != "reviewed":
        return rs, "", ""
    return rs, rev_by, rev_at


def _row_provenance_metadata(
    drow: sqlite3.Row, mdict: dict[str, Any], rev_status: str
) -> tuple[str, str, bool, bool]:
    """Read ``(author, provenance_tier, has_receipt, receipt_sha_valid)`` from ``docs`` or ``meta_json``."""
    try:
        keys = set(drow.keys())
    except Exception:  # noqa: BLE001
        keys = set()
    author = (
        str(drow["author"] or "").strip()
        if "author" in keys and str(drow["author"] or "").strip()
        else str(mdict.get("author") or "").strip()
    )
    raw_tier = (
        str(drow["provenance_tier"] or "").strip().lower()
        if "provenance_tier" in keys
        else str(mdict.get("provenance_tier") or "").strip().lower()
    )
    has_receipt = (
        bool(int(drow["has_receipt"]))
        if "has_receipt" in keys
        else bool(mdict.get("has_receipt", False))
    )
    receipt_sha_valid = (
        bool(int(drow["receipt_sha_valid"]))
        if "receipt_sha_valid" in keys
        else bool(mdict.get("receipt_sha_valid", False))
    )
    if rev_status == "draft":
        tier = "draft_note"
    elif raw_tier in PROVENANCE_TIERS:
        tier = raw_tier
    elif receipt_sha_valid:
        tier = "verified_by_receipt"
    elif rev_status == "reviewed":
        tier = "human_reviewed"
    else:
        tier = "unverified_claim"
    return author, tier, has_receipt, receipt_sha_valid


def query_recall(
    repo_root: Path | str,
    query: str,
    *,
    epic: str | None = None,
    no_decay: bool = False,
    semantic: bool = False,
    limit: int = 12,
    exclude_private: bool = True,
    reviewed_only: bool = False,
    is_static_export: bool = False,
    refresh: bool = True,
    half_life_days: float = DEFAULT_HALF_LIFE_DAYS,
    decay_floor: float = DEFAULT_DECAY_FLOOR,
    graph_weight: float = DEFAULT_GRAPH_WEIGHT,
    ppr_max_iters: int = DEFAULT_PPR_MAX_ITERS,
    ppr_alpha: float = DEFAULT_PPR_ALPHA,
    reinforce: bool = True,
) -> dict[str, Any]:
    """Query local SwarmCNS recall index with dual-table chunk/doc FTS5, pre-redirection privacy, weighted PPR, Hebbian boost, and salience."""
    eff_decay_floor = (
        DEFAULT_DECAY_FLOOR if decay_floor is None else max(0.0, min(1.0, float(decay_floor)))
    )
    eff_graph_weight = (
        DEFAULT_GRAPH_WEIGHT if graph_weight is None else max(0.0, min(1.0, float(graph_weight)))
    )
    eff_ppr_iters = max(1, min(DEFAULT_PPR_MAX_ITERS, int(ppr_max_iters)))
    eff_ppr_alpha = max(0.0, min(0.99, float(ppr_alpha)))
    eff_reinforce = bool(reinforce)
    empty_groups: dict[str, list[dict[str, Any]]] = {k: [] for k in _GROUP_KEYS}
    gate_base = evaluate_recall_visibility_gate(
        is_static_export=is_static_export,
        exclude_private=exclude_private,
        doc_is_private=False,
        bridge_has_private_hop=False,
    )
    if gate_base == "deny_static_export":
        deny_root = _resolve_repo_root(repo_root)
        return {
            "query": query,
            "groups": empty_groups,
            "anchors": [],
            "bridges": [],
            "fenced_hits": [],
            "meta": {
                "schema_version": SCHEMA_VERSION,
                "source_id": cns_config.format_source_id(deny_root, "recall"),
                "total_hits": 0,
                "bridge_count": 0,
                "exclude_private": bool(exclude_private),
                "reviewed_only": bool(reviewed_only),
                "is_static_export": True,
                "no_decay": bool(no_decay),
                "semantic_used": False,
                "semantic_error": None,
                "half_life_days": float(half_life_days),
                "decay_floor": eff_decay_floor,
                "graph_weight": eff_graph_weight,
                "ppr_iters": 0,
                "ppr_alpha": eff_ppr_alpha,
                "reinforce_enabled": eff_reinforce,
                "hebbian_edges_boosted": 0,
                "hebbian_edges_reinforced": 0,
                "hebbian_neighbor_exposures_recorded": 0,
                "salience_applied": False,
                "contradictions": [],
                "refutations": [],
                "superseded_redirects": [],
                "visibility_decision": gate_base,
            },
        }

    root = _resolve_repo_root(repo_root)
    if refresh:
        build_or_refresh_recall_index(root)
    else:
        needs_migration = False
        with recall_index_lock(root):
            chk_conn = _open_recall_db(root, create=False)
            if chk_conn is not None:
                try:
                    needs_migration = _db_needs_migration(chk_conn)
                finally:
                    chk_conn.close()
        if needs_migration:
            build_or_refresh_recall_index(root, force=True)

    # Load live privacy, security, and ResultsLedger context OUTSIDE recall_index_lock
    is_doc_live_private = _build_live_privacy_checker(root)
    ledger_entries = _load_results_ledger_entries_safe(root)
    eff_cfg = cns_config.load_repo_config(repo_root=root)
    multi_user = cns_config.is_multi_user_mode(eff_cfg)
    team_cfg = cns_config.load_team_config(eff_cfg) if multi_user else None
    local_id = cns_config.resolve_local_identity(root, eff_cfg) if multi_user else {}
    local_handle = str(local_id.get("handle") or "").strip()

    sem_cfg_raw: dict[str, Any] = {}
    if semantic:
        sem_cfg_raw = _load_recall_yaml_config(root)

    fts_query = _tokenize_fts5_query(query)
    eff_limit = max(1, int(limit))
    now_epoch = datetime.now(timezone.utc).timestamp()

    semantic_used = False
    semantic_error: str | None = None

    with recall_index_lock(root):
        conn = _open_recall_db(root, create=False)
        if conn is None:
            return {
                "query": query,
                "groups": empty_groups,
                "anchors": [],
                "bridges": [],
                "fenced_hits": [],
                "meta": {
                    "schema_version": SCHEMA_VERSION,
                    "source_id": cns_config.format_source_id(root, "recall"),
                    "total_hits": 0,
                    "bridge_count": 0,
                    "exclude_private": bool(exclude_private),
                    "reviewed_only": bool(reviewed_only),
                    "is_static_export": False,
                    "no_decay": bool(no_decay),
                    "semantic_used": False,
                    "semantic_error": None,
                    "half_life_days": float(half_life_days),
                    "decay_floor": eff_decay_floor,
                    "graph_weight": eff_graph_weight,
                    "ppr_iters": 0,
                    "ppr_alpha": eff_ppr_alpha,
                    "reinforce_enabled": eff_reinforce,
                    "hebbian_edges_boosted": 0,
                    "hebbian_edges_reinforced": 0,
                "hebbian_neighbor_exposures_recorded": 0,
                    "salience_applied": False,
                    "contradictions": [],
                    "refutations": [],
                    "superseded_redirects": [],
                    "visibility_decision": gate_base,
                },
            }

        try:
            doc_records: dict[str, sqlite3.Row] = {
                str(r["doc_id"]): r
                for r in conn.execute("SELECT * FROM docs").fetchall()
            }
            meta_by_id: dict[str, dict[str, Any]] = {}
            for mr in conn.execute("SELECT doc_id, meta_json FROM doc_meta").fetchall():
                try:
                    meta_by_id[str(mr["doc_id"])] = json.loads(str(mr["meta_json"]))
                except Exception:  # noqa: BLE001
                    meta_by_id[str(mr["doc_id"])] = {}

            # Strict pre-redirection is_private = 0 stripping BEFORE chunk FTS, PPR, and supersedes
            private_flags: dict[str, bool] = {}
            review_meta_by_id: dict[str, tuple[str, str, str]] = {}
            allowed_nodes: set[str] = set()
            for did, drow in doc_records.items():
                mdict_cur = meta_by_id.get(did) or {}
                priv = bool(is_doc_live_private(drow, mdict_cur, force_disk_check=False))
                private_flags[did] = priv
                rev_tuple = _row_review_metadata(drow, mdict_cur)
                review_meta_by_id[did] = rev_tuple
                if exclude_private and priv:
                    continue
                if reviewed_only and rev_tuple[0] != "reviewed":
                    continue
                allowed_nodes.add(did)

            chunk_mode_row = conn.execute(
                "SELECT value FROM recall_meta WHERE key = 'doc_chunks_mode'"
            ).fetchone()
            chunk_mode = str(chunk_mode_row[0]) if chunk_mode_row is not None else "fts5"

            # Stage 1A: Dual-table Doc + Chunk FTS5 MATCH (never touch private tables when exclude_private=True)
            fts_candidates: dict[str, tuple[float, str]] = {}
            if fts_query:
                doc_tables = ("fts_public",) if exclude_private else ("fts_public", "fts_private")
                for tbl in doc_tables:
                    sql = (
                        f"SELECT doc_id, bm25({tbl}, 0.0, 2.0, 1.0, 1.5) AS raw_bm25, "
                        f"snippet({tbl}, 2, '[', ']', '...', 14) AS snip "
                        f"FROM {tbl} WHERE {tbl} MATCH ? "
                        f"ORDER BY raw_bm25 ASC LIMIT ?"
                    )
                    for row in conn.execute(sql, (fts_query, max(eff_limit * 6, 60))).fetchall():
                        did = str(row["doc_id"])
                        if did not in allowed_nodes:
                            continue
                        raw_bm25 = float(row["raw_bm25"])
                        snip = str(row["snip"] or "")
                        prev = fts_candidates.get(did)
                        if prev is None or raw_bm25 < prev[0]:
                            fts_candidates[did] = (raw_bm25, snip)

                chunk_tables = ("doc_chunks",) if exclude_private else ("doc_chunks", "doc_chunks_private")
                if chunk_mode == "fts5":
                    for ctbl in chunk_tables:
                        csql = (
                            f"SELECT doc_id, bm25({ctbl}, 0.0, 0.0, 2.0, 1.0, 1.5) AS raw_bm25, "
                            f"snippet({ctbl}, 3, '[', ']', '...', 14) AS snip "
                            f"FROM {ctbl} WHERE {ctbl} MATCH ? "
                            f"ORDER BY raw_bm25 ASC LIMIT ?"
                        )
                        for row in conn.execute(csql, (fts_query, max(eff_limit * 12, 120))).fetchall():
                            did = str(row["doc_id"])
                            if did not in allowed_nodes:
                                continue
                            raw_bm25 = float(row["raw_bm25"])
                            snip = str(row["snip"] or "")
                            prev = fts_candidates.get(did)
                            if prev is None or raw_bm25 < prev[0]:
                                fts_candidates[did] = (raw_bm25, snip)
                else:
                    plain_tokens = [
                        tok.strip('"').replace('""', '"').lower()
                        for tok in fts_query.split(" OR ")
                        if tok.strip('"')
                    ][:8]
                    if plain_tokens:
                        like_clauses = " OR ".join(
                            "(LOWER(title) LIKE ? OR LOWER(body) LIKE ? OR LOWER(tokens_meta) LIKE ?)"
                            for _ in plain_tokens
                        )
                        params: list[Any] = []
                        for tok in plain_tokens:
                            pat = f"%{tok}%"
                            params.extend([pat, pat, pat])
                        for ctbl in chunk_tables:
                            csql = (
                                f"SELECT doc_id, title, body FROM {ctbl} "
                                f"WHERE {like_clauses} LIMIT ?"
                            )
                            for row in conn.execute(csql, (*params, max(eff_limit * 12, 120))).fetchall():
                                did = str(row["doc_id"])
                                if did not in allowed_nodes:
                                    continue
                                hay = f"{row['title']} {row['body']}".lower()
                                hits = sum(1 for tok in plain_tokens if tok in hay)
                                raw_bm25 = -float(max(1, hits))
                                snip = str(row["body"] or row["title"] or "")[:160]
                                prev = fts_candidates.get(did)
                                if prev is None or raw_bm25 < prev[0]:
                                    fts_candidates[did] = (raw_bm25, snip)

            # Live privacy (forced disk check on FTS candidates) & epic filter before normalization
            filtered_fts: list[tuple[str, float, str, dict[str, Any], bool]] = []
            epic_filter = str(epic or "").strip()

            def _matches_epic(drow: sqlite3.Row) -> bool:
                if not epic_filter:
                    return True
                return str(drow["epic_id"]) == epic_filter or epic_filter in str(drow["rel_path"])

            for did, (raw_bm25, snip) in fts_candidates.items():
                drow = doc_records.get(did)
                if drow is None:
                    continue
                mdict = meta_by_id.get(did) or {}
                doc_priv = is_doc_live_private(drow, mdict, force_disk_check=True)
                private_flags[did] = doc_priv
                if exclude_private and doc_priv:
                    allowed_nodes.discard(did)
                    continue
                if reviewed_only and review_meta_by_id.get(did, ("unreviewed", "", ""))[0] != "reviewed":
                    allowed_nodes.discard(did)
                    continue
                if not _matches_epic(drow):
                    continue
                vgate = evaluate_recall_visibility_gate(
                    is_static_export=is_static_export,
                    exclude_private=exclude_private,
                    doc_is_private=doc_priv,
                    bridge_has_private_hop=False,
                )
                if vgate not in ("allow_public", "allow_private_local"):
                    continue
                filtered_fts.append((did, raw_bm25, snip, mdict, doc_priv))

            max_pos_bm25 = max((max(0.0, -raw) for _d, raw, _s, _m, _p in filtered_fts), default=0.0)

            def _make_item(
                did: str,
                *,
                raw_bm25: float,
                bm25_norm: float,
                lex_score: float,
                snip: str,
                sem_sim: float | None = None,
            ) -> dict[str, Any]:
                drow = doc_records[did]
                mdict = meta_by_id.get(did) or {}
                doc_priv = bool(private_flags.get(did, False))
                rev_status, rev_by, rev_at = review_meta_by_id.get(
                    did, _row_review_metadata(drow, mdict)
                )
                author, prov_tier, has_receipt, receipt_sha_valid = _row_provenance_metadata(
                    drow, mdict, rev_status
                )
                prov_mult = provenance_tier_multiplier(prov_tier, rev_status)
                decay = _compute_decay(
                    kind=str(drow["kind"]),
                    status=str(drow["status"]),
                    standing=int(drow["standing"]),
                    updated_epoch=float(drow["updated_epoch"]),
                    now_epoch=now_epoch,
                    half_life_days=float(half_life_days),
                    no_decay=bool(no_decay),
                    decay_floor=eff_decay_floor,
                )
                group_key = _classify_doc_group(
                    kind=str(drow["kind"]),
                    status=str(drow["status"]),
                    standing=int(drow["standing"]),
                )
                return {
                    "doc_id": did,
                    "kind": str(drow["kind"]),
                    "epic_id": str(drow["epic_id"]),
                    "card_id": str(drow["card_id"]),
                    "status": str(drow["status"]),
                    "visibility": "private" if doc_priv else "public",
                    "is_private": doc_priv,
                    "standing": bool(int(drow["standing"])),
                    "updated_epoch": float(drow["updated_epoch"]),
                    "rel_path": str(drow["rel_path"]),
                    "title": str(drow["title"]),
                    "snippet": snip or str(drow["title"]),
                    "raw_bm25": raw_bm25,
                    "bm25_norm": bm25_norm,
                    "lexical_score": lex_score,
                    "ppr_score": 0.0,
                    "salience": 1.0,
                    "tombstoned_by_rollback": False,
                    "decay": decay,
                    "review_status": rev_status,
                    "reviewed_by": rev_by,
                    "reviewed_at": rev_at,
                    "review_multiplier": prov_mult,
                    "provenance_tier": prov_tier,
                    "provenance_tag": prov_tier,
                    "provenance_multiplier": prov_mult,
                    "has_receipt": has_receipt,
                    "receipt_sha_valid": receipt_sha_valid,
                    "score": lex_score * decay * prov_mult,
                    "semantic_similarity": sem_sim,
                    "group": group_key,
                    "author": author,
                    "visibility_decision": evaluate_recall_visibility_gate(
                        is_static_export=is_static_export,
                        exclude_private=exclude_private,
                        doc_is_private=doc_priv,
                        bridge_has_private_hop=False,
                    ),
                }

            bm25_scored: dict[str, dict[str, Any]] = {}
            for did, raw_bm25, snip, _mdict, _doc_priv in filtered_fts:
                raw_pos = max(0.0, -raw_bm25)
                bm25_norm = (0.25 + 0.75 * (raw_pos / max_pos_bm25)) if max_pos_bm25 > 0.0 else 1.0
                bm25_scored[did] = _make_item(
                    did,
                    raw_bm25=raw_bm25,
                    bm25_norm=bm25_norm,
                    lex_score=bm25_norm,
                    snip=snip,
                )

            # Stage 1B: Optional Tier-2 local embeddings (OFF by default)
            if semantic and str(query or "").strip():
                sem_enabled, endpoint_url, model_name, timeout_s = _extract_semantic_cfg(sem_cfg_raw)
                if sem_enabled and endpoint_url:
                    eligible_ids: list[str] = []
                    for did, drow in doc_records.items():
                        if did not in allowed_nodes or not _matches_epic(drow):
                            continue
                        eligible_ids.append(did)

                    any_priv_eligible = any(bool(private_flags.get(did, False)) for did in eligible_ids)
                    scheme, res_ip, port, host_hdr, path_q = _validate_embedding_endpoint(
                        endpoint_url,
                        doc_is_private=any_priv_eligible,
                    )
                    try:
                        existing_vecs = {
                            str(vr["doc_id"]): (str(vr["sha256"]), bytes(vr["vec"]))
                            for vr in conn.execute(
                                "SELECT doc_id, sha256, vec FROM doc_vectors WHERE model = ?",
                                (model_name,),
                            ).fetchall()
                        }
                        docs_to_embed: list[str] = []
                        doc_vecs: dict[str, array[float]] = {}
                        for did in eligible_ids:
                            drow = doc_records[did]
                            cached = existing_vecs.get(did)
                            if cached is not None and cached[0] == str(drow["sha256"]):
                                arr = array("f")
                                arr.frombytes(cached[1])
                                doc_vecs[did] = arr
                            else:
                                docs_to_embed.append(did)

                        batch_texts = [str(query)]
                        for did in docs_to_embed:
                            drow = doc_records[did]
                            batch_texts.append(f"{drow['title']}\n{drow['body'][:4000]}")

                        embs = _request_loopback_embeddings(
                            scheme=scheme,
                            resolved_ip=res_ip,
                            port=port,
                            host_header=host_hdr,
                            path_and_query=path_q,
                            model=model_name,
                            texts=batch_texts,
                            timeout_seconds=timeout_s,
                        )
                        q_vec = array("f", embs[0])
                        for did, vec_list in zip(docs_to_embed, embs[1:]):
                            arr = array("f", vec_list)
                            doc_vecs[did] = arr
                            conn.execute(
                                "INSERT OR REPLACE INTO doc_vectors(doc_id, model, sha256, vec) VALUES (?, ?, ?, ?)",
                                (did, model_name, str(doc_records[did]["sha256"]), arr.tobytes()),
                            )
                        if docs_to_embed:
                            conn.commit()

                        sem_scored: list[tuple[str, float]] = []
                        for did, dvec in doc_vecs.items():
                            sim = _cosine_similarity(q_vec, dvec)
                            if sim > 0.0:
                                sem_scored.append((did, sim))
                        sem_scored.sort(key=lambda item: (-item[1], item[0]))

                        bm25_ranked = sorted(
                            bm25_scored.values(),
                            key=lambda item: (-item["score"], -item["updated_epoch"], item["doc_id"]),
                        )
                        bm25_rank_map = {item["doc_id"]: rank for rank, item in enumerate(bm25_ranked, 1)}
                        sem_rank_map = {did: rank for rank, (did, _sim) in enumerate(sem_scored, 1)}
                        sem_sim_map = dict(sem_scored)

                        merged_ids = set(bm25_rank_map) | set(sem_rank_map)
                        rrf_raw_map: dict[str, float] = {}
                        for did in merged_ids:
                            rrf = 0.0
                            if did in bm25_rank_map:
                                rrf += 1.0 / (DEFAULT_RRF_K + bm25_rank_map[did])
                            if did in sem_rank_map:
                                rrf += 1.0 / (DEFAULT_RRF_K + sem_rank_map[did])
                            rrf_raw_map[did] = rrf
                        max_rrf = max(rrf_raw_map.values(), default=0.0)
                        for did, rrf in rrf_raw_map.items():
                            lex_rrf = (rrf / max_rrf) if max_rrf > 0.0 else 0.0
                            if did not in bm25_scored:
                                bm25_scored[did] = _make_item(
                                    did,
                                    raw_bm25=0.0,
                                    bm25_norm=0.0,
                                    lex_score=lex_rrf,
                                    snip=str(doc_records[did]["title"]),
                                    sem_sim=sem_sim_map.get(did),
                                )
                            else:
                                bm25_scored[did]["semantic_similarity"] = sem_sim_map.get(did)
                                bm25_scored[did]["lexical_score"] = lex_rrf
                                bm25_scored[did]["score"] = rrf * bm25_scored[did]["decay"]
                        semantic_used = True
                    except RecallSecurityError:
                        raise
                    except Exception as exc:  # noqa: BLE001
                        semantic_error = str(exc)

            # Stage 2: Load & strip edges strictly to allowed_nodes BEFORE PPR and BEFORE supersedes
            # PRIV-06 strict read partitioning: public queries read ONLY edge_reinforcement_public.
            existing_tables = _get_existing_tables(conn)
            hebbian_read_tables = (
                ("edge_reinforcement_public",)
                if (exclude_private or is_static_export)
                else ("edge_reinforcement_public", "edge_reinforcement_private")
            )
            hebbian_rows: dict[tuple[str, str, str], tuple[float, float]] = {}
            for rtbl in hebbian_read_tables:
                if rtbl not in existing_tables:
                    continue
                for hrow in conn.execute(
                    f"SELECT src_id, dst_id, rel, hits, last_traversed_epoch FROM {rtbl}"
                ).fetchall():
                    hkey = (str(hrow["src_id"]), str(hrow["dst_id"]), str(hrow["rel"]))
                    h_hits = float(hrow["hits"])
                    h_epoch = float(hrow["last_traversed_epoch"])
                    prev_h = hebbian_rows.get(hkey)
                    if prev_h is None or h_epoch > prev_h[1]:
                        hebbian_rows[hkey] = (h_hits, h_epoch)

            allowed_edges: list[tuple[str, str, str, float]] = []
            hebbian_edges_boosted = 0
            superseded_by_map: dict[str, list[str]] = {}
            supersedes_map: dict[str, list[str]] = {}
            contradicts_map: dict[str, set[str]] = {}
            refutes_map: dict[str, set[str]] = {}
            refuted_by_map: dict[str, set[str]] = {}

            for erow in conn.execute("SELECT src_id, dst_id, rel, weight FROM edges").fetchall():
                src = str(erow["src_id"])
                dst = str(erow["dst_id"])
                if src not in allowed_nodes or dst not in allowed_nodes:
                    continue
                rel = str(erow["rel"])
                wt = float(erow["weight"])
                h_rec = hebbian_rows.get((src, dst, rel))
                if h_rec is not None:
                    _dec_hits, boost = compute_hebbian_edge_boost(
                        h_rec[0],
                        last_traversed_epoch=h_rec[1],
                        now_epoch=now_epoch,
                    )
                    if boost > 1.0:
                        wt = wt * boost
                        hebbian_edges_boosted += 1
                allowed_edges.append((src, dst, rel, wt))
                if rel == "supersedes":
                    superseded_by_map.setdefault(dst, []).append(src)
                    supersedes_map.setdefault(src, []).append(dst)
                elif rel == "contradicts":
                    contradicts_map.setdefault(src, set()).add(dst)
                    contradicts_map.setdefault(dst, set()).add(src)
                elif rel == "refutes":
                    refutes_map.setdefault(src, set()).add(dst)
                    refuted_by_map.setdefault(dst, set()).add(src)

            # Stage 3: Weighted Bounded PPR over allowed_edges
            ppr_raw: dict[str, float] = {}
            ppr_iters_run = 0
            seed_weights = {
                did: float(item["lexical_score"])
                for did, item in bm25_scored.items()
                if float(item["lexical_score"]) > 0.0
            }
            if seed_weights and eff_graph_weight > 0.0:
                ppr_raw, ppr_iters_run = _run_weighted_ppr(
                    seeds=seed_weights,
                    allowed_edges=allowed_edges,
                    alpha=eff_ppr_alpha,
                    max_iters=eff_ppr_iters,
                )
            elif seed_weights:
                tot_s = sum(seed_weights.values())
                if tot_s > 0.0:
                    ppr_raw = {k: v / tot_s for k, v in seed_weights.items()}

            max_ppr = max(ppr_raw.values(), default=0.0)
            ppr_norm: dict[str, float] = (
                {k: (v / max_ppr) for k, v in ppr_raw.items()}
                if max_ppr > 0.0
                else {}
            )

            # Surface top PPR-reached allowed neighbors when graph_weight > 0
            if eff_graph_weight > 0.0 and ppr_norm:
                expansion_cands = [
                    (score_v, did)
                    for did, score_v in ppr_norm.items()
                    if did not in bm25_scored
                    and did in allowed_nodes
                    and score_v > 0.02
                    and did in doc_records
                    and _matches_epic(doc_records[did])
                ]
                expansion_cands.sort(key=lambda x: (-x[0], x[1]))
                for _ppr_v, did in expansion_cands[: max(eff_limit * 3, 36)]:
                    bm25_scored[did] = _make_item(
                        did,
                        raw_bm25=0.0,
                        bm25_norm=0.0,
                        lex_score=0.0,
                        snip=str(doc_records[did]["title"]),
                    )

            # Stage 4: Live terminal-head redirection for superseded nodes (strictly within allowed_nodes)
            redirected_from_map: dict[str, list[str]] = {}
            superseded_redirects: list[dict[str, str]] = []
            for did in list(bm25_scored.keys()):
                if did not in superseded_by_map:
                    continue
                head_did, _path, _cyc = _resolve_live_terminal_head(
                    did,
                    superseded_by_map=superseded_by_map,
                    doc_records=doc_records,
                    allowed_nodes=allowed_nodes,
                )
                if head_did == did or head_did not in allowed_nodes or head_did not in doc_records:
                    continue
                if not _matches_epic(doc_records[head_did]):
                    continue
                old_item = bm25_scored.pop(did)
                redirected_from_map.setdefault(head_did, []).append(did)
                superseded_redirects.append(
                    {
                        "from_doc_id": did,
                        "to_doc_id": head_did,
                        "from_card_id": str(doc_records[did]["card_id"]),
                        "to_card_id": str(doc_records[head_did]["card_id"]),
                    }
                )
                inherited_lex = float(old_item["lexical_score"]) * 0.95
                if head_did not in bm25_scored:
                    bm25_scored[head_did] = _make_item(
                        head_did,
                        raw_bm25=float(old_item["raw_bm25"]),
                        bm25_norm=float(old_item["bm25_norm"]),
                        lex_score=inherited_lex,
                        snip=str(doc_records[head_did]["title"]),
                        sem_sim=old_item.get("semantic_similarity"),
                    )
                else:
                    if inherited_lex > float(bm25_scored[head_did]["lexical_score"]):
                        bm25_scored[head_did]["lexical_score"] = inherited_lex

            # Stage 5: ResultsLedger salience + graph_weight blend + relation metadata
            salience_by_doc = _compute_doc_salience(
                ledger_entries=ledger_entries,
                doc_records=doc_records,
                allowed_nodes=allowed_nodes,
                exclude_private=exclude_private,
            )

            for did, item in bm25_scored.items():
                lex_val = float(item["lexical_score"])
                ppr_val = float(ppr_norm.get(did, 0.0))
                if eff_graph_weight <= 0.0:
                    blended = lex_val
                else:
                    blended = (1.0 - eff_graph_weight) * lex_val + eff_graph_weight * ppr_val
                sal_info = salience_by_doc.get(did)
                sal_mult = float(sal_info["multiplier"]) if sal_info is not None else 1.0
                decay = float(item["decay"])
                if semantic_used and eff_graph_weight <= 0.0:
                    # Preserve RRF scale when semantic_used & graph_weight == 0
                    pass
                prov_mult = float(
                    item.get("provenance_multiplier")
                    or provenance_tier_multiplier(item.get("provenance_tier"), item.get("review_status"))
                )
                item["ppr_score"] = round(ppr_val, 6)
                item["salience"] = round(sal_mult, 4)
                item["provenance_multiplier"] = round(prov_mult, 4)
                item["review_multiplier"] = round(prov_mult, 4)
                item["tombstoned_by_rollback"] = bool(sal_info and sal_info["tombstoned"])
                item["score"] = max(0.0, blended * decay * sal_mult * prov_mult)

                contra_list = sorted(contradicts_map.get(did, ()))
                refutes_list = sorted(refutes_map.get(did, ()))
                refuted_by_list = sorted(refuted_by_map.get(did, ()))
                sup_by_list = sorted(set(superseded_by_map.get(did, ())))
                item["contradicts"] = contra_list
                item["refutes"] = refutes_list
                item["refuted_by"] = refuted_by_list
                item["is_contested"] = bool(contra_list)
                item["is_refuted"] = bool(refuted_by_list) or str(item.get("status") or "").lower() == "refuted"
                item["superseded_by"] = sup_by_list
                item["redirected_from"] = sorted(set(redirected_from_map.get(did, ())))

            if reviewed_only:
                bm25_scored = {
                    did: item
                    for did, item in bm25_scored.items()
                    if str(item.get("review_status") or "").strip().lower() == "reviewed"
                }

            anchors = sorted(
                bm25_scored.values(),
                key=lambda item: (-float(item["score"]), -float(item["updated_epoch"]), str(item["doc_id"])),
            )[:eff_limit]

            groups: dict[str, list[dict[str, Any]]] = {k: [] for k in _GROUP_KEYS}
            for item in anchors:
                groups[item["group"]].append(item)

            bridges = _search_bridges_pre_bfs_stripped(
                conn=conn,
                anchor_ids=[a["doc_id"] for a in anchors],
                doc_records=doc_records,
                meta_by_id=meta_by_id,
                is_doc_live_private=is_doc_live_private,
                exclude_private=exclude_private,
                is_static_export=is_static_export,
                precomputed_allowed=allowed_nodes,
                precomputed_private=private_flags,
                precomputed_edges=allowed_edges,
            )

            # Utility-confirmed, privacy-partitioned Hebbian path strengthening:
            # - Anchor-to-anchor bridges (connects_anchors=True) represent genuine co-activation
            #   of two matched nodes and reinforce immediately.
            # - Unvisited neighbor bridges (connects_anchors=False) do NOT self-reinforce at
            #   query time; instead they are recorded in a bounded, privacy-partitioned 15-minute
            #   exposure window until confirmed by a follow-up open or verified citation.
            hebbian_edges_reinforced = 0
            hebbian_neighbor_exposures_recorded = 0
            if bridges and eff_reinforce and not is_static_export:
                query_touched_private = (not exclude_private) and (
                    any(bool(private_flags.get(did, False)) for did in bm25_scored)
                    or any(bool(private_flags.get(a["doc_id"], False)) for a in anchors)
                    or any(
                        bool(private_flags.get(r.get("from_doc_id", ""), False))
                        or bool(private_flags.get(r.get("to_doc_id", ""), False))
                        for r in superseded_redirects
                    )
                    or any(str(br.get("visibility_decision") or "") == "allow_private_local" for br in bridges)
                )
                direct_matched_anchor_ids = {
                    str(a["doc_id"])
                    for a in anchors
                    if float(a.get("lexical_score") or 0.0) > 0.0
                    or a.get("semantic_similarity") is not None
                }
                anchor_bridge_edge_privacy: dict[tuple[str, str, str], bool] = {}
                neighbor_exposure_privacy: dict[tuple[str, str, str, str], bool] = {}
                for br in bridges:
                    br_is_priv = str(br.get("visibility_decision") or "") == "allow_private_local"
                    br_src_id = str(br.get("src_id") or "")
                    target_doc_id = str(br.get("dst_id") or "")
                    br_src_direct = br_src_id in direct_matched_anchor_ids
                    br_dst_direct = target_doc_id in direct_matched_anchor_ids
                    is_anchor_bridge = bool(br.get("connects_anchors")) and br_src_direct and br_dst_direct
                    # Ignore bystander bridges where NEITHER endpoint directly matched the query
                    if not is_anchor_bridge and not (br_src_direct or br_dst_direct):
                        continue
                    if not is_anchor_bridge and not br_src_direct and br_dst_direct:
                        target_doc_id = br_src_id
                    for edge_obj in br.get("edges") or ():
                        u = str(edge_obj.get("src_id") or "")
                        v = str(edge_obj.get("dst_id") or "")
                        rel = str(edge_obj.get("rel") or "")
                        direction = str(edge_obj.get("direction") or "out")
                        if not u or not v or not rel:
                            continue
                        canon_src, canon_dst = (v, u) if direction == "in" else (u, v)
                        ekey = (canon_src, canon_dst, rel)
                        endpoint_priv = bool(
                            private_flags.get(canon_src, False) or private_flags.get(canon_dst, False)
                        )
                        target_priv = bool(private_flags.get(target_doc_id, False))
                        edge_priv = endpoint_priv or target_priv or br_is_priv or query_touched_private
                        # Monotonic-restrictive privacy aggregation: once any bridge/endpoint/context
                        # marks an edge private, a second bridge can never downgrade it to public.
                        if is_anchor_bridge:
                            anchor_bridge_edge_privacy[ekey] = (
                                anchor_bridge_edge_privacy.get(ekey, False) or edge_priv
                            )
                        elif target_doc_id:
                            nkey = (target_doc_id, canon_src, canon_dst, rel)
                            neighbor_exposure_privacy[nkey] = (
                                neighbor_exposure_privacy.get(nkey, False) or edge_priv
                            )

                if anchor_bridge_edge_privacy or neighbor_exposure_privacy:
                    db_writable = _is_sqlite_writable(conn)
                    required_hebbian_tables = {
                        "edge_reinforcement_public",
                        "edge_reinforcement_private",
                        "recall_recent_exposures_public",
                        "recall_recent_exposures_private",
                    }
                    if db_writable and not required_hebbian_tables.issubset(existing_tables):
                        db_writable = _ensure_hebbian_tables(conn)

                    if db_writable:
                        try:
                            wrote_count = 0
                            if anchor_bridge_edge_privacy:
                                wrote_count = _upsert_hebbian_edges(
                                    conn,
                                    anchor_bridge_edge_privacy,
                                    signal_kind="anchor_coactivation",
                                    is_internal_anchor_only=False,
                                    within_recall_window=True,
                                    is_static_export=is_static_export,
                                    reinforce_enabled=eff_reinforce,
                                    exclude_private=exclude_private,
                                    db_writable=db_writable,
                                    now_epoch=now_epoch,
                                )

                            exp_count = 0
                            touched_exp_tables: set[str] = set()
                            for (target_did, canon_src, canon_dst, rel), edge_priv in neighbor_exposure_privacy.items():
                                # Neighbor exposures NEVER write directly to edge_reinforcement_*
                                # (enforced by evaluate_hebbian_signal_gate == deny_unconfirmed_neighbor).
                                if evaluate_hebbian_signal_gate(
                                    "neighbor_exposure",
                                    False,
                                    True,
                                    edge_priv,
                                    exclude_private,
                                ) != "deny_unconfirmed_neighbor":
                                    continue
                                gate_dec = evaluate_hebbian_reinforcement_gate(
                                    is_static_export=is_static_export,
                                    reinforce_enabled=eff_reinforce,
                                    exclude_private=exclude_private,
                                    edge_touches_private=edge_priv,
                                    db_writable=db_writable,
                                )
                                if gate_dec == "write_private_table":
                                    exp_tbl = "recall_recent_exposures_private"
                                elif gate_dec == "write_public_table":
                                    exp_tbl = "recall_recent_exposures_public"
                                else:
                                    continue
                                conn.execute(
                                    f"INSERT OR REPLACE INTO {exp_tbl}"
                                    "(target_doc_id, src_id, dst_id, rel, exposed_epoch) "
                                    "VALUES (?, ?, ?, ?, ?)",
                                    (target_did, canon_src, canon_dst, rel, now_epoch),
                                )
                                touched_exp_tables.add(exp_tbl)
                                exp_count += 1

                            for exp_tbl in sorted(touched_exp_tables):
                                _prune_exposure_table(
                                    conn,
                                    exp_tbl,
                                    now_epoch=now_epoch,
                                    ttl_seconds=DEFAULT_HEBBIAN_FOLLOWUP_TTL_SECONDS,
                                )

                            if wrote_count > 0 or exp_count > 0:
                                conn.commit()
                            hebbian_edges_reinforced = wrote_count
                            hebbian_neighbor_exposures_recorded = exp_count
                        except sqlite3.OperationalError as exc:
                            _LOGGER.warning("Hebbian reinforcement skipped on read-only recall DB: %s", exc)
                            try:
                                conn.rollback()
                            except sqlite3.Error:
                                pass
                            hebbian_edges_reinforced = 0
                            hebbian_neighbor_exposures_recorded = 0

            fenced_hits = [
                _build_fenced_hit(
                    doc=a,
                    author=str(a.get("author") or ""),
                    local_handle=local_handle,
                    team_cfg=team_cfg,
                )
                for a in anchors
            ]

            anchor_id_set = {a["doc_id"] for a in anchors}
            meta_contradictions: list[dict[str, str]] = []
            seen_c_pairs: set[tuple[str, str]] = set()
            for u in sorted(anchor_id_set):
                for v in sorted(contradicts_map.get(u, ())):
                    pair = (u, v) if u < v else (v, u)
                    if pair in seen_c_pairs:
                        continue
                    seen_c_pairs.add(pair)
                    meta_contradictions.append(
                        {
                            "src_id": pair[0],
                            "dst_id": pair[1],
                            "src_card_id": str(doc_records[pair[0]]["card_id"]),
                            "dst_card_id": str(doc_records[pair[1]]["card_id"]),
                        }
                    )
            meta_refutations: list[dict[str, str]] = []
            seen_r_pairs: set[tuple[str, str]] = set()
            for did in sorted(anchor_id_set):
                for dst in sorted(refutes_map.get(did, ())):
                    if (did, dst) not in seen_r_pairs:
                        seen_r_pairs.add((did, dst))
                        meta_refutations.append(
                            {
                                "src_id": did,
                                "dst_id": dst,
                                "src_card_id": str(doc_records[did]["card_id"]),
                                "dst_card_id": str(doc_records[dst]["card_id"]),
                            }
                        )
                for src in sorted(refuted_by_map.get(did, ())):
                    if (src, did) not in seen_r_pairs:
                        seen_r_pairs.add((src, did))
                        meta_refutations.append(
                            {
                                "src_id": src,
                                "dst_id": did,
                                "src_card_id": str(doc_records[src]["card_id"]),
                                "dst_card_id": str(doc_records[did]["card_id"]),
                            }
                        )
        finally:
            conn.close()

    return {
        "query": query,
        "groups": groups,
        "anchors": anchors,
        "bridges": bridges,
        "fenced_hits": fenced_hits,
        "meta": {
            "schema_version": SCHEMA_VERSION,
            "total_hits": len(anchors),
            "bridge_count": len(bridges),
            "exclude_private": bool(exclude_private),
            "reviewed_only": bool(reviewed_only),
            "is_static_export": bool(is_static_export),
            "no_decay": bool(no_decay),
            "semantic_used": semantic_used,
            "semantic_error": semantic_error,
            "half_life_days": float(half_life_days),
            "decay_floor": eff_decay_floor,
            "graph_weight": eff_graph_weight,
            "ppr_iters": ppr_iters_run,
            "ppr_alpha": eff_ppr_alpha,
            "reinforce_enabled": eff_reinforce,
            "hebbian_edges_boosted": hebbian_edges_boosted,
            "hebbian_edges_reinforced": hebbian_edges_reinforced,
            "hebbian_neighbor_exposures_recorded": hebbian_neighbor_exposures_recorded,
            "salience_applied": bool(salience_by_doc),
            "contradictions": meta_contradictions,
            "refutations": meta_refutations,
            "superseded_redirects": superseded_redirects,
            "visibility_decision": gate_base,
            "source_id": cns_config.format_source_id(root, "recall"),
        },
    }


def _normalize_spec_ref_token(raw: str) -> str:
    text = str(raw or "").strip()
    if not text:
        return ""
    for sep in (" §", "#", " "):
        if sep in text:
            text = text.split(sep, 1)[0].strip()
    text = text.replace("\\", "/")
    while text.startswith("./"):
        text = text[2:]
    return text.strip()


def confirm_hebbian_followup(
    repo_root: Path | str,
    *,
    doc_ids: list[str] | tuple[str, ...] | set[str] | None = None,
    epic_id: str | None = None,
    card_ids: list[str] | tuple[str, ...] | set[str] | None = None,
    decision_ids: list[str] | tuple[str, ...] | set[str] | None = None,
    spec_paths: list[str] | tuple[str, ...] | set[str] | None = None,
    signal_kind: str = "followup_open",
    exclude_private: bool = False,
    caller_is_private: bool = False,
    is_static_export: bool = False,
    reinforce: bool = True,
    ttl_seconds: float = DEFAULT_HEBBIAN_FOLLOWUP_TTL_SECONDS,
    now_epoch: float | None = None,
) -> dict[str, Any]:
    """Confirm pending recall neighbor-bridge exposures on real follow-up use (`followup_open` or `verified_citation`).

    Fail-safe and fast: returns immediately if no recall SQLite index exists, if static/disabled,
    or if the DB is read-only. Strictly enforces `PRIV-06` partitioning (including `caller_is_private`
    non-interference and live on-disk retroactive privacy checks) and single-use consumption of
    confirmed exposures so repeated opens of the same card cannot inflate Hebbian hits.
    """
    eff_signal = str(signal_kind or "").strip().lower()
    empty_res: dict[str, Any] = {
        "ok": True,
        "signal_kind": eff_signal,
        "confirmed_targets": [],
        "hebbian_edges_reinforced": 0,
    }
    if (
        is_static_export
        or not reinforce
        or eff_signal not in ("followup_open", "verified_citation")
        or (caller_is_private and exclude_private)
    ):
        return empty_res

    try:
        root = _resolve_repo_root(repo_root)
        db_path = recall_index_path(root)
        if not db_path.is_file():
            return empty_res
    except (OSError, RecallError, ValueError):
        return empty_res

    eff_now = time.time() if now_epoch is None else float(now_epoch)
    eff_ttl = max(0.0, float(ttl_seconds))
    ep_clean = str(epic_id or "").strip()
    ep_aliases: set[str] = set()
    if ep_clean:
        ep_aliases.add(ep_clean)
        try:
            disp_ep = str(cns_config.epic_display_name(Path(ep_clean)) or "").strip()
            if disp_ep:
                ep_aliases.add(disp_ep)
        except Exception:  # noqa: BLE001
            pass

    candidate_doc_ids: set[str] = set()
    bare_card_ids: set[str] = set()
    bare_decision_ids: set[str] = set()
    norm_specs: set[str] = set()

    for raw_did in doc_ids or ():
        s = str(raw_did or "").strip()
        if s:
            candidate_doc_ids.add(s)

    for raw_cid in card_ids or ():
        s = str(raw_cid or "").strip()
        if not s:
            continue
        if ":" in s and s.split(":", 1)[0] in ("card", "ledger", "decision", "spec"):
            candidate_doc_ids.add(s)
        elif "/" in s:
            candidate_doc_ids.add(f"card:{s}")
            candidate_doc_ids.add(f"ledger:{s}")
            p_ep, p_cid = s.split("/", 1)
            try:
                disp_p = str(cns_config.epic_display_name(Path(p_ep)) or "").strip()
                if disp_p and disp_p != p_ep:
                    candidate_doc_ids.add(f"card:{disp_p}/{p_cid}")
                    candidate_doc_ids.add(f"ledger:{disp_p}/{p_cid}")
            except Exception:  # noqa: BLE001
                pass
        else:
            for ep_a in ep_aliases:
                candidate_doc_ids.add(f"card:{ep_a}/{s}")
                candidate_doc_ids.add(f"ledger:{ep_a}/{s}")
            bare_card_ids.add(s)

    for raw_dec in decision_ids or ():
        s = str(raw_dec or "").strip()
        if not s:
            continue
        if s.startswith("decision:"):
            candidate_doc_ids.add(s)
        elif "/" in s:
            candidate_doc_ids.add(f"decision:{s}")
        else:
            for ep_a in ep_aliases:
                candidate_doc_ids.add(f"decision:{ep_a}/{s}")
            bare_decision_ids.add(s)

    for raw_sp in spec_paths or ():
        norm = _normalize_spec_ref_token(raw_sp)
        if not norm:
            continue
        if norm.startswith("spec:"):
            candidate_doc_ids.add(norm)
            norm = norm[5:]
        else:
            candidate_doc_ids.add(f"spec:{norm}")
        if norm:
            norm_specs.add(norm)

    if not (candidate_doc_ids or bare_card_ids or bare_decision_ids or norm_specs):
        return empty_res

    try:
        # Build live on-disk privacy checker strictly OUTSIDE recall_index_lock (zero nested locks).
        is_doc_live_private = _build_live_privacy_checker(root)
        with recall_index_lock(root):
            conn = _open_recall_db(root, create=False, init_schema=False)
            if conn is None:
                return empty_res
            try:
                existing_tables = _get_existing_tables(conn)
                if caller_is_private:
                    # PRIV-06 non-interference: private callers NEVER read or consume public exposures.
                    exp_tables: tuple[str, ...] = ("recall_recent_exposures_private",)
                elif exclude_private:
                    exp_tables = ("recall_recent_exposures_public",)
                else:
                    exp_tables = ("recall_recent_exposures_public", "recall_recent_exposures_private")
                present_exp_tables = [t for t in exp_tables if t in existing_tables]
                if not present_exp_tables:
                    return empty_res

                # Resolve bare IDs / specs against docs table (strictly honoring exclude_private)
                if "docs" in existing_tables:
                    priv_clause = " AND is_private = 0" if exclude_private else ""
                    if bare_card_ids and not ep_clean:
                        placeholders = ",".join("?" for _ in bare_card_ids)
                        for row in conn.execute(
                            f"SELECT doc_id FROM docs WHERE kind IN ('card', 'ledger') AND card_id IN ({placeholders}){priv_clause}",
                            tuple(sorted(bare_card_ids)),
                        ).fetchall():
                            candidate_doc_ids.add(str(row["doc_id"]))
                    if bare_decision_ids:
                        placeholders = ",".join("?" for _ in bare_decision_ids)
                        for row in conn.execute(
                            f"SELECT doc_id FROM docs WHERE kind = 'decision' AND card_id IN ({placeholders}){priv_clause}",
                            tuple(sorted(bare_decision_ids)),
                        ).fetchall():
                            candidate_doc_ids.add(str(row["doc_id"]))
                    if norm_specs:
                        placeholders = ",".join("?" for _ in norm_specs)
                        sorted_specs = tuple(sorted(norm_specs))
                        for row in conn.execute(
                            f"SELECT doc_id FROM docs WHERE (rel_path IN ({placeholders}) OR (kind = 'spec' AND card_id IN ({placeholders}))){priv_clause}",
                            sorted_specs + sorted_specs,
                        ).fetchall():
                            candidate_doc_ids.add(str(row["doc_id"]))

                if not candidate_doc_ids:
                    return empty_res

                sorted_targets = tuple(sorted(candidate_doc_ids))
                placeholders = ",".join("?" for _ in sorted_targets)

                matched_rows: list[tuple[str, str, str, str, str, float]] = []
                for tbl in present_exp_tables:
                    for erow in conn.execute(
                        f"SELECT target_doc_id, src_id, dst_id, rel, exposed_epoch FROM {tbl} "
                        f"WHERE target_doc_id IN ({placeholders})",
                        sorted_targets,
                    ).fetchall():
                        matched_rows.append(
                            (
                                tbl,
                                str(erow["target_doc_id"]),
                                str(erow["src_id"]),
                                str(erow["dst_id"]),
                                str(erow["rel"]),
                                float(erow["exposed_epoch"]),
                            )
                        )

                if not matched_rows:
                    return empty_res

                # Check live on-disk privacy (catches retroactive flips without reindex + all private visibilities)
                live_priv_map: dict[str, bool] = {}
                if "docs" in existing_tables:
                    involved_dids = sorted(
                        {did for _t, tdid, s, d, _r, _e in matched_rows for did in (tdid, s, d) if did}
                    )
                    if involved_dids:
                        p2 = ",".join("?" for _ in involved_dids)
                        meta_lookup: dict[str, dict[str, Any]] = {}
                        if "doc_meta" in existing_tables:
                            for mrow in conn.execute(
                                f"SELECT doc_id, meta_json FROM doc_meta WHERE doc_id IN ({p2})",
                                tuple(involved_dids),
                            ).fetchall():
                                try:
                                    parsed_m = json.loads(str(mrow["meta_json"] or "{}"))
                                    if isinstance(parsed_m, dict):
                                        meta_lookup[str(mrow["doc_id"])] = parsed_m
                                except ValueError:
                                    pass
                        for drow in conn.execute(
                            f"SELECT doc_id, epic_id, visibility, is_private, rel_path, mtime_ns FROM docs WHERE doc_id IN ({p2})",
                            tuple(involved_dids),
                        ).fetchall():
                            did_s = str(drow["doc_id"])
                            live_priv_map[did_s] = bool(
                                is_doc_live_private(drow, meta_lookup.get(did_s) or {}, force_disk_check=True)
                            )

                confirmed_edges: dict[tuple[str, str, str], bool] = {}
                to_consume: list[tuple[str, str, str, str, str]] = []
                confirmed_targets: set[str] = set()
                for tbl, tdid, src, dst, rel, exp_epoch in matched_rows:
                    age = eff_now - exp_epoch
                    within_window = (0.0 <= age <= eff_ttl) if eff_ttl > 0.0 else (age == 0.0)
                    # Allow tiny clock skew (-5s) while rejecting stale/expired rows
                    if not within_window and -5.0 <= age < 0.0:
                        within_window = True
                    if not within_window:
                        continue
                    edge_priv = (
                        bool(caller_is_private)
                        or tbl == "recall_recent_exposures_private"
                        or live_priv_map.get(tdid, False)
                        or live_priv_map.get(src, False)
                        or live_priv_map.get(dst, False)
                    )
                    sig_dec = evaluate_hebbian_signal_gate(
                        eff_signal,
                        False,
                        True,
                        edge_priv,
                        exclude_private,
                    )
                    if sig_dec not in ("reinforce_public", "reinforce_private"):
                        continue
                    ekey = (src, dst, rel)
                    confirmed_edges[ekey] = confirmed_edges.get(ekey, False) or edge_priv
                    to_consume.append((tbl, tdid, src, dst, rel))
                    confirmed_targets.add(tdid)

                if not confirmed_edges:
                    return empty_res

                db_writable = _is_sqlite_writable(conn)
                if db_writable and not {
                    "edge_reinforcement_public",
                    "edge_reinforcement_private",
                }.issubset(existing_tables):
                    db_writable = _ensure_hebbian_tables(conn)

                if not db_writable:
                    return empty_res

                try:
                    wrote_count = _upsert_hebbian_edges(
                        conn,
                        confirmed_edges,
                        signal_kind=eff_signal,
                        is_internal_anchor_only=False,
                        within_recall_window=True,
                        is_static_export=is_static_export,
                        reinforce_enabled=reinforce,
                        exclude_private=exclude_private,
                        db_writable=db_writable,
                        now_epoch=eff_now,
                    )
                    if wrote_count > 0:
                        for tbl, tdid, src, dst, rel in to_consume:
                            conn.execute(
                                f"DELETE FROM {tbl} WHERE target_doc_id = ? AND src_id = ? AND dst_id = ? AND rel = ?",
                                (tdid, src, dst, rel),
                            )
                        for tbl in present_exp_tables:
                            _prune_exposure_table(
                                conn,
                                tbl,
                                now_epoch=eff_now,
                                ttl_seconds=eff_ttl,
                            )
                        conn.commit()
                    return {
                        "ok": True,
                        "signal_kind": eff_signal,
                        "confirmed_targets": sorted(confirmed_targets) if wrote_count > 0 else [],
                        "hebbian_edges_reinforced": wrote_count,
                    }
                except sqlite3.OperationalError as exc:
                    _LOGGER.warning("Hebbian follow-up confirmation skipped on read-only recall DB: %s", exc)
                    try:
                        conn.rollback()
                    except sqlite3.Error:
                        pass
                    return empty_res
            finally:
                conn.close()
    except (OSError, sqlite3.Error, RecallError, ValueError) as exc:
        _LOGGER.debug("Hebbian follow-up confirmation skipped: %s", exc)
        return empty_res


def format_recall_text(result: dict[str, Any]) -> str:
    """Format recall query results into 5 grouped status sections + 1-line bridge paths."""
    groups = result.get("groups") or {}
    bridges = result.get("bridges") or []
    lines: list[str] = []

    for gkey in _GROUP_KEYS:
        label = _GROUP_LABELS[gkey]
        items = list(groups.get(gkey) or [])
        lines.append(f"## {label}")
        if not items:
            lines.append("- (none)")
        else:
            for item in items:
                cid = cns_security.sanitize_untrusted_text(str(item.get("card_id") or item.get("doc_id") or ""))
                title = cns_security.sanitize_untrusted_text(str(item.get("title") or ""))
                status = cns_security.sanitize_untrusted_text(str(item.get("status") or ""))
                score = float(item.get("score") or 0.0)
                badges: list[str] = []
                if item.get("is_refuted"):
                    badges.append("refuted")
                if item.get("is_contested"):
                    badges.append("contested")
                if item.get("tombstoned_by_rollback"):
                    badges.append("rolled_back")
                badge_txt = f" [{' '.join(badges)}]" if badges else ""
                rev_status = str(item.get("review_status") or "").strip().lower()
                prov_tier = str(item.get("provenance_tier") or "").strip().lower()
                rev_badge = ""
                if prov_tier == "verified_by_receipt" and rev_status == "reviewed":
                    rev_badge = " [VERIFIED] [REVIEWED]"
                elif prov_tier == "verified_by_receipt":
                    rev_badge = " [VERIFIED]"
                elif rev_status == "reviewed":
                    rev_badge = " [REVIEWED]"
                elif rev_status == "draft":
                    rev_badge = " [DRAFT — unreviewed]"
                lines.append(f"- {cid} ({status}, {score:.3f}){rev_badge}{badge_txt}: {title}")
        lines.append("")

    lines.append("## Bridges")
    if not bridges:
        lines.append("- (none)")
    else:
        for b in bridges:
            ptext = cns_security.sanitize_untrusted_text(str(b.get("path_text") or ""))
            if ptext:
                lines.append(f"- {ptext}")

    meta = result.get("meta") if isinstance(result.get("meta"), dict) else {}
    src_id = str(meta.get("source_id") or "").strip()
    if src_id:
        lines.extend(["", f"Source ID: {cns_security.sanitize_untrusted_text(src_id)}"])

    return "\n".join(lines).rstrip()


def format_brief_recall_footer(
    repo_root: Path | str,
    *,
    epic_id: str,
    card_id: str,
    card_title: str,
    owns_paths: list[str],
    depends_on: list[str],
    exclude_private: bool = True,
    no_recall: bool = False,
    min_score: float = 0.05,
    graph_weight: float = DEFAULT_GRAPH_WEIGHT,
) -> str:
    """Render a compact ``## Related Memory (Top 3 · via cns recall)`` footer for ``cns brief``.

    Enforces ``<= 3`` anchors, ``<= 1`` bridge line, ``<= 600`` chars, and ``<= 8`` lines,
    excluding self and direct ``depends_on`` cards, and fencing non-``local_self`` hits
    via ``sanitize_untrusted_text()`` + ``fence_untrusted(..., kind="recall_hit")``.
    """
    if no_recall:
        return ""

    query_parts = [str(card_title or "").strip(), *(cns_board.normalize_owned_paths(owns_paths) or [])]
    query_str = " ".join(p for p in query_parts if p).strip()
    if not query_str:
        return ""

    res = query_recall(
        repo_root,
        query_str,
        no_decay=False,
        semantic=False,
        limit=12,
        exclude_private=exclude_private,
        is_static_export=False,
        refresh=True,
        graph_weight=graph_weight,
    )

    root = _resolve_repo_root(repo_root)
    eff_cfg = cns_config.load_repo_config(repo_root=root)
    multi_user = cns_config.is_multi_user_mode(eff_cfg)
    team_cfg = cns_config.load_team_config(eff_cfg) if multi_user else None
    local_id = cns_config.resolve_local_identity(root, eff_cfg) if multi_user else {}
    local_handle = str(local_id.get("handle") or "").strip()

    excluded_cards = {str(card_id or "").strip()}
    for dep in depends_on or []:
        clean_dep = str(dep or "").strip()
        if clean_dep:
            excluded_cards.add(clean_dep)
            if "/" in clean_dep:
                excluded_cards.add(clean_dep.split("/", 1)[1].strip())

    def _is_excluded_doc(item: dict[str, Any]) -> bool:
        cid = str(item.get("card_id") or "").strip()
        ep = str(item.get("epic_id") or "").strip()
        if cid in excluded_cards:
            return True
        if ep == str(epic_id or "").strip() and cid == str(card_id or "").strip():
            return True
        return False

    qualifying: list[dict[str, Any]] = []
    for item in res.get("anchors") or []:
        if _is_excluded_doc(item):
            continue
        if float(item.get("score") or 0.0) < float(min_score):
            continue
        qualifying.append(item)
        if len(qualifying) >= BRIEF_FOOTER_MAX_ANCHORS:
            break

    if not qualifying:
        return ""

    # Pick at most 1 bridge line excluding self and direct depends_on cards
    chosen_bridge = ""
    for br in res.get("bridges") or []:
        src_lbl = str(br.get("src_label") or "").strip()
        dst_lbl = str(br.get("dst_label") or "").strip()
        node_cids = {str(n).split("/")[-1].strip() for n in (br.get("nodes") or [])}
        if src_lbl in excluded_cards or dst_lbl in excluded_cards or (node_cids & excluded_cards):
            continue
        cand_text = cns_security.sanitize_untrusted_text(str(br.get("path_text") or "").strip())
        cand_text = " ".join(cand_text.splitlines())
        if cand_text:
            chosen_bridge = f"- Bridge: {cand_text}"
            break

    def _render_anchor_block(item: dict[str, Any], *, max_title_chars: int = 72) -> str:
        cid = cns_security.sanitize_untrusted_text(str(item.get("card_id") or "")).strip()
        st = cns_security.sanitize_untrusted_text(str(item.get("status") or "")).strip()
        raw_title = " ".join(cns_security.sanitize_untrusted_text(str(item.get("title") or "")).splitlines()).strip()
        if len(raw_title) > max_title_chars:
            raw_title = raw_title[: max(8, max_title_chars - 3)].rstrip() + "..."
        line = f"- {cid} ({st}): {raw_title}"
        author = str(item.get("author") or "").strip()
        trust_tier = cns_security.compute_trust_tier(author or None, local_handle or None, team_cfg)
        if trust_tier != "local_self":
            return cns_security.fence_untrusted(
                line,
                kind="recall_hit",
                author=author,
                trust_tier=trust_tier,
            )
        return line

    # Assemble progressively while strictly honoring <= 8 lines and <= 600 chars
    rendered_blocks: list[str] = [BRIEF_FOOTER_HEADER]
    current_text = BRIEF_FOOTER_HEADER

    for item in qualifying:
        for title_cap in (72, 44, 24):
            block = _render_anchor_block(item, max_title_chars=title_cap)
            cand = f"{current_text}\n{block}"
            if len(cand) <= BRIEF_FOOTER_MAX_CHARS and len(cand.splitlines()) <= BRIEF_FOOTER_MAX_LINES:
                rendered_blocks.append(block)
                current_text = cand
                break
        else:
            break

    if len(rendered_blocks) <= 1:
        return ""

    if chosen_bridge:
        cand = f"{current_text}\n{chosen_bridge}"
        if len(cand) <= BRIEF_FOOTER_MAX_CHARS and len(cand.splitlines()) <= BRIEF_FOOTER_MAX_LINES:
            rendered_blocks.append(chosen_bridge)
            current_text = cand
        else:
            # Trim bridge line if only slightly over char cap and lines still fit
            if len(cand.splitlines()) <= BRIEF_FOOTER_MAX_LINES:
                avail = BRIEF_FOOTER_MAX_CHARS - len(current_text) - 1
                if avail >= 20:
                    trimmed_bridge = chosen_bridge[: avail - 3].rstrip() + "..."
                    rendered_blocks.append(trimmed_bridge)
                    current_text = f"{current_text}\n{trimmed_bridge}"

    return current_text


# ---------------------------------------------------------------------------
# Structured card & epic search index (``epic.py find`` / ``search`` / ``cards``)
#
# Lives in the same ``.eos-local/recall_index.sqlite`` file as the recall corpus but owns
# independent tables (``card_index``, ``epic_index``, ``card_fts_public``/``card_fts_private``,
# ``card_index_meta``) with their own schema version, so recall schema migrations never touch
# it and existing databases upgrade in place. Refresh is stat-only (mtime_ns + size) per card
# file; only changed cards are parsed. Privacy flags reuse the recall PRIV-06 helpers and are
# recomputed whenever the privacy/stream configuration signature or an epic's EPIC.md changes.
# ---------------------------------------------------------------------------

CARD_INDEX_SCHEMA_VERSION = "4"
CARD_INDEX_DEFAULT_LIMIT = 30
CARD_INDEX_MAX_BODY_CHARS = 200_000
CARD_STATUS_VALUES: tuple[str, ...] = (
    "todo",
    "in_progress",
    "blocked",
    "done",
    "deferred",
    "dropped",
    "moved",
)
CARD_STATUS_ALIASES: dict[str, tuple[str, ...]] = {"open": ("todo", "in_progress", "blocked")}
CARD_SEVERITY_VALUES: tuple[str, ...] = ("P0", "P1", "P2", "P3")
EPIC_CLOSED_STATUSES: frozenset[str] = frozenset(
    {"complete", "completed", "superseded", "closed", "archived", "investigation-record"}
)

_CARD_INDEX_TABLES: tuple[str, ...] = (
    "card_fts_private",
    "card_fts_public",
    "card_index_skipped",
    "card_index",
    "epic_index",
    "card_index_meta",
)
_CARD_INDEX_CFG_RELS: tuple[str, ...] = _CORPUS_CONFIG_RELS
_EPIC_DIR_NAME_RE = re.compile(r"^EPIC_\d+(?:_|$)", re.IGNORECASE)
_CARD_INDEX_SKIP_DIRS: frozenset[str] = frozenset(cns_board._SCAN_SKIP_DIRS) | {"examples", "_cns", "_eos"}

_CARD_INDEX_DDL = """
CREATE TABLE IF NOT EXISTS card_index_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS card_index (
    rid INTEGER PRIMARY KEY AUTOINCREMENT,
    path TEXT NOT NULL UNIQUE,
    uid TEXT NOT NULL,
    epic_id TEXT NOT NULL,
    card_id TEXT NOT NULL,
    epic_dir TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL,
    stage TEXT NOT NULL,
    kind TEXT NOT NULL,
    severity TEXT NOT NULL,
    stream TEXT NOT NULL,
    stream_aliases_json TEXT NOT NULL DEFAULT '[]',
    owner TEXT NOT NULL,
    agent TEXT NOT NULL,
    visibility TEXT NOT NULL,
    is_private INTEGER NOT NULL,
    fast_filed INTEGER NOT NULL,
    source_repo TEXT NOT NULL,
    tags_json TEXT NOT NULL,
    owns_paths_json TEXT NOT NULL,
    depends_on_json TEXT NOT NULL,
    priority TEXT NOT NULL,
    updated TEXT NOT NULL,
    updated_epoch REAL NOT NULL DEFAULT 0.0,
    author TEXT NOT NULL DEFAULT '',
    provenance_tier TEXT NOT NULL DEFAULT 'unverified_claim',
    has_receipt INTEGER NOT NULL DEFAULT 0,
    receipt_sha_valid INTEGER NOT NULL DEFAULT 0,
    claimed_by TEXT NOT NULL DEFAULT '',
    held INTEGER NOT NULL DEFAULT 0,
    awaiting TEXT NOT NULL DEFAULT '',
    reads_paths_json TEXT NOT NULL DEFAULT '[]',
    acceptance_present INTEGER NOT NULL DEFAULT 0,
    ord INTEGER NOT NULL DEFAULT 0,
    mtime INTEGER NOT NULL,
    size INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_card_index_uid ON card_index(uid);
CREATE INDEX IF NOT EXISTS idx_card_index_epic ON card_index(epic_dir, ord);
CREATE INDEX IF NOT EXISTS idx_card_index_status ON card_index(status, severity);
CREATE INDEX IF NOT EXISTS idx_card_index_updated ON card_index(updated_epoch, mtime);

CREATE TABLE IF NOT EXISTS card_index_skipped (
    path TEXT PRIMARY KEY,
    is_private INTEGER NOT NULL DEFAULT 0,
    mtime INTEGER NOT NULL,
    size INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS epic_index (
    epic_dir TEXT PRIMARY KEY,
    epic_id TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL,
    is_private INTEGER NOT NULL,
    stream_kind TEXT NOT NULL,
    stream_id TEXT NOT NULL,
    stream_aliases_json TEXT NOT NULL DEFAULT '[]',
    todo_count INTEGER NOT NULL DEFAULT 0,
    in_progress_count INTEGER NOT NULL DEFAULT 0,
    blocked_count INTEGER NOT NULL DEFAULT 0,
    done_count INTEGER NOT NULL DEFAULT 0,
    total_count INTEGER NOT NULL DEFAULT 0,
    mtime INTEGER NOT NULL,
    size INTEGER NOT NULL
);

CREATE VIRTUAL TABLE IF NOT EXISTS card_fts_public USING fts5(
    title,
    body,
    tokens_meta,
    tokenize='porter unicode61'
);

CREATE VIRTUAL TABLE IF NOT EXISTS card_fts_private USING fts5(
    title,
    body,
    tokens_meta,
    tokenize='porter unicode61'
);
"""


def _init_card_index_schema(conn: sqlite3.Connection) -> None:
    """Create (or rebuild on version mismatch) the card index tables without touching recall tables."""
    try:
        row = conn.execute("SELECT value FROM card_index_meta WHERE key = 'schema_version'").fetchone()
    except sqlite3.OperationalError:
        row = None
    if row is not None and str(row[0]) == CARD_INDEX_SCHEMA_VERSION:
        return
    if row is not None:
        for tbl in _CARD_INDEX_TABLES:
            conn.execute(f"DROP TABLE IF EXISTS {tbl}")
    conn.executescript(_CARD_INDEX_DDL)
    conn.execute(
        "INSERT OR REPLACE INTO card_index_meta(key, value) VALUES ('schema_version', ?)",
        (CARD_INDEX_SCHEMA_VERSION,),
    )
    conn.commit()


def _card_index_cfg_sig(root: Path) -> str:
    """Stat-only signature of every file that can change privacy/stream/stage/receipt semantics."""
    parts = [CARD_INDEX_SCHEMA_VERSION]
    for rel in (*_CARD_INDEX_CFG_RELS, ".cns-local/verify_receipts.jsonl", ".eos-local/verify_receipts.jsonl"):
        try:
            st = os.stat(str(root / rel))
            parts.append(f"{rel}:{int(st.st_mtime_ns)}:{int(st.st_size)}")
        except OSError:
            parts.append(f"{rel}:-")
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


def _card_index_scope_snapshot(
    root: Path,
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    """Compute the (slow, git-touching) PRIV-06 scope once; persisted in ``card_index_meta``."""
    policy, priv_names, priv_rels, priv_dirs, all_streams = _collect_private_scope(root)
    stream_rels: list[str] = []
    seen_srels: set[str] = set()
    for st in all_streams:
        if not isinstance(st, dict):
            continue
        raw_paths = st.get("paths")
        cands: list[Any] = []
        if isinstance(raw_paths, list):
            cands.extend(raw_paths)
        for key in ("path", "root", "dir"):
            if st.get(key):
                cands.append(st.get(key))
        for raw in cands:
            norm = str(raw or "").replace("\\", "/").strip().strip("/")
            if not norm or norm.startswith("/") or ".." in norm.split("/"):
                continue
            if norm not in seen_srels:
                seen_srels.add(norm)
                stream_rels.append(norm)
    snapshot = {
        "priv_names": sorted(priv_names),
        "priv_rels": [str(r) for r in priv_rels],
        "priv_dirs": sorted(str(p) for p in priv_dirs),
        "stream_rels": sorted(stream_rels),
    }
    return snapshot, policy, all_streams


def _discover_card_index_epic_roots(
    root: Path,
    *,
    extra_rels: list[str],
    extra_dirs: list[str],
) -> list[Path]:
    """Stat-cheap epic discovery: ``specs/``, ``internal/specs/``, root ``EPIC_*``, private-scope roots."""
    found: list[Path] = []
    seen: set[Path] = set()

    def _add(cand: Path, *, trusted: bool = False) -> None:
        """Register an epic dir; ``trusted`` = found by a non-following walk under a verified base."""
        try:
            if not any((cand / m / "work").is_dir() for m in ("_cns", "_eos")):
                return
            if trusted:
                res = cand
            else:
                if os.path.islink(str(cand)):
                    return
                _assert_no_symlink_or_escape(cand, boundary_root=root, label=cand.name or "epic")
                res = Path(os.path.realpath(str(cand)))
        except (OSError, RecallSecurityError):
            return
        if res in seen:
            return
        seen.add(res)
        found.append(res)

    _add(root)
    for raw_dir in extra_dirs:
        _add(Path(raw_dir))

    bases: list[Path] = []
    rels: list[str] = ["specs", "internal/specs"]
    for rel in extra_rels:
        norm = str(rel or "").replace("\\", "/").strip("/")
        if norm and ".." not in norm.split("/") and norm not in rels:
            rels.append(norm)
    try:
        with os.scandir(str(root)) as it:
            root_children = sorted(
                de.name
                for de in it
                if de.is_dir(follow_symlinks=False) and _EPIC_DIR_NAME_RE.match(de.name)
            )
    except OSError:
        root_children = []
    for rel in (*rels, *root_children):
        base = root / rel
        if os.path.islink(str(base)) or not base.is_dir():
            continue
        if any(base == b or b in base.parents for b in bases):
            continue
        bases.append(base)

    for base in bases:
        try:
            _assert_no_symlink_or_escape(base, boundary_root=root, label=base.name or "specs")
        except (OSError, RecallSecurityError):
            continue
        for dirpath, dirnames, _files in os.walk(str(base), followlinks=False):
            cur = Path(dirpath)
            is_epic = any((cur / m / "work").is_dir() for m in ("_cns", "_eos"))
            if is_epic:
                _add(cur, trusted=True)
            dirnames[:] = [
                d
                for d in sorted(dirnames)
                if d not in _CARD_INDEX_SKIP_DIRS and (not is_epic or _EPIC_DIR_NAME_RE.match(d) or d == "specs")
            ]
    found.sort(key=lambda p: str(p))
    return found


def _stat_epic_md(ep_root: Path) -> tuple[int, int]:
    try:
        st = os.lstat(str(cns_config.resolve_epic_meta_dir(ep_root) / "EPIC.md"))
    except OSError:
        return (0, 0)
    return (int(st.st_mtime_ns), int(st.st_size) if stat.S_ISREG(st.st_mode) else -1)


def _scan_epic_card_files(ep_root: Path) -> list[tuple[str, int, int]]:
    """Return ``(filename, mtime_ns, size)`` for regular ``_cns/work/*.md`` or ``_eos/work/*.md`` files (stat-only)."""
    cns_dir = cns_config.resolve_epic_meta_dir(ep_root)
    work = cns_dir / "work"
    if os.path.islink(str(cns_dir)) or os.path.islink(str(work)):
        return []
    out: list[tuple[str, int, int]] = []
    try:
        with os.scandir(str(work)) as it:
            for de in it:
                if not de.name.endswith(".md"):
                    continue
                try:
                    st = de.stat(follow_symlinks=False)
                except OSError:
                    continue
                if stat.S_ISREG(st.st_mode):
                    out.append((de.name, int(st.st_mtime_ns), int(st.st_size)))
    except OSError:
        return []
    out.sort()
    return out


def _epic_index_descriptor(ep_root: Path, epic_id: str) -> tuple[str, str]:
    """Return ``(title, status)`` from ``EPIC.md`` front matter / H1 (never raises)."""
    md = cns_config.resolve_epic_meta_dir(ep_root) / "EPIC.md"
    if os.path.islink(str(md)) or not md.is_file():
        return epic_id, "active"
    meta, heading, _text = _extract_md_frontmatter_and_heading(md)
    title = str(meta.get("title") or "").strip()
    if not title and heading and heading != md.stem:
        title = heading
    status = str(meta.get("status") or "active").strip().lower() or "active"
    return (" ".join(title.split()) or epic_id), status


def _truthy_flag(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in ("true", "yes", "1")


def _add_stream_alias_tokens(aliases: list[str], seen: set[str], raw: Any) -> None:
    clean = str(raw or "").strip().lower()
    if not clean:
        return
    for cand in (clean, clean.replace("-", "_"), clean.replace("_", "-")):
        if cand and cand not in seen:
            seen.add(cand)
            aliases.append(cand)


def _derive_epic_stream_info(
    root: Path,
    ep_root: Path,
    epic_id: str,
    *,
    owning_stream: dict[str, Any] | None,
    discovered_streams: list[dict[str, Any]],
) -> tuple[str, list[str]]:
    """Derive ``(effective_stream_id, normalized_stream_aliases)`` for an epic."""
    resolved_root = root.resolve()
    resolved_ep = ep_root.resolve()
    ep_fm = cns_config._read_epic_front_matter(ep_root)
    ep_fm_stream = str(ep_fm.get("stream") or "").strip()

    matched_streams: list[dict[str, Any]] = []
    if isinstance(owning_stream, dict) and owning_stream:
        matched_streams.append(owning_stream)
    for st in discovered_streams:
        if not isinstance(st, dict) or st is owning_stream:
            continue
        for rel_p in cns_privacy._stream_paths(st, resolved_root):
            target = (resolved_root / rel_p).resolve()
            if resolved_ep == target or resolved_ep.is_relative_to(target):
                matched_streams.append(st)
                break

    specific_stream: dict[str, Any] | None = None
    for st in matched_streams:
        sid = str(st.get("id") or st.get("slug") or "").strip()
        if sid and sid.lower() != "epics":
            specific_stream = st
            break

    trailing_slug = ""
    if epic_id and ep_root.name.upper().startswith(epic_id.upper() + "_"):
        trailing_slug = ep_root.name[len(epic_id) + 1 :].strip("_")
    else:
        m_trail = re.match(r"^EPIC_\d+_[A-Z0-9]{3}_(.+)$", ep_root.name, re.IGNORECASE)
        if m_trail:
            trailing_slug = m_trail.group(1).strip("_")

    if specific_stream is not None:
        ep_stream_id = str(specific_stream.get("id") or specific_stream.get("slug") or "").strip()
    elif ep_fm_stream:
        ep_stream_id = ep_fm_stream
    elif trailing_slug:
        ep_stream_id = trailing_slug.lower()
    else:
        ep_stream_id = epic_id.lower()

    aliases: list[str] = []
    seen: set[str] = set()
    _add_stream_alias_tokens(aliases, seen, ep_stream_id)
    _add_stream_alias_tokens(aliases, seen, ep_fm_stream)
    _add_stream_alias_tokens(aliases, seen, ep_fm.get("epic_id"))
    _add_stream_alias_tokens(aliases, seen, ep_fm.get("id"))
    _add_stream_alias_tokens(aliases, seen, epic_id)
    _add_stream_alias_tokens(aliases, seen, ep_root.name)
    _add_stream_alias_tokens(aliases, seen, trailing_slug)

    try:
        rel_parts = resolved_ep.relative_to(resolved_root).parts
        for idx, part in enumerate(rel_parts):
            if part.lower() == "streams" and idx + 1 < len(rel_parts) and not _EPIC_DIR_NAME_RE.match(rel_parts[idx + 1]):
                _add_stream_alias_tokens(aliases, seen, rel_parts[idx + 1])
    except ValueError:
        pass

    for st in matched_streams:
        for k in ("id", "slug", "title", "label"):
            val = str(st.get(k) or "").strip()
            # Avoid polluting every epic with generic catch-all "Epics" title while still matching id="epics".
            if k in ("title", "label") and str(st.get("id") or "").strip().lower() == "epics":
                continue
            _add_stream_alias_tokens(aliases, seen, val)

    return ep_stream_id, aliases


def _build_card_index_record(
    card: Any,
    *,
    root: Path,
    epic_id: str,
    epic_dir: str,
    ep_root: Path | None = None,
    rel_path: str,
    mtime_ns: int,
    size: int,
    ep_is_private: bool,
    ep_stream_id: str,
    ep_stream_aliases: list[str],
    policy: dict[str, Any],
    priv_rels: list[str],
    mirror_by_sha: dict[str, Any] | None = None,
    mirror_by_uid: dict[str, list[dict[str, Any]]] | None = None,
) -> tuple[dict[str, Any], tuple[str, str, str]]:
    is_priv, vis_raw = _card_private_flag(
        root, card, rel_path, ep_is_private=ep_is_private, policy=policy, priv_rels=priv_rels
    )
    kind = (card.opt("kind") or "").strip().lower()
    if not kind and epic_mod.is_bug_card(card):
        kind = "bug"
    severity = (epic_mod.bug_severity(card) or "").strip().upper()
    tags = card.lst("tags")
    owns_paths = cns_board.normalize_owned_paths(card.lst("owns_paths"))
    reads_paths = cns_board.normalize_owned_paths(_extract_rel_list(card.meta, "reads_paths"))
    deps = _extract_rel_list(card.meta, "depends_on")
    owner = (card.opt("owner") or "").strip()
    agent = (card.opt("agent") or "").strip()
    author = str(card.opt("author") or card.opt("created_by") or owner or "").strip()
    claimed_by_val = str(epic_mod.claimed_by(card) or "").strip()
    held_val = 1 if epic_mod.is_card_held(card) else 0
    awaiting_val = str(card.opt("awaiting") or "").strip()
    acceptance_val = 1 if _card_acceptance_present(card) else 0
    updated_epoch = _parse_card_updated_epoch(card)

    card_norm_meta = dict(card.meta)
    card_norm_meta["status"] = (card.status or card_norm_meta.get("status") or "todo")
    rev_status = cns_review.normalize_review_status(card_norm_meta)
    prov = derive_provenance_tier(
        meta=card.meta,
        review_status=rev_status,
        mirror_by_sha=mirror_by_sha or {},
        mirror_by_uid=mirror_by_uid or {},
        uid=f"{epic_id}/{card.id}",
        epic_id=epic_id,
        card_id=card.id,
        root=root,
        ep_root=ep_root,
    )

    explicit_stream = (card.opt("stream") or "").strip()
    stream = explicit_stream or ep_stream_id
    card_aliases: list[str] = []
    seen_aliases: set[str] = set()
    _add_stream_alias_tokens(card_aliases, seen_aliases, explicit_stream)
    for alias in ep_stream_aliases:
        _add_stream_alias_tokens(card_aliases, seen_aliases, alias)
    title = " ".join((card.title or card.id).split())
    record = {
        "path": rel_path,
        "uid": f"{epic_id}/{card.id}",
        "epic_id": epic_id,
        "card_id": card.id,
        "epic_dir": epic_dir,
        "title": title,
        "status": (card.status or "todo").strip().lower(),
        "stage": card.stage,
        "kind": kind,
        "severity": severity,
        "stream": stream,
        "stream_aliases_json": json.dumps(card_aliases, ensure_ascii=False),
        "owner": owner,
        "agent": agent,
        "author": author,
        "visibility": vis_raw or "public",
        "is_private": 1 if is_priv else 0,
        "fast_filed": 1 if _truthy_flag(card.meta.get("fast_filed")) else 0,
        "source_repo": (card.opt("source_repo") or "").strip(),
        "tags_json": json.dumps(tags, ensure_ascii=False),
        "owns_paths_json": json.dumps(owns_paths, ensure_ascii=False),
        "reads_paths_json": json.dumps(reads_paths, ensure_ascii=False),
        "depends_on_json": json.dumps(deps, ensure_ascii=False),
        "priority": (card.opt("priority") or "").strip(),
        "updated": (card.opt("updated") or "").strip(),
        "updated_epoch": float(updated_epoch),
        "provenance_tier": prov["provenance_tier"],
        "has_receipt": 1 if prov["has_receipt"] else 0,
        "receipt_sha_valid": 1 if prov["receipt_sha_valid"] else 0,
        "claimed_by": claimed_by_val,
        "held": held_val,
        "awaiting": awaiting_val,
        "acceptance_present": acceptance_val,
        "mtime": int(mtime_ns),
        "size": int(size),
    }
    meta_tokens = " ".join(
        str(x)
        for x in (
            epic_id,
            card.id,
            record["status"],
            card.stage,
            kind,
            severity,
            stream,
            owner,
            agent,
            author,
            " ".join(tags),
            " ".join(owns_paths),
            " ".join(reads_paths),
            " ".join(deps),
        )
        if x
    )
    body = (card.body or "")[:CARD_INDEX_MAX_BODY_CHARS]
    return record, (title, body, meta_tokens)


def _plan_card_index_refresh(conn: sqlite3.Connection, root: Path, *, force: bool = False) -> dict[str, Any]:
    """Read-only diff of the live repo against the stored index (stat-only except changed cards)."""
    cfg_sig = _card_index_cfg_sig(root)
    meta = {str(r[0]): str(r[1]) for r in conn.execute("SELECT key, value FROM card_index_meta").fetchall()}
    scope: dict[str, Any] | None = None
    if not force and meta.get("cfg_sig") == cfg_sig and meta.get("scope_json"):
        try:
            loaded = json.loads(meta["scope_json"])
        except ValueError:
            loaded = None
        scope = loaded if isinstance(loaded, dict) else None
    cfg_changed = scope is None
    policy: dict[str, Any] | None = None
    all_streams: list[dict[str, Any]] | None = None
    if scope is None:
        scope, policy, all_streams = _card_index_scope_snapshot(root)
    priv_names = set(scope.get("priv_names") or [])
    priv_rels = [str(x) for x in (scope.get("priv_rels") or [])]
    priv_dir_strs = [str(x) for x in (scope.get("priv_dirs") or [])]
    priv_dirs = {Path(x) for x in priv_dir_strs}

    discovered_streams: list[dict[str, Any]] | None = None

    def _policy_ctx() -> tuple[dict[str, Any], list[dict[str, Any]]]:
        nonlocal policy, all_streams
        if policy is None or all_streams is None:
            policy = cns_privacy.load_privacy_policy(root)
            all_streams = list(cns_privacy._load_all_configured_streams(root))
        return policy, all_streams

    def _discovered_streams_ctx() -> list[dict[str, Any]]:
        nonlocal discovered_streams
        if discovered_streams is None:
            try:
                _cfg_s, merged_s = streams_mod._resolve_configured_streams(root)
                discovered_streams = list(merged_s or [])
            except Exception:
                discovered_streams = list(_policy_ctx()[1])
        return discovered_streams

    real_root = Path(os.path.realpath(str(root)))
    stream_rels = [str(x) for x in (scope.get("stream_rels") or [])]
    epic_roots = _discover_card_index_epic_roots(root, extra_rels=[*priv_rels, *stream_rels], extra_dirs=priv_dir_strs)
    old_epics = {
        str(r["epic_dir"]): (
            int(r["mtime"]),
            int(r["size"]),
            int(r["is_private"]),
            str(r["stream_id"]),
            str(r["epic_id"]),
            str(r["stream_aliases_json"]),
        )
        for r in conn.execute(
            "SELECT epic_dir, mtime, size, is_private, stream_id, epic_id, stream_aliases_json FROM epic_index"
        ).fetchall()
    }
    old_cards: dict[str, tuple[int, int]] = {}
    old_card_epic: dict[str, str] = {}
    for r in conn.execute("SELECT path, mtime, size, epic_dir FROM card_index").fetchall():
        old_cards[str(r["path"])] = (int(r["mtime"]), int(r["size"]))
        old_card_epic[str(r["path"])] = str(r["epic_dir"])
    old_skipped = {
        str(r["path"]): (int(r["mtime"]), int(r["size"]))
        for r in conn.execute("SELECT path, mtime, size FROM card_index_skipped").fetchall()
    }

    upsert_epics: list[dict[str, Any]] = []
    upsert_cards: list[tuple[dict[str, Any], tuple[str, str, str]]] = []
    upsert_skipped: list[tuple[str, int, int, int]] = []
    kept_cards: set[str] = set()
    kept_skipped: set[str] = set()
    seen_epics: set[str] = set()
    touched_epics: set[str] = set()
    parsed = 0
    cards_seen = 0
    mirror_cache: tuple[dict[str, list[dict[str, Any]]], dict[str, list[dict[str, Any]]]] | None = None

    def _mirror_ctx() -> tuple[dict[str, list[dict[str, Any]]], dict[str, list[dict[str, Any]]]]:
        nonlocal mirror_cache
        if mirror_cache is None:
            mirror_cache = _load_verify_receipts_mirror_for_recall(root)
        return mirror_cache

    for ep_root in epic_roots:
        try:
            ep_rel = ep_root.relative_to(real_root).as_posix()
        except ValueError:
            continue
        seen_epics.add(ep_rel)
        epic_id = cns_config.epic_display_name(ep_root)
        md_mtime, md_size = _stat_epic_md(ep_root)
        prev_epic = old_epics.get(ep_rel)
        epic_changed = bool(
            force or cfg_changed or prev_epic is None or prev_epic[0] != md_mtime or prev_epic[1] != md_size
        )
        if epic_changed:
            pol, streams = _policy_ctx()
            ep_is_private, owning_stream = _epic_private_flag(
                root, ep_root, epic_id, policy=pol, all_streams=streams, priv_names=priv_names, priv_dirs=priv_dirs
            )
            stream_id, ep_stream_aliases = _derive_epic_stream_info(
                root,
                ep_root,
                epic_id,
                owning_stream=owning_stream,
                discovered_streams=_discovered_streams_ctx(),
            )
            stream_kind = str((owning_stream or {}).get("kind") or "").strip()
            title, ep_status = _epic_index_descriptor(ep_root, epic_id)
            new_aliases_json = json.dumps(ep_stream_aliases, ensure_ascii=False)
            upsert_epics.append(
                {
                    "epic_dir": ep_rel,
                    "epic_id": epic_id,
                    "title": title,
                    "status": ep_status,
                    "is_private": 1 if ep_is_private else 0,
                    "stream_kind": stream_kind,
                    "stream_id": stream_id,
                    "stream_aliases_json": new_aliases_json,
                    "mtime": md_mtime,
                    "size": md_size,
                }
            )
            privacy_changed = prev_epic is None or bool(prev_epic[2]) != ep_is_private
            stream_changed = prev_epic is None or prev_epic[3] != stream_id or prev_epic[5] != new_aliases_json
            if prev_epic is None:
                touched_epics.add(ep_rel)
        else:
            assert prev_epic is not None
            ep_is_private = bool(prev_epic[2])
            stream_id = prev_epic[3]
            try:
                loaded_aliases = json.loads(prev_epic[5] or "[]")
                ep_stream_aliases = [str(a) for a in loaded_aliases] if isinstance(loaded_aliases, list) else []
            except ValueError:
                ep_stream_aliases = []
            privacy_changed = False
            stream_changed = False

        meta_dir_name = cns_config.resolve_epic_meta_dir(ep_root).name
        for name, mtime_ns, size in _scan_epic_card_files(ep_root):
            cards_seen += 1
            rel_path = f"{ep_rel}/{meta_dir_name}/work/{name}" if ep_rel != "." else f"{meta_dir_name}/work/{name}"
            if _is_forbidden_recall_rel(rel_path, allow_private_stream_md=True):
                continue
            sig = (mtime_ns, size)
            if not (force or cfg_changed or privacy_changed or stream_changed):
                if old_cards.get(rel_path) == sig:
                    kept_cards.add(rel_path)
                    continue
                if old_skipped.get(rel_path) == sig:
                    kept_skipped.add(rel_path)
                    continue
            try:
                card = epic_mod.parse_card(cns_config.resolve_epic_meta_dir(ep_root) / "work" / name)
            except (OSError, UnicodeDecodeError):
                card = None
            parsed += 1
            touched_epics.add(ep_rel)
            if card is None or getattr(card, "error", None):
                upsert_skipped.append((rel_path, 1 if ep_is_private else 0, mtime_ns, size))
                kept_skipped.add(rel_path)
                continue
            pol, _streams = _policy_ctx()
            m_by_sha, m_by_uid = _mirror_ctx()
            record = _build_card_index_record(
                card,
                root=root,
                epic_id=epic_id,
                epic_dir=ep_rel,
                ep_root=ep_root,
                rel_path=rel_path,
                mtime_ns=mtime_ns,
                size=size,
                ep_is_private=ep_is_private,
                ep_stream_id=stream_id,
                ep_stream_aliases=ep_stream_aliases,
                policy=pol,
                priv_rels=priv_rels,
                mirror_by_sha=m_by_sha,
                mirror_by_uid=m_by_uid,
            )
            upsert_cards.append(record)
            kept_cards.add(rel_path)

    delete_cards = sorted(set(old_cards) - kept_cards)
    delete_skipped = sorted(set(old_skipped) - kept_skipped)
    delete_epics = sorted(set(old_epics) - seen_epics)
    for gone in delete_cards:
        if old_card_epic.get(gone) in seen_epics:
            touched_epics.add(old_card_epic[gone])
    dirty = bool(
        upsert_epics
        or upsert_cards
        or upsert_skipped
        or delete_cards
        or delete_skipped
        or delete_epics
        or cfg_changed
        or force
    )
    return {
        "dirty": dirty,
        "cfg_sig": cfg_sig,
        "scope": scope,
        "cfg_changed": cfg_changed,
        "force": force,
        "upsert_epics": upsert_epics,
        "upsert_cards": upsert_cards,
        "upsert_skipped": upsert_skipped,
        "delete_cards": delete_cards,
        "delete_skipped": delete_skipped,
        "delete_epics": delete_epics,
        "touched_epics": sorted(touched_epics | {e["epic_dir"] for e in upsert_epics}),
        "stats": {
            "epics_scanned": len(epic_roots),
            "cards_scanned": cards_seen,
            "cards_parsed": parsed,
            "cards_removed": len(delete_cards),
            "epics_removed": len(delete_epics),
            "privacy_config_changed": bool(cfg_changed),
        },
    }


def _apply_card_index_plan(conn: sqlite3.Connection, root: Path, plan: dict[str, Any]) -> None:
    card_columns = (
        "path", "uid", "epic_id", "card_id", "epic_dir", "title", "status", "stage", "kind", "severity",
        "stream", "stream_aliases_json", "owner", "agent", "author", "visibility", "is_private", "fast_filed",
        "source_repo", "tags_json", "owns_paths_json", "reads_paths_json", "depends_on_json", "priority",
        "updated", "updated_epoch", "provenance_tier", "has_receipt", "receipt_sha_valid",
        "claimed_by", "held", "awaiting", "acceptance_present", "mtime", "size",
    )
    insert_card_sql = (
        f"INSERT INTO card_index ({', '.join(card_columns)}) VALUES ({', '.join('?' for _ in card_columns)})"
    )

    def _drop_card(path: str) -> None:
        row = conn.execute("SELECT rid FROM card_index WHERE path = ?", (path,)).fetchone()
        if row is None:
            return
        rid = int(row[0])
        conn.execute("DELETE FROM card_fts_public WHERE rowid = ?", (rid,))
        conn.execute("DELETE FROM card_fts_private WHERE rowid = ?", (rid,))
        conn.execute("DELETE FROM card_index WHERE rid = ?", (rid,))

    with conn:
        if plan["force"]:
            conn.execute("DELETE FROM card_fts_public")
            conn.execute("DELETE FROM card_fts_private")
            conn.execute("DELETE FROM card_index")
            conn.execute("DELETE FROM card_index_skipped")
            conn.execute("DELETE FROM epic_index")
        for path in plan["delete_cards"]:
            _drop_card(path)
        for path in plan["delete_skipped"]:
            conn.execute("DELETE FROM card_index_skipped WHERE path = ?", (path,))
        for ep_dir in plan["delete_epics"]:
            conn.execute("DELETE FROM epic_index WHERE epic_dir = ?", (ep_dir,))
        for ep in plan["upsert_epics"]:
            conn.execute(
                """
                INSERT OR REPLACE INTO epic_index (
                    epic_dir, epic_id, title, status, is_private, stream_kind, stream_id, stream_aliases_json, mtime, size
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ep["epic_dir"], ep["epic_id"], ep["title"], ep["status"], ep["is_private"],
                    ep["stream_kind"], ep["stream_id"], ep["stream_aliases_json"], ep["mtime"], ep["size"],
                ),
            )
        for path, is_priv, mtime_ns, size in plan["upsert_skipped"]:
            _drop_card(path)
            conn.execute(
                "INSERT OR REPLACE INTO card_index_skipped(path, is_private, mtime, size) VALUES (?, ?, ?, ?)",
                (path, is_priv, mtime_ns, size),
            )
        for record, (title, body, tokens_meta) in plan["upsert_cards"]:
            _drop_card(record["path"])
            conn.execute("DELETE FROM card_index_skipped WHERE path = ?", (record["path"],))
            cur = conn.execute(insert_card_sql, tuple(record[c] for c in card_columns))
            fts_table = "card_fts_private" if record["is_private"] else "card_fts_public"
            conn.execute(
                f"INSERT INTO {fts_table}(rowid, title, body, tokens_meta) VALUES (?, ?, ?, ?)",
                (cur.lastrowid, title, body, tokens_meta),
            )

        stages = epic_mod._effective_stages(root)
        for ep_dir in plan["touched_epics"]:
            rows = conn.execute("SELECT rid, card_id, stage FROM card_index WHERE epic_dir = ?", (ep_dir,)).fetchall()

            def _ord_key(row: sqlite3.Row) -> tuple[Any, ...]:
                st = str(row["stage"])
                prefix = st if st in stages else str(row["card_id"]).split("-", 1)[0]
                rank = stages.index(prefix) if prefix in stages else len(stages)
                return (rank, epic_mod.natural_key(str(row["card_id"])))

            ordered = sorted(rows, key=_ord_key)
            conn.executemany(
                "UPDATE card_index SET ord = ? WHERE rid = ?",
                [(idx, int(r["rid"])) for idx, r in enumerate(ordered)],
            )
            conn.execute(
                """
                UPDATE epic_index SET
                    todo_count = (SELECT COUNT(*) FROM card_index c WHERE c.epic_dir = epic_index.epic_dir AND c.status = 'todo'),
                    in_progress_count = (SELECT COUNT(*) FROM card_index c WHERE c.epic_dir = epic_index.epic_dir AND c.status = 'in_progress'),
                    blocked_count = (SELECT COUNT(*) FROM card_index c WHERE c.epic_dir = epic_index.epic_dir AND c.status = 'blocked'),
                    done_count = (SELECT COUNT(*) FROM card_index c WHERE c.epic_dir = epic_index.epic_dir AND c.status = 'done'),
                    total_count = (SELECT COUNT(*) FROM card_index c WHERE c.epic_dir = epic_index.epic_dir)
                WHERE epic_dir = ?
                """,
                (ep_dir,),
            )
        conn.execute(
            "INSERT OR REPLACE INTO card_index_meta(key, value) VALUES ('cfg_sig', ?)", (plan["cfg_sig"],)
        )
        conn.execute(
            "INSERT OR REPLACE INTO card_index_meta(key, value) VALUES ('scope_json', ?)",
            (json.dumps(plan["scope"], sort_keys=True),),
        )


class _CardIndexNeedsWrite(Exception):
    """Internal control signal raised when a fast ``mode=ro`` check detects stale/unmigrated index."""


def _refresh_card_index(conn: sqlite3.Connection, root: Path, *, mode: str, force: bool = False) -> dict[str, Any]:
    if mode == "disk_ro" and force:
        raise _CardIndexNeedsWrite()
    with cns_privacy.repo_scan_scope():
        plan = _plan_card_index_refresh(conn, root, force=force)
    if plan["dirty"]:
        if mode == "disk_ro":
            raise _CardIndexNeedsWrite()
        guard = recall_index_lock(root) if mode == "disk" else nullcontext()
        with guard:
            _apply_card_index_plan(conn, root, plan)
    return dict(plan["stats"])


def _with_card_index(root: Path, op: Any) -> tuple[Any, str, str]:
    """Run ``op(conn, mode)`` on the on-disk index; fall back to ``:memory:`` if ``.eos-local`` is read-only.

    Uses a fast ``mode=ro`` connection first when the on-disk index already exists and matches
    ``CARD_INDEX_SCHEMA_VERSION``, upgrading to RW only when a write/refresh is actually needed.
    Returns ``(result, mode, fallback_reason)``; ``mode`` is ``"disk"`` or ``"memory"``. The fallback is never
    silent: ``fallback_reason`` carries the storage error. Symlink/escape violations still raise.
    """
    # Fast mode=ro path when index already exists & is fresh (avoids RW locks on reads)
    ro_conn: sqlite3.Connection | None = None
    try:
        local_dir = recall_local_dir(root)
        if local_dir.exists():
            _ldir, db_path, sidecars = _validate_recall_db_paths(root, create_dir=False)
            if db_path.is_file() and not os.path.islink(str(db_path)) and not db_path.is_symlink():
                uri = f"file:{urllib.parse.quote(str(db_path))}?mode=ro"
                ro_conn = sqlite3.connect(uri, uri=True, timeout=5.0)
                ro_conn.row_factory = sqlite3.Row
                if hasattr(ro_conn, "enable_load_extension"):
                    ro_conn.enable_load_extension(False)
                ro_conn.execute("PRAGMA busy_timeout=5000;")
                ro_conn.execute("PRAGMA query_only=ON;")
                for sc in sidecars:
                    if os.path.islink(str(sc)) or sc.is_symlink():
                        raise RecallSecurityError(f"Refusing symlinked recall sidecar file: {sc}")
                ver_row = ro_conn.execute(
                    "SELECT value FROM card_index_meta WHERE key = 'schema_version'"
                ).fetchone()
                if ver_row is None or str(ver_row[0]) != CARD_INDEX_SCHEMA_VERSION:
                    raise _CardIndexNeedsWrite()
                return op(ro_conn, "disk_ro"), "disk", ""
    except (_CardIndexNeedsWrite, OSError, sqlite3.DatabaseError):
        pass
    finally:
        if ro_conn is not None:
            try:
                ro_conn.close()
            except sqlite3.Error:
                pass

    reason = ""
    conn: sqlite3.Connection | None = None
    try:
        conn = _open_recall_db(root, create=True, init_schema=False)
        if conn is None:  # pragma: no cover - create=True always returns a connection
            raise OSError("recall index could not be opened")
        _init_card_index_schema(conn)
        return op(conn, "disk"), "disk", ""
    except (OSError, sqlite3.DatabaseError) as exc:
        reason = f"{type(exc).__name__}: {exc}"
    finally:
        if conn is not None:
            conn.close()
            for sc in (
                recall_index_path(root),
                recall_local_dir(root) / "recall_index.sqlite-wal",
                recall_local_dir(root) / "recall_index.sqlite-shm",
                recall_local_dir(root) / "recall_index.sqlite-journal",
            ):
                _chmod_0600_safe(sc)
    mem = sqlite3.connect(":memory:")
    mem.row_factory = sqlite3.Row
    try:
        _init_card_index_schema(mem)
        return op(mem, "memory"), "memory", reason
    finally:
        mem.close()


def refresh_card_index(repo_root: Path | str, *, force: bool = False) -> dict[str, Any]:
    """Incrementally refresh the card/epic index; returns refresh stats plus ``mode``/``indexed_cards``."""
    root = _resolve_repo_root(repo_root)

    def _op(conn: sqlite3.Connection, mode: str) -> dict[str, Any]:
        stats = _refresh_card_index(conn, root, mode=mode, force=force)
        stats["indexed_cards"] = int(conn.execute("SELECT COUNT(*) FROM card_index").fetchone()[0])
        stats["indexed_epics"] = int(conn.execute("SELECT COUNT(*) FROM epic_index").fetchone()[0])
        return stats

    stats, mode, reason = _with_card_index(root, _op)
    stats["mode"] = mode
    stats["fallback_reason"] = reason
    return stats


def normalize_card_status_filter(status: Any) -> list[str] | None:
    """Expand ``open`` and comma-separated lists into exact statuses; raise ``ValueError`` on unknown values."""
    if status is None:
        return None
    raw_parts = [str(s) for s in status] if isinstance(status, (list, tuple, set)) else [str(status)]
    out: list[str] = []
    for chunk in raw_parts:
        for part in re.split(r"[,\s]+", chunk.strip().lower()):
            if not part:
                continue
            if part in CARD_STATUS_ALIASES:
                expanded: tuple[str, ...] = CARD_STATUS_ALIASES[part]
            elif part in CARD_STATUS_VALUES:
                expanded = (part,)
            else:
                allowed = ", ".join((*CARD_STATUS_ALIASES, *CARD_STATUS_VALUES))
                raise ValueError(f"unknown card status {part!r}; use one of: {allowed}")
            for s in expanded:
                if s not in out:
                    out.append(s)
    return out or None


def _like_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


_CARD_EFF_EPOCH_SQL = "COALESCE(NULLIF(c.updated_epoch, 0.0), CAST(c.mtime AS REAL) / 1e9)"
_CARD_PROVENANCE_MULT_SQL = (
    "CASE c.provenance_tier "
    "WHEN 'verified_by_receipt' THEN 1.25 "
    "WHEN 'human_reviewed' THEN 1.15 "
    "WHEN 'draft_note' THEN 0.75 "
    "ELSE 1.0 END"
)


def _card_filter_sql(
    *,
    epic: str | None,
    stream: str | None,
    statuses: list[str] | None,
    kind: str | None,
    severity: str | None,
    tag: str | None,
    owner: str | None,
    fast_filed: bool,
    exclude_private: bool,
    min_updated_epoch: float | None = None,
) -> tuple[list[str], list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if epic:
        ep = epic.strip().replace("\\", "/").rstrip("/")
        base = ep.rsplit("/", 1)[-1]
        esc = _like_escape(base)
        clauses.append(
            "(lower(c.epic_id) = lower(?) OR c.epic_dir = ? OR lower(c.epic_dir) LIKE lower(?) ESCAPE '\\' "
            "OR lower(c.epic_id) LIKE lower(?) ESCAPE '\\')"
        )
        params.extend([base, ep, "%/" + esc, esc + "\\_%"])
    if stream:
        st_clean = stream.strip().lower()
        st_under = st_clean.replace("-", "_")
        st_dash = st_clean.replace("_", "-")
        st_terms = list(dict.fromkeys([st_clean, st_under, st_dash]))
        or_parts = [
            "lower(c.stream) = ?",
            "lower(c.epic_id) = ?",
        ]
        params.extend([st_clean, st_clean])
        for term in st_terms:
            or_parts.append("c.stream_aliases_json LIKE ? ESCAPE '\\'")
            params.append("%" + _like_escape(json.dumps(term, ensure_ascii=False)) + "%")
        clauses.append("(" + " OR ".join(or_parts) + ")")
    if statuses:
        clauses.append(f"c.status IN ({', '.join('?' for _ in statuses)})")
        params.extend(statuses)
    if kind:
        clauses.append("c.kind = lower(?)")
        params.append(kind.strip())
    if severity:
        clauses.append("c.severity = ?")
        params.append(severity)
    if tag:
        clean = tag.strip().lstrip("#")
        clauses.append("c.tags_json LIKE ? ESCAPE '\\'")
        params.append("%" + _like_escape(json.dumps(clean, ensure_ascii=False)) + "%")
    if owner:
        clauses.append("(lower(c.owner) = lower(?) OR lower(c.agent) = lower(?))")
        params.extend([owner.strip(), owner.strip()])
    if fast_filed:
        clauses.append("c.fast_filed = 1")
    if exclude_private:
        clauses.append("c.is_private = 0")
    if min_updated_epoch is not None:
        clauses.append(f"{_CARD_EFF_EPOCH_SQL} >= ?")
        params.append(float(min_updated_epoch))
    return clauses, params


def _card_fts_match_expr(query: str) -> str:
    """AND-of-prefix-terms FTS5 expression; hostile syntax is quoted away (never raises)."""
    raw = str(query or "").strip()
    terms: list[str] = []
    seen: set[str] = set()
    for part in re.split(r"\s+", raw):
        cleaned = part.strip("\"'()[]{}*^+:")
        if not cleaned or not re.search(r"\w", cleaned, re.UNICODE):
            continue
        key = cleaned.lower()
        if key in seen:
            continue
        seen.add(key)
        terms.append('"' + cleaned.replace('"', '""') + '"*')
        if len(terms) >= MAX_QUERY_TOKENS:
            break
    return " AND ".join(terms)


def _card_row_to_match(row: sqlite3.Row) -> dict[str, Any]:
    def _jl(raw: Any) -> list[str]:
        try:
            val = json.loads(str(raw or "[]"))
        except ValueError:
            return []
        return [str(x) for x in val] if isinstance(val, list) else []

    prov_tier = str(row["provenance_tier"] or "unverified_claim")
    upd_ep = float(row["updated_epoch"] or 0.0)
    eff_ep = upd_ep if upd_ep > 0.0 else float(row["mtime"]) / 1e9
    return {
        "uid": str(row["uid"]),
        "epic_id": str(row["epic_id"]),
        "card_id": str(row["card_id"]),
        "path": str(row["path"]),
        "title": str(row["title"]),
        "status": str(row["status"]),
        "stage": str(row["stage"]),
        "kind": str(row["kind"]),
        "severity": str(row["severity"]),
        "stream": str(row["stream"]),
        "owner": str(row["owner"]),
        "agent": str(row["agent"]),
        "author": str(row["author"]),
        "visibility": str(row["visibility"]),
        "private": bool(row["is_private"]),
        "fast_filed": bool(row["fast_filed"]),
        "source_repo": str(row["source_repo"]),
        "tags": _jl(row["tags_json"]),
        "owns_paths": _jl(row["owns_paths_json"]),
        "reads_paths": _jl(row["reads_paths_json"]),
        "depends_on": _jl(row["depends_on_json"]),
        "priority": str(row["priority"]),
        "updated": str(row["updated"]),
        "updated_epoch": upd_ep,
        "effective_epoch": eff_ep,
        "provenance_tier": prov_tier,
        "provenance_tag": prov_tier,
        "has_receipt": bool(row["has_receipt"]),
        "receipt_sha_valid": bool(row["receipt_sha_valid"]),
        "claimed_by": str(row["claimed_by"]),
        "held": bool(row["held"]),
        "awaiting": str(row["awaiting"]),
        "acceptance_present": bool(row["acceptance_present"]),
    }


_CARD_SEVERITY_ORDER_SQL = "CASE c.severity WHEN 'P0' THEN 0 WHEN 'P1' THEN 1 WHEN 'P2' THEN 2 WHEN 'P3' THEN 3 ELSE 4 END"


def search_cards_index(
    repo_root: Path | str,
    *,
    query: str | None = None,
    epic: str | None = None,
    stream: str | None = None,
    status: Any = None,
    kind: str | None = None,
    severity: str | None = None,
    tag: str | None = None,
    owner: str | None = None,
    fast_filed: bool = False,
    exclude_private: bool = False,
    since: str | None = None,
    touched_today: bool = False,
    limit: int = CARD_INDEX_DEFAULT_LIMIT,
    refresh: bool = True,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Structured + full-text card search over the incrementally refreshed local card index.

    ``status`` accepts ``open`` (todo/in_progress/blocked), exact statuses, or comma-separated lists.
    ``since`` accepts ``<24h|7d|30m|YYYY-MM-DD|ISO8601>``; ``touched_today`` filters from midnight
    ``America/New_York``. With ``exclude_private=True`` no private card (PRIV-06) is ever matched,
    counted, or ranked.
    """
    started = time.perf_counter()
    root = _resolve_repo_root(repo_root)
    statuses = normalize_card_status_filter(status)
    sev = None
    if severity:
        sev = str(severity).strip().upper()
        if sev not in CARD_SEVERITY_VALUES:
            raise ValueError(f"unknown severity {severity!r}; use one of: {', '.join(CARD_SEVERITY_VALUES)}")
    eff_limit = max(1, int(limit))
    match_expr = _card_fts_match_expr(query) if query and str(query).strip() else ""
    if query and str(query).strip() and not match_expr:
        raise ValueError(f"query {query!r} contains no searchable terms")

    since_clean = str(since).strip() if since is not None and str(since).strip() else None
    since_cutoff = parse_since_cutoff_epoch(since_clean) if since_clean is not None else None
    today_cutoff = midnight_et_epoch() if touched_today else None
    if since_cutoff is not None and today_cutoff is not None:
        min_updated_epoch: float | None = max(since_cutoff, today_cutoff)
    elif since_cutoff is not None:
        min_updated_epoch = since_cutoff
    elif today_cutoff is not None:
        min_updated_epoch = today_cutoff
    else:
        min_updated_epoch = None

    clauses, params = _card_filter_sql(
        epic=epic,
        stream=stream,
        statuses=statuses,
        kind=kind,
        severity=sev,
        tag=tag,
        owner=owner,
        fast_filed=bool(fast_filed),
        exclude_private=bool(exclude_private),
        min_updated_epoch=min_updated_epoch,
    )
    where_sql = (" AND " + " AND ".join(clauses)) if clauses else ""
    sev_rank_map = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}

    def _op(conn: sqlite3.Connection, mode: str) -> dict[str, Any]:
        stats = _refresh_card_index(conn, root, mode=mode, force=force_refresh) if refresh else {}
        rows: list[tuple[float, sqlite3.Row]] = []
        if match_expr:
            tables = ["card_fts_public"] if exclude_private else ["card_fts_public", "card_fts_private"]
            fetch_cap = max(eff_limit * 4, 100)
            for tbl in tables:
                sql = (
                    f"SELECT c.*, bm25({tbl}) AS raw_bm25, "
                    f"{_CARD_EFF_EPOCH_SQL} AS eff_ts "
                    f"FROM {tbl} "
                    f"JOIN card_index c ON c.rid = {tbl}.rowid "
                    f"WHERE {tbl} MATCH ?{where_sql} "
                    f"ORDER BY (bm25({tbl}) * {_CARD_PROVENANCE_MULT_SQL}) ASC, "
                    f"{_CARD_SEVERITY_ORDER_SQL}, c.epic_dir, c.ord LIMIT ?"
                )
                for r in conn.execute(sql, [match_expr, *params, fetch_cap]).fetchall():
                    raw_bm25 = float(r["raw_bm25"])
                    prov_mult = provenance_tier_multiplier(r["provenance_tier"])
                    weighted = max(1e-4, -raw_bm25) * prov_mult
                    rows.append((weighted, r))
            rows.sort(
                key=lambda item: (
                    -item[0],
                    -float(item[1]["eff_ts"]),
                    sev_rank_map.get(str(item[1]["severity"]), 4),
                    str(item[1]["epic_dir"]),
                    int(item[1]["ord"]),
                    str(item[1]["card_id"]),
                )
            )
        else:
            order_sql = (
                f"{_CARD_EFF_EPOCH_SQL} DESC, {_CARD_SEVERITY_ORDER_SQL}, c.epic_dir, c.ord, c.card_id"
                if min_updated_epoch is not None
                else f"{_CARD_SEVERITY_ORDER_SQL}, c.epic_dir, c.ord, c.card_id"
            )
            sql = (
                f"SELECT c.* FROM card_index c WHERE 1=1{where_sql} "
                f"ORDER BY {order_sql} LIMIT ?"
            )
            rows = [(0.0, r) for r in conn.execute(sql, [*params, eff_limit + 1]).fetchall()]
        truncated = len(rows) > eff_limit
        matches = []
        for score, r in rows[:eff_limit]:
            item = _card_row_to_match(r)
            if match_expr:
                item["score"] = round(score, 6)
            matches.append(item)
        count_sql = "SELECT COUNT(*) FROM card_index" + (" WHERE is_private = 0" if exclude_private else "")
        skipped_sql = "SELECT COUNT(*) FROM card_index_skipped" + (" WHERE is_private = 0" if exclude_private else "")
        skipped = int(conn.execute(skipped_sql).fetchone()[0])
        safe_stats = (
            {"privacy_config_changed": bool(stats.get("privacy_config_changed"))}
            if (exclude_private and stats)
            else stats
        )
        return {
            "matches": matches,
            "truncated": truncated,
            "indexed_cards": int(conn.execute(count_sql).fetchone()[0]),
            "skipped_invalid": skipped,
            "refresh": safe_stats,
        }

    out, mode, reason = _with_card_index(root, _op)
    out.update(
        {
            "repo": str(root),
            "query": str(query or ""),
            "filters": {
                "epic": epic,
                "stream": stream,
                "status": statuses,
                "kind": kind,
                "severity": sev,
                "tag": tag,
                "owner": owner,
                "fast_filed": bool(fast_filed),
                "exclude_private": bool(exclude_private),
                "since": since_clean,
                "touched_today": bool(touched_today),
            },
            "limit": eff_limit,
            "index_mode": mode,
            "fallback_reason": reason,
            "elapsed_ms": round((time.perf_counter() - started) * 1000.0, 2),
        }
    )
    return out


def get_today_activity(
    repo_root: Path | str,
    *,
    since: str | None = None,
    epic: str | None = None,
    stream: str | None = None,
    exclude_private: bool = False,
    limit: int = 50,
    refresh: bool = True,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Return fast grouped daily activity (``claimed_active``, ``completed_today``, ``updated_or_filed_today``).

    Defaults to midnight ``America/New_York`` ET when ``since`` is omitted, and enforces
    strict ``PRIV-06`` filtering when ``exclude_private=True``.
    """
    started = time.perf_counter()
    root = _resolve_repo_root(repo_root)
    eff_limit = max(1, int(limit))
    since_clean = str(since).strip() if since is not None and str(since).strip() else None
    cutoff_epoch = parse_since_cutoff_epoch(since_clean) if since_clean is not None else midnight_et_epoch()

    clauses, params = _card_filter_sql(
        epic=epic,
        stream=stream,
        statuses=None,
        kind=None,
        severity=None,
        tag=None,
        owner=None,
        fast_filed=False,
        exclude_private=bool(exclude_private),
        min_updated_epoch=cutoff_epoch,
    )
    where_sql = (" AND " + " AND ".join(clauses)) if clauses else ""

    def _op(conn: sqlite3.Connection, mode: str) -> dict[str, Any]:
        stats = _refresh_card_index(conn, root, mode=mode, force=force_refresh) if refresh else {}
        sql = (
            f"SELECT c.* FROM card_index c WHERE 1=1{where_sql} "
            f"ORDER BY {_CARD_EFF_EPOCH_SQL} DESC, {_CARD_SEVERITY_ORDER_SQL}, c.epic_dir, c.ord, c.card_id LIMIT ?"
        )
        fetched = conn.execute(sql, [*params, eff_limit + 1]).fetchall()
        truncated = len(fetched) > eff_limit
        items = [_card_row_to_match(r) for r in fetched[:eff_limit]]
        claimed_active: list[dict[str, Any]] = []
        completed_today: list[dict[str, Any]] = []
        updated_or_filed_today: list[dict[str, Any]] = []
        for item in items:
            st = str(item.get("status") or "").strip().lower()
            if st in ("done", "complete", "shipped"):
                completed_today.append(item)
            elif st in ("in_progress", "todo", "blocked") and (
                bool(item.get("claimed_by")) or st == "in_progress"
            ):
                claimed_active.append(item)
            else:
                updated_or_filed_today.append(item)
        count_sql = "SELECT COUNT(*) FROM card_index" + (" WHERE is_private = 0" if exclude_private else "")
        safe_stats = (
            {"privacy_config_changed": bool(stats.get("privacy_config_changed"))}
            if (exclude_private and stats)
            else stats
        )
        return {
            "items": items,
            "claimed_active": claimed_active,
            "completed_today": completed_today,
            "updated_or_filed_today": updated_or_filed_today,
            "groups": {
                "claimed_active": claimed_active,
                "completed_today": completed_today,
                "updated_or_filed_today": updated_or_filed_today,
            },
            "counts": {
                "claimed_active": len(claimed_active),
                "completed_today": len(completed_today),
                "updated_or_filed_today": len(updated_or_filed_today),
                "total": len(items),
            },
            "total_count": len(items),
            "truncated": truncated,
            "indexed_cards": int(conn.execute(count_sql).fetchone()[0]),
            "refresh": safe_stats,
        }

    out, mode, reason = _with_card_index(root, _op)
    out.update(
        {
            "ok": True,
            "repo": str(root),
            "since": since_clean,
            "cutoff_epoch": cutoff_epoch,
            "timezone": "America/New_York",
            "filters": {
                "since": since_clean,
                "epic": epic,
                "stream": stream,
                "exclude_private": bool(exclude_private),
            },
            "limit": eff_limit,
            "index_mode": mode,
            "fallback_reason": reason,
            "elapsed_ms": round((time.perf_counter() - started) * 1000.0, 2),
        }
    )
    return out


def format_today_activity_text(result: dict[str, Any]) -> str:
    """Scannable CLI formatter for ``cns today`` / ``get_today_activity()``."""
    counts = result.get("counts") or {}
    since_lbl = f"since={result['since']}" if result.get("since") else "since=midnight ET"
    head = (
        f"cns today ({since_lbl}): {int(counts.get('total', 0))} card(s) "
        f"[claimed_active={int(counts.get('claimed_active', 0))}, "
        f"completed={int(counts.get('completed_today', 0))}, "
        f"updated_or_filed={int(counts.get('updated_or_filed_today', 0))}] "
        f"· {result.get('elapsed_ms', 0)} ms · index: {result.get('index_mode', 'disk')}"
    )
    lines = [head]
    sections = (
        ("Claimed / Active", result.get("claimed_active") or []),
        ("Completed Today", result.get("completed_today") or []),
        ("Updated / Filed Today", result.get("updated_or_filed_today") or []),
    )
    for label, rows in sections:
        lines.append("")
        lines.append(f"## {label}")
        if not rows:
            lines.append("- (none)")
            continue
        for m in rows:
            uid = _clip_cell(m.get("uid"), 34)
            st = _clip_cell(m.get("status"), 12)
            who = _clip_cell(m.get("claimed_by") or m.get("author") or m.get("agent") or m.get("owner") or "-", 14)
            tier = _clip_cell(m.get("provenance_tier") or "unverified_claim", 20)
            title = _clip_cell(m.get("title"), 60)
            lines.append(f"- {uid} ({st}, {who}, {tier}): {title}")
    lines.extend(_index_footer(result))
    return "\n".join(lines)


def list_epics_index(
    repo_root: Path | str,
    *,
    status: str | None = None,
    exclude_private: bool = False,
    include_complete: bool = False,
    refresh: bool = True,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Compact repo map: every indexed epic with status, open/total counts, and title.

    Complete/superseded epics are hidden unless ``include_complete=True``; ``status`` filters by exact epic
    status (comma-separated list allowed) and implies ``include_complete`` for the statuses it names.
    """
    started = time.perf_counter()
    root = _resolve_repo_root(repo_root)
    wanted = [s for s in re.split(r"[,\s]+", str(status or "").strip().lower()) if s]

    def _op(conn: sqlite3.Connection, mode: str) -> dict[str, Any]:
        stats = _refresh_card_index(conn, root, mode=mode, force=force_refresh) if refresh else {}
        clauses: list[str] = []
        params: list[Any] = []
        if exclude_private:
            clauses.append("is_private = 0")
        if wanted:
            clauses.append(f"lower(status) IN ({', '.join('?' for _ in wanted)})")
            params.extend(wanted)
        elif not include_complete:
            closed = sorted(EPIC_CLOSED_STATUSES)
            clauses.append(f"lower(status) NOT IN ({', '.join('?' for _ in closed)})")
            params.extend(closed)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        pub_counts: dict[str, dict[str, int]] = {}
        if exclude_private:
            for cr in conn.execute(
                "SELECT epic_dir, status, COUNT(*) AS cnt FROM card_index WHERE is_private = 0 GROUP BY epic_dir, status"
            ).fetchall():
                ed = str(cr["epic_dir"])
                st_key = str(cr["status"]).lower()
                cnt = int(cr["cnt"])
                bucket = pub_counts.setdefault(ed, {"todo": 0, "in_progress": 0, "blocked": 0, "done": 0, "total": 0})
                bucket["total"] += cnt
                if st_key in bucket:
                    bucket[st_key] += cnt
        epics = []
        for r in conn.execute(f"SELECT * FROM epic_index{where} ORDER BY epic_dir", params).fetchall():
            ed = str(r["epic_dir"])
            if exclude_private:
                b = pub_counts.get(ed, {"todo": 0, "in_progress": 0, "blocked": 0, "done": 0, "total": 0})
                todo_n = b["todo"]
                ip_n = b["in_progress"]
                blk_n = b["blocked"]
                done_n = b["done"]
                tot_n = b["total"]
            else:
                todo_n = int(r["todo_count"])
                ip_n = int(r["in_progress_count"])
                blk_n = int(r["blocked_count"])
                done_n = int(r["done_count"])
                tot_n = int(r["total_count"])
            open_n = todo_n + ip_n + blk_n
            epics.append(
                {
                    "epic_id": str(r["epic_id"]),
                    "epic_dir": ed,
                    "title": str(r["title"]),
                    "status": str(r["status"]),
                    "private": bool(r["is_private"]),
                    "stream_kind": str(r["stream_kind"]),
                    "stream_id": str(r["stream_id"]),
                    "open": open_n,
                    "todo": todo_n,
                    "in_progress": ip_n,
                    "blocked": blk_n,
                    "done": done_n,
                    "total": tot_n,
                }
            )
        count_sql = "SELECT COUNT(*) FROM card_index" + (" WHERE is_private = 0" if exclude_private else "")
        epic_count_sql = "SELECT COUNT(*) FROM epic_index" + (" WHERE is_private = 0" if exclude_private else "")
        safe_stats = (
            {"privacy_config_changed": bool(stats.get("privacy_config_changed"))}
            if (exclude_private and stats)
            else stats
        )
        return {
            "epics": epics,
            "indexed_cards": int(conn.execute(count_sql).fetchone()[0]),
            "indexed_epics": int(conn.execute(epic_count_sql).fetchone()[0]),
            "refresh": safe_stats,
        }

    out, mode, reason = _with_card_index(root, _op)
    out.update(
        {
            "repo": str(root),
            "filters": {
                "status": wanted or None,
                "exclude_private": bool(exclude_private),
                "include_complete": bool(include_complete),
            },
            "index_mode": mode,
            "fallback_reason": reason,
            "elapsed_ms": round((time.perf_counter() - started) * 1000.0, 2),
        }
    )
    return out


def _clip_cell(text: Any, width: int) -> str:
    clean = " ".join(cns_security.sanitize_untrusted_text(str(text or "")).split())
    return clean if len(clean) <= width else clean[: max(1, width - 3)].rstrip() + "..."


def _index_footer(result: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    if result.get("fallback_reason"):
        lines.append(
            f"note: .cns-local not writable; used in-memory index ({_clip_cell(result['fallback_reason'], 120)})"
        )
    if result.get("skipped_invalid"):
        lines.append(f"note: {result['skipped_invalid']} card file(s) with invalid front matter were not indexed")
    return lines


def format_card_search_text(result: dict[str, Any]) -> str:
    """Scannable one-line-per-card table for ``epic.py find``."""
    matches = result.get("matches") or []
    head = (
        f"cns find: {len(matches)} match(es){' (truncated)' if result.get('truncated') else ''} "
        f"of {result.get('indexed_cards', 0)} indexed cards · {result.get('elapsed_ms', 0)} ms · "
        f"index: {result.get('index_mode', 'disk')}"
    )
    if not matches:
        return "\n".join([head, *_index_footer(result)])
    header = ("UID", "STATUS", "SEV", "KIND", "OWNER", "TITLE", "PATH")
    rows = []
    for m in matches:
        flags = (" [fast-filed]" if m.get("fast_filed") else "") + (" [private]" if m.get("private") else "")
        rows.append(
            (
                _clip_cell(m["uid"], 34),
                _clip_cell(m["status"], 11),
                _clip_cell(m["severity"] or "-", 3),
                _clip_cell(m["kind"] or "-", 7),
                _clip_cell(m["agent"] or m["owner"] or "-", 14),
                _clip_cell(m["title"], 56) + flags,
                _clip_cell(m["path"], 120),
            )
        )
    widths = [max(len(header[i]), *(len(r[i]) for r in rows)) for i in range(len(header) - 1)]

    def _fmt(cells: tuple[str, ...]) -> str:
        return "  ".join(cells[i].ljust(widths[i]) for i in range(len(widths))) + "  " + cells[-1]

    return "\n".join([head, _fmt(header), *(_fmt(r) for r in rows), *_index_footer(result)])


def format_epic_index_text(result: dict[str, Any]) -> str:
    """Scannable repo map for ``epic.py find --epics``."""
    epics = result.get("epics") or []
    head = (
        f"cns find --epics: {len(epics)} epic(s) · {result.get('indexed_cards', 0)} indexed cards · "
        f"{result.get('elapsed_ms', 0)} ms · index: {result.get('index_mode', 'disk')}"
    )
    if not epics:
        return "\n".join([head, *_index_footer(result)])
    header = ("EPIC", "STATUS", "OPEN/TOTAL", "DIR", "TITLE")
    rows = []
    for e in epics:
        flag = " [private]" if e.get("private") else ""
        rows.append(
            (
                _clip_cell(e["epic_id"], 24),
                _clip_cell(e["status"], 12),
                f"{e['open']}/{e['total']}",
                _clip_cell(e["epic_dir"], 60),
                _clip_cell(e["title"], 70) + flag,
            )
        )
    widths = [max(len(header[i]), *(len(r[i]) for r in rows)) for i in range(len(header) - 1)]

    def _fmt(cells: tuple[str, ...]) -> str:
        return "  ".join(cells[i].ljust(widths[i]) for i in range(len(widths))) + "  " + cells[-1]

    return "\n".join([head, _fmt(header), *(_fmt(r) for r in rows), *_index_footer(result)])


__all__ = [
    "CARD_INDEX_SCHEMA_VERSION",
    "CARD_SEVERITY_VALUES",
    "CARD_STATUS_ALIASES",
    "CARD_STATUS_VALUES",
    "EPIC_CLOSED_STATUSES",
    "PROVENANCE_TIERS",
    "PROVENANCE_TIER_MULTIPLIERS",
    "PROVENANCE_TIER_SCHEMA_MARKER",
    "derive_provenance_tier",
    "format_card_search_text",
    "format_epic_index_text",
    "format_today_activity_text",
    "get_today_activity",
    "list_epics_index",
    "midnight_et_epoch",
    "normalize_card_status_filter",
    "parse_since_cutoff_epoch",
    "provenance_tier_multiplier",
    "refresh_card_index",
    "search_cards_index",
    "BRIEF_FOOTER_HEADER",
    "BRIEF_FOOTER_MAX_ANCHORS",
    "BRIEF_FOOTER_MAX_BRIDGES",
    "BRIEF_FOOTER_MAX_CHARS",
    "BRIEF_FOOTER_MAX_LINES",
    "CARD_RELATION_FIELDS",
    "CHUNK_TARGET_CHARS",
    "DEFAULT_ANCHOR_TOP_K",
    "DEFAULT_BRIDGE_MAX_FANOUT",
    "DEFAULT_BRIDGE_MAX_HOPS",
    "DEFAULT_BRIDGE_MAX_RESULTS",
    "DEFAULT_DECAY_FLOOR",
    "DEFAULT_GRAPH_WEIGHT",
    "DEFAULT_HALF_LIFE_DAYS",
    "DEFAULT_HEBBIAN_FOLLOWUP_TTL_SECONDS",
    "DEFAULT_HEBBIAN_GAIN",
    "DEFAULT_HEBBIAN_HALF_LIFE_DAYS",
    "DEFAULT_HEBBIAN_MAX_BOOST",
    "DEFAULT_PPR_ALPHA",
    "DEFAULT_PPR_MAX_ITERS",
    "DEFAULT_RRF_K",
    "HEBBIAN_REINFORCEMENT_DECISIONS",
    "HEBBIAN_SIGNAL_DECISIONS",
    "HEBBIAN_SIGNAL_KINDS",
    "MAX_DOC_CHUNKS",
    "MAX_EMBED_RESPONSE_BYTES",
    "MAX_EMBED_TIMEOUT_SECONDS",
    "MAX_HEBBIAN_EXPOSURE_ROWS",
    "MAX_PATH_BUCKET_DEGREE",
    "RECALL_EMBEDDING_SSRF_DECISIONS",
    "RECALL_SCHEMA_VERSION",
    "RECALL_VISIBILITY_DECISIONS",
    "RELATION_WEIGHTS",
    "RecallError",
    "RecallSecurityError",
    "SCHEMA_VERSION",
    "build_or_refresh_recall_index",
    "compute_hebbian_edge_boost",
    "confirm_hebbian_followup",
    "evaluate_hebbian_reinforcement_gate",
    "evaluate_hebbian_signal_gate",
    "evaluate_recall_embedding_endpoint_gate",
    "evaluate_recall_visibility_gate",
    "format_brief_recall_footer",
    "format_chunk_contextual_header",
    "format_recall_text",
    "query_recall",
    "recall_config_path",
    "recall_index_lock",
    "recall_index_path",
    "recall_local_dir",
    "recall_lock_path",
]
