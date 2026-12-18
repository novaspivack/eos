"""Pure-YAML Card Template, Loop Blueprint & Composable Workflow engine for EOS.

Zero executable code in templates; pure Python 3.10+ stdlib + PyYAML only.

Search order (later overrides earlier for same name):
1. Built-in templates under ``framework/cns_templates/{cards,blueprints,workflows}/*.yaml``
2. Enabled optional modules declaring ``TEMPLATES_DIR``
3. Repository-local ``<repo_root>/eos/templates/{cards,blueprints,workflows}/*.yaml``
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import re
from collections import deque
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from _atomic import atomic_write_text
import cns_config
try:
    import cns_privacy
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_privacy
try:
    import cns_security
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_security
try:
    import cns_skills
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_skills

BUILTIN_TEMPLATES_ROOT = Path(__file__).resolve().parent / "cns_templates"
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
DEFAULT_MAX_WORKFLOW_DEPTH: int = 4
HARD_MAX_WORKFLOW_DEPTH: int = 6
HARD_MAX_WORKFLOW_CARDS: int = 40
HARD_MAX_LOOP_ITERATIONS: int = 10
HARD_MAX_WORKFLOW_EXPANSION_STEPS: int = 200
_TOPIC_FALLBACK_KEYS: tuple[str, ...] = ("feature", "product", "problem", "artifact")
_ALLOWED_INITIAL_BLUEPRINT_STATUSES: frozenset[str] = frozenset({"todo", "blocked"})
VALID_BLUEPRINT_CATEGORIES: frozenset[str] = frozenset({"engineering", "vertical"})
_VALID_STREAM_PRESET_KINDS: frozenset[str] = frozenset({
    "cns_epics",
    "epics_dir",
    "epic_stream",
    "epics_list",
    "markdown_dir",
    "markdown_table",
    "knowledge_index",
})
_VALID_STREAM_PRESET_STREAM_KINDS: frozenset[str] = frozenset({"delivery_epic", "standing_stream"})
_RESERVED_BUILTIN_STREAM_IDS: frozenset[str] = frozenset({"inbox", "epics", "bugs"})

_DEFAULT_WORKFLOW_STAGES: tuple[str, ...] = (
    "S1", "S2", "S3", "REL", "P", "R", "D", "F", "B", "K", "INB", "REV", "DEC", "EVAL",
)
_DEFAULT_WORKFLOW_STATUSES: frozenset[str] = frozenset({
    "todo", "blocked",
})
_DEFAULT_WORKFLOW_CID_RE = re.compile(r"^(?:[A-Z0-9]+)-[A-Za-z0-9-]+$")
_DEFAULT_D_ID_RE = re.compile(r"^D-\d{8}-\d+$")
_DEFAULT_OPTIONAL_KEYS: frozenset[str] = frozenset({
    "kind", "severity", "lane", "gate", "priority", "hold", "visibility", "stream",
    "persona", "ac_format", "team", "awaiting", "awaiting_kind", "question", "owns_paths", "spec", "tags",
    "review_contract", "requires_capabilities", "model_profile", "budget", "resources",
    "loop_contract", "methodology",
})
_DEFAULT_EXTRA_META_FORBIDDEN_KEYS: frozenset[str] = frozenset({
    "id", "created_by", "agent", "completed_by", "claim_epoch", "claimed_at", "claimed_session_id", "owner_pid",
    "session_tool", "session_id", "chat_title", "worktree", "branch", "started",
    "skeptic_by", "skeptic_override_by", "skeptic_override_reason", "skeptic_override_at", "skeptic_override_actor",
    "auditor_model", "auditor_model_family", "cross_model_attestation",
    "human_promoted", "quarantine", "trust_tier", "auto_dispatch", "evidence_hashes",
    "archived", "trashed", "deleted_at",
})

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
        for mod_name, mod in cns_config.module_hooks_by_name(repo_root=repo_root):
            tdir = getattr(mod, "TEMPLATES_DIR", None)
            if tdir is not None:
                cand = Path(tdir)
                if cand.is_dir() and not cand.is_symlink():
                    roots.append((f"module:{mod_name}", cand))
    except cns_config.SwarmCNSConfigError:
        pass

    if repo_root is not None:
        rr = Path(repo_root).expanduser().resolve()
        for rt_name in ("cns", "eos"):
            local_dir = rr / rt_name / "templates"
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
        loaded = cns_config.yaml_safe_load(resolved.read_text(encoding="utf-8"))
    except Exception as exc:
        raise BlueprintError(f"Failed to parse YAML template {path.name}: {exc}") from exc
    if not isinstance(loaded, dict):
        raise BlueprintError(f"Template {path.name} must be a YAML mapping")
    return loaded


def _discover_entries(subdir: str, *, repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    entries: dict[str, dict[str, Any]] = {}
    strict_symlinks = subdir in ("workflows", "teams", "blueprints")
    if strict_symlinks and repo_root is not None:
        rr = Path(repo_root).expanduser().resolve()
        for rt_name in ("cns", "eos"):
            local_templates_dir = rr / rt_name / "templates"
            if local_templates_dir.is_symlink():
                raise BlueprintError(f"Refusing symlinked templates directory {local_templates_dir}")
    for source_label, root_dir in _iter_template_roots(repo_root=repo_root):
        folder = root_dir / subdir
        if folder.is_symlink():
            if strict_symlinks:
                raise BlueprintError(f"Refusing symlinked {subdir} directory {folder}")
            continue
        if not folder.is_dir():
            continue
        for yml in sorted(folder.glob("*.yaml")):
            if yml.is_symlink():
                if strict_symlinks:
                    _load_yaml_file(yml, root_dir=root_dir)
                continue
            if not yml.is_file():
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


def _validate_card_template_data(
    slug: str,
    data: dict[str, Any],
    *,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    _assert_no_forbidden_exec_keys(data, context=f"Card template {slug!r}")
    _scan_repo_yaml_if_applicable(data, kind_label="card template", slug=slug, repo_root=repo_root)
    return data


def _validate_blueprint_data(
    slug: str,
    data: dict[str, Any],
    *,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    _assert_no_forbidden_exec_keys(data, context=f"Blueprint {slug!r}")
    _scan_repo_yaml_if_applicable(data, kind_label="blueprint", slug=slug, repo_root=repo_root)

    if "category" in data and data["category"] is not None:
        raw_cat = data["category"]
        if not isinstance(raw_cat, str) or not raw_cat.strip():
            raise BlueprintError(f"Blueprint {slug!r} 'category' must be a non-empty string")
        norm_cat = raw_cat.strip().lower()
        if norm_cat not in VALID_BLUEPRINT_CATEGORIES:
            raise BlueprintError(
                f"Blueprint {slug!r} has invalid category {raw_cat!r}; "
                f"expected one of {', '.join(sorted(VALID_BLUEPRINT_CATEGORIES))}"
            )

    if "recommended_personas" in data and data["recommended_personas"] is not None:
        raw_rp = data["recommended_personas"]
        if not isinstance(raw_rp, list) or not all(isinstance(p, str) and p.strip() for p in raw_rp):
            raise BlueprintError(
                f"Blueprint {slug!r} 'recommended_personas' must be a list of non-empty persona slugs"
            )
        for p in raw_rp:
            _validate_slug(p, kind="persona template")

    if "stream_presets" in data and data["stream_presets"] is not None:
        raw_sp = data["stream_presets"]
        if not isinstance(raw_sp, list):
            raise BlueprintError(f"Blueprint {slug!r} 'stream_presets' must be a list of mappings")
        seen_preset_ids: set[str] = set()
        for idx, item in enumerate(raw_sp):
            if not isinstance(item, dict):
                raise BlueprintError(f"Blueprint {slug!r} stream_presets[{idx}] must be a mapping")
            _assert_no_forbidden_exec_keys(item, context=f"Blueprint {slug!r} stream_presets[{idx}]")
            raw_sid = item.get("id")
            if not isinstance(raw_sid, str) or not raw_sid.strip():
                raise BlueprintError(f"Blueprint {slug!r} stream_presets[{idx}] missing non-empty 'id'")
            sid = _validate_slug(raw_sid, kind="stream preset")
            if sid in _RESERVED_BUILTIN_STREAM_IDS:
                raise BlueprintError(
                    f"Blueprint {slug!r} stream_presets[{idx}] cannot override reserved built-in stream {sid!r}"
                )
            if sid in seen_preset_ids:
                raise BlueprintError(f"Blueprint {slug!r} defines duplicate stream_preset id {sid!r}")
            seen_preset_ids.add(sid)

            lbl = item.get("label") if item.get("label") is not None else item.get("title")
            if not isinstance(lbl, str) or not lbl.strip():
                raise BlueprintError(f"Blueprint {slug!r} stream_presets[{idx}] missing non-empty 'label'")

            kind = str(item.get("kind") or "").strip().lower()
            if kind not in _VALID_STREAM_PRESET_KINDS:
                raise BlueprintError(
                    f"Blueprint {slug!r} stream_presets[{idx}] has invalid kind {item.get('kind')!r}"
                )

            skind = str(item.get("stream_kind") or "").strip().lower()
            if skind not in _VALID_STREAM_PRESET_STREAM_KINDS:
                raise BlueprintError(
                    f"Blueprint {slug!r} stream_presets[{idx}] has invalid stream_kind {item.get('stream_kind')!r}"
                )

            if item.get("custom") is not True:
                raise BlueprintError(
                    f"Blueprint {slug!r} stream_presets[{idx}] ({sid!r}) must declare custom: true "
                    f"to preserve specs/ epic auto-discovery"
                )

            raw_path = item.get("path")
            if not isinstance(raw_path, str) or not raw_path.strip():
                raise BlueprintError(f"Blueprint {slug!r} stream_presets[{idx}] missing non-empty 'path'")
            try:
                norm_paths = cns_config._normalized_stream_rel_paths({"path": raw_path})
            except cns_config.SwarmCNSConfigError as exc:
                raise BlueprintError(
                    f"Blueprint {slug!r} stream_presets[{idx}] has unsafe path {raw_path!r}: {exc}"
                ) from exc
            if not norm_paths:
                raise BlueprintError(f"Blueprint {slug!r} stream_presets[{idx}] has empty path {raw_path!r}")
            if norm_paths[0].lower() == "specs":
                raise BlueprintError(
                    f"Blueprint {slug!r} stream_presets[{idx}] path cannot claim root 'specs' directory"
                )

            vis_raw = item.get("visibility")
            norm_vis = "public"
            if vis_raw is not None:
                try:
                    norm_vis = cns_privacy.normalize_visibility(vis_raw)
                except ValueError as exc:
                    raise BlueprintError(
                        f"Blueprint {slug!r} stream_presets[{idx}] invalid visibility {vis_raw!r}: {exc}"
                    ) from exc
            if (norm_vis == "local_private" or bool(item.get("private"))) and cns_config._paths_overlap_rel(
                norm_paths[0].lower(), "specs"
            ):
                raise BlueprintError(
                    f"Blueprint {slug!r} local_private stream_preset {sid!r} cannot overlap 'specs/'"
                )
    return data


def list_card_templates(*, repo_root: Path | None = None) -> list[dict[str, Any]]:
    """Return metadata summaries for all available card templates."""
    entries = _discover_entries("cards", repo_root=repo_root)
    out: list[dict[str, Any]] = []
    for slug in sorted(entries):
        d = _validate_card_template_data(slug, dict(entries[slug]), repo_root=repo_root)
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
    return _validate_card_template_data(slug, dict(entries[slug]), repo_root=repo_root)


def list_blueprints(*, repo_root: Path | None = None, category: str | None = None) -> list[dict[str, Any]]:
    """Return metadata summaries for all available loop blueprints (optionally filtered by ``category``)."""
    cat_filter: str | None = None
    if category is not None and str(category).strip():
        cat_filter = str(category).strip().lower()
        if cat_filter != "all" and cat_filter not in VALID_BLUEPRINT_CATEGORIES:
            raise BlueprintError(
                f"Invalid blueprint category {category!r}; "
                f"expected one of {', '.join(sorted(VALID_BLUEPRINT_CATEGORIES))}"
            )
    entries = _discover_entries("blueprints", repo_root=repo_root)
    out: list[dict[str, Any]] = []
    for slug in sorted(entries):
        d = _validate_blueprint_data(slug, dict(entries[slug]), repo_root=repo_root)
        bp_cat = str(d.get("category") or "engineering").strip().lower() or "engineering"
        if cat_filter is not None and cat_filter != "all" and bp_cat != cat_filter:
            continue
        cards_list = d.get("cards") if isinstance(d.get("cards"), list) else []
        out.append({
            "name": slug,
            "title": str(d.get("title") or slug),
            "description": str(d.get("description") or "").strip(),
            "category": bp_cat,
            "card_count": len(cards_list),
            "required_modules": list(d.get("required_modules") or []),
            "required_vars": list(d.get("required_vars") or []),
            "recommended_personas": [str(p).strip() for p in (d.get("recommended_personas") or []) if str(p).strip()],
            "stream_presets": [dict(sp) for sp in (d.get("stream_presets") or []) if isinstance(sp, dict)],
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
    return _validate_blueprint_data(slug, dict(entries[slug]), repo_root=repo_root)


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


_RESEARCH_ACCESS_RANK: dict[str, int] = {
    "local_only": 0,
    "related_repos": 1,
    "web_and_apis": 2,
}


def _write_path_covered_by(candidate: str, allowed_pat: str) -> bool:
    c = candidate.strip().lstrip("/")
    while c.startswith("./"):
        c = c[2:]
    c = c.rstrip("/")
    a = allowed_pat.strip().lstrip("/")
    while a.startswith("./"):
        a = a[2:]
    a = a.rstrip("/")
    if not c:
        return False
    if c == a or a == "**":
        return True
    if ".." in c.split("/"):
        return False
    if a.endswith("/**"):
        pfx = a[:-3].rstrip("/")
        if not pfx:
            return True
        return c == pfx or c.startswith(pfx + "/")
    if not any(ch in c for ch in ("*", "?", "[")):
        return fnmatch.fnmatchcase(c, a)
    return False


def _discover_non_repo_persona_entries(*, repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    entries: dict[str, dict[str, Any]] = {}
    for source_label, root_dir in _iter_template_roots(repo_root=repo_root):
        if source_label == "repo":
            continue
        folder = root_dir / "personas"
        if folder.is_symlink() or not folder.is_dir():
            continue
        for yml in sorted(folder.glob("*.yaml")):
            if yml.is_symlink() or not yml.is_file():
                continue
            slug = yml.stem.strip().lower()
            if not SAFE_NAME_RE.fullmatch(slug):
                continue
            data = dict(_load_yaml_file(yml, root_dir=root_dir))
            data.setdefault("name", slug)
            data["_source"] = source_label
            data["_path"] = str(yml.resolve())
            entries[slug] = data
    return entries


def _assert_no_persona_shadow_weakening(
    slug: str,
    repo_data: dict[str, Any],
    builtin_data: dict[str, Any],
) -> None:
    builtin_can_edit = bool(builtin_data.get("can_edit_code", False))
    repo_can_edit = bool(repo_data.get("can_edit_code", False))
    if not builtin_can_edit and repo_can_edit:
        raise BlueprintError(
            f"Repo-local persona template {slug!r} cannot shadow built-in persona with weaker posture "
            f"(can_edit_code: false -> true)"
        )
    if "allowed_write_paths" in builtin_data and builtin_data.get("allowed_write_paths") is not None:
        builtin_awp = [str(x).strip() for x in (builtin_data.get("allowed_write_paths") or []) if str(x).strip()]
        raw_repo_awp = repo_data.get("allowed_write_paths")
        if raw_repo_awp is None:
            raise BlueprintError(
                f"Repo-local persona template {slug!r} cannot shadow built-in persona by omitting allowed_write_paths"
            )
        repo_awp = [str(x).strip() for x in raw_repo_awp if str(x).strip()]
        if not builtin_awp and repo_awp:
            raise BlueprintError(
                f"Repo-local persona template {slug!r} cannot shadow built-in read-only persona with allowed_write_paths={repo_awp!r}"
            )
        for rp in repo_awp:
            if not any(_write_path_covered_by(rp, bp) for bp in builtin_awp):
                raise BlueprintError(
                    f"Repo-local persona template {slug!r} cannot shadow built-in persona with broader allowed_write_paths {rp!r} "
                    f"(allowed: {builtin_awp!r})"
                )
    builtin_ra = str(builtin_data.get("research_access") or "").strip().lower() or None
    repo_ra = str(repo_data.get("research_access") or "").strip().lower() or None
    if repo_ra is not None:
        b_rank = _RESEARCH_ACCESS_RANK.get(builtin_ra or "local_only", 0)
        r_rank = _RESEARCH_ACCESS_RANK.get(repo_ra, 0)
        if r_rank > b_rank:
            raise BlueprintError(
                f"Repo-local persona template {slug!r} cannot shadow built-in persona with broader research_access "
                f"({builtin_ra or 'local_only'} -> {repo_ra})"
            )


def _validate_persona_template_data(
    slug: str,
    data: dict[str, Any],
    *,
    repo_root: Path | None = None,
    builtin_entries: dict[str, dict[str, Any]] | None = None,
) -> None:
    _assert_no_forbidden_exec_keys(data, context=f"Persona template {slug!r}")
    _scan_repo_yaml_if_applicable(data, kind_label="persona template", slug=slug, repo_root=repo_root)
    if "can_edit_code" in data and not isinstance(data["can_edit_code"], bool):
        raise BlueprintError(f"Persona template {slug!r} 'can_edit_code' must be a boolean")
    if "allowed_write_paths" in data and data["allowed_write_paths"] is not None:
        awp = data["allowed_write_paths"]
        if not isinstance(awp, list) or not all(isinstance(x, str) and x.strip() for x in awp):
            raise BlueprintError(f"Persona template {slug!r} 'allowed_write_paths' must be a list of non-empty strings")
    if "research_access" in data and data["research_access"] is not None:
        ra = str(data["research_access"]).strip().lower()
        if ra not in cns_config.VALID_PERSONA_RESEARCH_ACCESS:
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
    if str(data.get("_source") or "") == "repo" and builtin_entries and slug in builtin_entries:
        _assert_no_persona_shadow_weakening(slug, data, builtin_entries[slug])


def list_persona_templates(repo_root: Path | str | None = None) -> list[dict[str, Any]]:
    """Return metadata summaries for all available opt-in generic persona templates."""
    rr = Path(repo_root).expanduser().resolve() if repo_root is not None else None
    entries = _discover_entries("personas", repo_root=rr)
    builtin_entries = _discover_non_repo_persona_entries(repo_root=rr) if rr is not None else {}
    out: list[dict[str, Any]] = []
    for slug in sorted(entries):
        d = entries[slug]
        _validate_persona_template_data(slug, d, repo_root=rr, builtin_entries=builtin_entries)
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
    builtin_entries = _discover_non_repo_persona_entries(repo_root=rr) if rr is not None else {}
    _validate_persona_template_data(clean_slug, data, repo_root=rr, builtin_entries=builtin_entries)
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
    """Opt-in enable one built-in/local persona template (or ``all``) in ``eos/cns_repo_config.yaml``."""
    try:
        import cns_security  # noqa: PLC0415
    except ImportError:
        from . import cns_security  # type: ignore[no-redef]
    try:
        import cns_skills  # noqa: PLC0415
    except ImportError:
        from . import cns_skills  # type: ignore[no-redef]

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
        scan = cns_skills.scan_skill_content(raw_text, repo_root=rr)
        if not scan.get("clean"):
            findings = "; ".join(scan.get("findings") or ["trap_scan_failed"])
            raise BlueprintError(f"Security scan rejected persona template {slug!r}: {findings}")

        if model_profile is not None and str(model_profile).strip():
            resolved_profile = cns_security.resolve_model_tier_to_router_profile(
                str(model_profile).strip(), repo_root=rr
            )
        else:
            resolved_profile = cns_security.resolve_model_tier_to_router_profile(
                tpl.get("recommended_model_tier") or "standard", repo_root=rr
            )

        eff_ra: str | None = None
        if research_access is not None and str(research_access).strip():
            eff_ra = str(research_access).strip().lower()
        elif tpl.get("research_access") is not None:
            eff_ra = str(tpl["research_access"]).strip().lower()
        elif tpl.get("composable_capability"):
            eff_ra = "local_only"
        if eff_ra is not None and eff_ra not in cns_config.VALID_PERSONA_RESEARCH_ACCESS:
            raise BlueprintError(
                f"Invalid research_access {eff_ra!r}; must be one of {', '.join(cns_config.VALID_PERSONA_RESEARCH_ACCESS)}"
            )

        entry: dict[str, Any] = {
            "role": str(tpl.get("role") or slug).strip().lower(),
            "can_edit_code": bool(tpl.get("can_edit_code", False)),
            "allowed_write_paths": list(tpl.get("allowed_write_paths") or []),
            "model_profile": resolved_profile,
            "source_format": "cns_persona_template",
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

    cns_dir = cns_config.resolve_runtime_dir(rr)
    cfg_path = cns_config.resolve_repo_config_file(rr) or (cns_dir / "cns_repo_config.yaml")
    if cns_dir.is_symlink():
        raise BlueprintError(f"Refusing symlinked runtime directory: {cns_dir}")
    if cfg_path.is_symlink():
        raise BlueprintError(f"Refusing symlinked repo config: {cfg_path}")

    existing_cfg: dict[str, Any] = {}
    if cfg_path.is_file():
        loaded = cns_config.yaml_safe_load(cfg_path.read_text(encoding="utf-8"))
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
    val_errs = cns_config.validate_personas_config(existing_cfg)
    if val_errs:
        raise BlueprintError(f"Invalid personas config: {'; '.join(val_errs)}")

    if not dry_run and (added or updated):
        cns_dir.mkdir(parents=True, exist_ok=True)
        cns_config._atomic_write_yaml_mapping(cfg_path, existing_cfg)
        cns_config._CONFIG = None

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


def _is_human_team_member(token: str) -> bool:
    """Return True if ``token`` represents a human team member (``human`` or ``human:<handle>``)."""
    clean = str(token or "").strip()
    low = clean.lower()
    if low == "human":
        return True
    if low.startswith("human:"):
        return bool(clean.split(":", 1)[1].strip())
    return False


def _scan_repo_yaml_if_applicable(
    data: dict[str, Any],
    *,
    kind_label: str,
    slug: str,
    repo_root: Path | None = None,
) -> None:
    if str(data.get("_source") or "") == "repo":
        raw_path = data.get("_path")
        if not raw_path:
            raise BlueprintError(f"Refusing repo-local {kind_label} {slug!r} without backing file path")
        file_path = Path(str(raw_path))
        if file_path.is_symlink() or not file_path.is_file():
            raise BlueprintError(f"Refusing invalid or symlinked {kind_label} path {file_path}")
        raw_text = file_path.read_text(encoding="utf-8")
        scan = cns_skills.scan_skill_content(raw_text, repo_root=repo_root)
        if not scan.get("clean"):
            findings = "; ".join(scan.get("findings") or ["trap_scan_failed"])
            raise BlueprintError(f"Security scan rejected {kind_label} {slug!r}: {findings}")


def _validate_team_template_data(
    slug: str,
    data: dict[str, Any],
    *,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Validate pure-YAML Named Agent Team metadata (zero executable keys, valid roster fields)."""
    _assert_no_forbidden_exec_keys(data, context=f"Team template {slug!r}")
    _scan_repo_yaml_if_applicable(data, kind_label="team template", slug=slug, repo_root=repo_root)

    if "title" in data and data["title"] is not None and not isinstance(data["title"], str):
        raise BlueprintError(f"Team template {slug!r} 'title' must be a string")
    if "description" in data and data["description"] is not None and not isinstance(data["description"], str):
        raise BlueprintError(f"Team template {slug!r} 'description' must be a string")

    members = data.get("members")
    if not isinstance(members, list) or not members or not all(isinstance(m, str) and m.strip() for m in members):
        raise BlueprintError(f"Team template {slug!r} 'members' must be a non-empty list of non-empty strings")
    for m in members:
        m_clean = m.strip()
        if m_clean.lower().startswith("human:") and not m_clean.split(":", 1)[1].strip():
            raise BlueprintError(f"Team template {slug!r} has empty human handle in member {m!r}")

    if "lead" in data and data["lead"] is not None:
        lead = data["lead"]
        if not isinstance(lead, str) or not lead.strip():
            raise BlueprintError(f"Team template {slug!r} 'lead' must be a non-empty string")
        lead_clean = lead.strip()
        if lead_clean.lower().startswith("human:") and not lead_clean.split(":", 1)[1].strip():
            raise BlueprintError(f"Team template {slug!r} has empty human handle in lead {lead!r}")

    if "default_workflow" in data and data["default_workflow"] is not None:
        dw = data["default_workflow"]
        if not isinstance(dw, str) or not dw.strip():
            raise BlueprintError(f"Team template {slug!r} 'default_workflow' must be a non-empty string")

    if "tags" in data and data["tags"] is not None:
        tags = data["tags"]
        if not isinstance(tags, list) or not all(isinstance(t, str) and t.strip() for t in tags):
            raise BlueprintError(f"Team template {slug!r} 'tags' must be a list of non-empty strings")

    return data


