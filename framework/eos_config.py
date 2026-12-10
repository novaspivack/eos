"""Repository configuration for the standalone EOS framework (loaded by epic.py)."""

from __future__ import annotations

import getpass
import hashlib
import json
import math
import os
import re
import subprocess
import threading
import warnings
from pathlib import Path
from typing import Any

import yaml

_YAML_SAFE_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def yaml_safe_load(stream: Any) -> Any:
    """Load YAML via libyaml CSafeLoader when available, falling back to SafeLoader."""
    return yaml.load(stream, Loader=_YAML_SAFE_LOADER)

_CONFIG: dict[str, Any] | None = None
_TOOL_DIR = Path(__file__).resolve().parent
DEFAULT_CONFIG_PATH = _TOOL_DIR / "eos_repo_config.yaml"
DEFAULT_LOCAL_STREAMS_PATH = _TOOL_DIR / "eos_local_streams.yaml"
FOOTERS_DIR = _TOOL_DIR / "footers"

# Environment variables carry a EXAMPLE_ prefix so a variable exported for UPSTREAM's own
# EOS tool (which reads EOS_WORKTREE_GUARD and EOS_VALIDATE_WORKTREE_CHECK) can never
# change this copy's behaviour, and nothing set for this copy can change UPSTREAM's.
# Repository-local namespace keeps a shared core isolated across installations.
_prefix_file = _TOOL_DIR / "ENV_PREFIX"
_ENV_PREFIX = _prefix_file.read_text().strip() if _prefix_file.exists() else "EXAMPLE"
if not re.fullmatch(r"[A-Z][A-Z0-9_]*", _ENV_PREFIX):
    raise ValueError("invalid EOS environment prefix")
CONFIG_ENV_VAR = f"{_ENV_PREFIX}_EOS_CONFIG"
WORKTREE_GUARD_ENV_VAR = f"{_ENV_PREFIX}_EOS_WORKTREE_GUARD"
VALIDATE_WORKTREE_CHECK_ENV_VAR = f"{_ENV_PREFIX}_EOS_VALIDATE_WORKTREE_CHECK"


class EosConfigError(Exception):
    """The repo config is missing or does not set something the tool needs."""


def config_path() -> Path:
    env = os.environ.get(CONFIG_ENV_VAR, "").strip()
    if env:
        return Path(env).expanduser().resolve()
    return DEFAULT_CONFIG_PATH


def load_config() -> dict[str, Any]:
    global _CONFIG
    if _CONFIG is not None:
        return _CONFIG
    path = config_path()
    if not path.is_file():
        raise EosConfigError(
            f"EOS repo config not found at {path} "
            f"({'set by ' + CONFIG_ENV_VAR if os.environ.get(CONFIG_ENV_VAR, '').strip() else 'default path'}). "
            f"Restore {DEFAULT_CONFIG_PATH} or point {CONFIG_ENV_VAR} at an existing config file."
        )
    with path.open(encoding="utf-8") as fh:
        loaded = yaml_safe_load(fh)
    if not isinstance(loaded, dict):
        raise EosConfigError(f"EOS repo config {path} must be a YAML mapping, got {type(loaded).__name__}")
    _CONFIG = loaded
    return _CONFIG


def load_repo_config(path: Path | None = None, *, repo_root: Path | None = None) -> dict[str, Any]:
    """Load a specific repository's eos_repo_config.yaml without mutating the global cache."""
    cand = path
    if cand is None and repo_root is not None:
        p1 = Path(repo_root) / "eos" / "eos_repo_config.yaml"
        p2 = Path(repo_root) / "framework" / "eos_repo_config.yaml"
        cand = p1 if p1.is_file() else (p2 if p2.is_file() else None)
    if cand is None or not Path(cand).is_file():
        return {}
    try:
        with Path(cand).open(encoding="utf-8") as fh:
            loaded = yaml_safe_load(fh)
        return loaded if isinstance(loaded, dict) else {}
    except Exception:
        return {}


def epic_id_re() -> re.Pattern[str]:
    cfg = load_config().get("epic_id") or {}
    pat = cfg.get("pattern") or r"^EPIC_\d+_[A-Z0-9]{3}$"
    return re.compile(pat)


CORE_STAGES: tuple[str, ...] = (
    "S1", "S2", "S3", "S4", "S5", "S6", "S7",
    "X", "Z", "D", "COND", "BUG", "INB", "KFL", "DEC", "PAP", "CRM", "IDE", "WCH", "NOT",
)
CORE_LEDGER_STAGES: frozenset[str] = frozenset({"PAP", "CRM", "IDE", "WCH", "NOT"})
_STAGE_TOKEN_RE = re.compile(r"^[A-Z][A-Z0-9]{1,7}$")
_TYPED_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2})?$")

V19_CARD_SCHEMA: dict[str, str] = {
    "supersedes": "list[str]",
    "supports": "list[str]",
    "derives_from": "list[str]",
    "refutes": "list[str]",
    "contradicts": "list[str]",
    "governs": "list[str]",
    "knowledge_kind": "str",
    "valid_until": "date",
    "ttl_days": "int",
    "depends_on_repo": "list[str]",
    "schedule": "str",
    "depends_on_decision": "list[str]",
    "awaiting_decision": "str",
    "decision_domains": "list[str]",
    "source_visibility": "str",
    "triage_classification": "str",
    "ship_notify_pending": "bool",
    "promoted_from": "str",
    "superseded_by": "list[str]",
}
V19_CARD_OPTIONAL_KEYS: tuple[str, ...] = tuple(V19_CARD_SCHEMA.keys())


def stage_regex_fragment(extra_stages: tuple[str, ...] = ()) -> str:
    """Return the regex alternation fragment for core + optional module stage prefixes."""
    base = [r"S[1-9][0-9]*", "X", "Z", "D", "COND", "BUG", "INB", "KFL", "DEC", "PAP", "CRM", "IDE", "WCH", "NOT"]
    seen = set(base) | set(CORE_STAGES)
    for st in extra_stages:
        clean = str(st or "").strip().upper()
        if clean and clean not in seen and _STAGE_TOKEN_RE.fullmatch(clean):
            seen.add(clean)
            base.append(re.escape(clean))
    return "|".join(base)


def card_id_re(*, repo_root: Path | None = None, config: dict[str, Any] | None = None, include_modules: bool = True) -> re.Pattern[str]:
    extra = module_extra_stages(repo_root=repo_root, config=config) if include_modules else ()
    frag = stage_regex_fragment(extra)
    return re.compile(rf"^(?:{frag})-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*$")


def moved_to_re(*, repo_root: Path | None = None, config: dict[str, Any] | None = None, include_modules: bool = True) -> re.Pattern[str]:
    epic_part = r"EPIC_\d+_[A-Z0-9]{3}"
    extra: tuple[str, ...] = ()
    if include_modules:
        try:
            extra = module_extra_stages(repo_root=repo_root, config=config)
        except EosConfigError:
            extra = ()
    frag = stage_regex_fragment(extra)
    card = rf"(?:{frag})-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*"
    return re.compile(rf"^({epic_part})/({card})$")


def worktree_enabled() -> bool:
    wt = load_config().get("worktree") or {}
    return bool(wt.get("enabled", True))


def worktree_validate() -> bool:
    val = load_config().get("validate") or {}
    if not worktree_enabled():
        return False
    return bool(val.get("worktree_check", True))


