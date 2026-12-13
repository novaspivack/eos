"""Optional pure-stdlib Remote Git CAS Lease engine for multi-machine EOS coordination.

Pure Python 3.9+ stdlib (+ optional ``cns_config`` / PyYAML for reading
``cns_repo_config.yaml``). Zero ``urllib``, ``http``, ``socket``, or third-party
network imports; zero ``shell=True``; zero working-tree mutations; and 100%
local-first disabled by default (``leases.remote_enabled: false``).

Protocol & security invariants:
1. Lease refs live exclusively under ``refs/eos/leases/<epic_id>/<card_id>``
   and are fail-closed validated against traversal, leading ``-``, NUL/control
   bytes, whitespace, ``..``, ``@{``, ``.lock``, and Git ref meta-characters.
2. Lease JSON payloads are stored as Git blob/tree/commit objects built via
   ``hash-object -w``, ``mktree``, and ``commit-tree`` and atomically published
   via ``git push <remote> <commit_oid>:<ref> --force-with-lease=<ref>:<expected_oid>``
   (with empty ``<expected_oid>`` asserting ref absence on initial claim).
3. Fencing tokens are strictly monotonic positive integers (``1`` on fresh
   claim, ``prev + 1`` on expiry/release takeover or maintainer revocation).
4. Renewal and release require an active, unexpired lease matching both
   ``holder`` and ``fencing_token``.
5. Revocation is strictly human/maintainer-only (``actor_kind == "human"``)
   with a mandatory non-empty ``reason``, bumping ``fencing_token`` and marking
   ``status = "revoked"`` so stale holders cannot renew or pass fencing checks.
6. Includes the pure 256-state finite gate ``evaluate_remote_cas_lease_gate``
   for Lean 4 ``decide`` export (``RemoteCasLeaseGateMatrix.lean``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import subprocess
import time
from typing import Any, Mapping
import uuid

try:
    import cns_config  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from . import cns_config  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover
        cns_config = None  # type: ignore[assignment]


SCHEMA_VERSION = 1

LEASE_REF_PREFIX = "refs/eos/leases"
LEASE_BLOB_FILENAME = "lease.json"

DEFAULT_LEASE_TTL_SECONDS = 1800
MIN_LEASE_TTL_SECONDS = 60
MAX_LEASE_TTL_SECONDS = 86400
GIT_TIMEOUT_SECONDS = 30.0

LEASE_STATUSES: tuple[str, ...] = ("active", "released", "revoked")

REMOTE_CAS_LEASE_OPS: tuple[str, ...] = ("acquire", "renew", "release", "revoke")

REMOTE_CAS_LEASE_DECISIONS: tuple[str, ...] = (
    "allow_acquire",
    "allow_renew",
    "allow_release",
    "allow_revoke",
    "deny_remote_disabled",
    "deny_cas_conflict",
    "deny_active_lease_held",
    "deny_invalid_or_expired_lease",
    "deny_holder_or_token_mismatch",
    "deny_revoke_requires_human",
    "deny_missing_revoke_reason",
)

_SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_SAFE_REMOTE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_HEX_OID_RE = re.compile(r"^[0-9a-f]{40,64}$")
_FORBIDDEN_REF_SUBSTRINGS: tuple[str, ...] = ("..", "//", "@{", "\\", "~", "^", ":", "?", "*", "[")


class RemoteLeaseError(RuntimeError):
    """Base error for EOS optional Remote Git CAS Lease operations."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "remote_lease_error",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.details: dict[str, Any] = dict(details or {})


class RemoteLeaseValidationError(RemoteLeaseError, ValueError):
    """Raised when lease ref, epic/card ID, TTL, token, or actor inputs are invalid."""


class RemoteLeasePermissionError(RemoteLeaseError, PermissionError):
    """Raised when a non-human actor attempts a human-only lease operation."""


class LeaseConflictError(RemoteLeaseError):
    """Raised on atomic CAS conflict, active lease contention, or stale token/holder."""


class RemoteLeaseStateError(RemoteLeaseError):
    """Raised when target lease is missing, expired, released, revoked, or corrupt."""


class RemoteLeaseOfflineError(RemoteLeaseError):
    """Raised when remote Git repository is unreachable/offline during lease operation."""


# ---------------------------------------------------------------------------
# 1. Pure 256-State Finite Deterministic Gate (Lean 4 `decide` Ready)
# ---------------------------------------------------------------------------


def evaluate_remote_cas_lease_gate(
    op: str,
    remote_enabled: bool,
    cas_oid_matches: bool,
    lease_active_and_unexpired: bool,
    caller_matches_holder_and_token: bool,
    is_human_maintainer: bool,
    has_valid_reason: bool,
) -> str:
    """Evaluate the 256-state finite Remote Git CAS Lease authorization gate.

    Domain: ``op`` in ``REMOTE_CAS_LEASE_OPS`` (4) x 6 booleans (``2^6 = 64``) =
    exact ``256`` states, exported to Lean 4 ``RemoteCasLeaseGateMatrix.lean``.

    Safety invariants enforced across all 256 states:
      1. ``remote_enabled == False`` ALWAYS returns ``deny_remote_disabled``.
      2. ``cas_oid_matches == False`` ALWAYS denies (``deny_cas_conflict`` when
         remote is enabled).
      3. ``acquire`` NEVER steals an active, unexpired lease
         (``lease_active_and_unexpired == True`` -> ``deny_active_lease_held``).
      4. ``renew`` and ``release`` NEVER succeed when the lease is inactive/expired
         or when ``caller_matches_holder_and_token`` is False.
      5. ``revoke`` NEVER succeeds when ``is_human_maintainer`` is False
         (``deny_revoke_requires_human``) or ``has_valid_reason`` is False
         (``deny_missing_revoke_reason``).
    """
    if op not in REMOTE_CAS_LEASE_OPS:
        raise ValueError(
            f"Invalid remote CAS lease op {op!r}; expected one of {', '.join(REMOTE_CAS_LEASE_OPS)}"
        )

    if not bool(remote_enabled):
        return "deny_remote_disabled"
    if not bool(cas_oid_matches):
        return "deny_cas_conflict"

    if op == "acquire":
        if bool(lease_active_and_unexpired):
            return "deny_active_lease_held"
        return "allow_acquire"

    if op in ("renew", "release"):
        if not bool(lease_active_and_unexpired):
            return "deny_invalid_or_expired_lease"
        if not bool(caller_matches_holder_and_token):
            return "deny_holder_or_token_mismatch"
        return "allow_renew" if op == "renew" else "allow_release"

    # op == "revoke"
    if not bool(is_human_maintainer):
        return "deny_revoke_requires_human"
    if not bool(has_valid_reason):
        return "deny_missing_revoke_reason"
    return "allow_revoke"


# ---------------------------------------------------------------------------
# 2. Validation, Config & Data Model Helpers
# ---------------------------------------------------------------------------


def _has_control_or_space(value: str) -> bool:
    for ch in value:
        code = ord(ch)
        if code < 0x20 or (0x7F <= code <= 0x9F) or ch.isspace():
            return True
    return False


def _has_control_chars_only(value: str) -> bool:
    for ch in value:
        code = ord(ch)
        if code < 0x20 or (0x7F <= code <= 0x9F):
            return True
    return False


