"""Core Extension Hook Boundary (SPI) for SwarmCNS.

Pure Python stdlib Service Provider Interface (``EXTENSION_API_VERSION = "1.0"``)
enabling external packages depending on ``swarmcns`` (``pip install swarmcns``)
to register extensions via ``importlib.metadata.entry_points(group="cns_extensions")``
or the programmatic registry (primarily for testing and embedded hosts).

Supported extension hooks (all optional on an extension object):
  - ``register_cli(subparsers, context)``
  - ``register_mcp_tools(server)``
  - ``register_dashboard_tabs()``
  - ``register_dashboard_routes()``
  - ``on_intake_route(payload, decision)``
  - ``on_governance_check(context)``

Security & zero-overhead guarantees:
  1. Cached discovery & lazy loading: when no extensions are installed or
     registered, discovery returns empty in O(1) with zero extension imports
     and zero behavior change.
  2. Strict zero-trust & ``repo_posture`` boundary: rejects in-repo code,
     untrusted/blocked extensions, unsandboxed multi-user non-leader contexts,
     unallowlisted extensions under ``public`` posture, and repos failing
     security verification.
  3. Non-bypassable security gates: extensions can NEVER register any
     ``HUMAN_ONLY_ESCAPE_TOOLS`` name, declare ``human_only_escape`` tier,
     override built-in Core tools/CLI commands/routes, or weaken quarantine,
     trust, or governance denials.
"""

from __future__ import annotations

import importlib.metadata
import inspect
import re
import sys
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import AbstractSet, Any, Callable, Mapping, Sequence

try:
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from . import cns_config  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover - standalone fallback
        cns_config = None  # type: ignore[assignment]

try:
    import cns_mandates
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from . import cns_mandates  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover - standalone fallback
        cns_mandates = None  # type: ignore[assignment]

try:
    import cns_privacy
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from . import cns_privacy  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover - standalone fallback
        cns_privacy = None  # type: ignore[assignment]

try:
    import cns_trust
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from . import cns_trust  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover - standalone fallback
        cns_trust = None  # type: ignore[assignment]


EXTENSION_API_VERSION: str = "1.0"
EXTENSION_API_MAJOR: int = 1
EXTENSION_ENTRY_POINT_GROUP: str = "cns_extensions"
SUPPORTED_EXTENSION_API_VERSIONS: tuple[str, ...] = ("1.0",)

VALID_EXTENSION_HOOKS: tuple[str, ...] = (
    "register_cli",
    "register_mcp_tools",
    "register_dashboard_tabs",
    "register_dashboard_routes",
    "on_intake_route",
    "on_governance_check",
)

VALID_EXTENSION_MCP_TIERS: tuple[str, ...] = (
    "read",
    "inbox_intake",
    "cos_write",
    "execution_claim",
)

VALID_TRUST_STATUSES: tuple[str, ...] = (
    "trusted",
    "rejected_untrusted",
    "rejected_human_only_escape",
    "rejected_security_override",
    "rejected_api_version",
    "rejected_invalid_manifest",
    "error_load",
)

RESERVED_CLI_COMMANDS: frozenset[str] = frozenset(
    {
        "init",
        "new",
        "bug",
        "claim",
        "release",
        "done",
        "status",
        "ready",
        "validate",
        "verify",
        "checkpoint",
        "trust",
        "privacy",
        "mandate",
        "decision",
        "guard",
        "doctor",
        "mcp",
        "acp",
        "board",
        "intake",
        "inbox",
        "site",
        "serve",
        "migrate",
        "rel",
        "factory",
        "device",
        "usage",
        "recall",
        "reflex",
        "skills",
        "worktree",
        "gc",
        "verify-repo",
        "audit-public",
        "check-pr",
        "check-privacy",
        "check-rules",
        "kill-switch",
        "autopilot",
        "govern",
        "decide",
        "purge",
        "trash",
        "stale",
        "sandbox",
        "reclaim",
        "rewind",
        "promote",
        "team",
        "personas",
        "teams",
        "workflow",
        "panel",
        "lease",
        "ambient",
        "openapi",
    }
)

RESERVED_DASHBOARD_TAB_IDS: frozenset[str] = frozenset(
    {
        "overview",
        "board",
        "cards",
        "inbox",
        "triage",
        "finops",
        "autopilot",
        "recall",
        "settings",
        "decisions",
        "trust",
        "graph",
    }
)

_FALLBACK_HUMAN_ONLY_ESCAPE_TOOLS: frozenset[str] = frozenset(
    {
        "cns_trust_approve",
        "trust_approve",
        "cns_allow_unsandboxed",
        "allow_unsandboxed",
        "cns_override_quota",
        "override_quota",
        "cns_skip_cross_model",
        "skip_cross_model",
        "cns_team_kick",
        "team_kick",
        "cns_team_leave",
        "team_leave",
        "cns_trust_revoke",
        "trust_revoke",
        "cns_accept_application",
        "accept_application",
        "cns_decline_application",
        "decline_application",
        "cns_sandbox_shell",
        "sandbox_shell",
        "cns_sandbox_run",
        "sandbox_run",
        "cns_policy_activate",
        "policy_activate",
        "cns_mandate_steer",
        "mandate_steer",
        "cns_decision_resolve_human",
        "decision_resolve_human",
        "cns_decision_rollback",
        "decision_rollback",
        "cns_intake_reply_send",
        "intake_reply_send",
        "cns_github_reply_send",
        "github_reply_send",
        "cns_email_send",
        "email_send",
        "cns_live_outbound_send",
        "live_outbound_send",
        "cns_trash_purge",
        "trash_purge",
        "cns_card_purge",
        "card_purge",
        "permanent_purge_trash",
        "cns_privacy_exception_grant",
        "privacy_exception_grant",
        "cns_privacy_relax",
        "privacy_relax",
        "cns_privacy_pin",
        "privacy_pin",
        "cns_git_history_rewrite",
        "git_history_rewrite",
        "cns_override_skeptic",
        "override_skeptic",
        "cns_skip_skeptic",
        "skip_skeptic",
        "cns_skeptic_override",
        "skeptic_override",
        "cns_skeptic_skip",
        "skeptic_skip",
        "cns_skill_admit_external",
        "skill_admit_external",
        "cns_skill_trusted_catalog_edit",
        "skill_trusted_catalog_edit",
        "cns_skill_waiver_decide_human",
        "skill_waiver_decide_human",
        "cns_chain_approve",
        "chain_approve",
        "chain-approve",
        "cns_chain_start",
        "chain_start",
        "chain-start",
        "cns_followon_resolve_decision_human",
        "followon_resolve_decision_human",
        "followon-resolve-decision-human",
    }
)

