"""Lock-free, read-only multi-repo cross-link validator, cycle detector, and stall escalator.

Pure Python 3.9+ stdlib + PyYAML + sibling EOS modules (``cns_config``,
``cns_privacy``, ``cns_security``, ``cns_trust``). Zero network imports, zero
``shell=True``, zero ``os.system``, and zero lock acquisitions (never touches
any foreign ``epic_lock`` or ``board_lock``).

Security & privacy invariants:
1. Slug-only ``depends_on_repo:`` format ``<slug>:<EPIC_ID>/<CARD_ID>`` with
   strict slug regex ``^[a-z0-9][a-z0-9._-]{0,63}$``; rejects paths, ``..``,
   ``~``, URLs, whitespace, backslashes, and symlinks.
2. Resolves slugs exclusively via user-owned ``~/.eos/repos.json`` or
   ``~/.eos/portfolio.yaml`` with symlink-free ancestor validation and
   ``0o600`` permission safety checks.
3. Verifies target repository integrity via ``cns_trust.verify_repo_security()``
   before reading any foreign card frontmatter.
4. Opaque privacy isolation: foreign private cards (``visibility: private``,
   ``private: true``, private stream, or gitignored path) return strictly opaque
   status (``satisfied: bool``, ``opaque: True``, ``foreign_title: None``,
   ``foreign_path: None``) with zero private content leakage.
5. Emits ``cross_repo_opaque_stall`` attention escalations when an open local
   card has been blocked on an opaque or unreachable foreign dependency for
   ``>= stall_hours`` (default ``24.0``).
"""

from __future__ import annotations

import json
import os
import re
import stat
import sys
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import yaml

try:
    import cns_config
    import cns_privacy
    import cns_secret_patterns
    import cns_security
    import cns_trust
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config, cns_privacy, cns_secret_patterns, cns_security, cns_trust


ET_ZONE = ZoneInfo("America/New_York")

DEFAULT_CROSS_REPO_OPAQUE_STALL_HOURS: float = 24.0
DEFAULT_MAX_CROSS_REPO_DEPTH: int = 8

REPO_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
EPIC_ID_PART_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
CARD_ID_PART_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
CROSS_REPO_REF_RE = re.compile(
    r"^(?P<slug>[a-z0-9][a-z0-9._-]{0,63}):"
    r"(?P<epic_id>[A-Za-z0-9][A-Za-z0-9._-]{0,63})/"
    r"(?P<card_id>[A-Za-z0-9][A-Za-z0-9_-]{0,63})$"
)

CLOSED_SATISFIED_STATUSES: frozenset[str] = frozenset({"done"})
CLOSED_LOCAL_CARD_STATUSES: frozenset[str] = frozenset({"done", "dropped", "moved"})

_EPIC_ID_PREFIX_RE = re.compile(r"^(EPIC_\d+_[A-Z0-9]{3})")
_HISTORY_STAMP_RE = re.compile(
    r"^\s*[-*]\s+\**\s*(\d{4}-\d{2}-\d{2})(?:[ T](\d{1,2}):(\d{2})(?::(\d{2}))?)?(?:\s*(UTC|Z|ET|EST|EDT))?"
)
_DARWIN_SYSTEM_SYMLINK_ANCESTORS: frozenset[Path] = frozenset(
    {Path("/var"), Path("/tmp"), Path("/etc")}
)


class CrossRepoError(ValueError):
    """Raised when a cross-repo reference or configuration fails validation."""


def _has_control_or_whitespace(val: str) -> bool:
    return any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in val)


def parse_cross_repo_ref(raw: str) -> dict[str, str]:
    """Parse and strictly validate a slug-only ``<slug>:<EPIC_ID>/<CARD_ID>`` reference.

    Rejects non-strings, whitespace, control characters, absolute/relative paths,
    ``..``, ``~``, URLs (``://``), backslashes, and invalid repository slugs.
    """
    if not isinstance(raw, str) or not raw:
        raise CrossRepoError(f"Invalid cross-repo reference {raw!r}: expected non-empty string")
    if _has_control_or_whitespace(raw):
        raise CrossRepoError(f"Invalid cross-repo reference {raw!r}: whitespace or control characters disallowed")
    if "\x00" in raw or "\\" in raw or "~" in raw or ".." in raw or "://" in raw:
        raise CrossRepoError(f"Invalid cross-repo reference {raw!r}: unsafe path, tilde, or URL syntax disallowed")
    if raw.startswith(("/", ".")):
        raise CrossRepoError(f"Invalid cross-repo reference {raw!r}: filesystem paths disallowed")

    match = CROSS_REPO_REF_RE.fullmatch(raw)
    if match is None:
        raise CrossRepoError(
            f"Invalid cross-repo reference {raw!r}: expected '<slug>:<EPIC_ID>/<CARD_ID>'"
        )

    slug = match.group("slug")
    epic_id = match.group("epic_id")
    card_id = match.group("card_id")

    if not REPO_SLUG_RE.fullmatch(slug) or ".." in slug or slug.endswith("."):
        raise CrossRepoError(f"Invalid repository slug {slug!r} in {raw!r}")
    if not EPIC_ID_PART_RE.fullmatch(epic_id) or ".." in epic_id or epic_id.endswith("."):
        raise CrossRepoError(f"Invalid epic id {epic_id!r} in {raw!r}")
    if not CARD_ID_PART_RE.fullmatch(card_id) or ".." in card_id:
        raise CrossRepoError(f"Invalid card id {card_id!r} in {raw!r}")

    return {
        "raw": raw,
        "slug": slug,
        "epic_id": epic_id,
        "card_id": card_id,
        "card_uid": f"{epic_id}/{card_id}",
    }


def _validate_symlink_free(path: Path) -> str | None:
    """Return an error reason if ``path`` or any non-system ancestor is a symlink."""
    cur = path
    check_nodes = [cur, *cur.parents]
    for node in check_nodes:
        if sys.platform == "darwin" and node in _DARWIN_SYSTEM_SYMLINK_ANCESTORS and node != cur:
            continue
        try:
            if os.path.islink(str(node)) or node.is_symlink():
                return f"Refusing symlink path component {node}"
        except OSError as exc:
            return f"Unable to inspect path {node}: {exc}"
    return None


def _derive_slug_from_path(repo_path: Path) -> str | None:
    raw_name = repo_path.name.strip().lower()
    cleaned = re.sub(r"[^a-z0-9._-]+", "-", raw_name).strip(".-_")
    if not cleaned:
        return None
    cleaned = cleaned[:64]
    if REPO_SLUG_RE.fullmatch(cleaned) and ".." not in cleaned:
        return cleaned
    return None


def _extract_registry_entries(raw_obj: Any) -> list[tuple[str, str]]:
    """Extract ``(slug, raw_path)`` pairs from ``repos.json`` or ``portfolio.yaml`` payloads."""
    pairs: list[tuple[str, str]] = []

    def _add_item(slug_hint: str | None, item: Any) -> None:
        raw_p: Any = None
        slug_val = slug_hint
        if isinstance(item, str):
            raw_p = item
        elif isinstance(item, dict):
            raw_p = item.get("path") or item.get("repo_root") or item.get("root")
            explicit_slug = item.get("slug") or item.get("name") or item.get("id")
            if isinstance(explicit_slug, str) and explicit_slug.strip():
                slug_val = explicit_slug.strip()
        if not isinstance(raw_p, str) or not raw_p.strip():
            return
        clean_p = raw_p.strip()
        if not slug_val:
            derived = _derive_slug_from_path(Path(clean_p).expanduser())
            slug_val = derived or ""
        pairs.append((slug_val, clean_p))

    if isinstance(raw_obj, list):
        for entry in raw_obj:
            _add_item(None, entry)
        return pairs

    if isinstance(raw_obj, dict):
        repos_val = raw_obj.get("repos")
        if isinstance(repos_val, dict):
            for k, v in repos_val.items():
                _add_item(str(k).strip(), v)
            return pairs
        if isinstance(repos_val, list):
            for entry in repos_val:
                _add_item(None, entry)
            return pairs

        pf_val = raw_obj.get("portfolio")
        if isinstance(pf_val, list):
            for entry in pf_val:
                _add_item(None, entry)
            return pairs
        if isinstance(pf_val, dict):
            for k, v in pf_val.items():
                _add_item(str(k).strip(), v)
            return pairs

        for k, v in raw_obj.items():
            if str(k) in ("version", "schema_version", "updated", "generated_at"):
                continue
            if isinstance(v, (str, dict)):
                _add_item(str(k).strip(), v)

    return pairs


def _check_registry_file_safety(
    cand: Path,
    *,
    strict_permissions: bool,
) -> tuple[list[str], list[str]]:
    """Verify symlink-free ancestors, owner UID, and ``0o600`` permission hygiene."""
    errors: list[str] = []
    warnings: list[str] = []

    sym_err = _validate_symlink_free(cand)
    if sym_err:
        errors.append(f"{cand}: {sym_err}")
        return errors, warnings

    if not cand.exists():
        return errors, warnings

    try:
        st = cand.lstat()
    except OSError as exc:
        errors.append(f"Unable to stat registry file {cand}: {exc}")
        return errors, warnings

    if stat.S_ISLNK(st.st_mode):
        errors.append(f"Refusing symlinked registry file {cand}")
        return errors, warnings
    if not stat.S_ISREG(st.st_mode):
        errors.append(f"Registry path {cand} is not a regular file")
        return errors, warnings

    if os.name != "nt":
        if hasattr(os, "getuid") and st.st_uid != os.getuid():
            errors.append(
                f"Registry file {cand} is owned by uid {st.st_uid} (expected uid {os.getuid()})"
            )
            return errors, warnings
        mode_bits = stat.S_IMODE(st.st_mode)
        if mode_bits & 0o022:
            errors.append(
                f"Registry file {cand} is group/world-writable (0o{mode_bits:03o}; expected 0o600)"
            )
            return errors, warnings
        if mode_bits & 0o077:
            msg = (
                f"Registry file {cand} has broad permissions "
                f"(0o{mode_bits:03o}; expected 0o600)"
            )
            if strict_permissions:
                errors.append(msg)
            else:
                warnings.append(msg)

    return errors, warnings


