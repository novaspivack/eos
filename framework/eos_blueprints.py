"""Pure-YAML Card Template & Nested-Loop Blueprint engine for EOS (EPIC_008_BPL).

Zero executable code in templates; pure Python 3.10+ stdlib + PyYAML only.

Search order (later overrides earlier for same name):
1. Built-in templates under ``framework/eos_templates/{cards,blueprints}/*.yaml``
2. Enabled optional modules declaring ``TEMPLATES_DIR``
3. Repository-local ``<repo_root>/eos/templates/{cards,blueprints}/*.yaml``
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import deque
from pathlib import Path
from typing import Any

from _atomic import atomic_write_text
import eos_config
try:
    import eos_privacy
except ImportError:  # pragma: no cover - package-relative fallback
    from . import eos_privacy

BUILTIN_TEMPLATES_ROOT = Path(__file__).resolve().parent / "eos_templates"
SAFE_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
VAR_PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")
_VALID_WHEN_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*(=|==|!=)\s*(.+?)\s*$")
_FORBIDDEN_TEMPLATE_EXEC_KEYS: frozenset[str] = frozenset({
    "eval",
    "exec",
    "shell",
    "command",
    "regex",
    "pattern",
    "script",
    "code",
    "python",
})
MAX_PERSONA_BRIEF_GUIDANCE_CHARS: int = 600

MANDATE_REQUIRED_DIALS: tuple[str, ...] = (
    "daily_cap_usd",
    "spend_cap_hourly_usd",
    "max_workers",
    "max_waves",
    "max_self_heal_retries",
    "max_runner_invocations_per_hour",
    "max_reflex_wakes_per_minute",
    "auto_pr",
)

MANDATE_RULE_OPERATORS: frozenset[str] = frozenset({
    "eq",
    "neq",
    "in",
    "not_in",
    "contains_ci",
    "startswith_ci",
    "endswith_ci",
    "lt",
    "lte",
    "gt",
    "gte",
    "exists",
    "glob_exact",
    "has_tag",
})


class BlueprintError(Exception):
    """Raised on invalid template/blueprint schema, missing vars/modules, cycles, or ID collisions."""


def _validate_slug(name: str, *, kind: str) -> str:
    clean = str(name or "").strip().lower()
    if not clean or not SAFE_NAME_RE.fullmatch(clean):
        raise BlueprintError(f"Invalid {kind} name {name!r}: must match {SAFE_NAME_RE.pattern}")
    return clean


def _iter_template_roots(repo_root: Path | None = None) -> list[tuple[str, Path]]:
    """Return ordered ``[(source_label, root_dir), ...]`` without following symlinks outside roots."""
    roots: list[tuple[str, Path]] = []
    if BUILTIN_TEMPLATES_ROOT.is_dir():
        roots.append(("builtin", BUILTIN_TEMPLATES_ROOT))

    try:
        for mod_name, mod in eos_config.module_hooks_by_name(repo_root=repo_root):
            tdir = getattr(mod, "TEMPLATES_DIR", None)
            if tdir is not None:
                cand = Path(tdir)
                if cand.is_dir() and not cand.is_symlink():
                    roots.append((f"module:{mod_name}", cand))
    except eos_config.EosConfigError:
        pass

    if repo_root is not None:
        rr = Path(repo_root).expanduser().resolve()
        local_dir = rr / "eos" / "templates"
        if local_dir.is_dir() and not local_dir.is_symlink():
            try:
                if local_dir.resolve().is_relative_to(rr):
                    roots.append(("repo", local_dir))
            except OSError:
                pass
    return roots


def _load_yaml_file(path: Path, *, root_dir: Path) -> dict[str, Any]:
    if path.is_symlink():
        raise BlueprintError(f"Refusing to load symlinked template file {path}")
    resolved = path.resolve()
    if not resolved.is_relative_to(root_dir.resolve()):
        raise BlueprintError(f"Template path {path} escapes template root {root_dir}")
    try:
        loaded = eos_config.yaml_safe_load(resolved.read_text(encoding="utf-8"))
    except Exception as exc:
        raise BlueprintError(f"Failed to parse YAML template {path.name}: {exc}") from exc
    if not isinstance(loaded, dict):
        raise BlueprintError(f"Template {path.name} must be a YAML mapping")
    return loaded


def _discover_entries(subdir: str, *, repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    entries: dict[str, dict[str, Any]] = {}
    for source_label, root_dir in _iter_template_roots(repo_root=repo_root):
        folder = root_dir / subdir
        if not folder.is_dir() or folder.is_symlink():
            continue
        for yml in sorted(folder.glob("*.yaml")):
            if yml.is_symlink() or not yml.is_file():
                continue
            slug = yml.stem.strip().lower()
            if not SAFE_NAME_RE.fullmatch(slug):
                continue
            data = _load_yaml_file(yml, root_dir=root_dir)
            data = dict(data)
            data.setdefault("name", slug)
            data["_source"] = source_label
            data["_path"] = str(yml.resolve())
            entries[slug] = data
    return entries


def list_card_templates(*, repo_root: Path | None = None) -> list[dict[str, Any]]:
    """Return metadata summaries for all available card templates."""
    entries = _discover_entries("cards", repo_root=repo_root)
    out: list[dict[str, Any]] = []
    for slug in sorted(entries):
        d = entries[slug]
        out.append({
            "name": slug,
            "title": str(d.get("title") or slug),
            "description": str(d.get("description") or "").strip(),
            "stage": str(d.get("stage") or "S1"),
            "kind": d.get("kind"),
            "tags": list(d.get("tags") or []),
            "required_modules": list(d.get("required_modules") or []),
            "required_vars": list(d.get("required_vars") or []),
            "source": str(d.get("_source") or "builtin"),
        })
    return out


def load_card_template(name: str, *, repo_root: Path | None = None) -> dict[str, Any]:
    """Load a single card template by slug."""
    slug = _validate_slug(name, kind="card template")
    entries = _discover_entries("cards", repo_root=repo_root)
    if slug not in entries:
        avail = ", ".join(sorted(entries)) or "none"
        raise BlueprintError(f"Unknown card template {slug!r} (available: {avail})")
    return dict(entries[slug])


def list_blueprints(*, repo_root: Path | None = None) -> list[dict[str, Any]]:
    """Return metadata summaries for all available loop blueprints."""
    entries = _discover_entries("blueprints", repo_root=repo_root)
    out: list[dict[str, Any]] = []
    for slug in sorted(entries):
        d = entries[slug]
        cards_list = d.get("cards") if isinstance(d.get("cards"), list) else []
        out.append({
            "name": slug,
            "title": str(d.get("title") or slug),
            "description": str(d.get("description") or "").strip(),
            "card_count": len(cards_list),
            "required_modules": list(d.get("required_modules") or []),
            "required_vars": list(d.get("required_vars") or []),
            "vars": dict(d.get("vars") or {}) if isinstance(d.get("vars"), dict) else {},
            "source": str(d.get("_source") or "builtin"),
        })
    return out


def load_blueprint(name: str, *, repo_root: Path | None = None) -> dict[str, Any]:
    """Load a single loop blueprint by slug."""
    slug = _validate_slug(name, kind="blueprint")
    entries = _discover_entries("blueprints", repo_root=repo_root)
    if slug not in entries:
        avail = ", ".join(sorted(entries)) or "none"
        raise BlueprintError(f"Unknown blueprint {slug!r} (available: {avail})")
    return dict(entries[slug])


def _assert_no_forbidden_exec_keys(obj: Any, *, context: str) -> None:
    if isinstance(obj, dict):
        bad = _FORBIDDEN_TEMPLATE_EXEC_KEYS & {str(k) for k in obj.keys()}
        if bad:
            raise BlueprintError(f"{context} contains forbidden executable key(s): {', '.join(sorted(bad))}")
        for v in obj.values():
            _assert_no_forbidden_exec_keys(v, context=context)
    elif isinstance(obj, list):
        for item in obj:
            _assert_no_forbidden_exec_keys(item, context=context)


def _validate_persona_template_data(slug: str, data: dict[str, Any]) -> None:
    _assert_no_forbidden_exec_keys(data, context=f"Persona template {slug!r}")
    if "can_edit_code" in data and not isinstance(data["can_edit_code"], bool):
        raise BlueprintError(f"Persona template {slug!r} 'can_edit_code' must be a boolean")
    if "allowed_write_paths" in data and data["allowed_write_paths"] is not None:
        awp = data["allowed_write_paths"]
        if not isinstance(awp, list) or not all(isinstance(x, str) and x.strip() for x in awp):
            raise BlueprintError(f"Persona template {slug!r} 'allowed_write_paths' must be a list of non-empty strings")
    if "research_access" in data and data["research_access"] is not None:
        ra = str(data["research_access"]).strip().lower()
        if ra not in eos_config.VALID_PERSONA_RESEARCH_ACCESS:
            raise BlueprintError(
                f"Persona template {slug!r} has invalid research_access {ra!r}"
            )
    guidance = data.get("brief_guidance")
    if guidance is not None:
        if not isinstance(guidance, str):
            raise BlueprintError(f"Persona template {slug!r} 'brief_guidance' must be a string")
        if len(guidance.strip()) > MAX_PERSONA_BRIEF_GUIDANCE_CHARS:
            raise BlueprintError(
                f"Persona template {slug!r} 'brief_guidance' exceeds {MAX_PERSONA_BRIEF_GUIDANCE_CHARS} chars"
            )


def list_persona_templates(repo_root: Path | str | None = None) -> list[dict[str, Any]]:
    """Return metadata summaries for all available opt-in generic persona templates."""
    rr = Path(repo_root).expanduser().resolve() if repo_root is not None else None
    entries = _discover_entries("personas", repo_root=rr)
    out: list[dict[str, Any]] = []
    for slug in sorted(entries):
        d = entries[slug]
        _validate_persona_template_data(slug, d)
        out.append({
            "name": slug,
            "title": str(d.get("title") or slug),
            "role": str(d.get("role") or slug).strip().lower(),
            "can_edit_code": bool(d.get("can_edit_code", False)),
            "allowed_write_paths": list(d.get("allowed_write_paths") or []),
            "recommended_model_tier": str(d.get("recommended_model_tier") or "standard").strip().lower(),
            "default_ac_format": str(d.get("default_ac_format") or "").strip().lower() or None,
            "composable_capability": bool(d.get("composable_capability", False)),
            "research_access": str(d.get("research_access") or "").strip().lower() or None,
            "description": str(d.get("description") or "").strip(),
            "brief_guidance": str(d.get("brief_guidance") or "").strip(),
            "source": str(d.get("_source") or "builtin"),
        })
    return out


def load_persona_template(slug: str, repo_root: Path | str | None = None) -> dict[str, Any]:
    """Load a single opt-in persona template by slug without mutating repository config."""
    clean_slug = _validate_slug(slug, kind="persona template")
    rr = Path(repo_root).expanduser().resolve() if repo_root is not None else None
    entries = _discover_entries("personas", repo_root=rr)
    if clean_slug not in entries:
        avail = ", ".join(sorted(entries)) or "none"
        raise BlueprintError(f"Unknown persona template {clean_slug!r} (available: {avail})")
    data = dict(entries[clean_slug])
    _validate_persona_template_data(clean_slug, data)
    return data


def enable_persona_template(
    repo_root: Path | str,
    slug_or_all: str,
    *,
    model_profile: str | None = None,
    research_access: str | None = None,
    dry_run: bool = False,
    force: bool = False,
) -> dict[str, Any]:
    """Opt-in enable one built-in/local persona template (or ``all``) in ``eos/eos_repo_config.yaml``."""
    try:
        import eos_security  # noqa: PLC0415
    except ImportError:
        from . import eos_security  # type: ignore[no-redef]
    try:
        import eos_skills  # noqa: PLC0415
    except ImportError:
        from . import eos_skills  # type: ignore[no-redef]

    rr = Path(repo_root).expanduser().resolve()
    raw_target = str(slug_or_all or "").strip()
    if not raw_target:
        raise BlueprintError("Persona slug or 'all' is required")
    if raw_target.lower() == "all":
        target_slugs = [item["name"] for item in list_persona_templates(repo_root=rr)]
        if not target_slugs:
            raise BlueprintError("No persona templates found to enable")
    else:
        target_slugs = [_validate_slug(raw_target, kind="persona template")]

    prepared: dict[str, dict[str, Any]] = {}
    for slug in target_slugs:
        tpl = load_persona_template(slug, repo_root=rr)
        tpl_path = Path(str(tpl.get("_path") or ""))
        if not tpl_path.is_file() or tpl_path.is_symlink():
            raise BlueprintError(f"Refusing invalid or symlinked persona template path for {slug!r}")
        raw_text = tpl_path.read_text(encoding="utf-8")
        scan = eos_skills.scan_skill_content(raw_text, repo_root=rr)
        if not scan.get("clean"):
            findings = "; ".join(scan.get("findings") or ["trap_scan_failed"])
            raise BlueprintError(f"Security scan rejected persona template {slug!r}: {findings}")

        if model_profile is not None and str(model_profile).strip():
            resolved_profile = eos_security.resolve_model_tier_to_router_profile(
                str(model_profile).strip(), repo_root=rr
            )
        else:
            resolved_profile = eos_security.resolve_model_tier_to_router_profile(
                tpl.get("recommended_model_tier") or "standard", repo_root=rr
            )

        eff_ra: str | None = None
        if research_access is not None and str(research_access).strip():
            eff_ra = str(research_access).strip().lower()
        elif tpl.get("research_access") is not None:
            eff_ra = str(tpl["research_access"]).strip().lower()
        elif tpl.get("composable_capability"):
            eff_ra = "local_only"
        if eff_ra is not None and eff_ra not in eos_config.VALID_PERSONA_RESEARCH_ACCESS:
            raise BlueprintError(
                f"Invalid research_access {eff_ra!r}; must be one of {', '.join(eos_config.VALID_PERSONA_RESEARCH_ACCESS)}"
            )

        entry: dict[str, Any] = {
            "role": str(tpl.get("role") or slug).strip().lower(),
            "can_edit_code": bool(tpl.get("can_edit_code", False)),
            "allowed_write_paths": list(tpl.get("allowed_write_paths") or []),
            "model_profile": resolved_profile,
            "source_format": "eos_persona_template",
            "template": slug,
        }
        if tpl.get("recommended_model_tier"):
            entry["recommended_model_tier"] = str(tpl["recommended_model_tier"]).strip().lower()
        if tpl.get("default_ac_format"):
            entry["default_ac_format"] = str(tpl["default_ac_format"]).strip().lower()
        if tpl.get("composable_capability"):
            entry["composable_capability"] = True
        if eff_ra is not None:
            entry["research_access"] = eff_ra
        if tpl.get("brief_guidance"):
            entry["brief_guidance"] = str(tpl["brief_guidance"]).strip()
        prepared[slug] = entry

    eos_dir = rr / "eos"
    cfg_path = eos_dir / "eos_repo_config.yaml"
    if eos_dir.is_symlink():
        raise BlueprintError(f"Refusing symlinked eos directory: {eos_dir}")
    if cfg_path.is_symlink():
        raise BlueprintError(f"Refusing symlinked repo config: {cfg_path}")

    existing_cfg: dict[str, Any] = {}
    if cfg_path.is_file():
        loaded = eos_config.yaml_safe_load(cfg_path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            existing_cfg = loaded
    raw_personas = existing_cfg.get("personas")
    personas_map: dict[str, Any] = dict(raw_personas) if isinstance(raw_personas, dict) else {}

    added: list[str] = []
    updated: list[str] = []
    skipped: list[str] = []
    for slug, entry in prepared.items():
        if slug in personas_map and not force:
            skipped.append(slug)
            continue
        if slug in personas_map:
            updated.append(slug)
        else:
            added.append(slug)
        personas_map[slug] = entry

    existing_cfg["personas"] = personas_map
    val_errs = eos_config.validate_personas_config(existing_cfg)
    if val_errs:
        raise BlueprintError(f"Invalid personas config: {'; '.join(val_errs)}")

    if not dry_run and (added or updated):
        eos_dir.mkdir(parents=True, exist_ok=True)
        eos_config._atomic_write_yaml_mapping(cfg_path, existing_cfg)
        eos_config._CONFIG = None

    return {
        "ok": True,
        "dry_run": bool(dry_run),
        "config_path": str(cfg_path),
        "enabled": [*added, *updated],
        "added": added,
        "updated": updated,
        "skipped": skipped,
        "personas": {s: personas_map[s] for s in target_slugs if s in personas_map},
    }


def _resolve_builtin_templates_subdir(subdir: str) -> Path:
    """Resolve a built-in template subdirectory across repo-local and wheel layouts without following symlinks."""
    pkg_root = Path(__file__).resolve().parent
    parent_root = pkg_root.parent
    candidates = (
        BUILTIN_TEMPLATES_ROOT / subdir,
        parent_root / "eos_pkg" / "_framework" / "eos_templates" / subdir,
        parent_root / "framework" / "eos_templates" / subdir,
    )
    for cand in candidates:
        if cand.is_symlink():
            raise BlueprintError(f"Refusing symlinked built-in {subdir} directory: {cand}")
        if cand.is_dir():
            return cand.resolve()
    raise BlueprintError(
        f"Built-in {subdir} templates directory not found under {BUILTIN_TEMPLATES_ROOT / subdir}"
    )


def mandate_templates_dir() -> Path:
    """Return the resolved built-in governance mandate templates directory."""
    return _resolve_builtin_templates_subdir("mandates")


def constitution_templates_dir() -> Path:
    """Return the resolved built-in Default EOS AI Constitution directory."""
    return _resolve_builtin_templates_subdir("constitution")


def _discover_mandate_entries(*, repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    entries: dict[str, dict[str, Any]] = {}
    builtin_mandates = mandate_templates_dir()
    builtin_root = builtin_mandates.parent
    for yml in sorted(builtin_mandates.glob("*.yaml")):
        if yml.is_symlink() or not yml.is_file():
            continue
        slug = yml.stem.strip().lower()
        if not SAFE_NAME_RE.fullmatch(slug):
            continue
        data = dict(_load_yaml_file(yml, root_dir=builtin_root))
        tid = str(data.get("id") or slug).strip().lower()
        if not SAFE_NAME_RE.fullmatch(tid):
            raise BlueprintError(f"Invalid mandate template id {tid!r} in {yml.name}")
        if tid in entries:
            raise BlueprintError(f"Duplicate mandate template id {tid!r} in {yml.name}")
        data.setdefault("id", tid)
        data.setdefault("name", tid)
        data["_source"] = "builtin"
        data["_path"] = str(yml.resolve())
        entries[tid] = data

    if repo_root is not None:
        for source_label, root_dir in _iter_template_roots(repo_root=repo_root):
            if root_dir.resolve() == builtin_root.resolve():
                continue
            folder = root_dir / "mandates"
            if not folder.is_dir() or folder.is_symlink():
                continue
            for yml in sorted(folder.glob("*.yaml")):
                if yml.is_symlink() or not yml.is_file():
                    continue
                slug = yml.stem.strip().lower()
                if not SAFE_NAME_RE.fullmatch(slug):
                    continue
                data = dict(_load_yaml_file(yml, root_dir=root_dir))
                tid = str(data.get("id") or slug).strip().lower()
                if not SAFE_NAME_RE.fullmatch(tid):
                    raise BlueprintError(f"Invalid mandate template id {tid!r} in {yml.name}")
                data.setdefault("id", tid)
                data.setdefault("name", tid)
                data["_source"] = source_label
                data["_path"] = str(yml.resolve())
                entries[tid] = data
    return entries


def _mandate_sort_key(item: dict[str, Any]) -> tuple[int, int, str]:
    is_guided = 0 if str(item.get("preset_group") or "") == "guided_primary" else 1
    raw_order = item.get("guided_order")
    order = int(raw_order) if isinstance(raw_order, int) and not isinstance(raw_order, bool) else 999
    return (is_guided, order, str(item.get("id") or ""))


def list_mandate_templates(*, repo_root: Path | None = None) -> list[dict[str, Any]]:
    """Return metadata summaries for all available governance mandate templates.

    Sorted with ``guided_primary`` presets (``guided_order`` 1..3) first,
    followed by ``department`` templates sorted by ``id``.
    """
    entries = _discover_mandate_entries(repo_root=repo_root)
    summaries: list[dict[str, Any]] = []
    for tid, d in entries.items():
        raw_order = d.get("guided_order")
        guided_order = int(raw_order) if isinstance(raw_order, int) and not isinstance(raw_order, bool) else None
        summaries.append({
            "id": tid,
            "name": str(d.get("name") or tid),
            "description": str(d.get("description") or "").strip(),
            "preset_group": str(d.get("preset_group") or "department"),
            "guided_order": guided_order,
            "visibility": str(d.get("visibility") or "public"),
            "private_department": bool(d.get("private_department", False)),
            "enforcement_mode": str(d.get("enforcement_mode") or "enforced"),
            "self_improvement_tier": str(d.get("self_improvement_tier") or "L1"),
            "dials": dict(d.get("dials") or {}) if isinstance(d.get("dials"), dict) else {},
            "private_departments": list(d.get("private_departments") or []),
            "rule_count": len(d.get("rules") or []) if isinstance(d.get("rules"), list) else 0,
            "source": str(d.get("_source") or "builtin"),
        })
    summaries.sort(key=_mandate_sort_key)
    return summaries


def load_mandate_template(template_id: str, *, repo_root: Path | None = None) -> dict[str, Any]:
    """Load a single governance mandate template by ID (pure read-only)."""
    slug = _validate_slug(template_id, kind="mandate template")
    entries = _discover_mandate_entries(repo_root=repo_root)
    if slug not in entries:
        avail = ", ".join(sorted(entries)) or "none"
        raise BlueprintError(f"Unknown mandate template {slug!r} (available: {avail})")
    return dict(entries[slug])


def load_default_constitution() -> dict[str, Any]:
    """Load the built-in Default EOS AI Constitution (Layer 0.5) YAML and Markdown (pure read-only)."""
    cdir = constitution_templates_dir()
    yaml_path = cdir / "eos_ai_constitution.yaml"
    md_path = cdir / "EOS_AI_CONSTITUTION.md"
    for label, path in (("YAML", yaml_path), ("Markdown", md_path)):
        if path.is_symlink():
            raise BlueprintError(f"Refusing symlinked Default EOS AI Constitution {label} file: {path}")
        if not path.is_file():
            raise BlueprintError(f"Missing Default EOS AI Constitution {label} file: {path}")
        if not path.resolve().is_relative_to(cdir.resolve()):
            raise BlueprintError(f"Default EOS AI Constitution {label} path escapes root {cdir}")

    yaml_data = _load_yaml_file(yaml_path, root_dir=cdir)
    if str(yaml_data.get("layer") or "") != "0.5":
        raise BlueprintError("Default EOS AI Constitution YAML must declare layer: '0.5'")
    if yaml_data.get("immutable_to_agents") is not True:
        raise BlueprintError("Default EOS AI Constitution YAML must declare immutable_to_agents: true")
    md_text = md_path.resolve().read_text(encoding="utf-8")
    canonical_payload = json.dumps(
        {"yaml": yaml_data, "markdown": md_text.replace("\r\n", "\n")},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    digest = hashlib.sha256(canonical_payload).hexdigest()
    return {
        "yaml": dict(yaml_data),
        "markdown": md_text,
        "yaml_path": str(yaml_path.resolve()),
        "markdown_path": str(md_path.resolve()),
        "sha256": digest,
    }


def parse_var_assignments(items: list[str] | None) -> dict[str, str]:
    """Parse CLI ``--var key=value`` pairs safely."""
    out: dict[str, str] = {}
    for raw in items or []:
        text = str(raw or "")
        if "=" not in text:
            raise BlueprintError(f"Invalid --var {text!r}: expected KEY=VALUE")
        k, v = text.split("=", 1)
        key = k.strip()
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            raise BlueprintError(f"Invalid variable name {key!r} in --var")
        out[key] = v
    return out


def _substitute_str(text: str, variables: dict[str, str]) -> str:
    def _repl(match: re.Match[str]) -> str:
        key = match.group(1)
        if key in variables:
            return str(variables[key])
        return match.group(0)

    return VAR_PLACEHOLDER_RE.sub(_repl, text)


def _coerce_extra_meta(
    extra_meta: dict[str, Any],
    module_schema: dict[str, str],
) -> dict[str, Any]:
    """Coerce string-substituted template ``extra_meta`` values to active ``CARD_SCHEMA`` scalar types."""
    out: dict[str, Any] = {}
    for k, v in extra_meta.items():
        if not isinstance(v, str):
            out[k] = v
            continue
        spec = str(module_schema.get(k) or "").strip()
        raw = v.strip()
        if spec == "int":
            try:
                out[k] = int(raw)
                continue
            except ValueError as exc:
                raise BlueprintError(f"Invalid integer value {v!r} for extra_meta[{k!r}]") from exc
        if spec == "float":
            try:
                out[k] = float(raw)
                continue
            except ValueError as exc:
                raise BlueprintError(f"Invalid float value {v!r} for extra_meta[{k!r}]") from exc
        if spec == "bool":
            low = raw.lower()
            if low in ("true", "yes", "1"):
                out[k] = True
                continue
            if low in ("false", "no", "0"):
                out[k] = False
                continue
            raise BlueprintError(f"Invalid boolean value {v!r} for extra_meta[{k!r}]")
        out[k] = v
    return out


def _substitute_value(value: Any, variables: dict[str, str]) -> Any:
    if isinstance(value, str):
        return _substitute_str(value, variables)
    if isinstance(value, list):
        return [_substitute_value(v, variables) for v in value]
    if isinstance(value, dict):
        return {k: _substitute_value(v, variables) for k, v in value.items()}
    return value


def _eval_when(expr: str | None, variables: dict[str, str]) -> bool:
    if not expr or not str(expr).strip():
        return True
    m = _VALID_WHEN_RE.match(str(expr))
    if not m:
        raise BlueprintError(f"Invalid blueprint 'when' condition {expr!r} (expected 'var=value' or 'var!=value')")
    key, op, rhs = m.group(1), m.group(2), m.group(3).strip().strip("\"'")
    lhs = str(variables.get(key, "")).strip().lower()
    target = rhs.strip().lower()
    if op in ("=", "=="):
        return lhs == target
    return lhs != target


def _check_required_modules(required_modules: list[str], *, repo_root: Path | None) -> None:
    if not required_modules:
        return
    enabled = set(eos_config.enabled_modules(repo_root=repo_root))
    missing = [m for m in required_modules if m not in enabled]
    if missing:
        raise BlueprintError(
            f"Required optional module(s) not enabled in eos_repo_config.yaml: {', '.join(missing)}. "
            f"Install/enable via scripts/install.py --with-module <name>."
        )


def _resolve_variables(spec: dict[str, Any], user_vars: dict[str, str] | None) -> dict[str, str]:
    defaults = spec.get("vars") if isinstance(spec.get("vars"), dict) else {}
    resolved: dict[str, str] = {str(k): str(v) for k, v in defaults.items()}
    for k, v in (user_vars or {}).items():
        resolved[str(k)] = str(v)
    req = spec.get("required_vars") if isinstance(spec.get("required_vars"), list) else []
    missing = [str(k) for k in req if not str(resolved.get(str(k), "")).strip()]
    if missing:
        raise BlueprintError(
            f"Missing required variable(s): {', '.join(missing)}. Provide via --var <name>=<value>."
        )
    return resolved


def render_card_from_template(
    template_name: str,
    *,
    repo_root: Path | None = None,
    variables: dict[str, str] | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Render a card template with variable substitution into structured card creation kwargs."""
    tpl = load_card_template(template_name, repo_root=repo_root)
    req_mods = [str(m).strip() for m in (tpl.get("required_modules") or []) if str(m).strip()]
    _check_required_modules(req_mods, repo_root=repo_root)
    resolved_vars = _resolve_variables(tpl, variables)

    raw_extra = _substitute_value(
        dict(tpl.get("extra_meta") or {}) if isinstance(tpl.get("extra_meta"), dict) else {},
        resolved_vars,
    )
    if tpl.get("visibility") is not None:
        raw_extra.setdefault("visibility", _substitute_value(tpl.get("visibility"), resolved_vars))
    if tpl.get("stream") is not None:
        raw_extra.setdefault("stream", _substitute_value(tpl.get("stream"), resolved_vars))
    if tpl.get("persona") is not None:
        raw_extra.setdefault("persona", _substitute_value(tpl.get("persona"), resolved_vars))
    if tpl.get("ac_format") is not None:
        raw_extra.setdefault("ac_format", _substitute_value(tpl.get("ac_format"), resolved_vars))
    try:
        mod_schema = eos_config.module_card_schema(repo_root=repo_root)
    except eos_config.EosConfigError:
        mod_schema = {}
    coerced_extra = _coerce_extra_meta(raw_extra, mod_schema)

    out: dict[str, Any] = {
        "template": tpl.get("name", template_name),
        "source": str(tpl.get("_source") or "builtin"),
        "title": _substitute_str(str(tpl.get("title") or template_name), resolved_vars),
        "stage": _substitute_str(str(tpl.get("stage") or "S1"), resolved_vars),
        "status": _substitute_str(str(tpl.get("status") or "todo"), resolved_vars),
        "kind": _substitute_value(tpl.get("kind"), resolved_vars),
        "severity": _substitute_value(tpl.get("severity"), resolved_vars),
        "tags": _substitute_value(list(tpl.get("tags") or []), resolved_vars),
        "awaiting": _substitute_value(tpl.get("awaiting"), resolved_vars),
        "question": _substitute_value(tpl.get("question"), resolved_vars),
        "scope": _substitute_str(str(tpl.get("scope") or ""), resolved_vars).strip(),
        "acceptance": _substitute_str(str(tpl.get("acceptance") or ""), resolved_vars).strip(),
        "key_facts": _substitute_str(str(tpl.get("key_facts") or ""), resolved_vars).strip(),
        "extra_meta": coerced_extra,
    }
    if overrides:
        for k, v in overrides.items():
            if v is None:
                continue
            if k == "tags" and isinstance(v, list):
                merged = list(dict.fromkeys([*out["tags"], *v]))
                out["tags"] = merged
            elif k == "scope" and isinstance(v, str) and v.strip():
                out["scope"] = v.strip()
            elif k == "extra_meta" and isinstance(v, dict):
                out["extra_meta"].update(v)
            else:
                out[k] = v
    return out