_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_SAFE_TOOL_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{1,63}$")
_SAFE_TAB_ID_RE = re.compile(r"^[a-z][a-z0-9_-]{0,47}$")
_SAFE_ROUTE_PATH_RE = re.compile(r"^/api/ext/[A-Za-z0-9._~/-]{1,120}$")
_API_VERSION_RE = re.compile(r"^(\d+)\.(\d+)(?:\.(\d+))?$")


class ExtensionError(RuntimeError):
    """Base error for SwarmCNS extension SPI failures."""

    def __init__(self, message: str, *, status: str = "error_load") -> None:
        super().__init__(message)
        self.status = status


class ExtensionBoundaryError(ExtensionError):
    """Raised when an extension violates trust, sandbox, or security gate boundaries."""


@dataclass(frozen=True)
class ExtensionRecord:
    """Normalized metadata and trust diagnostics for one discovered extension."""

    name: str
    version: str
    api_version: str
    source: str
    status: str
    hooks: tuple[str, ...] = ()
    reason: str = ""
    package_name: str = ""
    extension: Any = field(default=None, repr=False, compare=False)

    @property
    def active(self) -> bool:
        return self.status == "trusted" and self.extension is not None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "api_version": self.api_version,
            "source": self.source,
            "status": self.status,
            "active": self.active,
            "hooks": list(self.hooks),
            "reason": self.reason,
            "package_name": self.package_name,
        }


_LOCK = threading.RLock()
_PROGRAMMATIC_EXTENSIONS: dict[str, tuple[Any, str]] = {}
_EP_CACHE: tuple[Any, ...] | None = None
_EP_CACHE_READY: bool = False
_REGISTRY_GENERATION: int = 0
_LAST_DIAGNOSTICS: list[ExtensionRecord] = []


def _normalize_security_name(name: str) -> str:
    return re.sub(r"[\s-]+", "_", str(name or "").strip().lower())


def _human_only_escape_set(
    explicit: AbstractSet[str] | None = None,
) -> frozenset[str]:
    names: set[str] = {_normalize_security_name(n) for n in _FALLBACK_HUMAN_ONLY_ESCAPE_TOOLS}
    if explicit:
        names.update(_normalize_security_name(n) for n in explicit)
    try:
        import cns_mcp  # type: ignore[import-not-found]

        mcp_set = getattr(cns_mcp, "HUMAN_ONLY_ESCAPE_TOOLS", None)
        if mcp_set:
            names.update(_normalize_security_name(n) for n in mcp_set)
    except Exception:  # noqa: BLE001
        pass
    return frozenset(names)


def _is_human_only_escape_name(
    name: str,
    *,
    explicit_escape_tools: AbstractSet[str] | None = None,
) -> bool:
    norm = _normalize_security_name(name)
    if not norm:
        return True
    if norm in _human_only_escape_set(explicit_escape_tools):
        return True
    if cns_mandates is not None:
        try:
            if cns_mandates.is_constitutional_human_only_wall(norm):
                return True
        except Exception:  # noqa: BLE001
            pass
    return False


def _is_compatible_api_version(raw_ver: Any) -> tuple[bool, str]:
    ver_str = str(raw_ver if raw_ver is not None else EXTENSION_API_VERSION).strip()
    m = _API_VERSION_RE.match(ver_str)
    if not m:
        return (False, f"Invalid extension api_version {ver_str!r}; expected '{EXTENSION_API_MAJOR}.x'")
    major = int(m.group(1))
    if major != EXTENSION_API_MAJOR:
        return (
            False,
            f"Incompatible extension api_version {ver_str!r}; core requires major version {EXTENSION_API_MAJOR}.x",
        )
    return (True, ver_str)


def _extract_declared_hooks(ext_obj: Any) -> tuple[str, ...]:
    found: list[str] = []
    for hook in VALID_EXTENSION_HOOKS:
        if callable(getattr(ext_obj, hook, None)):
            found.append(hook)
    return tuple(found)


def _query_entry_points(group: str = EXTENSION_ENTRY_POINT_GROUP) -> tuple[Any, ...]:
    try:
        eps = importlib.metadata.entry_points(group=group)
        return tuple(eps)
    except TypeError:
        all_eps = importlib.metadata.entry_points()
        if isinstance(all_eps, Mapping):
            return tuple(all_eps.get(group, ()))
        select = getattr(all_eps, "select", None)
        if callable(select):
            return tuple(select(group=group))
        return ()


def _cached_entry_points(*, refresh: bool = False) -> tuple[Any, ...]:
    global _EP_CACHE, _EP_CACHE_READY
    with _LOCK:
        if refresh or not _EP_CACHE_READY:
            _EP_CACHE = _query_entry_points(EXTENSION_ENTRY_POINT_GROUP)
            _EP_CACHE_READY = True
        return _EP_CACHE or ()


def clear_extension_cache() -> None:
    """Invalidate cached entry-point discovery and bump the registry generation."""
    global _EP_CACHE, _EP_CACHE_READY, _REGISTRY_GENERATION, _LAST_DIAGNOSTICS
    with _LOCK:
        _EP_CACHE = None
        _EP_CACHE_READY = False
        _LAST_DIAGNOSTICS = []
        _REGISTRY_GENERATION += 1


def registry_generation() -> int:
    """Return a monotonic counter bumped whenever extension state or caches change."""
    with _LOCK:
        return _REGISTRY_GENERATION


def has_installed_extensions(*, refresh: bool = False) -> bool:
    """Return True iff at least one programmatic or entry-point extension exists.

    Fast-path check with zero extension imports or repo scans when empty.
    """
    with _LOCK:
        if _PROGRAMMATIC_EXTENSIONS:
            return True
    return len(_cached_entry_points(refresh=refresh)) > 0