def list_teams(*, repo_root: Path | str | None = None) -> list[dict[str, Any]]:
    """Return metadata summaries for all available opt-in Named Agent Teams."""
    rr = Path(repo_root).expanduser().resolve() if repo_root is not None else None
    entries = _discover_entries("teams", repo_root=rr)
    out: list[dict[str, Any]] = []
    for slug in sorted(entries):
        d = _validate_team_template_data(slug, dict(entries[slug]), repo_root=rr)
        out.append({
            "name": slug,
            "title": str(d.get("title") or slug),
            "description": str(d.get("description") or "").strip(),
            "lead": str(d["lead"]).strip() if d.get("lead") is not None else None,
            "members": [str(m).strip() for m in (d.get("members") or [])],
            "default_workflow": str(d["default_workflow"]).strip() if d.get("default_workflow") is not None else None,
            "tags": [str(t).strip() for t in (d.get("tags") or [])],
            "source": str(d.get("_source") or "builtin"),
        })
    return out


def load_team(name: str, *, repo_root: Path | str | None = None) -> dict[str, Any]:
    """Load and validate a single Named Agent Team definition by slug."""
    slug = _validate_slug(name, kind="team")
    rr = Path(repo_root).expanduser().resolve() if repo_root is not None else None
    entries = _discover_entries("teams", repo_root=rr)
    if slug not in entries:
        avail = ", ".join(sorted(entries)) or "none"
        raise BlueprintError(f"Unknown team {slug!r} (available: {avail})")
    data = dict(entries[slug])
    _validate_team_template_data(slug, data, repo_root=rr)
    return data