def load_user_repo_registry(
    registry_path: Path | str | None = None,
    *,
    global_home: Path | None = None,
    strict_permissions: bool = False,
) -> dict[str, Any]:
    """Load user-owned ``~/.eos/repos.json`` or ``~/.eos/portfolio.yaml`` safely.

    Enforces symlink-free ancestor validation, owner verification, and ``0o600``
    permission safety checks without mutating any files.
    """
    candidates: list[Path] = []
    if registry_path is not None:
        raw_p = Path(registry_path).expanduser()
        sym_err = _validate_symlink_free(raw_p)
        if sym_err:
            return {
                "ok": False,
                "repos": {},
                "rejected": {},
                "sources": [],
                "warnings": [],
                "errors": [f"{raw_p}: {sym_err}"],
                "permission_ok": False,
            }
        if raw_p.is_dir():
            for name in ("repos.json", "portfolio.yaml", "portfolio.yml"):
                cand = raw_p / name
                if cand.is_symlink() or cand.exists():
                    candidates.append(cand)
        else:
            candidates.append(raw_p)
    else:
        if global_home is not None:
            gh_raw = Path(global_home).expanduser()
            eff_home = gh_raw / ".cns" if (gh_raw / ".cns").exists() or not (gh_raw / ".eos").exists() else gh_raw / ".eos"
        else:
            eff_home = cns_config.global_home_dir() if hasattr(cns_config, "global_home_dir") else cns_trust.global_eos_home()
        home_sym_err = _validate_symlink_free(eff_home)
        if home_sym_err:
            return {
                "ok": False,
                "repos": {},
                "rejected": {},
                "sources": [],
                "warnings": [],
                "errors": [f"{eff_home}: {home_sym_err}"],
                "permission_ok": False,
            }
        for name in ("repos.json", "portfolio.yaml", "portfolio.yml"):
            cand = eff_home / name
            if cand.is_symlink() or cand.exists():
                candidates.append(cand)

    repos: dict[str, Path] = {}
    rejected: dict[str, str] = {}
    sources: list[str] = []
    warnings: list[str] = []
    errors: list[str] = []

    for cand in candidates:
        f_errs, f_warns = _check_registry_file_safety(cand, strict_permissions=strict_permissions)
        warnings.extend(f_warns)
        if f_errs:
            errors.extend(f_errs)
            continue
        if not cand.is_file():
            continue

        try:
            raw_text = cand.read_text(encoding="utf-8")
        except OSError as exc:
            errors.append(f"Failed to read registry {cand}: {exc}")
            continue

        loaded: Any = None
        if cand.suffix.lower() == ".json":
            try:
                loaded = json.loads(raw_text) if raw_text.strip() else {}
            except json.JSONDecodeError as exc:
                errors.append(f"Invalid JSON in registry {cand}: {exc}")
                continue
        else:
            try:
                loaded = cns_config.yaml_safe_load(raw_text) if raw_text.strip() else {}
            except yaml.YAMLError as exc:
                errors.append(f"Invalid YAML in registry {cand}: {exc}")
                continue

        sources.append(str(cand))
        for raw_slug, raw_repo_p in _extract_registry_entries(loaded):
            if not raw_slug or not REPO_SLUG_RE.fullmatch(raw_slug) or ".." in raw_slug or raw_slug.endswith("."):
                warnings.append(f"Skipping invalid repo slug {raw_slug!r} in {cand}")
                continue
            if "\x00" in raw_repo_p:
                rejected[raw_slug] = f"Invalid NUL byte in path for {raw_slug!r}"
                errors.append(rejected[raw_slug])
                continue

            cand_repo = Path(raw_repo_p).expanduser()
            if not cand_repo.is_absolute():
                cand_repo = cand.parent / cand_repo

            repo_sym_err = _validate_symlink_free(cand_repo)
            if repo_sym_err:
                rejected[raw_slug] = f"{raw_slug}: {repo_sym_err}"
                errors.append(rejected[raw_slug])
                continue

            try:
                resolved_repo = cand_repo.resolve()
            except OSError as exc:
                rejected[raw_slug] = f"{raw_slug}: unable to resolve path: {exc}"
                errors.append(rejected[raw_slug])
                continue

            if not resolved_repo.is_dir():
                rejected[raw_slug] = f"{raw_slug}: target repository directory does not exist"
                warnings.append(rejected[raw_slug])
                continue

            if raw_slug not in repos:
                repos[raw_slug] = resolved_repo

    permission_ok = (len(errors) == 0) and not any("broad permissions" in w for w in warnings)
    return {
        "ok": len(errors) == 0,
        "repos": repos,
        "rejected": rejected,
        "sources": sources,
        "warnings": warnings,
        "errors": errors,
        "permission_ok": permission_ok,
    }


def _coerce_registry_input(
    registry: Mapping[str, Any] | Path | str | None,
    *,
    global_home: Path | None = None,
) -> dict[str, Any]:
    if registry is None:
        return load_user_repo_registry(global_home=global_home)
    if isinstance(registry, (Path, str)):
        return load_user_repo_registry(registry, global_home=global_home)
    if isinstance(registry, Mapping):
        if "repos" in registry and isinstance(registry.get("repos"), Mapping) and (
            "ok" in registry or "rejected" in registry or "sources" in registry
        ):
            repos_out: dict[str, Path] = {}
            rejected_out = dict(registry.get("rejected") or {})
            errors_out = list(registry.get("errors") or [])
            for slug, raw_p in dict(registry.get("repos") or {}).items():
                if not isinstance(slug, str) or not REPO_SLUG_RE.fullmatch(slug) or ".." in slug:
                    continue
                if isinstance(raw_p, (Path, str)):
                    p_obj = Path(raw_p).expanduser()
                    sym_err = _validate_symlink_free(p_obj)
                    if sym_err:
                        rejected_out[slug] = f"{slug}: {sym_err}"
                        errors_out.append(rejected_out[slug])
                    else:
                        repos_out[slug] = p_obj.resolve()
            return {
                "ok": bool(registry.get("ok", True)) and not errors_out,
                "repos": repos_out,
                "rejected": rejected_out,
                "sources": list(registry.get("sources") or []),
                "warnings": list(registry.get("warnings") or []),
                "errors": errors_out,
                "permission_ok": bool(registry.get("permission_ok", True)),
            }

        repos_map: dict[str, Path] = {}
        rejected_map: dict[str, str] = {}
        errors_map: list[str] = []
        warnings_map: list[str] = []
        for raw_slug, raw_val in registry.items():
            slug = str(raw_slug).strip()
            if not REPO_SLUG_RE.fullmatch(slug) or ".." in slug or slug.endswith("."):
                warnings_map.append(f"Skipping invalid repo slug {slug!r}")
                continue
            raw_path_val = raw_val.get("path") if isinstance(raw_val, Mapping) else raw_val
            if not isinstance(raw_path_val, (Path, str)) or not str(raw_path_val).strip():
                continue
            p_obj = Path(raw_path_val).expanduser()
            sym_err = _validate_symlink_free(p_obj)
            if sym_err:
                rejected_map[slug] = f"{slug}: {sym_err}"
                errors_map.append(rejected_map[slug])
                continue
            try:
                res_p = p_obj.resolve()
            except OSError as exc:
                rejected_map[slug] = f"{slug}: {exc}"
                errors_map.append(rejected_map[slug])
                continue
            if not res_p.is_dir():
                rejected_map[slug] = f"{slug}: repository directory does not exist"
                warnings_map.append(rejected_map[slug])
                continue
            repos_map[slug] = res_p
        return {
            "ok": len(errors_map) == 0,
            "repos": repos_map,
            "rejected": rejected_map,
            "sources": ["<in-memory>"],
            "warnings": warnings_map,
            "errors": errors_map,
            "permission_ok": len(errors_map) == 0,
        }
    raise CrossRepoError(f"Unsupported registry type: {type(registry).__name__}")