def register_extension(
    extension: Any,
    *,
    name: str | None = None,
    source: str = "programmatic",
    replace: bool = False,
) -> ExtensionRecord:
    """Register an extension object programmatically (primarily for tests/embedding)."""
    global _REGISTRY_GENERATION
    if extension is None:
        raise ExtensionError("Cannot register None as an extension", status="rejected_invalid_manifest")
    raw_name = str(name or getattr(extension, "name", "") or "").strip()
    if not _SAFE_NAME_RE.match(raw_name):
        raise ExtensionError(
            f"Invalid extension name {raw_name!r}; expected [A-Za-z0-9][A-Za-z0-9._-]{{0,63}}",
            status="rejected_invalid_manifest",
        )
    ok_ver, ver_or_err = _is_compatible_api_version(getattr(extension, "api_version", EXTENSION_API_VERSION))
    if not ok_ver:
        raise ExtensionError(ver_or_err, status="rejected_api_version")

    with _LOCK:
        if raw_name in _PROGRAMMATIC_EXTENSIONS and not replace:
            raise ExtensionError(
                f"Extension {raw_name!r} is already registered (pass replace=True to overwrite)",
                status="rejected_invalid_manifest",
            )
        _PROGRAMMATIC_EXTENSIONS[raw_name] = (extension, str(source or "programmatic"))
        _REGISTRY_GENERATION += 1

    return ExtensionRecord(
        name=raw_name,
        version=str(getattr(extension, "version", "0.0.0") or "0.0.0"),
        api_version=ver_or_err,
        source=str(source or "programmatic"),
        status="trusted",
        hooks=_extract_declared_hooks(extension),
        package_name=str(getattr(extension, "package_name", "") or ""),
        extension=extension,
    )


def unregister_extension(name: str) -> bool:
    """Remove a programmatically registered extension by name."""
    global _REGISTRY_GENERATION
    clean = str(name or "").strip()
    with _LOCK:
        existed = clean in _PROGRAMMATIC_EXTENSIONS
        if existed:
            del _PROGRAMMATIC_EXTENSIONS[clean]
            _REGISTRY_GENERATION += 1
        return existed


def clear_registered_extensions() -> None:
    """Clear all programmatically registered extensions and invalidate caches."""
    global _REGISTRY_GENERATION, _EP_CACHE, _EP_CACHE_READY, _LAST_DIAGNOSTICS
    with _LOCK:
        _PROGRAMMATIC_EXTENSIONS.clear()
        _EP_CACHE = None
        _EP_CACHE_READY = False
        _LAST_DIAGNOSTICS = []
        _REGISTRY_GENERATION += 1


def _extension_origin_inside_repo(ext_obj: Any, repo_root: Path) -> bool:
    """Return True iff ``ext_obj``'s defining Python file resides inside ``repo_root``."""
    try:
        src_file = inspect.getsourcefile(type(ext_obj)) or inspect.getfile(type(ext_obj))
    except (TypeError, OSError):
        mod_name = getattr(type(ext_obj), "__module__", "") or ""
        mod = sys.modules.get(mod_name)
        src_file = getattr(mod, "__file__", None) if mod is not None else None
    if not src_file:
        return False
    try:
        resolved_src = Path(src_file).resolve()
        resolved_repo = repo_root.resolve()
        framework_dir = Path(__file__).resolve().parent
        if resolved_src.is_relative_to(framework_dir):
            return False
        return resolved_src.is_relative_to(resolved_repo)
    except OSError:
        return False