def _validate_ref_segment(raw: Any, label: str) -> str:
    if not isinstance(raw, str):
        raise RemoteLeaseValidationError(f"{label} must be a non-empty string", code=f"invalid_{label}")
    clean = raw.strip()
    if not clean:
        raise RemoteLeaseValidationError(f"{label} must be non-empty", code=f"invalid_{label}")
    if clean != raw:
        raise RemoteLeaseValidationError(
            f"{label} {raw!r} must not contain leading or trailing whitespace",
            code=f"invalid_{label}",
        )
    if _has_control_or_space(clean) or "\x00" in clean:
        raise RemoteLeaseValidationError(
            f"{label} {raw!r} contains disallowed whitespace or control characters",
            code=f"invalid_{label}",
        )
    if clean.startswith("-") or clean.startswith(".") or clean.endswith(".") or clean.endswith(".lock"):
        raise RemoteLeaseValidationError(
            f"{label} {raw!r} violates Git ref segment safety rules",
            code=f"invalid_{label}",
        )
    for bad in _FORBIDDEN_REF_SUBSTRINGS:
        if bad in clean:
            raise RemoteLeaseValidationError(
                f"{label} {raw!r} contains forbidden sequence {bad!r}",
                code=f"invalid_{label}",
            )
    if "/" in clean or not _SAFE_SEGMENT_RE.fullmatch(clean):
        raise RemoteLeaseValidationError(
            f"{label} {raw!r} must match {_SAFE_SEGMENT_RE.pattern}",
            code=f"invalid_{label}",
        )
    return clean


def lease_ref_for(epic_id: str, card_id: str) -> str:
    """Return validated Git lease ref ``refs/eos/leases/<epic_id>/<card_id>``."""
    clean_epic = _validate_ref_segment(epic_id, "epic_id")
    clean_card = _validate_ref_segment(card_id, "card_id")
    ref = f"{LEASE_REF_PREFIX}/{clean_epic}/{clean_card}"
    return validate_lease_ref(ref)


def validate_lease_ref(ref: Any) -> str:
    """Strictly validate a full ``refs/eos/leases/<epic_id>/<card_id>`` ref string."""
    if not isinstance(ref, str) or not ref:
        raise RemoteLeaseValidationError("Lease ref must be a non-empty string", code="invalid_lease_ref")
    if ref != ref.strip() or _has_control_or_space(ref) or "\x00" in ref:
        raise RemoteLeaseValidationError(
            f"Lease ref {ref!r} contains disallowed whitespace or control characters",
            code="invalid_lease_ref",
        )
    for bad in _FORBIDDEN_REF_SUBSTRINGS:
        if bad in ref:
            raise RemoteLeaseValidationError(
                f"Lease ref {ref!r} contains forbidden sequence {bad!r}",
                code="invalid_lease_ref",
            )
    parts = ref.split("/")
    if len(parts) != 5 or "/".join(parts[:3]) != LEASE_REF_PREFIX:
        raise RemoteLeaseValidationError(
            f"Lease ref {ref!r} must match {LEASE_REF_PREFIX}/<epic_id>/<card_id>",
            code="invalid_lease_ref",
        )
    _validate_ref_segment(parts[3], "epic_id")
    _validate_ref_segment(parts[4], "card_id")
    return ref


def validate_remote_name(remote: Any) -> str:
    """Strictly validate a Git remote name (blocks option injection and URL/path tricks)."""
    if not isinstance(remote, str):
        raise RemoteLeaseValidationError("remote must be a non-empty string", code="invalid_remote")
    clean = remote.strip()
    if not clean or clean != remote:
        raise RemoteLeaseValidationError(f"Invalid Git remote name {remote!r}", code="invalid_remote")
    if _has_control_or_space(clean) or "\x00" in clean or ".." in clean or clean.startswith("-"):
        raise RemoteLeaseValidationError(f"Unsafe Git remote name {remote!r}", code="invalid_remote")
    if not _SAFE_REMOTE_NAME_RE.fullmatch(clean):
        raise RemoteLeaseValidationError(f"Invalid Git remote name {remote!r}", code="invalid_remote")
    return clean


def _validate_actor_string(value: Any, label: str = "holder") -> str:
    if not isinstance(value, str):
        raise RemoteLeaseValidationError(f"{label} must be a non-empty string", code=f"invalid_{label}")
    clean = value.strip()
    if not clean or len(clean) > 128 or _has_control_chars_only(clean) or "\x00" in clean:
        raise RemoteLeaseValidationError(f"Invalid {label} {value!r}", code=f"invalid_{label}")
    return clean


def _validate_reason(reason: Any) -> str:
    if not isinstance(reason, str):
        raise RemoteLeaseValidationError(
            "Non-empty revoke reason is required",
            code="deny_missing_revoke_reason",
        )
    clean = reason.strip()
    if not clean or len(clean) > 512 or _has_control_chars_only(clean) or "\x00" in clean:
        raise RemoteLeaseValidationError(
            "Non-empty revoke reason without control characters is required",
            code="deny_missing_revoke_reason",
        )
    return clean


def _validate_ttl_seconds(ttl_seconds: Any, *, default: int = DEFAULT_LEASE_TTL_SECONDS) -> int:
    if ttl_seconds is None:
        return default
    if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int):
        raise RemoteLeaseValidationError(
            f"ttl_seconds must be an integer between {MIN_LEASE_TTL_SECONDS} and {MAX_LEASE_TTL_SECONDS}",
            code="invalid_ttl_seconds",
        )
    if ttl_seconds < MIN_LEASE_TTL_SECONDS or ttl_seconds > MAX_LEASE_TTL_SECONDS:
        raise RemoteLeaseValidationError(
            f"ttl_seconds={ttl_seconds} out of bounds [{MIN_LEASE_TTL_SECONDS}, {MAX_LEASE_TTL_SECONDS}]",
            code="invalid_ttl_seconds",
        )
    return int(ttl_seconds)


def _validate_fencing_token(token: Any) -> int:
    if isinstance(token, bool) or not isinstance(token, int) or token < 1:
        raise RemoteLeaseValidationError(
            f"fencing_token must be a positive integer (got {token!r})",
            code="invalid_fencing_token",
        )
    return int(token)


def _validate_now_epoch(now_epoch: Any) -> float:
    if now_epoch is None:
        return time.time()
    if isinstance(now_epoch, bool) or not isinstance(now_epoch, (int, float)):
        raise RemoteLeaseValidationError(f"now_epoch must be a finite number (got {now_epoch!r})", code="invalid_now_epoch")
    val = float(now_epoch)
    if not math.isfinite(val) or val < 0.0:
        raise RemoteLeaseValidationError(f"now_epoch must be finite and >= 0 (got {now_epoch!r})", code="invalid_now_epoch")
    return val


