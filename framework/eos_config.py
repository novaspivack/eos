"""Repository configuration for the standalone EOS framework (loaded by epic.py)."""

from __future__ import annotations

import json
import os
import re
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


def epic_id_re() -> re.Pattern[str]:
    cfg = load_config().get("epic_id") or {}
    pat = cfg.get("pattern") or r"^EPIC_\d+_[A-Z0-9]{3}$"
    return re.compile(pat)


def moved_to_re() -> re.Pattern[str]:
    epic_part = r"EPIC_\d+_[A-Z0-9]{3}"
    card = r"(?:S[1-9][0-9]*|X|Z|D|COND|PAP|CRM|IDE|WCH|NOT)-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*"
    return re.compile(rf"^({epic_part})/({card})$")


def worktree_enabled() -> bool:
    wt = load_config().get("worktree") or {}
    return bool(wt.get("enabled", True))


def worktree_validate() -> bool:
    val = load_config().get("validate") or {}
    if not worktree_enabled():
        return False
    return bool(val.get("worktree_check", True))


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


def local_streams_path(base_config_path: Path | None = None) -> Path:
    """Return the optional gitignored local-streams YAML file beside the repo config."""
    cfg = base_config_path or config_path()
    return cfg.parent / "eos_local_streams.yaml"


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
    elif resolved_root is not None:
        candidate = resolved_root / "eos" / "eos_repo_config.yaml"
        default_cfg = config_path().resolve()
        if candidate.is_file():
            cfg_file = candidate
        elif os.environ.get(CONFIG_ENV_VAR, "").strip() or default_cfg.is_relative_to(resolved_root):
            cfg_file = default_cfg
        else:
            # Target repo has no eos_repo_config.yaml; never borrow a foreign repo's config.
            cfg_file = candidate
    else:
        cfg_file = config_path()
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

    local_file = local_streams_path(cfg_file)
    for opt_path, default_priv in ((local_file, True), (extra_config_path, False)):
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
    return {
        "repo_id": str(primary.get("repo_id") or fallback_repo_id),
        "approval_authority": str(primary.get("approval_authority") or "Project Owner"),
        "streams": streams,
        "has_primary_streams": bool(primary.get("streams")),
        "site": site_cfg,
        "auto_discover": auto_discover,
        "board": board_cfg,
    }


# ---------------------------------------------------------------------------
# Optional modules (opt-in; see modules/README.md in the EOS source)
# ---------------------------------------------------------------------------

#: Optional modules EOS knows about. A module is active only when the repo config lists it under ``modules:``
#: (for example ``modules: [theory]``); otherwise nothing from it is imported and core behaviour is unchanged.
KNOWN_MODULES = ("theory",)


def enabled_modules() -> list[str]:
    """Module names listed under ``modules:`` in the repo config (a list, or a mapping of name -> true)."""
    raw = load_config().get("modules")
    if not raw:
        return []
    if isinstance(raw, dict):
        return [str(k) for k, v in raw.items() if v]
    if isinstance(raw, (list, tuple)):
        return [str(x) for x in raw if x]
    raise EosConfigError("repo config 'modules' must be a list of module names, e.g. modules: [theory]")


def module_dir(name: str) -> Path | None:
    """Folder of an installed optional module: ``<eos>/modules/<name>`` (installed copy) or ``<source>/modules/<name>``."""
    here = Path(__file__).resolve().parent
    for base in (here / "modules", here.parent / "modules"):
        if (base / name / "hooks.py").is_file():
            return base / name
    return None


_MODULE_HOOKS: dict[str, Any] = {}


def module_hooks() -> list[Any]:
    """Imported ``hooks`` of every enabled module; raises EosConfigError for an unknown or uninstalled module."""
    out = []
    for name in enabled_modules():
        if name not in KNOWN_MODULES:
            raise EosConfigError(f"repo config lists unknown module {name!r} (known: {', '.join(KNOWN_MODULES)})")
        if name not in _MODULE_HOOKS:
            folder = module_dir(name)
            if folder is None:
                raise EosConfigError(
                    f"module {name!r} is enabled in the repo config but not installed; run "
                    f"scripts/install.py --destination <repo> --upgrade --with-module {name}")
            import importlib.util
            import sys as _sys
            spec = importlib.util.spec_from_file_location(f"eos_module_{name}_hooks", folder / "hooks.py")
            mod = importlib.util.module_from_spec(spec)
            _sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)  # type: ignore[union-attr]
            _MODULE_HOOKS[name] = mod
        out.append(_MODULE_HOOKS[name])
    return out


def module_card_keys() -> tuple[str, ...]:
    """Extra card front-matter keys that enabled modules allow (empty when no module is enabled)."""
    keys: list[str] = []
    for mod in module_hooks():
        keys.extend(getattr(mod, "CARD_KEYS", ()))
    return tuple(keys)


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