def load_worktree_config(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Parse optional ``worktree:`` configuration block with safe defaults."""
    defaults: dict[str, Any] = {
        "enabled": True,
        "root": None,
        "branch_prefix": "eos",
        "default_target": None,
        "squash_merge_check": True,
        "max_worktrees": 40,
        "stale_dirty_hours": 24.0,
    }
    if cfg is None:
        try:
            cfg = load_config()
        except EosConfigError:
            cfg = {}
    if not isinstance(cfg, dict):
        return defaults
    raw = cfg.get("worktree")
    if not isinstance(raw, dict) or not raw:
        return defaults

    out = dict(defaults)
    if "enabled" in raw and raw["enabled"] is not None:
        coerced = _coerce_opt_bool(raw["enabled"])
        if coerced is not None:
            out["enabled"] = coerced
    if "root" in raw and raw["root"] is not None:
        r_str = str(raw["root"]).strip()
        out["root"] = r_str or None
    if "branch_prefix" in raw and raw["branch_prefix"] is not None:
        bp = str(raw["branch_prefix"]).strip().strip("/")
        if bp:
            out["branch_prefix"] = bp
    if "default_target" in raw and raw["default_target"] is not None:
        dt = str(raw["default_target"]).strip()
        out["default_target"] = dt or None
    if "squash_merge_check" in raw and raw["squash_merge_check"] is not None:
        coerced_sq = _coerce_opt_bool(raw["squash_merge_check"])
        if coerced_sq is not None:
            out["squash_merge_check"] = coerced_sq
    if "max_worktrees" in raw and raw["max_worktrees"] is not None and not isinstance(raw["max_worktrees"], bool):
        try:
            mw = int(raw["max_worktrees"])
            if mw >= 1:
                out["max_worktrees"] = mw
        except (TypeError, ValueError):
            pass
    if "stale_dirty_hours" in raw and raw["stale_dirty_hours"] is not None and not isinstance(raw["stale_dirty_hours"], bool):
        try:
            sdh = float(raw["stale_dirty_hours"])
            if sdh > 0:
                out["stale_dirty_hours"] = sdh
        except (TypeError, ValueError):
            pass
    return out


def validate_worktree_config(cfg: dict[str, Any] | None) -> list[str]:
    """Validate optional ``worktree:`` block in ``eos_repo_config.yaml``."""
    if cfg is None:
        return []
    if not isinstance(cfg, dict):
        return ["Configuration must be a YAML mapping"]
    raw = cfg.get("worktree")
    if raw is None or raw == {}:
        return []
    if not isinstance(raw, dict):
        return ["worktree must be a mapping"]

    errors: list[str] = []
    known = {
        "enabled",
        "root",
        "branch_prefix",
        "default_target",
        "squash_merge_check",
        "max_worktrees",
        "stale_dirty_hours",
    }
    unknown = sorted(k for k in raw if str(k) not in known)
    if unknown:
        errors.append(f"worktree has unknown key(s): {', '.join(str(k) for k in unknown)}")
    for bk in ("enabled", "squash_merge_check"):
        if bk in raw and raw[bk] is not None and not isinstance(raw[bk], bool):
            errors.append(f"worktree.{bk} must be a boolean")
    if "root" in raw and raw["root"] is not None:
        if not isinstance(raw["root"], str):
            errors.append("worktree.root must be a string or null")
        else:
            r_s = raw["root"].strip()
            if r_s.startswith("~") or ".." in Path(r_s).parts:
                errors.append("worktree.root must not contain '..' or '~'")
    for sk in ("branch_prefix", "default_target"):
        if sk in raw and raw[sk] is not None and not isinstance(raw[sk], str):
            errors.append(f"worktree.{sk} must be a string or null")
    if "max_worktrees" in raw and raw["max_worktrees"] is not None:
        mv = raw["max_worktrees"]
        if isinstance(mv, bool) or not isinstance(mv, int) or mv < 1:
            errors.append("worktree.max_worktrees must be an integer >= 1")
    if "stale_dirty_hours" in raw and raw["stale_dirty_hours"] is not None:
        sv = raw["stale_dirty_hours"]
        if isinstance(sv, bool) or not isinstance(sv, (int, float)) or float(sv) <= 0:
            errors.append("worktree.stale_dirty_hours must be a positive number")
    return errors


def require_signed_commits(cfg: dict[str, Any] | None = None) -> bool:
    """Return True when ``security.require_signed_commits`` is enabled (default False)."""
    if not isinstance(cfg, dict):
        return False
    sec = cfg.get("security")
    if not isinstance(sec, dict):
        return False
    val = sec.get("require_signed_commits")
    if val is None:
        return False
    coerced = _coerce_opt_bool(val)
    return bool(coerced) if coerced is not None else False


def validate_security_config(cfg: dict[str, Any] | None) -> list[str]:
    """Validate optional ``security:`` block in ``eos_repo_config.yaml``."""
    if cfg is None or not isinstance(cfg, dict):
        return []
    raw = cfg.get("security")
    if raw is None or raw == {}:
        return []
    if not isinstance(raw, dict):
        return ["security must be a mapping"]
    errors: list[str] = []
    if "require_signed_commits" in raw and raw["require_signed_commits"] is not None:
        if not isinstance(raw["require_signed_commits"], bool):
            errors.append("security.require_signed_commits must be a boolean")
    if "protected_paths" in raw and raw["protected_paths"] is not None:
        pp = raw["protected_paths"]
        if not isinstance(pp, list) or not all(isinstance(x, str) and x.strip() for x in pp):
            errors.append("security.protected_paths must be a list of non-empty strings")
    return errors


def strict_path_locks() -> bool:
    """Return True when overlapping ``owns_paths`` should hard-refuse even across separate worktrees."""
    cfg = load_config()
    if "strict_path_locks" in cfg:
        return bool(cfg.get("strict_path_locks"))
    coord = cfg.get("coordination") or {}
    if isinstance(coord, dict) and "strict_path_locks" in coord:
        return bool(coord.get("strict_path_locks"))
    return False


def board_config() -> dict[str, Any]:
    """Return optional cross-session board configuration mapping from ``eos_repo_config.yaml``."""
    raw = load_config().get("board")
    return dict(raw) if isinstance(raw, dict) else {}


def logical_epic_id(folder: Path) -> str | None:
    cfg = load_config().get("epic_id") or {}
    mapping = cfg.get("logical_id_map") or {}
    if folder.name in mapping:
        return str(mapping[folder.name])
    m = re.match(r"^(EPIC_\d+_[A-Z0-9]{3})", folder.name)
    if m:
        return m.group(1)
    if cfg.get("allow_lowercase_folder"):
        fp = cfg.get("folder_pattern") or r"^epic_(?P<num>\d+)_(?P<rest>.+)$"
        fm = re.match(fp, folder.name)
        if fm and mapping:
            return mapping.get(folder.name)
    return None


def folder_matches_epic_id(root: Path, epic_id: str) -> bool:
    if root.name == epic_id or root.name.startswith(epic_id + "_"):
        return True
    cfg = load_config().get("epic_id") or {}
    if not cfg.get("allow_lowercase_folder"):
        return False
    logical = logical_epic_id(root)
    return logical == epic_id


def epic_display_name(epic_root: Path) -> str:
    logical = logical_epic_id(epic_root)
    if logical:
        return logical
    m = re.match(r"^(EPIC_\d+_[A-Z0-9]{3})", epic_root.name)
    return m.group(1) if m else epic_root.name


def safety_footer() -> str:
    """The binding safety footer for agent briefs, read from footers/<brief.footer_template>.md.

    There is no default footer: a brief without the configured project rules
    must not be produced.
    """
    path_cfg = config_path()
    name = (load_config().get("brief") or {}).get("footer_template")
    if not isinstance(name, str) or not name.strip():
        raise EosConfigError(
            f"{path_cfg} does not set brief.footer_template; set it to the name of a file in {FOOTERS_DIR} "
            f"without the .md suffix (for this repo: `brief: {{footer_template: portable}}`)"
        )
    footer = FOOTERS_DIR / f"{name.strip()}.md"
    if not footer.is_file():
        available = sorted(p.stem for p in FOOTERS_DIR.glob("*.md"))
        raise EosConfigError(
            f"{path_cfg} sets brief.footer_template: {name!r}, but {footer} does not exist "
            f"(available: {', '.join(available) or 'none'})"
        )
    return footer.read_text(encoding="utf-8")


def map_legacy_status(raw: str) -> tuple[str, list[str]]:
    """Map epic 105 (and legacy) status strings to EOS status + tags."""
    cfg = load_config()
    ext = cfg.get("status_extensions") or {}
    text = raw.strip().upper()
    tags: list[str] = []
    if text in ("HELD", "PARKED", "CONDITIONAL"):
        key = text.lower()
        eos = ext.get(key, "deferred")
        tags.append(key)
        return eos, tags
    if text in ("PLANNED", "TODO"):
        return ext.get("planned", "todo"), tags
    if text in ("DONE", "COMPLETE"):
        return ext.get("done", "done"), tags
    if text in ("IN PROGRESS", "IN_PROGRESS"):
        return "in_progress", tags
    if text == "BLOCKED":
        return "blocked", tags
    return raw.lower() if raw else "todo", tags


BUILTIN_STREAM_IDS: frozenset[str] = frozenset({
    "inbox",
    "epics",
    "ideas",
    "crm",
    "watchlist",
    "notes",
    "advisory",
    "marketing",
    "knowledge",
})


def local_streams_path(base_config_path: Path | None = None) -> Path:
    """Return the optional gitignored local-streams YAML file beside the repo config."""
    cfg = base_config_path or config_path()
    return cfg.parent / "eos_local_streams.yaml"


def resolve_streams_target_files(
    *,
    base_config_path: Path | None = None,
    repo_root: Path | None = None,
) -> tuple[Path, Path]:
    """Return ``(shared_config_path, local_streams_path)`` for reading/writing stream configs."""
    resolved_root = repo_root.expanduser().resolve() if repo_root is not None else None
    if base_config_path is not None:
        cfg_file = Path(base_config_path).expanduser().resolve()
    elif resolved_root is not None:
        cand_eos = resolved_root / "eos" / "eos_repo_config.yaml"
        cand_fw = resolved_root / "framework" / "eos_repo_config.yaml"
        if cand_eos.is_file() or (resolved_root / "eos").is_dir():
            cfg_file = cand_eos
        elif cand_fw.is_file():
            cfg_file = cand_fw
        else:
            cfg_file = cand_eos
    else:
        cfg_file = config_path().resolve()

    if resolved_root is not None and cfg_file.parent == resolved_root / "framework":
        local_file = resolved_root / ".eos-local" / "eos_local_streams.yaml"
    else:
        local_file = local_streams_path(cfg_file)
    return cfg_file, local_file


def load_streams_config(
    *,
    base_config_path: Path | None = None,
    extra_config_path: Path | None = None,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Load stream & site configuration, merging optional gitignored local streams.

    Returns a dict with ``streams`` (list of stream dicts), ``site`` (dict),
    and ``auto_discover`` (bool | None). Missing optional local-streams files are
    ignored cleanly; malformed YAML raises ``EosConfigError``.
    """
    resolved_root = repo_root.expanduser().resolve() if repo_root is not None else None
    if base_config_path is not None:
        cfg_file = base_config_path
        local_file = (
            resolved_root / ".eos-local" / "eos_local_streams.yaml"
            if resolved_root is not None and cfg_file.resolve().parent == resolved_root / "framework"
            else local_streams_path(cfg_file)
        )
    elif resolved_root is not None:
        cand_eos = resolved_root / "eos" / "eos_repo_config.yaml"
        cand_fw = resolved_root / "framework" / "eos_repo_config.yaml"
        default_cfg = config_path().resolve()
        if cand_eos.is_file():
            cfg_file = cand_eos
        elif cand_fw.is_file():
            cfg_file = cand_fw
        elif os.environ.get(CONFIG_ENV_VAR, "").strip() or default_cfg.is_relative_to(resolved_root):
            cfg_file = default_cfg
        else:
            # Target repo has no eos_repo_config.yaml; never borrow a foreign repo's config.
            cfg_file = cand_eos
        local_file = (
            resolved_root / ".eos-local" / "eos_local_streams.yaml"
            if cfg_file.resolve().parent == resolved_root / "framework"
            else local_streams_path(cfg_file)
        )
    else:
        cfg_file = config_path()
        local_file = local_streams_path(cfg_file)
    if cfg_file.is_file():
        with cfg_file.open(encoding="utf-8") as fh:
            primary = yaml_safe_load(fh) or {}
        if not isinstance(primary, dict):
            raise EosConfigError(f"EOS repo config {cfg_file} must be a YAML mapping")
    else:
        primary = {}

    streams: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    def _merge_stream_list(raw_streams: Any, *, source_label: str, default_private: bool) -> None:
        if raw_streams is None:
            return
        if not isinstance(raw_streams, list):
            raise EosConfigError(f"{source_label}: 'streams' must be a YAML list")
        for idx, entry in enumerate(raw_streams):
            if not isinstance(entry, dict):
                raise EosConfigError(f"{source_label}: streams[{idx}] must be a mapping")
            item = dict(entry)
            if "private" not in item and default_private:
                item["private"] = True
            sid = str(item.get("id") or "").strip()
            if sid and sid in seen_ids:
                streams[:] = [s for s in streams if str(s.get("id") or "").strip() != sid]
            if sid:
                seen_ids.add(sid)
            streams.append(item)

    _merge_stream_list(primary.get("streams"), source_label=str(cfg_file), default_private=False)

    site_cfg = dict(primary.get("site") or {}) if isinstance(primary.get("site"), dict) else {}
    auto_discover = site_cfg.get("auto_discover")

    sidecar_local = local_streams_path(cfg_file)
    opt_sources: list[tuple[Path | None, bool]] = [(sidecar_local, True)]
    if local_file != sidecar_local:
        opt_sources.append((local_file, True))
    opt_sources.append((extra_config_path, False))
    for opt_path, default_priv in opt_sources:
        if opt_path is None or not opt_path.is_file():
            continue
        with opt_path.open(encoding="utf-8") as fh:
            extra = yaml_safe_load(fh) or {}
        if not isinstance(extra, dict):
            raise EosConfigError(f"EOS streams config {opt_path} must be a YAML mapping")
        _merge_stream_list(extra.get("streams"), source_label=str(opt_path), default_private=default_priv)
        if isinstance(extra.get("site"), dict):
            site_cfg.update(extra["site"])
            if "auto_discover" in extra["site"]:
                auto_discover = extra["site"]["auto_discover"]

    fallback_repo_id = resolved_root.name if resolved_root is not None else cfg_file.parent.parent.name
    board_cfg = dict(primary.get("board") or {}) if isinstance(primary.get("board"), dict) else {}
    raw_primary_streams = primary.get("streams")
    has_primary_non_custom = (
        any(isinstance(s, dict) and not bool(s.get("custom")) for s in raw_primary_streams)
        if isinstance(raw_primary_streams, list)
        else False
    )
    return {
        "repo_id": str(primary.get("repo_id") or fallback_repo_id),
        "approval_authority": str(primary.get("approval_authority") or "Project Owner"),
        "streams": streams,
        "has_primary_streams": has_primary_non_custom,
        "site": site_cfg,
        "auto_discover": auto_discover,
        "board": board_cfg,
    }


# ---------------------------------------------------------------------------
# Optional modules (opt-in; see modules/README.md in the EOS source)
# ---------------------------------------------------------------------------

#: Optional modules EOS knows about. A module is active only when the repo config lists it under ``modules:``
#: (for example ``modules: [theory]``); otherwise nothing from it is imported and core behaviour is unchanged.
KNOWN_MODULES: tuple[str, ...] = ("theory", "lean", "experiments", "releases", "ops", "github_bridge", "trackers", "autopilot")


def _is_trusted_runtime() -> bool:
    return os.environ.get("EOS_TRUSTED_RUNTIME", "").strip() == "1"


def _is_package_install() -> bool:
    return os.environ.get("EOS_PACKAGE_INSTALL", "").strip() == "1"


def enabled_modules(*, repo_root: Path | None = None, config: dict[str, Any] | None = None) -> list[str]:
    """Module names listed under ``modules:`` in the repo config (a list, or a mapping of name -> true)."""
    if config is not None:
        raw = config.get("modules")
    elif repo_root is not None:
        cfg = load_repo_config(repo_root=repo_root)
        raw = cfg.get("modules") if cfg else None
    else:
        raw = load_config().get("modules")
    if not raw:
        return []
    if isinstance(raw, dict):
        if "enabled" in raw and isinstance(raw["enabled"], (list, tuple)):
            return [str(x) for x in raw["enabled"] if x]
        return [str(k) for k, v in raw.items() if v and str(k) != "enabled"]
    if isinstance(raw, (list, tuple)):
        return [str(x) for x in raw if x]
    raise EosConfigError("repo config 'modules' must be a list of module names, e.g. modules: [theory]")


def module_dir(name: str, *, repo_root: Path | None = None) -> Path | None:
    """Folder of an installed optional module.

    Under ``EOS_TRUSTED_RUNTIME=1`` (Global Trusted CLI or PyPI package install),
    strictly restricts lookup to ``<trusted_dir>/modules/<name>`` (read-only ``0444``)
    or wheel-bundled ``eos_pkg/_modules/<name>`` when ``EOS_PACKAGE_INSTALL=1`` and
    never falls back to a target repository's ``eos/modules/``.
    """
    here = Path(__file__).resolve().parent
    candidates: list[Path] = []
    if _is_trusted_runtime():
        if _is_package_install() and here.name == "_framework":
            wheel_mods = here.parent / "_modules"
            if wheel_mods.is_dir() and not wheel_mods.is_symlink():
                candidates.append(wheel_mods)
        candidates.append(here / "modules")
    else:
        if repo_root is not None:
            resolved_rr = Path(repo_root).expanduser().resolve()
            candidates.append(resolved_rr / "eos" / "modules")
            candidates.append(resolved_rr / "modules")
        candidates.append(here / "modules")
        candidates.append(here.parent / "modules")
        if here.name == "_framework":
            wheel_mods = here.parent / "_modules"
            if wheel_mods.is_dir() and not wheel_mods.is_symlink():
                candidates.append(wheel_mods)
    seen: set[Path] = set()
    for base in candidates:
        try:
            resolved_base = base.resolve()
        except OSError:
            continue
        if resolved_base in seen:
            continue
        seen.add(resolved_base)
        cand = resolved_base / name
        if (cand / "hooks.py").is_file() and not (cand / "hooks.py").is_symlink():
            return cand
    return None


def _verify_module_manifest_sha256(folder: Path, name: str) -> None:
    """Verify module Python files against OFFICIAL_MANIFEST.json or EOS_MANIFEST.json before exec_module."""
    here = Path(__file__).resolve().parent.resolve()
    resolved_folder = folder.resolve()
    trusted_rt = _is_trusted_runtime()
    pkg_install = _is_package_install()

    manifest_path: Path | None = None
    require_listed = False
    if trusted_rt:
        wheel_mods_raw = here.parent / "_modules"
        in_here = resolved_folder.is_relative_to(here)
        in_wheel_modules = (
            pkg_install
            and here.name == "_framework"
            and wheel_mods_raw.is_dir()
            and not wheel_mods_raw.is_symlink()
            and resolved_folder.is_relative_to(wheel_mods_raw.resolve())
        )
        if not in_here and not in_wheel_modules:
            raise EosConfigError(
                f"Refusing to load module {name!r} from untrusted path {resolved_folder} under EOS_TRUSTED_RUNTIME=1"
            )
        manifest_path = here / "OFFICIAL_MANIFEST.json"
        if not manifest_path.is_file():
            manifest_path = here / "EOS_MANIFEST.json"
        if not manifest_path.is_file():
            if in_wheel_modules:
                wheel_mods_res = wheel_mods_raw.resolve()
                for py_file in sorted(resolved_folder.rglob("*.py")):
                    if "__pycache__" in py_file.parts:
                        continue
                    if py_file.is_symlink() or not py_file.resolve().is_relative_to(wheel_mods_res):
                        raise EosConfigError(
                            f"Refusing to load symlinked or escaping wheel module file {py_file}"
                        )
                return
            raise EosConfigError(
                f"Missing OFFICIAL_MANIFEST.json / EOS_MANIFEST.json in trusted runtime {here}; refusing to load module {name!r}"
            )
        require_listed = True
    else:
        # If running from an installed copy with EOS_MANIFEST.json alongside the module's parent eos/ dir,
        # verify hashes for any manifest-tracked module file (fail closed on tamper).
        parent_eos = resolved_folder.parent.parent  # <eos>/modules/<name> -> <eos>
        cand_manifest = parent_eos / "EOS_MANIFEST.json"
        if cand_manifest.is_file() and not cand_manifest.is_symlink():
            manifest_path = cand_manifest
            require_listed = False

    if manifest_path is None:
        return

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise EosConfigError(f"Failed to read module manifest {manifest_path}: {exc}") from exc
    file_sha256 = manifest.get("file_sha256") if isinstance(manifest, dict) else None
    if not isinstance(file_sha256, dict):
        raise EosConfigError(f"Invalid manifest {manifest_path}: missing 'file_sha256'")

    base_dir = manifest_path.parent.resolve()
    for py_file in sorted(resolved_folder.rglob("*.py")):
        if "__pycache__" in py_file.parts:
            continue
        if py_file.is_symlink():
            raise EosConfigError(f"Refusing to load symlinked module file {py_file}")
        try:
            rel_posix = py_file.relative_to(base_dir).as_posix()
        except ValueError as exc:
            raise EosConfigError(f"Module file {py_file} escapes manifest root {base_dir}") from exc
        expected = file_sha256.get(rel_posix)
        if expected is None:
            if require_listed:
                raise EosConfigError(
                    f"Module file {rel_posix!r} is not pinned in {manifest_path.name}; refusing to load under EOS_TRUSTED_RUNTIME=1"
                )
            continue
        actual = hashlib.sha256(py_file.read_bytes()).hexdigest()
        if actual != str(expected).strip().lower():
            raise EosConfigError(
                f"SHA-256 mismatch for module file {rel_posix!r} against {manifest_path.name}; refusing to execute tampered module"
            )


_MODULE_HOOKS: dict[tuple[str, str], Any] = {}
_MODULE_LOAD_LOCK = threading.RLock()


def clear_module_hook_cache() -> None:
    """Clear the cached module hooks (used in tests or multi-repo reloads)."""
    with _MODULE_LOAD_LOCK:
        _MODULE_HOOKS.clear()


def module_hooks_by_name(
    *,
    repo_root: Path | None = None,
    config: dict[str, Any] | None = None,
) -> list[tuple[str, Any]]:
    """Return ``[(module_name, hooks_module), ...]`` for every enabled module; keyed by ``(resolved_dir, name)``."""
    out: list[tuple[str, Any]] = []
    for name in enabled_modules(repo_root=repo_root, config=config):
        if name not in KNOWN_MODULES:
            raise EosConfigError(f"repo config lists unknown module {name!r} (known: {', '.join(KNOWN_MODULES)})")
        folder = module_dir(name, repo_root=repo_root)
        if folder is None:
            raise EosConfigError(
                f"module {name!r} is enabled in the repo config but not installed; run "
                f"scripts/install.py --destination <repo> --upgrade --with-module {name}")
        resolved_folder = str(folder.resolve())
        cache_key = (resolved_folder, name)
        with _MODULE_LOAD_LOCK:
            cached = _MODULE_HOOKS.get(cache_key)
            if cached is None:
                _verify_module_manifest_sha256(folder, name)
                import importlib.util
                import sys as _sys
                import types as _types
                dir_hash = hashlib.sha256(resolved_folder.encode("utf-8")).hexdigest()[:10]
                pkg_name = f"eos_module_{name}_{dir_hash}"
                if pkg_name not in _sys.modules:
                    pkg = _types.ModuleType(pkg_name)
                    pkg.__path__ = [resolved_folder]
                    pkg.__package__ = pkg_name
                    pkg.__file__ = str(folder / "__init__.py")
                    _sys.modules[pkg_name] = pkg
                mod_ident = f"{pkg_name}.hooks"
                spec = importlib.util.spec_from_file_location(mod_ident, folder / "hooks.py")
                if spec is None or spec.loader is None:
                    raise EosConfigError(f"Could not create module spec for {name!r} at {folder / 'hooks.py'}")
                mod = importlib.util.module_from_spec(spec)
                mod.__package__ = pkg_name
                _sys.modules[mod_ident] = mod
                prev_dont_write = _sys.dont_write_bytecode
                _sys.dont_write_bytecode = True
                try:
                    spec.loader.exec_module(mod)  # type: ignore[union-attr]
                finally:
                    _sys.dont_write_bytecode = prev_dont_write
                if not getattr(mod, "MODULE_NAME", None):
                    setattr(mod, "MODULE_NAME", name)
                _MODULE_HOOKS[cache_key] = mod
                cached = mod
        out.append((name, cached))
    return out


def module_hooks(*, repo_root: Path | None = None, config: dict[str, Any] | None = None) -> list[Any]:
    """Imported ``hooks`` of every enabled module; raises EosConfigError for an unknown or uninstalled module."""
    return [mod for _name, mod in module_hooks_by_name(repo_root=repo_root, config=config)]


def module_card_schema(*, repo_root: Path | None = None, config: dict[str, Any] | None = None) -> dict[str, str]:
    """Return merged typed card front-matter schema ``{key: type_spec}`` across enabled modules.

    Supported ``type_spec`` values: ``list[str]``, ``str``, ``int``, ``float``, ``bool``, ``date``,
    or ``enum:val1,val2,...``. Legacy ``CARD_KEYS`` entries default to ``list[str]``.
    """
    schema: dict[str, str] = {}
    for _name, mod in module_hooks_by_name(repo_root=repo_root, config=config):
        raw_schema = getattr(mod, "CARD_SCHEMA", None)
        if isinstance(raw_schema, dict):
            for k, v in raw_schema.items():
                if isinstance(k, str) and k.strip():
                    schema[k.strip()] = str(v or "str").strip()
        for k in getattr(mod, "CARD_KEYS", ()):
            if isinstance(k, str) and k.strip() and k.strip() not in schema:
                schema[k.strip()] = "list[str]"
    return schema


def validate_typed_field(key: str, value: Any, type_spec: str) -> str | None:
    """Validate a single card front-matter value against a ``CARD_SCHEMA`` type spec; return error or None."""
    if value is None:
        return None
    spec = str(type_spec or "str").strip()
    if spec == "list[str]":
        if not (isinstance(value, list) and all(isinstance(x, str) and x.strip() for x in value)):
            return f"'{key}' must be a list of non-empty strings (use [] for none)"
        return None
    if spec == "str":
        if not isinstance(value, str):
            return f"'{key}' must be a string or null"
        return None
    if spec == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            return f"'{key}' must be an integer or null"
        return None
    if spec == "float":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return f"'{key}' must be a number (float/int) or null"
        return None
    if spec == "bool":
        if not isinstance(value, bool):
            return f"'{key}' must be true, false, or null"
        return None
    if spec == "date":
        if not (isinstance(value, str) and _TYPED_DATE_RE.match(value)):
            return f"'{key}' must be 'YYYY-MM-DD' (optionally ' HH:MM') or null"
        return None
    if spec.startswith("enum:"):
        allowed = [opt.strip() for opt in spec[5:].split(",") if opt.strip()]
        if not isinstance(value, str) or value not in allowed:
            return f"'{key}' must be one of {', '.join(allowed)} or null (got {value!r})"
        return None
    return f"'{key}' has unsupported CARD_SCHEMA type {spec!r}"


def module_card_keys(*, repo_root: Path | None = None, config: dict[str, Any] | None = None) -> tuple[str, ...]:
    """Extra card front-matter keys that enabled modules allow (empty when no module is enabled)."""
    return tuple(module_card_schema(repo_root=repo_root, config=config).keys())


def module_extra_stages(*, repo_root: Path | None = None, config: dict[str, Any] | None = None) -> tuple[str, ...]:
    """Extra card stage prefixes contributed by enabled modules (``EXTRA_STAGES`` + ``EXTRA_LEDGER_STAGES``)."""
    out: list[str] = []
    seen: set[str] = set()
    for _name, mod in module_hooks_by_name(repo_root=repo_root, config=config):
        for attr in ("EXTRA_STAGES", "EXTRA_LEDGER_STAGES"):
            for raw in getattr(mod, attr, ()) or ():
                st = str(raw or "").strip().upper()
                if st and _STAGE_TOKEN_RE.fullmatch(st) and st not in seen:
                    seen.add(st)
                    out.append(st)
    return tuple(out)


def module_extra_ledger_stages(*, repo_root: Path | None = None, config: dict[str, Any] | None = None) -> frozenset[str]:
    """Extra standing ledger stage prefixes contributed by enabled modules (``EXTRA_LEDGER_STAGES``)."""
    out: set[str] = set()
    for _name, mod in module_hooks_by_name(repo_root=repo_root, config=config):
        for raw in getattr(mod, "EXTRA_LEDGER_STAGES", ()) or ():
            st = str(raw or "").strip().upper()
            if st and _STAGE_TOKEN_RE.fullmatch(st):
                out.add(st)
    return frozenset(out)


def all_stages(*, repo_root: Path | None = None, config: dict[str, Any] | None = None) -> tuple[str, ...]:
    """Return core stages unioned with enabled module ``EXTRA_STAGES``."""
    try:
        extras = module_extra_stages(repo_root=repo_root, config=config)
    except EosConfigError:
        extras = ()
    return CORE_STAGES + tuple(st for st in extras if st not in CORE_STAGES)


def all_ledger_stages(*, repo_root: Path | None = None, config: dict[str, Any] | None = None) -> frozenset[str]:
    """Return core ledger stages unioned with enabled module ``EXTRA_LEDGER_STAGES``."""
    try:
        extras = module_extra_ledger_stages(repo_root=repo_root, config=config)
    except EosConfigError:
        extras = frozenset()
    return CORE_LEDGER_STAGES | extras


def _read_policy_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise EosConfigError(f"Failed to read local policy at {path}: {exc}") from exc
    if not raw.strip():
        return {}
    try:
        loaded = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise EosConfigError(f"Invalid JSON in local policy {path}: {exc}") from exc
    if not isinstance(loaded, dict):
        raise EosConfigError(f"Local policy {path} must be a JSON object, got {type(loaded).__name__}")
    return loaded


def _normalize_allowlist(value: Any, *, key: str, source: Path) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise EosConfigError(f"Local policy {source} key {key!r} must be a JSON list of strings")
    out: list[str] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, str):
            raise EosConfigError(f"Local policy {source} key {key!r} entries must be strings")
        clean = item.strip()
        if clean and clean not in seen:
            seen.add(clean)
            out.append(clean)
    return out