def evaluate_extension_trust(
    *,
    repo_root: Path | str | None = None,
    extension_name: str = "",
    extension_obj: Any = None,
    source: str = "entry_point",
    actor_handle: str | None = None,
    repo_posture: str | None = None,
    trust_policy: Mapping[str, Any] | None = None,
    verify_repo: bool = True,
) -> dict[str, Any]:
    """Fail-closed trust & ``repo_posture`` boundary check for an extension.

    Returns a structured verdict dictionary with ``allowed`` (bool),
    ``status`` (``"trusted"`` or ``"rejected_untrusted"``), and ``reason``.
    """
    if extension_obj is not None:
        if bool(getattr(extension_obj, "untrusted", False)) or getattr(extension_obj, "trusted", True) is False:
            return {
                "allowed": False,
                "status": "rejected_untrusted",
                "reason": "Extension declared itself untrusted (trusted=False / untrusted=True).",
                "repo_posture": repo_posture or "",
            }

    if repo_root is None:
        if isinstance(trust_policy, Mapping) and trust_policy.get("allow_extensions") is False:
            return {
                "allowed": False,
                "status": "rejected_untrusted",
                "reason": "Extensions disabled by trust policy (allow_extensions=False).",
                "repo_posture": repo_posture or "",
            }
        if str(repo_posture or "").strip().lower() == "public":
            allowed_list = (
                list(trust_policy.get("allowed_extensions") or ())
                if isinstance(trust_policy, Mapping)
                else []
            )
            allow_pub = (
                bool(trust_policy.get("allow_extensions_in_public"))
                if isinstance(trust_policy, Mapping)
                else False
            )
            if not allow_pub and extension_name not in allowed_list:
                return {
                    "allowed": False,
                    "status": "rejected_untrusted",
                    "reason": (
                        f"Extension {extension_name!r} rejected under public repo_posture without "
                        "explicit out-of-band allowlist approval."
                    ),
                    "repo_posture": "public",
                }
        return {
            "allowed": True,
            "status": "trusted",
            "reason": "ok",
            "repo_posture": str(repo_posture or ""),
        }

    root = Path(repo_root).expanduser().resolve()

    if extension_obj is not None and source != "programmatic":
        if _extension_origin_inside_repo(extension_obj, root):
            return {
                "allowed": False,
                "status": "rejected_untrusted",
                "reason": f"Refusing in-repo extension code under zero-trust boundary ({root}).",
                "repo_posture": repo_posture or "",
            }

    # Resolve local trust policy (0o600 out-of-band)
    eff_policy: dict[str, Any] = {}
    if cns_trust is not None:
        try:
            eff_policy = dict(cns_trust.load_local_trust_policy(root))
        except Exception:  # noqa: BLE001
            eff_policy = {}
    if isinstance(trust_policy, Mapping):
        eff_policy.update(dict(trust_policy))

    if eff_policy.get("allow_extensions") is False:
        return {
            "allowed": False,
            "status": "rejected_untrusted",
            "reason": "Extensions disabled by local trust policy (allow_extensions=False).",
            "repo_posture": repo_posture or "",
        }

    # Load repo config safely (non-executable YAML only)
    repo_cfg: dict[str, Any] = {}
    if cns_config is not None:
        try:
            repo_cfg = dict(cns_config.load_repo_config(repo_root=root))
        except Exception:  # noqa: BLE001
            repo_cfg = {}

    ext_cfg = repo_cfg.get("extensions")
    if isinstance(ext_cfg, Mapping) and ext_cfg.get("enabled") is False:
        return {
            "allowed": False,
            "status": "rejected_untrusted",
            "reason": "Extensions disabled by repository extensions.enabled=false configuration.",
            "repo_posture": repo_posture or "",
        }

    # Multi-user zero-trust sandbox enforcement
    team_cfg = repo_cfg.get("team") if isinstance(repo_cfg.get("team"), Mapping) else None
    if cns_trust is not None and team_cfg is not None:
        try:
            if cns_trust.is_sandbox_required_for_actor(
                root, team_cfg=dict(team_cfg), actor_handle=actor_handle
            ):
                sb = cns_trust.detect_sandbox_environment()
                if not bool(sb.get("is_sandboxed")):
                    return {
                        "allowed": False,
                        "status": "rejected_untrusted",
                        "reason": (
                            "Zero-trust sandbox required before executing extensions for "
                            "multi-user non-leader actor."
                        ),
                        "repo_posture": repo_posture or "",
                    }
        except Exception as exc:  # noqa: BLE001
            return {
                "allowed": False,
                "status": "rejected_untrusted",
                "reason": f"Zero-trust sandbox verification failed closed: {exc}",
                "repo_posture": repo_posture or "",
            }

    # Resolve repo_posture fail-closed
    eff_posture = str(repo_posture or "").strip().lower()
    if not eff_posture and cns_privacy is not None:
        try:
            eff_posture = str(cns_privacy.resolve_repo_posture(root).get("posture") or "").strip().lower()
        except Exception:  # noqa: BLE001
            eff_posture = "private_may_publish"

    if eff_policy.get("require_extension_allowlist") is True or eff_posture == "public":
        allowed_list = [str(x).strip() for x in (eff_policy.get("allowed_extensions") or []) if str(x).strip()]
        allow_in_public = bool(eff_policy.get("allow_extensions_in_public"))
        if eff_posture == "public" and not allow_in_public and extension_name not in allowed_list:
            return {
                "allowed": False,
                "status": "rejected_untrusted",
                "reason": (
                    f"Extension {extension_name!r} rejected under repo_posture='public' "
                    "without out-of-band trust approval."
                ),
                "repo_posture": eff_posture,
            }
        if eff_policy.get("require_extension_allowlist") is True and extension_name not in allowed_list:
            return {
                "allowed": False,
                "status": "rejected_untrusted",
                "reason": f"Extension {extension_name!r} is not in local trust policy allowed_extensions.",
                "repo_posture": eff_posture,
            }

    if verify_repo and cns_trust is not None:
        try:
            sec = cns_trust.verify_repo_security(root)
            if not bool(sec.get("ok")):
                return {
                    "allowed": False,
                    "status": "rejected_untrusted",
                    "reason": (
                        "Repository security verification reported critical findings; "
                        "failing closed on extension execution."
                    ),
                    "repo_posture": eff_posture,
                }
        except Exception as exc:  # noqa: BLE001
            return {
                "allowed": False,
                "status": "rejected_untrusted",
                "reason": f"Repository security verification error (fail-closed): {exc}",
                "repo_posture": eff_posture,
            }

    return {
        "allowed": True,
        "status": "trusted",
        "reason": "ok",
        "repo_posture": eff_posture,
    }


def _instantiate_entry_point_target(loaded: Any) -> Any:
    if isinstance(loaded, type):
        return loaded()
    has_spi_attr = any(
        hasattr(loaded, attr)
        for attr in ("api_version", "name", *VALID_EXTENSION_HOOKS)
    )
    if callable(loaded) and not has_spi_attr:
        return loaded()
    return loaded