def _utc_iso(epoch_ts: float) -> str:
    return datetime.fromtimestamp(float(epoch_ts), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_iso_epoch(raw: Any) -> float | None:
    if not isinstance(raw, str):
        return None
    clean = raw.strip()
    if not clean:
        return None
    if clean.endswith("Z"):
        clean = clean[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(clean)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def _resolve_repo_root(repo_root: Path | str) -> Path:
    try:
        cand = Path(repo_root).expanduser()
        if cand.is_symlink():
            raise RemoteLeaseValidationError(
                f"Refusing symlinked repo_root: {repo_root}",
                code="symlink_repo_root",
            )
        resolved = cand.resolve()
    except RemoteLeaseValidationError:
        raise
    except OSError as exc:
        raise RemoteLeaseValidationError(f"Invalid repo_root {repo_root!r}: {exc}", code="invalid_repo_root") from exc
    if not resolved.is_dir():
        raise RemoteLeaseValidationError(f"repo_root is not a directory: {resolved}", code="invalid_repo_root")
    return resolved


def _parse_minimal_leases_yaml(path: Path) -> dict[str, Any]:
    """Pure-stdlib fallback parser for the ``leases:`` and ``team:`` blocks in ``cns_repo_config.yaml``."""
    try:
        if path.is_symlink() or not path.is_file():
            return {}
        text = path.read_text(encoding="utf-8")
    except OSError:
        return {}
    lines = text.splitlines()
    leases_block: dict[str, Any] = {}
    team_block: dict[str, Any] = {}
    section = ""
    base_indent = 0
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent == 0 and stripped.startswith("leases:"):
            section = "leases"
            base_indent = 0
            continue
        if indent == 0 and stripped.startswith("team:"):
            section = "team"
            base_indent = 0
            continue
        if not section:
            continue
        if indent <= base_indent:
            section = ""
            continue
        if ":" not in stripped:
            continue
        k, v = stripped.split(":", 1)
        key = k.strip()
        val = v.split("#", 1)[0].strip().strip("\"'")
        low = val.lower()
        if low == "true":
            parsed_val: Any = True
        elif low == "false":
            parsed_val = False
        elif re.fullmatch(r"-?\d+", val):
            parsed_val = int(val)
        else:
            parsed_val = val
        if section == "leases":
            leases_block[key] = parsed_val
        elif section == "team":
            team_block[key] = parsed_val
    out: dict[str, Any] = {}
    if leases_block:
        out["leases"] = leases_block
    if team_block:
        out["team"] = team_block
    return out


def load_remote_lease_config(
    repo_root: Path | str | None = None,
    *,
    cfg: Mapping[str, Any] | None = None,
    master_policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Load optional ``leases:`` configuration (100% disabled/local-first by default in solo mode).

    In ``solo`` mode, ``remote_enabled`` and ``require_remote_lease`` default to ``False``.
    In ``team.mode == "multi_user"``, ``require_remote_lease`` defaults to ``True``
    (monotonically clamped by ``master_policy.yaml``).
    """
    raw_cfg: Mapping[str, Any] = {}
    if isinstance(cfg, Mapping):
        raw_cfg = cfg
    elif repo_root is not None:
        resolved = _resolve_repo_root(repo_root)
        loaded: dict[str, Any] = {}
        if cns_config is not None:
            loaded = cns_config.load_repo_config(repo_root=resolved)
        if not loaded:
            for cand in (
                resolved / "cns" / "cns_repo_config.yaml",
                resolved / "eos" / "cns_repo_config.yaml",
                resolved / "eos" / "eos_repo_config.yaml",
                resolved / "framework" / "cns_repo_config.yaml",
                resolved / "cns_repo_config.yaml",
            ):
                if cand.is_file() and not cand.is_symlink():
                    if cns_config is not None:
                        loaded = cns_config.load_repo_config(path=cand)
                    else:
                        loaded = _parse_minimal_leases_yaml(cand)
                    if loaded:
                        break
        raw_cfg = loaded

    if cns_config is not None:
        is_multi_user = cns_config.is_multi_user_mode(dict(raw_cfg) if isinstance(raw_cfg, Mapping) else None)
        mp_dict = cns_config._resolve_master_policy_for_clamp(
            dict(master_policy) if isinstance(master_policy, Mapping) else None
        )
    else:
        raw_team = raw_cfg.get("team") if isinstance(raw_cfg, Mapping) else None
        is_multi_user = isinstance(raw_team, Mapping) and str(raw_team.get("mode") or "").strip() == "multi_user"
        mp_dict = dict(master_policy) if isinstance(master_policy, Mapping) else {}

    raw_leases = raw_cfg.get("leases") if isinstance(raw_cfg, Mapping) else None
    leases_map = dict(raw_leases) if isinstance(raw_leases, Mapping) else {}
    mp_leases = dict(mp_dict.get("leases")) if isinstance(mp_dict.get("leases"), Mapping) else {}

    raw_req = leases_map.get("require_remote_lease")
    require_remote_lease = bool(raw_req) if isinstance(raw_req, bool) else bool(is_multi_user)
    if mp_leases.get("require_remote_lease") is True or mp_dict.get("require_remote_lease") is True:
        require_remote_lease = True

    raw_enabled = leases_map.get("remote_enabled")
    if isinstance(raw_enabled, bool):
        remote_enabled = bool(raw_enabled)
    else:
        remote_enabled = bool(require_remote_lease)
    if mp_leases.get("remote_enabled") is True or mp_leases.get("require_remote_lease") is True or mp_dict.get("require_remote_lease") is True:
        remote_enabled = True

    raw_fail_open = leases_map.get("fail_open_when_offline")
    fail_open_when_offline = bool(raw_fail_open) if isinstance(raw_fail_open, bool) else False
    fail_open_locked_false = False
    if mp_leases.get("fail_open_when_offline") is False or mp_dict.get("fail_open_when_offline") is False:
        fail_open_when_offline = False
        fail_open_locked_false = True
    if mp_leases.get("require_remote_lease") is True or mp_dict.get("require_remote_lease") is True:
        fail_open_when_offline = False

    raw_remote = leases_map.get("remote")
    remote = "origin"
    if isinstance(raw_remote, str) and raw_remote.strip():
        try:
            remote = validate_remote_name(raw_remote.strip())
        except RemoteLeaseValidationError:
            remote = "origin"

    raw_ttl = leases_map.get("ttl_seconds")
    default_ttl = DEFAULT_LEASE_TTL_SECONDS
    if isinstance(raw_ttl, int) and not isinstance(raw_ttl, bool):
        default_ttl = max(MIN_LEASE_TTL_SECONDS, min(MAX_LEASE_TTL_SECONDS, raw_ttl))
    mp_ttl = mp_leases.get("ttl_seconds")
    if isinstance(mp_ttl, int) and not isinstance(mp_ttl, bool):
        default_ttl = min(default_ttl, max(MIN_LEASE_TTL_SECONDS, min(MAX_LEASE_TTL_SECONDS, mp_ttl)))

    return {
        "remote_enabled": remote_enabled,
        "require_remote_lease": require_remote_lease,
        "remote": remote,
        "ttl_seconds": default_ttl,
        "fail_open_when_offline": fail_open_when_offline,
        "fail_open_locked_false": fail_open_locked_false,
    }


@dataclass(frozen=True)
class RemoteLeaseRecord:
    """Immutable JSON-serializable remote Git CAS lease payload."""

    schema_version: int
    epic_id: str
    card_id: str
    holder: str
    fencing_token: int
    lease_id: str
    acquired_at: str
    renewed_at: str
    expires_at: str
    status: str
    revoked_by: str | None = None
    revoke_reason: str | None = None
    acquired_at_epoch: float | None = None
    renewed_at_epoch: float | None = None
    expires_at_epoch: float | None = None
    ttl_seconds: int | None = None
    released_at: str | None = None
    revoked_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": int(self.schema_version),
            "epic_id": self.epic_id,
            "card_id": self.card_id,
            "holder": self.holder,
            "fencing_token": int(self.fencing_token),
            "lease_id": self.lease_id,
            "acquired_at": self.acquired_at,
            "renewed_at": self.renewed_at,
            "expires_at": self.expires_at,
            "status": self.status,
            "revoked_by": self.revoked_by,
            "revoke_reason": self.revoke_reason,
            "acquired_at_epoch": self.acquired_at_epoch,
            "renewed_at_epoch": self.renewed_at_epoch,
            "expires_at_epoch": self.expires_at_epoch,
            "ttl_seconds": self.ttl_seconds,
            "released_at": self.released_at,
            "revoked_at": self.revoked_at,
        }

    @classmethod
    def from_dict(cls, raw: Any) -> "RemoteLeaseRecord":
        if not isinstance(raw, Mapping):
            raise RemoteLeaseStateError("Remote lease payload must be a JSON object", code="corrupt_lease_payload")
        sv = raw.get("schema_version")
        if isinstance(sv, bool) or not isinstance(sv, int) or sv != SCHEMA_VERSION:
            raise RemoteLeaseStateError(
                f"Unsupported remote lease schema_version {sv!r}",
                code="corrupt_lease_payload",
            )
        epic_id = _validate_ref_segment(raw.get("epic_id"), "epic_id")
        card_id = _validate_ref_segment(raw.get("card_id"), "card_id")
        holder = _validate_actor_string(raw.get("holder"), "holder")
        fencing_token = _validate_fencing_token(raw.get("fencing_token"))
        lease_id = raw.get("lease_id")
        if not isinstance(lease_id, str) or not lease_id.strip():
            raise RemoteLeaseStateError("Missing lease_id in remote lease payload", code="corrupt_lease_payload")
        status = raw.get("status")
        if not isinstance(status, str) or status not in LEASE_STATUSES:
            raise RemoteLeaseStateError(f"Invalid lease status {status!r}", code="corrupt_lease_payload")
        acquired_at = raw.get("acquired_at")
        renewed_at = raw.get("renewed_at")
        expires_at = raw.get("expires_at")
        if not all(isinstance(x, str) and x.strip() for x in (acquired_at, renewed_at, expires_at)):
            raise RemoteLeaseStateError("Missing timestamps in remote lease payload", code="corrupt_lease_payload")

        def _opt_epoch(val: Any) -> float | None:
            if val is None:
                return None
            if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
                raise RemoteLeaseStateError(f"Corrupt epoch timestamp {val!r}", code="corrupt_lease_payload")
            return float(val)

        revoked_by = raw.get("revoked_by")
        if revoked_by is not None and not isinstance(revoked_by, str):
            raise RemoteLeaseStateError("Corrupt revoked_by in remote lease payload", code="corrupt_lease_payload")
        revoke_reason = raw.get("revoke_reason")
        if revoke_reason is not None and not isinstance(revoke_reason, str):
            raise RemoteLeaseStateError("Corrupt revoke_reason in remote lease payload", code="corrupt_lease_payload")
        ttl_raw = raw.get("ttl_seconds")
        if ttl_raw is not None and (isinstance(ttl_raw, bool) or not isinstance(ttl_raw, int)):
            raise RemoteLeaseStateError("Corrupt ttl_seconds in remote lease payload", code="corrupt_lease_payload")

        return cls(
            schema_version=sv,
            epic_id=epic_id,
            card_id=card_id,
            holder=holder,
            fencing_token=fencing_token,
            lease_id=lease_id.strip(),
            acquired_at=str(acquired_at).strip(),
            renewed_at=str(renewed_at).strip(),
            expires_at=str(expires_at).strip(),
            status=status,
            revoked_by=revoked_by,
            revoke_reason=revoke_reason,
            acquired_at_epoch=_opt_epoch(raw.get("acquired_at_epoch")),
            renewed_at_epoch=_opt_epoch(raw.get("renewed_at_epoch")),
            expires_at_epoch=_opt_epoch(raw.get("expires_at_epoch")),
            ttl_seconds=ttl_raw,
            released_at=str(raw["released_at"]).strip() if isinstance(raw.get("released_at"), str) else None,
            revoked_at=str(raw["revoked_at"]).strip() if isinstance(raw.get("revoked_at"), str) else None,
        )


def _is_lease_expired(lease: RemoteLeaseRecord, now: float) -> bool:
    """Fail-closed expiry check: returns True if expired or expiry timestamp is invalid."""
    exp_epoch = lease.expires_at_epoch
    if exp_epoch is None:
        exp_epoch = _parse_iso_epoch(lease.expires_at)
    if exp_epoch is None or not math.isfinite(exp_epoch):
        return True
    return float(now) >= float(exp_epoch)


# ---------------------------------------------------------------------------
# 3. Git CAS Plumbing Helpers (Zero Working-Tree Mutation)
# ---------------------------------------------------------------------------


def _git_env() -> dict[str, str]:
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env.setdefault("GIT_AUTHOR_NAME", "eos-lease")
    env.setdefault("GIT_AUTHOR_EMAIL", "eos-lease@local")
    env.setdefault("GIT_COMMITTER_NAME", "eos-lease")
    env.setdefault("GIT_COMMITTER_EMAIL", "eos-lease@local")
    return env


def _run_git(
    repo_root: Path,
    args: list[str],
    *,
    input_text: str | None = None,
    timeout: float = GIT_TIMEOUT_SECONDS,
) -> subprocess.CompletedProcess[str]:
    cmd = ["git", "-C", str(repo_root), *args]
    try:
        return subprocess.run(
            cmd,
            input=input_text,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env=_git_env(),
        )
    except subprocess.TimeoutExpired as exc:
        raise RemoteLeaseOfflineError(
            f"Git command timed out after {timeout}s ({' '.join(args[:2])})",
            code="git_timeout",
        ) from exc
    except OSError as exc:
        raise RemoteLeaseOfflineError(
            f"Failed to execute git ({' '.join(args[:2])}): {exc}",
            code="git_exec_failed",
        ) from exc


def _ls_remote_lease_oid(repo_root: Path, remote: str, ref: str) -> str:
    """Query remote OID for ``ref`` via ``git ls-remote``. Returns ``""`` if absent."""
    proc = _run_git(repo_root, ["ls-remote", remote, ref])
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise RemoteLeaseOfflineError(
            f"Unable to reach Git remote {remote!r} for {ref}: {detail}",
            code="remote_offline",
            details={"remote": remote, "ref": ref, "returncode": proc.returncode},
        )
    out = proc.stdout.strip()
    if not out:
        return ""
    for line in out.splitlines():
        parts = line.split("\t", 1)
        if len(parts) == 2 and parts[1].strip() == ref:
            oid = parts[0].strip().lower()
            if not _HEX_OID_RE.fullmatch(oid):
                raise RemoteLeaseStateError(
                    f"Invalid remote OID {oid!r} returned by git ls-remote",
                    code="corrupt_remote_oid",
                )
            return oid
    return ""


def _fetch_and_parse_lease(
    repo_root: Path,
    remote: str,
    ref: str,
    expected_oid: str,
    *,
    expected_epic_id: str | None = None,
    expected_card_id: str | None = None,
) -> RemoteLeaseRecord:
    """Fetch remote lease commit object into ``FETCH_HEAD`` (no worktree touch) and parse payload."""
    clean_ref = validate_lease_ref(ref)
    ref_parts = clean_ref.split("/")
    ref_epic, ref_card = ref_parts[3], ref_parts[4]
    clean_epic = _validate_ref_segment(expected_epic_id, "epic_id") if expected_epic_id is not None else ref_epic
    clean_card = _validate_ref_segment(expected_card_id, "card_id") if expected_card_id is not None else ref_card
    if clean_epic != ref_epic or clean_card != ref_card:
        raise RemoteLeaseStateError(
            f"Remote lease ref {clean_ref} does not match expected {clean_epic}/{clean_card}",
            code="lease_identity_mismatch",
            details={
                "ref": clean_ref,
                "expected_epic_id": clean_epic,
                "expected_card_id": clean_card,
                "ref_epic_id": ref_epic,
                "ref_card_id": ref_card,
            },
        )
    fetch_proc = _run_git(repo_root, ["fetch", "--no-tags", remote, clean_ref])
    if fetch_proc.returncode != 0:
        detail = (fetch_proc.stderr or fetch_proc.stdout or "").strip()
        raise RemoteLeaseOfflineError(
            f"Failed to fetch remote lease {clean_ref} from {remote!r}: {detail}",
            code="remote_offline",
            details={"remote": remote, "ref": clean_ref, "returncode": fetch_proc.returncode},
        )
    cat_proc = _run_git(repo_root, ["cat-file", "-p", f"{expected_oid}:{LEASE_BLOB_FILENAME}"])
    if cat_proc.returncode != 0:
        detail = (cat_proc.stderr or cat_proc.stdout or "").strip()
        raise RemoteLeaseStateError(
            f"Remote lease commit {expected_oid[:12]} missing {LEASE_BLOB_FILENAME}: {detail}",
            code="corrupt_lease_payload",
        )
    try:
        parsed = json.loads(cat_proc.stdout)
    except json.JSONDecodeError as exc:
        raise RemoteLeaseStateError(
            f"Corrupt JSON in remote lease {clean_ref} ({expected_oid[:12]}): {exc}",
            code="corrupt_lease_payload",
        ) from exc
    record = RemoteLeaseRecord.from_dict(parsed)
    if record.epic_id != clean_epic or record.card_id != clean_card:
        raise RemoteLeaseStateError(
            f"Remote lease payload identity mismatch on {clean_ref}: "
            f"expected {clean_epic}/{clean_card}, got {record.epic_id}/{record.card_id}",
            code="lease_identity_mismatch",
            details={
                "ref": clean_ref,
                "expected_epic_id": clean_epic,
                "expected_card_id": clean_card,
                "payload_epic_id": record.epic_id,
                "payload_card_id": record.card_id,
            },
        )
    return record


def _create_lease_commit(
    repo_root: Path,
    payload: RemoteLeaseRecord,
    *,
    parent_oid: str,
    commit_message: str,
) -> str:
    """Create Git blob + single-entry tree + commit object with zero working-tree mutation."""
    canonical_json = json.dumps(payload.to_dict(), indent=2, sort_keys=True) + "\n"
    blob_proc = _run_git(repo_root, ["hash-object", "-w", "--stdin"], input_text=canonical_json)
    if blob_proc.returncode != 0:
        raise RemoteLeaseStateError(
            f"git hash-object failed: {(blob_proc.stderr or '').strip()}",
            code="git_object_write_failed",
        )
    blob_oid = blob_proc.stdout.strip().lower()
    if not _HEX_OID_RE.fullmatch(blob_oid):
        raise RemoteLeaseStateError(f"Unexpected blob OID {blob_oid!r}", code="git_object_write_failed")

    tree_input = f"100644 blob {blob_oid}\t{LEASE_BLOB_FILENAME}\n"
    tree_proc = _run_git(repo_root, ["mktree"], input_text=tree_input)
    if tree_proc.returncode != 0:
        raise RemoteLeaseStateError(
            f"git mktree failed: {(tree_proc.stderr or '').strip()}",
            code="git_object_write_failed",
        )
    tree_oid = tree_proc.stdout.strip().lower()
    if not _HEX_OID_RE.fullmatch(tree_oid):
        raise RemoteLeaseStateError(f"Unexpected tree OID {tree_oid!r}", code="git_object_write_failed")

    commit_args = ["commit-tree", tree_oid]
    if parent_oid:
        commit_args.extend(["-p", parent_oid])
    commit_args.extend(["-m", commit_message])
    commit_proc = _run_git(repo_root, commit_args)
    if commit_proc.returncode != 0:
        raise RemoteLeaseStateError(
            f"git commit-tree failed: {(commit_proc.stderr or '').strip()}",
            code="git_object_write_failed",
        )
    commit_oid = commit_proc.stdout.strip().lower()
    if not _HEX_OID_RE.fullmatch(commit_oid):
        raise RemoteLeaseStateError(f"Unexpected commit OID {commit_oid!r}", code="git_object_write_failed")
    return commit_oid


def _push_lease_cas(
    repo_root: Path,
    *,
    remote: str,
    ref: str,
    commit_oid: str,
    expected_old_oid: str,
) -> None:
    """Atomically push ``commit_oid`` to ``ref`` guarded by ``--force-with-lease=<ref>:<expected_old_oid>``."""
    cas_arg = f"--force-with-lease={ref}:{expected_old_oid}"
    refspec = f"{commit_oid}:{ref}"
    proc = _run_git(repo_root, ["push", remote, refspec, cas_arg])
    if proc.returncode == 0:
        return
    combined = f"{proc.stdout}\n{proc.stderr}".strip()
    lowered = combined.lower()
    if any(
        tok in lowered
        for tok in (
            "stale info",
            "rejected",
            "failed to push some refs",
            "non-fast-forward",
            "fetch first",
            "cannot lock ref",
            "atomic push failed",
        )
    ):
        raise LeaseConflictError(
            f"Remote lease CAS conflict on {ref} (expected_oid={expected_old_oid or '<absent>'}): {combined}",
            code="cas_conflict",
            details={"ref": ref, "remote": remote, "expected_oid": expected_old_oid},
        )
    raise RemoteLeaseOfflineError(
        f"Remote lease push to {remote!r} ({ref}) failed: {combined}",
        code="remote_push_failed",
        details={"ref": ref, "remote": remote, "returncode": proc.returncode},
    )


def _disabled_response(
    *,
    op: str,
    epic_id: str,
    card_id: str,
    ref: str,
    remote: str,
) -> dict[str, Any]:
    return {
        "ok": False,
        "mutated": False,
        "op": op,
        "decision": "deny_remote_disabled",
        "remote_enabled": False,
        "fallback": "local_only",
        "epic_id": epic_id,
        "card_id": card_id,
        "ref": ref,
        "remote": remote,
        "reason": "Remote CAS leases are disabled (leases.remote_enabled: false); operating in local-first mode.",
    }


def _resolve_effective_enabled(
    resolved_root: Path,
    remote_enabled: bool | None,
) -> tuple[bool, dict[str, Any]]:
    cfg = load_remote_lease_config(resolved_root)
    if remote_enabled is not None:
        if not isinstance(remote_enabled, bool):
            raise RemoteLeaseValidationError("remote_enabled override must be a boolean", code="invalid_remote_enabled")
        return remote_enabled, cfg
    return bool(cfg["remote_enabled"]), cfg


def _resolve_effective_remote_and_ttl(
    cfg: Mapping[str, Any],
    *,
    remote: str | None = None,
    ttl_seconds: int | None = None,
) -> tuple[str, int]:
    """Resolve ``remote`` and ``ttl_seconds`` from explicit args or loaded repo config."""
    raw_remote = (cfg.get("remote") or "origin") if remote is None else remote
    clean_remote = validate_remote_name(raw_remote)
    raw_ttl = cfg.get("ttl_seconds") if ttl_seconds is None else ttl_seconds
    eff_ttl = _validate_ttl_seconds(raw_ttl, default=DEFAULT_LEASE_TTL_SECONDS)
    return clean_remote, eff_ttl


# ---------------------------------------------------------------------------
# 4. Public Remote Git CAS Lease Operations
# ---------------------------------------------------------------------------


def acquire_remote_lease(
    repo_root: Path | str,
    epic_id: str,
    card_id: str,
    *,
    holder: str,
    ttl_seconds: int | None = None,
    remote: str | None = None,
    now_epoch: float | None = None,
    remote_enabled: bool | None = None,
) -> dict[str, Any]:
    """Atomically acquire a remote Git CAS lease on ``refs/eos/leases/<epic_id>/<card_id>``.

    Fails closed with ``LeaseConflictError`` when an active unexpired lease is held
    or when a concurrent worker wins the ``--force-with-lease`` CAS push race.
    When ``leases.remote_enabled`` is False, performs zero remote Git operations and
    returns a local-first disabled response (``decision="deny_remote_disabled"``).
    """
    resolved_root = _resolve_repo_root(repo_root)
    clean_epic = _validate_ref_segment(epic_id, "epic_id")
    clean_card = _validate_ref_segment(card_id, "card_id")
    ref = lease_ref_for(clean_epic, clean_card)
    clean_holder = _validate_actor_string(holder, "holder")
    enabled, cfg = _resolve_effective_enabled(resolved_root, remote_enabled)
    clean_remote, eff_ttl = _resolve_effective_remote_and_ttl(cfg, remote=remote, ttl_seconds=ttl_seconds)
    now = _validate_now_epoch(now_epoch)

    if not enabled:
        return _disabled_response(op="acquire", epic_id=clean_epic, card_id=clean_card, ref=ref, remote=clean_remote)

    expected_oid = _ls_remote_lease_oid(resolved_root, clean_remote, ref)
    prev_record: RemoteLeaseRecord | None = None
    if expected_oid:
        prev_record = _fetch_and_parse_lease(
            resolved_root,
            clean_remote,
            ref,
            expected_oid,
            expected_epic_id=clean_epic,
            expected_card_id=clean_card,
        )
        if prev_record.status == "active" and not _is_lease_expired(prev_record, now):
            gate = evaluate_remote_cas_lease_gate(
                "acquire",
                remote_enabled=True,
                cas_oid_matches=True,
                lease_active_and_unexpired=True,
                caller_matches_holder_and_token=False,
                is_human_maintainer=False,
                has_valid_reason=False,
            )
            raise LeaseConflictError(
                f"Active remote lease on {ref} is held by {prev_record.holder!r} "
                f"(fencing_token={prev_record.fencing_token}, expires_at={prev_record.expires_at})",
                code="active_lease_held",
                details={
                    "decision": gate,
                    "ref": ref,
                    "remote_oid": expected_oid,
                    "lease": prev_record.to_dict(),
                },
            )

    new_token = 1 if prev_record is None else (int(prev_record.fencing_token) + 1)
    now_iso = _utc_iso(now)
    expires_epoch = now + float(eff_ttl)
    expires_iso = _utc_iso(expires_epoch)
    record = RemoteLeaseRecord(
        schema_version=SCHEMA_VERSION,
        epic_id=clean_epic,
        card_id=clean_card,
        holder=clean_holder,
        fencing_token=new_token,
        lease_id=uuid.uuid4().hex,
        acquired_at=now_iso,
        renewed_at=now_iso,
        expires_at=expires_iso,
        status="active",
        revoked_by=None,
        revoke_reason=None,
        acquired_at_epoch=now,
        renewed_at_epoch=now,
        expires_at_epoch=expires_epoch,
        ttl_seconds=eff_ttl,
        released_at=None,
        revoked_at=None,
    )

    commit_oid = _create_lease_commit(
        resolved_root,
        record,
        parent_oid=expected_oid,
        commit_message=f"eos: acquire lease {clean_epic}/{clean_card} holder={clean_holder} token={new_token}",
    )
    _push_lease_cas(
        resolved_root,
        remote=clean_remote,
        ref=ref,
        commit_oid=commit_oid,
        expected_old_oid=expected_oid,
    )

    return {
        "ok": True,
        "mutated": True,
        "op": "acquire",
        "decision": "allow_acquire",
        "remote_enabled": True,
        "remote": clean_remote,
        "ref": ref,
        "epic_id": clean_epic,
        "card_id": clean_card,
        "previous_oid": expected_oid or None,
        "commit_oid": commit_oid,
        "fencing_token": record.fencing_token,
        "lease_id": record.lease_id,
        "lease": record.to_dict(),
    }


def renew_remote_lease(
    repo_root: Path | str,
    epic_id: str,
    card_id: str,
    *,
    holder: str,
    fencing_token: int,
    ttl_seconds: int | None = None,
    remote: str | None = None,
    now_epoch: float | None = None,
    remote_enabled: bool | None = None,
) -> dict[str, Any]:
    """Renew an active, unexpired remote lease matching both ``holder`` and ``fencing_token``."""
    resolved_root = _resolve_repo_root(repo_root)
    clean_epic = _validate_ref_segment(epic_id, "epic_id")
    clean_card = _validate_ref_segment(card_id, "card_id")
    ref = lease_ref_for(clean_epic, clean_card)
    clean_holder = _validate_actor_string(holder, "holder")
    token = _validate_fencing_token(fencing_token)
    enabled, cfg = _resolve_effective_enabled(resolved_root, remote_enabled)
    clean_remote, eff_ttl = _resolve_effective_remote_and_ttl(cfg, remote=remote, ttl_seconds=ttl_seconds)
    now = _validate_now_epoch(now_epoch)

    if not enabled:
        return _disabled_response(op="renew", epic_id=clean_epic, card_id=clean_card, ref=ref, remote=clean_remote)

    expected_oid = _ls_remote_lease_oid(resolved_root, clean_remote, ref)
    if not expected_oid:
        raise RemoteLeaseStateError(
            f"Cannot renew remote lease {ref}: lease does not exist on {clean_remote!r}",
            code="lease_not_found",
            details={"ref": ref, "remote": clean_remote},
        )

    prev = _fetch_and_parse_lease(
        resolved_root,
        clean_remote,
        ref,
        expected_oid,
        expected_epic_id=clean_epic,
        expected_card_id=clean_card,
    )
    if prev.status == "revoked":
        raise RemoteLeaseStateError(
            f"Cannot renew revoked remote lease {ref} (revoked_by={prev.revoked_by!r}, reason={prev.revoke_reason!r})",
            code="lease_revoked",
            details={"ref": ref, "lease": prev.to_dict()},
        )
    if prev.status != "active":
        raise RemoteLeaseStateError(
            f"Cannot renew remote lease {ref} in status {prev.status!r}",
            code=f"lease_{prev.status}",
            details={"ref": ref, "lease": prev.to_dict()},
        )
    if _is_lease_expired(prev, now):
        raise RemoteLeaseStateError(
            f"Cannot renew expired remote lease {ref} (expired_at={prev.expires_at})",
            code="lease_expired",
            details={"ref": ref, "lease": prev.to_dict()},
        )
    if prev.holder != clean_holder or int(prev.fencing_token) != token:
        raise LeaseConflictError(
            f"Lease holder/fencing_token mismatch on {ref} (expected holder={prev.holder!r}, token={prev.fencing_token})",
            code="holder_or_token_mismatch",
            details={"ref": ref, "lease": prev.to_dict()},
        )

    now_iso = _utc_iso(now)
    expires_epoch = now + float(eff_ttl)
    expires_iso = _utc_iso(expires_epoch)
    updated = RemoteLeaseRecord(
        schema_version=prev.schema_version,
        epic_id=prev.epic_id,
        card_id=prev.card_id,
        holder=prev.holder,
        fencing_token=prev.fencing_token,
        lease_id=prev.lease_id,
        acquired_at=prev.acquired_at,
        renewed_at=now_iso,
        expires_at=expires_iso,
        status="active",
        revoked_by=None,
        revoke_reason=None,
        acquired_at_epoch=prev.acquired_at_epoch,
        renewed_at_epoch=now,
        expires_at_epoch=expires_epoch,
        ttl_seconds=eff_ttl,
        released_at=None,
        revoked_at=None,
    )

    commit_oid = _create_lease_commit(
        resolved_root,
        updated,
        parent_oid=expected_oid,
        commit_message=f"eos: renew lease {clean_epic}/{clean_card} holder={clean_holder} token={token}",
    )
    _push_lease_cas(
        resolved_root,
        remote=clean_remote,
        ref=ref,
        commit_oid=commit_oid,
        expected_old_oid=expected_oid,
    )

    return {
        "ok": True,
        "mutated": True,
        "op": "renew",
        "decision": "allow_renew",
        "remote_enabled": True,
        "remote": clean_remote,
        "ref": ref,
        "epic_id": clean_epic,
        "card_id": clean_card,
        "previous_oid": expected_oid,
        "commit_oid": commit_oid,
        "fencing_token": updated.fencing_token,
        "lease_id": updated.lease_id,
        "lease": updated.to_dict(),
    }


def release_remote_lease(
    repo_root: Path | str,
    epic_id: str,
    card_id: str,
    *,
    holder: str,
    fencing_token: int,
    remote: str | None = None,
    now_epoch: float | None = None,
    remote_enabled: bool | None = None,
) -> dict[str, Any]:
    """Release an active remote lease via CAS matching ``holder`` and ``fencing_token``."""
    resolved_root = _resolve_repo_root(repo_root)
    clean_epic = _validate_ref_segment(epic_id, "epic_id")
    clean_card = _validate_ref_segment(card_id, "card_id")
    ref = lease_ref_for(clean_epic, clean_card)
    clean_holder = _validate_actor_string(holder, "holder")
    token = _validate_fencing_token(fencing_token)
    enabled, cfg = _resolve_effective_enabled(resolved_root, remote_enabled)
    clean_remote, _ = _resolve_effective_remote_and_ttl(cfg, remote=remote)
    now = _validate_now_epoch(now_epoch)

    if not enabled:
        return _disabled_response(op="release", epic_id=clean_epic, card_id=clean_card, ref=ref, remote=clean_remote)

    expected_oid = _ls_remote_lease_oid(resolved_root, clean_remote, ref)
    if not expected_oid:
        raise RemoteLeaseStateError(
            f"Cannot release remote lease {ref}: lease does not exist on {clean_remote!r}",
            code="lease_not_found",
            details={"ref": ref, "remote": clean_remote},
        )

    prev = _fetch_and_parse_lease(
        resolved_root,
        clean_remote,
        ref,
        expected_oid,
        expected_epic_id=clean_epic,
        expected_card_id=clean_card,
    )
    if prev.status != "active":
        raise RemoteLeaseStateError(
            f"Cannot release remote lease {ref} in status {prev.status!r}",
            code=f"lease_{prev.status}",
            details={"ref": ref, "lease": prev.to_dict()},
        )
    if _is_lease_expired(prev, now):
        raise RemoteLeaseStateError(
            f"Cannot release expired remote lease {ref} (expired_at={prev.expires_at})",
            code="lease_expired",
            details={"ref": ref, "lease": prev.to_dict()},
        )
    if prev.holder != clean_holder or int(prev.fencing_token) != token:
        raise LeaseConflictError(
            f"Lease holder/fencing_token mismatch on {ref} (expected holder={prev.holder!r}, token={prev.fencing_token})",
            code="holder_or_token_mismatch",
            details={"ref": ref, "lease": prev.to_dict()},
        )

    now_iso = _utc_iso(now)
    updated = RemoteLeaseRecord(
        schema_version=prev.schema_version,
        epic_id=prev.epic_id,
        card_id=prev.card_id,
        holder=prev.holder,
        fencing_token=prev.fencing_token,
        lease_id=prev.lease_id,
        acquired_at=prev.acquired_at,
        renewed_at=now_iso,
        expires_at=now_iso,
        status="released",
        revoked_by=None,
        revoke_reason=None,
        acquired_at_epoch=prev.acquired_at_epoch,
        renewed_at_epoch=now,
        expires_at_epoch=now,
        ttl_seconds=prev.ttl_seconds,
        released_at=now_iso,
        revoked_at=None,
    )

    commit_oid = _create_lease_commit(
        resolved_root,
        updated,
        parent_oid=expected_oid,
        commit_message=f"eos: release lease {clean_epic}/{clean_card} holder={clean_holder} token={token}",
    )
    _push_lease_cas(
        resolved_root,
        remote=clean_remote,
        ref=ref,
        commit_oid=commit_oid,
        expected_old_oid=expected_oid,
    )

    return {
        "ok": True,
        "mutated": True,
        "op": "release",
        "decision": "allow_release",
        "remote_enabled": True,
        "remote": clean_remote,
        "ref": ref,
        "epic_id": clean_epic,
        "card_id": clean_card,
        "previous_oid": expected_oid,
        "commit_oid": commit_oid,
        "fencing_token": updated.fencing_token,
        "lease_id": updated.lease_id,
        "lease": updated.to_dict(),
    }


def revoke_remote_lease(
    repo_root: Path | str,
    epic_id: str,
    card_id: str,
    *,
    actor: str,
    actor_kind: str = "human",
    reason: str,
    remote: str | None = None,
    now_epoch: float | None = None,
    remote_enabled: bool | None = None,
) -> dict[str, Any]:
    """Human/maintainer-only revoke: bumps ``fencing_token`` and sets ``status='revoked'`` via CAS."""
    resolved_root = _resolve_repo_root(repo_root)
    clean_epic = _validate_ref_segment(epic_id, "epic_id")
    clean_card = _validate_ref_segment(card_id, "card_id")
    ref = lease_ref_for(clean_epic, clean_card)
    clean_actor = _validate_actor_string(actor, "actor")
    clean_kind = str(actor_kind or "").strip().lower()
    if clean_kind != "human":
        raise RemoteLeasePermissionError(
            f"Human maintainer authorization required to revoke remote lease {ref} (got actor_kind={actor_kind!r})",
            code="deny_revoke_requires_human",
            details={"ref": ref, "actor": clean_actor, "actor_kind": actor_kind},
        )
    clean_reason = _validate_reason(reason)
    enabled, cfg = _resolve_effective_enabled(resolved_root, remote_enabled)
    clean_remote, _ = _resolve_effective_remote_and_ttl(cfg, remote=remote)
    now = _validate_now_epoch(now_epoch)

    if not enabled:
        return _disabled_response(op="revoke", epic_id=clean_epic, card_id=clean_card, ref=ref, remote=clean_remote)

    expected_oid = _ls_remote_lease_oid(resolved_root, clean_remote, ref)
    if not expected_oid:
        raise RemoteLeaseStateError(
            f"Cannot revoke remote lease {ref}: lease does not exist on {clean_remote!r}",
            code="lease_not_found",
            details={"ref": ref, "remote": clean_remote},
        )

    prev = _fetch_and_parse_lease(
        resolved_root,
        clean_remote,
        ref,
        expected_oid,
        expected_epic_id=clean_epic,
        expected_card_id=clean_card,
    )
    new_token = int(prev.fencing_token) + 1
    now_iso = _utc_iso(now)
    updated = RemoteLeaseRecord(
        schema_version=prev.schema_version,
        epic_id=prev.epic_id,
        card_id=prev.card_id,
        holder=prev.holder,
        fencing_token=new_token,
        lease_id=prev.lease_id,
        acquired_at=prev.acquired_at,
        renewed_at=now_iso,
        expires_at=now_iso,
        status="revoked",
        revoked_by=clean_actor,
        revoke_reason=clean_reason,
        acquired_at_epoch=prev.acquired_at_epoch,
        renewed_at_epoch=now,
        expires_at_epoch=now,
        ttl_seconds=prev.ttl_seconds,
        released_at=prev.released_at,
        revoked_at=now_iso,
    )

    commit_oid = _create_lease_commit(
        resolved_root,
        updated,
        parent_oid=expected_oid,
        commit_message=f"eos: revoke lease {clean_epic}/{clean_card} by={clean_actor} token={new_token}",
    )
    _push_lease_cas(
        resolved_root,
        remote=clean_remote,
        ref=ref,
        commit_oid=commit_oid,
        expected_old_oid=expected_oid,
    )

    return {
        "ok": True,
        "mutated": True,
        "op": "revoke",
        "decision": "allow_revoke",
        "remote_enabled": True,
        "remote": clean_remote,
        "ref": ref,
        "epic_id": clean_epic,
        "card_id": clean_card,
        "previous_oid": expected_oid,
        "commit_oid": commit_oid,
        "previous_fencing_token": prev.fencing_token,
        "fencing_token": updated.fencing_token,
        "revoked_by": clean_actor,
        "revoke_reason": clean_reason,
        "lease": updated.to_dict(),
    }


def inspect_remote_lease(
    repo_root: Path | str,
    epic_id: str,
    card_id: str,
    *,
    remote: str | None = None,
    now_epoch: float | None = None,
    remote_enabled: bool | None = None,
) -> dict[str, Any]:
    """Read-only fetch & parse of remote lease state plus ``is_expired`` evaluation."""
    resolved_root = _resolve_repo_root(repo_root)
    clean_epic = _validate_ref_segment(epic_id, "epic_id")
    clean_card = _validate_ref_segment(card_id, "card_id")
    ref = lease_ref_for(clean_epic, clean_card)
    enabled, cfg = _resolve_effective_enabled(resolved_root, remote_enabled)
    clean_remote, _ = _resolve_effective_remote_and_ttl(cfg, remote=remote)
    now = _validate_now_epoch(now_epoch)

    if not enabled:
        return {
            "ok": True,
            "remote_enabled": False,
            "offline": False,
            "fallback": "local_only",
            "decision": "deny_remote_disabled",
            "epic_id": clean_epic,
            "card_id": clean_card,
            "ref": ref,
            "remote": clean_remote,
            "exists": False,
            "remote_oid": None,
            "status": None,
            "is_expired": False,
            "active_and_unexpired": False,
            "remaining_seconds": 0.0,
            "lease": None,
            "reason": "Remote CAS leases are disabled (leases.remote_enabled: false); operating in local-first mode.",
        }

    try:
        remote_oid = _ls_remote_lease_oid(resolved_root, clean_remote, ref)
    except RemoteLeaseOfflineError as exc:
        return {
            "ok": False,
            "remote_enabled": True,
            "offline": True,
            "fallback": "local_only",
            "epic_id": clean_epic,
            "card_id": clean_card,
            "ref": ref,
            "remote": clean_remote,
            "exists": False,
            "remote_oid": None,
            "status": None,
            "is_expired": False,
            "active_and_unexpired": False,
            "remaining_seconds": 0.0,
            "lease": None,
            "error": str(exc),
            "code": exc.code,
        }

    if not remote_oid:
        return {
            "ok": True,
            "remote_enabled": True,
            "offline": False,
            "epic_id": clean_epic,
            "card_id": clean_card,
            "ref": ref,
            "remote": clean_remote,
            "exists": False,
            "remote_oid": None,
            "status": None,
            "is_expired": False,
            "active_and_unexpired": False,
            "remaining_seconds": 0.0,
            "lease": None,
        }

    try:
        lease = _fetch_and_parse_lease(
            resolved_root,
            clean_remote,
            ref,
            remote_oid,
            expected_epic_id=clean_epic,
            expected_card_id=clean_card,
        )
    except RemoteLeaseOfflineError as exc:
        return {
            "ok": False,
            "remote_enabled": True,
            "offline": True,
            "fallback": "local_only",
            "epic_id": clean_epic,
            "card_id": clean_card,
            "ref": ref,
            "remote": clean_remote,
            "exists": True,
            "remote_oid": remote_oid,
            "status": None,
            "is_expired": False,
            "active_and_unexpired": False,
            "remaining_seconds": 0.0,
            "lease": None,
            "error": str(exc),
            "code": exc.code,
        }

    expired = _is_lease_expired(lease, now)
    exp_epoch = lease.expires_at_epoch if lease.expires_at_epoch is not None else _parse_iso_epoch(lease.expires_at)
    remaining = max(0.0, float(exp_epoch) - float(now)) if (exp_epoch is not None and lease.status == "active" and not expired) else 0.0
    active_and_unexpired = (lease.status == "active") and (not expired)

    return {
        "ok": True,
        "remote_enabled": True,
        "offline": False,
        "epic_id": clean_epic,
        "card_id": clean_card,
        "ref": ref,
        "remote": clean_remote,
        "exists": True,
        "remote_oid": remote_oid,
        "status": lease.status,
        "is_expired": expired,
        "active_and_unexpired": active_and_unexpired,
        "remaining_seconds": round(remaining, 3),
        "lease": lease.to_dict(),
    }


def verify_fencing_token(
    repo_root: Path | str,
    epic_id: str,
    card_id: str,
    *,
    holder: str,
    fencing_token: int,
    remote: str | None = None,
    now_epoch: float | None = None,
    remote_enabled: bool | None = None,
    raise_on_fail: bool = False,
) -> dict[str, Any]:
    """Verify a worker's ``(holder, fencing_token)`` against the remote CAS lease.

    Fails closed on disabled mode, offline remote, missing lease, expired lease,
    released/revoked lease, wrong holder, or stale fencing token.
    """
    resolved_root = _resolve_repo_root(repo_root)
    clean_epic = _validate_ref_segment(epic_id, "epic_id")
    clean_card = _validate_ref_segment(card_id, "card_id")
    ref = lease_ref_for(clean_epic, clean_card)
    clean_holder = _validate_actor_string(holder, "holder")
    token = _validate_fencing_token(fencing_token)
    enabled, cfg = _resolve_effective_enabled(resolved_root, remote_enabled)
    clean_remote, _ = _resolve_effective_remote_and_ttl(cfg, remote=remote)
    now = _validate_now_epoch(now_epoch)

    def _fail(code: str, reason: str, *, exc: Exception | None = None, lease_dict: dict[str, Any] | None = None, offline: bool = False, remote_on: bool = True) -> dict[str, Any]:
        if raise_on_fail and exc is not None:
            raise exc
        return {
            "ok": False,
            "valid": False,
            "remote_enabled": remote_on,
            "offline": offline,
            "code": code,
            "reason": reason,
            "epic_id": clean_epic,
            "card_id": clean_card,
            "ref": ref,
            "remote": clean_remote,
            "holder": clean_holder,
            "fencing_token": token,
            "lease": lease_dict,
        }

    if not enabled:
        return _fail(
            "deny_remote_disabled",
            "Remote CAS leases are disabled (leases.remote_enabled: false)",
            exc=RemoteLeaseStateError("Remote CAS leases are disabled", code="deny_remote_disabled"),
            remote_on=False,
        )

    try:
        remote_oid = _ls_remote_lease_oid(resolved_root, clean_remote, ref)
    except RemoteLeaseOfflineError as exc:
        return _fail("remote_offline", str(exc), exc=exc, offline=True)

    if not remote_oid:
        msg = f"No remote lease exists for {ref}"
        return _fail(
            "lease_not_found",
            msg,
            exc=RemoteLeaseStateError(msg, code="lease_not_found"),
        )

    try:
        lease = _fetch_and_parse_lease(
            resolved_root,
            clean_remote,
            ref,
            remote_oid,
            expected_epic_id=clean_epic,
            expected_card_id=clean_card,
        )
    except RemoteLeaseOfflineError as exc:
        return _fail("remote_offline", str(exc), exc=exc, offline=True)
    except RemoteLeaseStateError as exc:
        return _fail(exc.code, str(exc), exc=exc)

    lease_dict = lease.to_dict()
    if lease.status == "revoked":
        msg = f"Remote lease {ref} was revoked by {lease.revoked_by!r}: {lease.revoke_reason or ''}"
        return _fail(
            "lease_revoked",
            msg,
            exc=RemoteLeaseStateError(msg, code="lease_revoked", details={"lease": lease_dict}),
            lease_dict=lease_dict,
        )
    if lease.status != "active":
        msg = f"Remote lease {ref} is not active (status={lease.status!r})"
        return _fail(
            f"lease_{lease.status}",
            msg,
            exc=RemoteLeaseStateError(msg, code=f"lease_{lease.status}", details={"lease": lease_dict}),
            lease_dict=lease_dict,
        )
    if _is_lease_expired(lease, now):
        msg = f"Remote lease {ref} expired at {lease.expires_at}"
        return _fail(
            "lease_expired",
            msg,
            exc=RemoteLeaseStateError(msg, code="lease_expired", details={"lease": lease_dict}),
            lease_dict=lease_dict,
        )
    if lease.holder != clean_holder:
        msg = f"Remote lease {ref} is held by {lease.holder!r}, not {clean_holder!r}"
        return _fail(
            "holder_mismatch",
            msg,
            exc=LeaseConflictError(msg, code="holder_mismatch", details={"lease": lease_dict}),
            lease_dict=lease_dict,
        )
    if int(lease.fencing_token) != token:
        msg = f"Stale fencing_token {token} for {ref} (current remote fencing_token={lease.fencing_token})"
        return _fail(
            "stale_fencing_token",
            msg,
            exc=LeaseConflictError(msg, code="stale_fencing_token", details={"lease": lease_dict}),
            lease_dict=lease_dict,
        )

    return {
        "ok": True,
        "valid": True,
        "remote_enabled": True,
        "offline": False,
        "code": "valid",
        "epic_id": clean_epic,
        "card_id": clean_card,
        "ref": ref,
        "remote": clean_remote,
        "remote_oid": remote_oid,
        "holder": clean_holder,
        "fencing_token": token,
        "lease": lease_dict,
    }