def load_local_policy(repo_root: Path | str | None = None) -> dict[str, Any]:
    """Load local security policy, merging ``<repo_root>/.eos-local/policy.json`` over ``~/.eos/local_policy.json``.

    Never reads executable allowlists from Git-tracked ``eos_repo_config.yaml``.
    Supports ``allowed_transports``, ``allowed_plugins``, and ``ignore_remote_pause``.
    """
    global_path = Path.home() / ".eos" / "local_policy.json"
    merged: dict[str, Any] = {
        "allowed_transports": [],
        "allowed_plugins": [],
        "ignore_remote_pause": False,
    }
    sources: list[Path] = [global_path]
    if repo_root is not None:
        resolved_root = Path(repo_root).expanduser().resolve()
        sources.append(resolved_root / ".eos-local" / "policy.json")

    for src in sources:
        data = _read_policy_json(src)
        if not data:
            continue
        for k, v in data.items():
            if k in ("allowed_transports", "allowed_plugins"):
                merged[k] = _normalize_allowlist(v, key=k, source=src)
            elif k == "ignore_remote_pause":
                merged[k] = bool(v)
            else:
                merged[k] = v
    return merged


# ---------------------------------------------------------------------------
# Multi-user team governance, identity resolution, and messaging policy
# ---------------------------------------------------------------------------

HANDLE_RE = re.compile(r"^[a-z][a-z0-9_-]{1,31}$")
RESERVED_HANDLES = frozenset({"owner", "all", "everyone", "leader", "humans", "system", "admin"})
VALID_TEAM_MODES = ("solo", "multi_user")
VALID_MESSAGING_POLICIES = ("all_authorized", "moderated", "leader_only")
VALID_TEAM_ROLES = ("leader", "member", "contributor", "observer")
ROLE_AUTHORITY_RANK = {
    "leader": 3,
    "member": 2,
    "contributor": 1,
    "observer": 0,
    "unknown": -1,
}
try:
    from eos_security import DEFAULT_PROTECTED_PATHS as DEFAULT_PROTECTED_PATHS  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from .eos_security import DEFAULT_PROTECTED_PATHS as DEFAULT_PROTECTED_PATHS
    except ImportError:
        DEFAULT_PROTECTED_PATHS = (
            "eos/**",
            ".github/**",
            ".git/**",
            "AGENTS.md",
            "CLAUDE.md",
            "GEMINI.md",
            ".cursorrules",
            ".windsurfrules",
            ".clinerules",
            ".cursor/**",
            ".vscode/**",
            ".devcontainer/**",
            ".mcp.json",
            ".gemini/**",
            ".claude/**",
            ".codex/**",
            ".env",
            ".env.*",
            "lakefile.lean",
            "lakefile.toml",
        )

MESSAGING_POLICY_MATRIX: dict[tuple[str, str, bool], str] = {
    ("leader", "all_authorized", True): "approved",
    ("leader", "all_authorized", False): "approved",
    ("leader", "moderated", True): "approved",
    ("leader", "moderated", False): "approved",
    ("leader", "leader_only", True): "approved",
    ("leader", "leader_only", False): "approved",
    ("member", "all_authorized", True): "approved",
    ("member", "all_authorized", False): "approved",
    ("member", "moderated", True): "pending_moderation",
    ("member", "moderated", False): "pending_moderation",
    ("member", "leader_only", True): "denied",
    ("member", "leader_only", False): "pending_moderation",
    ("contributor", "all_authorized", True): "approved",
    ("contributor", "all_authorized", False): "approved",
    ("contributor", "moderated", True): "pending_moderation",
    ("contributor", "moderated", False): "pending_moderation",
    ("contributor", "leader_only", True): "denied",
    ("contributor", "leader_only", False): "pending_moderation",
    ("observer", "all_authorized", True): "denied",
    ("observer", "all_authorized", False): "denied",
    ("observer", "moderated", True): "denied",
    ("observer", "moderated", False): "denied",
    ("observer", "leader_only", True): "denied",
    ("observer", "leader_only", False): "denied",
}


def validate_handle(handle: str) -> str:
    """Validate and trim a team member handle, rejecting invalid syntax or reserved tokens."""
    if not isinstance(handle, str):
        raise ValueError("Handle must be a string")
    clean = handle.strip()
    if not HANDLE_RE.fullmatch(clean):
        raise ValueError(
            f"Invalid handle {clean!r}: must match {HANDLE_RE.pattern}"
        )
    if clean in RESERVED_HANDLES:
        raise ValueError(f"Handle {clean!r} is reserved")
    return clean


def _normalize_str_list(raw: Any, *, lowercase: bool = False) -> list[str]:
    """Normalize a string or sequence of strings into a deduplicated list."""
    if raw is None:
        return []
    items = [raw] if isinstance(raw, str) else list(raw) if isinstance(raw, (list, tuple)) else []
    out: list[str] = []
    seen: set[str] = set()
    for item in items:
        clean = str(item or "").strip()
        if lowercase:
            clean = clean.lower()
        if clean and clean not in seen:
            seen.add(clean)
            out.append(clean)
    return out


def _default_solo_team_config() -> dict[str, Any]:
    return {
        "mode": "solo",
        "leader": "",
        "messaging_policy": "all_authorized",
        "require_signed_board": False,
        "allowed_signers_file": "eos/allowed_signers",
        "members": [],
    }


def _normalize_member_entry(entry: dict[str, Any]) -> dict[str, Any]:
    handle = str(entry.get("handle") or "").strip()
    uid_raw = entry.get("uid")
    if "uid" in entry and uid_raw is not None:
        uid = str(uid_raw).strip()
    else:
        uid = handle
    role_raw = entry.get("role")
    role = str(role_raw).strip() if role_raw is not None else "member"
    display_name = str(entry.get("display_name") or entry.get("name") or handle).strip()
    return {
        "uid": uid,
        "handle": handle,
        "aliases": _normalize_str_list(entry.get("aliases")),
        "role": role,
        "git_emails": _normalize_str_list(entry.get("git_emails"), lowercase=True),
        "display_name": display_name,
    }


def load_team_config(cfg: dict[str, Any] | None) -> dict[str, Any]:
    """Parse and normalize optional ``team:`` governance settings, defaulting cleanly to solo mode."""
    if not isinstance(cfg, dict):
        return _default_solo_team_config()
    raw_team = cfg.get("team")
    if not isinstance(raw_team, dict) or not raw_team:
        return _default_solo_team_config()

    mode = str(raw_team.get("mode") or "solo").strip()
    leader = str(raw_team.get("leader") or "").strip()
    messaging_policy = str(raw_team.get("messaging_policy") or "all_authorized").strip()
    require_signed_board = bool(raw_team.get("require_signed_board", False))
    allowed_signers_file = (
        str(raw_team.get("allowed_signers_file") or "eos/allowed_signers").strip()
        or "eos/allowed_signers"
    )

    raw_members = raw_team.get("members")
    members: list[dict[str, Any]] = []
    if isinstance(raw_members, list):
        for entry in raw_members:
            if isinstance(entry, dict):
                members.append(_normalize_member_entry(entry))

    return {
        "mode": mode,
        "leader": leader,
        "messaging_policy": messaging_policy,
        "require_signed_board": require_signed_board,
        "allowed_signers_file": allowed_signers_file,
        "members": members,
    }


def validate_team_config(cfg: dict[str, Any] | None) -> list[str]:
    """Validate optional ``team:`` block and return a list of human-readable error strings."""
    if cfg is None:
        return []
    if not isinstance(cfg, dict):
        return ["Configuration must be a YAML mapping"]
    raw_team = cfg.get("team")
    if raw_team is None or raw_team == {}:
        return []
    if not isinstance(raw_team, dict):
        return ["team must be a mapping"]

    errors: list[str] = []
    mode = str(raw_team.get("mode") or "solo").strip()
    if mode not in VALID_TEAM_MODES:
        errors.append(
            f"team.mode {mode!r} is invalid (expected one of {', '.join(VALID_TEAM_MODES)})"
        )

    messaging_policy = str(raw_team.get("messaging_policy") or "all_authorized").strip()
    if messaging_policy not in VALID_MESSAGING_POLICIES:
        errors.append(
            f"team.messaging_policy {messaging_policy!r} is invalid "
            f"(expected one of {', '.join(VALID_MESSAGING_POLICIES)})"
        )

    raw_members = raw_team.get("members")
    if raw_members is not None and not isinstance(raw_members, list):
        errors.append("team.members must be a list")
        raw_members = []

    seen_uids: set[str] = set()
    seen_tokens: dict[str, str] = {}
    member_identities: set[str] = set()

    for idx, entry in enumerate(raw_members or []):
        if not isinstance(entry, dict):
            errors.append(f"team.members[{idx}] must be a mapping")
            continue

        norm = _normalize_member_entry(entry)
        handle = norm["handle"]
        uid = norm["uid"]
        role = norm["role"]

        try:
            valid_handle = validate_handle(handle)
        except ValueError as exc:
            errors.append(f"team.members[{idx}]: {exc}")
        else:
            if valid_handle in seen_tokens:
                errors.append(
                    f"team.members[{idx}]: handle {valid_handle!r} collides with {seen_tokens[valid_handle]}"
                )
            else:
                seen_tokens[valid_handle] = f"member[{idx}] handle"
            member_identities.add(valid_handle)

        if not uid:
            errors.append(f"team.members[{idx}]: missing non-empty uid")
        elif uid in seen_uids:
            errors.append(f"team.members[{idx}]: duplicate uid {uid!r}")
        else:
            seen_uids.add(uid)
            member_identities.add(uid)

        raw_aliases = entry.get("aliases")
        if raw_aliases is not None and not isinstance(raw_aliases, (list, tuple)):
            errors.append(f"team.members[{idx}]: aliases must be a list")
        else:
            for raw_alias in raw_aliases or []:
                if not isinstance(raw_alias, str):
                    errors.append(f"team.members[{idx}] alias: must be a string")
                    continue
                try:
                    valid_alias = validate_handle(raw_alias)
                except ValueError as exc:
                    errors.append(f"team.members[{idx}] alias: {exc}")
                    continue
                if valid_alias in seen_tokens:
                    errors.append(
                        f"team.members[{idx}]: alias {valid_alias!r} collides with {seen_tokens[valid_alias]}"
                    )
                else:
                    seen_tokens[valid_alias] = f"member[{idx}] alias"

        if role not in VALID_TEAM_ROLES:
            errors.append(
                f"team.members[{idx}]: invalid role {role!r} "
                f"(expected one of {', '.join(VALID_TEAM_ROLES)})"
            )

    leader = str(raw_team.get("leader") or "").strip()
    if mode == "multi_user":
        if not leader:
            errors.append("team.leader is required in multi_user mode")
        elif leader not in member_identities:
            errors.append(
                f"team.leader {leader!r} must match an existing member handle or uid"
            )

    return errors


def is_multi_user_mode(cfg: dict[str, Any] | None) -> bool:
    """Return True iff the effective team configuration enables ``multi_user`` mode."""
    return load_team_config(cfg)["mode"] == "multi_user"


def _coerce_team_cfg(team_cfg: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(team_cfg, dict):
        return _default_solo_team_config()
    if "members" in team_cfg:
        return team_cfg
    if "team" in team_cfg:
        return load_team_config(team_cfg)
    return team_cfg


def find_team_member(
    team_cfg: dict[str, Any],
    *,
    handle: str = "",
    uid: str = "",
    email: str = "",
) -> dict[str, Any] | None:
    """Find a normalized team member by ``uid``, ``handle``, ``aliases``, or ``git_emails`` (case-insensitive)."""
    resolved = _coerce_team_cfg(team_cfg)
    members = resolved.get("members") or []
    if not isinstance(members, list):
        return None

    q_uid = str(uid or "").strip().lower()
    q_handle = str(handle or "").strip().lower()
    q_email = str(email or "").strip().lower()

    if q_uid:
        for member in members:
            if isinstance(member, dict) and str(member.get("uid") or "").strip().lower() == q_uid:
                return dict(member)

    if q_handle:
        for member in members:
            if isinstance(member, dict) and str(member.get("handle") or "").strip().lower() == q_handle:
                return dict(member)
        for member in members:
            if not isinstance(member, dict):
                continue
            aliases = [str(a or "").strip().lower() for a in (member.get("aliases") or [])]
            if q_handle in aliases:
                return dict(member)

    if q_email:
        for member in members:
            if not isinstance(member, dict):
                continue
            emails = [str(e or "").strip().lower() for e in (member.get("git_emails") or [])]
            if q_email in emails:
                return dict(member)

    return None


def member_authority_rank(
    team_cfg: dict[str, Any],
    *,
    handle: str = "",
    uid: str = "",
) -> int:
    """Return numeric authority rank for a member (3 in solo mode; -1 when unknown in multi_user)."""
    resolved = _coerce_team_cfg(team_cfg)
    if str(resolved.get("mode") or "solo").strip() != "multi_user":
        return ROLE_AUTHORITY_RANK["leader"]
    member = find_team_member(resolved, handle=handle, uid=uid)
    if member is None:
        return ROLE_AUTHORITY_RANK["unknown"]
    role = str(member.get("role") or "unknown").strip().lower()
    return ROLE_AUTHORITY_RANK.get(role, ROLE_AUTHORITY_RANK["unknown"])


def _sanitize_handle_fallback(raw: str) -> str:
    clean = re.sub(r"[^a-z0-9_-]+", "-", str(raw or "").strip().lower()).strip("-_")
    if not clean or not clean[0].isalpha():
        clean = f"u-{clean}" if clean else "owner"
    if len(clean) < 2:
        clean = f"{clean}0"
    clean = clean[:32]
    if clean in RESERVED_HANDLES:
        clean = f"u-{clean}"[:32]
    return clean


def _read_optional_json_dict(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return loaded if isinstance(loaded, dict) else {}


_GIT_EMAIL_CACHE_LOCK = threading.Lock()
_GIT_EMAIL_CACHE: dict[str, tuple[tuple[Any, ...], str]] = {}


def _git_config_sig(repo_root: Path) -> tuple[Any, ...]:
    def _m(p: Path) -> tuple[int, int, int]:
        try:
            st = p.stat()
            return (st.st_mtime_ns, st.st_size, st.st_ino)
        except OSError:
            return (0, 0, 0)

    git_entry = repo_root / ".git"
    repo_cfgs: list[tuple[int, int, int]] = []
    if git_entry.is_dir():
        repo_cfgs.append(_m(git_entry / "config"))
    elif git_entry.is_file():
        repo_cfgs.append(_m(git_entry))
        try:
            first = git_entry.read_text(encoding="utf-8", errors="replace").splitlines()[0].strip()
            if first.lower().startswith("gitdir:"):
                raw_gd = first.split(":", 1)[1].strip()
                gd = Path(raw_gd)
                if not gd.is_absolute():
                    gd = (repo_root / gd).resolve()
                repo_cfgs.append(_m(gd / "config"))
                commondir_file = gd / "commondir"
                if commondir_file.is_file():
                    cd_raw = commondir_file.read_text(encoding="utf-8", errors="replace").strip()
                    if cd_raw:
                        cd = Path(cd_raw)
                        if not cd.is_absolute():
                            cd = (gd / cd).resolve()
                        repo_cfgs.append(_m(cd / "config"))
        except (OSError, IndexError):
            pass

    xdg_cfg = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")) / "git" / "config"
    git_global_env = os.environ.get("GIT_CONFIG_GLOBAL", "")
    global_sig = _m(Path(git_global_env)) if git_global_env else (0, 0, 0)
    env_sig = (
        git_global_env,
        os.environ.get("GIT_CONFIG_SYSTEM", ""),
        os.environ.get("GIT_CONFIG_NOSYSTEM", ""),
        os.environ.get("GIT_CONFIG_PARAMETERS", ""),
        os.environ.get("GIT_CONFIG_COUNT", ""),
        os.environ.get("HOME", ""),
    )
    return (tuple(repo_cfgs), _m(Path.home() / ".gitconfig"), _m(xdg_cfg), global_sig, env_sig)


def _read_git_email(repo_root: Path) -> str:
    key = str(repo_root)
    sig = _git_config_sig(repo_root)
    with _GIT_EMAIL_CACHE_LOCK:
        hit = _GIT_EMAIL_CACHE.get(key)
    if hit is not None and hit[0] == sig:
        return hit[1]
    email = ""
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), "config", "--get", "user.email"],
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
        if proc.returncode == 0:
            email = proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        email = ""
    with _GIT_EMAIL_CACHE_LOCK:
        if len(_GIT_EMAIL_CACHE) > 256:
            _GIT_EMAIL_CACHE.clear()
        _GIT_EMAIL_CACHE[key] = (sig, email)
    return email


def _read_os_user() -> str:
    try:
        return getpass.getuser() or os.environ.get("USER") or ""
    except Exception:  # noqa: BLE001
        return os.environ.get("USER") or ""