def _check_dag_acyclic(nodes: list[str], deps_map: dict[str, list[str]]) -> None:
    """Validate that intra-blueprint dependency edges are strictly acyclic (Kahn's algorithm)."""
    node_set = set(nodes)
    indeg: dict[str, int] = {n: 0 for n in nodes}
    children: dict[str, list[str]] = {n: [] for n in nodes}
    for n in nodes:
        for dep in deps_map.get(n, []):
            if dep in node_set:
                indeg[n] += 1
                children[dep].append(n)
    q = deque(n for n in nodes if indeg[n] == 0)
    visited = 0
    while q:
        cur = q.popleft()
        visited += 1
        for nxt in children[cur]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                q.append(nxt)
    if visited != len(nodes):
        cycle_nodes = sorted(n for n, d in indeg.items() if d > 0)
        raise BlueprintError(f"Blueprint dependency graph contains a cycle involving: {', '.join(cycle_nodes)}")


def _build_card_markdown(
    epic_mod: Any,
    meta: dict[str, Any],
    *,
    scope: str,
    acceptance: str,
    key_facts: str,
) -> str:
    """Render card Markdown using epic.py's front-matter formatter with template body sections."""
    base_md = epic_mod.card_text(meta, scope or epic_mod.PLACEHOLDER_SCOPE)
    if acceptance:
        base_md = base_md.replace(epic_mod.PLACEHOLDER_ACCEPTANCE, acceptance, 1)
    if key_facts:
        ph_kf = getattr(epic_mod, "PLACEHOLDER_KEY_FACTS", "<Numbers, commits, paths, agent ids this work depends on or produced.>")
        if ph_kf in base_md:
            base_md = base_md.replace(ph_kf, key_facts, 1)
        else:
            base_md = base_md.replace(
                "## Key facts\n\n(none yet)",
                f"## Key facts\n\n{key_facts}",
                1,
            )
    return base_md