def _parse_timestamp_utc(raw: Any) -> datetime | None:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        try:
            return datetime.fromtimestamp(float(raw), tz=timezone.utc)
        except (OSError, OverflowError, ValueError):
            return None
    if isinstance(raw, datetime):
        if raw.tzinfo is None:
            return raw.replace(tzinfo=timezone.utc)
        return raw.astimezone(timezone.utc)
    if hasattr(raw, "year") and hasattr(raw, "month") and hasattr(raw, "day"):
        return datetime(raw.year, raw.month, raw.day, tzinfo=timezone.utc)
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s:
        return None
    if s.endswith(("Z", "z")):
        cand = s[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(cand)
            return dt.astimezone(timezone.utc)
        except ValueError:
            pass
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        pass

    m_et = re.match(
        r"^(\d{4}-\d{2}-\d{2})(?:[ T](\d{1,2}):(\d{2})(?::(\d{2}))?)?(?:\s*(ET|EST|EDT|UTC))?$",
        s,
        re.IGNORECASE,
    )
    if m_et:
        day_s = m_et.group(1)
        hh = int(m_et.group(2) or 0)
        mm = int(m_et.group(3) or 0)
        ss = int(m_et.group(4) or 0)
        tz_tok = (m_et.group(5) or "UTC").upper()
        try:
            naive = datetime.strptime(f"{day_s} {hh:02d}:{mm:02d}:{ss:02d}", "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return None
        if tz_tok in ("ET", "EST", "EDT"):
            return naive.replace(tzinfo=ET_ZONE).astimezone(timezone.utc)
        return naive.replace(tzinfo=timezone.utc)
    return None


def _parse_now_utc(now_utc: datetime | str | float | int | None) -> datetime:
    if now_utc is None:
        return datetime.now(timezone.utc)
    parsed = _parse_timestamp_utc(now_utc)
    if parsed is None:
        raise CrossRepoError(f"Invalid now_utc timestamp: {now_utc!r}")
    return parsed


def _split_front_matter_readonly(path: Path) -> tuple[dict[str, Any], str]:
    """Read YAML frontmatter and body from ``path`` without following symlinks."""
    if os.path.islink(str(path)) or path.is_symlink() or not path.is_file():
        return {}, ""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return {}, ""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            raw_fm = "\n".join(lines[1:idx])
            body = "\n".join(lines[idx + 1 :])
            try:
                loaded = cns_config.yaml_safe_load(raw_fm)
            except yaml.YAMLError:
                return {}, body
            if isinstance(loaded, dict):
                return {str(k): v for k, v in loaded.items()}, body
            return {}, body
    return {}, text


def _extract_last_history_ts(body: str) -> datetime | None:
    if not body:
        return None
    in_history = False
    latest: datetime | None = None
    for ln in body.splitlines():
        stripped = ln.strip()
        if re.match(r"^##\s+History\s*$", stripped, re.IGNORECASE):
            in_history = True
            continue
        if in_history and re.match(r"^#{1,2}\s+", stripped):
            break
        if not in_history:
            continue
        m = _HISTORY_STAMP_RE.match(ln)
        if not m:
            continue
        day_s = m.group(1)
        hh = int(m.group(2) or 0)
        mm = int(m.group(3) or 0)
        ss = int(m.group(4) or 0)
        tz_tok = (m.group(5) or "ET").upper()
        try:
            naive = datetime.strptime(f"{day_s} {hh:02d}:{mm:02d}:{ss:02d}", "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        if tz_tok in ("UTC", "Z"):
            dt = naive.replace(tzinfo=timezone.utc)
        else:
            dt = naive.replace(tzinfo=ET_ZONE).astimezone(timezone.utc)
        if latest is None or dt > latest:
            latest = dt
    return latest


def _extract_local_blocked_since(
    card_meta: Mapping[str, Any] | None,
    *,
    body: str = "",
    card_path: Path | None = None,
) -> datetime | None:
    if isinstance(card_meta, Mapping):
        for key in ("blocked_since", "cross_repo_blocked_since"):
            dt = _parse_timestamp_utc(card_meta.get(key))
            if dt is not None:
                return dt
        hist_dt = _extract_last_history_ts(body)
        if hist_dt is not None:
            return hist_dt
        for key in ("updated", "started", "claimed_at", "created"):
            dt = _parse_timestamp_utc(card_meta.get(key))
            if dt is not None:
                return dt
    if card_path is not None and not card_path.is_symlink() and card_path.is_file():
        try:
            return datetime.fromtimestamp(card_path.stat().st_mtime, tz=timezone.utc)
        except OSError:
            pass
    return None


def _epic_id_for_dir(ep_dir: Path) -> str:
    ep_md = cns_config.resolve_epic_meta_dir(ep_dir) / "EPIC.md"
    if ep_md.is_file() and not ep_md.is_symlink():
        fm, _ = _split_front_matter_readonly(ep_md)
        raw_id = fm.get("id")
        if isinstance(raw_id, str) and raw_id.strip():
            return raw_id.strip()
    try:
        disp = cns_config.epic_display_name(ep_dir)
        if disp:
            return disp
    except Exception:  # noqa: BLE001
        pass
    m = _EPIC_ID_PREFIX_RE.match(ep_dir.name)
    return m.group(1) if m else ep_dir.name


def _discover_epic_dirs_readonly(repo_root: Path) -> list[Path]:
    """Discover epic directories inside ``repo_root`` strictly read-only without following symlinks."""
    root_res = repo_root.resolve()
    found: list[Path] = []
    seen: set[Path] = set()
    skip_dirs = set(cns_privacy._SCAN_SKIP_DIRS)

    def _register(cand: Path) -> None:
        if os.path.islink(str(cand)) or cand.is_symlink():
            return
        try:
            res = cand.resolve()
        except OSError:
            return
        if not res.is_relative_to(root_res):
            return
        work_dir = cns_config.resolve_epic_meta_dir(res) / "work"
        if work_dir.is_symlink() or not work_dir.is_dir():
            return
        if res not in seen:
            seen.add(res)
            found.append(res)

    def _walk(base: Path, *, allow_hidden_roots: bool = False) -> None:
        if os.path.islink(str(base)) or base.is_symlink() or not base.is_dir():
            return
        try:
            if not base.resolve().is_relative_to(root_res):
                return
        except OSError:
            return
        for dirpath, dirnames, _filenames in os.walk(base, followlinks=False):
            cur = Path(dirpath)
            if cur != root_res and (cur / ".git").exists():
                dirnames[:] = []
                continue
            if any((cur / m / "work").is_dir() for m in ("_cns", "_eos")):
                _register(cur)
                dirnames[:] = [d for d in sorted(dirnames) if d not in skip_dirs and d not in ("_cns", "_eos")]
                continue
            kept: list[str] = []
            for d in sorted(dirnames):
                if d in skip_dirs:
                    continue
                if d in (".cns-local", ".eos-local") and not allow_hidden_roots:
                    continue
                child = cur / d
                if os.path.islink(str(child)) or child.is_symlink():
                    continue
                kept.append(d)
            dirnames[:] = kept

    _walk(root_res, allow_hidden_roots=False)

    try:
        policy = cns_privacy.load_privacy_policy(root_res)
    except Exception:  # noqa: BLE001
        policy = {"private_storage_root": cns_privacy.DEFAULT_PRIVATE_STORAGE_ROOT}
    priv_root = str(policy.get("private_storage_root") or cns_privacy.DEFAULT_PRIVATE_STORAGE_ROOT)
    for rel_extra in (".cns-local/streams", ".eos-local/streams", priv_root):
        cand_extra = root_res / rel_extra
        if not cand_extra.is_symlink() and cand_extra.is_dir():
            _walk(cand_extra, allow_hidden_roots=True)

    try:
        configured_streams = cns_privacy._load_all_configured_streams(root_res)
    except Exception:  # noqa: BLE001
        configured_streams = []
    for stream in configured_streams:
        for rel_p in cns_privacy._stream_paths(stream, root_res):
            cand_s = root_res / rel_p
            if cand_s.is_symlink():
                continue
            if any((cand_s / m / "work").is_dir() for m in ("_cns", "_eos")):
                _register(cand_s)
            elif cand_s.is_dir():
                _walk(cand_s, allow_hidden_roots=True)

    return sorted(found, key=lambda p: p.as_posix())


def _find_card_in_repo_readonly(
    repo_root: Path,
    epic_id: str,
    card_id: str,
) -> tuple[Path | None, Path | None, dict[str, Any], str]:
    """Locate ``<epic_id>/<card_id>`` inside ``repo_root`` strictly read-only and lock-free."""
    root_res = repo_root.resolve()
    for ep_dir in _discover_epic_dirs_readonly(root_res):
        eid = _epic_id_for_dir(ep_dir)
        if eid != epic_id and ep_dir.name != epic_id and not ep_dir.name.startswith(f"{epic_id}_"):
            continue
        work_dir = cns_config.resolve_epic_meta_dir(ep_dir) / "work"
        if work_dir.is_symlink() or not work_dir.is_dir():
            continue
        direct = work_dir / f"{card_id}.md"
        if direct.is_symlink():
            return ep_dir, direct, {}, "symlink_rejected"
        if direct.is_file():
            try:
                res_card = direct.resolve()
            except OSError:
                return ep_dir, None, {}, "unreadable"
            if not res_card.is_relative_to(ep_dir.resolve()):
                return ep_dir, None, {}, "path_escape"
            fm, _ = _split_front_matter_readonly(direct)
            return ep_dir, res_card, fm, ""

        for cf in sorted(work_dir.glob("*.md")):
            if cf.is_symlink() or not cf.is_file():
                continue
            try:
                res_card = cf.resolve()
            except OSError:
                continue
            if not res_card.is_relative_to(ep_dir.resolve()):
                continue
            fm, _ = _split_front_matter_readonly(cf)
            if str(fm.get("id") or "").strip() == card_id:
                return ep_dir, res_card, fm, ""
    return None, None, {}, "not_found"


def _is_foreign_card_private(
    target_root: Path,
    ep_dir: Path,
    card_path: Path,
    fm: Mapping[str, Any],
) -> bool:
    """Return True if a foreign card is private via metadata, stream, or gitignore."""
    if str(fm.get("visibility") or "").strip().lower() == "private":
        return True
    if bool(fm.get("private", False)):
        return True

    try:
        rel_card = card_path.resolve().relative_to(target_root.resolve()).as_posix()
        rel_ep = ep_dir.resolve().relative_to(target_root.resolve()).as_posix()
    except ValueError:
        return True

    if rel_card.startswith((".eos-local/", "internal/")) or rel_ep.startswith((".eos-local/", "internal/")):
        return True

    try:
        if cns_privacy.is_epic_in_private_stream(target_root, ep_dir):
            return True
    except Exception:  # noqa: BLE001
        return True

    try:
        if cns_privacy.card_matches_private_policy(card_meta=dict(fm), repo_root=target_root):
            return True
    except Exception:  # noqa: BLE001
        return True

    if (target_root / ".git").exists():
        try:
            ignored = cns_privacy._git_check_ignored(target_root, [rel_card, rel_ep])
            if rel_card in ignored or rel_ep in ignored:
                return True
        except Exception:  # noqa: BLE001
            pass

    return False


def _verify_target_repo_trust(target_root: Path) -> tuple[bool, str]:
    """Run read-only security verification on ``target_root``."""
    sym_err = _validate_symlink_free(target_root)
    if sym_err:
        return False, sym_err
    try:
        rep = cns_trust.verify_repo_security(target_root, include_global=False)
    except Exception as exc:  # noqa: BLE001
        return False, f"verify_repo_security error: {exc}"
    try:
        pol = cns_trust.load_local_trust_policy(target_root)
    except Exception:  # noqa: BLE001
        pol = {}
    if not bool(rep.get("ok", False)) or str(rep.get("status") or "") == "critical_failed" or bool(pol.get("untrusted")):
        findings = list(rep.get("critical_findings") or [])
        detail = findings[0] if findings else "untrusted target repository"
        return False, str(detail)
    return True, ""


def _resolve_with_prepared_registry(
    ref: str,
    *,
    reg_info: dict[str, Any],
    verify_trust: bool,
    now_dt: datetime,
    stall_hours: float,
    blocked_since_dt: datetime | None,
    trust_cache: dict[Path, tuple[bool, str]] | None = None,
) -> dict[str, Any]:
    parsed = parse_cross_repo_ref(ref)
    slug = parsed["slug"]
    epic_id = parsed["epic_id"]
    card_id = parsed["card_id"]
    eff_stall = float(stall_hours)
    blocked_hours = (
        max(0.0, (now_dt - blocked_since_dt).total_seconds() / 3600.0)
        if blocked_since_dt is not None
        else None
    )

    def _unreachable(reason: str, *, security_ok: bool = True) -> dict[str, Any]:
        escalate = blocked_hours is not None and blocked_hours >= eff_stall
        return {
            "ref": parsed["raw"],
            "slug": slug,
            "epic_id": epic_id,
            "card_id": card_id,
            "card_uid": parsed["card_uid"],
            "satisfied": False,
            "opaque": False,
            "reachable": False,
            "security_ok": security_ok,
            "foreign_status": None,
            "foreign_title": None,
            "foreign_path": None,
            "escalate_attention": escalate,
            "escalation_kind": "cross_repo_opaque_stall" if escalate else None,
            "blocked_hours": round(blocked_hours, 2) if blocked_hours is not None else None,
            "stall_hours": eff_stall,
            "reason": reason,
        }

    if slug in (reg_info.get("rejected") or {}):
        return _unreachable("registry_entry_rejected", security_ok=False)

    repos_map = reg_info.get("repos") or {}
    if slug not in repos_map:
        if reg_info.get("errors"):
            return _unreachable("registry_unavailable", security_ok=False)
        return _unreachable("unregistered_repo_slug")

    target_root = Path(repos_map[slug])
    sym_err = _validate_symlink_free(target_root)
    if sym_err or not target_root.is_dir():
        return _unreachable("target_repo_unavailable", security_ok=not bool(sym_err))

    if verify_trust:
        if trust_cache is not None and target_root in trust_cache:
            t_ok, _t_detail = trust_cache[target_root]
        else:
            t_ok, _t_detail = _verify_target_repo_trust(target_root)
            if trust_cache is not None:
                trust_cache[target_root] = (t_ok, _t_detail)
        if not t_ok:
            return _unreachable("untrusted_target_repo", security_ok=False)

    ep_dir, card_path, fm, find_err = _find_card_in_repo_readonly(target_root, epic_id, card_id)
    if find_err == "symlink_rejected" or find_err == "path_escape":
        return _unreachable("foreign_card_symlink_rejected", security_ok=False)
    if ep_dir is None or card_path is None:
        return _unreachable("foreign_card_not_found")

    status = str(fm.get("status") or "").strip().lower()
    satisfied = status in CLOSED_SATISFIED_STATUSES
    is_private = _is_foreign_card_private(target_root, ep_dir, card_path, fm)

    if is_private:
        escalate = (not satisfied) and (blocked_hours is not None) and (blocked_hours >= eff_stall)
        return {
            "ref": parsed["raw"],
            "slug": slug,
            "epic_id": epic_id,
            "card_id": card_id,
            "card_uid": parsed["card_uid"],
            "satisfied": satisfied,
            "opaque": True,
            "reachable": True,
            "security_ok": True,
            "foreign_status": None,
            "foreign_title": None,
            "foreign_path": None,
            "escalate_attention": escalate,
            "escalation_kind": "cross_repo_opaque_stall" if escalate else None,
            "blocked_hours": round(blocked_hours, 2) if blocked_hours is not None else None,
            "stall_hours": eff_stall,
            "reason": "opaque_private_satisfied" if satisfied else "opaque_private_dependency",
        }

    try:
        rel_card = card_path.resolve().relative_to(target_root.resolve()).as_posix()
    except ValueError:
        rel_card = None
    raw_title = str(fm.get("title") or "").strip()
    safe_title = cns_security.sanitize_untrusted_text(raw_title) if raw_title else ""

    return {
        "ref": parsed["raw"],
        "slug": slug,
        "epic_id": epic_id,
        "card_id": card_id,
        "card_uid": parsed["card_uid"],
        "satisfied": satisfied,
        "opaque": False,
        "reachable": True,
        "security_ok": True,
        "foreign_status": status or "unknown",
        "foreign_title": safe_title,
        "foreign_path": rel_card,
        "escalate_attention": False,
        "escalation_kind": None,
        "blocked_hours": round(blocked_hours, 2) if blocked_hours is not None else None,
        "stall_hours": eff_stall,
        "reason": "satisfied" if satisfied else f"foreign_status_{status or 'unknown'}",
    }


def resolve_cross_repo_dependency(
    ref: str,
    *,
    local_repo_root: Path | str,
    registry: Mapping[str, Any] | Path | str | None = None,
    verify_trust: bool = True,
    now_utc: datetime | str | float | int | None = None,
    stall_hours: float = DEFAULT_CROSS_REPO_OPAQUE_STALL_HOURS,
    blocked_since: datetime | str | float | int | None = None,
    local_card_meta: Mapping[str, Any] | None = None,
    global_home: Path | None = None,
) -> dict[str, Any]:
    """Resolve one ``depends_on_repo:`` reference strictly read-only and lock-free."""
    _ = Path(local_repo_root).expanduser()
    reg_info = _coerce_registry_input(registry, global_home=global_home)
    now_dt = _parse_now_utc(now_utc)
    blocked_dt = (
        _parse_timestamp_utc(blocked_since)
        if blocked_since is not None
        else _extract_local_blocked_since(local_card_meta)
    )
    return _resolve_with_prepared_registry(
        ref,
        reg_info=reg_info,
        verify_trust=verify_trust,
        now_dt=now_dt,
        stall_hours=stall_hours,
        blocked_since_dt=blocked_dt,
    )


def _coerce_dep_list(val: Any) -> list[str]:
    if val is None:
        return []
    if isinstance(val, str):
        clean = val.strip()
        return [clean] if clean else []
    if isinstance(val, (list, tuple)):
        return [str(x) for x in val if isinstance(x, str) and x]
    return []


def _infer_local_repo_slug(repo_root: Path, reg_info: Mapping[str, Any]) -> str:
    resolved = repo_root.resolve()
    for slug, rpath in (reg_info.get("repos") or {}).items():
        try:
            if Path(rpath).resolve() == resolved:
                return str(slug)
        except OSError:
            continue
    try:
        cfg = cns_config.load_repo_config(repo_root=resolved)
    except Exception:  # noqa: BLE001
        cfg = {}
    if isinstance(cfg, dict):
        for candidate in (
            (cfg.get("cross_repo") or {}).get("slug") if isinstance(cfg.get("cross_repo"), dict) else None,
            (cfg.get("project") or {}).get("slug") if isinstance(cfg.get("project"), dict) else None,
            cfg.get("slug"),
        ):
            if isinstance(candidate, str) and REPO_SLUG_RE.fullmatch(candidate.strip()) and ".." not in candidate:
                return candidate.strip()
    derived = _derive_slug_from_path(resolved)
    return derived or "local-repo"


def _load_repo_card_edges_readonly(
    repo_root: Path,
    *,
    exclude_private: bool = False,
) -> dict[tuple[str, str], dict[str, Any]]:
    """Load ``{(epic_id, card_id): metadata}`` for a repo strictly read-only without locks."""
    root_res = repo_root.resolve()
    cards: dict[tuple[str, str], dict[str, Any]] = {}

    if exclude_private:
        try:
            priv_policy = cns_privacy.load_privacy_policy(root_res)
        except Exception:  # noqa: BLE001
            priv_policy = {}
    else:
        priv_policy = {}

    for ep_dir in _discover_epic_dirs_readonly(root_res):
        if exclude_private:
            try:
                if cns_privacy.is_epic_in_private_stream(root_res, ep_dir):
                    continue
            except Exception:  # noqa: BLE001
                continue
        eid = _epic_id_for_dir(ep_dir)
        work_dir = cns_config.resolve_epic_meta_dir(ep_dir) / "work"
        if work_dir.is_symlink() or not work_dir.is_dir():
            continue
        for cf in sorted(work_dir.glob("*.md")):
            if cf.is_symlink() or not cf.is_file():
                continue
            try:
                cf_res = cf.resolve()
            except OSError:
                continue
            if not cf_res.is_relative_to(ep_dir.resolve()):
                continue
            fm, body = _split_front_matter_readonly(cf)
            if not fm:
                continue
            if exclude_private:
                try:
                    if cns_privacy.card_matches_private_policy(
                        card_meta=fm,
                        policy=priv_policy,
                        repo_root=root_res,
                    ):
                        continue
                except Exception:  # noqa: BLE001
                    continue
            cid = str(fm.get("id") or cf.stem).strip()
            if not cid:
                continue
            cards[(eid, cid)] = {
                "epic_id": eid,
                "card_id": cid,
                "card_uid": f"{eid}/{cid}",
                "status": str(fm.get("status") or "todo").strip().lower(),
                "meta": fm,
                "body": body,
                "path": cf_res,
            }
    return cards


def detect_cross_repo_cycles(
    local_repo_slug: str,
    local_repo_root: Path | str,
    *,
    registry: Mapping[str, Any] | Path | str | None = None,
    max_depth: int = DEFAULT_MAX_CROSS_REPO_DEPTH,
    verify_trust: bool = True,
    global_home: Path | None = None,
) -> dict[str, Any]:
    """Bounded DFS across multi-repo card graphs detecting cycles and depth > 8 overflows."""
    if isinstance(max_depth, bool) or not isinstance(max_depth, int) or max_depth < 1:
        raise CrossRepoError(f"max_depth must be an integer >= 1, got {max_depth!r}")
    eff_max_depth = min(max_depth, DEFAULT_MAX_CROSS_REPO_DEPTH)

    clean_local_slug = str(local_repo_slug or "").strip()
    if not REPO_SLUG_RE.fullmatch(clean_local_slug) or ".." in clean_local_slug or clean_local_slug.endswith("."):
        raise CrossRepoError(f"Invalid local_repo_slug {local_repo_slug!r}")

    local_root = Path(local_repo_root).expanduser()
    sym_err = _validate_symlink_free(local_root)
    if sym_err:
        raise CrossRepoError(f"Invalid local_repo_root: {sym_err}")
    local_root_res = local_root.resolve()

    reg_info = _coerce_registry_input(registry, global_home=global_home)
    effective_repos: dict[str, Path] = dict(reg_info.get("repos") or {})
    effective_repos.setdefault(clean_local_slug, local_root_res)

    repo_cards_cache: dict[str, dict[tuple[str, str], dict[str, Any]]] = {}
    trust_cache: dict[Path, tuple[bool, str]] = {}
    errors: list[str] = []

    def _get_repo_cards(slug: str) -> dict[tuple[str, str], dict[str, Any]] | None:
        if slug in repo_cards_cache:
            return repo_cards_cache[slug]
        if slug not in effective_repos:
            return None
        rpath = effective_repos[slug]
        if verify_trust and slug != clean_local_slug:
            if rpath not in trust_cache:
                trust_cache[rpath] = _verify_target_repo_trust(rpath)
            if not trust_cache[rpath][0]:
                return None
        loaded = _load_repo_card_edges_readonly(rpath, exclude_private=False)
        repo_cards_cache[slug] = loaded
        return loaded

    def _neighbors(node: tuple[str, str, str]) -> list[tuple[str, str, str]]:
        slug, eid, cid = node
        cards = _get_repo_cards(slug)
        if not cards:
            return []
        info = cards.get((eid, cid))
        if info is None:
            return []
        meta = info["meta"]
        out: list[tuple[str, str, str]] = []
        for raw_xref in _coerce_dep_list(meta.get("depends_on_repo")):
            try:
                parsed = parse_cross_repo_ref(raw_xref)
            except CrossRepoError as exc:
                errors.append(f"{slug}:{eid}/{cid}: {exc}")
                continue
            out.append((parsed["slug"], parsed["epic_id"], parsed["card_id"]))
        for raw_dep in _coerce_dep_list(meta.get("depends_on")):
            dep_s = raw_dep.strip()
            if not dep_s:
                continue
            if "/" in dep_s:
                d_ep, d_cid = dep_s.split("/", 1)
                out.append((slug, d_ep.strip(), d_cid.strip()))
            else:
                out.append((slug, eid, dep_s))
        return out

    def _fmt_node(node: tuple[str, str, str]) -> str:
        return f"{node[0]}:{node[1]}/{node[2]}"

    local_cards = _get_repo_cards(clean_local_slug) or {}
    start_nodes = [
        (clean_local_slug, eid, cid)
        for (eid, cid), info in sorted(local_cards.items())
        if _coerce_dep_list(info["meta"].get("depends_on_repo"))
    ]

    cycles: list[dict[str, Any]] = []
    seen_cycle_keys: set[tuple[str, ...]] = set()
    depth_exceeded: list[dict[str, Any]] = []
    seen_depth_keys: set[tuple[str, ...]] = set()
    visited_ever: set[tuple[str, str, str]] = set()

    def _canonical_cycle_key(loop_nodes: list[str]) -> tuple[str, ...]:
        core = loop_nodes[:-1]
        if not core:
            return ()
        min_idx = min(range(len(core)), key=lambda i: core[i])
        return tuple(core[min_idx:] + core[:min_idx])

    def _dfs(
        node: tuple[str, str, str],
        depth: int,
        path: list[tuple[str, str, str]],
        visiting: set[tuple[str, str, str]],
        start_node: tuple[str, str, str],
    ) -> None:
        visited_ever.add(node)
        for nxt in _neighbors(node):
            if nxt in visiting:
                idx = path.index(nxt)
                loop_nodes = [_fmt_node(n) for n in [*path[idx:], nxt]]
                ckey = _canonical_cycle_key(loop_nodes)
                if ckey not in seen_cycle_keys:
                    seen_cycle_keys.add(ckey)
                    cycles.append(
                        {
                            "cycle": loop_nodes,
                            "hops": len(loop_nodes) - 1,
                            "repos": sorted({n[0] for n in path[idx:]}),
                        }
                    )
                continue
            if depth + 1 > eff_max_depth:
                overflow_path = [_fmt_node(n) for n in [*path, nxt]]
                dkey = (_fmt_node(start_node), _fmt_node(nxt))
                if dkey not in seen_depth_keys:
                    seen_depth_keys.add(dkey)
                    depth_exceeded.append(
                        {
                            "start": _fmt_node(start_node),
                            "node": _fmt_node(nxt),
                            "depth": depth + 1,
                            "max_depth": eff_max_depth,
                            "path": overflow_path,
                        }
                    )
                continue
            if nxt in visited_ever and not _neighbors(nxt):
                continue
            visiting.add(nxt)
            path.append(nxt)
            _dfs(nxt, depth + 1, path, visiting, start_node)
            path.pop()
            visiting.remove(nxt)

    for root_node in start_nodes:
        visiting_set = {root_node}
        _dfs(root_node, 0, [root_node], visiting_set, root_node)

    return {
        "ok": len(cycles) == 0 and len(depth_exceeded) == 0 and len(errors) == 0,
        "has_cycles": len(cycles) > 0,
        "cycles": cycles,
        "depth_exceeded": depth_exceeded,
        "max_depth": eff_max_depth,
        "visited_nodes": len(visited_ever),
        "errors": errors,
    }


def evaluate_repo_cross_links(
    repo_root: Path | str,
    *,
    registry: Mapping[str, Any] | Path | str | None = None,
    now_utc: datetime | str | float | int | None = None,
    stall_hours: float = DEFAULT_CROSS_REPO_OPAQUE_STALL_HOURS,
    local_repo_slug: str | None = None,
    verify_trust: bool = True,
    max_depth: int = DEFAULT_MAX_CROSS_REPO_DEPTH,
    exclude_private: bool = False,
    global_home: Path | None = None,
) -> dict[str, Any]:
    """Evaluate all ``depends_on_repo:`` links in ``repo_root`` lock-free and read-only.

    Returns structured summary ``{links, blocked_cards, cycles, opaque_stalls, ok, ...}``.
    Fast-paths to zero foreign reads and zero subprocesses when no local cards
    declare ``depends_on_repo:``.
    """
    local_root = Path(repo_root).expanduser()
    local_cards = _load_repo_card_edges_readonly(local_root, exclude_private=exclude_private)

    cards_with_xrefs = [
        (key, info)
        for key, info in sorted(local_cards.items())
        if "depends_on_repo" in info["meta"] and info["meta"].get("depends_on_repo") not in (None, [], ())
    ]
    if not cards_with_xrefs:
        return {
            "ok": True,
            "has_links": False,
            "links": [],
            "blocked_cards": [],
            "cycles": [],
            "depth_exceeded": [],
            "opaque_stalls": [],
            "errors": [],
            "warnings": [],
            "summary": {
                "total_links": 0,
                "satisfied_links": 0,
                "blocked_cards_count": 0,
                "cycles_count": 0,
                "depth_exceeded_count": 0,
                "opaque_stalls_count": 0,
                "errors_count": 0,
            },
        }

    reg_info = _coerce_registry_input(registry, global_home=global_home)
    eff_slug = local_repo_slug or _infer_local_repo_slug(local_root, reg_info)
    now_dt = _parse_now_utc(now_utc)
    eff_stall = float(stall_hours)
    trust_cache: dict[Path, tuple[bool, str]] = {}

    links: list[dict[str, Any]] = []
    blocked_cards: list[dict[str, Any]] = []
    opaque_stalls: list[dict[str, Any]] = []
    errors: list[str] = list(reg_info.get("errors") or [])
    warnings: list[str] = list(reg_info.get("warnings") or [])

    for (eid, cid), info in cards_with_xrefs:
        meta = info["meta"]
        raw_xref_val = meta.get("depends_on_repo")
        if not isinstance(raw_xref_val, (list, tuple)):
            err_msg = f"{eid}/{cid}: depends_on_repo must be a list of '<slug>:<EPIC_ID>/<CARD_ID>' strings"
            errors.append(err_msg)
            continue

        local_status = info["status"]
        local_closed = local_status in CLOSED_LOCAL_CARD_STATUSES
        blocked_since_dt = _extract_local_blocked_since(
            meta,
            body=info.get("body") or "",
            card_path=info.get("path"),
        )

        unmet_refs: list[str] = []
        opaque_cnt = 0
        unreachable_cnt = 0
        card_escalate = False
        max_blocked_hrs: float | None = None

        for raw_item in raw_xref_val:
            if not isinstance(raw_item, str):
                err_msg = f"{eid}/{cid}: invalid depends_on_repo entry {raw_item!r} (expected string)"
                errors.append(err_msg)
                unmet_refs.append(str(raw_item))
                continue
            try:
                res = _resolve_with_prepared_registry(
                    raw_item,
                    reg_info=reg_info,
                    verify_trust=verify_trust,
                    now_dt=now_dt,
                    stall_hours=eff_stall,
                    blocked_since_dt=blocked_since_dt,
                    trust_cache=trust_cache,
                )
            except CrossRepoError as exc:
                errors.append(f"{eid}/{cid}: {exc}")
                links.append(
                    {
                        "local_epic_id": eid,
                        "local_card_id": cid,
                        "local_card_uid": f"{eid}/{cid}",
                        "local_status": local_status,
                        "ref": raw_item,
                        "satisfied": False,
                        "opaque": False,
                        "reachable": False,
                        "security_ok": False,
                        "foreign_status": None,
                        "foreign_title": None,
                        "foreign_path": None,
                        "escalate_attention": False,
                        "escalation_kind": None,
                        "blocked_hours": None,
                        "stall_hours": eff_stall,
                        "reason": "invalid_cross_repo_ref",
                        "error": str(exc),
                    }
                )
                if not local_closed:
                    unmet_refs.append(raw_item)
                continue

            entry = {
                "local_epic_id": eid,
                "local_card_id": cid,
                "local_card_uid": f"{eid}/{cid}",
                "local_status": local_status,
                **res,
            }
            if local_closed:
                entry["escalate_attention"] = False
                entry["escalation_kind"] = None
            links.append(entry)

            if not local_closed and not entry["satisfied"]:
                unmet_refs.append(raw_item)
                if entry["opaque"]:
                    opaque_cnt += 1
                if not entry["reachable"]:
                    unreachable_cnt += 1
                if entry.get("blocked_hours") is not None:
                    bh = float(entry["blocked_hours"])
                    max_blocked_hrs = bh if max_blocked_hrs is None else max(max_blocked_hrs, bh)
                if entry["escalate_attention"]:
                    card_escalate = True
                    opaque_stalls.append(
                        {
                            "kind": "cross_repo_opaque_stall",
                            "epic_id": eid,
                            "card_id": cid,
                            "card_uid": f"{eid}/{cid}",
                            "ref": raw_item,
                            "target_slug": entry["slug"],
                            "opaque": bool(entry["opaque"]),
                            "reachable": bool(entry["reachable"]),
                            "blocked_hours": entry["blocked_hours"],
                            "stall_hours": eff_stall,
                            "reason": entry["reason"],
                            "summary": (
                                f"{eid}/{cid} blocked on "
                                f"{'opaque private' if entry['opaque'] else 'unreachable'} "
                                f"cross-repo dependency {raw_item} for {entry['blocked_hours']}h "
                                f"(>= {eff_stall}h)"
                            ),
                        }
                    )

        if not local_closed and unmet_refs:
            blocked_cards.append(
                {
                    "epic_id": eid,
                    "card_id": cid,
                    "card_uid": f"{eid}/{cid}",
                    "status": local_status,
                    "unmet_refs": unmet_refs,
                    "opaque_count": opaque_cnt,
                    "unreachable_count": unreachable_cnt,
                    "escalate_attention": card_escalate,
                    "blocked_hours": max_blocked_hrs,
                }
            )

    cycle_rep = detect_cross_repo_cycles(
        eff_slug,
        local_root,
        registry=reg_info,
        max_depth=max_depth,
        verify_trust=verify_trust,
        global_home=global_home,
    )
    cycles = list(cycle_rep.get("cycles") or [])
    depth_exceeded = list(cycle_rep.get("depth_exceeded") or [])
    for c_err in cycle_rep.get("errors") or []:
        if c_err not in errors:
            errors.append(c_err)

    satisfied_count = sum(1 for ln in links if ln.get("satisfied"))
    ok = not cycles and not depth_exceeded and not opaque_stalls and not errors

    return {
        "ok": ok,
        "has_links": bool(links) or bool(errors),
        "links": links,
        "blocked_cards": blocked_cards,
        "cycles": cycles,
        "depth_exceeded": depth_exceeded,
        "opaque_stalls": opaque_stalls,
        "errors": errors,
        "warnings": warnings,
        "summary": {
            "total_links": len(links),
            "satisfied_links": satisfied_count,
            "blocked_cards_count": len(blocked_cards),
            "cycles_count": len(cycles),
            "depth_exceeded_count": len(depth_exceeded),
            "opaque_stalls_count": len(opaque_stalls),
            "errors_count": len(errors),
        },
    }


ALLOWED_RELATED_REPO_ACCESS_MODES: frozenset[str] = frozenset(
    {"read_only", "read_only_reference"}
)
_DISALLOWED_PUBLIC_RELATED_REPO_KEYS: frozenset[str] = frozenset(
    {"local_path", "path", "repo_root", "root", "checkout_path", "fs_path"}
)
_WINDOWS_DRIVE_PATH_RE = re.compile(r"(?:^|\s)[A-Za-z]:[/\\]")
_TILDE_PATH_RE = re.compile(r"(?:^|\s)~(?:[/\\]|$)")
_PARENT_TRAVERSAL_RE = re.compile(r"(?:^|[/\\])\.\.(?:[/\\]|$)")
_HTTPS_URL_RE = re.compile(r"^https://[^\s@/?#]+(?:/[^\s]*)?$", re.IGNORECASE)


def _detect_raw_local_path_reason(value: str, *, strict_path_like: bool = False) -> str | None:
    """Detect raw local filesystem paths, traversal, tilde, or file:// URIs in config values."""
    if not isinstance(value, str):
        return None
    s = value.strip()
    if not s:
        return None
    if "\x00" in s:
        return "NUL byte disallowed"
    if cns_secret_patterns.LOCAL_HOME_PATH_PATTERN.search(s):
        return "local user home path disallowed (use slug resolved via ~/.eos/repos.json)"
    if "file://" in s.lower():
        return "file:// URI disallowed"
    if _WINDOWS_DRIVE_PATH_RE.search(s):
        return "Windows drive path disallowed"
    if _TILDE_PATH_RE.search(s):
        return "tilde home path (~) disallowed"
    if s == ".." or _PARENT_TRAVERSAL_RE.search(s) or ".." in Path(s).parts:
        return "parent-directory traversal (..) disallowed"
    if strict_path_like:
        if s.startswith(("/", "\\")):
            return "absolute filesystem path disallowed"
        if "\\" in s:
            return "backslash filesystem path disallowed"
    return None


def _find_tracked_repo_config_path(repo_root: Path) -> Path | None:
    for rel in ("eos/cns_repo_config.yaml", "framework/cns_repo_config.yaml"):
        cand = repo_root / rel
        if cand.is_symlink() or cand.exists():
            return cand
    return None


def _coerce_related_repo_items(raw_section: Any) -> tuple[list[tuple[str | None, Any]], str | None]:
    """Normalize ``related_repos`` list or mapping into ``[(slug_hint, entry)]``."""
    if raw_section is None:
        return [], None
    if isinstance(raw_section, list):
        return [(None, item) for item in raw_section], None
    if isinstance(raw_section, Mapping):
        items: list[tuple[str | None, Any]] = []
        for k, v in raw_section.items():
            items.append((str(k).strip(), v))
        return items, None
    return [], f"related_repos must be a list or mapping, got {type(raw_section).__name__}"


def _read_yaml_mapping_or_list_readonly(
    path: Path,
    *,
    repo_root: Path,
) -> tuple[Any, str | None]:
    """Read YAML safely without following symlinks or escaping ``repo_root``."""
    if os.path.islink(str(path)) or path.is_symlink():
        return None, f"Refusing symlinked config file {path}"
    sym_err = _validate_symlink_free(path)
    if sym_err:
        return None, f"{path}: {sym_err}"
    try:
        resolved = path.resolve()
        root_resolved = repo_root.resolve()
    except OSError as exc:
        return None, f"Unable to resolve {path}: {exc}"
    if not resolved.is_relative_to(root_resolved):
        return None, f"Refusing config path outside repository root: {path}"
    if not resolved.is_file():
        return None, None
    try:
        raw_text = resolved.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"Failed to read {path}: {exc}"
    if not raw_text.strip():
        return {}, None
    try:
        loaded = cns_config.yaml_safe_load(raw_text)
    except yaml.YAMLError as exc:
        return None, f"Invalid YAML in {path}: {exc}"
    return loaded, None


def _normalize_and_validate_related_entry(
    raw_entry: Any,
    *,
    slug_hint: str | None,
    source_kind: str,
    source_rel: str,
    is_public: bool,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Validate one related_repos entry and return ``(normalized_entry, findings)``."""
    findings: list[dict[str, Any]] = []

    def _add_finding(
        severity: str,
        code: str,
        field: str,
        message: str,
        *,
        slug_val: str = "",
        privacy: bool = False,
    ) -> None:
        findings.append(
            {
                "severity": severity,
                "code": code,
                "field": field,
                "slug": slug_val or None,
                "source": source_rel,
                "privacy": privacy,
                "message": message,
            }
        )

    if not isinstance(raw_entry, Mapping):
        _add_finding(
            "error",
            "invalid_entry_type",
            "related_repos",
            f"related_repos entry in {source_rel} must be a mapping, got {type(raw_entry).__name__}",
        )
        return None, findings

    raw_slug = raw_entry.get("slug")
    if raw_slug is None and slug_hint is not None:
        raw_slug = slug_hint
    slug_str = str(raw_slug).strip() if isinstance(raw_slug, str) else ""

    if is_public:
        for bad_key in sorted(_DISALLOWED_PUBLIC_RELATED_REPO_KEYS):
            if bad_key in raw_entry and raw_entry.get(bad_key) not in (None, ""):
                _add_finding(
                    "error",
                    "raw_local_path_forbidden",
                    bad_key,
                    f"Public config {source_rel} must not contain local path field {bad_key!r} (PRIV-06); resolve via slug in ~/.eos/repos.json",
                    slug_val=slug_str,
                    privacy=True,
                )

    slug_valid = True
    if not slug_str:
        slug_valid = False
        _add_finding(
            "error",
            "missing_slug",
            "slug",
            f"related_repos entry in {source_rel} is missing required 'slug'",
        )
    else:
        path_reason = _detect_raw_local_path_reason(slug_str, strict_path_like=True)
        if path_reason:
            slug_valid = False
            _add_finding(
                "error",
                "raw_local_path_in_slug",
                "slug",
                f"Invalid slug {slug_str!r} in {source_rel}: {path_reason}",
                slug_val=slug_str,
                privacy=is_public,
            )
        elif (
            _has_control_or_whitespace(slug_str)
            or not REPO_SLUG_RE.fullmatch(slug_str)
            or ".." in slug_str
            or slug_str.endswith(".")
        ):
            slug_valid = False
            _add_finding(
                "error",
                "invalid_slug",
                "slug",
                f"Invalid repository slug {slug_str!r} in {source_rel} (expected {REPO_SLUG_RE.pattern})",
                slug_val=slug_str,
            )

    raw_purpose = raw_entry.get("purpose")
    purpose_str = raw_purpose.strip() if isinstance(raw_purpose, str) else ""
    if not purpose_str:
        _add_finding(
            "error",
            "missing_purpose",
            "purpose",
            f"related_repos[{slug_str or '?'}] in {source_rel} is missing required plain-English 'purpose'",
            slug_val=slug_str,
        )
    elif is_public:
        p_reason = _detect_raw_local_path_reason(purpose_str, strict_path_like=False)
        if p_reason:
            _add_finding(
                "error",
                "raw_local_path_in_purpose",
                "purpose",
                f"related_repos[{slug_str or '?'}].purpose in {source_rel}: {p_reason}",
                slug_val=slug_str,
                privacy=True,
            )

    raw_access = raw_entry.get("access")
    if raw_access is None or (isinstance(raw_access, str) and not raw_access.strip()):
        access_str = "read_only"
    elif isinstance(raw_access, str):
        access_str = raw_access.strip()
    else:
        access_str = str(raw_access).strip()

    if access_str not in ALLOWED_RELATED_REPO_ACCESS_MODES:
        _add_finding(
            "error",
            "disallowed_access_mode",
            "access",
            (
                f"related_repos[{slug_str or '?'}].access={access_str!r} in {source_rel} is disallowed; "
                f"only {sorted(ALLOWED_RELATED_REPO_ACCESS_MODES)} allowed (no-changes-outside-your-repo)"
            ),
            slug_val=slug_str,
        )

    raw_url = raw_entry.get("repo_url")
    repo_url: str | None = None
    if raw_url not in (None, ""):
        if not isinstance(raw_url, str):
            _add_finding(
                "error",
                "invalid_repo_url",
                "repo_url",
                f"related_repos[{slug_str or '?'}].repo_url must be a string",
                slug_val=slug_str,
            )
        else:
            url_cand = raw_url.strip()
            url_path_reason = _detect_raw_local_path_reason(url_cand, strict_path_like=True)
            if url_path_reason:
                _add_finding(
                    "error",
                    "raw_local_path_in_repo_url",
                    "repo_url",
                    f"related_repos[{slug_str or '?'}].repo_url in {source_rel}: {url_path_reason}",
                    slug_val=slug_str,
                    privacy=is_public,
                )
            elif not _HTTPS_URL_RE.fullmatch(url_cand) or "@" in url_cand.split("://", 1)[-1].split("/", 1)[0]:
                _add_finding(
                    "error",
                    "unsafe_repo_url",
                    "repo_url",
                    f"related_repos[{slug_str or '?'}].repo_url must be a credential-free https:// URL (got {url_cand!r})",
                    slug_val=slug_str,
                )
            else:
                repo_url = url_cand

    raw_pkg = raw_entry.get("package")
    package: str | None = None
    if raw_pkg not in (None, ""):
        if isinstance(raw_pkg, str):
            pkg_s = raw_pkg.strip()
            pkg_reason = _detect_raw_local_path_reason(pkg_s, strict_path_like=True)
            if pkg_reason and is_public:
                _add_finding(
                    "error",
                    "raw_local_path_in_package",
                    "package",
                    f"related_repos[{slug_str or '?'}].package in {source_rel}: {pkg_reason}",
                    slug_val=slug_str,
                    privacy=True,
                )
            else:
                package = pkg_s
        else:
            _add_finding(
                "error",
                "invalid_package",
                "package",
                f"related_repos[{slug_str or '?'}].package must be a string",
                slug_val=slug_str,
            )

    raw_entrypoints = raw_entry.get("reuse_entrypoints")
    reuse_entrypoints: list[str] = []
    if raw_entrypoints is not None:
        if isinstance(raw_entrypoints, str):
            ep_items: list[Any] = [raw_entrypoints]
        elif isinstance(raw_entrypoints, (list, tuple)):
            ep_items = list(raw_entrypoints)
        else:
            ep_items = []
            _add_finding(
                "error",
                "invalid_reuse_entrypoints",
                "reuse_entrypoints",
                f"related_repos[{slug_str or '?'}].reuse_entrypoints must be a list of strings",
                slug_val=slug_str,
            )
        for ep_item in ep_items:
            if not isinstance(ep_item, str) or not ep_item.strip():
                _add_finding(
                    "error",
                    "invalid_reuse_entrypoint_item",
                    "reuse_entrypoints",
                    f"related_repos[{slug_str or '?'}].reuse_entrypoints items must be non-empty strings",
                    slug_val=slug_str,
                )
                continue
            ep_s = ep_item.strip()
            ep_reason = _detect_raw_local_path_reason(ep_s, strict_path_like=True)
            if ep_reason:
                _add_finding(
                    "error",
                    "raw_local_path_in_entrypoint",
                    "reuse_entrypoints",
                    f"related_repos[{slug_str or '?'}].reuse_entrypoints item {ep_s!r} in {source_rel}: {ep_reason}",
                    slug_val=slug_str,
                    privacy=is_public,
                )
                continue
            reuse_entrypoints.append(cns_security.sanitize_untrusted_text(ep_s))

    raw_notes = raw_entry.get("integration_notes")
    integration_notes: str | None = None
    if raw_notes not in (None, ""):
        if isinstance(raw_notes, str):
            notes_s = raw_notes.strip()
            if is_public:
                n_reason = _detect_raw_local_path_reason(notes_s, strict_path_like=False)
                if n_reason:
                    _add_finding(
                        "error",
                        "raw_local_path_in_notes",
                        "integration_notes",
                        f"related_repos[{slug_str or '?'}].integration_notes in {source_rel}: {n_reason}",
                        slug_val=slug_str,
                        privacy=True,
                    )
            integration_notes = cns_security.sanitize_untrusted_text(notes_s)
        else:
            _add_finding(
                "error",
                "invalid_integration_notes",
                "integration_notes",
                f"related_repos[{slug_str or '?'}].integration_notes must be a string",
                slug_val=slug_str,
            )

    def _opt_str_field(key: str) -> str | None:
        val = raw_entry.get(key)
        if val in (None, ""):
            return None
        return cns_security.sanitize_untrusted_text(str(val).strip())

    has_errors = any(f["severity"] == "error" for f in findings)
    entry_out = {
        "slug": slug_str,
        "slug_valid": slug_valid,
        "valid": not has_errors,
        "source": source_kind,
        "source_path": source_rel,
        "private": not is_public,
        "repo_url": repo_url,
        "package": package,
        "purpose": cns_security.sanitize_untrusted_text(purpose_str) if purpose_str else "",
        "access": access_str,
        "reuse_entrypoints": reuse_entrypoints,
        "integration_notes": integration_notes,
        "version_pin": _opt_str_field("version_pin"),
        "min_version": _opt_str_field("min_version"),
        "local_checkout_available": False,
        "local_path": None,
        "security_verified": None,
        "security_detail": None,
        "warnings": [],
        "errors": [f["message"] for f in findings if f["severity"] == "error"],
    }
    return entry_out, findings


def validate_related_repos_config(repo_root: Path | str) -> list[dict[str, Any]]:
    """Validate tracked ``eos/cns_repo_config.yaml`` ``related_repos`` entries for PRIV-06 & schema safety.

    Flags raw local home/filesystem paths, ``..``, ``~``, Windows paths, ``file://`` URIs,
    invalid slugs, missing ``purpose``, and non-read-only ``access`` modes.
    """
    root = Path(repo_root).expanduser()
    sym_err = _validate_symlink_free(root)
    if sym_err:
        return [
            {
                "severity": "error",
                "code": "symlink_repo_root",
                "field": "repo_root",
                "slug": None,
                "source": str(root),
                "privacy": True,
                "message": sym_err,
            }
        ]
    root_res = root.resolve()
    cfg_path = _find_tracked_repo_config_path(root_res)
    if cfg_path is None:
        return []
    try:
        rel_cfg = cfg_path.relative_to(root_res).as_posix()
    except ValueError:
        rel_cfg = str(cfg_path)

    loaded, read_err = _read_yaml_mapping_or_list_readonly(cfg_path, repo_root=root_res)
    if read_err:
        return [
            {
                "severity": "error",
                "code": "config_read_error",
                "field": "related_repos",
                "slug": None,
                "source": rel_cfg,
                "privacy": False,
                "message": read_err,
            }
        ]
    if not isinstance(loaded, Mapping) or "related_repos" not in loaded:
        return []

    items, container_err = _coerce_related_repo_items(loaded.get("related_repos"))
    if container_err:
        return [
            {
                "severity": "error",
                "code": "invalid_related_repos_container",
                "field": "related_repos",
                "slug": None,
                "source": rel_cfg,
                "privacy": False,
                "message": container_err,
            }
        ]

    findings: list[dict[str, Any]] = []
    seen_slugs: set[str] = set()
    for slug_hint, raw_item in items:
        entry_out, entry_findings = _normalize_and_validate_related_entry(
            raw_item,
            slug_hint=slug_hint,
            source_kind="tracked",
            source_rel=rel_cfg,
            is_public=True,
        )
        findings.extend(entry_findings)
        if entry_out and entry_out["slug"]:
            s_val = entry_out["slug"]
            if s_val in seen_slugs:
                findings.append(
                    {
                        "severity": "warning",
                        "code": "duplicate_slug",
                        "field": "slug",
                        "slug": s_val,
                        "source": rel_cfg,
                        "privacy": False,
                        "message": f"Duplicate related_repos slug {s_val!r} in {rel_cfg}",
                    }
                )
            seen_slugs.add(s_val)
    return findings


def load_related_repos_catalog(
    repo_root: Path | str,
    *,
    include_local: bool = True,
    exclude_private: bool = False,
    registry: Mapping[str, Any] | Path | str | None = None,
    global_home: Path | None = None,
    verify_trust: bool = True,
) -> dict[str, Any]:
    """Load and safely resolve tracked + optional private ``related_repos`` catalog.

    - Tracked entries come from ``eos/cns_repo_config.yaml`` (or ``framework/cns_repo_config.yaml``).
    - Private sibling entries come from gitignored ``.eos-local/related_repos.yaml`` ONLY when
      ``include_local=True`` and ``exclude_private=False``.
    - Slugs resolve locally via ``~/.eos/repos.json`` / ``~/.eos/portfolio.yaml`` and verify
      target integrity via ``cns_trust.verify_repo_security()``.
    - ``local_path`` is strictly ``None`` whenever ``exclude_private=True`` or security fails.
    """
    root = Path(repo_root).expanduser()
    sym_err = _validate_symlink_free(root)
    if sym_err:
        return {
            "ok": False,
            "entries": [],
            "privacy_warnings": [sym_err],
            "errors": [sym_err],
            "warnings": [],
            "sources": [],
            "registry_sources": [],
        }
    root_res = root.resolve()

    entries: list[dict[str, Any]] = []
    privacy_warnings: list[str] = []
    errors: list[str] = []
    warnings: list[str] = []
    sources: list[str] = []

    def _collect_from_items(
        items: list[tuple[str | None, Any]],
        *,
        source_kind: str,
        source_rel: str,
        is_public: bool,
    ) -> None:
        for slug_hint, raw_item in items:
            entry_out, item_findings = _normalize_and_validate_related_entry(
                raw_item,
                slug_hint=slug_hint,
                source_kind=source_kind,
                source_rel=source_rel,
                is_public=is_public,
            )
            for f in item_findings:
                msg = f["message"]
                if f.get("privacy"):
                    privacy_warnings.append(msg)
                if f["severity"] == "error":
                    errors.append(msg)
                else:
                    warnings.append(msg)
            if entry_out is not None:
                entries.append(entry_out)

    cfg_path = _find_tracked_repo_config_path(root_res)
    if cfg_path is not None:
        try:
            rel_cfg = cfg_path.relative_to(root_res).as_posix()
        except ValueError:
            rel_cfg = str(cfg_path)
        loaded_cfg, cfg_err = _read_yaml_mapping_or_list_readonly(cfg_path, repo_root=root_res)
        if cfg_err:
            errors.append(cfg_err)
        elif isinstance(loaded_cfg, Mapping) and loaded_cfg.get("related_repos") is not None:
            sources.append(rel_cfg)
            items, container_err = _coerce_related_repo_items(loaded_cfg.get("related_repos"))
            if container_err:
                errors.append(f"{rel_cfg}: {container_err}")
            else:
                _collect_from_items(
                    items,
                    source_kind="tracked",
                    source_rel=rel_cfg,
                    is_public=True,
                )

    if include_local and not exclude_private:
        for rel_local in (".cns-local/related_repos.yaml", ".cns-local/related_repos.yml", ".eos-local/related_repos.yaml", ".eos-local/related_repos.yml"):
            local_path_file = root_res / rel_local
            if not (local_path_file.is_symlink() or local_path_file.exists()):
                continue
            loaded_local, local_err = _read_yaml_mapping_or_list_readonly(
                local_path_file, repo_root=root_res
            )
            if local_err:
                errors.append(local_err)
                break
            sources.append(rel_local)
            raw_local_section = (
                loaded_local.get("related_repos")
                if isinstance(loaded_local, Mapping) and "related_repos" in loaded_local
                else loaded_local
            )
            if raw_local_section is not None:
                items, container_err = _coerce_related_repo_items(raw_local_section)
                if container_err:
                    errors.append(f"{rel_local}: {container_err}")
                else:
                    _collect_from_items(
                        items,
                        source_kind="local_private",
                        source_rel=rel_local,
                        is_public=False,
                    )
            break

    reg_info = _coerce_registry_input(registry, global_home=global_home)
    if not exclude_private:
        for w in reg_info.get("warnings") or []:
            warnings.append(str(w))
    for e in reg_info.get("errors") or []:
        errors.append(str(e))

    repos_map = reg_info.get("repos") or {}
    rejected_map = reg_info.get("rejected") or {}
    trust_cache: dict[Path, tuple[bool, str]] = {}

    for entry in entries:
        slug = entry["slug"]
        if not entry["slug_valid"] or not slug:
            continue
        if slug in rejected_map:
            reason = str(rejected_map[slug])
            entry["security_verified"] = False
            entry["security_detail"] = reason
            entry["warnings"].append(reason)
            warnings.append(reason)
            continue
        if slug not in repos_map:
            continue

        target_root = Path(repos_map[slug])
        t_sym_err = _validate_symlink_free(target_root)
        if t_sym_err or not target_root.is_dir():
            detail = t_sym_err or f"{slug}: checkout directory does not exist"
            entry["security_verified"] = False
            entry["security_detail"] = detail
            entry["warnings"].append(detail)
            warnings.append(detail)
            continue

        entry["local_checkout_available"] = True
        if verify_trust:
            if target_root in trust_cache:
                t_ok, t_detail = trust_cache[target_root]
            else:
                t_ok, t_detail = _verify_target_repo_trust(target_root)
                trust_cache[target_root] = (t_ok, t_detail)
            entry["security_verified"] = t_ok
            if not t_ok:
                clean_detail = cns_security.sanitize_untrusted_text(t_detail) if t_detail else "security check failed"
                entry["security_detail"] = clean_detail
                msg = f"Related repo {slug!r} failed security verification: {clean_detail}"
                entry["errors"].append(msg)
                entry["valid"] = False
                errors.append(msg)
                continue

        if not exclude_private:
            entry["local_path"] = str(target_root)

    return {
        "ok": len(errors) == 0,
        "entries": entries,
        "privacy_warnings": privacy_warnings,
        "errors": errors,
        "warnings": warnings,
        "sources": sources,
        "registry_sources": [] if exclude_private else list(reg_info.get("sources") or []),
    }


def format_related_repos_brief_section(
    repo_root: Path | str,
    *,
    include_local: bool = True,
    exclude_private: bool = False,
    registry: Mapping[str, Any] | Path | str | None = None,
    global_home: Path | None = None,
    verify_trust: bool = True,
) -> str:
    """Format a compact Markdown section of ``related_repos`` for embedding in ``epic.py brief``."""
    catalog = load_related_repos_catalog(
        repo_root,
        include_local=include_local and not exclude_private,
        exclude_private=exclude_private,
        registry=registry,
        global_home=global_home,
        verify_trust=verify_trust,
    )
    entries = catalog.get("entries") or []
    priv_warnings = catalog.get("privacy_warnings") or []
    errors = catalog.get("errors") or []
    if not entries and not priv_warnings and not errors:
        return ""

    def _redact(txt: str) -> str:
        if exclude_private:
            return cns_secret_patterns.LOCAL_HOME_PATH_PATTERN.sub("[REDACTED_HOME]/", txt)
        return txt

    lines: list[str] = ["## Related Repos & External Code (Read-Only Reference)", ""]
    for entry in entries:
        raw_slug = entry.get("slug") or "<invalid-slug>"
        slug = _redact(str(raw_slug))
        access = entry.get("access") or "read_only"
        badges: list[str] = [f"`{access}`"]
        if entry.get("private"):
            badges.append("`private-local`")
        if not entry.get("valid", True):
            badges.append("`INVALID`")
        meta_bits: list[str] = []
        if entry.get("package"):
            meta_bits.append(f"package: `{_redact(str(entry['package']))}`")
        if entry.get("version_pin"):
            meta_bits.append(f"pin: `{entry['version_pin']}`")
        elif entry.get("min_version"):
            meta_bits.append(f"min: `{entry['min_version']}`")
        if entry.get("repo_url"):
            meta_bits.append(f"url: {_redact(str(entry['repo_url']))}")

        purpose = _redact(str(entry.get("purpose") or "(missing purpose)"))
        header = f"- **`{slug}`** ({', '.join(badges)}): {purpose}"
        if meta_bits:
            header += f" [{'; '.join(meta_bits)}]"
        lines.append(header)

        entrypoints = entry.get("reuse_entrypoints") or []
        if entrypoints:
            ep_str = ", ".join(f"`{_redact(str(ep))}`" for ep in entrypoints)
            lines.append(f"  - Reuse entrypoints: {ep_str}")
        if entry.get("integration_notes"):
            lines.append(f"  - Integration notes: {_redact(str(entry['integration_notes']))}")
        if entry.get("local_checkout_available"):
            sec_tag = (
                "security verified"
                if entry.get("security_verified") is True
                else "security FAILED"
                if entry.get("security_verified") is False
                else "trust unchecked"
            )
            if not exclude_private and entry.get("local_path"):
                lines.append(f"  - Local checkout ({sec_tag}): `{entry['local_path']}`")
            else:
                lines.append(f"  - Local checkout: available ({sec_tag})")
        else:
            lines.append("  - Local checkout: not registered in local `~/.eos/repos.json`")

    if priv_warnings or errors:
        lines.append("")
        for pw in priv_warnings:
            clean_pw = cns_security.sanitize_untrusted_text(str(pw))
            if exclude_private:
                clean_pw = cns_secret_patterns.LOCAL_HOME_PATH_PATTERN.sub("[REDACTED_HOME]/", clean_pw)
            lines.append(f"- **Privacy warning:** {clean_pw}")
        for err in errors:
            if err not in priv_warnings:
                clean_err = cns_security.sanitize_untrusted_text(str(err))
                if exclude_private:
                    clean_err = cns_secret_patterns.LOCAL_HOME_PATH_PATTERN.sub("[REDACTED_HOME]/", clean_err)
                lines.append(f"- **Error:** {clean_err}")

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "ALLOWED_RELATED_REPO_ACCESS_MODES",
    "CLOSED_LOCAL_CARD_STATUSES",
    "CLOSED_SATISFIED_STATUSES",
    "CROSS_REPO_REF_RE",
    "CrossRepoError",
    "DEFAULT_CROSS_REPO_OPAQUE_STALL_HOURS",
    "DEFAULT_MAX_CROSS_REPO_DEPTH",
    "REPO_SLUG_RE",
    "detect_cross_repo_cycles",
    "evaluate_repo_cross_links",
    "format_related_repos_brief_section",
    "load_related_repos_catalog",
    "load_user_repo_registry",
    "parse_cross_repo_ref",
    "resolve_cross_repo_dependency",
    "validate_related_repos_config",
]