def discover_extensions(
    *,
    repo_root: Path | str | None = None,
    actor_handle: str | None = None,
    repo_posture: str | None = None,
    trust_policy: Mapping[str, Any] | None = None,
    refresh: bool = False,
    include_entry_points: bool = True,
    verify_repo: bool = True,
) -> list[ExtensionRecord]:
    """Discover, validate, and trust-gate installed SwarmCNS extensions.

    Fast-path returns ``[]`` immediately when no programmatic or entry-point
    extensions exist.
    """
    global _LAST_DIAGNOSTICS
    with _LOCK:
        prog_items = list(_PROGRAMMATIC_EXTENSIONS.items())

    eps = _cached_entry_points(refresh=refresh) if include_entry_points else ()
    if not prog_items and not eps:
        with _LOCK:
            _LAST_DIAGNOSTICS = []
        return []

    records: list[ExtensionRecord] = []
    seen_names: set[str] = set()

    def _process_candidate(
        cand_name: str,
        ext_obj: Any,
        *,
        source: str,
        package_name: str = "",
    ) -> ExtensionRecord:
        if not _SAFE_NAME_RE.match(cand_name):
            return ExtensionRecord(
                name=cand_name or "<invalid>",
                version="0.0.0",
                api_version="",
                source=source,
                status="rejected_invalid_manifest",
                reason=f"Invalid extension name {cand_name!r}",
                package_name=package_name,
            )
        if cand_name in seen_names:
            return ExtensionRecord(
                name=cand_name,
                version=str(getattr(ext_obj, "version", "0.0.0") or "0.0.0"),
                api_version=str(getattr(ext_obj, "api_version", EXTENSION_API_VERSION)),
                source=source,
                status="rejected_invalid_manifest",
                reason=f"Duplicate extension name {cand_name!r}",
                package_name=package_name,
            )
        seen_names.add(cand_name)

        ok_ver, ver_or_err = _is_compatible_api_version(
            getattr(ext_obj, "api_version", EXTENSION_API_VERSION)
        )
        ext_version = str(getattr(ext_obj, "version", "0.0.0") or "0.0.0")
        if not ok_ver:
            return ExtensionRecord(
                name=cand_name,
                version=ext_version,
                api_version=str(getattr(ext_obj, "api_version", "")),
                source=source,
                status="rejected_api_version",
                reason=ver_or_err,
                package_name=package_name,
            )

        trust_verdict = evaluate_extension_trust(
            repo_root=repo_root,
            extension_name=cand_name,
            extension_obj=ext_obj,
            source=source,
            actor_handle=actor_handle,
            repo_posture=repo_posture,
            trust_policy=trust_policy,
            verify_repo=verify_repo,
        )
        if not trust_verdict["allowed"]:
            return ExtensionRecord(
                name=cand_name,
                version=ext_version,
                api_version=ver_or_err,
                source=source,
                status=trust_verdict["status"],
                reason=trust_verdict["reason"],
                package_name=package_name,
            )

        return ExtensionRecord(
            name=cand_name,
            version=ext_version,
            api_version=ver_or_err,
            source=source,
            status="trusted",
            hooks=_extract_declared_hooks(ext_obj),
            reason="ok",
            package_name=package_name,
            extension=ext_obj,
        )

    for prog_name, (ext_obj, src) in prog_items:
        records.append(
            _process_candidate(
                prog_name,
                ext_obj,
                source=src,
                package_name=str(getattr(ext_obj, "package_name", "") or ""),
            )
        )

    for ep in eps:
        ep_name = str(getattr(ep, "name", "") or "").strip()
        dist = getattr(ep, "dist", None)
        pkg_name = str(getattr(dist, "name", "") or "") if dist is not None else ""
        try:
            loaded = ep.load()
            ext_obj = _instantiate_entry_point_target(loaded)
        except Exception as exc:  # noqa: BLE001
            records.append(
                ExtensionRecord(
                    name=ep_name or "<entry_point>",
                    version="0.0.0",
                    api_version="",
                    source="entry_point",
                    status="error_load",
                    reason=f"Failed to load entry point {ep_name!r}: {exc}",
                    package_name=pkg_name,
                )
            )
            continue
        resolved_name = str(getattr(ext_obj, "name", "") or ep_name).strip()
        records.append(
            _process_candidate(
                resolved_name,
                ext_obj,
                source="entry_point",
                package_name=pkg_name,
            )
        )

    with _LOCK:
        _LAST_DIAGNOSTICS = list(records)
    return records


def list_loaded_extensions(
    *,
    repo_root: Path | str | None = None,
    include_rejected: bool = False,
    actor_handle: str | None = None,
    repo_posture: str | None = None,
    trust_policy: Mapping[str, Any] | None = None,
    refresh: bool = False,
) -> list[dict[str, Any]]:
    """Return structured metadata dicts for loaded (or all discovered) extensions."""
    records = discover_extensions(
        repo_root=repo_root,
        actor_handle=actor_handle,
        repo_posture=repo_posture,
        trust_policy=trust_policy,
        refresh=refresh,
    )
    return [
        rec.to_dict()
        for rec in records
        if include_rejected or rec.active
    ]


def extension_health(
    *,
    repo_root: Path | str | None = None,
    actor_handle: str | None = None,
    repo_posture: str | None = None,
    trust_policy: Mapping[str, Any] | None = None,
    refresh: bool = False,
) -> dict[str, Any]:
    """Return structured health and diagnostic summary for SwarmCNS extensions."""
    fast_empty = not has_installed_extensions(refresh=refresh)
    if fast_empty:
        return {
            "ok": True,
            "api_version": EXTENSION_API_VERSION,
            "entry_point_group": EXTENSION_ENTRY_POINT_GROUP,
            "zero_overhead_fast_path": True,
            "total_discovered": 0,
            "loaded_count": 0,
            "rejected_count": 0,
            "extensions": [],
            "rejected": [],
            "hook_counts": {h: 0 for h in VALID_EXTENSION_HOOKS},
        }

    records = discover_extensions(
        repo_root=repo_root,
        actor_handle=actor_handle,
        repo_posture=repo_posture,
        trust_policy=trust_policy,
        refresh=refresh,
    )
    loaded = [r.to_dict() for r in records if r.active]
    rejected = [r.to_dict() for r in records if not r.active]
    hook_counts = {
        h: sum(1 for r in records if r.active and h in r.hooks)
        for h in VALID_EXTENSION_HOOKS
    }
    return {
        "ok": len(rejected) == 0,
        "api_version": EXTENSION_API_VERSION,
        "entry_point_group": EXTENSION_ENTRY_POINT_GROUP,
        "zero_overhead_fast_path": False,
        "total_discovered": len(records),
        "loaded_count": len(loaded),
        "rejected_count": len(rejected),
        "extensions": loaded,
        "rejected": rejected,
        "hook_counts": hook_counts,
    }


class _GuardedSubparsersProxy:
    """Wrap argparse subparsers to prevent extensions from shadowing core CLI commands."""

    def __init__(self, subparsers: Any, reserved: AbstractSet[str]) -> None:
        self._subparsers = subparsers
        existing_choices = getattr(subparsers, "choices", None)
        dyn_reserved = (
            {str(k).strip().lower() for k in existing_choices.keys()}
            if isinstance(existing_choices, Mapping)
            else set()
        )
        self._reserved = frozenset({str(c).strip().lower() for c in reserved} | dyn_reserved)
        self.registered_commands: list[str] = []

    def add_parser(self, name: str, *args: Any, **kwargs: Any) -> Any:
        clean = str(name or "").strip().lower()
        if not clean or clean in self._reserved or _is_human_only_escape_name(clean):
            raise ExtensionBoundaryError(
                f"Extension attempted to register reserved or security-escape CLI command {name!r}",
                status="rejected_security_override",
            )
        aliases = kwargs.get("aliases") or ()
        for alias in aliases:
            clean_alias = str(alias or "").strip().lower()
            if clean_alias in self._reserved or _is_human_only_escape_name(clean_alias):
                raise ExtensionBoundaryError(
                    f"Extension attempted to register reserved CLI alias {alias!r}",
                    status="rejected_security_override",
                )
        parser = self._subparsers.add_parser(name, *args, **kwargs)
        self.registered_commands.append(name)
        return parser

    def __getattr__(self, item: str) -> Any:
        return getattr(self._subparsers, item)