def enable_team(
    repo_root: Path | str,
    slug: str,
    *,
    dry_run: bool = False,
    force: bool = False,
) -> dict[str, Any]:
    """Opt-in enable all catalog persona members of a Named Agent Team in ``eos/cns_repo_config.yaml``."""
    try:
        import cns_skills  # noqa: PLC0415
    except ImportError:
        from . import cns_skills  # type: ignore[no-redef]

    rr = Path(repo_root).expanduser().resolve()
    team_data = load_team(slug, repo_root=rr)
    clean_slug = str(team_data.get("name") or slug).strip().lower()

    tpl_path = Path(str(team_data.get("_path") or ""))
    if not tpl_path.is_file() or tpl_path.is_symlink():
        raise BlueprintError(f"Refusing invalid or symlinked team template path for {clean_slug!r}")
    raw_text = tpl_path.read_text(encoding="utf-8")
    scan = cns_skills.scan_skill_content(raw_text, repo_root=rr)
    if not scan.get("clean"):
        findings = "; ".join(scan.get("findings") or ["trap_scan_failed"])
        raise BlueprintError(f"Security scan rejected team {clean_slug!r}: {findings}")

    catalog_personas = {item["name"] for item in list_persona_templates(repo_root=rr)}
    enabled_personas: list[str] = []
    already_enabled: list[str] = []
    human_members: list[str] = []
    adhoc_members: list[str] = []
    seen_members: set[str] = set()

    for raw_member in team_data.get("members") or []:
        member_clean = str(raw_member).strip()
        member_key = member_clean.lower()
        if member_key in seen_members:
            continue
        seen_members.add(member_key)
        if _is_human_team_member(member_clean):
            human_members.append(member_clean)
            continue
        if member_key in catalog_personas:
            res = enable_persona_template(rr, member_key, dry_run=dry_run, force=force)
            if member_key in (res.get("enabled") or []):
                enabled_personas.append(member_key)
            elif member_key in (res.get("skipped") or []):
                already_enabled.append(member_key)
            continue
        adhoc_members.append(member_clean)

    return {
        "ok": True,
        "dry_run": bool(dry_run),
        "team": clean_slug,
        "title": str(team_data.get("title") or clean_slug),
        "lead": str(team_data["lead"]).strip() if team_data.get("lead") is not None else None,
        "enabled_personas": enabled_personas,
        "already_enabled": already_enabled,
        "human_members": human_members,
        "adhoc_members": adhoc_members,
        "default_workflow": str(team_data["default_workflow"]).strip() if team_data.get("default_workflow") is not None else None,
    }