def resolve_local_identity(repo_root: Path, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Resolve local actor identity without mutating git config.

    Precedence:
    1. ``<repo_root>/.eos-local/identity.json``
    2. ``~/.eos/settings.json`` (top-level or nested ``identity`` object)
    3. Matching ``team.members`` by ``git config user.email`` / OS user
    4. Solo fallback (``handle="owner"``) or fail-closed unmatched multi-user fallback.
    """
    root = Path(repo_root).expanduser().resolve()
    effective_cfg = cfg
    if effective_cfg is None:
        repo_cfg_path = root / "eos" / "eos_repo_config.yaml"
        if repo_cfg_path.is_file():
            try:
                loaded = yaml_safe_load(repo_cfg_path.read_text(encoding="utf-8"))
                effective_cfg = loaded if isinstance(loaded, dict) else {}
            except (OSError, yaml.YAMLError):
                effective_cfg = {}
        else:
            effective_cfg = {}

    team_cfg = load_team_config(effective_cfg)
    multi_user = team_cfg["mode"] == "multi_user"

    def _from_record(record: dict[str, Any], *, source: str) -> dict[str, Any] | None:
        raw_uid = str(record.get("uid") or "").strip()
        raw_handle = str(record.get("handle") or record.get("user_handle") or "").strip()
        raw_display = str(record.get("display_name") or record.get("name") or "").strip()
        raw_email = str(record.get("email") or "").strip()
        raw_role = str(record.get("role") or "").strip()
        if not (raw_uid or raw_handle or raw_display or raw_email):
            return None

        member = (
            find_team_member(team_cfg, uid=raw_uid, handle=raw_handle, email=raw_email)
            if team_cfg["members"]
            else None
        )
        if member is not None:
            return {
                "uid": member["uid"],
                "handle": member["handle"],
                "display_name": raw_display or member["display_name"] or member["handle"],
                "role": member["role"],
                "source": source,
            }

        handle = raw_handle or _sanitize_handle_fallback(raw_uid or raw_display or "owner")
        uid = raw_uid or handle
        display_name = raw_display or handle
        # In multi_user mode an identity absent from team.members cannot self-assign authority.
        role = "unknown" if multi_user else (raw_role if raw_role in VALID_TEAM_ROLES else "leader")
        return {
            "uid": uid,
            "handle": handle,
            "display_name": display_name,
            "role": role,
            "source": source,
        }

    local_identity_data = _read_optional_json_dict(root / ".eos-local" / "identity.json")
    if local_identity_data:
        resolved = _from_record(local_identity_data, source=".eos-local/identity.json")
        if resolved is not None:
            return resolved

    settings_override = os.environ.get("EOS_GLOBAL_SETTINGS_PATH", "").strip()
    global_settings_path = (
        Path(settings_override).expanduser().resolve()
        if settings_override
        else (Path.home() / ".eos" / "settings.json").resolve()
    )
    global_data = _read_optional_json_dict(global_settings_path)
    if global_data:
        nested = global_data.get("identity")
        candidate = nested if isinstance(nested, dict) and nested else global_data
        resolved = _from_record(candidate, source="~/.eos/settings.json")
        if resolved is not None:
            return resolved

    git_email = _read_git_email(root)
    os_user = _read_os_user()
    if team_cfg["members"]:
        if git_email:
            member = find_team_member(team_cfg, email=git_email)
            if member is not None:
                return {
                    "uid": member["uid"],
                    "handle": member["handle"],
                    "display_name": member["display_name"] or member["handle"],
                    "role": member["role"],
                    "source": "git_config",
                }
        if os_user:
            member = find_team_member(team_cfg, handle=os_user) or find_team_member(
                team_cfg, handle=_sanitize_handle_fallback(os_user)
            )
            if member is not None:
                return {
                    "uid": member["uid"],
                    "handle": member["handle"],
                    "display_name": member["display_name"] or member["handle"],
                    "role": member["role"],
                    "source": "os_user",
                }

    if not multi_user:
        return {
            "uid": "owner",
            "handle": "owner",
            "display_name": "Owner",
            "role": "leader",
            "source": "solo_fallback",
        }

    fallback_handle = _sanitize_handle_fallback(os_user or "anonymous")
    return {
        "uid": "",
        "handle": fallback_handle,
        "display_name": os_user or fallback_handle,
        "role": "unknown",
        "source": "unmatched",
    }


def get_protected_paths(cfg: dict[str, Any] | None) -> tuple[str, ...]:
    """Return configured ``security.protected_paths`` globs, falling back to ``DEFAULT_PROTECTED_PATHS``."""
    if not isinstance(cfg, dict):
        return DEFAULT_PROTECTED_PATHS
    sec = cfg.get("security")
    if not isinstance(sec, dict):
        return DEFAULT_PROTECTED_PATHS
    raw = sec.get("protected_paths")
    cleaned = _normalize_str_list(raw)
    return tuple(cleaned) if cleaned else DEFAULT_PROTECTED_PATHS


def evaluate_messaging_policy(role: str, policy: str, *, is_broadcast: bool = True) -> str:
    """Pure finite decision matrix for messaging authorization.

    Returns one of ``"approved"``, ``"pending_moderation"``, or ``"denied"``.
    Fail-closed on unknown roles or unknown policies.
    """
    role_norm = str(role or "").strip().lower()
    policy_norm = str(policy or "").strip().lower()
    return MESSAGING_POLICY_MATRIX.get((role_norm, policy_norm, bool(is_broadcast)), "denied")


def can_approve_moderation(role: str) -> bool:
    """Return True iff ``role`` has authority to approve or reject moderated messages."""
    return str(role or "").strip().lower() == "leader"


def can_override_pause(role: str) -> bool:
    """Return True iff ``role`` has authority to override or lift a global pause."""
    return str(role or "").strip().lower() == "leader"


def can_manage_team(role: str) -> bool:
    """Return True iff ``role`` has authority to create/accept invites or revoke team members."""
    return str(role or "").strip().lower() == "leader"


def load_reclaim_config(cfg: dict[str, Any] | None) -> dict[str, Any]:
    """Parse optional ``reclaim:`` auto-reclaim policy block with safe defaults."""
    defaults: dict[str, Any] = {
        "auto_reclaim_enabled": False,
        "idle_timeout_minutes": 60,
        "blocking_timeout_minutes": 30,
        "max_blocking_claim_minutes": None,
        "local_stall_minutes": 20,
        "local_dirty_action": "block",
        "remote_uncommitted_action": "todo",
        "boost_blocking_priority": True,
        "notify_board": True,
        "retry_loop_threshold": 5,
    }
    if not isinstance(cfg, dict):
        return defaults
    raw = cfg.get("reclaim")
    if not isinstance(raw, dict) or not raw:
        return defaults

    def _pos_int(val: Any, default: int) -> int:
        if val is None or isinstance(val, bool):
            return default
        try:
            parsed = int(val)
        except (TypeError, ValueError):
            return default
        return max(1, parsed)

    def _nonneg_int(val: Any, default: int) -> int:
        if val is None or isinstance(val, bool):
            return default
        try:
            parsed = int(val)
        except (TypeError, ValueError):
            return default
        return max(0, parsed)

    def _opt_pos_int(val: Any) -> int | None:
        if val is None or isinstance(val, bool) or str(val).strip() == "":
            return None
        try:
            parsed = int(val)
        except (TypeError, ValueError):
            return None
        return parsed if parsed > 0 else None

    out = dict(defaults)
    if "auto_reclaim_enabled" in raw and raw["auto_reclaim_enabled"] is not None:
        out["auto_reclaim_enabled"] = bool(raw["auto_reclaim_enabled"])
    if "idle_timeout_minutes" in raw:
        out["idle_timeout_minutes"] = _pos_int(raw["idle_timeout_minutes"], 60)
    if "blocking_timeout_minutes" in raw:
        out["blocking_timeout_minutes"] = _pos_int(raw["blocking_timeout_minutes"], 30)
    if "max_blocking_claim_minutes" in raw:
        out["max_blocking_claim_minutes"] = _opt_pos_int(raw["max_blocking_claim_minutes"])
    if "local_stall_minutes" in raw:
        out["local_stall_minutes"] = _pos_int(raw["local_stall_minutes"], 20)
    if "local_dirty_action" in raw and raw["local_dirty_action"] is not None:
        act = str(raw["local_dirty_action"]).strip().lower()
        if act in ("block", "todo"):
            out["local_dirty_action"] = act
    if "remote_uncommitted_action" in raw and raw["remote_uncommitted_action"] is not None:
        ract = str(raw["remote_uncommitted_action"]).strip().lower()
        if ract in ("todo", "block"):
            out["remote_uncommitted_action"] = ract
    if "boost_blocking_priority" in raw and raw["boost_blocking_priority"] is not None:
        out["boost_blocking_priority"] = bool(raw["boost_blocking_priority"])
    if "notify_board" in raw and raw["notify_board"] is not None:
        out["notify_board"] = bool(raw["notify_board"])
    if "retry_loop_threshold" in raw:
        out["retry_loop_threshold"] = _nonneg_int(raw["retry_loop_threshold"], 5)
    return out


DEFAULT_UPSTREAM_REPO = "novaspivack/eos"
_UPSTREAM_REPO_RE = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$")


def load_updates_config(cfg: dict[str, Any] | None) -> dict[str, Any]:
    """Parse optional ``updates:`` block with strictly opt-in defaults.

    ``check_enabled`` defaults to ``False`` so EOS never performs network calls
    or version checks unless the repository explicitly opts in.
    """
    defaults: dict[str, Any] = {
        "check_enabled": False,
        "upstream_repo": DEFAULT_UPSTREAM_REPO,
    }
    if not isinstance(cfg, dict):
        return defaults
    raw = cfg.get("updates")
    if not isinstance(raw, dict) or not raw:
        return defaults
    out = dict(defaults)
    if "check_enabled" in raw and raw["check_enabled"] is not None:
        val = raw["check_enabled"]
        if isinstance(val, str):
            out["check_enabled"] = val.strip().lower() in ("1", "true", "yes", "on")
        else:
            out["check_enabled"] = bool(val)
    if "upstream_repo" in raw and raw["upstream_repo"] is not None:
        repo = str(raw["upstream_repo"]).strip().strip("/")
        if _UPSTREAM_REPO_RE.fullmatch(repo):
            out["upstream_repo"] = repo
    return out


# ---------------------------------------------------------------------------
# Metaswarm Master Orchestrator configuration & Master Policy loading
# ---------------------------------------------------------------------------

MASTER_POLICY_ENV_VAR = "EOS_MASTER_POLICY_PATH"
VALID_ORCHESTRATOR_LEADER_TYPES = ("human", "agent")
VALID_ORCHESTRATOR_ESCALATION_TARGETS = ("human", "parent_orchestrator")
VALID_AUTHORITY_LEVELS = ("escalate_and_wait", "decide_and_notify", "auto_decide")


def _master_policy_env_override_allowed(allow_env_override: bool | None = None) -> bool:
    if allow_env_override is not None:
        return bool(allow_env_override)
    return bool(os.environ.get("PYTEST_CURRENT_TEST", "").strip())


def master_policy_path(*, allow_env_override: bool | None = None) -> Path:
    """Return path to optional user-level Master Policy YAML (``~/.eos/master_policy.yaml``)."""
    override = os.environ.get(MASTER_POLICY_ENV_VAR, "").strip()
    if override:
        if _master_policy_env_override_allowed(allow_env_override):
            return Path(override).expanduser().resolve()
        warnings.warn(
            f"Ignoring {MASTER_POLICY_ENV_VAR} outside test mode; using default global master_policy.yaml",
            RuntimeWarning,
            stacklevel=2,
        )
    global_home = os.environ.get("EOS_GLOBAL_HOME", "").strip()
    if global_home:
        return (Path(global_home).expanduser().resolve() / "master_policy.yaml").resolve()
    return (Path.home() / ".eos" / "master_policy.yaml").resolve()


def load_master_policy(
    path: Path | str | None = None,
    *,
    allow_env_override: bool | None = None,
) -> dict[str, Any]:
    """Load optional user-level Master Policy YAML (``~/.eos/master_policy.yaml``).

    Returns ``{}`` when the file is absent; raises ``EosConfigError`` when malformed.
    """
    target = (
        Path(path).expanduser().resolve()
        if path is not None
        else master_policy_path(allow_env_override=allow_env_override)
    )
    if not target.is_file():
        return {}
    try:
        raw_text = target.read_text(encoding="utf-8")
    except OSError as exc:
        raise EosConfigError(f"Failed to read Master Policy at {target}: {exc}") from exc
    if not raw_text.strip():
        return {}
    try:
        loaded = yaml_safe_load(raw_text)
    except yaml.YAMLError as exc:
        raise EosConfigError(f"Invalid YAML in Master Policy {target}: {exc}") from exc
    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise EosConfigError(f"Master Policy {target} must be a YAML mapping, got {type(loaded).__name__}")
    # Support either top-level fields or nested under `orchestrator:`
    nested = loaded.get("orchestrator")
    if isinstance(nested, dict) and len(loaded) == 1:
        return dict(nested)
    merged = dict(loaded)
    if isinstance(nested, dict):
        for k, v in nested.items():
            merged.setdefault(k, v)
    return merged


def _coerce_opt_bool(val: Any) -> bool | None:
    if val is None:
        return None
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        low = val.strip().lower()
        if low in ("1", "true", "yes", "on"):
            return True
        if low in ("0", "false", "no", "off"):
            return False
    return bool(val)


def load_orchestrator_config(cfg: dict[str, Any] | None) -> dict[str, Any]:
    """Parse optional ``orchestrator:`` block with tool-agnostic solo/multi_user defaults.

    - ``multi_user`` mode: ``enabled`` defaults to ``True`` (conservative safe defaults).
    - ``solo`` mode: ``enabled`` defaults to ``False`` (zero overhead, 1-line opt-in ``enabled: true``).
    - 1-switch kill-switch: explicit ``orchestrator.enabled: false`` always disables orchestration.
    """
    multi_user = is_multi_user_mode(cfg)
    default_enabled = True if multi_user else False
    raw_orch = cfg.get("orchestrator") if isinstance(cfg, dict) else None
    raw = dict(raw_orch) if isinstance(raw_orch, dict) else {}

    explicit_enabled = _coerce_opt_bool(raw.get("enabled")) if "enabled" in raw else None
    enabled = explicit_enabled if explicit_enabled is not None else default_enabled

    leader_type = str(raw.get("leader_type") or "human").strip().lower()
    if leader_type not in VALID_ORCHESTRATOR_LEADER_TYPES:
        leader_type = "human"

    escalation_target = str(raw.get("escalation_target") or "human").strip().lower()
    if escalation_target not in VALID_ORCHESTRATOR_ESCALATION_TARGETS:
        escalation_target = "human"

    depth_raw = raw.get("max_escalation_depth", 3)
    try:
        max_depth = max(1, int(depth_raw)) if depth_raw is not None and not isinstance(depth_raw, bool) else 3
    except (TypeError, ValueError):
        max_depth = 3

    top_skeptic = dict(cfg.get("skeptic") or {}) if isinstance(cfg, dict) and isinstance(cfg.get("skeptic"), dict) else {}
    orch_skeptic = dict(raw.get("skeptic") or {}) if isinstance(raw.get("skeptic"), dict) else {}
    merged_skeptic = {**top_skeptic, **orch_skeptic}

    return {
        "enabled": enabled,
        "explicit_enabled": explicit_enabled,
        "mode": "multi_user" if multi_user else "solo",
        "leader_type": leader_type,
        "leader_id": str(raw.get("leader_id") or "").strip(),
        "escalation_target": escalation_target,
        "parent_repo": str(raw.get("parent_repo") or "").strip() or None,
        "parent_channel": str(raw.get("parent_channel") or "").strip() or None,
        "parent_agent_id": str(raw.get("parent_agent_id") or "").strip() or None,
        "max_escalation_depth": max_depth,
        "root_human_handle": str(raw.get("root_human_handle") or "").strip() or None,
        "default_ceiling": str(raw.get("default_ceiling") or "").strip().lower() or None,
        "authority_matrix": dict(raw.get("authority_matrix") or {}) if isinstance(raw.get("authority_matrix"), dict) else {},
        "circuit_breaker": dict(raw.get("circuit_breaker") or {}) if isinstance(raw.get("circuit_breaker"), dict) else {},
        "skeptic": merged_skeptic,
    }


DEFAULT_RECOMMENDED_PAIRINGS: dict[str, str] = {
    "google_gemini": "anthropic_claude",
    "anthropic_claude": "google_gemini",
    "openai": "anthropic_claude",
}


def load_skeptic_config(cfg: dict[str, Any] | None) -> dict[str, Any]:
    """Parse optional ``skeptic:`` (or ``orchestrator.skeptic:``) settings with safe opt-in defaults.

    Works in both ``solo`` and ``multi_user`` modes:
    - ``enabled``: explicit solo opt-in to run ``orchestrator skeptic`` without enabling the full orchestrator
    - ``auto_on_done``: opt-in (default ``False``) to run Skeptic QA automatically when a card transitions to ``done``
    - ``require_different_agent``: opt-in (default ``False``) to reject/flag self-audit when the skeptic matches the card worker
    - ``require_different_model_family``: opt-in (default ``False``) to enforce ``Writer != Auditor`` across model families
    - ``allow_unknown_model_family``: opt-in (default ``False``) to allow unrecognized custom model names
    - ``enforce_cross_model_attestation``: fail-closed (default ``True``) to reject declared family vs local tool conflicts
    - ``allowed_writer_models`` / ``allowed_auditor_models``: optional allowlists of model IDs or canonical families
    - ``recommended_auditor_model`` / ``recommended_pairings``: optional pairing hints surfaced on self-audit/same-family defects
    - ``preferred_model``: optional advisory model/provider name for independent skeptic/audit passes
    """
    defaults: dict[str, Any] = {
        "enabled": None,
        "auto_on_done": False,
        "require_different_agent": False,
        "require_different_model_family": False,
        "allow_unknown_model_family": False,
        "enforce_cross_model_attestation": True,
        "require_evidence_files": False,
        "preferred_model": "",
        "allowed_writer_models": [],
        "allowed_auditor_models": [],
        "recommended_auditor_model": None,
        "recommended_pairings": dict(DEFAULT_RECOMMENDED_PAIRINGS),
        "reopen_on_defect": True,
        "open_bug_on_defect": True,
        "require_acceptance_section": True,
        "require_test_run_record": True,
        "require_fresh_evidence": True,
    }
    if not isinstance(cfg, dict):
        return defaults
    top = cfg.get("skeptic")
    orch = cfg.get("orchestrator")
    orch_sk = orch.get("skeptic") if isinstance(orch, dict) else None
    merged_raw: dict[str, Any] = {}
    if isinstance(top, dict):
        merged_raw.update(top)
    if isinstance(orch_sk, dict):
        merged_raw.update(orch_sk)
    if not merged_raw:
        return defaults

    out = dict(defaults)
    for bkey in (
        "auto_on_done",
        "require_different_agent",
        "require_different_model_family",
        "allow_unknown_model_family",
        "enforce_cross_model_attestation",
        "require_evidence_files",
        "reopen_on_defect",
        "open_bug_on_defect",
        "require_acceptance_section",
        "require_test_run_record",
        "require_fresh_evidence",
    ):
        if bkey in merged_raw and merged_raw[bkey] is not None:
            coerced = _coerce_opt_bool(merged_raw[bkey])
            if coerced is not None:
                out[bkey] = coerced
    if "enabled" in merged_raw and merged_raw["enabled"] is not None:
        out["enabled"] = _coerce_opt_bool(merged_raw["enabled"])
    if "preferred_model" in merged_raw and merged_raw["preferred_model"] is not None:
        out["preferred_model"] = str(merged_raw["preferred_model"]).strip()
    if "recommended_auditor_model" in merged_raw:
        raw_rec = merged_raw["recommended_auditor_model"]
        out["recommended_auditor_model"] = str(raw_rec).strip() or None if raw_rec is not None else None
    for lkey in ("allowed_writer_models", "allowed_auditor_models"):
        if lkey in merged_raw and merged_raw[lkey] is not None:
            raw_list = merged_raw[lkey]
            if isinstance(raw_list, (list, tuple)):
                out[lkey] = [str(item).strip() for item in raw_list if item is not None and str(item).strip()]
    if "recommended_pairings" in merged_raw and merged_raw["recommended_pairings"] is not None:
        raw_pairings = merged_raw["recommended_pairings"]
        if isinstance(raw_pairings, dict):
            parsed_pairings: dict[str, Any] = {}
            for pk, pv in raw_pairings.items():
                if pk is None or pv is None:
                    continue
                k_clean = str(pk).strip()
                if not k_clean:
                    continue
                if isinstance(pv, (list, tuple)):
                    parsed_pairings[k_clean] = [str(x).strip() for x in pv if x is not None and str(x).strip()]
                else:
                    v_clean = str(pv).strip()
                    if v_clean:
                        parsed_pairings[k_clean] = v_clean
            out["recommended_pairings"] = parsed_pairings
        elif isinstance(raw_pairings, (list, tuple)):
            out["recommended_pairings"] = list(raw_pairings)
    return out


def validate_skeptic_config(cfg: dict[str, Any] | None) -> list[str]:
    """Validate optional ``skeptic:`` and ``orchestrator.skeptic:`` blocks."""
    if cfg is None or not isinstance(cfg, dict):
        return []
    errors: list[str] = []
    blocks: list[tuple[str, Any]] = []
    if "skeptic" in cfg and cfg["skeptic"] is not None:
        blocks.append(("skeptic", cfg["skeptic"]))
    orch = cfg.get("orchestrator")
    if isinstance(orch, dict) and "skeptic" in orch and orch["skeptic"] is not None:
        blocks.append(("orchestrator.skeptic", orch["skeptic"]))
    bool_keys = (
        "enabled",
        "auto_on_done",
        "require_different_agent",
        "require_different_model_family",
        "allow_unknown_model_family",
        "enforce_cross_model_attestation",
        "require_evidence_files",
        "reopen_on_defect",
        "open_bug_on_defect",
        "require_acceptance_section",
        "require_test_run_record",
        "require_fresh_evidence",
    )
    for label, blk in blocks:
        if not isinstance(blk, dict):
            errors.append(f"{label} must be a mapping")
            continue
        for bk in bool_keys:
            if bk in blk and blk[bk] is not None and not isinstance(blk[bk], bool):
                errors.append(f"{label}.{bk} must be a boolean")
        if "preferred_model" in blk and blk["preferred_model"] is not None and not isinstance(blk["preferred_model"], str):
            errors.append(f"{label}.preferred_model must be a string")
        if (
            "recommended_auditor_model" in blk
            and blk["recommended_auditor_model"] is not None
            and not isinstance(blk["recommended_auditor_model"], str)
        ):
            errors.append(f"{label}.recommended_auditor_model must be a string or null")
        for lkey in ("allowed_writer_models", "allowed_auditor_models"):
            if lkey in blk and blk[lkey] is not None:
                val = blk[lkey]
                if not isinstance(val, list) or not all(isinstance(x, str) and x.strip() for x in val):
                    errors.append(f"{label}.{lkey} must be a list of non-empty strings")
        if "recommended_pairings" in blk and blk["recommended_pairings"] is not None:
            rp = blk["recommended_pairings"]
            if isinstance(rp, dict):
                for pk, pv in rp.items():
                    if not isinstance(pk, str) or not pk.strip():
                        errors.append(f"{label}.recommended_pairings keys must be non-empty strings")
                    elif isinstance(pv, list):
                        if not all(isinstance(x, str) and x.strip() for x in pv):
                            errors.append(f"{label}.recommended_pairings[{pk!r}] list items must be non-empty strings")
                    elif not isinstance(pv, str) or not pv.strip():
                        errors.append(f"{label}.recommended_pairings[{pk!r}] must be a non-empty string or list of strings")
            elif isinstance(rp, list):
                for item in rp:
                    if isinstance(item, (list, tuple)):
                        if len(item) != 2 or not all(isinstance(x, str) and x.strip() for x in item):
                            errors.append(f"{label}.recommended_pairings list pairs must be 2 non-empty strings")
                    elif isinstance(item, dict):
                        if not item:
                            errors.append(f"{label}.recommended_pairings dict entries must be non-empty")
                    else:
                        errors.append(f"{label}.recommended_pairings list entries must be [writer, auditor] pairs or mappings")
            else:
                errors.append(f"{label}.recommended_pairings must be a mapping or list")
    return errors


def validate_pr_proof_config(cfg: dict[str, Any] | None) -> list[str]:
    """Validate optional ``pr_proof:`` block in ``eos_repo_config.yaml``."""
    if cfg is None:
        return []
    if not isinstance(cfg, dict):
        return ["Configuration must be a YAML mapping"]
    raw = cfg.get("pr_proof")
    if raw is None or raw == {}:
        return []
    if not isinstance(raw, dict):
        return ["pr_proof must be a mapping"]

    errors: list[str] = []
    bool_keys = (
        "strict_scope",
        "require_cross_model",
        "require_head_match",
        "allow_unlinked_prs",
        "case_insensitive",
        "require_signed_commits",
    )
    known_keys = set(bool_keys) | {"allowed_unowned_globs"}
    unknown = sorted(k for k in raw if str(k) not in known_keys)
    if unknown:
        errors.append(f"pr_proof has unknown key(s): {', '.join(str(k) for k in unknown)}")
    for bk in bool_keys:
        if bk in raw and raw[bk] is not None and not isinstance(raw[bk], bool):
            errors.append(f"pr_proof.{bk} must be a boolean")
    if "allowed_unowned_globs" in raw and raw["allowed_unowned_globs"] is not None:
        globs = raw["allowed_unowned_globs"]
        if not isinstance(globs, list) or not all(isinstance(g, str) and g.strip() for g in globs):
            errors.append("pr_proof.allowed_unowned_globs must be a list of non-empty glob strings")
        else:
            for g in globs:
                norm_g = g.strip().replace("\\", "/")
                if norm_g.startswith("/") or ".." in Path(norm_g).parts:
                    errors.append(f"pr_proof.allowed_unowned_globs entry {g!r} must be a repo-relative path without '..'")
    return errors


def validate_orchestrator_config(cfg: dict[str, Any] | None) -> list[str]:
    """Validate optional ``orchestrator:`` block and return human-readable error strings."""
    if cfg is None:
        return []
    if not isinstance(cfg, dict):
        return ["Configuration must be a YAML mapping"]
    raw = cfg.get("orchestrator")
    if raw is None or raw == {}:
        return []
    if not isinstance(raw, dict):
        return ["orchestrator must be a mapping"]

    errors: list[str] = []
    if "enabled" in raw and raw["enabled"] is not None and not isinstance(raw["enabled"], bool):
        errors.append("orchestrator.enabled must be a boolean")

    if "leader_type" in raw and raw["leader_type"] is not None:
        lt = str(raw["leader_type"]).strip().lower()
        if lt not in VALID_ORCHESTRATOR_LEADER_TYPES:
            errors.append(
                f"orchestrator.leader_type {lt!r} is invalid (expected {', '.join(VALID_ORCHESTRATOR_LEADER_TYPES)})"
            )

    if "escalation_target" in raw and raw["escalation_target"] is not None:
        et = str(raw["escalation_target"]).strip().lower()
        if et not in VALID_ORCHESTRATOR_ESCALATION_TARGETS:
            errors.append(
                f"orchestrator.escalation_target {et!r} is invalid "
                f"(expected {', '.join(VALID_ORCHESTRATOR_ESCALATION_TARGETS)})"
            )

    if "max_escalation_depth" in raw and raw["max_escalation_depth"] is not None:
        val = raw["max_escalation_depth"]
        if isinstance(val, bool) or not isinstance(val, int) or val < 1:
            errors.append("orchestrator.max_escalation_depth must be an integer >= 1")

    if "default_ceiling" in raw and raw["default_ceiling"] is not None:
        dc = str(raw["default_ceiling"]).strip().lower()
        if dc and dc not in VALID_AUTHORITY_LEVELS:
            errors.append(
                f"orchestrator.default_ceiling {dc!r} is invalid "
                f"(expected {', '.join(VALID_AUTHORITY_LEVELS)})"
            )

    matrix = raw.get("authority_matrix")
    if matrix is not None:
        if not isinstance(matrix, dict):
            errors.append("orchestrator.authority_matrix must be a mapping")
        else:
            for k, v in matrix.items():
                lvl = str(v or "").strip().lower()
                if lvl not in VALID_AUTHORITY_LEVELS:
                    errors.append(
                        f"orchestrator.authority_matrix[{k!r}] = {v!r} is invalid "
                        f"(expected {', '.join(VALID_AUTHORITY_LEVELS)})"
                    )
    return errors


# ---------------------------------------------------------------------------
# v1.7.0 Autopilot, Reflex & Budget-Pacing Declarative Config & Clamping
# ---------------------------------------------------------------------------

DEFAULT_AUTOPILOT_PROFILE = "basic"
DEFAULT_AUTOPILOT_MAX_WORKERS = 1
DEFAULT_REFLEX_MAX_HOPS = 3
MIN_REFLEX_MAX_HOPS = 1
MAX_REFLEX_MAX_HOPS = 20
DEFAULT_REFLEX_COOLDOWN_SECONDS = 60
MIN_REFLEX_COOLDOWN_SECONDS = 0
MAX_REFLEX_COOLDOWN_SECONDS = 86400
DEFAULT_REFLEX_SLOT_CAP = 4
MIN_REFLEX_SLOT_CAP = 1
MAX_REFLEX_SLOT_CAP = 64
DEFAULT_REFLEX_STALE_CLAIM_SECONDS = 1800
DEFAULT_BUDGET_DAILY_CAP_USD = 20.0
DEFAULT_BUDGET_AMBER_PCT = 0.60
DEFAULT_BUDGET_ORANGE_PCT = 0.80
DEFAULT_BUDGET_RED_PCT = 0.95


def _clamp_int_bound(raw: Any, *, default: int, minimum: int, maximum: int) -> int:
    if raw is None or isinstance(raw, bool):
        return default
    try:
        val = int(raw)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, val))


def _positive_finite_float(raw: Any) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val) or val <= 0.0:
        return None
    return val


def _fraction_float(raw: Any, *, default: float) -> float:
    if raw is None or isinstance(raw, bool):
        return default
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(val) or val <= 0.0:
        return default
    if val > 1.0:
        return 1.0
    return val


def _raw_master_policy_path(*, allow_env_override: bool | None = None) -> Path:
    override = os.environ.get(MASTER_POLICY_ENV_VAR, "").strip()
    if override and _master_policy_env_override_allowed(allow_env_override):
        return Path(override).expanduser()
    global_home = os.environ.get("EOS_GLOBAL_HOME", "").strip()
    if global_home:
        return Path(global_home).expanduser() / "master_policy.yaml"
    return Path.home() / ".eos" / "master_policy.yaml"


def _resolve_master_policy_for_clamp(
    master_policy: dict[str, Any] | None,
    *,
    allow_env_override: bool | None = None,
) -> dict[str, Any]:
    if master_policy is not None:
        return dict(master_policy) if isinstance(master_policy, dict) else {}
    raw_mp = _raw_master_policy_path(allow_env_override=allow_env_override)
    # Reject symlinked leaf OR symlinked EOS_GLOBAL_HOME / ~/.eos parent directory.
    check_dirs: list[Path] = [raw_mp.parent]
    global_home = os.environ.get("EOS_GLOBAL_HOME", "").strip()
    if global_home:
        check_dirs.append(Path(global_home).expanduser())
    else:
        check_dirs.append(Path.home() / ".eos")
    for cand in check_dirs:
        if os.path.islink(str(cand)) or cand.is_symlink():
            raise EosConfigError(f"Refusing symlinked Master Policy directory at {cand}")
    if os.path.islink(str(raw_mp)) or raw_mp.is_symlink():
        raise EosConfigError(f"Refusing symlinked Master Policy at {raw_mp}")
    return load_master_policy(allow_env_override=allow_env_override)


VALID_PRIVACY_POSTURES: tuple[str, ...] = (
    "public",
    "private_may_publish",
    "private_team",
    "local_only",
)


def load_master_privacy_config(
    posture: str | None = None,
    *,
    master_policy: dict[str, Any] | None = None,
    allow_env_override: bool | None = None,
) -> dict[str, Any]:
    """Resolve posture-scoped ``defaults_by_posture`` and monotonic ``hard_floor`` from Master Policy."""
    mp = _resolve_master_policy_for_clamp(master_policy, allow_env_override=allow_env_override)
    raw_priv = mp.get("privacy")
    priv = dict(raw_priv) if isinstance(raw_priv, dict) else {}
    defaults_map = priv.get("defaults_by_posture")
    posture_defaults: dict[str, Any] = {}
    if isinstance(defaults_map, dict) and posture:
        clean_p = str(posture).strip().lower()
        if isinstance(defaults_map.get(clean_p), dict):
            posture_defaults = dict(defaults_map[clean_p])
    hard_floor = dict(priv.get("hard_floor")) if isinstance(priv.get("hard_floor"), dict) else {}
    legacy_priv = {k: v for k, v in priv.items() if k not in ("defaults_by_posture", "hard_floor")}
    return {
        "defaults_by_posture": posture_defaults,
        "hard_floor": hard_floor,
        "privacy": legacy_priv,
    }


def validate_privacy_config(cfg: dict[str, Any] | None) -> list[str]:
    """Validate optional ``privacy:`` block in ``eos_repo_config.yaml``."""
    if cfg is None:
        return []
    if not isinstance(cfg, dict):
        return ["Configuration must be a YAML mapping"]
    raw = cfg.get("privacy")
    if raw is None or raw == {}:
        return []
    if not isinstance(raw, dict):
        return ["privacy must be a mapping"]
    errors: list[str] = []
    if "repo_posture" in raw and raw["repo_posture"] is not None:
        rp = raw["repo_posture"]
        if not isinstance(rp, str) or rp.strip().lower() not in VALID_PRIVACY_POSTURES:
            errors.append(
                f"privacy.repo_posture must be one of {', '.join(VALID_PRIVACY_POSTURES)}"
            )
    for bk in ("auto_redirect_enabled", "strict_pinning"):
        if bk in raw and raw[bk] is not None and not isinstance(raw[bk], bool):
            errors.append(f"privacy.{bk} must be a boolean")
    for lk in (
        "force_private_categories",
        "force_private_streams",
        "force_private_tags",
        "private_departments",
        "allowed_public_emails",
    ):
        if lk in raw and raw[lk] is not None:
            lv = raw[lk]
            if not isinstance(lv, list) or not all(isinstance(x, str) and x.strip() for x in lv):
                errors.append(f"privacy.{lk} must be a list of non-empty strings")
    return errors


def load_autopilot_config(
    cfg: dict[str, Any] | None = None,
    *,
    master_policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Parse optional ``autopilot:`` block with opt-in disabled defaults and monotonic clamping.

    Autopilot is strictly opt-in (``enabled: False`` by default) and can only be tightened
    by ``master_policy.yaml`` (never loosened).
    """
    raw_cfg = cfg if isinstance(cfg, dict) else {}
    raw_ap = raw_cfg.get("autopilot")
    ap = dict(raw_ap) if isinstance(raw_ap, dict) else {}
    mp = _resolve_master_policy_for_clamp(master_policy)
    mp_ap_raw = mp.get("autopilot")
    mp_ap = dict(mp_ap_raw) if isinstance(mp_ap_raw, dict) else {}

    in_modules = "autopilot" in enabled_modules(config=raw_cfg) if raw_cfg else False
    explicit_enabled = _coerce_opt_bool(ap.get("enabled")) if "enabled" in ap and ap.get("enabled") is not None else None
    if explicit_enabled is False:
        enabled = False
    elif explicit_enabled is True or in_modules:
        enabled = True
    else:
        enabled = False

    # Master policy monotonic enabled clamp (can only disable; neither nested nor top-level shadows)
    for mp_src in (mp_ap, mp):
        if "enabled" in mp_src and mp_src.get("enabled") is not None:
            if _coerce_opt_bool(mp_src.get("enabled")) is False:
                enabled = False

    profile = DEFAULT_AUTOPILOT_PROFILE
    raw_prof = ap.get("profile")
    if isinstance(raw_prof, str):
        clean_prof = raw_prof.strip()
        if clean_prof and "/" not in clean_prof and "\\" not in clean_prof and ".." not in clean_prof:
            profile = clean_prof

    max_workers = _clamp_int_bound(ap.get("max_workers"), default=DEFAULT_AUTOPILOT_MAX_WORKERS, minimum=1, maximum=64)
    for mp_src in (mp_ap, mp):
        if "max_workers" in mp_src and mp_src["max_workers"] is not None:
            mp_mw = _clamp_int_bound(mp_src["max_workers"], default=max_workers, minimum=1, maximum=64)
            max_workers = min(max_workers, mp_mw)

    req_wt = True
    if "require_worktree_isolation" in ap and ap["require_worktree_isolation"] is not None:
        coerced_wt = _coerce_opt_bool(ap["require_worktree_isolation"])
        if coerced_wt is not None:
            req_wt = coerced_wt
    for mp_src in (mp_ap, mp):
        if mp_src.get("require_worktree_isolation") is True:
            req_wt = True

    allow_spi = True
    if "allow_spi_plugins" in ap and ap["allow_spi_plugins"] is not None:
        coerced_spi = _coerce_opt_bool(ap["allow_spi_plugins"])
        if coerced_spi is not None:
            allow_spi = coerced_spi
    for mp_src in (mp_ap, mp):
        if mp_src.get("allow_spi_plugins") is False:
            allow_spi = False

    cap_candidates: list[float] = []
    for src in (ap, mp_ap, mp):
        for key in ("daily_cap_usd", "max_daily_cap_usd", "max_daily_cost_usd"):
            cand = _positive_finite_float(src.get(key))
            if cand is not None:
                cap_candidates.append(cand)
    daily_cap_usd = min(cap_candidates) if cap_candidates else None

    _DENY_KEYS = ("deny", "denied_capabilities", "deny_capabilities")
    deny_caps: set[str] = set()
    for src in (ap, mp_ap, mp):
        for _k in _DENY_KEYS:
            if _k in src and src[_k] is not None:
                deny_caps.update(_normalize_str_list(src[_k], lowercase=True))

    _ALLOW_KEYS = ("allow", "allow_capabilities", "allowed_capabilities")
    ap_has_allow = False
    allow_caps: list[str] = []
    for _k in _ALLOW_KEYS:
        if _k in ap and ap[_k] is not None:
            cur_ap_allow = _normalize_str_list(ap[_k], lowercase=True)
            if not ap_has_allow:
                allow_caps = cur_ap_allow
                ap_has_allow = True
            else:
                allow_caps = [c for c in allow_caps if c in cur_ap_allow]

    mp_has_allow = False
    mp_allow_list: list[str] = []
    for mp_src in (mp_ap, mp):
        for _k in _ALLOW_KEYS:
            if _k in mp_src and mp_src[_k] is not None:
                cur_mp_allow = _normalize_str_list(mp_src[_k], lowercase=True)
                if not mp_has_allow:
                    mp_allow_list = cur_mp_allow
                    mp_has_allow = True
                else:
                    mp_allow_list = [c for c in mp_allow_list if c in cur_mp_allow]

    if mp_has_allow:
        if ap_has_allow:
            allow_caps = [c for c in allow_caps if c in mp_allow_list]
        else:
            allow_caps = list(mp_allow_list)
    if deny_caps:
        allow_caps = [c for c in allow_caps if c not in deny_caps]

    return {
        "enabled": enabled,
        "explicit_enabled": explicit_enabled,
        "profile": profile,
        "max_workers": max_workers,
        "require_worktree_isolation": req_wt,
        "allow_spi_plugins": allow_spi,
        "daily_cap_usd": daily_cap_usd,
        "allow_capabilities": allow_caps,
        "deny_capabilities": sorted(deny_caps),
    }


def validate_autopilot_config(cfg: dict[str, Any] | None) -> list[str]:
    """Validate optional ``autopilot:`` block in ``eos_repo_config.yaml``."""
    if cfg is None:
        return []
    if not isinstance(cfg, dict):
        return ["Configuration must be a YAML mapping"]
    raw = cfg.get("autopilot")
    if raw is None or raw == {}:
        return []
    if not isinstance(raw, dict):
        return ["autopilot must be a mapping"]

    errors: list[str] = []
    for bk in ("enabled", "require_worktree_isolation", "allow_spi_plugins"):
        if bk in raw and raw[bk] is not None and not isinstance(raw[bk], bool):
            errors.append(f"autopilot.{bk} must be a boolean")
    if "max_workers" in raw and raw["max_workers"] is not None:
        mw = raw["max_workers"]
        if isinstance(mw, bool) or not isinstance(mw, int) or mw < 1:
            errors.append("autopilot.max_workers must be an integer >= 1")
    if "profile" in raw and raw["profile"] is not None:
        pr = raw["profile"]
        if not isinstance(pr, str) or not pr.strip() or "/" in pr or "\\" in pr or ".." in pr:
            errors.append("autopilot.profile must be a safe non-empty profile name string")
    for ck in ("daily_cap_usd", "max_daily_cap_usd"):
        if ck in raw and raw[ck] is not None:
            cv = raw[ck]
            if isinstance(cv, bool) or not isinstance(cv, (int, float)) or not math.isfinite(float(cv)) or float(cv) <= 0:
                errors.append(f"autopilot.{ck} must be a positive finite number")
    for lk in ("allow", "allow_capabilities", "allowed_capabilities", "deny", "deny_capabilities", "denied_capabilities"):
        if lk in raw and raw[lk] is not None:
            lv = raw[lk]
            if not isinstance(lv, list) or not all(isinstance(x, str) and x.strip() for x in lv):
                errors.append(f"autopilot.{lk} must be a list of non-empty strings")
    return errors


def load_reflex_config(
    cfg: dict[str, Any] | None = None,
    *,
    master_policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Parse optional ``reflex:`` block with safe defaults and monotonic clamping."""
    raw_cfg = cfg if isinstance(cfg, dict) else {}
    raw_rx = raw_cfg.get("reflex")
    rx = dict(raw_rx) if isinstance(raw_rx, dict) else {}
    mp = _resolve_master_policy_for_clamp(master_policy)
    mp_ap = mp.get("autopilot") if isinstance(mp.get("autopilot"), dict) else {}
    mp_rx_candidates = [
        src for src in (mp.get("reflex"), mp_ap.get("reflex")) if isinstance(src, dict)
    ]

    max_hops = _clamp_int_bound(
        rx.get("max_reflex_hops"),
        default=DEFAULT_REFLEX_MAX_HOPS,
        minimum=MIN_REFLEX_MAX_HOPS,
        maximum=MAX_REFLEX_MAX_HOPS,
    )
    cooldown_seconds = _clamp_int_bound(
        rx.get("cooldown_seconds"),
        default=DEFAULT_REFLEX_COOLDOWN_SECONDS,
        minimum=MIN_REFLEX_COOLDOWN_SECONDS,
        maximum=MAX_REFLEX_COOLDOWN_SECONDS,
    )
    slot_cap = _clamp_int_bound(
        rx.get("slot_cap"),
        default=DEFAULT_REFLEX_SLOT_CAP,
        minimum=MIN_REFLEX_SLOT_CAP,
        maximum=MAX_REFLEX_SLOT_CAP,
    )
    stale_claim_seconds = _clamp_int_bound(
        rx.get("stale_claim_seconds"),
        default=DEFAULT_REFLEX_STALE_CLAIM_SECONDS,
        minimum=60,
        maximum=86400 * 7,
    )

    for mp_rx in mp_rx_candidates:
        if "max_reflex_hops" in mp_rx and mp_rx["max_reflex_hops"] is not None:
            mp_hops = _clamp_int_bound(
                mp_rx["max_reflex_hops"],
                default=max_hops,
                minimum=MIN_REFLEX_MAX_HOPS,
                maximum=MAX_REFLEX_MAX_HOPS,
            )
            max_hops = min(max_hops, mp_hops)
        if "cooldown_seconds" in mp_rx and mp_rx["cooldown_seconds"] is not None:
            mp_cd = _clamp_int_bound(
                mp_rx["cooldown_seconds"],
                default=cooldown_seconds,
                minimum=MIN_REFLEX_COOLDOWN_SECONDS,
                maximum=MAX_REFLEX_COOLDOWN_SECONDS,
            )
            cooldown_seconds = max(cooldown_seconds, mp_cd)
        if "slot_cap" in mp_rx and mp_rx["slot_cap"] is not None:
            mp_sc = _clamp_int_bound(
                mp_rx["slot_cap"],
                default=slot_cap,
                minimum=MIN_REFLEX_SLOT_CAP,
                maximum=MAX_REFLEX_SLOT_CAP,
            )
            slot_cap = min(slot_cap, mp_sc)
        if "stale_claim_seconds" in mp_rx and mp_rx["stale_claim_seconds"] is not None:
            mp_stale = _clamp_int_bound(
                mp_rx["stale_claim_seconds"],
                default=stale_claim_seconds,
                minimum=60,
                maximum=86400 * 7,
            )
            stale_claim_seconds = min(stale_claim_seconds, mp_stale)

    return {
        "max_reflex_hops": max_hops,
        "cooldown_seconds": cooldown_seconds,
        "slot_cap": slot_cap,
        "stale_claim_seconds": stale_claim_seconds,
    }


def validate_reflex_config(cfg: dict[str, Any] | None) -> list[str]:
    """Validate optional ``reflex:`` block in ``eos_repo_config.yaml``."""
    if cfg is None:
        return []
    if not isinstance(cfg, dict):
        return ["Configuration must be a YAML mapping"]
    raw = cfg.get("reflex")
    if raw is None or raw == {}:
        return []
    if not isinstance(raw, dict):
        return ["reflex must be a mapping"]

    errors: list[str] = []
    for ik in ("max_reflex_hops", "cooldown_seconds", "slot_cap", "stale_claim_seconds"):
        if ik in raw and raw[ik] is not None:
            iv = raw[ik]
            if isinstance(iv, bool) or not isinstance(iv, int):
                errors.append(f"reflex.{ik} must be an integer")
    if "rules" in raw and raw["rules"] is not None:
        rules = raw["rules"]
        if not isinstance(rules, list) or not all(isinstance(r, dict) for r in rules):
            errors.append("reflex.rules must be a list of mappings")
    return errors


def load_budget_pacing_config(
    cfg: dict[str, Any] | None = None,
    *,
    master_policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Parse optional ``budget_pacing:`` block with safe defaults and monotonic clamping."""
    raw_cfg = cfg if isinstance(cfg, dict) else {}
    raw_bp = raw_cfg.get("budget_pacing")
    bp = dict(raw_bp) if isinstance(raw_bp, dict) else {}
    raw_ap = raw_cfg.get("autopilot")
    ap = dict(raw_ap) if isinstance(raw_ap, dict) else {}
    mp = _resolve_master_policy_for_clamp(master_policy)
    mp_ap = mp.get("autopilot") if isinstance(mp.get("autopilot"), dict) else {}
    mp_bp = mp.get("budget_pacing") if isinstance(mp.get("budget_pacing"), dict) else {}
    mp_ap_bp = mp_ap.get("budget_pacing") if isinstance(mp_ap.get("budget_pacing"), dict) else {}

    cap_candidates: list[float] = []
    for src in (bp, ap, mp_bp, mp_ap_bp, mp_ap, mp):
        for key in ("daily_cap_usd", "max_daily_cap_usd", "max_daily_cost_usd"):
            cand = _positive_finite_float(src.get(key))
            if cand is not None:
                cap_candidates.append(cand)
    daily_cap_usd = min(cap_candidates) if cap_candidates else DEFAULT_BUDGET_DAILY_CAP_USD

    amber_pct = _fraction_float(bp.get("amber_pct"), default=DEFAULT_BUDGET_AMBER_PCT)
    orange_pct = _fraction_float(bp.get("orange_pct"), default=DEFAULT_BUDGET_ORANGE_PCT)
    red_pct = _fraction_float(bp.get("red_pct"), default=DEFAULT_BUDGET_RED_PCT)

    for mp_src in (mp_bp, mp_ap_bp, mp_ap):
        if "amber_pct" in mp_src and mp_src["amber_pct"] is not None:
            amber_pct = min(amber_pct, _fraction_float(mp_src["amber_pct"], default=amber_pct))
        if "orange_pct" in mp_src and mp_src["orange_pct"] is not None:
            orange_pct = min(orange_pct, _fraction_float(mp_src["orange_pct"], default=orange_pct))
        if "red_pct" in mp_src and mp_src["red_pct"] is not None:
            red_pct = min(red_pct, _fraction_float(mp_src["red_pct"], default=red_pct))

    # Enforce monotonic threshold ordering: 0 < amber_pct <= orange_pct <= red_pct <= 1.0
    if orange_pct > red_pct:
        orange_pct = red_pct
    if amber_pct > orange_pct:
        amber_pct = orange_pct

    return {
        "daily_cap_usd": daily_cap_usd,
        "amber_pct": amber_pct,
        "orange_pct": orange_pct,
        "red_pct": red_pct,
    }


def validate_budget_pacing_config(cfg: dict[str, Any] | None) -> list[str]:
    """Validate optional ``budget_pacing:`` block in ``eos_repo_config.yaml``."""
    if cfg is None:
        return []
    if not isinstance(cfg, dict):
        return ["Configuration must be a YAML mapping"]
    raw = cfg.get("budget_pacing")
    if raw is None or raw == {}:
        return []
    if not isinstance(raw, dict):
        return ["budget_pacing must be a mapping"]

    errors: list[str] = []
    for ck in ("daily_cap_usd", "max_daily_cap_usd"):
        if ck in raw and raw[ck] is not None:
            cv = raw[ck]
            if isinstance(cv, bool) or not isinstance(cv, (int, float)) or not math.isfinite(float(cv)) or float(cv) <= 0:
                errors.append(f"budget_pacing.{ck} must be a positive finite number")
    pct_vals: dict[str, float] = {
        "amber_pct": DEFAULT_BUDGET_AMBER_PCT,
        "orange_pct": DEFAULT_BUDGET_ORANGE_PCT,
        "red_pct": DEFAULT_BUDGET_RED_PCT,
    }
    for pk in ("amber_pct", "orange_pct", "red_pct"):
        if pk in raw and raw[pk] is not None:
            pv = raw[pk]
            if (
                isinstance(pv, bool)
                or not isinstance(pv, (int, float))
                or not math.isfinite(float(pv))
                or float(pv) <= 0.0
                or float(pv) > 1.0
            ):
                errors.append(f"budget_pacing.{pk} must be a finite number in (0, 1]")
            else:
                pct_vals[pk] = float(pv)
    if pct_vals["amber_pct"] > pct_vals["orange_pct"] or pct_vals["orange_pct"] > pct_vals["red_pct"]:
        errors.append("budget_pacing thresholds must satisfy amber_pct <= orange_pct <= red_pct")
    return errors


# ---------------------------------------------------------------------------
# v1.8.0 Quarantined Inbox & Consumer Release Playbook Configs
# ---------------------------------------------------------------------------

DEFAULT_INBOX_RATE_LIMIT_PER_HOUR = 30
MIN_INBOX_RATE_LIMIT_PER_HOUR = 1
MAX_INBOX_RATE_LIMIT_PER_HOUR = 1000
DEFAULT_INBOX_MAX_BODY_BYTES = 32_768
MIN_INBOX_MAX_BODY_BYTES = 512
MAX_INBOX_MAX_BODY_BYTES = 1_048_576

VALID_RELEASE_PLAYBOOK_PROFILES: tuple[str, ...] = ("minimal", "standard", "high_assurance")
_RELEASE_PLAYBOOK_PROFILE_RANK: dict[str, int] = {
    "minimal": 0,
    "standard": 1,
    "high_assurance": 2,
}


def _safe_rel_inbox_path(raw: Any) -> str | None:
    if not isinstance(raw, str):
        return None
    clean = raw.strip()
    if not clean or "\x00" in clean or clean.startswith(("/", "\\", "~")):
        return None
    if ".." in Path(clean).parts:
        return None
    return clean


def _normalize_release_playbook_profile(raw: Any) -> str | None:
    if raw is None:
        return None
    s = str(raw).strip().lower().replace("-", "_")
    return s if s in VALID_RELEASE_PLAYBOOK_PROFILES else None


def load_inbox_config(
    cfg: dict[str, Any] | None = None,
    master_policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Parse optional ``inbox:`` block with permanent quarantine and monotonic clamping.

    ``quarantine`` is ALWAYS forced ``True`` and ``auto_dispatch`` is ALWAYS forced
    ``False`` regardless of repo config. ``master_policy.yaml`` can only tighten
    ``enabled``, ``auto_route_allowlisted_intel``, ``rate_limit_per_hour``, and
    ``max_body_bytes`` (symlinked ``EOS_GLOBAL_HOME`` / ``master_policy.yaml`` fails closed).
    """
    raw_cfg = cfg if isinstance(cfg, dict) else {}
    raw_inb = raw_cfg.get("inbox")
    inb = dict(raw_inb) if isinstance(raw_inb, dict) else {}
    mp = _resolve_master_policy_for_clamp(master_policy)
    mp_inb_raw = mp.get("inbox")
    mp_inb = dict(mp_inb_raw) if isinstance(mp_inb_raw, dict) else {}

    enabled = True
    if "enabled" in inb and inb["enabled"] is not None:
        coerced_en = _coerce_opt_bool(inb["enabled"])
        if coerced_en is not None:
            enabled = coerced_en
    if "enabled" in mp_inb and mp_inb["enabled"] is not None:
        if _coerce_opt_bool(mp_inb["enabled"]) is False:
            enabled = False

    auto_route = False
    if "auto_route_allowlisted_intel" in inb and inb["auto_route_allowlisted_intel"] is not None:
        coerced_ar = _coerce_opt_bool(inb["auto_route_allowlisted_intel"])
        if coerced_ar is not None:
            auto_route = coerced_ar
    if "auto_route_allowlisted_intel" in mp_inb and mp_inb["auto_route_allowlisted_intel"] is not None:
        if _coerce_opt_bool(mp_inb["auto_route_allowlisted_intel"]) is False:
            auto_route = False

    rate_limit = _clamp_int_bound(
        inb.get("rate_limit_per_hour"),
        default=DEFAULT_INBOX_RATE_LIMIT_PER_HOUR,
        minimum=MIN_INBOX_RATE_LIMIT_PER_HOUR,
        maximum=MAX_INBOX_RATE_LIMIT_PER_HOUR,
    )
    if "rate_limit_per_hour" in mp_inb and mp_inb["rate_limit_per_hour"] is not None:
        mp_rl = _clamp_int_bound(
            mp_inb["rate_limit_per_hour"],
            default=rate_limit,
            minimum=MIN_INBOX_RATE_LIMIT_PER_HOUR,
            maximum=MAX_INBOX_RATE_LIMIT_PER_HOUR,
        )
        rate_limit = min(rate_limit, mp_rl)

    max_body_bytes = _clamp_int_bound(
        inb.get("max_body_bytes"),
        default=DEFAULT_INBOX_MAX_BODY_BYTES,
        minimum=MIN_INBOX_MAX_BODY_BYTES,
        maximum=MAX_INBOX_MAX_BODY_BYTES,
    )
    if "max_body_bytes" in mp_inb and mp_inb["max_body_bytes"] is not None:
        mp_mb = _clamp_int_bound(
            mp_inb["max_body_bytes"],
            default=max_body_bytes,
            minimum=MIN_INBOX_MAX_BODY_BYTES,
            maximum=MAX_INBOX_MAX_BODY_BYTES,
        )
        max_body_bytes = min(max_body_bytes, mp_mb)

    stream_path = _safe_rel_inbox_path(inb.get("stream_path")) or _safe_rel_inbox_path(inb.get("path"))

    return {
        "enabled": enabled,
        "quarantine": True,
        "auto_dispatch": False,
        "auto_route_allowlisted_intel": auto_route,
        "rate_limit_per_hour": rate_limit,
        "max_body_bytes": max_body_bytes,
        "stream_path": stream_path,
    }


def validate_inbox_config(cfg: dict[str, Any] | None) -> list[str]:
    """Validate optional ``inbox:`` block in ``eos_repo_config.yaml``."""
    if cfg is None:
        return []
    if not isinstance(cfg, dict):
        return ["Configuration must be a YAML mapping"]
    raw = cfg.get("inbox")
    if raw is None or raw == {}:
        return []
    if not isinstance(raw, dict):
        return ["inbox must be a mapping"]

    errors: list[str] = []
    for bk in ("enabled", "quarantine", "auto_dispatch", "auto_route_allowlisted_intel"):
        if bk in raw and raw[bk] is not None and not isinstance(raw[bk], bool):
            errors.append(f"inbox.{bk} must be a boolean")
    if raw.get("auto_dispatch") is True:
        errors.append("inbox.auto_dispatch cannot be true (triage_inbox is permanently quarantined)")
    if raw.get("quarantine") is False:
        errors.append("inbox.quarantine cannot be false")
    for pk in ("stream_path", "path"):
        if pk in raw and raw[pk] is not None:
            if _safe_rel_inbox_path(raw[pk]) is None:
                errors.append(f"inbox.{pk} must be a safe repo-relative path")
    for ik in ("rate_limit_per_hour", "max_body_bytes"):
        if ik in raw and raw[ik] is not None:
            iv = raw[ik]
            if isinstance(iv, bool) or not isinstance(iv, int) or iv < 1:
                errors.append(f"inbox.{ik} must be a positive integer")
    return errors


def load_release_playbook_config(
    cfg: dict[str, Any] | None = None,
    master_policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Parse optional ``release_playbook:`` block with monotonic assurance clamping.

    ``master_policy.yaml`` can only raise the assurance ``profile`` or enable stricter
    gates (``require_clean_tree``, ``require_head_pinned_receipts``, ``formal_qa``,
    ``visual_qa``, ``i18n_sync``), never weaken them. Symlinked ``EOS_GLOBAL_HOME`` /
    ``master_policy.yaml`` fails closed with ``EosConfigError``.
    """
    raw_cfg = cfg if isinstance(cfg, dict) else {}
    raw_rp = raw_cfg.get("release_playbook")
    rp = dict(raw_rp) if isinstance(raw_rp, dict) else {}
    mp = _resolve_master_policy_for_clamp(master_policy)
    mp_rp_raw = mp.get("release_playbook")
    mp_rp = dict(mp_rp_raw) if isinstance(mp_rp_raw, dict) else {}

    profile = _normalize_release_playbook_profile(rp.get("profile")) or "standard"
    mp_profile = _normalize_release_playbook_profile(mp_rp.get("profile"))
    if mp_profile and _RELEASE_PLAYBOOK_PROFILE_RANK[mp_profile] > _RELEASE_PLAYBOOK_PROFILE_RANK[profile]:
        profile = mp_profile

    require_clean_tree = True
    if "require_clean_tree" in rp and rp["require_clean_tree"] is not None:
        coerced_ct = _coerce_opt_bool(rp["require_clean_tree"])
        if coerced_ct is not None:
            require_clean_tree = coerced_ct
    if mp_rp.get("require_clean_tree") is True:
        require_clean_tree = True

    require_head_pinned = True
    if "require_head_pinned_receipts" in rp and rp["require_head_pinned_receipts"] is not None:
        coerced_hp = _coerce_opt_bool(rp["require_head_pinned_receipts"])
        if coerced_hp is not None:
            require_head_pinned = coerced_hp
    if mp_rp.get("require_head_pinned_receipts") is True:
        require_head_pinned = True

    raw_fq = rp.get("formal_qa") if isinstance(rp.get("formal_qa"), dict) else {}
    mp_fq = mp_rp.get("formal_qa") if isinstance(mp_rp.get("formal_qa"), dict) else {}

    fq_enabled = False
    if "enabled" in raw_fq and raw_fq["enabled"] is not None:
        coerced_fq = _coerce_opt_bool(raw_fq["enabled"])
        if coerced_fq is not None:
            fq_enabled = coerced_fq
    if mp_fq.get("enabled") is True:
        fq_enabled = True

    fq_tier = _normalize_release_playbook_profile(raw_fq.get("tier")) or (
        str(raw_fq.get("tier") or "").strip().lower().replace("-", "_") or profile
    )
    mp_fq_tier = _normalize_release_playbook_profile(mp_fq.get("tier"))
    if (
        mp_fq_tier
        and fq_tier in _RELEASE_PLAYBOOK_PROFILE_RANK
        and _RELEASE_PLAYBOOK_PROFILE_RANK[mp_fq_tier] > _RELEASE_PLAYBOOK_PROFILE_RANK[fq_tier]
    ):
        fq_tier = mp_fq_tier
    elif mp_fq_tier and fq_tier not in _RELEASE_PLAYBOOK_PROFILE_RANK:
        fq_tier = mp_fq_tier

    req_cm = False
    if "require_cross_model_verifier" in raw_fq and raw_fq["require_cross_model_verifier"] is not None:
        coerced_cm = _coerce_opt_bool(raw_fq["require_cross_model_verifier"])
        if coerced_cm is not None:
            req_cm = coerced_cm
    if mp_fq.get("require_cross_model_verifier") is True:
        req_cm = True

    fq_commands = _normalize_str_list(raw_fq.get("commands"), lowercase=False)
    for mp_cmd in _normalize_str_list(mp_fq.get("commands"), lowercase=False):
        if mp_cmd not in fq_commands:
            fq_commands.append(mp_cmd)

    def _sub_enabled(key: str) -> bool:
        val = False
        sub = rp.get(key)
        if isinstance(sub, dict) and sub.get("enabled") is not None:
            c = _coerce_opt_bool(sub.get("enabled"))
            if c is not None:
                val = c
        mp_sub = mp_rp.get(key)
        if isinstance(mp_sub, dict) and mp_sub.get("enabled") is True:
            val = True
        return val

    publish_channels = _normalize_str_list(rp.get("publish_channels"), lowercase=False)

    return {
        "profile": profile,
        "require_clean_tree": require_clean_tree,
        "require_head_pinned_receipts": require_head_pinned,
        "formal_qa": {
            "enabled": fq_enabled,
            "tier": fq_tier,
            "require_cross_model_verifier": req_cm,
            "commands": fq_commands,
        },
        "visual_qa": {"enabled": _sub_enabled("visual_qa")},
        "i18n_sync": {"enabled": _sub_enabled("i18n_sync")},
        "publish_channels": publish_channels,
    }


def validate_release_playbook_config(cfg: dict[str, Any] | None) -> list[str]:
    """Validate optional ``release_playbook:`` block in ``eos_repo_config.yaml``."""
    if cfg is None:
        return []
    if not isinstance(cfg, dict):
        return ["Configuration must be a YAML mapping"]
    raw = cfg.get("release_playbook")
    if raw is None or raw == {}:
        return []
    if not isinstance(raw, dict):
        return ["release_playbook must be a mapping"]

    errors: list[str] = []
    if "profile" in raw and raw["profile"] is not None:
        if not isinstance(raw["profile"], str) or _normalize_release_playbook_profile(raw["profile"]) is None:
            errors.append("release_playbook.profile must be minimal, standard, or high_assurance")
    for bk in ("require_clean_tree", "require_head_pinned_receipts"):
        if bk in raw and raw[bk] is not None and not isinstance(raw[bk], bool):
            errors.append(f"release_playbook.{bk} must be a boolean")
    if "formal_qa" in raw and raw["formal_qa"] is not None:
        fq = raw["formal_qa"]
        if not isinstance(fq, dict):
            errors.append("release_playbook.formal_qa must be a mapping")
        else:
            for bk in ("enabled", "require_cross_model_verifier"):
                if bk in fq and fq[bk] is not None and not isinstance(fq[bk], bool):
                    errors.append(f"release_playbook.formal_qa.{bk} must be a boolean")
            if "tier" in fq and fq["tier"] is not None and not isinstance(fq["tier"], str):
                errors.append("release_playbook.formal_qa.tier must be a string")
            if "commands" in fq and fq["commands"] is not None:
                cmds = fq["commands"]
                if not isinstance(cmds, list) or not all(isinstance(c, str) and c.strip() for c in cmds):
                    errors.append("release_playbook.formal_qa.commands must be a list of non-empty strings")
    for sub_k in ("visual_qa", "i18n_sync"):
        if sub_k in raw and raw[sub_k] is not None:
            sub = raw[sub_k]
            if not isinstance(sub, dict):
                errors.append(f"release_playbook.{sub_k} must be a mapping")
            elif "enabled" in sub and sub["enabled"] is not None and not isinstance(sub["enabled"], bool):
                errors.append(f"release_playbook.{sub_k}.enabled must be a boolean")
    if "publish_channels" in raw and raw["publish_channels"] is not None:
        pc = raw["publish_channels"]
        if not isinstance(pc, list) or not all(isinstance(c, str) and c.strip() for c in pc):
            errors.append("release_playbook.publish_channels must be a list of non-empty strings")
    return errors


# ---------------------------------------------------------------------------
# v1.9.0 Governance, Autopilot v2, Cross-Repo & Community Configs (Zero-Tax Off)
# ---------------------------------------------------------------------------

VALID_GOVERNANCE_MODES: tuple[str, ...] = ("off", "shadow", "enforced")
_GOVERNANCE_MODE_RANK: dict[str, int] = {
    "off": 0,
    "shadow": 1,
    "enforced": 2,
}
VALID_SELF_IMPROVEMENT_TIERS: tuple[str, ...] = ("L0", "L1", "L2", "L3", "L4")
_SELF_IMPROVEMENT_TIER_RANK: dict[str, int] = {
    "L0": 0,
    "L1": 1,
    "L2": 2,
    "L3": 3,
    "L4": 4,
}
VALID_OVERRIDE_EXPIRE_ACTIONS: tuple[str, ...] = ("hold_until_human_resume", "revert_to_base")
VALID_COMMUNITY_SUPPORT_MODES: tuple[str, ...] = (
    "support_public_quarantined",
    "private_only",
    "disabled",
)
_CROSS_REPO_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")


def _normalize_self_improvement_tier(raw: Any) -> str | None:
    if raw is None:
        return None
    clean = str(raw).strip().upper()
    return clean if clean in _SELF_IMPROVEMENT_TIER_RANK else None


def _normalize_governance_mode(raw: Any) -> str | None:
    if raw is None:
        return None
    clean = str(raw).strip().lower()
    return clean if clean in _GOVERNANCE_MODE_RANK else None


def load_governance_config(
    cfg: dict[str, Any] | None = None,
    *,
    master_policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Parse optional ``governance:`` block with zero-tax off defaults and monotonic clamping."""
    raw_cfg = cfg if isinstance(cfg, dict) else {}
    raw_gov = raw_cfg.get("governance")
    gov = dict(raw_gov) if isinstance(raw_gov, dict) else {}
    mp = _resolve_master_policy_for_clamp(master_policy)
    mp_gov = mp.get("governance") if isinstance(mp.get("governance"), dict) else {}

    explicit_enabled = _coerce_opt_bool(gov.get("enabled")) if "enabled" in gov and gov.get("enabled") is not None else None
    enabled = bool(explicit_enabled) if explicit_enabled is not None else False
    if "enabled" in mp_gov and mp_gov.get("enabled") is not None:
        if _coerce_opt_bool(mp_gov.get("enabled")) is False:
            enabled = False

    mode = _normalize_governance_mode(gov.get("mode")) or ("shadow" if enabled else "off")
    if not enabled:
        mode = "off"
    mp_mode = _normalize_governance_mode(mp_gov.get("mode"))
    if mp_mode is not None and _GOVERNANCE_MODE_RANK[mode] > _GOVERNANCE_MODE_RANK[mp_mode]:
        mode = mp_mode
        if mode == "off":
            enabled = False

    constitution_enabled = True
    if "constitution_enabled" in gov and gov["constitution_enabled"] is not None:
        coerced_ce = _coerce_opt_bool(gov["constitution_enabled"])
        if coerced_ce is not None:
            constitution_enabled = coerced_ce
    if mp_gov.get("constitution_enabled") is True or mp.get("constitution_enabled") is True:
        constitution_enabled = True

    tier = _normalize_self_improvement_tier(gov.get("self_improvement_tier")) or "L1"
    mp_tier = _normalize_self_improvement_tier(mp_gov.get("self_improvement_tier") or mp.get("self_improvement_tier"))
    if mp_tier is not None and _SELF_IMPROVEMENT_TIER_RANK[mp_tier] < _SELF_IMPROVEMENT_TIER_RANK[tier]:
        tier = mp_tier

    daily_candidates: list[float] = []
    hourly_candidates: list[float] = []
    for src in (gov, mp_gov, mp):
        dc = _positive_finite_float(src.get("daily_cap_usd"))
        if dc is not None:
            daily_candidates.append(dc)
        hc = _positive_finite_float(src.get("spend_cap_hourly_usd"))
        if hc is not None:
            hourly_candidates.append(hc)
    daily_cap_usd = min(daily_candidates) if daily_candidates else None
    spend_cap_hourly_usd = min(hourly_candidates) if hourly_candidates else None

    max_open_dec = _clamp_int_bound(gov.get("max_open_agent_decisions_per_epic"), default=10, minimum=1, maximum=100)
    if "max_open_agent_decisions_per_epic" in mp_gov and mp_gov["max_open_agent_decisions_per_epic"] is not None:
        max_open_dec = min(
            max_open_dec,
            _clamp_int_bound(mp_gov["max_open_agent_decisions_per_epic"], default=max_open_dec, minimum=1, maximum=100),
        )

    arbiter_cascade_limit = _clamp_int_bound(gov.get("arbiter_cascade_limit"), default=1, minimum=0, maximum=10)
    if "arbiter_cascade_limit" in mp_gov and mp_gov["arbiter_cascade_limit"] is not None:
        arbiter_cascade_limit = min(
            arbiter_cascade_limit,
            _clamp_int_bound(mp_gov["arbiter_cascade_limit"], default=arbiter_cascade_limit, minimum=0, maximum=10),
        )

    shadow_require_coverage = True
    if "shadow_require_coverage" in gov and gov["shadow_require_coverage"] is not None:
        coerced_sc = _coerce_opt_bool(gov["shadow_require_coverage"])
        if coerced_sc is not None:
            shadow_require_coverage = coerced_sc
    if mp_gov.get("shadow_require_coverage") is True:
        shadow_require_coverage = True

    default_ttl = _clamp_int_bound(gov.get("default_override_ttl_seconds"), default=3600, minimum=60, maximum=86400)
    if "default_override_ttl_seconds" in mp_gov and mp_gov["default_override_ttl_seconds"] is not None:
        default_ttl = min(
            default_ttl,
            _clamp_int_bound(mp_gov["default_override_ttl_seconds"], default=default_ttl, minimum=60, maximum=86400),
        )

    on_expire = str(gov.get("on_expire") or "hold_until_human_resume").strip().lower()
    if on_expire not in VALID_OVERRIDE_EXPIRE_ACTIONS:
        on_expire = "hold_until_human_resume"
    if str(mp_gov.get("on_expire") or "").strip().lower() == "hold_until_human_resume":
        on_expire = "hold_until_human_resume"

    preset: str | None = None
    raw_preset = gov.get("preset")
    if isinstance(raw_preset, str):
        clean_p = raw_preset.strip()
        if clean_p and "/" not in clean_p and "\\" not in clean_p and ".." not in clean_p:
            preset = clean_p

    return {
        "enabled": enabled,
        "explicit_enabled": explicit_enabled,
        "mode": mode,
        "constitution_enabled": constitution_enabled,
        "constitution_immutable": True,
        "self_improvement_tier": tier,
        "daily_cap_usd": daily_cap_usd,
        "spend_cap_hourly_usd": spend_cap_hourly_usd,
        "max_open_agent_decisions_per_epic": max_open_dec,
        "arbiter_cascade_limit": arbiter_cascade_limit,
        "shadow_require_coverage": shadow_require_coverage,
        "default_override_ttl_seconds": default_ttl,
        "on_expire": on_expire,
        "preset": preset,
    }


def validate_governance_config(cfg: dict[str, Any] | None) -> list[str]:
    """Validate optional ``governance:`` block in ``eos_repo_config.yaml``."""
    if cfg is None:
        return []
    if not isinstance(cfg, dict):
        return ["Configuration must be a YAML mapping"]
    raw = cfg.get("governance")
    if raw is None or raw == {}:
        return []
    if not isinstance(raw, dict):
        return ["governance must be a mapping"]

    errors: list[str] = []
    for bk in ("enabled", "constitution_enabled", "shadow_require_coverage"):
        if bk in raw and raw[bk] is not None and not isinstance(raw[bk], bool):
            errors.append(f"governance.{bk} must be a boolean")
    if raw.get("constitution_immutable") is False:
        errors.append("governance.constitution_immutable cannot be false")
    if "mode" in raw and raw["mode"] is not None:
        if not isinstance(raw["mode"], str) or _normalize_governance_mode(raw["mode"]) is None:
            errors.append(f"governance.mode must be one of {', '.join(VALID_GOVERNANCE_MODES)}")
    if "self_improvement_tier" in raw and raw["self_improvement_tier"] is not None:
        if not isinstance(raw["self_improvement_tier"], str) or _normalize_self_improvement_tier(raw["self_improvement_tier"]) is None:
            errors.append(f"governance.self_improvement_tier must be one of {', '.join(VALID_SELF_IMPROVEMENT_TIERS)}")
    for fk in ("daily_cap_usd", "spend_cap_hourly_usd"):
        if fk in raw and raw[fk] is not None:
            fv = raw[fk]
            if isinstance(fv, bool) or not isinstance(fv, (int, float)) or not math.isfinite(float(fv)) or float(fv) <= 0:
                errors.append(f"governance.{fk} must be a positive finite number")
    for ik, lo, hi in (
        ("max_open_agent_decisions_per_epic", 1, 100),
        ("arbiter_cascade_limit", 0, 10),
        ("default_override_ttl_seconds", 60, 86400),
    ):
        if ik in raw and raw[ik] is not None:
            iv = raw[ik]
            if isinstance(iv, bool) or not isinstance(iv, int) or iv < lo or iv > hi:
                errors.append(f"governance.{ik} must be an integer between {lo} and {hi}")
    if "on_expire" in raw and raw["on_expire"] is not None:
        oe = raw["on_expire"]
        if not isinstance(oe, str) or oe.strip().lower() not in VALID_OVERRIDE_EXPIRE_ACTIONS:
            errors.append(f"governance.on_expire must be one of {', '.join(VALID_OVERRIDE_EXPIRE_ACTIONS)}")
    if "preset" in raw and raw["preset"] is not None:
        pr = raw["preset"]
        if not isinstance(pr, str) or not pr.strip() or "/" in pr or "\\" in pr or ".." in pr:
            errors.append("governance.preset must be a safe non-empty preset string")
    return errors


def load_autopilot_v2_config(
    cfg: dict[str, Any] | None = None,
    *,
    master_policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Parse optional ``autopilot_v2:`` block with zero-tax off defaults and monotonic clamping."""
    raw_cfg = cfg if isinstance(cfg, dict) else {}
    raw_v2 = raw_cfg.get("autopilot_v2")
    v2 = dict(raw_v2) if isinstance(raw_v2, dict) else {}
    mp = _resolve_master_policy_for_clamp(master_policy)
    mp_ap = mp.get("autopilot") if isinstance(mp.get("autopilot"), dict) else {}
    mp_v2 = mp.get("autopilot_v2") if isinstance(mp.get("autopilot_v2"), dict) else {}

    def _bool_opt(key: str, *, default: bool = False) -> bool:
        val = default
        if key in v2 and v2[key] is not None:
            c = _coerce_opt_bool(v2[key])
            if c is not None:
                val = c
        for src in (mp_v2, mp_ap, mp):
            if key in src and src[key] is not None and _coerce_opt_bool(src[key]) is False:
                val = False
        return val

    enabled = _bool_opt("enabled", default=False)
    if mp_ap.get("enabled") is False or mp.get("enabled") is False:
        enabled = False

    self_heal_enabled = _bool_opt("self_heal_enabled", default=False) if enabled else False
    multi_wave_enabled = _bool_opt("multi_wave_enabled", default=False) if enabled else False
    auto_pr_enabled = _bool_opt("auto_pr_enabled", default=False) if enabled else False

    def _int_min_clamp(key: str, *, default: int, minimum: int, maximum: int) -> int:
        val = _clamp_int_bound(v2.get(key), default=default, minimum=minimum, maximum=maximum)
        for src in (mp_v2, mp_ap):
            if key in src and src[key] is not None:
                val = min(val, _clamp_int_bound(src[key], default=val, minimum=minimum, maximum=maximum))
        return val

    canary_gate_enabled = True
    if "canary_gate_enabled" in v2 and v2["canary_gate_enabled"] is not None:
        c_can = _coerce_opt_bool(v2["canary_gate_enabled"])
        if c_can is not None:
            canary_gate_enabled = c_can
    if mp_v2.get("canary_gate_enabled") is True or mp_ap.get("canary_gate_enabled") is True:
        canary_gate_enabled = True

    floor_candidates: list[float] = [0.50]
    for src in (v2, mp_v2, mp_ap):
        fl = _positive_finite_float(src.get("default_run_cost_floor_usd"))
        if fl is not None:
            floor_candidates.append(fl)
    default_run_cost_floor_usd = max(floor_candidates)

    return {
        "enabled": enabled,
        "self_heal_enabled": self_heal_enabled,
        "max_self_heal_retries": _int_min_clamp("max_self_heal_retries", default=2, minimum=0, maximum=10),
        "max_total_self_heal_retries_per_epic_24h": _int_min_clamp(
            "max_total_self_heal_retries_per_epic_24h", default=10, minimum=0, maximum=50
        ),
        "multi_wave_enabled": multi_wave_enabled,
        "max_waves": _int_min_clamp("max_waves", default=1, minimum=1, maximum=20),
        "max_verifier_rounds": _int_min_clamp("max_verifier_rounds", default=2, minimum=1, maximum=5),
        "auto_pr_enabled": auto_pr_enabled,
        "auto_merge": False,
        "max_card_files": _int_min_clamp("max_card_files", default=25, minimum=1, maximum=200),
        "max_card_loc": _int_min_clamp("max_card_loc", default=1500, minimum=50, maximum=20000),
        "max_runner_invocations_per_hour": _int_min_clamp(
            "max_runner_invocations_per_hour", default=12, minimum=1, maximum=120
        ),
        "max_runner_wall_minutes_per_hour": _int_min_clamp(
            "max_runner_wall_minutes_per_hour", default=90, minimum=1, maximum=480
        ),
        "default_run_cost_floor_usd": default_run_cost_floor_usd,
        "consecutive_rollback_cooloff_threshold": _int_min_clamp(
            "consecutive_rollback_cooloff_threshold", default=2, minimum=1, maximum=10
        ),
        "rejected_pr_cooloff_threshold": _int_min_clamp(
            "rejected_pr_cooloff_threshold", default=3, minimum=1, maximum=20
        ),
        "canary_gate_enabled": canary_gate_enabled,
        "max_reflex_wakes_per_minute": _int_min_clamp(
            "max_reflex_wakes_per_minute", default=5, minimum=1, maximum=60
        ),
    }


def validate_autopilot_v2_config(cfg: dict[str, Any] | None) -> list[str]:
    """Validate optional ``autopilot_v2:`` block in ``eos_repo_config.yaml``."""
    if cfg is None:
        return []
    if not isinstance(cfg, dict):
        return ["Configuration must be a YAML mapping"]
    raw = cfg.get("autopilot_v2")
    if raw is None or raw == {}:
        return []
    if not isinstance(raw, dict):
        return ["autopilot_v2 must be a mapping"]

    errors: list[str] = []
    for bk in (
        "enabled",
        "self_heal_enabled",
        "multi_wave_enabled",
        "auto_pr_enabled",
        "auto_merge",
        "canary_gate_enabled",
    ):
        if bk in raw and raw[bk] is not None and not isinstance(raw[bk], bool):
            errors.append(f"autopilot_v2.{bk} must be a boolean")
    if raw.get("auto_merge") is True:
        errors.append("autopilot_v2.auto_merge cannot be true (human merge is mandatory)")
    for ik, lo, hi in (
        ("max_self_heal_retries", 0, 10),
        ("max_total_self_heal_retries_per_epic_24h", 0, 50),
        ("max_waves", 1, 20),
        ("max_verifier_rounds", 1, 5),
        ("max_card_files", 1, 200),
        ("max_card_loc", 50, 20000),
        ("max_runner_invocations_per_hour", 1, 120),
        ("max_runner_wall_minutes_per_hour", 1, 480),
        ("consecutive_rollback_cooloff_threshold", 1, 10),
        ("rejected_pr_cooloff_threshold", 1, 20),
        ("max_reflex_wakes_per_minute", 1, 60),
    ):
        if ik in raw and raw[ik] is not None:
            iv = raw[ik]
            if isinstance(iv, bool) or not isinstance(iv, int) or iv < lo or iv > hi:
                errors.append(f"autopilot_v2.{ik} must be an integer between {lo} and {hi}")
    if "default_run_cost_floor_usd" in raw and raw["default_run_cost_floor_usd"] is not None:
        fv = raw["default_run_cost_floor_usd"]
        if isinstance(fv, bool) or not isinstance(fv, (int, float)) or not math.isfinite(float(fv)) or float(fv) <= 0:
            errors.append("autopilot_v2.default_run_cost_floor_usd must be a positive finite number")
    return errors


def load_cross_repo_config(
    cfg: dict[str, Any] | None = None,
    *,
    master_policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Parse optional ``cross_repo:`` block with zero-tax off defaults and monotonic clamping."""
    raw_cfg = cfg if isinstance(cfg, dict) else {}
    raw_cr = raw_cfg.get("cross_repo")
    cr = dict(raw_cr) if isinstance(raw_cr, dict) else {}
    mp = _resolve_master_policy_for_clamp(master_policy)
    mp_cr = mp.get("cross_repo") if isinstance(mp.get("cross_repo"), dict) else {}

    enabled = False
    if "enabled" in cr and cr["enabled"] is not None:
        c_en = _coerce_opt_bool(cr["enabled"])
        if c_en is not None:
            enabled = c_en
    if mp_cr.get("enabled") is False or mp.get("cross_repo_enabled") is False:
        enabled = False

    stall_candidates: list[float] = []
    for src in (cr, mp_cr):
        for sk in ("opaque_stall_hours", "cross_repo_opaque_stall_hours"):
            val = _positive_finite_float(src.get(sk))
            if val is not None:
                stall_candidates.append(min(8760.0, val))
    opaque_stall_hours = min(stall_candidates) if stall_candidates else 24.0

    max_depth = _clamp_int_bound(cr.get("max_depth"), default=8, minimum=1, maximum=16)
    if "max_depth" in mp_cr and mp_cr["max_depth"] is not None:
        max_depth = min(max_depth, _clamp_int_bound(mp_cr["max_depth"], default=max_depth, minimum=1, maximum=16))

    verify_trust = True
    if "verify_trust" in cr and cr["verify_trust"] is not None:
        c_vt = _coerce_opt_bool(cr["verify_trust"])
        if c_vt is not None:
            verify_trust = c_vt
    if mp_cr.get("verify_trust") is True:
        verify_trust = True

    allowed_repos = [
        s for s in _normalize_str_list(cr.get("allowed_repos"), lowercase=True)
        if _CROSS_REPO_SLUG_RE.fullmatch(s)
    ]
    if isinstance(mp_cr.get("allowed_repos"), list):
        mp_allowed = {
            s for s in _normalize_str_list(mp_cr.get("allowed_repos"), lowercase=True)
            if _CROSS_REPO_SLUG_RE.fullmatch(s)
        }
        allowed_repos = [s for s in allowed_repos if s in mp_allowed] if allowed_repos else sorted(mp_allowed)

    return {
        "enabled": enabled,
        "opaque_stall_hours": opaque_stall_hours,
        "max_depth": max_depth,
        "verify_trust": verify_trust,
        "allow_private_metadata_leak": False,
        "allowed_repos": allowed_repos,
    }


def validate_cross_repo_config(cfg: dict[str, Any] | None) -> list[str]:
    """Validate optional ``cross_repo:`` block in ``eos_repo_config.yaml``."""
    if cfg is None:
        return []
    if not isinstance(cfg, dict):
        return ["Configuration must be a YAML mapping"]
    raw = cfg.get("cross_repo")
    if raw is None or raw == {}:
        return []
    if not isinstance(raw, dict):
        return ["cross_repo must be a mapping"]

    errors: list[str] = []
    for bk in ("enabled", "verify_trust", "allow_private_metadata_leak"):
        if bk in raw and raw[bk] is not None and not isinstance(raw[bk], bool):
            errors.append(f"cross_repo.{bk} must be a boolean")
    if raw.get("allow_private_metadata_leak") is True:
        errors.append("cross_repo.allow_private_metadata_leak cannot be true (opaque isolation is mandatory)")
    for sk in ("opaque_stall_hours", "cross_repo_opaque_stall_hours"):
        if sk in raw and raw[sk] is not None:
            sv = raw[sk]
            if isinstance(sv, bool) or not isinstance(sv, (int, float)) or not math.isfinite(float(sv)) or float(sv) <= 0:
                errors.append(f"cross_repo.{sk} must be a positive finite number")
    if "max_depth" in raw and raw["max_depth"] is not None:
        md = raw["max_depth"]
        if isinstance(md, bool) or not isinstance(md, int) or md < 1 or md > 16:
            errors.append("cross_repo.max_depth must be an integer between 1 and 16")
    if "allowed_repos" in raw and raw["allowed_repos"] is not None:
        ar = raw["allowed_repos"]
        if not isinstance(ar, list) or not all(isinstance(x, str) and _CROSS_REPO_SLUG_RE.fullmatch(x.strip()) for x in ar):
            errors.append("cross_repo.allowed_repos must be a list of valid lowercase repo slugs")
    return errors


def load_community_config(
    cfg: dict[str, Any] | None = None,
    *,
    master_policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Parse optional ``community:`` block with zero-tax off defaults and monotonic clamping."""
    raw_cfg = cfg if isinstance(cfg, dict) else {}
    raw_cm = raw_cfg.get("community")
    cm = dict(raw_cm) if isinstance(raw_cm, dict) else {}
    mp = _resolve_master_policy_for_clamp(master_policy)
    mp_cm = mp.get("community") if isinstance(mp.get("community"), dict) else {}

    def _bool_opt(key: str, *, default: bool = False) -> bool:
        val = default
        if key in cm and cm[key] is not None:
            c = _coerce_opt_bool(cm[key])
            if c is not None:
                val = c
        if key in mp_cm and mp_cm[key] is not None and _coerce_opt_bool(mp_cm[key]) is False:
            val = False
        return val

    enabled = _bool_opt("enabled", default=False)
    github_sync_enabled = _bool_opt("github_sync_enabled", default=False) if enabled else False
    support_email_enabled = _bool_opt("support_email_enabled", default=False) if enabled else False
    ship_notify_enabled = _bool_opt("ship_notify_enabled", default=False) if enabled else False

    support_mode = str(cm.get("support_mode") or "support_public_quarantined").strip().lower()
    if support_mode not in VALID_COMMUNITY_SUPPORT_MODES:
        support_mode = "support_public_quarantined"
    mp_sm = str(mp_cm.get("support_mode") or "").strip().lower()
    if mp_sm == "disabled":
        support_mode = "disabled"
    elif mp_sm == "private_only" and support_mode == "support_public_quarantined":
        support_mode = "private_only"

    def _rate_clamp(key: str, *, default: int, maximum: int) -> int:
        val = _clamp_int_bound(cm.get(key), default=default, minimum=0, maximum=maximum)
        if key in mp_cm and mp_cm[key] is not None:
            val = min(val, _clamp_int_bound(mp_cm[key], default=val, minimum=0, maximum=maximum))
        return val

    owner_repo: str | None = None
    raw_or = cm.get("owner_repo")
    if isinstance(raw_or, str):
        clean_or = raw_or.strip().strip("/")
        if _UPSTREAM_REPO_RE.fullmatch(clean_or):
            owner_repo = clean_or

    return {
        "enabled": enabled,
        "github_sync_enabled": github_sync_enabled,
        "support_email_enabled": support_email_enabled,
        "support_mode": support_mode,
        "auto_send_replies": False,
        "ship_notify_enabled": ship_notify_enabled,
        "max_prs_per_hour": _rate_clamp("max_prs_per_hour", default=3, maximum=20),
        "max_github_replies_per_hour": _rate_clamp("max_github_replies_per_hour", default=10, maximum=60),
        "max_emails_per_hour": _rate_clamp("max_emails_per_hour", default=5, maximum=60),
        "max_replies_per_thread_per_day": _rate_clamp("max_replies_per_thread_per_day", default=2, maximum=10),
        "owner_repo": owner_repo,
    }


def validate_community_config(cfg: dict[str, Any] | None) -> list[str]:
    """Validate optional ``community:`` block in ``eos_repo_config.yaml``."""
    if cfg is None:
        return []
    if not isinstance(cfg, dict):
        return ["Configuration must be a YAML mapping"]
    raw = cfg.get("community")
    if raw is None or raw == {}:
        return []
    if not isinstance(raw, dict):
        return ["community must be a mapping"]

    errors: list[str] = []
    for bk in (
        "enabled",
        "github_sync_enabled",
        "support_email_enabled",
        "auto_send_replies",
        "ship_notify_enabled",
    ):
        if bk in raw and raw[bk] is not None and not isinstance(raw[bk], bool):
            errors.append(f"community.{bk} must be a boolean")
    if raw.get("auto_send_replies") is True:
        errors.append("community.auto_send_replies cannot be true (human send confirmation is mandatory)")
    if "support_mode" in raw and raw["support_mode"] is not None:
        sm = raw["support_mode"]
        if not isinstance(sm, str) or sm.strip().lower() not in VALID_COMMUNITY_SUPPORT_MODES:
            errors.append(f"community.support_mode must be one of {', '.join(VALID_COMMUNITY_SUPPORT_MODES)}")
    for ik, hi in (
        ("max_prs_per_hour", 20),
        ("max_github_replies_per_hour", 60),
        ("max_emails_per_hour", 60),
        ("max_replies_per_thread_per_day", 10),
    ):
        if ik in raw and raw[ik] is not None:
            iv = raw[ik]
            if isinstance(iv, bool) or not isinstance(iv, int) or iv < 0 or iv > hi:
                errors.append(f"community.{ik} must be an integer between 0 and {hi}")
    if "owner_repo" in raw and raw["owner_repo"] is not None:
        or_val = raw["owner_repo"]
        if not isinstance(or_val, str) or not _UPSTREAM_REPO_RE.fullmatch(or_val.strip().strip("/")):
            errors.append("community.owner_repo must be a valid 'owner/repo' slug")
    return errors