def apply_blueprint(
    epic: Any,
    blueprint_name: str,
    *,
    epic_mod: Any,
    variables: dict[str, str] | None = None,
    dry_run: bool = False,
    enable_personas: bool = False,
) -> dict[str, Any]:
    """Validate and atomically apply a loop blueprint to ``epic`` under a single ``epic_lock``."""
    repo_root = epic.repo_root or epic.root
    bp = load_blueprint(blueprint_name, repo_root=repo_root)
    req_mods = [str(m).strip() for m in (bp.get("required_modules") or []) if str(m).strip()]
    _check_required_modules(req_mods, repo_root=repo_root)
    resolved_vars = _resolve_variables(bp, variables)

    raw_cards = bp.get("cards")
    if not isinstance(raw_cards, list) or not raw_cards:
        raise BlueprintError(f"Blueprint {blueprint_name!r} defines no cards")

    # 1. Filter conditional cards and build key -> card_id mapping
    active_entries: list[dict[str, Any]] = []
    for idx, entry in enumerate(raw_cards):
        if not isinstance(entry, dict):
            raise BlueprintError(f"Blueprint {blueprint_name!r} cards[{idx}] must be a mapping")
        if not _eval_when(entry.get("when"), resolved_vars):
            continue
        active_entries.append(entry)

    if not active_entries:
        raise BlueprintError(f"Blueprint {blueprint_name!r} produced zero active cards after evaluating conditions")

    eff_stages = epic_mod._effective_stages(repo_root)
    eff_cid_re = epic_mod._effective_card_id_re(repo_root)
    module_schema = epic_mod._module_card_schema(repo_root)

    # First pass: plan IDs and check intra-blueprint aliases/dependencies
    planned_specs: list[dict[str, Any]] = []
    alias_to_id: dict[str, str] = {}
    planned_ids: set[str] = set()

    def _plan_cards(existing_ids: set[str]) -> list[dict[str, Any]]:
        planned_specs.clear()
        alias_to_id.clear()
        planned_ids.clear()
        stage_counters: dict[str, int] = {}

        def _next_id_for_stage(stage_prefix: str) -> str:
            st = stage_prefix.upper()
            n = stage_counters.get(st, 0)
            while True:
                n += 1
                cand = f"{st}-{n:02d}"
                if cand not in existing_ids and cand not in planned_ids:
                    stage_counters[st] = n
                    return cand

        # Assign concrete IDs
        for idx, entry in enumerate(active_entries):
            tpl_name = str(entry.get("template") or "").strip()
            base = (
                render_card_from_template(tpl_name, repo_root=repo_root, variables=resolved_vars)
                if tpl_name
                else {
                    "title": "",
                    "stage": "S1",
                    "status": "todo",
                    "kind": None,
                    "severity": None,
                    "tags": [],
                    "awaiting": None,
                    "question": None,
                    "scope": "",
                    "acceptance": "",
                    "key_facts": "",
                    "extra_meta": {},
                }
            )
            stage = _substitute_str(str(entry.get("stage") or base["stage"] or "S1"), resolved_vars).strip().upper()
            if stage not in eff_stages:
                raise BlueprintError(
                    f"Blueprint {blueprint_name!r} cards[{idx}] uses unsupported stage {stage!r} "
                    f"(allowed: {', '.join(eff_stages)})"
                )
            explicit_id = _substitute_str(str(entry.get("id") or ""), resolved_vars).strip()
            cid = explicit_id if explicit_id else _next_id_for_stage(stage)
            if epic_mod.D_ID_RE.match(cid) or not eff_cid_re.match(cid):
                raise BlueprintError(f"Blueprint {blueprint_name!r} resolved invalid card ID {cid!r}")
            if cid in existing_ids:
                raise BlueprintError(f"Card {cid!r} already exists in {epic.name}")
            if cid in planned_ids:
                raise BlueprintError(f"Blueprint {blueprint_name!r} defines duplicate card ID {cid!r}")
            planned_ids.add(cid)

            key = str(entry.get("key") or cid).strip()
            if key in alias_to_id:
                raise BlueprintError(f"Blueprint {blueprint_name!r} defines duplicate card key {key!r}")
            alias_to_id[key] = cid
            alias_to_id[cid] = cid

            title = _substitute_str(str(entry.get("title") or base["title"] or cid), resolved_vars).strip()
            status = _substitute_str(str(entry.get("status") or base["status"] or "todo"), resolved_vars).strip()
            if status not in epic_mod.STATUSES:
                raise BlueprintError(f"Blueprint {blueprint_name!r} card {cid!r} has invalid status {status!r}")
            tags_raw = [*list(base.get("tags") or []), *_substitute_value(list(entry.get("tags") or []), resolved_vars)]
            tags = list(dict.fromkeys(str(t).strip() for t in tags_raw if str(t).strip()))
            scope = _substitute_str(str(entry.get("scope") or base.get("scope") or ""), resolved_vars).strip()
            acceptance = _substitute_str(str(entry.get("acceptance") or base.get("acceptance") or ""), resolved_vars).strip()
            key_facts = _substitute_str(str(entry.get("key_facts") or base.get("key_facts") or ""), resolved_vars).strip()
            awaiting = _substitute_value(entry.get("awaiting", base.get("awaiting")), resolved_vars)
            question = _substitute_value(entry.get("question", base.get("question")), resolved_vars)
            owns_paths = _substitute_value(list(entry.get("owns_paths") or []), resolved_vars)
            spec_refs = _substitute_value(list(entry.get("spec") or []), resolved_vars)
            extra_meta = dict(base.get("extra_meta") or {})
            if isinstance(entry.get("extra_meta"), dict):
                extra_meta.update(_substitute_value(entry["extra_meta"], resolved_vars))
            if entry.get("visibility") is not None:
                extra_meta["visibility"] = _substitute_value(entry.get("visibility"), resolved_vars)
            if entry.get("stream") is not None:
                extra_meta["stream"] = _substitute_value(entry.get("stream"), resolved_vars)
            if entry.get("persona") is not None:
                extra_meta["persona"] = _substitute_value(entry.get("persona"), resolved_vars)
            if entry.get("ac_format") is not None:
                extra_meta["ac_format"] = _substitute_value(entry.get("ac_format"), resolved_vars)

            # Keep only extra_meta keys allowed by core or enabled modules, never lock/provenance keys
            forbidden_extra = getattr(epic_mod, "_EXTRA_META_FORBIDDEN_KEYS", frozenset({
                "id", "created_by", "agent", "claim_epoch", "claimed_at", "owner_pid",
                "session_tool", "session_id", "chat_title", "worktree", "branch", "started",
            }))
            allowed_extra = (set(epic_mod.OPTIONAL_KEYS) | set(module_schema.keys())) - set(forbidden_extra)
            filtered_extra = _coerce_extra_meta(
                {k: v for k, v in extra_meta.items() if k in allowed_extra},
                module_schema,
            )

            planned_specs.append({
                "key": key,
                "id": cid,
                "title": title,
                "stage": stage,
                "status": status,
                "kind": _substitute_value(entry.get("kind", base.get("kind")), resolved_vars),
                "severity": _substitute_value(entry.get("severity", base.get("severity")), resolved_vars),
                "tags": tags,
                "awaiting": awaiting,
                "question": question,
                "owns_paths": [str(p).strip() for p in owns_paths if str(p).strip()],
                "spec": [str(s).strip() for s in spec_refs if str(s).strip()],
                "raw_depends_on": [str(d).strip() for d in (entry.get("depends_on") or []) if str(d).strip()],
                "scope": scope,
                "acceptance": acceptance,
                "key_facts": key_facts,
                "extra_meta": filtered_extra,
                "template": tpl_name or None,
            })

        # Second pass: resolve depends_on aliases & validate DAG acyclicity
        deps_map: dict[str, list[str]] = {}
        for item in planned_specs:
            resolved_deps: list[str] = []
            for raw_dep in item["raw_depends_on"]:
                dep_sub = _substitute_str(raw_dep, resolved_vars).strip()
                if dep_sub in alias_to_id:
                    target_id = alias_to_id[dep_sub]
                elif dep_sub in existing_ids or "/" in dep_sub:
                    target_id = dep_sub
                else:
                    # If the dependency refers to a skipped conditional card key, omit cleanly if defined in raw_cards
                    all_defined_keys = {str(e.get("key") or e.get("id") or "").strip() for e in raw_cards if isinstance(e, dict)}
                    if dep_sub in all_defined_keys:
                        continue
                    raise BlueprintError(
                        f"Blueprint {blueprint_name!r} card {item['id']!r} depends on unknown key/card {dep_sub!r}"
                    )
                if target_id == item["id"]:
                    raise BlueprintError(f"Blueprint {blueprint_name!r} card {item['id']!r} cannot depend on itself")
                if target_id not in resolved_deps:
                    resolved_deps.append(target_id)
            item["depends_on"] = resolved_deps
            deps_map[item["id"]] = resolved_deps

        _check_dag_acyclic([it["id"] for it in planned_specs], deps_map)
        return list(planned_specs)

    if dry_run:
        existing_cards, _ = epic_mod.load_cards(epic)
        plan = _plan_cards(set(existing_cards.keys()))
        for c in plan:
            c_extra = c.get("extra_meta") or {}
            privacy_res = eos_privacy.enforce_card_write_privacy(
                repo_root,
                epic_root=epic.root,
                card_id=c["id"],
                visibility=c_extra.get("visibility"),
                stream_id=c_extra.get("stream"),
                tags=c.get("tags"),
            )
            if privacy_res.get("decision") == "redirect_to_private_stream":
                raise eos_privacy.PrivacyPolicyError(
                    f"Privacy guardrail blocked blueprint card {c['id']!r} in non-private epic {epic.name!r}: "
                    f"blueprints cannot silently redirect individual cards across epics.",
                    decision="block_private_in_tracked_path",
                    details={
                        "card_id": c["id"],
                        "epic": epic.name,
                        "reasons": privacy_res.get("reasons") or [],
                    },
                )
        eff_cfg_dry = epic_mod._effective_repo_config(repo_root)
        enabled_dry = {
            str(k).strip().lower()
            for k in (eff_cfg_dry.get("personas") or {}).keys()
            if str(k).strip()
        }
        ref_personas_dry = sorted({
            str((c.get("extra_meta") or {}).get("persona") or "").strip()
            for c in plan
            if str((c.get("extra_meta") or {}).get("persona") or "").strip()
        })
        missing_dry = [p for p in ref_personas_dry if p.lower() not in enabled_dry]
        warnings_dry: list[str] = []
        if missing_dry and not enable_personas:
            for p_slug in missing_dry:
                warnings_dry.append(
                    f"Persona '{p_slug}' referenced in blueprint {blueprint_name!r} is not enabled in "
                    f"eos/eos_repo_config.yaml; run 'epic.py personas enable {p_slug}' before claiming."
                )
        return {
            "ok": True,
            "dry_run": True,
            "blueprint": blueprint_name,
            "epic": epic.name,
            "variables": resolved_vars,
            "warnings": warnings_dry,
            "personas_to_enable": missing_dry if enable_personas else [],
            "cards": [
                {
                    "id": c["id"],
                    "title": c["title"],
                    "stage": c["stage"],
                    "depends_on": c["depends_on"],
                    "tags": c["tags"],
                    "template": c["template"],
                    **({"persona": (c.get("extra_meta") or {}).get("persona")} if (c.get("extra_meta") or {}).get("persona") else {}),
                    **({"ac_format": (c.get("extra_meta") or {}).get("ac_format")} if (c.get("extra_meta") or {}).get("ac_format") else {}),
                }
                for c in plan
            ],
        }

    # Atomic apply under a single epic_lock (all-or-nothing)
    today = epic_mod.today_et()
    eff_cfg = epic_mod._effective_repo_config(repo_root)
    local_handle = str(eos_config.resolve_local_identity(repo_root, eff_cfg).get("handle") or "").strip() or None
    written_paths: list[Path] = []
    with epic_mod.epic_lock(epic):
        existing_cards, _ = epic_mod.load_cards(epic)
        plan = _plan_cards(set(existing_cards.keys()))

        # Stage and validate every card before writing anything to disk
        staged: list[tuple[Path, str, dict[str, Any]]] = []
        for c in plan:
            meta: dict[str, Any] = {
                "id": c["id"],
                "title": c["title"],
                "stage": c["stage"],
                "lane": None,
                "gate": None,
                "status": c["status"],
                "owner": None,
                "depends_on": c["depends_on"],
                "decisions": [],
                "spec": c["spec"],
                "evidence": [],
                "created": today,
                "updated": today,
            }
            if local_handle:
                meta["created_by"] = local_handle
            if c.get("kind"):
                meta["kind"] = c["kind"]
            if c.get("severity"):
                meta["severity"] = c["severity"]
            if c.get("tags"):
                meta["tags"] = c["tags"]
            if c.get("owns_paths"):
                meta["owns_paths"] = c["owns_paths"]
            if c.get("awaiting"):
                meta["awaiting"] = c["awaiting"]
            if c.get("question"):
                meta["question"] = c["question"]
            for ek, ev in c.get("extra_meta", {}).items():
                if ev is not None:
                    meta[ek] = ev

            md_text = _build_card_markdown(
                epic_mod,
                meta,
                scope=c["scope"],
                acceptance=c["acceptance"],
                key_facts=c["key_facts"],
            )
            dest = epic.work / f"{c['id']}.md"
            if dest.exists():
                raise BlueprintError(f"Card file {dest.name} already exists")
            # Validate staged card schema and write-time privacy policy before touching disk
            fm_text, parsed_body, _body_line = epic_mod.split_front_matter(md_text)
            parsed_fm = eos_config.yaml_safe_load(fm_text or "") or {}
            probe_card = epic_mod.Card(path=dest, meta=parsed_fm, body=parsed_body)
            schema_errs = epic_mod.validate_card_schema(probe_card, repo_root=repo_root)
            if schema_errs:
                raise BlueprintError(f"Staged card {c['id']} failed schema validation: {'; '.join(schema_errs)}")
            privacy_res = eos_privacy.enforce_card_write_privacy(
                repo_root,
                epic_root=epic.root,
                card_id=c["id"],
                visibility=meta.get("visibility"),
                stream_id=meta.get("stream"),
                tags=c.get("tags"),
            )
            if privacy_res.get("decision") == "redirect_to_private_stream":
                raise eos_privacy.PrivacyPolicyError(
                    f"Privacy guardrail blocked blueprint card {c['id']!r} in non-private epic {epic.name!r}: "
                    f"blueprints cannot silently redirect individual cards across epics.",
                    decision="block_private_in_tracked_path",
                    details={
                        "card_id": c["id"],
                        "epic": epic.name,
                        "reasons": privacy_res.get("reasons") or [],
                    },
                )
            staged.append((dest, md_text, c))

        epic.work.mkdir(parents=True, exist_ok=True)
        try:
            for dest, md_text, _c in staged:
                atomic_write_text(dest, md_text, encoding="utf-8")
                written_paths.append(dest)
        except BaseException:
            # Roll back partial writes within this failed atomic apply
            for p in written_paths:
                try:
                    p.unlink()
                except OSError:
                    pass
            raise

    # Opt-in persona enablement or unenabled persona warnings (strictly outside epic_lock)
    enabled_persona_keys = {
        str(k).strip().lower()
        for k in (eff_cfg.get("personas") or {}).keys()
        if str(k).strip()
    }
    referenced_personas = sorted({
        str((c.get("extra_meta") or {}).get("persona") or "").strip()
        for _d, _t, c in staged
        if str((c.get("extra_meta") or {}).get("persona") or "").strip()
    })
    missing_personas = [p for p in referenced_personas if p.lower() not in enabled_persona_keys]
    enabled_personas_list: list[str] = []
    warnings: list[str] = []
    if missing_personas:
        if enable_personas:
            avail_templates = {item["name"] for item in list_persona_templates(repo_root=repo_root)}
            for p_slug in missing_personas:
                norm_slug = p_slug.lower()
                if norm_slug in avail_templates:
                    enable_persona_template(repo_root, norm_slug)
                    enabled_personas_list.append(norm_slug)
                else:
                    warnings.append(
                        f"Persona '{p_slug}' referenced in blueprint {blueprint_name!r} has no built-in/local template to auto-enable."
                    )
        else:
            for p_slug in missing_personas:
                warnings.append(
                    f"Persona '{p_slug}' referenced in blueprint {blueprint_name!r} is not enabled in "
                    f"eos/eos_repo_config.yaml; run 'epic.py personas enable {p_slug}' before claiming."
                )

    # Refresh derived state cleanly outside lock
    try:
        epic_mod.render_epic(epic)
    except Exception:
        pass

    return {
        "ok": True,
        "dry_run": False,
        "blueprint": blueprint_name,
        "epic": epic.name,
        "variables": resolved_vars,
        "created_ids": [c["id"] for _d, _t, c in staged],
        "enabled_personas": enabled_personas_list,
        "warnings": warnings,
        "cards": [
            {
                "id": c["id"],
                "title": c["title"],
                "stage": c["stage"],
                "depends_on": c["depends_on"],
                "tags": c["tags"],
                "template": c["template"],
                **({"persona": (c.get("extra_meta") or {}).get("persona")} if (c.get("extra_meta") or {}).get("persona") else {}),
                **({"ac_format": (c.get("extra_meta") or {}).get("ac_format")} if (c.get("extra_meta") or {}).get("ac_format") else {}),
            }
            for _d, _t, c in staged
        ],
    }