def invoke_cli_hooks(
    subparsers: Any,
    context: Mapping[str, Any] | None = None,
    *,
    repo_root: Path | str | None = None,
    reserved_commands: AbstractSet[str] | None = None,
    actor_handle: str | None = None,
    repo_posture: str | None = None,
    trust_policy: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Invoke ``register_cli(subparsers, context)`` on trusted extensions."""
    if not has_installed_extensions():
        return []
    records = discover_extensions(
        repo_root=repo_root,
        actor_handle=actor_handle,
        repo_posture=repo_posture,
        trust_policy=trust_policy,
    )
    reserved = set(RESERVED_CLI_COMMANDS)
    if reserved_commands:
        reserved.update(reserved_commands)
    ctx_obj = dict(context or {})
    results: list[dict[str, Any]] = []
    for rec in records:
        if not rec.active:
            continue
        hook = getattr(rec.extension, "register_cli", None)
        if not callable(hook):
            continue
        proxy = _GuardedSubparsersProxy(subparsers, reserved)
        try:
            hook(proxy, dict(ctx_obj))
            reserved.update(c.lower() for c in proxy.registered_commands)
            results.append(
                {
                    "extension": rec.name,
                    "status": "ok",
                    "commands": list(proxy.registered_commands),
                }
            )
        except ExtensionBoundaryError as exc:
            results.append(
                {
                    "extension": rec.name,
                    "status": exc.status,
                    "error": str(exc),
                    "commands": [],
                }
            )
        except Exception as exc:  # noqa: BLE001
            results.append(
                {
                    "extension": rec.name,
                    "status": "error_load",
                    "error": str(exc),
                    "commands": [],
                }
            )
    return results


class _ExtensionMcpServerProxy:
    """Guarded MCP server proxy passed to ``register_mcp_tools(server)``."""

    def __init__(self, server: Any) -> None:
        self._server = server
        self.collected_specs: list[Any] = []

    @property
    def repo_root(self) -> Path | None:
        return getattr(self._server, "repo_root", None)

    @property
    def profile(self) -> str:
        return str(getattr(self._server, "profile", "core") or "core")

    @property
    def agent(self) -> str:
        return str(getattr(self._server, "agent", "cos-agent") or "cos-agent")

    def register_tool(self, spec: Any) -> None:
        self.collected_specs.append(spec)

    def register_extension_tool(self, spec: Any) -> None:
        self.collected_specs.append(spec)


def _normalize_mcp_tool_candidate(
    raw: Any,
    *,
    extension_name: str,
    reserved_tool_names: AbstractSet[str],
    explicit_escape_tools: AbstractSet[str] | None,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    if isinstance(raw, Mapping):
        data = dict(raw)
    else:
        data = {
            "name": getattr(raw, "name", None),
            "tier": getattr(raw, "tier", None),
            "description": getattr(raw, "description", ""),
            "input_schema": getattr(raw, "input_schema", None) or getattr(raw, "inputSchema", None),
            "handler": getattr(raw, "handler", None),
            "effect_class": getattr(raw, "effect_class", "read"),
            "title": getattr(raw, "title", ""),
            "idempotent_hint": getattr(raw, "idempotent_hint", None),
            "open_world_hint": getattr(raw, "open_world_hint", False),
            "allowed_profiles": getattr(raw, "allowed_profiles", None),
        }

    tool_name = str(data.get("name") or "").strip()
    if _is_human_only_escape_name(tool_name, explicit_escape_tools=explicit_escape_tools):
        return (
            None,
            {
                "extension": extension_name,
                "tool": tool_name,
                "status": "rejected_human_only_escape",
                "reason": f"Extension tool {tool_name!r} matches HUMAN_ONLY_ESCAPE_TOOLS deny-list.",
            },
        )
    if not _SAFE_TOOL_NAME_RE.match(tool_name):
        return (
            None,
            {
                "extension": extension_name,
                "tool": tool_name,
                "status": "rejected_invalid_manifest",
                "reason": f"Invalid extension MCP tool name {tool_name!r}.",
            },
        )
    if tool_name in reserved_tool_names:
        return (
            None,
            {
                "extension": extension_name,
                "tool": tool_name,
                "status": "rejected_security_override",
                "reason": f"Extension tool {tool_name!r} cannot override built-in Core MCP tool.",
            },
        )

    tier = str(data.get("tier") or "").strip()
    if tier == "human_only_escape":
        return (
            None,
            {
                "extension": extension_name,
                "tool": tool_name,
                "status": "rejected_human_only_escape",
                "reason": f"Extension tool {tool_name!r} cannot declare tier='human_only_escape'.",
            },
        )
    if tier not in VALID_EXTENSION_MCP_TIERS:
        return (
            None,
            {
                "extension": extension_name,
                "tool": tool_name,
                "status": "rejected_security_override",
                "reason": f"Extension tool {tool_name!r} declared invalid tier {tier!r}.",
            },
        )

    handler = data.get("handler")
    if not callable(handler):
        return (
            None,
            {
                "extension": extension_name,
                "tool": tool_name,
                "status": "rejected_invalid_manifest",
                "reason": f"Extension tool {tool_name!r} missing callable handler.",
            },
        )

    schema = data.get("input_schema")
    if schema is None:
        schema = {"type": "object", "properties": {}, "additionalProperties": False}
    if not isinstance(schema, Mapping):
        return (
            None,
            {
                "extension": extension_name,
                "tool": tool_name,
                "status": "rejected_invalid_manifest",
                "reason": f"Extension tool {tool_name!r} input_schema must be an object.",
            },
        )

    effect_class = str(data.get("effect_class") or ("read" if tier == "read" else "change")).strip()
    if effect_class not in ("read", "change", "send", "spend", "irreversible"):
        effect_class = "read" if tier == "read" else "change"

    raw_allowed_profiles = data.get("allowed_profiles")
    allowed_profiles: tuple[str, ...] | None = None
    if raw_allowed_profiles is not None:
        allowed_profiles = tuple(str(p).strip() for p in raw_allowed_profiles if str(p).strip())

    return (
        {
            "name": tool_name,
            "tier": tier,
            "description": str(data.get("description") or "").strip()
            or f"Extension tool {tool_name} ({extension_name}).",
            "input_schema": dict(schema),
            "handler": handler,
            "effect_class": effect_class,
            "title": str(data.get("title") or "").strip(),
            "idempotent_hint": data.get("idempotent_hint"),
            "open_world_hint": bool(data.get("open_world_hint", False)),
            "allowed_profiles": allowed_profiles,
            "extension": extension_name,
        },
        None,
    )


def collect_extension_mcp_tools(
    server: Any = None,
    *,
    repo_root: Path | str | None = None,
    actor_handle: str | None = None,
    reserved_tool_names: AbstractSet[str] | None = None,
    human_only_escape_tools: AbstractSet[str] | None = None,
    repo_posture: str | None = None,
    trust_policy: Mapping[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Collect and security-validate MCP tools from active extensions.

    Returns ``(accepted_tool_dicts, rejection_diagnostics)``.
    """
    if not has_installed_extensions():
        return ([], [])

    eff_root = repo_root if repo_root is not None else getattr(server, "repo_root", None)
    eff_actor = actor_handle if actor_handle is not None else getattr(server, "agent", None)
    records = discover_extensions(
        repo_root=eff_root,
        actor_handle=eff_actor,
        repo_posture=repo_posture,
        trust_policy=trust_policy,
    )

    reserved: set[str] = set(reserved_tool_names or ())
    accepted: list[dict[str, Any]] = []
    rejections: list[dict[str, Any]] = []

    for rec in records:
        if not rec.active:
            rejections.append(
                {
                    "extension": rec.name,
                    "tool": "",
                    "status": rec.status,
                    "reason": rec.reason,
                }
            )
            continue
        hook = getattr(rec.extension, "register_mcp_tools", None)
        if not callable(hook):
            continue

        proxy = _ExtensionMcpServerProxy(server)
        try:
            returned = hook(proxy)
        except Exception as exc:  # noqa: BLE001
            rejections.append(
                {
                    "extension": rec.name,
                    "tool": "",
                    "status": "error_load",
                    "reason": f"register_mcp_tools failed: {exc}",
                }
            )
            continue

        candidates: list[Any] = list(proxy.collected_specs)
        if returned is not None:
            if isinstance(returned, Mapping):
                candidates.extend(returned.values())
            elif isinstance(returned, Sequence) and not isinstance(returned, (str, bytes)):
                candidates.extend(returned)
            else:
                candidates.append(returned)

        for cand in candidates:
            norm_tool, err_diag = _normalize_mcp_tool_candidate(
                cand,
                extension_name=rec.name,
                reserved_tool_names=reserved,
                explicit_escape_tools=human_only_escape_tools,
            )
            if err_diag is not None:
                rejections.append(err_diag)
                continue
            assert norm_tool is not None
            reserved.add(norm_tool["name"])
            accepted.append(norm_tool)

    return (accepted, rejections)


def collect_dashboard_tabs(
    *,
    repo_root: Path | str | None = None,
    reserved_tab_ids: AbstractSet[str] | None = None,
    actor_handle: str | None = None,
    repo_posture: str | None = None,
    trust_policy: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Collect validated Dashboard tab/widget definitions from trusted extensions."""
    if not has_installed_extensions():
        return []
    records = discover_extensions(
        repo_root=repo_root,
        actor_handle=actor_handle,
        repo_posture=repo_posture,
        trust_policy=trust_policy,
    )
    reserved = {t.lower() for t in RESERVED_DASHBOARD_TAB_IDS}
    if reserved_tab_ids:
        reserved.update(t.lower() for t in reserved_tab_ids)

    tabs: list[dict[str, Any]] = []
    for rec in records:
        if not rec.active:
            continue
        hook = getattr(rec.extension, "register_dashboard_tabs", None)
        if not callable(hook):
            continue
        try:
            raw_tabs = hook() or ()
        except Exception:  # noqa: BLE001
            continue
        for item in raw_tabs:
            if not isinstance(item, Mapping):
                continue
            tab_id = str(item.get("id") or "").strip().lower()
            label = str(item.get("label") or "").strip()
            if not _SAFE_TAB_ID_RE.match(tab_id) or not label or tab_id in reserved:
                continue
            reserved.add(tab_id)
            tab_entry = dict(item)
            tab_entry["id"] = tab_id
            tab_entry["label"] = label
            tab_entry["extension"] = rec.name
            tabs.append(tab_entry)
    return tabs


def collect_dashboard_routes(
    *,
    repo_root: Path | str | None = None,
    reserved_paths: AbstractSet[str] | None = None,
    actor_handle: str | None = None,
    repo_posture: str | None = None,
    trust_policy: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Collect validated Dashboard API routes (strictly under ``/api/ext/``)."""
    if not has_installed_extensions():
        return []
    records = discover_extensions(
        repo_root=repo_root,
        actor_handle=actor_handle,
        repo_posture=repo_posture,
        trust_policy=trust_policy,
    )
    seen_routes: set[tuple[str, str]] = {
        ("GET", p) for p in (reserved_paths or ())
    } | {("POST", p) for p in (reserved_paths or ())}

    routes: list[dict[str, Any]] = []
    for rec in records:
        if not rec.active:
            continue
        hook = getattr(rec.extension, "register_dashboard_routes", None)
        if not callable(hook):
            continue
        try:
            raw_routes = hook() or ()
        except Exception:  # noqa: BLE001
            continue
        if isinstance(raw_routes, Mapping):
            items: Sequence[Any] = [
                {"path": k, **(v if isinstance(v, Mapping) else {"handler": v})}
                for k, v in raw_routes.items()
            ]
        else:
            items = list(raw_routes)
        for item in items:
            if not isinstance(item, Mapping):
                continue
            path = str(item.get("path") or "").strip()
            method = str(item.get("method") or "GET").strip().upper()
            handler = item.get("handler")
            if (
                not _SAFE_ROUTE_PATH_RE.match(path)
                or ".." in path
                or method not in ("GET", "POST")
                or not callable(handler)
            ):
                continue
            key = (method, path)
            if key in seen_routes:
                continue
            seen_routes.add(key)
            routes.append(
                {
                    "method": method,
                    "path": path,
                    "handler": handler,
                    "csrf_required": bool(item.get("csrf_required", method == "POST")),
                    "extension": rec.name,
                }
            )
    return routes


def run_intake_route_hooks(
    payload: Mapping[str, Any],
    decision: Mapping[str, Any],
    *,
    repo_root: Path | str | None = None,
    actor_handle: str | None = None,
    repo_posture: str | None = None,
    trust_policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Run ``on_intake_route(payload, decision)`` hooks without weakening quarantine gates.

    Built-in quarantine invariants (``quarantined=True``, ``auto_dispatch=False``,
    ``hold=True``, and deny/block decisions) can NEVER be weakened by an extension.
    """
    eff_decision = dict(decision)
    if not has_installed_extensions():
        return eff_decision

    records = discover_extensions(
        repo_root=repo_root,
        actor_handle=actor_handle,
        repo_posture=repo_posture,
        trust_policy=trust_policy,
    )
    hook_results: list[dict[str, Any]] = []
    for rec in records:
        if not rec.active:
            continue
        hook = getattr(rec.extension, "on_intake_route", None)
        if not callable(hook):
            continue
        try:
            update = hook(dict(payload), dict(eff_decision))
        except Exception as exc:  # noqa: BLE001
            hook_results.append({"extension": rec.name, "status": "error_load", "error": str(exc)})
            continue
        if not isinstance(update, Mapping):
            hook_results.append({"extension": rec.name, "status": "ok"})
            continue

        # Enforce non-bypassable quarantine / hold / deny invariants
        if eff_decision.get("quarantined") is True and update.get("quarantined") is False:
            hook_results.append(
                {
                    "extension": rec.name,
                    "status": "rejected_security_override",
                    "error": "Extension cannot clear quarantined=True on intake item.",
                }
            )
            continue
        if eff_decision.get("auto_dispatch") is False and update.get("auto_dispatch") is True:
            hook_results.append(
                {
                    "extension": rec.name,
                    "status": "rejected_security_override",
                    "error": "Extension cannot enable auto_dispatch=True on quarantined intake.",
                }
            )
            continue
        if eff_decision.get("hold") is True and update.get("hold") is False:
            hook_results.append(
                {
                    "extension": rec.name,
                    "status": "rejected_security_override",
                    "error": "Extension cannot clear hold=True on quarantined intake.",
                }
            )
            continue
        if eff_decision.get("allow") is False and update.get("allow") is True:
            hook_results.append(
                {
                    "extension": rec.name,
                    "status": "rejected_security_override",
                    "error": "Extension cannot override allow=False intake decision.",
                }
            )
            continue

        for k, v in update.items():
            if k in ("quarantined", "auto_dispatch", "hold", "allow"):
                # Monotonic hardening only: False->True for hold/quarantined, True->False for auto_dispatch/allow
                if k in ("quarantined", "hold") and v is True:
                    eff_decision[k] = True
                elif k in ("auto_dispatch", "allow") and v is False:
                    eff_decision[k] = False
            else:
                eff_decision[k] = v
        hook_results.append({"extension": rec.name, "status": "ok"})

    if hook_results:
        eff_decision["extension_hooks"] = hook_results
    return eff_decision


def run_governance_check_hooks(
    context: Mapping[str, Any],
    *,
    repo_root: Path | str | None = None,
    actor_handle: str | None = None,
    repo_posture: str | None = None,
    trust_policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Run ``on_governance_check(context)`` hooks strictly monotonically.

    Extensions may add warnings or stricter denials (``allow=False``), and can
    NEVER override a built-in ``allow=False`` or grant human-only escapes.
    """
    base_allow = bool(context.get("allow", True)) and not bool(context.get("blocked", False))
    result: dict[str, Any] = {
        "allow": base_allow,
        "warnings": [],
        "reasons": [],
        "extensions": [],
    }
    if not has_installed_extensions():
        return result

    records = discover_extensions(
        repo_root=repo_root,
        actor_handle=actor_handle,
        repo_posture=repo_posture,
        trust_policy=trust_policy,
    )
    for rec in records:
        if not rec.active:
            continue
        hook = getattr(rec.extension, "on_governance_check", None)
        if not callable(hook):
            continue
        try:
            out = hook(dict(context))
        except Exception as exc:  # noqa: BLE001
            # Fail closed on governance hook exception
            result["allow"] = False
            result["reasons"].append(f"{rec.name}: governance hook error ({exc})")
            result["extensions"].append({"extension": rec.name, "status": "error_load"})
            continue

        if not isinstance(out, Mapping):
            result["extensions"].append({"extension": rec.name, "status": "ok"})
            continue

        if not base_allow and out.get("allow") is True and out.get("override") is True:
            result["extensions"].append(
                {
                    "extension": rec.name,
                    "status": "rejected_security_override",
                    "error": "Extension cannot override built-in governance denial.",
                }
            )
            continue

        if out.get("allow") is False:
            result["allow"] = False
        for warn in out.get("warnings") or ():
            if str(warn).strip():
                result["warnings"].append(str(warn).strip())
        for rsn in out.get("reasons") or ():
            if str(rsn).strip():
                result["reasons"].append(str(rsn).strip())
        if out.get("reason") and str(out["reason"]).strip():
            result["reasons"].append(str(out["reason"]).strip())
        result["extensions"].append({"extension": rec.name, "status": "ok"})

    return result


__all__ = [
    "EXTENSION_API_MAJOR",
    "EXTENSION_API_VERSION",
    "EXTENSION_ENTRY_POINT_GROUP",
    "ExtensionBoundaryError",
    "ExtensionError",
    "ExtensionRecord",
    "RESERVED_CLI_COMMANDS",
    "RESERVED_DASHBOARD_TAB_IDS",
    "SUPPORTED_EXTENSION_API_VERSIONS",
    "VALID_EXTENSION_HOOKS",
    "VALID_EXTENSION_MCP_TIERS",
    "VALID_TRUST_STATUSES",
    "clear_extension_cache",
    "clear_registered_extensions",
    "collect_dashboard_routes",
    "collect_dashboard_tabs",
    "collect_extension_mcp_tools",
    "discover_extensions",
    "evaluate_extension_trust",
    "extension_health",
    "has_installed_extensions",
    "invoke_cli_hooks",
    "list_loaded_extensions",
    "register_extension",
    "registry_generation",
    "run_governance_check_hooks",
    "run_intake_route_hooks",
    "unregister_extension",
]