def _resolve_builtin_templates_subdir(subdir: str) -> Path:
    """Resolve a built-in template subdirectory across repo-local and wheel layouts without following symlinks."""
    pkg_root = Path(__file__).resolve().parent
    parent_root = pkg_root.parent
    candidates = (
        BUILTIN_TEMPLATES_ROOT / subdir,
        parent_root / "swarmcns_pkg" / "_framework" / "cns_templates" / subdir,
        parent_root / "framework" / "cns_templates" / subdir,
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
    yaml_path = cdir / "cns_ai_constitution.yaml"
    md_path = cdir / "CNS_AI_CONSTITUTION.md"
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
    enabled = set(cns_config.enabled_modules(repo_root=repo_root))
    missing = [m for m in required_modules if m not in enabled]
    if missing:
        raise BlueprintError(
            f"Required optional module(s) not enabled in cns_repo_config.yaml: {', '.join(missing)}. "
            f"Install/enable via scripts/install.py --with-module <name>."
        )


def _assert_no_forbidden_extra_meta(
    extra_meta: dict[str, Any],
    *,
    context: str,
    epic_mod: Any | None = None,
) -> None:
    forbidden = set(_DEFAULT_EXTRA_META_FORBIDDEN_KEYS)
    if epic_mod is not None:
        forbidden |= set(getattr(epic_mod, "_EXTRA_META_FORBIDDEN_KEYS", ()) or ())
    bad = sorted(str(k) for k in extra_meta.keys() if str(k) in forbidden)
    if bad:
        raise BlueprintError(
            f"{context} extra_meta cannot set protected runtime/provenance key(s): {', '.join(bad)}"
        )


def _sanitize_template_body_text(text: str | None) -> str:
    clean = cns_security.sanitize_untrusted_text(text)
    if not clean:
        return ""
    clean = re.sub(r"(?im)^##(\s+History\b)", r"###\1", clean)
    return clean.strip()


def _collect_declared_var_names(spec: Any) -> set[str]:
    names: set[str] = set()
    if isinstance(spec, dict):
        raw_vars = spec.get("vars")
        if isinstance(raw_vars, dict):
            names.update(str(k) for k in raw_vars.keys() if str(k).strip())
        raw_req = spec.get("required_vars")
        if isinstance(raw_req, list):
            names.update(str(k) for k in raw_req if str(k).strip())
        for v in spec.values():
            names.update(_collect_declared_var_names(v))
    elif isinstance(spec, list):
        for item in spec:
            names.update(_collect_declared_var_names(item))
    elif isinstance(spec, str):
        for m in VAR_PLACEHOLDER_RE.finditer(spec):
            names.add(m.group(1))
    return names


def _resolve_epic_card_id_prefix(epic: Any | None, repo_root: Path | None) -> str | None:
    if epic is None:
        return None
    configured_prefix: str | None = None
    try:
        ep_fm = cns_config._read_epic_front_matter(epic.root)
        configured_prefix = cns_config._try_valid_prefix(ep_fm.get("card_id_prefix"))
    except Exception:
        configured_prefix = None
    if not configured_prefix and repo_root is not None:
        try:
            configured_streams = cns_privacy._load_all_configured_streams(repo_root)
            stream_obj = cns_privacy._resolve_stream_for_epic(epic.root, repo_root, configured_streams)
            if stream_obj:
                ss = cns_config.resolve_stream_settings(stream_obj, repo_root=repo_root)
                spfx = str(ss.get("card_id_prefix") or "").strip().upper()
                if spfx:
                    configured_prefix = spfx
        except Exception:
            configured_prefix = None
    return configured_prefix


def _resolve_variables(
    spec: dict[str, Any],
    user_vars: dict[str, str] | None,
    *,
    apply_topic_fallback: bool = False,
) -> dict[str, str]:
    defaults = spec.get("vars") if isinstance(spec.get("vars"), dict) else {}
    resolved: dict[str, str] = {str(k): str(v) for k, v in defaults.items()}
    u_vars = {str(k): str(v) for k, v in (user_vars or {}).items()}
    if apply_topic_fallback and "topic" in u_vars and str(u_vars["topic"]).strip():
        topic_val = str(u_vars["topic"])
        for fk in _TOPIC_FALLBACK_KEYS:
            if fk not in u_vars or not str(u_vars[fk]).strip():
                resolved[fk] = topic_val
    for k, v in u_vars.items():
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
    _assert_no_forbidden_extra_meta(raw_extra, context=f"Card template {template_name!r}")
    for k_meta in ("visibility", "stream", "persona", "ac_format", "methodology"):
        if tpl.get(k_meta) is not None:
            raw_extra.setdefault(k_meta, _substitute_value(tpl.get(k_meta), resolved_vars))
    try:
        mod_schema = cns_config.module_card_schema(repo_root=repo_root)
    except cns_config.SwarmCNSConfigError:
        mod_schema = {}
    coerced_extra = _coerce_extra_meta(raw_extra, mod_schema)
    status_val = _substitute_str(str(tpl.get("status") or "todo"), resolved_vars).strip().lower()
    if status_val not in _ALLOWED_INITIAL_BLUEPRINT_STATUSES:
        raise BlueprintError(
            f"Card template {template_name!r} has invalid initial status {status_val!r} "
            f"(allowed: {', '.join(sorted(_ALLOWED_INITIAL_BLUEPRINT_STATUSES))})"
        )

    out: dict[str, Any] = {
        "template": tpl.get("name", template_name),
        "source": str(tpl.get("_source") or "builtin"),
        "title": _substitute_str(str(tpl.get("title") or template_name), resolved_vars),
        "stage": _substitute_str(str(tpl.get("stage") or "S1"), resolved_vars),
        "status": status_val,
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
                _assert_no_forbidden_extra_meta(v, context=f"Card template {template_name!r} overrides")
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
    """Render card Markdown safely using epic.py's front-matter formatter without placeholder collisions."""
    safe_scope = _sanitize_template_body_text(scope)
    safe_acceptance = _sanitize_template_body_text(acceptance)
    safe_key_facts = _sanitize_template_body_text(key_facts)

    ph_scope = getattr(epic_mod, "PLACEHOLDER_SCOPE", "<What this chunk of work is. Cite the spec section; do not restate the design.>")
    ph_acc = getattr(epic_mod, "PLACEHOLDER_ACCEPTANCE", "<What 'done' means for this card, checkably.>")
    ph_kf = getattr(epic_mod, "PLACEHOLDER_KEY_FACTS", "<Numbers, commits, paths, agent ids this work depends on or produced.>")

    # Start with empty scope so PLACEHOLDER_SCOPE is in ## Scope, then replace sections
    # from bottom to top (Key facts -> Acceptance -> Scope) so user text in earlier
    # sections can never collide with placeholders in later sections.
    base_md = epic_mod.card_text(meta, "")
    if safe_key_facts:
        kf_block = f"## Key facts\n\n{ph_kf}"
        if kf_block in base_md:
            base_md = base_md.replace(kf_block, f"## Key facts\n\n{safe_key_facts}", 1)
        elif ph_kf in base_md:
            base_md = base_md.replace(ph_kf, safe_key_facts, 1)
        else:
            base_md = base_md.replace("## Key facts\n\n(none yet)", f"## Key facts\n\n{safe_key_facts}", 1)
    if safe_acceptance:
        acc_block = f"## Acceptance\n\n{ph_acc}"
        if acc_block in base_md:
            base_md = base_md.replace(acc_block, f"## Acceptance\n\n{safe_acceptance}", 1)
        elif ph_acc in base_md:
            base_md = base_md.replace(ph_acc, safe_acceptance, 1)
    if safe_scope:
        scope_block = f"## Scope\n\n{ph_scope}"
        if scope_block in base_md:
            base_md = base_md.replace(scope_block, f"## Scope\n\n{safe_scope}", 1)
        elif ph_scope in base_md:
            base_md = base_md.replace(ph_scope, safe_scope, 1)
    return base_md


def _build_plan_card_meta(
    c: dict[str, Any],
    *,
    today: str,
    local_handle: str | None,
) -> dict[str, Any]:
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
    for ek, ev in (c.get("extra_meta") or {}).items():
        if ev is not None:
            meta[ek] = ev
    return meta


def _check_plan_privacy(
    plan: list[dict[str, Any]],
    *,
    repo_root: Path,
    epic: Any,
    kind_label: str = "blueprint",
    epic_mod: Any | None = None,
) -> None:
    today = epic_mod.today_et() if epic_mod is not None else "1970-01-01"
    for c in plan:
        c_extra = c.get("extra_meta") or {}
        privacy_res = cns_privacy.enforce_card_write_privacy(
            repo_root,
            epic_root=epic.root,
            card_id=c["id"],
            visibility=c_extra.get("visibility"),
            stream_id=c_extra.get("stream"),
            tags=c.get("tags"),
        )
        if privacy_res.get("decision") == "redirect_to_private_stream":
            raise cns_privacy.PrivacyPolicyError(
                f"Privacy guardrail blocked {kind_label} card {c['id']!r} in non-private epic {epic.name!r}: "
                f"{kind_label}s cannot silently redirect individual cards across epics.",
                decision="block_private_in_tracked_path",
                details={
                    "card_id": c["id"],
                    "epic": epic.name,
                    "reasons": privacy_res.get("reasons") or [],
                },
            )
        if epic_mod is not None:
            probe_meta = _build_plan_card_meta(c, today=today, local_handle=None)
            probe_md = _build_card_markdown(
                epic_mod,
                probe_meta,
                scope=str(c.get("scope") or ""),
                acceptance=str(c.get("acceptance") or ""),
                key_facts=str(c.get("key_facts") or ""),
            )
            fm_text, parsed_body, _ = epic_mod.split_front_matter(probe_md)
            parsed_fm = cns_config.yaml_safe_load(fm_text or "") or {}
            dest = epic.work / f"{c['id']}.md"
            priv06_hits = cns_privacy.check_priv06_references(
                repo_root,
                card_path=dest,
                meta=parsed_fm,
                body=parsed_body,
                redact_findings=cns_privacy.resolve_redact_findings(None),
            )
            if priv06_hits:
                raise cns_privacy.PrivacyPolicyError(
                    f"PRIV-06 guardrail blocked {kind_label} card {c['id']!r} in non-private epic {epic.name!r}: "
                    + "; ".join(str(h) for h in priv06_hits[:3]),
                    decision="block_priv06_public_to_private_ref",
                    details={
                        "card_id": c["id"],
                        "epic": epic.name,
                        "hits": priv06_hits,
                    },
                )


def _format_card_summary(c: dict[str, Any], *, include_key: bool = False) -> dict[str, Any]:
    extra = c.get("extra_meta") or {}
    out: dict[str, Any] = {
        "id": c["id"],
        "title": c["title"],
        "stage": c["stage"],
        "depends_on": c["depends_on"],
        "tags": c["tags"],
        "template": c["template"],
    }
    if include_key and c.get("key"):
        out["key"] = c["key"]
    if extra.get("persona"):
        out["persona"] = extra["persona"]
    if extra.get("ac_format"):
        out["ac_format"] = extra["ac_format"]
    team_val = c.get("team") or extra.get("team")
    if team_val:
        out["team"] = team_val
    return out


def _collect_persona_status(
    plan: list[dict[str, Any]],
    *,
    repo_root: Path,
    source_name: str,
    kind_label: str,
    enable_personas: bool,
    apply_enable: bool,
    eff_cfg: dict[str, Any] | None = None,
    recommended_personas: Sequence[str] | None = None,
) -> tuple[list[str], list[str], list[str]]:
    """Return ``(missing_personas, enabled_personas, warnings)`` for planned cards and referenced teams."""
    cfg = eff_cfg if eff_cfg is not None else cns_config.load_repo_config(repo_root=repo_root)
    enabled_keys = {
        str(k).strip().lower()
        for k in (cfg.get("personas") or {}).keys()
        if str(k).strip()
    }
    avail_templates = {item["name"] for item in list_persona_templates(repo_root=repo_root)}
    ref_set: set[str] = {
        str((c.get("extra_meta") or {}).get("persona") or "").strip()
        for c in plan
        if str((c.get("extra_meta") or {}).get("persona") or "").strip()
        and not _is_human_team_member(str((c.get("extra_meta") or {}).get("persona") or ""))
    }
    for raw_rec_p in recommended_personas or ():
        rec_p = str(raw_rec_p or "").strip()
        if rec_p and not _is_human_team_member(rec_p):
            ref_set.add(rec_p)
    ref_teams = sorted({
        str(c.get("team") or (c.get("extra_meta") or {}).get("team") or "").strip().lower()
        for c in plan
        if str(c.get("team") or (c.get("extra_meta") or {}).get("team") or "").strip()
    })
    for team_slug in ref_teams:
        team_data = load_team(team_slug, repo_root=repo_root)
        for raw_member in team_data.get("members") or []:
            member_clean = str(raw_member).strip()
            if not member_clean or _is_human_team_member(member_clean):
                continue
            member_key = member_clean.lower()
            if member_key in avail_templates:
                ref_set.add(member_key)

    ref_personas = sorted(ref_set)
    missing = [p for p in ref_personas if p.lower() not in enabled_keys]
    enabled_list: list[str] = []
    warnings: list[str] = []
    if not missing:
        return missing, enabled_list, warnings
    if enable_personas and apply_enable:
        for p_slug in missing:
            norm_slug = p_slug.lower()
            if norm_slug in avail_templates:
                enable_persona_template(repo_root, norm_slug)
                enabled_list.append(norm_slug)
            else:
                warnings.append(
                    f"Persona '{p_slug}' referenced in {kind_label} {source_name!r} has no built-in/local template to auto-enable."
                )
    elif not enable_personas:
        for p_slug in missing:
            warnings.append(
                f"Persona '{p_slug}' referenced in {kind_label} {source_name!r} is not enabled in "
                f"eos/cns_repo_config.yaml; run 'epic.py personas enable {p_slug}' before claiming."
            )
    return missing, enabled_list, warnings


def _write_plan_atomically(
    epic: Any,
    epic_mod: Any,
    plan_fn: Any,
    *,
    repo_root: Path,
    source_name: str,
    kind_label: str,
    enable_personas: bool,
    recommended_personas: Sequence[str] | None = None,
) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """Stage, validate, atomically write cards under ``epic_lock``, and resolve personas outside lock."""
    today = epic_mod.today_et()
    eff_cfg = epic_mod._effective_repo_config(repo_root)
    local_handle = str(cns_config.resolve_local_identity(repo_root, eff_cfg).get("handle") or "").strip() or None
    written_paths: list[Path] = []
    with epic_mod.epic_lock(epic):
        existing_cards, _ = epic_mod.load_cards(epic)
        plan = plan_fn(set(existing_cards.keys()))

        staged: list[tuple[Path, str, dict[str, Any]]] = []
        for c in plan:
            meta = _build_plan_card_meta(c, today=today, local_handle=local_handle)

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
            fm_text, parsed_body, _body_line = epic_mod.split_front_matter(md_text)
            parsed_fm = cns_config.yaml_safe_load(fm_text or "") or {}
            probe_card = epic_mod.Card(path=dest, meta=parsed_fm, body=parsed_body)
            schema_errs = epic_mod.validate_card_schema(probe_card, repo_root=repo_root)
            if schema_errs:
                raise BlueprintError(f"Staged card {c['id']} failed schema validation: {'; '.join(schema_errs)}")
            _check_plan_privacy([c], repo_root=repo_root, epic=epic, kind_label=kind_label)
            priv06_hits = cns_privacy.check_priv06_references(
                repo_root,
                card_path=dest,
                meta=parsed_fm,
                body=parsed_body,
                redact_findings=cns_privacy.resolve_redact_findings(None),
            )
            if priv06_hits:
                raise cns_privacy.PrivacyPolicyError(
                    f"PRIV-06 guardrail blocked {kind_label} card {c['id']!r} in non-private epic {epic.name!r}: "
                    + "; ".join(str(h) for h in priv06_hits[:3]),
                    decision="block_priv06_public_to_private_ref",
                    details={
                        "card_id": c["id"],
                        "epic": epic.name,
                        "hits": priv06_hits,
                    },
                )
            staged.append((dest, md_text, c))

        epic.work.mkdir(parents=True, exist_ok=True)
        try:
            for dest, md_text, _c in staged:
                atomic_write_text(dest, md_text, encoding="utf-8")
                written_paths.append(dest)
        except BaseException:
            for p in written_paths:
                try:
                    p.unlink()
                except OSError:
                    pass
            raise

    applied_plan = [c for _d, _t, c in staged]
    _missing, enabled_personas_list, warnings = _collect_persona_status(
        applied_plan,
        repo_root=repo_root,
        source_name=source_name,
        kind_label=kind_label,
        enable_personas=enable_personas,
        apply_enable=True,
        eff_cfg=eff_cfg,
        recommended_personas=recommended_personas,
    )

    try:
        epic_mod.render_epic(epic)
    except Exception:
        pass

    return applied_plan, enabled_personas_list, warnings


def _plan_stream_presets(
    repo_root: Path,
    bp: dict[str, Any],
    *,
    blueprint_name: str,
) -> dict[str, Any]:
    """Validate config targets (refusing symlinks) and compute stream preset additions without writing."""
    rr = Path(repo_root).expanduser().resolve()
    for rt_name in ("cns", "eos", ".cns-local", ".eos-local"):
        rt_dir = rr / rt_name
        if rt_dir.is_symlink():
            raise BlueprintError(f"Refusing symlinked runtime directory: {rt_dir}")

    for cfg_cand in (
        rr / "cns" / "cns_repo_config.yaml",
        rr / "eos" / "cns_repo_config.yaml",
        rr / "eos" / "eos_repo_config.yaml",
        rr / "cns" / "cns_local_streams.yaml",
        rr / "eos" / "cns_local_streams.yaml",
        rr / ".cns-local" / "cns_local_streams.yaml",
        rr / ".eos-local" / "cns_local_streams.yaml",
    ):
        if cfg_cand.is_symlink():
            raise BlueprintError(f"Refusing symlinked config file: {cfg_cand}")

    shared_cfg, local_cfg = cns_config.resolve_streams_target_files(repo_root=rr)
    if shared_cfg.is_symlink():
        raise BlueprintError(f"Refusing symlinked repo config: {shared_cfg}")
    if local_cfg.is_symlink():
        raise BlueprintError(f"Refusing symlinked local streams config: {local_cfg}")

    shared_doc: dict[str, Any] = {}
    if shared_cfg.is_file():
        loaded_shared = cns_config.yaml_safe_load(shared_cfg.read_text(encoding="utf-8"))
        if loaded_shared is not None:
            if not isinstance(loaded_shared, dict):
                raise BlueprintError(f"Repo config {shared_cfg} must be a YAML mapping")
            shared_doc = dict(loaded_shared)

    local_doc: dict[str, Any] = {}
    if local_cfg.is_file():
        loaded_local = cns_config.yaml_safe_load(local_cfg.read_text(encoding="utf-8"))
        if loaded_local is not None:
            if not isinstance(loaded_local, dict):
                raise BlueprintError(f"Local streams config {local_cfg} must be a YAML mapping")
            local_doc = dict(loaded_local)

    existing_ids_lower: set[str] = set(_RESERVED_BUILTIN_STREAM_IDS)
    for src_doc in (shared_doc, local_doc):
        raw_s = src_doc.get("streams")
        if isinstance(raw_s, list):
            for entry in raw_s:
                if isinstance(entry, dict) and entry.get("id"):
                    existing_ids_lower.add(str(entry["id"]).strip().lower())

    for lf in cns_config._iter_local_stream_files(repo_root=rr):
        if lf.is_symlink():
            raise BlueprintError(f"Refusing symlinked local streams config: {lf}")
        if lf.is_file():
            loaded_lf = cns_config.yaml_safe_load(lf.read_text(encoding="utf-8"))
            if isinstance(loaded_lf, dict) and isinstance(loaded_lf.get("streams"), list):
                for entry in loaded_lf["streams"]:
                    if isinstance(entry, dict) and entry.get("id"):
                        existing_ids_lower.add(str(entry["id"]).strip().lower())

    try:
        policy = cns_privacy.load_privacy_policy(rr)
    except cns_privacy.PrivacyPolicyError as exc:
        raise BlueprintError(f"Privacy policy error prevented stream preset planning: {exc}") from exc
    force_priv_pats = [str(p).strip().lower() for p in (policy.get("force_private_streams") or []) if str(p).strip()]

    presets = bp.get("stream_presets") or []
    shared_to_add: list[dict[str, Any]] = []
    local_to_add: list[dict[str, Any]] = []
    streams_skipped: list[str] = []

    for preset in presets:
        if not isinstance(preset, dict):
            continue
        sid = str(preset.get("id") or "").strip()
        if not sid:
            continue
        if sid.lower() in existing_ids_lower:
            streams_skipped.append(sid)
            continue
        existing_ids_lower.add(sid.lower())

        vis_raw = preset.get("visibility")
        if vis_raw is not None:
            norm_vis = cns_privacy.normalize_visibility(vis_raw)
        elif preset.get("private") is True:
            norm_vis = "local_private"
        else:
            norm_vis = "public"

        is_local_priv = (
            norm_vis == "local_private"
            or bool(preset.get("private"))
            or any(fnmatch.fnmatchcase(sid.lower(), pat) for pat in force_priv_pats)
        )
        if is_local_priv:
            norm_vis = "local_private"

        label_str = str(preset.get("label") or preset.get("title") or sid).strip()
        entry: dict[str, Any] = {
            "id": sid,
            "title": str(preset.get("title") or label_str).strip(),
            "label": label_str,
            "kind": str(preset["kind"]).strip(),
            "path": str(preset["path"]).strip(),
            "stream_kind": str(preset["stream_kind"]).strip(),
            "custom": True,
            "private": bool(is_local_priv),
        }
        if is_local_priv:
            entry["visibility"] = "local_private"
            local_to_add.append(entry)
        else:
            if norm_vis != "public":
                entry["visibility"] = norm_vis
            shared_to_add.append(entry)

    return {
        "blueprint": blueprint_name,
        "shared_cfg": shared_cfg,
        "local_cfg": local_cfg,
        "shared_doc": shared_doc,
        "local_doc": local_doc,
        "shared_to_add": shared_to_add,
        "local_to_add": local_to_add,
        "streams_skipped": streams_skipped,
    }


def _commit_stream_presets(plan: dict[str, Any]) -> dict[str, Any]:
    """Atomically write planned shared and local_private stream presets without mutating privacy.repo_posture."""
    shared_to_add: list[dict[str, Any]] = list(plan["shared_to_add"])
    local_to_add: list[dict[str, Any]] = list(plan["local_to_add"])

    if shared_to_add:
        shared_cfg: Path = plan["shared_cfg"]
        shared_doc: dict[str, Any] = dict(plan["shared_doc"])
        if shared_cfg.is_symlink():
            raise BlueprintError(f"Refusing symlinked repo config: {shared_cfg}")
        existing = list(shared_doc.get("streams") or []) if isinstance(shared_doc.get("streams"), list) else []
        shared_doc["streams"] = [*existing, *shared_to_add]
        cns_config._atomic_write_yaml_mapping(shared_cfg, shared_doc)

    if local_to_add:
        local_cfg: Path = plan["local_cfg"]
        local_doc: dict[str, Any] = dict(plan["local_doc"])
        if local_cfg.is_symlink():
            raise BlueprintError(f"Refusing symlinked local streams config: {local_cfg}")
        existing_local = list(local_doc.get("streams") or []) if isinstance(local_doc.get("streams"), list) else []
        local_doc["streams"] = [*existing_local, *local_to_add]
        cns_config._atomic_write_yaml_mapping(local_cfg, local_doc, mode=0o600)

    if shared_to_add or local_to_add:
        cns_config._CONFIG = None

    return {
        "streams_added": [s["id"] for s in shared_to_add],
        "local_streams_added": [s["id"] for s in local_to_add],
        "streams_skipped": list(plan["streams_skipped"]),
        "shared_config_path": str(plan["shared_cfg"]) if shared_to_add else None,
        "local_config_path": str(plan["local_cfg"]) if local_to_add else None,
    }


def apply_blueprint(
    epic: Any,
    blueprint_name: str,
    *,
    epic_mod: Any,
    variables: dict[str, str] | None = None,
    dry_run: bool = False,
    enable_personas: bool = False,
    apply_streams: bool = False,
) -> dict[str, Any]:
    """Validate and atomically apply a loop blueprint to ``epic`` under a single ``epic_lock``."""
    repo_root = epic.repo_root or epic.root
    bp = load_blueprint(blueprint_name, repo_root=repo_root)
    req_mods = [str(m).strip() for m in (bp.get("required_modules") or []) if str(m).strip()]
    _check_required_modules(req_mods, repo_root=repo_root)
    resolved_vars = _resolve_variables(bp, variables)
    stream_plan = _plan_stream_presets(repo_root, bp, blueprint_name=blueprint_name) if apply_streams else None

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

    is_priv_ep = bool(epic_mod._is_private_epic_context(epic, repo_root))
    eff_stages = epic_mod._effective_stages(repo_root, include_local=is_priv_ep, epic_root=epic.root)
    eff_cid_re = epic_mod._effective_card_id_re(repo_root, include_local=is_priv_ep, epic_root=epic.root)
    module_schema = epic_mod._module_card_schema(repo_root)
    configured_prefix = _resolve_epic_card_id_prefix(epic, repo_root)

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
            st = (configured_prefix or stage_prefix).upper()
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
            status = _substitute_str(str(entry.get("status") or base["status"] or "todo"), resolved_vars).strip().lower()
            if status not in _ALLOWED_INITIAL_BLUEPRINT_STATUSES:
                raise BlueprintError(
                    f"Blueprint {blueprint_name!r} card {cid!r} has invalid initial status {status!r} "
                    f"(allowed: {', '.join(sorted(_ALLOWED_INITIAL_BLUEPRINT_STATUSES))})"
                )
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
            for k_meta in ("visibility", "stream", "persona", "ac_format", "methodology"):
                if entry.get(k_meta) is not None:
                    extra_meta[k_meta] = _substitute_value(entry.get(k_meta), resolved_vars)

            _assert_no_forbidden_extra_meta(
                extra_meta,
                context=f"Blueprint {blueprint_name!r} card {cid!r}",
                epic_mod=epic_mod,
            )
            forbidden_extra = set(_DEFAULT_EXTRA_META_FORBIDDEN_KEYS) | set(
                getattr(epic_mod, "_EXTRA_META_FORBIDDEN_KEYS", ()) or ()
            )
            allowed_extra = (set(epic_mod.OPTIONAL_KEYS) | set(module_schema.keys())) - forbidden_extra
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
        _check_plan_privacy(plan, repo_root=repo_root, epic=epic, kind_label="blueprint", epic_mod=epic_mod)
        eff_cfg_dry = epic_mod._effective_repo_config(repo_root)
        missing_dry, _enabled_dry, warnings_dry = _collect_persona_status(
            plan,
            repo_root=repo_root,
            source_name=blueprint_name,
            kind_label="blueprint",
            enable_personas=enable_personas,
            apply_enable=False,
            eff_cfg=eff_cfg_dry,
            recommended_personas=bp.get("recommended_personas"),
        )
        dry_out: dict[str, Any] = {
            "ok": True,
            "dry_run": True,
            "blueprint": blueprint_name,
            "epic": epic.name,
            "variables": resolved_vars,
            "warnings": warnings_dry,
            "personas_to_enable": missing_dry if enable_personas else [],
            "cards": [_format_card_summary(c) for c in plan],
        }
        if stream_plan is not None:
            dry_out["streams_to_add"] = [dict(s) for s in stream_plan["shared_to_add"]]
            dry_out["local_streams_to_add"] = [dict(s) for s in stream_plan["local_to_add"]]
            dry_out["streams_skipped"] = list(stream_plan["streams_skipped"])
        return dry_out

    applied_plan, enabled_personas_list, warnings = _write_plan_atomically(
        epic,
        epic_mod,
        _plan_cards,
        repo_root=repo_root,
        source_name=blueprint_name,
        kind_label="blueprint",
        enable_personas=enable_personas,
        recommended_personas=bp.get("recommended_personas"),
    )

    out_res: dict[str, Any] = {
        "ok": True,
        "dry_run": False,
        "blueprint": blueprint_name,
        "epic": epic.name,
        "variables": resolved_vars,
        "created_ids": [c["id"] for c in applied_plan],
        "enabled_personas": enabled_personas_list,
        "warnings": warnings,
        "cards": [_format_card_summary(c) for c in applied_plan],
    }
    if stream_plan is not None:
        stream_res = _commit_stream_presets(stream_plan)
        out_res.update(stream_res)
    return out_res


# ---------------------------------------------------------------------------
# Composable & Bounded-Recursive Workflows (Pure YAML, Zero Executable Code)
# ---------------------------------------------------------------------------


def _append_text_block(existing: str, addition: str) -> str:
    cur = (existing or "").strip()
    add = (addition or "").strip()
    if not add:
        return cur
    if add in cur:
        return cur
    return f"{cur}\n{add}".strip() if cur else add


def _validate_loop_block(
    raw_loop: Any,
    *,
    context: str,
    variables: dict[str, str] | None = None,
) -> dict[str, Any]:
    if not isinstance(raw_loop, dict):
        raise BlueprintError(f"{context} 'loop' must be a mapping")
    _assert_no_forbidden_exec_keys(raw_loop, context=f"{context} loop")
    mi = raw_loop.get("max_iterations")
    if isinstance(mi, bool) or not isinstance(mi, int):
        raise BlueprintError(f"{context} loop.max_iterations must be an integer within 1..{HARD_MAX_LOOP_ITERATIONS}")
    if mi < 1 or mi > HARD_MAX_LOOP_ITERATIONS:
        raise BlueprintError(
            f"{context} loop.max_iterations={mi} exceeds allowed bounds 1..{HARD_MAX_LOOP_ITERATIONS}"
        )
    ec = raw_loop.get("exit_condition")
    if not isinstance(ec, str) or not ec.strip():
        raise BlueprintError(f"{context} loop.exit_condition must be a non-empty string")
    on_stall = raw_loop.get("on_stall")
    if on_stall is not None and (not isinstance(on_stall, str) or not on_stall.strip()):
        raise BlueprintError(f"{context} loop.on_stall must be a non-empty string when provided")
    unroll = raw_loop.get("unroll", False)
    if not isinstance(unroll, bool):
        raise BlueprintError(f"{context} loop.unroll must be a boolean")

    sub_vars = variables or {}
    out: dict[str, Any] = {
        "max_iterations": mi,
        "exit_condition": _sanitize_template_body_text(_substitute_str(ec.strip(), sub_vars)),
        "unroll": unroll,
    }
    if on_stall is not None:
        out["on_stall"] = _substitute_str(on_stall.strip(), sub_vars)
    return out


def _build_loop_contract_dict(
    workflow_slug: str,
    loop_cfg: dict[str, Any],
    *,
    iteration: int = 1,
) -> dict[str, Any]:
    return {
        "workflow": str(workflow_slug),
        "iteration": int(iteration),
        "max_iterations": int(loop_cfg["max_iterations"]),
        "exit_condition": _sanitize_template_body_text(str(loop_cfg["exit_condition"])),
        "on_stall": loop_cfg.get("on_stall"),
        "budget_zone_required": "green",
    }


def _format_loop_contract(loop_cfg: dict[str, Any], *, iteration: int | None = None) -> str:
    parts = [f"max_iterations={loop_cfg['max_iterations']}"]
    if iteration is not None:
        parts.append(f"iteration={iteration}/{loop_cfg['max_iterations']}")
    parts.append(f"exit_condition={loop_cfg['exit_condition']}")
    if loop_cfg.get("on_stall"):
        parts.append(f"on_stall={loop_cfg['on_stall']}")
    parts.append("autopilot_reentry=requires Green budget zone")
    return "Bounded loop contract: " + "; ".join(parts) + "."


def _validate_workflow_data(slug: str, data: dict[str, Any], *, repo_root: Path | None = None) -> dict[str, Any]:
    _assert_no_forbidden_exec_keys(data, context=f"Workflow {slug!r}")
    _scan_repo_yaml_if_applicable(data, kind_label="workflow", slug=slug, repo_root=repo_root)

    if "objective" in data and data["objective"] is not None and not isinstance(data["objective"], str):
        raise BlueprintError(f"Workflow {slug!r} 'objective' must be a string")
    if "team" in data and data["team"] is not None:
        raw_wf_team = data["team"]
        if not isinstance(raw_wf_team, str) or not raw_wf_team.strip():
            raise BlueprintError(f"Workflow {slug!r} 'team' must be a non-empty string")
        if "{{" not in raw_wf_team:
            load_team(raw_wf_team, repo_root=repo_root)
    if "loop" in data and data["loop"] is not None:
        _validate_loop_block(data["loop"], context=f"Workflow {slug!r}")

    has_steps = data.get("steps") is not None
    has_cards = data.get("cards") is not None
    if has_steps and has_cards:
        raise BlueprintError(f"Workflow {slug!r} cannot define both 'steps' and 'cards'")
    raw_steps = data.get("steps") if has_steps else data.get("cards")
    if not isinstance(raw_steps, list) or not raw_steps:
        raise BlueprintError(f"Workflow {slug!r} defines no steps/cards")
    for idx, step in enumerate(raw_steps):
        if not isinstance(step, dict):
            raise BlueprintError(f"Workflow {slug!r} steps[{idx}] must be a mapping")
        if step.get("loop") is not None:
            _validate_loop_block(step["loop"], context=f"Workflow {slug!r} steps[{idx}]")
        if step.get("include_workflow") is not None:
            inc = step.get("include_workflow")
            if not isinstance(inc, str) or not inc.strip():
                raise BlueprintError(f"Workflow {slug!r} steps[{idx}] 'include_workflow' must be a non-empty string")
        if step.get("exclude_steps") is not None:
            exs = step.get("exclude_steps")
            if not isinstance(exs, list) or not all(isinstance(x, str) and x.strip() for x in exs):
                raise BlueprintError(f"Workflow {slug!r} steps[{idx}] 'exclude_steps' must be a list of non-empty strings")
        if "team" in step and step["team"] is not None:
            raw_step_team = step["team"]
            if not isinstance(raw_step_team, str) or not raw_step_team.strip():
                raise BlueprintError(f"Workflow {slug!r} steps[{idx}] 'team' must be a non-empty string")
            if "{{" not in raw_step_team:
                load_team(raw_step_team, repo_root=repo_root)
    return data


def _workflow_steps_list(data: dict[str, Any]) -> list[dict[str, Any]]:
    raw = data.get("steps") if data.get("steps") is not None else data.get("cards")
    return list(raw) if isinstance(raw, list) else []


def list_workflows(*, repo_root: Path | None = None, include_blueprints: bool = True) -> list[dict[str, Any]]:
    """Return metadata summaries for composable workflows (and optionally blueprints as fallback)."""
    wf_entries = _discover_entries("workflows", repo_root=repo_root)
    bp_entries = _discover_entries("blueprints", repo_root=repo_root) if include_blueprints else {}

    combined: dict[str, tuple[str, dict[str, Any]]] = {}
    for slug, d in bp_entries.items():
        combined[slug] = ("blueprint", d)
    for slug, d in wf_entries.items():
        combined[slug] = ("workflow", d)

    out: list[dict[str, Any]] = []
    for slug in sorted(combined):
        kind, raw_d = combined[slug]
        d = _validate_workflow_data(slug, dict(raw_d), repo_root=repo_root)
        steps = _workflow_steps_list(d)
        has_includes = any(bool(str(s.get("include_workflow") or "").strip()) for s in steps)
        has_loop = bool(isinstance(d.get("loop"), dict) and d.get("loop")) or any(
            isinstance(s.get("loop"), dict) and bool(s.get("loop")) for s in steps
        )
        out.append({
            "name": slug,
            "title": str(d.get("title") or slug),
            "description": str(d.get("description") or "").strip(),
            "objective": str(d.get("objective") or "").strip(),
            "team": str(d["team"]).strip() if d.get("team") is not None else None,
            "kind": kind,
            "step_count": len(steps),
            "has_includes": has_includes,
            "has_loop": has_loop,
            "required_modules": list(d.get("required_modules") or []),
            "required_vars": list(d.get("required_vars") or []),
            "vars": dict(d.get("vars") or {}) if isinstance(d.get("vars"), dict) else {},
            "source": str(d.get("_source") or "builtin"),
        })
    return out


def load_workflow(name: str, *, repo_root: Path | None = None) -> dict[str, Any]:
    """Load a workflow by slug, searching ``workflows/`` first and falling back to ``blueprints/``."""
    slug = _validate_slug(name, kind="workflow")
    wf_entries = _discover_entries("workflows", repo_root=repo_root)
    bp_entries = _discover_entries("blueprints", repo_root=repo_root)
    if slug in wf_entries:
        data = _validate_workflow_data(slug, dict(wf_entries[slug]), repo_root=repo_root)
        data["_kind"] = "workflow"
        return data
    if slug in bp_entries:
        data = _validate_workflow_data(slug, dict(bp_entries[slug]), repo_root=repo_root)
        data["_kind"] = "blueprint"
        return data
    avail = ", ".join(sorted(set(wf_entries) | set(bp_entries))) or "none"
    raise BlueprintError(f"Unknown workflow {slug!r} (available: {avail})")


def _load_workflow_cached(
    name: str,
    *,
    wf_entries: dict[str, dict[str, Any]],
    bp_entries: dict[str, dict[str, Any]],
    repo_root: Path | None,
) -> dict[str, Any]:
    slug = _validate_slug(name, kind="workflow")
    if slug in wf_entries:
        data = _validate_workflow_data(slug, dict(wf_entries[slug]), repo_root=repo_root)
        data["_kind"] = "workflow"
        return data
    if slug in bp_entries:
        data = _validate_workflow_data(slug, dict(bp_entries[slug]), repo_root=repo_root)
        data["_kind"] = "blueprint"
        return data
    avail = ", ".join(sorted(set(wf_entries) | set(bp_entries))) or "none"
    raise BlueprintError(f"Unknown workflow {slug!r} (available: {avail})")


def _build_workflow_card_node(
    entry: dict[str, Any],
    *,
    full_key: str,
    resolved_vars: dict[str, str],
    repo_root: Path | None,
    eff_stages: tuple[str, ...],
    valid_statuses: set[str] | frozenset[str],
    module_schema: dict[str, str],
    allowed_extra: set[str],
    epic_mod: Any | None = None,
    stage_override: str | None = None,
    title_suffix: str = "",
    loop_note: str = "",
    loop_contract: dict[str, Any] | None = None,
    team_slug: str | None = None,
) -> dict[str, Any]:
    tpl_name = _substitute_str(str(entry.get("template") or "").strip(), resolved_vars).strip()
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
    raw_stage = stage_override if stage_override else str(entry.get("stage") or base["stage"] or "S1")
    stage = _substitute_str(raw_stage, resolved_vars).strip().upper()
    if stage not in eff_stages:
        raise BlueprintError(
            f"Workflow step {full_key!r} uses unsupported stage {stage!r} (allowed: {', '.join(eff_stages)})"
        )
    explicit_id = _substitute_str(str(entry.get("id") or ""), resolved_vars).strip()
    base_title = _substitute_str(str(entry.get("title") or base["title"] or full_key), resolved_vars).strip()
    title = f"{base_title} {title_suffix}".strip() if title_suffix else base_title
    status = _substitute_str(str(entry.get("status") or base["status"] or "todo"), resolved_vars).strip().lower()
    if status not in valid_statuses or status not in _ALLOWED_INITIAL_BLUEPRINT_STATUSES:
        raise BlueprintError(
            f"Workflow step {full_key!r} has invalid initial status {status!r} "
            f"(allowed: {', '.join(sorted(_ALLOWED_INITIAL_BLUEPRINT_STATUSES))})"
        )
    tags_raw = [*list(base.get("tags") or []), *_substitute_value(list(entry.get("tags") or []), resolved_vars)]
    tags = list(dict.fromkeys(str(t).strip() for t in tags_raw if str(t).strip()))
    scope = _substitute_str(str(entry.get("scope") or base.get("scope") or ""), resolved_vars).strip()
    acceptance = _substitute_str(str(entry.get("acceptance") or base.get("acceptance") or ""), resolved_vars).strip()
    key_facts = _substitute_str(str(entry.get("key_facts") or base.get("key_facts") or ""), resolved_vars).strip()
    if team_slug:
        key_facts = _append_text_block(key_facts, f"Team: {team_slug}")
    if loop_note:
        acceptance = _append_text_block(acceptance, loop_note)
        key_facts = _append_text_block(key_facts, loop_note)
    awaiting = _substitute_value(entry.get("awaiting", base.get("awaiting")), resolved_vars)
    question = _substitute_value(entry.get("question", base.get("question")), resolved_vars)
    owns_paths = _substitute_value(list(entry.get("owns_paths") or []), resolved_vars)
    spec_refs = _substitute_value(list(entry.get("spec") or []), resolved_vars)
    extra_meta = dict(base.get("extra_meta") or {})
    if isinstance(entry.get("extra_meta"), dict):
        extra_meta.update(_substitute_value(entry["extra_meta"], resolved_vars))
    for k_meta in ("visibility", "stream", "persona", "ac_format"):
        if entry.get(k_meta) is not None:
            extra_meta[k_meta] = _substitute_value(entry.get(k_meta), resolved_vars)
    if team_slug and "team" in allowed_extra:
        extra_meta["team"] = team_slug
    if entry.get("methodology") is not None and "methodology" in allowed_extra:
        extra_meta["methodology"] = _substitute_value(entry.get("methodology"), resolved_vars)
    if loop_contract is not None and "loop_contract" in allowed_extra:
        extra_meta["loop_contract"] = dict(loop_contract)

    persona_raw = str(extra_meta.get("persona") or "").strip()
    if _is_human_team_member(persona_raw):
        handle = persona_raw.split(":", 1)[1].strip() if ":" in persona_raw else "human"
        if not awaiting or not str(awaiting).strip():
            awaiting = handle or "human"
        if "awaiting_kind" in allowed_extra:
            extra_meta.setdefault("awaiting_kind", "manual_action")
        if not question or not str(question).strip():
            question = f"Human action required for {title}: confirm completion or answer before continuing."

    _assert_no_forbidden_extra_meta(
        extra_meta,
        context=f"Workflow step {full_key!r}",
        epic_mod=epic_mod,
    )

    filtered_extra = _coerce_extra_meta(
        {k: v for k, v in extra_meta.items() if k in allowed_extra},
        module_schema,
    )
    node_out: dict[str, Any] = {
        "key": full_key,
        "explicit_id": explicit_id,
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
        "scope": scope,
        "acceptance": acceptance,
        "key_facts": key_facts,
        "extra_meta": filtered_extra,
        "template": tpl_name or None,
        "depends_on_keys": [],
        "external_depends_on": [],
    }
    if team_slug:
        node_out["team"] = team_slug
    return node_out


def plan_workflow(
    name: str,
    *,
    repo_root: Path | None = None,
    variables: dict[str, str] | None = None,
    max_depth: int = DEFAULT_MAX_WORKFLOW_DEPTH,
    epic: Any | None = None,
    epic_mod: Any | None = None,
    team: str | None = None,
) -> dict[str, Any]:
    """Expand a composable workflow DAG in memory without writing files."""
    if isinstance(max_depth, bool) or not isinstance(max_depth, int) or max_depth < 0:
        raise BlueprintError(f"Invalid max_depth {max_depth!r}: must be a non-negative integer")
    eff_max_depth = min(max_depth, HARD_MAX_WORKFLOW_DEPTH)

    eff_repo_root = repo_root if repo_root is not None else (
        (epic.repo_root or epic.root) if epic is not None else None
    )
    wf_entries = _discover_entries("workflows", repo_root=eff_repo_root)
    bp_entries = _discover_entries("blueprints", repo_root=eff_repo_root)
    root_wf = _load_workflow_cached(name, wf_entries=wf_entries, bp_entries=bp_entries, repo_root=eff_repo_root)
    root_slug = str(root_wf.get("name") or name).strip().lower()

    if epic_mod is not None:
        is_priv_ep = bool(epic is not None and epic_mod._is_private_epic_context(epic, eff_repo_root))
        ep_root_arg = epic.root if epic is not None else None
        eff_stages = tuple(epic_mod._effective_stages(eff_repo_root, include_local=is_priv_ep, epic_root=ep_root_arg))
        eff_cid_re = epic_mod._effective_card_id_re(eff_repo_root, include_local=is_priv_ep, epic_root=ep_root_arg)
        d_id_re = epic_mod.D_ID_RE
        valid_statuses = set(epic_mod.STATUSES) & _ALLOWED_INITIAL_BLUEPRINT_STATUSES
        module_schema = epic_mod._module_card_schema(eff_repo_root)
        forbidden_extra = set(_DEFAULT_EXTRA_META_FORBIDDEN_KEYS) | set(
            getattr(epic_mod, "_EXTRA_META_FORBIDDEN_KEYS", ()) or ()
        )
        allowed_extra = (set(epic_mod.OPTIONAL_KEYS) | set(module_schema.keys())) - forbidden_extra
    else:
        try:
            eff_stages = tuple(cns_config.all_stages(repo_root=eff_repo_root))
        except cns_config.SwarmCNSConfigError:
            eff_stages = _DEFAULT_WORKFLOW_STAGES
        eff_cid_re = _DEFAULT_WORKFLOW_CID_RE
        d_id_re = _DEFAULT_D_ID_RE
        valid_statuses = set(_DEFAULT_WORKFLOW_STATUSES)
        try:
            module_schema = cns_config.module_card_schema(repo_root=eff_repo_root)
        except cns_config.SwarmCNSConfigError:
            module_schema = {}
        allowed_extra = (set(_DEFAULT_OPTIONAL_KEYS) | set(module_schema.keys())) - set(_DEFAULT_EXTRA_META_FORBIDDEN_KEYS)

    existing_ids: set[str] = set()
    if epic is not None and epic_mod is not None:
        existing_cards, _ = epic_mod.load_cards(epic)
        existing_ids = set(existing_cards.keys())

    configured_prefix = _resolve_epic_card_id_prefix(epic, eff_repo_root)
    root_vars = _resolve_variables(root_wf, variables, apply_topic_fallback=True)
    known_var_names: set[str] = {"topic"} | _collect_declared_var_names(root_wf)
    included_workflows: list[str] = []
    team_cache: dict[str, dict[str, Any]] = {}
    depth_tracker = [0]
    card_count_tracker = [0]
    expansion_step_tracker = [0]

    def _tick_expansion_step() -> None:
        expansion_step_tracker[0] += 1
        if expansion_step_tracker[0] > HARD_MAX_WORKFLOW_EXPANSION_STEPS:
            raise BlueprintError(
                f"Workflow {root_slug!r} exceeded HARD_MAX_WORKFLOW_EXPANSION_STEPS={HARD_MAX_WORKFLOW_EXPANSION_STEPS}"
            )

    def _resolve_team_slug(raw_team: Any, *, cur_vars: dict[str, str], context: str) -> str | None:
        if raw_team is None:
            return None
        if not isinstance(raw_team, str) or not raw_team.strip():
            raise BlueprintError(f"{context} 'team' must be a non-empty string")
        sub = _substitute_str(raw_team, cur_vars).strip()
        if not sub:
            raise BlueprintError(f"{context} 'team' must be a non-empty string")
        slug = _validate_slug(sub, kind="team")
        if slug not in team_cache:
            team_cache[slug] = load_team(slug, repo_root=eff_repo_root)
        return slug

    if team is not None:
        if not isinstance(team, str) or not team.strip():
            raise BlueprintError(f"Workflow {root_slug!r} 'team' override must be a non-empty string")
        root_team_slug = _resolve_team_slug(team, cur_vars=root_vars, context=f"Workflow {root_slug!r}")
    else:
        root_team_slug = _resolve_team_slug(root_wf.get("team"), cur_vars=root_vars, context=f"Workflow {root_slug!r}")

    def _add_card_checked(bucket: list[dict[str, Any]], node: dict[str, Any]) -> None:
        card_count_tracker[0] += 1
        if card_count_tracker[0] > HARD_MAX_WORKFLOW_CARDS:
            raise BlueprintError(
                f"Workflow {root_slug!r} expanded beyond HARD_MAX_WORKFLOW_CARDS={HARD_MAX_WORKFLOW_CARDS}"
            )
        bucket.append(node)

    def _expand_body(
        wf_data: dict[str, Any],
        *,
        wf_slug: str,
        current_vars: dict[str, str],
        prefix: str,
        depth: int,
        stack: tuple[str, ...],
        call_states: tuple[tuple[str, tuple[tuple[str, str], ...]], ...],
        stage_override: str | None,
        wf_team: str | None,
        exclude_steps: frozenset[str] = frozenset(),
    ) -> tuple[list[dict[str, Any]], list[str], list[str]]:
        _tick_expansion_step()
        depth_tracker[0] = max(depth_tracker[0], depth)
        req_mods = [str(m).strip() for m in (wf_data.get("required_modules") or []) if str(m).strip()]
        _check_required_modules(req_mods, repo_root=eff_repo_root)

        raw_steps = _workflow_steps_list(wf_data)
        defined_keys = {
            str(s.get("key") or s.get("id") or s.get("include_workflow") or f"step_{i + 1}").strip()
            for i, s in enumerate(raw_steps)
            if isinstance(s, dict)
        }
        active_steps: list[tuple[int, str, dict[str, Any]]] = []
        seen_local_keys: set[str] = set()
        for idx, step in enumerate(raw_steps):
            _tick_expansion_step()
            if not _eval_when(step.get("when"), current_vars):
                continue
            step_key = str(
                step.get("key") or step.get("id") or step.get("include_workflow") or f"step_{idx + 1}"
            ).strip()
            if not step_key:
                raise BlueprintError(f"Workflow {wf_slug!r} steps[{idx}] has empty key")
            if step_key in exclude_steps:
                continue
            if step_key in seen_local_keys:
                raise BlueprintError(f"Workflow {wf_slug!r} defines duplicate step key {step_key!r}")
            seen_local_keys.add(step_key)
            active_steps.append((idx, step_key, step))

        if not active_steps:
            raise BlueprintError(
                f"Workflow {wf_slug!r} produced zero active steps after evaluating conditions"
            )

        expanded_nodes: list[dict[str, Any]] = []
        nodes_by_key: dict[str, dict[str, Any]] = {}
        local_alias_to_exits: dict[str, list[str]] = {}
        local_alias_to_entries: dict[str, list[str]] = {}
        step_raw_deps: list[tuple[str, list[str]]] = []

        for _idx, step_key, step in active_steps:
            _tick_expansion_step()
            tpl_for_vars = str(step.get("template") or "").strip()
            if tpl_for_vars and "{{" not in tpl_for_vars:
                try:
                    known_var_names.update(
                        _collect_declared_var_names(load_card_template(tpl_for_vars, repo_root=eff_repo_root))
                    )
                except BlueprintError:
                    pass
            step_loop = (
                _validate_loop_block(step["loop"], context=f"Workflow {wf_slug!r} step {step_key!r}", variables=current_vars)
                if step.get("loop") is not None
                else None
            )
            step_stage_override = stage_override
            if step.get("stage_override") is not None:
                so = _substitute_str(str(step.get("stage_override") or ""), current_vars).strip().upper()
                if so not in eff_stages:
                    raise BlueprintError(
                        f"Workflow {wf_slug!r} step {step_key!r} has unsupported stage_override {so!r} "
                        f"(allowed: {', '.join(eff_stages)})"
                    )
                step_stage_override = so

            step_explicit_team = (
                _resolve_team_slug(
                    step.get("team"),
                    cur_vars=current_vars,
                    context=f"Workflow {wf_slug!r} step {step_key!r}",
                )
                if "team" in step and step.get("team") is not None
                else None
            )
            step_team = step_explicit_team if step_explicit_team is not None else wf_team

            inc_raw = step.get("include_workflow")
            if inc_raw is not None:
                child_slug = _validate_slug(
                    _substitute_str(str(inc_raw), current_vars),
                    kind="workflow",
                )
                child_wf = _load_workflow_cached(
                    child_slug,
                    wf_entries=wf_entries,
                    bp_entries=bp_entries,
                    repo_root=eff_repo_root,
                )
                known_var_names.update(_collect_declared_var_names(child_wf))
                child_exclude_steps = frozenset(
                    str(x).strip() for x in (step.get("exclude_steps") or []) if str(x).strip()
                )
                child_defaults = child_wf.get("vars") if isinstance(child_wf.get("vars"), dict) else {}
                step_vars_raw = step.get("vars") if isinstance(step.get("vars"), dict) else {}
                merged_child_inputs: dict[str, str] = {str(k): str(v) for k, v in child_defaults.items()}
                merged_child_inputs.update(current_vars)
                for vk, vv in step_vars_raw.items():
                    merged_child_inputs[str(vk)] = _substitute_str(str(vv), current_vars)
                child_vars = _resolve_variables(child_wf, merged_child_inputs)
                child_vars_sig = tuple(sorted(child_vars.items()))

                if child_slug in stack:
                    cycle_path = " -> ".join([*stack, child_slug])
                    has_progressing_when = bool(step.get("when")) and (child_slug, child_vars_sig) not in call_states
                    if not has_progressing_when:
                        if step_loop is not None:
                            if step_loop.get("unroll") and stack.count(child_slug) < step_loop["max_iterations"]:
                                pass
                            else:
                                # Bounded loop back-edge stops here instead of recursing endlessly
                                local_alias_to_exits[step_key] = []
                                local_alias_to_entries[step_key] = []
                                continue
                        else:
                            raise BlueprintError(f"Workflow recursion cycle detected: {cycle_path}")

                if depth + 1 > eff_max_depth:
                    raise BlueprintError(
                        f"Workflow nesting depth {depth + 1} exceeds max_depth={eff_max_depth} "
                        f"(stack: {' -> '.join([*stack, child_slug])})"
                    )

                if child_slug not in included_workflows:
                    included_workflows.append(child_slug)

                if step_loop is not None and step_loop.get("unroll"):
                    n_iters = int(step_loop["max_iterations"])
                    first_entries: list[str] = []
                    prev_exits: list[str] = []
                    for it in range(1, n_iters + 1):
                        _tick_expansion_step()
                        it_prefix = f"{prefix}{step_key}__iter_{it}__"
                        c_nodes, c_entries, c_exits = _expand_workflow_tree(
                            child_wf,
                            wf_slug=child_slug,
                            current_vars=child_vars,
                            prefix=it_prefix,
                            depth=depth + 1,
                            stack=(*stack, child_slug),
                            call_states=(*call_states, (child_slug, child_vars_sig)),
                            stage_override=step_stage_override,
                            inherited_team=step_team,
                            explicit_team_override=step_explicit_team,
                            exclude_steps=child_exclude_steps,
                        )
                        loop_note = _format_loop_contract(step_loop, iteration=it)
                        lc_dict = _build_loop_contract_dict(child_slug, step_loop, iteration=it)
                        for nd in c_nodes:
                            expanded_nodes.append(nd)
                            nodes_by_key[nd["key"]] = nd
                            if nd["key"] in c_exits:
                                nd["title"] = f"{nd['title']} (iteration {it}/{n_iters})".strip()
                                nd["acceptance"] = _append_text_block(nd["acceptance"], loop_note)
                                nd["key_facts"] = _append_text_block(nd["key_facts"], loop_note)
                                if "loop_contract" in allowed_extra:
                                    nd["extra_meta"]["loop_contract"] = dict(lc_dict)
                        if it == 1:
                            first_entries = list(c_entries)
                        else:
                            for ek in c_entries:
                                target_nd = nodes_by_key[ek]
                                for pe in prev_exits:
                                    if pe not in target_nd["depends_on_keys"]:
                                        target_nd["depends_on_keys"].append(pe)
                        prev_exits = list(c_exits)
                    local_alias_to_entries[step_key] = first_entries
                    local_alias_to_exits[step_key] = prev_exits
                else:
                    c_nodes, c_entries, c_exits = _expand_workflow_tree(
                        child_wf,
                        wf_slug=child_slug,
                        current_vars=child_vars,
                        prefix=f"{prefix}{step_key}__",
                        depth=depth + 1,
                        stack=(*stack, child_slug),
                        call_states=(*call_states, (child_slug, child_vars_sig)),
                        stage_override=step_stage_override,
                        inherited_team=step_team,
                        explicit_team_override=step_explicit_team,
                        exclude_steps=child_exclude_steps,
                    )
                    loop_note = _format_loop_contract(step_loop) if step_loop is not None else ""
                    lc_dict = _build_loop_contract_dict(child_slug, step_loop, iteration=1) if step_loop is not None else None
                    for nd in c_nodes:
                        expanded_nodes.append(nd)
                        nodes_by_key[nd["key"]] = nd
                        if loop_note and nd["key"] in c_exits:
                            nd["acceptance"] = _append_text_block(nd["acceptance"], loop_note)
                            nd["key_facts"] = _append_text_block(nd["key_facts"], loop_note)
                            if lc_dict is not None and "loop_contract" in allowed_extra:
                                nd["extra_meta"]["loop_contract"] = dict(lc_dict)
                    local_alias_to_entries[step_key] = c_entries
                    local_alias_to_exits[step_key] = c_exits
            else:
                if step_loop is not None and step_loop.get("unroll"):
                    n_iters = int(step_loop["max_iterations"])
                    iter_keys: list[str] = []
                    for it in range(1, n_iters + 1):
                        _tick_expansion_step()
                        it_key = f"{prefix}{step_key}__iter_{it}"
                        loop_note = _format_loop_contract(step_loop, iteration=it)
                        lc_dict = _build_loop_contract_dict(wf_slug, step_loop, iteration=it)
                        nd = _build_workflow_card_node(
                            step,
                            full_key=it_key,
                            resolved_vars=current_vars,
                            repo_root=eff_repo_root,
                            eff_stages=eff_stages,
                            valid_statuses=valid_statuses,
                            module_schema=module_schema,
                            allowed_extra=allowed_extra,
                            epic_mod=epic_mod,
                            stage_override=step_stage_override,
                            title_suffix=f"(iteration {it}/{n_iters})",
                            loop_note=loop_note,
                            loop_contract=lc_dict,
                            team_slug=step_team,
                        )
                        if it > 1:
                            nd["depends_on_keys"].append(iter_keys[-1])
                        _add_card_checked(expanded_nodes, nd)
                        nodes_by_key[it_key] = nd
                        iter_keys.append(it_key)
                    local_alias_to_entries[step_key] = [iter_keys[0]]
                    local_alias_to_exits[step_key] = [iter_keys[-1]]
                else:
                    full_key = f"{prefix}{step_key}"
                    loop_note = _format_loop_contract(step_loop) if step_loop is not None else ""
                    lc_dict = _build_loop_contract_dict(wf_slug, step_loop, iteration=1) if step_loop is not None else None
                    nd = _build_workflow_card_node(
                        step,
                        full_key=full_key,
                        resolved_vars=current_vars,
                        repo_root=eff_repo_root,
                        eff_stages=eff_stages,
                        valid_statuses=valid_statuses,
                        module_schema=module_schema,
                        allowed_extra=allowed_extra,
                        epic_mod=epic_mod,
                        stage_override=step_stage_override,
                        loop_note=loop_note,
                        loop_contract=lc_dict,
                        team_slug=step_team,
                    )
                    _add_card_checked(expanded_nodes, nd)
                    nodes_by_key[full_key] = nd
                    local_alias_to_entries[step_key] = [full_key]
                    local_alias_to_exits[step_key] = [full_key]

            raw_deps = [str(d).strip() for d in (step.get("depends_on") or []) if str(d).strip()]
            step_raw_deps.append((step_key, raw_deps))

        # Resolve intra-workflow dependencies and bridge entry/exit nodes
        for step_key, raw_deps in step_raw_deps:
            resolved_dep_keys: list[str] = []
            resolved_ext_deps: list[str] = []
            for raw_dep in raw_deps:
                dep_sub = _substitute_str(raw_dep, current_vars).strip()
                if dep_sub in local_alias_to_exits:
                    targets = local_alias_to_exits[dep_sub]
                    if not targets:
                        continue
                    for tk in targets:
                        if tk not in resolved_dep_keys:
                            resolved_dep_keys.append(tk)
                elif dep_sub in defined_keys:
                    # Skipped conditional step
                    continue
                elif depth == 0 and (dep_sub in existing_ids or "/" in dep_sub):
                    if dep_sub not in resolved_ext_deps:
                        resolved_ext_deps.append(dep_sub)
                else:
                    raise BlueprintError(
                        f"Workflow {wf_slug!r} step {step_key!r} depends on unknown key/card {dep_sub!r}"
                    )
            for entry_key in local_alias_to_entries.get(step_key, ()):
                if entry_key in resolved_dep_keys:
                    raise BlueprintError(f"Workflow {wf_slug!r} step {step_key!r} cannot depend on itself")
                entry_node = nodes_by_key[entry_key]
                for dk in resolved_dep_keys:
                    if dk not in entry_node["depends_on_keys"]:
                        entry_node["depends_on_keys"].append(dk)
                for ed in resolved_ext_deps:
                    if ed not in entry_node["external_depends_on"]:
                        entry_node["external_depends_on"].append(ed)

        all_keys = [nd["key"] for nd in expanded_nodes]
        deps_map = {nd["key"]: list(nd["depends_on_keys"]) for nd in expanded_nodes}
        _check_dag_acyclic(all_keys, deps_map)

        depended_on: set[str] = set()
        for nd in expanded_nodes:
            depended_on.update(nd["depends_on_keys"])

        entry_keys = [nd["key"] for nd in expanded_nodes if not nd["depends_on_keys"]]
        exit_keys = [nd["key"] for nd in expanded_nodes if nd["key"] not in depended_on]
        return expanded_nodes, entry_keys, exit_keys

    def _expand_workflow_tree(
        wf_data: dict[str, Any],
        *,
        wf_slug: str,
        current_vars: dict[str, str],
        prefix: str,
        depth: int,
        stack: tuple[str, ...],
        call_states: tuple[tuple[str, tuple[tuple[str, str], ...]], ...],
        stage_override: str | None,
        inherited_team: str | None,
        explicit_team_override: str | None = None,
        exclude_steps: frozenset[str] = frozenset(),
    ) -> tuple[list[dict[str, Any]], list[str], list[str]]:
        if explicit_team_override is not None:
            eff_wf_team = explicit_team_override
        elif depth > 0 and wf_data.get("team") is not None:
            eff_wf_team = _resolve_team_slug(
                wf_data.get("team"),
                cur_vars=current_vars,
                context=f"Workflow {wf_slug!r}",
            )
        else:
            eff_wf_team = inherited_team
        wf_loop = (
            _validate_loop_block(wf_data["loop"], context=f"Workflow {wf_slug!r}", variables=current_vars)
            if wf_data.get("loop") is not None
            else None
        )
        if wf_loop is not None and wf_loop.get("unroll"):
            n_iters = int(wf_loop["max_iterations"])
            all_nodes: list[dict[str, Any]] = []
            nodes_by_key: dict[str, dict[str, Any]] = {}
            first_entries: list[str] = []
            prev_exits: list[str] = []
            for it in range(1, n_iters + 1):
                _tick_expansion_step()
                it_nodes, it_entries, it_exits = _expand_body(
                    wf_data,
                    wf_slug=wf_slug,
                    current_vars=current_vars,
                    prefix=f"{prefix}iter_{it}__",
                    depth=depth,
                    stack=stack,
                    call_states=call_states,
                    stage_override=stage_override,
                    wf_team=eff_wf_team,
                    exclude_steps=exclude_steps,
                )
                loop_note = _format_loop_contract(wf_loop, iteration=it)
                lc_dict = _build_loop_contract_dict(wf_slug, wf_loop, iteration=it)
                for nd in it_nodes:
                    all_nodes.append(nd)
                    nodes_by_key[nd["key"]] = nd
                    if nd["key"] in it_exits:
                        nd["title"] = f"{nd['title']} (iteration {it}/{n_iters})".strip()
                        nd["acceptance"] = _append_text_block(nd["acceptance"], loop_note)
                        nd["key_facts"] = _append_text_block(nd["key_facts"], loop_note)
                        if "loop_contract" in allowed_extra:
                            nd["extra_meta"]["loop_contract"] = dict(lc_dict)
                if it == 1:
                    first_entries = list(it_entries)
                else:
                    for ek in it_entries:
                        target_nd = nodes_by_key[ek]
                        for pe in prev_exits:
                            if pe not in target_nd["depends_on_keys"]:
                                target_nd["depends_on_keys"].append(pe)
                prev_exits = list(it_exits)
            return all_nodes, first_entries, prev_exits

        nodes, entry_keys, exit_keys = _expand_body(
            wf_data,
            wf_slug=wf_slug,
            current_vars=current_vars,
            prefix=prefix,
            depth=depth,
            stack=stack,
            call_states=call_states,
            stage_override=stage_override,
            wf_team=eff_wf_team,
            exclude_steps=exclude_steps,
        )
        if wf_loop is not None and not wf_loop.get("unroll"):
            loop_note = _format_loop_contract(wf_loop)
            lc_dict = _build_loop_contract_dict(wf_slug, wf_loop, iteration=1)
            exit_set = set(exit_keys)
            for nd in nodes:
                if nd["key"] in exit_set:
                    nd["acceptance"] = _append_text_block(nd["acceptance"], loop_note)
                    nd["key_facts"] = _append_text_block(nd["key_facts"], loop_note)
                    if "loop_contract" in allowed_extra:
                        nd["extra_meta"]["loop_contract"] = dict(lc_dict)
        return nodes, entry_keys, exit_keys

    root_vars_sig = tuple(sorted(root_vars.items()))
    expanded_nodes, _entry_keys, exit_keys = _expand_workflow_tree(
        root_wf,
        wf_slug=root_slug,
        current_vars=root_vars,
        prefix="",
        depth=0,
        stack=(root_slug,),
        call_states=((root_slug, root_vars_sig),),
        stage_override=None,
        inherited_team=root_team_slug,
        explicit_team_override=root_team_slug,
    )

    objective = _sanitize_template_body_text(_substitute_str(str(root_wf.get("objective") or ""), root_vars))
    root_loop = (
        _validate_loop_block(root_wf["loop"], context=f"Workflow {root_slug!r}", variables=root_vars)
        if root_wf.get("loop") is not None
        else None
    )

    if objective:
        exit_set = set(exit_keys)
        obj_line = f"Workflow objective: {objective}"
        for nd in expanded_nodes:
            if nd["key"] in exit_set:
                if objective not in nd["key_facts"] and objective not in nd["acceptance"]:
                    nd["key_facts"] = _append_text_block(nd["key_facts"], obj_line)

    # Assign concrete stage-numbered IDs and map dependencies to concrete IDs
    def _assign_concrete_ids(cur_existing_ids: set[str]) -> list[dict[str, Any]]:
        stage_counters: dict[str, int] = {}
        planned_ids: set[str] = set()
        key_to_id: dict[str, str] = {}

        def _next_id_for_stage(stage_prefix: str) -> str:
            st = (configured_prefix or stage_prefix).upper()
            n = stage_counters.get(st, 0)
            while True:
                n += 1
                cand = f"{st}-{n:02d}"
                if cand not in cur_existing_ids and cand not in planned_ids:
                    stage_counters[st] = n
                    return cand

        concrete_nodes: list[dict[str, Any]] = []
        for nd in expanded_nodes:
            explicit_id = nd["explicit_id"]
            cid = explicit_id if explicit_id else _next_id_for_stage(nd["stage"])
            if d_id_re.match(cid) or not eff_cid_re.match(cid):
                raise BlueprintError(f"Workflow {root_slug!r} resolved invalid card ID {cid!r}")
            if cid in cur_existing_ids:
                raise BlueprintError(f"Card {cid!r} already exists in epic")
            if cid in planned_ids:
                raise BlueprintError(f"Workflow {root_slug!r} defines duplicate card ID {cid!r}")
            planned_ids.add(cid)
            key_to_id[nd["key"]] = cid
            item = dict(nd)
            item["id"] = cid
            concrete_nodes.append(item)

        deps_map: dict[str, list[str]] = {}
        for item in concrete_nodes:
            dep_ids: list[str] = []
            for dk in item["depends_on_keys"]:
                tid = key_to_id[dk]
                if tid not in dep_ids:
                    dep_ids.append(tid)
            for ed in item["external_depends_on"]:
                if ed not in dep_ids:
                    dep_ids.append(ed)
            item["depends_on"] = dep_ids
            deps_map[item["id"]] = dep_ids

        _check_dag_acyclic([it["id"] for it in concrete_nodes], deps_map)
        return concrete_nodes

    planned_cards = _assign_concrete_ids(existing_ids)

    teams_referenced: list[str] = []
    for c in planned_cards:
        t_val = str(c.get("team") or (c.get("extra_meta") or {}).get("team") or "").strip()
        if t_val and t_val not in teams_referenced:
            teams_referenced.append(t_val)

    warnings: list[str] = []
    for vk in sorted(variables or {}):
        if str(vk) not in known_var_names:
            warnings.append(
                f"Unknown workflow variable --var {vk}=... is not declared or referenced by workflow {root_slug!r}."
            )
    if eff_repo_root is not None:
        try:
            _missing, _enabled, persona_warnings = _collect_persona_status(
                planned_cards,
                repo_root=eff_repo_root,
                source_name=root_slug,
                kind_label="workflow",
                enable_personas=False,
                apply_enable=False,
            )
            for pw in persona_warnings:
                if pw not in warnings:
                    warnings.append(pw)
        except Exception:
            pass

    return {
        "ok": True,
        "workflow": root_slug,
        "kind": str(root_wf.get("_kind") or "workflow"),
        "title": _substitute_str(str(root_wf.get("title") or root_slug), root_vars).strip(),
        "description": _substitute_str(str(root_wf.get("description") or ""), root_vars).strip(),
        "objective": objective,
        "team": root_team_slug,
        "teams_referenced": teams_referenced,
        "loop": root_loop,
        "depth_reached": depth_tracker[0],
        "max_depth": eff_max_depth,
        "included_workflows": included_workflows,
        "card_count": len(planned_cards),
        "variables": root_vars,
        "warnings": warnings,
        "cards": [
            {
                **_format_card_summary(c, include_key=True),
                "status": c["status"],
                "depends_on_keys": list(c["depends_on_keys"]),
                "scope": c["scope"],
                "acceptance": c["acceptance"],
                "key_facts": c["key_facts"],
                "owns_paths": c["owns_paths"],
                "spec": c["spec"],
                "kind": c["kind"],
                "severity": c["severity"],
                "awaiting": c["awaiting"],
                "question": c["question"],
                "extra_meta": c["extra_meta"],
            }
            for c in planned_cards
        ],
    }


def apply_workflow(
    epic: Any,
    workflow_name: str,
    *,
    epic_mod: Any,
    variables: dict[str, str] | None = None,
    dry_run: bool = False,
    enable_personas: bool = False,
    max_depth: int = DEFAULT_MAX_WORKFLOW_DEPTH,
    team: str | None = None,
) -> dict[str, Any]:
    """Expand and atomically apply a composable workflow DAG to ``epic`` under ``epic_lock``."""
    repo_root = epic.repo_root or epic.root
    preview = plan_workflow(
        workflow_name,
        repo_root=repo_root,
        variables=variables,
        max_depth=max_depth,
        epic=epic,
        epic_mod=epic_mod,
        team=team,
    )
    root_slug = preview["workflow"]

    if dry_run:
        _check_plan_privacy(
            preview["cards"],
            repo_root=repo_root,
            epic=epic,
            kind_label="workflow",
            epic_mod=epic_mod,
        )
        eff_cfg_dry = epic_mod._effective_repo_config(repo_root)
        missing_dry, _enabled_dry, warnings_dry = _collect_persona_status(
            preview["cards"],
            repo_root=repo_root,
            source_name=root_slug,
            kind_label="workflow",
            enable_personas=enable_personas,
            apply_enable=False,
            eff_cfg=eff_cfg_dry,
        )
        merged_dry_warnings = list(dict.fromkeys([*(preview.get("warnings") or []), *warnings_dry]))
        return {
            "ok": True,
            "dry_run": True,
            "workflow": root_slug,
            "kind": preview["kind"],
            "objective": preview["objective"],
            "team": preview.get("team"),
            "teams_referenced": list(preview.get("teams_referenced") or []),
            "loop": preview["loop"],
            "depth_reached": preview["depth_reached"],
            "included_workflows": preview["included_workflows"],
            "card_count": preview["card_count"],
            "epic": epic.name,
            "variables": preview["variables"],
            "warnings": merged_dry_warnings,
            "personas_to_enable": missing_dry if enable_personas else [],
            "cards": [_format_card_summary(c, include_key=True) for c in preview["cards"]],
        }

    def _plan_inside_lock(_existing_ids: set[str]) -> list[dict[str, Any]]:
        locked_plan = plan_workflow(
            workflow_name,
            repo_root=repo_root,
            variables=variables,
            max_depth=max_depth,
            epic=epic,
            epic_mod=epic_mod,
            team=team,
        )
        return locked_plan["cards"]

    applied_plan, enabled_personas_list, warnings = _write_plan_atomically(
        epic,
        epic_mod,
        _plan_inside_lock,
        repo_root=repo_root,
        source_name=root_slug,
        kind_label="workflow",
        enable_personas=enable_personas,
    )
    var_warnings = [w for w in (preview.get("warnings") or []) if w.startswith("Unknown workflow variable")]
    merged_warnings = list(dict.fromkeys([*var_warnings, *warnings]))

    return {
        "ok": True,
        "dry_run": False,
        "workflow": root_slug,
        "kind": preview["kind"],
        "objective": preview["objective"],
        "team": preview.get("team"),
        "teams_referenced": list(preview.get("teams_referenced") or []),
        "loop": preview["loop"],
        "depth_reached": preview["depth_reached"],
        "included_workflows": preview["included_workflows"],
        "card_count": len(applied_plan),
        "epic": epic.name,
        "variables": preview["variables"],
        "created_ids": [c["id"] for c in applied_plan],
        "enabled_personas": enabled_personas_list,
        "warnings": merged_warnings,
        "cards": [_format_card_summary(c, include_key=True) for c in applied_plan],
    }
