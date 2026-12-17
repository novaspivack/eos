"""Read-only Post-Upgrade Doctor, Hygiene Auditor, and Per-Machine Upgrade Notice for EOS.

Pure Python 3.10+ stdlib + sibling EOS modules (zero third-party runtime dependencies).
Inspects a repository after an EOS install, ``--upgrade``, or ``git pull`` and surfaces
actionable migration & hygiene items without mutating repository files unless the user
explicitly passes opt-in remediation flags (``--fix-gitignore``, ``--clean-junk``).

Universal per-machine watermark:
  ``.eos-local/last_seen_eos_version.json`` (gitignored, mode ``0o600``) tracks the last
  EOS version acknowledged on *this* machine for *this* repository. Because it is
  gitignored, every teammate/machine automatically receives a crisp 2-line post-upgrade
  notice on their next routine EOS command if actionable drift exists — and clean repos
  silently auto-advance the watermark with zero noise.
"""

from __future__ import annotations

import errno
import inspect
import json
import os
import re
import socket
import stat
import subprocess
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

try:
    from _atomic import atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_text

try:
    import cns_clients
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_clients

try:
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config

try:
    import cns_rules_lint
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_rules_lint

try:
    import cns_finops
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_finops

try:
    import cns_triggers
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_triggers

try:
    import cns_trust
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_trust

try:
    import cns_autopilot_kernel
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_autopilot_kernel

try:
    import cns_board
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_board

try:
    import cns_reflex
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_reflex

try:
    import cns_skills
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_skills

try:
    import cns_worktree
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_worktree

try:
    import cns_gc
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_gc

try:
    import cns_init
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_init

try:
    from cns_version import CNS_VERSION
except ImportError:  # pragma: no cover - package-relative fallback
    from .cns_version import CNS_VERSION


REQUIRED_GITIGNORE_ENTRIES: tuple[str, ...] = (
    ".cns-site/",
    ".cns-chat/",
    ".cns-board/",
    ".cns-local/",
    "**/.cns.lock",
    "cns/cns_local_streams.yaml",
    ".eos-site/",
    ".eos-chat/",
    ".eos-board/",
    ".eos-local/",
    "**/.eos.lock",
    "eos/cns_local_streams.yaml",
)

_CANONICAL_GITIGNORE_GROUPS: tuple[tuple[str, str], ...] = (
    (".cns-site/", ".eos-site/"),
    (".cns-chat/", ".eos-chat/"),
    (".cns-board/", ".eos-board/"),
    (".cns-local/", ".eos-local/"),
    ("**/.cns.lock", "**/.eos.lock"),
    ("cns/cns_local_streams.yaml", "eos/cns_local_streams.yaml"),
)

WATERMARK_FILENAME = "last_seen_eos_version.json"

OPTIONAL_AUTOMATION_TIP = (
    "Optional Automation Tip: Set up a lightweight daily or weekly read-only health check "
    "(recorded in `_cns/AUTOMATIONS.md` if you want it tracked): "
    "`cns doctor && cns check-rules --strict && cns stale --strict` "
    "(add `cns upgrade-check` if you opt into `updates.check_enabled: true`)."
)

# Matches explicit SwarmCNS/EOS version callouts like "SwarmCNS v2.0.0", "EOS v0.4.0"
_EOS_VERSION_REF_RE = re.compile(
    r"\b(?:SwarmCNS|EOS)\b[^\n]{0,28}?\bv?(\d+\.\d+(?:\.\d+)?)\b",
    re.IGNORECASE,
)
# Matches version range tails like "v0.2-v0.4.1" so we compare the HIGHEST version in a range
_RANGE_VERSION_RE = re.compile(r"\bv?(\d+\.\d+(?:\.\d+)?)\b")
# SPDX license identifiers whose trailing version numbers (e.g. Apache-2.0, FSL-1.1-Apache-2.0)
# must not be misread as SwarmCNS/EOS product versions by DOC-02/DOC-03.
_SPDX_LICENSE_TOKEN_RE = re.compile(
    r"\b(?:"
    r"FSL-\d+\.\d+(?:-(?:Apache|AGPL|LGPL|GPL|MPL|EPL|CDDL|BSD|MIT)-\d+\.\d+(?:\.\d+)?(?:-or-later|-only)?)?"
    r"|(?:Apache|AGPL|LGPL|GPL|MPL|EPL|CDDL|BSD|MIT|CC-BY(?:-[A-Z]{2})*|CC0|OFL|BSL)-\d+\.\d+(?:\.\d+)?(?:-or-later|-only)?"
    r")\b",
    re.IGNORECASE,
)
# Intentional historical continuity / upgrade prose lines that should NOT trigger false DOC-02/DOC-03 drift
_HISTORICAL_EOS_REF_RE = re.compile(
    r"(?:"
    r"\bformerly\s+(?:named\s+)?EOS\b"
    r"|\bupgraded\s+from\s+(?:EOS\s+)?v?(?:0|1)\b"
    r"|\bmigrated\s+from\s+(?:EOS\s+)?v?(?:0|1)\b"
    r"|\brebranded\s+from\s+(?:EOS\b|v?(?:0|1)\b)"
    r"|\bprior\s+to\s+(?:SwarmCNS|EOS)?\s*v?2\b"
    r"|\bthrough\s+`?v?(?:0|1)\.[0-9.]+"
    r"|\blegacy\s+(?:EOS\s+)?<=?\s*v?(?:0|1)\b"
    r"|\b(?:EOS|SwarmCNS)\s*\(?\s*<=\s*v?(?:0|1)\b"
    r"|\breplaced\s+legacy\s+EOS\b"
    r"|\bsuperseded\s+(?:legacy\s+)?EOS\b"
    r"|\bpre-v?2(?:\.0)?\b"
    r"|\b(?:historical|previously)\s+(?:EOS\s+)?v?(?:0|1)\b"
    r")",
    re.IGNORECASE,
)


def _utc_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_semver(raw: str | None) -> tuple[int, int, int] | None:
    """Parse ``X.Y`` or ``X.Y.Z`` (with optional leading ``v``) into a 3-tuple."""
    if not raw or not isinstance(raw, str):
        return None
    s = raw.strip()
    if s.startswith(("v", "V")):
        s = s[1:]
    parts = s.split(".")
    if len(parts) not in (2, 3):
        return None
    try:
        nums = [int(p) for p in parts]
    except ValueError:
        return None
    if len(nums) == 2:
        nums.append(0)
    return (nums[0], nums[1], nums[2])


def watermark_path(repo_root: Path | str) -> Path:
    """Return the gitignored per-machine SwarmCNS/EOS version watermark path."""
    root = Path(repo_root).expanduser().resolve()
    return cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local") / WATERMARK_FILENAME


def _write_json_0600(path: Path, payload: dict[str, Any]) -> None:
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    kwargs: dict[str, Any] = {}
    if "mode" in inspect.signature(atomic_write_text).parameters:
        kwargs["mode"] = 0o600
    atomic_write_text(path, text, **kwargs)
    if "mode" not in kwargs:
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass


def load_seen_version(repo_root: Path | str) -> dict[str, Any]:
    """Read ``.eos-local/last_seen_eos_version.json`` (returns empty dict if missing/unreadable)."""
    path = watermark_path(repo_root)
    if not path.is_file():
        return {}
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return dict(loaded) if isinstance(loaded, dict) else {}


def detect_installed_eos_version(repo_root: Path | str) -> str:
    """Detect the installed SwarmCNS/EOS version in ``repo_root/cns/`` or ``eos/`` (falling back to runtime ``CNS_VERSION``)."""
    root = Path(repo_root).expanduser().resolve()
    for pkg_name in ("cns", "eos"):
        cns_dir = root / pkg_name
        for manifest_name in ("CNS_MANIFEST.json", "EOS_MANIFEST.json"):
            manifest = cns_dir / manifest_name
            if manifest.is_file():
                try:
                    data = json.loads(manifest.read_text(encoding="utf-8"))
                    ver = str(data.get("cns_version") or data.get("eos_version") or "").strip()
                    if ver:
                        return ver
                except (OSError, json.JSONDecodeError):
                    pass
        for ver_name in ("cns_version.py", "eos_version.py"):
            ver_py = cns_dir / ver_name
            if ver_py.is_file():
                try:
                    m = re.search(
                        r'(?:CNS_VERSION|EOS_VERSION)\s*=\s*["\']([^"\']+)["\']',
                        ver_py.read_text(encoding="utf-8", errors="replace"),
                    )
                    if m:
                        return m.group(1).strip()
                except OSError:
                    pass
        for kb_name in ("CNS_ASSISTANT_KNOWLEDGE.md", "EOS_ASSISTANT_KNOWLEDGE.md"):
            kb = cns_dir / kb_name
            if kb.is_file():
                try:
                    m = re.search(r"\*\*(?:SwarmCNS|EOS) Version:\*\*\s*`([^`]+)`", kb.read_text(encoding="utf-8", errors="replace"))
                    if m:
                        return m.group(1).strip()
                except OSError:
                    pass
    return CNS_VERSION


def ack_doctor_version(
    repo_root: Path | str,
    *,
    version: str | None = None,
    reason: str = "acked",
) -> dict[str, Any]:
    """Record ``seen_version`` in gitignored ``.eos-local/last_seen_eos_version.json`` (0600)."""
    root = Path(repo_root).expanduser().resolve()
    eff_ver = str(version or detect_installed_eos_version(root) or CNS_VERSION).strip()
    record = {
        "schema_version": 1,
        "seen_version": eff_ver,
        "reason": str(reason or "acked"),
        "acked_at_utc": _utc_iso(),
    }
    _write_json_0600(watermark_path(root), record)
    return record


def fast_ack_report(repo_root: Path | str, *, reason: str = "cli_ack") -> dict[str, Any]:
    """Stamp the per-machine watermark without running the full ``run_doctor()`` scan.

    Acknowledging only records the installed version, so it never needs the O(repo)
    hygiene scan. The returned dict carries the subset of ``run_doctor`` report keys
    the ``doctor --ack`` CLI output needs.
    """
    root = Path(repo_root).expanduser().resolve()
    rec = ack_doctor_version(root, reason=reason)
    return {
        "ok": True,
        "clean": True,
        "fast_ack": True,
        "repo_root": str(root),
        "installed_version": rec["seen_version"],
        "watermark_path": str(watermark_path(root)),
        "acknowledged": rec,
        "findings": [],
        "applied_fixes": [],
        "missing_gitignore": [],
        "counts": {"errors": 0, "warnings": 0, "actionable": 0, "applied_fixes": 0},
    }


def _norm_gitignore_line(raw: str) -> str:
    line = raw.strip()
    if not line or line.startswith("#"):
        return ""
    if line.startswith("./"):
        line = line[2:]
    return line


def _find_missing_gitignore_entries(repo_root: Path) -> list[str]:
    gi = repo_root / ".gitignore"
    present: set[str] = set()
    if gi.is_file() and not gi.is_symlink():
        try:
            for raw in gi.read_text(encoding="utf-8", errors="replace").splitlines():
                norm = _norm_gitignore_line(raw)
                if norm:
                    present.add(norm)
                    present.add(norm.rstrip("/"))
                    if norm.startswith("/"):
                        present.add(norm.lstrip("/"))
                        present.add(norm.lstrip("/").rstrip("/"))
        except OSError:
            pass
    missing: list[str] = []
    def _is_covered(entry: str) -> bool:
        stripped = entry.rstrip("/")
        if entry in present or stripped in present:
            return True
        if entry == "**/.cns.lock" and (".cns.lock" in present or "*.cns.lock" in present):
            return True
        if entry == "**/.eos.lock" and (".eos.lock" in present or "*.eos.lock" in present):
            return True
        return False

    for canonical, legacy in _CANONICAL_GITIGNORE_GROUPS:
        if _is_covered(canonical):
            continue
        if _is_covered(legacy) and not (repo_root / canonical.rstrip("/")).exists():
            continue
        missing.append(canonical)
    return missing


def _apply_gitignore_fix(repo_root: Path, missing: list[str]) -> list[str]:
    if not missing:
        return []
    gi = repo_root / ".gitignore"
    existing = ""
    present: set[str] = set()
    if gi.is_file() and not gi.is_symlink():
        existing = gi.read_text(encoding="utf-8", errors="replace")
        for raw in existing.splitlines():
            norm = _norm_gitignore_line(raw)
            if norm:
                present.add(norm)
                present.add(norm.rstrip("/"))
                if norm.startswith("/"):
                    present.add(norm.lstrip("/"))
                    present.add(norm.lstrip("/").rstrip("/"))
    to_add: list[str] = list(missing)
    for req in REQUIRED_GITIGNORE_ENTRIES:
        stripped = req.rstrip("/")
        if req in to_add or req in present or stripped in present:
            continue
        if req == "**/.cns.lock" and (".cns.lock" in present or "*.cns.lock" in present):
            continue
        if req == "**/.eos.lock" and (".eos.lock" in present or "*.eos.lock" in present):
            continue
        to_add.append(req)
    prefix = existing
    if prefix and not prefix.endswith("\n"):
        prefix += "\n"
    if prefix and not prefix.endswith("\n\n"):
        prefix += "\n"
    block = "# EOS local generated artifacts\n" + "\n".join(to_add) + "\n"
    atomic_write_text(gi, prefix + block)
    return to_add


def _find_stale_eos_version_refs(
    path: Path,
    current_version: str,
) -> list[tuple[int, str, str]]:
    """Return ``[(lineno, stale_ver, excerpt), ...]`` for outdated EOS version callouts in a rule file."""
    cur_sv = parse_semver(current_version)
    if cur_sv is None:
        return []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []

    hits: list[tuple[int, str, str]] = []
    in_fence = False
    for lineno, raw_line in enumerate(text.splitlines(), 1):
        stripped = raw_line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence or not stripped:
            continue
        if _HISTORICAL_EOS_REF_RE.search(raw_line):
            continue
        scrubbed_line = _SPDX_LICENSE_TOKEN_RE.sub(" ", raw_line)
        if not _EOS_VERSION_REF_RE.search(scrubbed_line):
            continue
        # Compare the highest version mentioned on this line (handles ranges like "v0.2-v0.4.1"
        # or "v0.9.0 -> v1.0.2" without false positives on the "from" side of a range).
        vers_on_line = [
            (m.group(1), parse_semver(m.group(1)))
            for m in _RANGE_VERSION_RE.finditer(scrubbed_line)
        ]
        valid = [(raw_v, sv) for raw_v, sv in vers_on_line if sv is not None]
        if not valid:
            continue
        best_raw, best_sv = max(valid, key=lambda pair: pair[1])
        # Flag stale major/minor version drift (e.g. v0.x when on v1.x, or v1.0 when on v1.1).
        # Don't nag on patch-only differences like "v1.0" / "v1.0.0" when running v1.0.2!
        if (best_sv[0], best_sv[1]) < (cur_sv[0], cur_sv[1]):
            excerpt = " ".join(raw_line.strip().split())
            if len(excerpt) > 120:
                excerpt = excerpt[:117] + "..."
            hits.append((lineno, best_raw, excerpt))
            if len(hits) >= 3:
                break
    return hits


def _line_inside_valid_marker_block(text: str, lineno: int) -> bool:
    """Return True if 1-based ``lineno`` falls strictly within a valid ``<!-- cns/eos:start..end -->`` block."""
    if cns_clients.inspect_marker_state(text) != "valid":
        return False
    for s_tok, e_tok in (
        (cns_clients.CNS_MARKER_START, cns_clients.CNS_MARKER_END),
        (cns_clients.LEGACY_EOS_MARKER_START, cns_clients.LEGACY_EOS_MARKER_END),
    ):
        if s_tok in text and e_tok in text:
            s_idx = text.index(s_tok)
            e_idx = text.index(e_tok) + len(e_tok)
            start_line = text[:s_idx].count("\n") + 1
            end_line = text[:e_idx].count("\n") + 1
            return start_line <= lineno <= end_line
    return False


def refresh_managed_rule_blocks(repo_root: Path | str) -> list[str]:
    """Safely refresh valid ``<!-- cns:start..end -->`` / ``<!-- eos:start..end -->`` rule blocks.

    All custom content outside the managed markers is preserved byte-for-byte.
    Files without markers or with malformed markers are never modified.
    """
    root = Path(repo_root).expanduser().resolve()
    runtime_label = cns_config.resolve_runtime_dir(root).name
    block_body = cns_init.CNS_INIT_RULE_BLOCK_BODY.strip("\n")
    if runtime_label == "eos":
        block_body = (
            block_body
            .replace("cns/epic.py", "eos/epic.py")
            .replace("cns/CNS_AGENT_RULES.md", "eos/CNS_AGENT_RULES.md")
        )

    candidates: list[Path] = list(cns_rules_lint._discover_repo_rule_files(root))
    seen: set[Path] = {p.resolve() for p in candidates}
    for rel in _MARKER_RULE_CANDIDATES:
        cand = root / rel
        cur = root
        is_sym = False
        for part in Path(rel).parts:
            cur = cur / part
            try:
                if cur.is_symlink():
                    is_sym = True
                    break
            except OSError:
                is_sym = True
                break
        if is_sym or not cand.is_file():
            continue
        try:
            res_cand = cand.resolve()
        except OSError:
            continue
        if not res_cand.is_relative_to(root) or res_cand in seen:
            continue
        seen.add(res_cand)
        candidates.append(cand)

    refreshed: list[str] = []
    for cand in candidates:
        try:
            existing = cand.read_text(encoding="utf-8")
        except OSError:
            continue
        if cns_clients.inspect_marker_state(existing) != "valid":
            continue
        try:
            updated = cns_clients.apply_marker_rule(existing, block_body)
        except cns_clients.MarkerRuleError:
            continue
        if updated != existing:
            atomic_write_text(cand, updated)
            refreshed.append(cand.relative_to(root).as_posix())
    return sorted(refreshed)


def _find_leftover_v1_framework_files(cns_dir: Path) -> list[str]:
    """Detect verified legacy v1.x shipped framework files left inside an already-upgraded ``cns/`` or ``eos/`` dir."""
    if not cns_dir.is_dir() or cns_dir.is_symlink():
        return []
    manifest_p = cns_dir / "CNS_MANIFEST.json"
    if not manifest_p.is_file() or manifest_p.is_symlink():
        return []
    try:
        manifest_data = json.loads(manifest_p.read_text(encoding="utf-8"))
        manifest_keys = set((manifest_data.get("file_sha256") or {}).keys())
    except (OSError, json.JSONDecodeError, AttributeError):
        return []

    cns_res = cns_dir.resolve()
    leftover: list[str] = []
    for cand in sorted(cns_dir.rglob("*")):
        if "__pycache__" in cand.parts or cand.is_symlink() or not cand.is_file():
            continue
        try:
            if not cand.resolve().is_relative_to(cns_res):
                continue
        except OSError:
            continue
        rel_posix = cand.relative_to(cns_dir).as_posix()
        if rel_posix in manifest_keys:
            continue
        if cns_trust.is_legacy_v1_shipped_rel(rel_posix, include_manifest=True):
            leftover.append(rel_posix)
    return leftover


def _prune_leftover_v1_framework_files(cns_dir: Path, leftover_rels: list[str]) -> list[str]:
    """Remove only verified legacy v1.x shipped framework files inside ``cns_dir``."""
    if not leftover_rels or not cns_dir.is_dir() or cns_dir.is_symlink():
        return []
    cns_res = cns_dir.resolve()
    removed: list[str] = []
    for rel_posix in leftover_rels:
        if not cns_trust.is_legacy_v1_shipped_rel(rel_posix, include_manifest=True):
            continue
        cand = cns_dir / rel_posix
        try:
            if (
                cand.is_file()
                and not cand.is_symlink()
                and cand.resolve().is_relative_to(cns_res)
            ):
                cand.unlink()
                removed.append(rel_posix)
        except OSError:
            continue
    legacy_tpl_dir = cns_dir / "eos_templates"
    if legacy_tpl_dir.is_dir() and not legacy_tpl_dir.is_symlink():
        for dirpath, _dirnames, _filenames in os.walk(legacy_tpl_dir, topdown=False, followlinks=False):
            d = Path(dirpath)
            if d.is_symlink():
                continue
            try:
                if d.resolve().is_relative_to(cns_res) and not any(d.iterdir()):
                    d.rmdir()
            except OSError:
                continue
    return removed


_STAGE_NUM_RE = re.compile(r"^S([1-9][0-9]*)$", re.IGNORECASE)
_CARD_SKIP_DIRS = frozenset({
    ".git",
    "examples",
    "fixtures",
    "test_fixtures",
    ".venv",
    "venv",
    "node_modules",
    ".cns-site",
    ".cns-board",
    ".cns-local",
    ".cns-chat",
    ".eos-site",
    ".eos-board",
    ".eos-local",
    ".eos-chat",
    "__pycache__",
})


def _parse_card_frontmatter_light(path: Path) -> dict[str, str]:
    """Pure-stdlib front-matter scalar reader for fast DOC-06 orphan-card scanning."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    meta: dict[str, str] = {}
    for line in lines[1:80]:
        if line.strip() == "---":
            break
        if ":" not in line or line.startswith((" ", "\t", "-")):
            continue
        k, v = line.split(":", 1)
        key = k.strip().lower()
        if key in ("id", "title", "stage", "status", "awaiting", "updated", "created"):
            val = v.strip().strip('"').strip("'").strip()
            meta[key] = val
    return meta


def _parse_card_date(raw: str) -> date | None:
    s = str(raw or "").strip()
    if len(s) < 10:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        return None


def _scan_forgotten_open_cards(root: Path, *, stale_days: int = 7) -> list[dict[str, Any]]:
    """Detect forgotten open cards across repo epics (bypassed earlier-stage gates or stale awaiting cards)."""
    hits: list[dict[str, Any]] = []
    today = datetime.now(timezone.utc).date()

    # Walk for _eos/EPIC.md while pruning skip dirs and nested .git subprojects
    epic_dirs: list[Path] = []
    for cur_raw, dirnames, filenames in os.walk(root):
        cur = Path(cur_raw)
        rel_parts = cur.relative_to(root).parts if cur != root else ()
        if rel_parts and any(p in _CARD_SKIP_DIRS for p in rel_parts):
            dirnames[:] = []
            continue
        if cur != root and os.path.exists(cur / ".git"):
            dirnames[:] = []
            continue
        if cur.name in ("_cns", "_eos") and "EPIC.md" in filenames:
            epic_dirs.append(cur.parent)
            dirnames[:] = []
            continue
        dirnames[:] = sorted(d for d in dirnames if d not in _CARD_SKIP_DIRS)

    for ep in sorted(epic_dirs):
        work_dir = cns_config.resolve_epic_meta_dir(ep) / "work"
        if not work_dir.is_dir():
            continue
        cards: list[dict[str, Any]] = []
        max_done_stage = 0
        for cf in sorted(work_dir.glob("*.md")):
            if cf.is_symlink():
                continue
            m = _parse_card_frontmatter_light(cf)
            if not m:
                continue
            cid = m.get("id") or cf.stem
            status = (m.get("status") or "").lower()
            stage = (m.get("stage") or "").upper()
            st_match = _STAGE_NUM_RE.match(stage)
            st_num = int(st_match.group(1)) if st_match else None
            if status == "done" and st_num is not None and st_num > max_done_stage:
                max_done_stage = st_num
            cards.append({
                "epic": ep.name,
                "epic_rel": ep.relative_to(root).as_posix(),
                "id": cid,
                "title": m.get("title") or "",
                "stage": stage,
                "stage_num": st_num,
                "status": status,
                "awaiting": m.get("awaiting") or "",
                "updated": m.get("updated") or m.get("created") or "",
            })

        for c in cards:
            if c["status"] not in ("todo", "blocked"):
                continue
            reasons: list[str] = []
            if c["status"] == "todo" and c["stage_num"] is not None and max_done_stage > c["stage_num"]:
                reasons.append(f"stage {c['stage']} still todo while stage S{max_done_stage} is already done")
            awaiting_val = c["awaiting"].strip().lower()
            if awaiting_val and awaiting_val not in ("null", "none", "~", "false"):
                dt = _parse_card_date(c["updated"])
                if dt is not None:
                    age = (today - dt).days
                    if age >= stale_days:
                        reasons.append(f"awaiting:{c['awaiting']} untouched for {age}d (since {dt.isoformat()})")
            if reasons:
                hits.append({
                    "epic": c["epic"],
                    "epic_rel": c["epic_rel"],
                    "id": c["id"],
                    "title": c["title"],
                    "status": c["status"],
                    "reasons": reasons,
                })
    return hits


def _scan_installed_ide_plugins(
    home_dir: Path | None = None,
    *,
    skipped: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Read-only, PermissionError-safe inspection of default IDE plugin directories."""
    raw_home = home_dir if home_dir is not None else Path.home()
    eff_home = Path(raw_home).expanduser()
    try:
        eff_home = eff_home.resolve()
    except OSError:
        pass

    def _safe_file(p: Path) -> bool:
        try:
            return p.is_file() and not p.is_symlink()
        except OSError as exc:
            if skipped is not None:
                skipped.append(f"{p} ({type(exc).__name__})")
            return False

    def _read_stamp_version(p: Path) -> tuple[bool, str | None]:
        try:
            if not p.is_file() or p.is_symlink():
                return False, None
            raw = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            if skipped is not None:
                skipped.append(f"{p} ({type(exc).__name__})")
            return False, None
        try:
            data = json.loads(raw)
        except ValueError:
            return True, None
        if isinstance(data, dict):
            ver = str(data.get("version") or "").strip()
            return True, ver or None
        return True, None

    installed: list[dict[str, Any]] = []

    ag_dir = eff_home / ".gemini" / "config" / "plugins" / "cns"
    if not ag_dir.exists() and (eff_home / ".gemini" / "config" / "plugins" / "eos").exists():
        ag_dir = eff_home / ".gemini" / "config" / "plugins" / "eos"
    ag_manifest = ag_dir / "plugin.json"
    has_ag_manifest, ag_ver = _read_stamp_version(ag_manifest)
    if has_ag_manifest:
        installed.append(
            {
                "target": "antigravity",
                "path": str(ag_manifest),
                "install_dir": str(ag_dir),
                "version": ag_ver,
                "legacy_unstamped": ag_ver is None,
            }
        )
    elif _safe_file(ag_dir / "mcp_config.json") and _safe_file(ag_dir / "skills" / "cns-workflow" / "SKILL.md"):
        installed.append(
            {
                "target": "antigravity",
                "path": str(ag_dir),
                "install_dir": str(ag_dir),
                "version": None,
                "legacy_unstamped": True,
            }
        )

    def _read_opencode_ts_version(p: Path) -> str | None:
        try:
            if not p.is_file() or p.is_symlink():
                return None
            head = p.read_text(encoding="utf-8", errors="replace")[:2048]
        except OSError as exc:
            if skipped is not None:
                skipped.append(f"{p} ({type(exc).__name__})")
            return None
        for line in head.splitlines():
            s = line.strip()
            if s.startswith("// SwarmCNS-Plugin-Version:"):
                v = s.split(":", 1)[1].strip()
                if v:
                    return v
            if "SWARMCNS_OPENCODE_PLUGIN_VERSION" in s and "=" in s:
                rhs = s.split("=", 1)[1].strip().rstrip(";").strip().strip('"').strip("'")
                if rhs:
                    return rhs
        return None

    for spec in cns_clients.CLIENT_DETECTION_SPECS:
        target = spec.plugin_target
        if not target or target == "antigravity" or not spec.plugin_prefix_rel:
            continue
        prefix = eff_home.joinpath(*Path(spec.plugin_prefix_rel).parts)
        try:
            if prefix.is_symlink():
                continue
        except OSError as exc:
            if skipped is not None:
                skipped.append(f"{prefix} ({type(exc).__name__})")
            continue
        stamp = prefix / ".cns-plugin.json"
        if not stamp.exists() and (prefix / ".eos-plugin.json").exists():
            stamp = prefix / ".eos-plugin.json"
        has_stamp, ver = _read_stamp_version(stamp)
        if has_stamp:
            entry: dict[str, Any] = {
                "target": target,
                "path": str(stamp),
                "install_dir": str(prefix),
                "version": ver,
                "legacy_unstamped": ver is None,
            }
            if target == "opencode":
                hook_path = prefix / "plugins" / "cns.ts"
                entry["opencode_hook_present"] = _safe_file(hook_path)
                if not entry["opencode_hook_present"]:
                    entry["missing_hook"] = True
                else:
                    hook_ver = _read_opencode_ts_version(hook_path)
                    entry["hook_version"] = hook_ver
            installed.append(entry)
            continue
        if target == "opencode" and _safe_file(prefix / "plugins" / "cns.ts"):
            hook_path = prefix / "plugins" / "cns.ts"
            hook_ver = _read_opencode_ts_version(hook_path)
            installed.append(
                {
                    "target": target,
                    "path": str(hook_path),
                    "install_dir": str(prefix),
                    "version": hook_ver,
                    "legacy_unstamped": hook_ver is None,
                    "opencode_hook_present": True,
                }
            )
            continue
        has_skill = _safe_file(prefix / "skills" / "cns-workflow" / "SKILL.md")
        has_mcp = _safe_file(prefix / "cns-mcp.snippet.json") or (
            target == "codex" and _safe_file(prefix / "cns-mcp.snippet.toml")
        )
        if has_skill and has_mcp:
            installed.append(
                {
                    "target": target,
                    "path": str(prefix),
                    "install_dir": str(prefix),
                    "version": None,
                    "legacy_unstamped": True,
                }
            )

    return installed


_EOS_WORKFLOW_TEXT_RE = re.compile(
    r"(?:cns/epic\.py|eos/epic\.py|framework/epic\.py|swarmcns/swarmcns|"
    r"cns-proof-check|eos-proof-check|cns-pr-proof|eos-pr-proof|"
    r"cns-github-bridge|cns-intake|cns-pr-summary|eos-pr-summary|cns|"
    r"\bgh\s+(?:check-pr|import-issue|format-pr-comment|sync-plan)\b|"
    r"\b(?:cns|eos)\s+(?:validate|stale|check-rules|check-privacy|check-pr|doctor|gh|promote)\b)",
    re.IGNORECASE,
)
_EOS_DIFF_PROOF_VALIDATE_RE = re.compile(
    r"(?:cns-pr-proof|eos-pr-proof|cns-proof-check|eos-proof-check|cns-validate|\bgh\s+(?:check-pr|format-pr-comment)\b|"
    r"\b(?:epic\.py|cns|eos)\s+(?:check-pr|stale|validate)\b)",
    re.IGNORECASE,
)
_EVENT_EXPR_RE = re.compile(r"\$\{\{[^}]*\bgithub\.event\.[^}]*\}\}")
_HEAD_REF_RE = re.compile(r"(?:github\.event\.pull_request\.head\b|github\.head_ref\b)")
_GITHUB_ORIGIN_RE = re.compile(
    r"github\.com[:/](?P<owner>[A-Za-z0-9._-]+)/(?P<repo>[A-Za-z0-9._-]+?)(?:\.git)?/?$",
    re.IGNORECASE,
)
_HEX_40_SHA_RE = re.compile(r"[0-9a-fA-F]{40}")
_RAW_USES_LINE_RE = re.compile(r"^\s*(?:-\s*)?uses:\s*['\"]?([^\s#'\"]+)['\"]?")

_EPHEMERAL_TOOL_PATH_MARKERS: tuple[str, ...] = (
    "/tmp/",
    "/.cache/uv/",
    "/uv/archive-v0/",
    "/pipx/venvs/",
    "/var/folders/",
    "/.cache/",
    "/cache/",
    "/uv/",
    "/pipx/",
    "archive-v0",
)

_MARKER_RULE_CANDIDATES: tuple[str, ...] = tuple(
    dict.fromkeys(
        [
            "AGENTS.md",
            "CLAUDE.md",
            ".cursor/rules/cns.mdc",
            ".cursor/rules/eos.mdc",
            ".clinerules",
            ".roo/rules/cns.md",
            ".roo/rules/eos.md",
            "opencode.md",
            *(spec.repo_rule_path for spec in cns_clients.CLIENT_DETECTION_SPECS),
        ]
    )
)


def _collect_yaml_strings(node: Any) -> list[str]:
    out: list[str] = []
    if isinstance(node, str):
        out.append(node)
    elif isinstance(node, dict):
        for k, v in node.items():
            if isinstance(k, str):
                out.append(k)
            out.extend(_collect_yaml_strings(v))
    elif isinstance(node, (list, tuple)):
        for item in node:
            out.extend(_collect_yaml_strings(item))
    return out


def _workflow_has_trigger(doc: dict[Any, Any], trigger: str) -> bool:
    raw_on = doc.get("on") if "on" in doc else doc.get(True)
    if isinstance(raw_on, str):
        return raw_on.strip() == trigger
    if isinstance(raw_on, (list, tuple)):
        return any(str(item).strip() == trigger for item in raw_on)
    if isinstance(raw_on, dict):
        return trigger in raw_on
    return False


def _collect_safe_yaml_files(root: Path, *rel_parts: str) -> list[Path]:
    """Safely enumerate non-symlink ``*.yml|yaml`` files under ``root/rel_parts``."""
    cur = root
    try:
        root_res = root.resolve()
        for part in rel_parts:
            cur = cur / part
            if cur.is_symlink():
                return []
        if not cur.is_dir():
            return []
        dir_res = cur.resolve()
        if not dir_res.is_relative_to(root_res):
            return []
        entries = sorted(cur.iterdir())
    except OSError:
        return []

    found: list[Path] = []
    for entry in entries:
        try:
            if entry.is_symlink() or not entry.is_file():
                continue
            if entry.suffix.lower() not in (".yml", ".yaml"):
                continue
            if not entry.resolve().is_relative_to(dir_res):
                continue
            found.append(entry)
        except OSError:
            continue
    return found


def _has_local_git_root(root: Path) -> bool:
    """Return True iff ``root / '.git'`` exists directly (prevents walking up to parent/host repo)."""
    try:
        os.lstat(root / ".git")
        return True
    except OSError:
        return False


def _derive_github_owner_repo(root: Path) -> str | None:
    """Derive ``owner/repo`` purely offline from ``git remote get-url origin``."""
    if not _has_local_git_root(root):
        return None
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    url = (proc.stdout or "").strip()
    if not url:
        return None
    m = _GITHUB_ORIGIN_RE.search(url)
    if not m:
        return None
    return f"{m.group('owner')}/{m.group('repo')}"


def _git_ref_exists_offline(root: Path, ref: str) -> bool:
    """Return True if ``ref`` exists offline as a local git tag or local/origin branch."""
    if not _has_local_git_root(root):
        return False
    clean = str(ref or "").strip()
    if not clean or clean.startswith("-") or any(ch.isspace() or ord(ch) < 32 for ch in clean):
        return False
    try:
        tag_proc = subprocess.run(
            ["git", "-C", str(root), "tag", "-l", "--", clean],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if tag_proc.returncode == 0:
            tags = {ln.strip() for ln in (tag_proc.stdout or "").splitlines() if ln.strip()}
            if clean in tags:
                return True
        for full_ref in (f"refs/heads/{clean}", f"refs/remotes/origin/{clean}"):
            ref_proc = subprocess.run(
                ["git", "-C", str(root), "rev-parse", "--verify", "--quiet", full_ref],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if ref_proc.returncode == 0:
                return True
    except (OSError, subprocess.TimeoutExpired):
        return False
    return False


def _workflow_maintains_floating_tag(wf_blobs: list[str], ref: str) -> bool:
    """Return True if any workflow in ``.github/workflows/`` explicitly maintains ``ref``."""
    clean = str(ref or "").strip()
    if not clean:
        return False
    is_major_tag = bool(re.fullmatch(r"v[0-9]+", clean))
    esc_ref = re.escape(clean)
    exact_pats = (
        re.compile(rf"(?<![A-Za-z0-9_/-])(?:git/)?refs?/tags/{esc_ref}(?![A-Za-z0-9._-])"),
        re.compile(rf"\bgit\s+tag\b[^\n]*\b{esc_ref}\b"),
        re.compile(rf"\bgit\s+push\b[^\n]*\b{esc_ref}\b"),
    )
    mech_pat = re.compile(
        r"(?:refs/tags/|git/refs?/tags/|git\s+tag\b[^\n]*(?:-f|-fa|\bforce\b)|git\s+update-ref\s+refs/tags/|updateRef|createRef|sync_floating_major_tag)",
        re.IGNORECASE,
    )
    major_pat = re.compile(
        r"(?:sync_floating_major_tag|\bmajor_tag\b|\$\{?MAJOR\b|refs/tags/v\$\{?|git/refs?/tags/\{?major|tags/v\{?major)",
        re.IGNORECASE,
    )
    for blob in wf_blobs:
        if any(p.search(blob) for p in exact_pats):
            return True
        if is_major_tag and mech_pat.search(blob) and major_pat.search(blob):
            return True
    return False


def _extract_workflow_uses_refs(doc: Any, raw_text: str) -> list[str]:
    """Extract ``uses:`` strings from job-level and step-level workflow entries."""
    uses_list: list[str] = []
    if isinstance(doc, dict):
        jobs = doc.get("jobs")
        if isinstance(jobs, dict):
            for job in jobs.values():
                if not isinstance(job, dict):
                    continue
                job_uses = job.get("uses")
                if isinstance(job_uses, str) and job_uses.strip():
                    uses_list.append(job_uses.strip())
                steps = job.get("steps")
                if isinstance(steps, list):
                    for step in steps:
                        if isinstance(step, dict):
                            step_uses = step.get("uses")
                            if isinstance(step_uses, str) and step_uses.strip():
                                uses_list.append(step_uses.strip())
    else:
        for ln in raw_text.splitlines():
            if ln.lstrip().startswith("#"):
                continue
            m = _RAW_USES_LINE_RE.match(ln)
            if m:
                uses_list.append(m.group(1).strip())
    return uses_list


def _scan_self_referenced_action_tags(
    root: Path,
    parsed_items: list[dict[str, Any]],
    gh_wf_blobs: list[str],
) -> list[dict[str, Any]]:
    """Flag self-referenced ``owner/repo@ref`` workflow uses when ``ref`` is missing offline."""
    owner_repo = _derive_github_owner_repo(root)
    if not owner_repo or not parsed_items:
        return []
    self_uses_re = re.compile(
        rf"^{re.escape(owner_repo)}(?:/[^\s@]+)?@([^\s#]+)$",
        re.IGNORECASE,
    )
    findings: list[dict[str, Any]] = []
    ref_ok_cache: dict[str, bool] = {}

    for item in parsed_items:
        rel = item["rel"]
        seen_in_file: set[str] = set()
        for uses_str in _extract_workflow_uses_refs(item["doc"], item["raw_text"]):
            m = self_uses_re.match(uses_str)
            if not m:
                continue
            ref = m.group(1).strip()
            if not ref or _HEX_40_SHA_RE.fullmatch(ref):
                continue
            if ref in seen_in_file:
                continue
            seen_in_file.add(ref)
            if ref not in ref_ok_cache:
                ref_ok_cache[ref] = _git_ref_exists_offline(root, ref) or _workflow_maintains_floating_tag(
                    gh_wf_blobs, ref
                )
            if not ref_ok_cache[ref]:
                findings.append(
                    {
                        "code": "DOC-13",
                        "category": "workflow_unresolved_self_ref",
                        "severity": "warning",
                        "path": rel,
                        "summary": (
                            f"Workflow {rel} references self-hosted action/workflow `{uses_str}` (`@{ref}`), "
                            f"but ref `{ref}` does not exist locally (tag/branch) and no workflow in "
                            f"`.github/workflows/` maintains it."
                        ),
                        "recommendation": (
                            f"Create and push tag/branch `{ref}` (or maintain floating tag `{ref}` in "
                            f"`.github/workflows/release.yml`, or pin `{uses_str}` to a 40-char commit SHA)."
                        ),
                        "details": {"uses": uses_str, "ref": ref, "owner_repo": owner_repo},
                    }
                )
    return findings


def _scan_github_workflow_hygiene(root: Path) -> list[dict[str, Any]]:
    """Inspect ``.github/workflows/*.yml|yaml`` and ``examples/ci/*.yml|yaml`` for DOC-13 hygiene."""
    wf_files = _collect_safe_yaml_files(root, ".github", "workflows")
    example_ci_files = _collect_safe_yaml_files(root, "examples", "ci")
    if not wf_files and not example_ci_files:
        return []

    repo_cfg = cns_config.load_repo_config(repo_root=root)
    try:
        enabled_mods = cns_config.enabled_modules(config=repo_cfg) if repo_cfg else []
    except Exception:
        enabled_mods = []
    github_bridge_enabled = "github_bridge" in enabled_mods

    def _parse_wf_items(files: list[Path]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for wf in files:
            rel = wf.relative_to(root).as_posix()
            try:
                raw_text = wf.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            doc: Any = None
            parse_err: str | None = None
            try:
                doc = cns_config.yaml_safe_load(raw_text)
            except Exception as exc:
                parse_err = str(exc)

            if isinstance(doc, dict):
                non_comment_blob = "\n".join(_collect_yaml_strings(doc))
            else:
                non_comment_blob = "\n".join(
                    ln for ln in raw_text.splitlines() if not ln.lstrip().startswith("#")
                )
            is_eos = wf.name.lower().startswith(("cns-", "cns_", "eos-", "eos_")) or bool(
                _EOS_WORKFLOW_TEXT_RE.search(non_comment_blob)
            )
            out.append(
                {
                    "path": wf,
                    "rel": rel,
                    "name": wf.name.lower(),
                    "doc": doc,
                    "parse_err": parse_err,
                    "raw_text": raw_text,
                    "blob": non_comment_blob,
                    "is_eos": is_eos,
                }
            )
        return out

    parsed_wfs = _parse_wf_items(wf_files)
    parsed_examples = _parse_wf_items(example_ci_files)
    gh_wf_blobs = [item["blob"] for item in parsed_wfs]

    findings: list[dict[str, Any]] = _scan_self_referenced_action_tags(
        root, parsed_wfs + parsed_examples, gh_wf_blobs
    )

    if not parsed_wfs or (not github_bridge_enabled and not any(item["is_eos"] for item in parsed_wfs)):
        return findings

    for item in parsed_wfs:
        rel = item["rel"]
        doc = item["doc"]
        blob = item["blob"]
        is_eos = bool(item["is_eos"])

        if not isinstance(doc, dict):
            if item["parse_err"]:
                findings.append(
                    {
                        "code": "DOC-13",
                        "category": "github_workflow_parse_error",
                        "severity": "warning",
                        "path": rel,
                        "summary": f"Could not parse GitHub workflow YAML in {rel}: {item['parse_err']}",
                        "recommendation": f"Fix YAML syntax in `{rel}` so DOC-13 security hygiene checks can inspect it.",
                    }
                )
            if (
                "pull_request_target" in blob
                and "actions/checkout" in blob
                and _HEAD_REF_RE.search(blob)
            ):
                findings.append(
                    {
                        "code": "DOC-13",
                        "category": "workflow_pwn_request",
                        "severity": "error",
                        "path": rel,
                        "summary": (
                            f"Workflow {rel} combines `pull_request_target` with checkout of untrusted "
                            f"`github.event.pull_request.head.*` (PwnRequest RCE risk)."
                        ),
                        "recommendation": (
                            "Never check out PR head refs inside `pull_request_target`. Use unprivileged "
                            "`pull_request` + `workflow_run` two-stage artifact commenting (see `examples/ci/cns-pr-proof-fork-comment.yml`)."
                        ),
                    }
                )
            continue

        has_prt = _workflow_has_trigger(doc, "pull_request_target")
        jobs = doc.get("jobs")
        if not isinstance(jobs, dict):
            continue

        is_diff_proof_wf = is_eos and (
            any(tok in item["name"] for tok in ("eos-pr-proof", "cns-pr-proof", "cns_pr_proof", "eos-proof", "cns-proof", "cns-validate", "cns_validate", "cns-github-bridge"))
            or bool(_EOS_DIFF_PROOF_VALIDATE_RE.search(blob))
        )

        reported_pwn = False
        reported_inj = False
        reported_depth = False

        for job_id, job in jobs.items():
            if not isinstance(job, dict):
                continue
            steps = job.get("steps")
            if not isinstance(steps, list):
                continue
            for step in steps:
                if not isinstance(step, dict):
                    continue
                uses_str = str(step.get("uses") or "").strip()
                uses_low = uses_str.lower()
                with_map = step.get("with") if isinstance(step.get("with"), dict) else {}

                # 1. pull_request_target + actions/checkout of untrusted PR head ref
                if has_prt and not reported_pwn and uses_low.startswith("actions/checkout"):
                    head_refs = [
                        str(v)
                        for k, v in with_map.items()
                        if str(k).lower() in ("ref", "repository") and _HEAD_REF_RE.search(str(v))
                    ]
                    if head_refs:
                        reported_pwn = True
                        findings.append(
                            {
                                "code": "DOC-13",
                                "category": "workflow_pwn_request",
                                "severity": "error",
                                "path": rel,
                                "summary": (
                                    f"Workflow {rel} (job `{job_id}`) combines `pull_request_target` with "
                                    f"`actions/checkout` checking out untrusted PR head ref ({head_refs[0]})."
                                ),
                                "recommendation": (
                                    "Switch to `pull_request` (or a two-stage `workflow_run` commenter without PR head checkout "
                                    "per `examples/ci/cns-pr-proof-fork-comment.yml`)."
                                ),
                                "details": {"job": str(job_id), "ref": head_refs[0]},
                            }
                        )

                # 2. Inline ${{ github.event.* }} interpolation inside run: blocks of EOS workflows
                run_script = step.get("run")
                if is_eos and not reported_inj and isinstance(run_script, str):
                    m_evt = _EVENT_EXPR_RE.search(run_script)
                    if m_evt:
                        reported_inj = True
                        findings.append(
                            {
                                "code": "DOC-13",
                                "category": "workflow_shell_injection",
                                "severity": "error",
                                "path": rel,
                                "summary": (
                                    f"EOS workflow {rel} (job `{job_id}`) interpolates `{m_evt.group(0)}` directly inside a "
                                    f"`run:` block (prompt/shell injection risk)."
                                ),
                                "recommendation": (
                                    "Bind event fields through `env:` (e.g., `GH_PR_JSON: ${{ toJson(github.event.pull_request) }}`) "
                                    "and read them from environment variables instead of inline `${{ github.event.* }}` inside `run:`."
                                ),
                                "details": {"job": str(job_id), "expression": m_evt.group(0)},
                            }
                        )

                # 3. Missing fetch-depth: 0 on EOS diff/proof/validation workflows
                if is_diff_proof_wf and not reported_depth and uses_low.startswith("actions/checkout"):
                    depth_val = with_map.get("fetch-depth")
                    has_full_depth = (not isinstance(depth_val, bool)) and str(depth_val).strip() == "0"
                    if not has_full_depth:
                        reported_depth = True
                        findings.append(
                            {
                                "code": "DOC-13",
                                "category": "workflow_shallow_checkout",
                                "severity": "warning",
                                "path": rel,
                                "summary": (
                                    f"EOS diff/proof/validation workflow {rel} (job `{job_id}`) uses `actions/checkout` "
                                    f"without `fetch-depth: 0` (shallow clone breaks merge-base, HEAD drift, and append-only checks)."
                                ),
                                "recommendation": (
                                    f"Add `with: {{ fetch-depth: 0 }}` to `actions/checkout` in `{rel}` (job `{job_id}`)."
                                ),
                                "details": {"job": str(job_id)},
                            }
                        )

    return findings


def _scan_marker_and_tool_path_hygiene(root: Path) -> list[dict[str, Any]]:
    """Inspect repo rule files for malformed EOS markers and repo config for ephemeral tool_path (DOC-14)."""
    findings: list[dict[str, Any]] = []
    root_res = root.resolve()

    # 1. Repo rule files: fail closed on corrupted/unpaired/nested <!-- cns:start --> / <!-- cns:end --> markers
    for rel in _MARKER_RULE_CANDIDATES:
        cur = root
        symlinked = False
        for part in Path(rel).parts:
            cur = cur / part
            try:
                if cur.is_symlink():
                    symlinked = True
                    break
            except OSError:
                symlinked = True
                break
        if symlinked:
            continue
        cand = root / rel
        try:
            if not cand.is_file() or not cand.resolve().is_relative_to(root_res):
                continue
            text = cand.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            findings.append(
                {
                    "code": "DOC-14",
                    "category": "malformed_eos_markers",
                    "severity": "error",
                    "path": rel,
                    "summary": f"Unable to read repo rule file {rel} for EOS marker verification: {exc}",
                    "recommendation": f"Verify permissions on `{rel}` and inspect EOS marker tags.",
                }
            )
            continue
        state = cns_clients.inspect_marker_state(text)
        if state == "malformed":
            findings.append(
                {
                    "code": "DOC-14",
                    "category": "malformed_eos_markers",
                    "severity": "error",
                    "path": rel,
                    "summary": (
                        f"Repo rule file {rel} contains corrupted, unpaired, or nested EOS markers "
                        f"(`{cns_clients.CNS_MARKER_START}` / `{cns_clients.CNS_MARKER_END}`)."
                    ),
                    "recommendation": (
                        f"Repair or remove the malformed `{cns_clients.CNS_MARKER_START}` / `{cns_clients.CNS_MARKER_END}` "
                        f"block in `{rel}` so reversible EOS updates fail safely instead of corrupting surrounding rules."
                    ),
                    "details": {"marker_state": state},
                }
            )

    # 2. Config tool_path: fail on ephemeral uvx/pipx/temp cache paths
    for rel_cfg in ("cns/cns_repo_config.yaml", "eos/cns_repo_config.yaml", "cns_repo_config.yaml", "framework/cns_repo_config.yaml"):
        cfg_path = root / rel_cfg
        try:
            if cfg_path.is_symlink() or not cfg_path.is_file() or not cfg_path.resolve().is_relative_to(root_res):
                continue
        except OSError:
            continue
        cfg = cns_config.load_repo_config(path=cfg_path)
        raw_tp = cfg.get("tool_path")
        if not isinstance(raw_tp, str) or not raw_tp.strip():
            continue
        cleaned_tp = raw_tp.strip()
        norm_tp = cleaned_tp.replace("\\", "/").lower()
        if any(marker in norm_tp for marker in _EPHEMERAL_TOOL_PATH_MARKERS):
            findings.append(
                {
                    "code": "DOC-14",
                    "category": "ephemeral_tool_path",
                    "severity": "error",
                    "path": rel_cfg,
                    "summary": (
                        f"Configured `tool_path` in {rel_cfg} ({cleaned_tp!r}) points into an ephemeral "
                        f"uvx/pipx/temp cache path that breaks after cache eviction."
                    ),
                    "recommendation": (
                        f"Update `tool_path` in `{rel_cfg}` to `cns/epic.py` (repo-local) or `~/.cns/bin/cns` (global trusted CLI)."
                    ),
                    "details": {"tool_path": cleaned_tp},
                }
            )

    return findings


FINOPS_LOCAL_FILES: tuple[str, ...] = (
    ".cns-local/finops_rollup.json",
    ".cns-local/pricing.json",
    ".cns-local/ingest_state.json",
    ".cns-local/recall_index.sqlite",
    ".cns-local/otlp_ingest.jsonl",
    ".cns-local/otlp_receiver.token",
    ".cns-local/verify_receipts.jsonl",
    ".eos-local/finops_rollup.json",
    ".eos-local/pricing.json",
    ".eos-local/ingest_state.json",
    ".eos-local/recall_index.sqlite",
    ".eos-local/otlp_ingest.jsonl",
    ".eos-local/otlp_receiver.token",
    ".eos-local/verify_receipts.jsonl",
)


def _scan_card_worktree_metadata_light(root: Path) -> tuple[dict[str, str], dict[str, str]]:
    """Lightweight card status + bound worktree scanner (used when epic_mod is unavailable)."""
    primary = cns_worktree.resolve_primary_repo_root(root) if _has_local_git_root(root) else root
    epic_dirs: list[Path] = []
    for cur_raw, dirnames, filenames in os.walk(root):
        cur = Path(cur_raw)
        rel_parts = cur.relative_to(root).parts if cur != root else ()
        if rel_parts and any(part in _CARD_SKIP_DIRS for part in rel_parts):
            dirnames[:] = []
            continue
        if cur != root and os.path.exists(cur / ".git"):
            dirnames[:] = []
            continue
        if cur.name in ("_cns", "_eos") and "EPIC.md" in filenames:
            epic_dirs.append(cur.parent)
            dirnames[:] = []
            continue
        dirnames[:] = sorted(d for d in dirnames if d not in _CARD_SKIP_DIRS)

    statuses_by_uid: dict[str, str] = {}
    bare_counts: dict[str, int] = {}
    bare_statuses: dict[str, str] = {}
    worktrees_by_uid: dict[str, str] = {}

    for ep_dir in sorted(epic_dirs):
        work_dir = cns_config.resolve_epic_meta_dir(ep_dir) / "work"
        if not work_dir.is_dir():
            continue
        ep_name = ep_dir.name
        for cf in sorted(work_dir.glob("*.md")):
            if cf.is_symlink():
                continue
            try:
                lines = cf.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            if not lines or lines[0].strip() != "---":
                continue
            meta: dict[str, str] = {}
            for ln in lines[1:400]:
                if ln.strip() == "---":
                    break
                if ":" not in ln or ln.startswith((" ", "\t", "-")):
                    continue
                k, v = ln.split(":", 1)
                key = k.strip().lower()
                if key in ("id", "status", "worktree", "branch"):
                    val = v.strip().strip('"').strip("'").strip()
                    if val.lower() not in ("null", "none", "~", ""):
                        meta[key] = val
            cid = meta.get("id") or cf.stem
            status = meta.get("status") or ""
            uid = f"{ep_name}/{cid}"
            statuses_by_uid[uid] = status
            bare_counts[cid] = bare_counts.get(cid, 0) + 1
            bare_statuses[cid] = status
            raw_wt = meta.get("worktree")
            if raw_wt:
                cand = Path(raw_wt).expanduser()
                if not cand.is_absolute():
                    cand = primary / cand
                worktrees_by_uid[uid] = str(cns_worktree._realpath_path(cand))

    for cid, cnt in bare_counts.items():
        if cnt == 1:
            statuses_by_uid[cid] = bare_statuses[cid]
    return statuses_by_uid, worktrees_by_uid


def _collect_card_worktree_metadata(
    root: Path,
    *,
    epic_mod: Any | None = None,
) -> tuple[dict[str, str], dict[str, str]]:
    if epic_mod is None:
        return _scan_card_worktree_metadata_light(root)
    primary = cns_worktree.resolve_primary_repo_root(root) if _has_local_git_root(root) else root
    statuses_by_uid: dict[str, str] = {}
    bare_counts: dict[str, int] = {}
    bare_statuses: dict[str, str] = {}
    worktrees_by_uid: dict[str, str] = {}
    try:
        epics = list(epic_mod._iter_repo_epics_for_board(root))
        if (root / "_cns" / "work").is_dir() or (root / "_eos" / "work").is_dir():
            root_ep = epic_mod.load_epic(root)
            if all(ep.root.resolve() != root_ep.root.resolve() for ep in epics):
                epics.insert(0, root_ep)
    except Exception:  # noqa: BLE001
        return _scan_card_worktree_metadata_light(root)

    for ep in epics:
        try:
            cards, _ = epic_mod.load_cards(ep)
        except Exception:  # noqa: BLE001
            continue
        for cid, card in cards.items():
            if card.error:
                continue
            uid = f"{ep.name}/{cid}"
            statuses_by_uid[uid] = card.status
            bare_counts[cid] = bare_counts.get(cid, 0) + 1
            bare_statuses[cid] = card.status
            raw_wt = card.opt("worktree")
            if raw_wt:
                cand = Path(str(raw_wt).strip()).expanduser()
                if not cand.is_absolute():
                    cand = primary / cand
                worktrees_by_uid[uid] = str(cns_worktree._realpath_path(cand))

    for cid, cnt in bare_counts.items():
        if cnt == 1:
            statuses_by_uid[cid] = bare_statuses[cid]
    return statuses_by_uid, worktrees_by_uid


def _scan_worktree_hygiene_doc08(
    root: Path,
    *,
    epic_mod: Any | None = None,
) -> list[dict[str, Any]]:
    """Run squash-merge-safe DOC-08 linked worktree, split-brain _eos/, and closed-card GC checks."""
    findings: list[dict[str, Any]] = []
    if not _has_local_git_root(root):
        return findings
    discovered = cns_worktree.discover_worktrees(root)
    if not discovered:
        return findings

    card_statuses, card_worktrees = _collect_card_worktree_metadata(root, epic_mod=epic_mod)
    unmerged_wts: list[dict[str, Any]] = []
    split_brain_wts: list[dict[str, Any]] = []
    closed_bound_wts: list[dict[str, Any]] = []

    for wt in discovered:
        if wt.get("is_primary") or wt.get("bare"):
            continue
        wt_path = str(wt.get("path") or "")
        wt_branch = str(wt.get("branch") or "(detached)")
        bound_card = cns_worktree._match_bound_card_id(wt, card_statuses, card_worktrees)
        bound_status = str(card_statuses.get(bound_card) or "").strip().lower() if bound_card else ""

        if not wt.get("exists"):
            if bound_card and bound_status in cns_worktree.CLOSED_CARD_STATUSES:
                closed_bound_wts.append(
                    {
                        "path": wt_path,
                        "branch": wt_branch,
                        "provider": wt.get("provider"),
                        "bound_card": bound_card,
                        "card_status": bound_status,
                        "prunable": bool(wt.get("prunable")),
                    }
                )
            continue

        dirty_count = int(wt.get("dirty_files") or 0)
        dirty_eos = list(wt.get("dirty_eos_files") or [])
        split_brain = bool(wt.get("split_brain_eos_diff"))
        active_op = wt.get("active_git_op")
        merge_res = cns_worktree.verify_branch_merged(
            root,
            wt_path,
            branch=wt.get("branch"),
            head_sha=wt.get("head_sha"),
            target_branch=wt.get("target_branch"),
        )
        is_merged = bool(merge_res.get("merged"))

        if split_brain:
            split_brain_wts.append(
                {
                    "path": wt_path,
                    "branch": wt_branch,
                    "provider": wt.get("provider"),
                    "dirty_eos_files": dirty_eos,
                }
            )

        non_eos_dirty = max(0, dirty_count - len(dirty_eos))
        raw_ahead = int(wt.get("ahead_commits") or 0)
        eff_ahead = 0 if is_merged else raw_ahead

        if non_eos_dirty > 0 or active_op is not None or (dirty_count == 0 and not is_merged and eff_ahead > 0):
            unmerged_wts.append(
                {
                    "path": wt_path,
                    "branch": wt_branch,
                    "provider": wt.get("provider"),
                    "ahead_commits": eff_ahead,
                    "dirty_files": dirty_count,
                    "active_git_op": active_op,
                    "merge_method": merge_res.get("method"),
                }
            )
        elif dirty_count == 0 and active_op is None and is_merged:
            if bound_card and bound_status in cns_worktree.CLOSED_CARD_STATUSES:
                closed_bound_wts.append(
                    {
                        "path": wt_path,
                        "branch": wt_branch,
                        "provider": wt.get("provider"),
                        "bound_card": bound_card,
                        "card_status": bound_status,
                        "merge_method": merge_res.get("method"),
                    }
                )

    if unmerged_wts:
        sample_wt = ", ".join(
            f"{w['branch']} ({w['ahead_commits']} unmerged, {w['dirty_files']} dirty)"
            for w in unmerged_wts[:5]
        )
        findings.append(
            {
                "code": "DOC-08",
                "category": "unmerged_worktrees",
                "severity": "warning",
                "path": ".git/worktrees",
                "summary": (
                    f"{len(unmerged_wts)} linked git worktree(s) have unmerged commits or uncommitted changes "
                    f"lying around ({sample_wt})."
                ),
                "recommendation": (
                    "Inspect `epic.py worktree list` (or `git worktree list`), merge or rewind verified "
                    "commits into the primary checkout before marking cards done, and clean up merged worktrees "
                    "with `epic.py worktree gc --dry-run`."
                ),
                "details": {"worktrees": unmerged_wts[:10]},
            }
        )

    if split_brain_wts:
        sample_sb = ", ".join(
            f"{w['branch']} ({', '.join(w['dirty_eos_files'][:3])})"
            for w in split_brain_wts[:5]
        )
        findings.append(
            {
                "code": "DOC-08",
                "category": "split_brain_eos_diff",
                "severity": "warning",
                "path": ".git/worktrees",
                "summary": (
                    f"{len(split_brain_wts)} linked git worktree(s) have uncommitted `_eos/` modifications "
                    f"(split_brain_eos_diff): {sample_sb}."
                ),
                "recommendation": (
                    "SwarmCNS state updates should route to the primary checkout via `--git-common-dir`; "
                    "reconcile and clean dirty `_cns/` / `_eos/` changes inside linked worktrees before merging."
                ),
                "details": {"worktrees": split_brain_wts[:10]},
            }
        )

    if closed_bound_wts:
        sample_closed = ", ".join(
            f"{w['bound_card']} ({w['card_status']}) -> {w['branch']}"
            for w in closed_bound_wts[:5]
        )
        findings.append(
            {
                "code": "DOC-08",
                "category": "stale_closed_worktrees",
                "severity": "warning",
                "path": ".git/worktrees",
                "summary": (
                    f"{len(closed_bound_wts)} closed card(s) remain bound to clean merged linked worktree(s): "
                    f"{sample_closed}."
                ),
                "recommendation": (
                    f"Run `python3 {cns_config.resolve_runtime_dir(root).name}/epic.py worktree gc --dry-run` (then `--confirm`) to safely remove "
                    "clean merged worktrees, or run `cns status <ID> done --clear-worktree`."
                ),
                "details": {"worktrees": closed_bound_wts[:10]},
            }
        )

    return findings


def _scan_finops_hygiene_doc15(
    root: Path,
    *,
    fix_permissions: bool = False,
    reprice_records: bool = False,
) -> tuple[list[dict[str, Any]], list[str], dict[str, Any]]:
    """Run DOC-15 FinOps local ledger Git-tracking, .gitignore, 0o600, and pricing staleness checks."""
    findings: list[dict[str, Any]] = []
    applied: list[str] = []

    doc15_local_dir_name = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local").name
    ls_proc = subprocess.run(
        ["git", "-C", str(root), "ls-files", "--", *FINOPS_LOCAL_FILES],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    if ls_proc.returncode == 0:
        tracked = [ln.strip() for ln in ls_proc.stdout.splitlines() if ln.strip()]
        if tracked:
            tracked_dir_hint = ".eos-local/" if all(p.startswith(".eos-local/") for p in tracked) else f"{doc15_local_dir_name}/"
            findings.append(
                {
                    "code": "DOC-15",
                    "category": "finops_local_tracked",
                    "severity": "error",
                    "path": ", ".join(tracked[:5]),
                    "summary": (
                        f"FinOps local file(s) are tracked in Git ({', '.join(tracked[:5])}), "
                        "risking leakage of local usage/cost telemetry or custom pricing."
                    ),
                    "recommendation": (
                        "Untrack immediately with `git rm --cached "
                        + " ".join(tracked[:3])
                        + f"` and ensure `{tracked_dir_hint}` is listed in `.gitignore`."
                    ),
                    "details": {"tracked_files": tracked[:10]},
                }
            )

    existing_finops: list[tuple[str, Path]] = []
    for rel in FINOPS_LOCAL_FILES:
        cand = root / rel
        if cand.is_file() and not cand.is_symlink():
            existing_finops.append((rel, cand))

    missing_gi = _find_missing_gitignore_entries(root)
    missing_finops_dirs = [
        d for d in (".cns-local/", ".eos-local/")
        if any(rel.startswith(d) for rel, _ in existing_finops) and d in missing_gi
    ]
    if missing_finops_dirs:
        findings.append(
            {
                "code": "DOC-15",
                "category": "finops_gitignore",
                "severity": "warning",
                "path": ".gitignore",
                "summary": (
                    f"FinOps local files exist under `{', '.join(missing_finops_dirs)}`, "
                    f"but `.gitignore` does not cover `{', '.join(missing_finops_dirs)}`."
                ),
                "recommendation": f"Add `{'` and `'.join(missing_finops_dirs)}` to `.gitignore` or run `python3 cns/epic.py doctor --fix-gitignore`.",
                "details": {"files": [rel for rel, _ in existing_finops]},
            }
        )

    if os.name != "nt":
        for rel, cand in existing_finops:
            try:
                mode_bits = cand.stat().st_mode & 0o777
            except OSError:
                continue
            if mode_bits & 0o077:
                if fix_permissions:
                    try:
                        os.chmod(cand, 0o600)
                        applied.append(
                            f"Tightened permissions on {rel} from 0o{mode_bits:03o} to 0o600"
                        )
                        continue
                    except OSError:
                        pass
                findings.append(
                    {
                        "code": "DOC-15",
                        "category": "finops_permissions",
                        "severity": "warning",
                        "path": rel,
                        "summary": (
                            f"FinOps local file `{rel}` has broad permissions "
                            f"(0o{mode_bits:03o}; expected 0o600)."
                        ),
                        "recommendation": (
                            f"Tighten permissions with `chmod 600 {rel}` (or run doctor with `--fix`)."
                        ),
                        "auto_fixable": True,
                        "details": {"mode_octal": f"0o{mode_bits:03o}"},
                    }
                )

    pricing_status = cns_finops.check_pricing_staleness(repo_root=root)
    if bool(pricing_status.get("uses_fallback")) and bool(pricing_status.get("is_stale")):
        findings.append(
            {
                "code": "DOC-15",
                "category": "finops_pricing_stale",
                "severity": "warning",
                "path": f"{doc15_local_dir_name}/pricing.json",
                "summary": (
                    f"FinOps pricing uses `DEFAULT_PRICING_FALLBACK` (effective {pricing_status.get('effective_date')}) "
                    f"which is {pricing_status.get('age_days')} days old (exceeds "
                    f"{pricing_status.get('stale_after_days')}-day staleness window)."
                ),
                "recommendation": (
                    f"Create `{doc15_local_dir_name}/pricing.json` (per-repo) or `~/.cns/pricing.json` (global) "
                    "with current model rates or `billing_mode: \"subscription\"` / `\"local\"` overrides."
                ),
                "details": pricing_status,
            }
        )

    rollup_p = cns_finops.finops_rollup_path(root)
    ledger_p = cns_finops.cns_device.usage_ledger_path(root)
    if (rollup_p.is_file() or ledger_p.is_file()) and reprice_records:
        try:
            rep_res = cns_finops.reprice_unpriced_records(root, dry_run=False)
            n_ev = int(rep_res.get("repriced_events") or 0)
            n_bk = int(rep_res.get("repriced_buckets") or 0)
            if n_ev > 0 or n_bk > 0:
                models_lbl = ", ".join(rep_res.get("repriced_models") or [])
                applied.append(
                    f"Re-priced {n_ev} ledger event(s) and {n_bk} rollup bucket(s) against current rates ({models_lbl})"
                )
        except (ValueError, OSError):
            pass
    if rollup_p.is_file() or ledger_p.is_file():
        try:
            model_audit = cns_finops.summarize_unpriced_and_prefix_models(root)
        except (ValueError, OSError):
            model_audit = {}
        up_models = model_audit.get("unpriced_models") or []
        pf_models = model_audit.get("prefix_fallback_models") or []
        if up_models or pf_models:
            parts: list[str] = []
            if up_models:
                parts.append(
                    f"unpriced model(s) [{', '.join(up_models)}] "
                    f"({int(model_audit.get('unpriced_events') or 0)} event(s), "
                    f"{int(model_audit.get('unpriced_tokens') or 0)} tokens)"
                )
            if pf_models:
                parts.append(
                    f"prefix-fallback model(s) [{', '.join(pf_models)}] "
                    f"({int(model_audit.get('prefix_fallback_events') or 0)} event(s))"
                )
            active_rel = (
                ".cns-local/usage_ledger.json"
                if ledger_p.is_file() and ".cns-local" in ledger_p.parts
                else (".cns-local/finops_rollup.json" if ".cns-local" in rollup_p.parts else ".cns-local/pricing.json")
            )
            findings.append(
                {
                    "code": "DOC-15",
                    "category": "finops_unpriced_models",
                    "severity": "warning",
                    "path": active_rel,
                    "summary": (
                        "FinOps telemetry includes " + " and ".join(parts) + "."
                    ),
                    "recommendation": (
                        "Add explicit rates (or `billing_mode: \"subscription\"` / `\"local\"`) for these "
                        "models in `.cns-local/pricing.json` or `~/.cns/pricing.json`."
                    ),
                    "details": model_audit,
                }
            )

    return findings, applied, pricing_status


def _scan_wake_triggers_doc16(root: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run read-only DOC-16 ``wake_on:`` conditional trigger health & readiness scan."""
    findings: list[dict[str, Any]] = []
    try:
        scan_res = cns_triggers.scan_repo_wake_triggers(root, exclude_private=False)
    except Exception as exc:  # noqa: BLE001
        findings.append(
            {
                "code": "DOC-16",
                "category": "wake_on_scan_error",
                "severity": "warning",
                "path": "specs/",
                "summary": f"Failed to scan wake_on triggers: {exc}",
                "recommendation": "Inspect epic card frontmatter YAML syntax under specs/ or private streams.",
            }
        )
        return findings, {}

    summary = scan_res.get("summary") if isinstance(scan_res.get("summary"), dict) else {}
    invalid_items = [x for x in (scan_res.get("invalid_triggers") or []) if isinstance(x, dict)]
    woken_items = [x for x in (scan_res.get("woken_candidates") or []) if isinstance(x, dict)]

    for inv in invalid_items:
        cid = str(inv.get("card_id") or "").strip() or "unknown"
        eid = str(inv.get("epic_id") or "").strip() or "epic"
        card_path = str(inv.get("card_path") or f"{eid}/{cid}")
        errs = [str(e) for e in (inv.get("errors") or []) if str(e).strip()]
        err_msg = "; ".join(errs) if errs else str(inv.get("summary") or "Invalid wake_on trigger schema.")
        findings.append(
            {
                "code": "DOC-16",
                "category": "wake_on_invalid_schema",
                "severity": "error",
                "path": card_path,
                "summary": f"Card {eid}/{cid} has invalid wake_on trigger: {err_msg}",
                "recommendation": (
                    f"Fix or remove `wake_on:` on `{card_path}` (allowed keys: date, epic_complete, card_done, "
                    "git_tag, sentinel_ready, mode, snoozed_until; forbidden on closed cards)."
                ),
                "details": {
                    "epic_id": eid,
                    "card_id": cid,
                    "errors": errs,
                },
            }
        )

    inactive_warns = int(summary.get("inactive_warnings_count") or 0)
    if inactive_warns > 0:
        findings.append(
            {
                "code": "DOC-16",
                "category": "wake_on_status_warning",
                "severity": "warning",
                "path": "specs/",
                "summary": (
                    f"{inactive_warns} active/unheld card(s) carry `wake_on:` without `status: deferred` "
                    "or `hold: true` (trigger has no effect until deferred or held)."
                ),
                "recommendation": (
                    "Either defer/hold those cards (`status: deferred` or `hold: true`) or remove `wake_on:`."
                ),
                "details": {"inactive_warnings_count": inactive_warns},
            }
        )

    if woken_items:
        sample = ", ".join(
            f"{w.get('epic_id')}/{w.get('card_id')}"
            for w in woken_items[:6]
        )
        findings.append(
            {
                "code": "DOC-16",
                "category": "wake_on_ready_candidates",
                "severity": "info",
                "path": "specs/",
                "summary": (
                    f"PASS: {len(woken_items)} deferred/held card(s) have met `wake_on:` conditions "
                    f"and are ready for human wake ({sample})."
                ),
                "recommendation": (
                    "Review ready-to-wake candidates via `python3 cns/epic.py ready` or Dashboard Owner Inbox "
                    "(triggers are read-only and never auto-claim cards)."
                ),
                "details": {
                    "woken_count": len(woken_items),
                    "candidates": [
                        {
                            "epic_id": str(w.get("epic_id") or ""),
                            "card_id": str(w.get("card_id") or ""),
                            "summary": str(w.get("summary") or ""),
                        }
                        for w in woken_items[:15]
                    ],
                },
            }
        )

    return findings, summary


_AUTOPILOT_LOCAL_FILES_DOC17: tuple[str, ...] = (
    "kill_switch.json",
    "results_ledger.json",
    "reflex_state.json",
    "skill_observations.json",
    "admitted_skills.json",
    "external_skill_proposals.json",
    "policy.json",
)


def _is_pid_alive_doc17(pid: int) -> bool:
    """Return True if local OS process ``pid`` exists (and is not a Linux zombie)."""
    if pid <= 1:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False

    proc_stat = Path(f"/proc/{pid}/stat")
    try:
        if proc_stat.is_file():
            raw = proc_stat.read_text(encoding="utf-8", errors="replace")
            rparen = raw.rfind(")")
            if rparen != -1:
                rest = raw[rparen + 2 :].split()
                if rest and rest[0] == "Z":
                    return False
    except OSError:
        pass
    return True


def _scan_autopilot_health_doc17(root: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run strictly read-only DOC-17 Autopilot Kernel, Reflex, Admitted Skills & Kill-Switch scan."""
    findings: list[dict[str, Any]] = []
    for cand_name in (".cns-local", ".eos-local"):
        cand_dir = root / cand_name
        if os.path.islink(str(cand_dir)) or cand_dir.is_symlink():
            findings.append(
                {
                    "code": "DOC-17",
                    "category": "autopilot_local_symlink",
                    "severity": "error",
                    "path": cand_name,
                    "summary": f"Local Autopilot state directory `{cand_name}` is a symlink (fail-closed).",
                    "recommendation": f"Remove the `{cand_name}` symlink and use a real directory owned by the local user.",
                }
            )
            return findings, {
                "kill_switch_active": False,
                "admitted_skills_ok": True,
                "admitted_skills_verified": 0,
                "reflex_state_corrupt": False,
                "reflex_saturated_targets": [],
                "orphaned_autopilot_pids": [],
                "permission_warnings": [],
            }
    local_dir = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local")
    local_dir_name = local_dir.name
    runtime_dir_name = cns_config.resolve_runtime_dir(root).name
    local_dir_is_symlink = False

    summary: dict[str, Any] = {
        "kill_switch_active": False,
        "admitted_skills_ok": True,
        "admitted_skills_verified": 0,
        "reflex_state_corrupt": False,
        "reflex_saturated_targets": [],
        "orphaned_autopilot_pids": [],
        "permission_warnings": [],
    }

    if local_dir_is_symlink:
        findings.append(
            {
                "code": "DOC-17",
                "category": "autopilot_local_symlink",
                "severity": "error",
                "path": local_dir_name,
                "summary": f"Local Autopilot state directory `{local_dir_name}` is a symlink (fail-closed).",
                "recommendation": f"Remove the `{local_dir_name}` symlink and use a real directory owned by the local user.",
            }
        )
        return findings, summary

    # 1. File permissions & symlink hygiene on .cns-local/ (or legacy .eos-local/) Autopilot artifacts
    symlinked_files: set[str] = set()
    broad_perm_files: set[str] = set()
    if local_dir.is_dir():
        for fname in _AUTOPILOT_LOCAL_FILES_DOC17:
            cand = local_dir / fname
            rel_p = f"{local_dir_name}/{fname}"
            if os.path.islink(str(cand)) or cand.is_symlink():
                symlinked_files.add(fname)
                findings.append(
                    {
                        "code": "DOC-17",
                        "category": "autopilot_local_symlink",
                        "severity": "warning",
                        "path": rel_p,
                        "summary": f"Autopilot local file `{rel_p}` is a symlink (refused by fail-closed guards).",
                        "recommendation": f"Remove the symlink `{rel_p}` and let SwarmCNS recreate it as a regular 0o600 file.",
                    }
                )
                continue
            if cand.is_file() and os.name != "nt":
                try:
                    mode_bits = cand.stat().st_mode & 0o777
                except OSError:
                    continue
                if mode_bits & 0o077:
                    broad_perm_files.add(fname)
                    summary["permission_warnings"].append(rel_p)
                    findings.append(
                        {
                            "code": "DOC-17",
                            "category": "autopilot_local_permissions",
                            "severity": "warning",
                            "path": rel_p,
                            "summary": (
                                f"Autopilot local file `{rel_p}` has broad permissions "
                                f"(0o{mode_bits:03o}; expected 0o600)."
                            ),
                            "recommendation": f"Tighten permissions with `chmod 600 {rel_p}`.",
                            "details": {"mode_octal": f"0o{mode_bits:03o}"},
                        }
                    )

    # 2. Kill-switch state (warning if active; error if JSON corrupted)
    ks_path = local_dir / "kill_switch.json"
    ks_rel = f"{local_dir_name}/kill_switch.json"
    if ks_path.exists() and "kill_switch.json" not in symlinked_files:
        try:
            ks_state = cns_board.get_kill_switch_state(root)
            summary["kill_switch_active"] = bool(ks_state.get("active", False))
            if ks_state.get("corrupted"):
                findings.append(
                    {
                        "code": "DOC-17",
                        "category": "kill_switch_corrupt",
                        "severity": "error",
                        "path": ks_rel,
                        "summary": str(ks_state.get("reason") or f"Corrupt {ks_rel} (fail-closed active)."),
                        "recommendation": f"Inspect `{ks_rel}` and run `python3 {runtime_dir_name}/epic.py kill-switch clear --reason \"...\"` once verified safe.",
                    }
                )
            elif ks_state.get("active"):
                reason = str(ks_state.get("reason") or "no reason recorded")
                actor = str(ks_state.get("actor") or "unknown")
                findings.append(
                    {
                        "code": "DOC-17",
                        "category": "kill_switch_active",
                        "severity": "warning",
                        "path": ks_rel,
                        "summary": f"Global Autopilot kill-switch is currently ACTIVE (actor={actor}, reason={reason}).",
                        "recommendation": (
                            f"Confirm the incident is resolved, then run `python3 {runtime_dir_name}/epic.py kill-switch clear --reason \"...\"` "
                            f"and `python3 {runtime_dir_name}/epic.py board resume`."
                        ),
                        "details": {
                            "actor": actor,
                            "reason": reason,
                            "triggered_at": ks_state.get("triggered_at"),
                        },
                    }
                )
        except Exception as exc:  # noqa: BLE001
            findings.append(
                {
                    "code": "DOC-17",
                    "category": "kill_switch_corrupt",
                    "severity": "error",
                    "path": ks_rel,
                    "summary": f"Failed to inspect `{ks_rel}`: {exc}",
                    "recommendation": f"Inspect `{ks_rel}` for valid JSON.",
                }
            )

    # 3. Admitted skills SHA-256 verification & skill_observations integrity
    skills_path = local_dir / "admitted_skills.json"
    skills_rel = f"{local_dir_name}/admitted_skills.json"
    if skills_path.exists() and "admitted_skills.json" not in symlinked_files:
        ver = cns_skills.verify_admitted_skills(root, exclude_private=False)
        summary["admitted_skills_verified"] = int(ver.get("verified_count") or 0)
        if not ver.get("ok") or ver.get("tampered"):
            tampered = list(ver.get("tampered") or [])
            only_perm_err = (
                "admitted_skills.json" in broad_perm_files
                and tampered
                and all(
                    t.get("skill_id") == "*"
                    and all("Unsafe permissions" in str(r) for r in (t.get("reasons") or []))
                    for t in tampered
                )
            )
            if not only_perm_err:
                summary["admitted_skills_ok"] = False
                findings.append(
                    {
                        "code": "DOC-17",
                        "category": "admitted_skills_tampered",
                        "severity": "error",
                        "path": skills_rel,
                        "summary": (
                            f"Admitted skills SHA-256/safety verification failed ({len(tampered)} entry/entries): "
                            f"{'; '.join(ver.get('errors') or [])[:240]}"
                        ),
                        "recommendation": f"Run `python3 {runtime_dir_name}/epic.py skills verify` and revoke any tampered skills with `cns skills revoke <SKILL_ID>`.",
                        "details": {"tampered": tampered[:10]},
                    }
                )

    obs_path = local_dir / "skill_observations.json"
    obs_rel = f"{local_dir_name}/skill_observations.json"
    if obs_path.exists() and "skill_observations.json" not in symlinked_files:
        try:
            cns_skills.list_observations(root, limit=1, include_fenced=False)
        except Exception as exc:  # noqa: BLE001
            if "Unsafe permissions" not in str(exc):
                findings.append(
                    {
                        "code": "DOC-17",
                        "category": "skill_observations_corrupt",
                        "severity": "error",
                        "path": obs_rel,
                        "summary": f"Skill observations store `{obs_rel}` is invalid: {exc}",
                        "recommendation": f"Inspect `{obs_rel}` and repair or reset malformed JSON.",
                    }
                )

    ext_prop_path = local_dir / "external_skill_proposals.json"
    ext_prop_rel = f"{local_dir_name}/external_skill_proposals.json"
    if ext_prop_path.exists() and "external_skill_proposals.json" not in symlinked_files:
        try:
            cns_skills.list_external_skill_proposals(root, limit=1, include_fenced=False)
        except Exception as exc:  # noqa: BLE001
            if "Unsafe permissions" not in str(exc):
                findings.append(
                    {
                        "code": "DOC-17",
                        "category": "external_skill_proposals_corrupt",
                        "severity": "error",
                        "path": ext_prop_rel,
                        "summary": f"External skill proposals store `{ext_prop_rel}` is invalid: {exc}",
                        "recommendation": f"Inspect `{ext_prop_rel}` and repair or reset malformed JSON.",
                    }
                )

    # 4. ResultsLedger integrity
    ledger_path = local_dir / "results_ledger.json"
    ledger_rel = f"{local_dir_name}/results_ledger.json"
    if ledger_path.exists() and "results_ledger.json" not in symlinked_files:
        try:
            cns_autopilot_kernel.ResultsLedger(root).load()
        except Exception as exc:  # noqa: BLE001
            if "Unsafe permissions" not in str(exc):
                findings.append(
                    {
                        "code": "DOC-17",
                        "category": "results_ledger_corrupt",
                        "severity": "error",
                        "path": ledger_rel,
                        "summary": f"Autopilot ResultsLedger `{ledger_rel}` is invalid: {exc}",
                        "recommendation": f"Inspect `{ledger_rel}` for JSON corruption.",
                    }
                )

    # 5. Reflex state corruption & hop-storm saturation
    reflex_state_rel = f"{local_dir_name}/reflex_state.json"
    reflex_yaml_rel = f"{local_dir_name}/reflex.yaml"
    try:
        rstat = cns_reflex.get_reflex_status(root, exclude_private=False)
        if rstat.get("state_corrupt") and "reflex_state.json" not in symlinked_files:
            summary["reflex_state_corrupt"] = True
            findings.append(
                {
                    "code": "DOC-17",
                    "category": "reflex_state_corrupt",
                    "severity": "error",
                    "path": reflex_state_rel,
                    "summary": f"Local reflex state `{reflex_state_rel}` is corrupted or unreadable.",
                    "recommendation": f"Run `python3 {runtime_dir_name}/epic.py reflex reset` after inspecting `{reflex_state_rel}`.",
                }
            )
        for cw in rstat.get("config_warnings") or []:
            findings.append(
                {
                    "code": "DOC-17",
                    "category": "reflex_config_warning",
                    "severity": "warning",
                    "path": reflex_yaml_rel,
                    "summary": f"Reflex configuration warning: {cw}",
                    "recommendation": f"Inspect `{reflex_yaml_rel}` and remove invalid or forbidden executable rule keys.",
                }
            )
        max_hops = int((rstat.get("config") or {}).get("max_reflex_hops") or cns_reflex.DEFAULT_MAX_REFLEX_HOPS)
        hop_counts = rstat.get("hop_counts") or {}
        saturated = [
            (str(k), int(v))
            for k, v in hop_counts.items()
            if isinstance(v, int) and not isinstance(v, bool) and int(v) >= max_hops
        ]
        if saturated:
            summary["reflex_saturated_targets"] = [{"target": k, "hops": v} for k, v in saturated[:20]]
            sample_t = ", ".join(f"{k} ({v}/{max_hops})" for k, v in saturated[:5])
            findings.append(
                {
                    "code": "DOC-17",
                    "category": "reflex_hop_storm_saturated",
                    "severity": "warning",
                    "path": reflex_state_rel,
                    "summary": f"{len(saturated)} reflex target(s) reached hop-limit saturation ({sample_t}).",
                    "recommendation": f"Resolve the underlying recurring trigger failure, then run `python3 {runtime_dir_name}/epic.py reflex reset`.",
                    "details": {
                        "max_reflex_hops": max_hops,
                        "saturated_targets": summary["reflex_saturated_targets"],
                    },
                }
            )
    except Exception as exc:  # noqa: BLE001
        findings.append(
            {
                "code": "DOC-17",
                "category": "reflex_status_error",
                "severity": "warning",
                "path": reflex_state_rel,
                "summary": f"Failed to inspect local reflex state: {exc}",
                "recommendation": f"Inspect `{reflex_state_rel}` and `{reflex_yaml_rel}`.",
            }
        )

    # 6. Orphaned dead Autopilot PIDs in .cns-board/presence.json (or .eos-board/presence.json)
    agents: list[dict[str, Any]] = []
    presence_probe_ok = True
    bdir_pres = cns_config.resolve_repo_state_dir(root, ".cns-board", ".eos-board")
    if bdir_pres.is_dir() and not bdir_pres.is_symlink():
        try:
            agents = cns_board.list_agent_registry(root, include_inactive=True, exclude_private=False)
        except Exception as exc:  # noqa: BLE001
            presence_probe_ok = False
            findings.append(
                {
                    "code": "DOC-17",
                    "category": "autopilot_presence_probe_error",
                    "severity": "warning",
                    "path": ".eos-board/presence.json",
                    "summary": f"Failed to inspect Autopilot presence registry: {exc}",
                    "recommendation": "Inspect `.eos-board/presence.json` and board state for corruption.",
                }
            )
    if presence_probe_ok:
        try:
            orphans: list[dict[str, Any]] = []
            local_host = cns_board._current_host()
            for rec in agents:
                if rec.get("managed_by_autopilot") is not True:
                    continue
                st = str(rec.get("status") or "").strip().lower()
                if st not in ("active", "paused"):
                    continue
                rec_host = str(rec.get("host") or "").strip()
                if rec_host and rec_host != local_host:
                    continue
                pid = rec.get("pid")
                if isinstance(pid, int) and not isinstance(pid, bool) and pid > 1:
                    if not _is_pid_alive_doc17(pid):
                        orphans.append(
                            {
                                "agent": str(rec.get("agent") or ""),
                                "pid": pid,
                                "pgid": rec.get("pgid"),
                                "status": st,
                            }
                        )
            if orphans:
                summary["orphaned_autopilot_pids"] = orphans[:20]
                sample_o = ", ".join(f"{o['agent']} (pid={o['pid']})" for o in orphans[:5])
                findings.append(
                    {
                        "code": "DOC-17",
                        "category": "orphaned_autopilot_pid",
                        "severity": "warning",
                        "path": ".eos-board/presence.json",
                        "summary": f"{len(orphans)} managed Autopilot agent(s) in presence.json have dead PIDs ({sample_o}).",
                        "recommendation": "Clear stale Autopilot presence or run `python3 cns/epic.py kill-switch trigger --reason \"reap stale\"` + `clear`.",
                        "details": {"orphans": orphans[:20]},
                    }
                )
        except Exception as exc:  # noqa: BLE001
            findings.append(
                {
                    "code": "DOC-17",
                    "category": "autopilot_presence_probe_error",
                    "severity": "warning",
                    "path": ".eos-board/presence.json",
                    "summary": f"Failed scanning Autopilot presence records for orphaned PIDs: {exc}",
                    "recommendation": "Inspect `.eos-board/presence.json` and running process state.",
                }
            )

    return findings, summary


STALE_LOCK_GATE_DECISIONS: tuple[str, ...] = (
    "allow_unlink_stale_lock",
    "deny_missing_explicit_fix_flag",
    "deny_not_in_lock_allowlist",
    "deny_symlink_or_hardlink",
    "deny_lock_too_fresh",
    "deny_active_writer_or_probe_error",
    "deny_inode_changed_toctou",
)

_DOC18_TOP_ALLOWLIST_LOCKS: frozenset[str] = frozenset(
    {
        "index.lock",
        "HEAD.lock",
        "packed-refs.lock",
        "shallow.lock",
        "config.lock",
    }
)
_DOC18_WORKTREE_ALLOWLIST_LOCKS: frozenset[str] = frozenset({"index.lock", "HEAD.lock"})
_DOC18_STALE_LOCK_SECONDS: float = 120.0
_DOC18_MID_OP_MARKERS: tuple[tuple[str, str], ...] = (
    ("MERGE_HEAD", "file"),
    ("CHERRY_PICK_HEAD", "file"),
    ("REBASE_HEAD", "file"),
    ("rebase-merge", "dir"),
    ("rebase-apply", "dir"),
)
_DOC18_GIT_MUTATING_SUBCOMMANDS: frozenset[str] = frozenset(
    {
        "add",
        "am",
        "apply",
        "checkout",
        "cherry-pick",
        "commit",
        "fetch",
        "fsck",
        "gc",
        "index-pack",
        "merge",
        "pack-refs",
        "pull",
        "push",
        "rebase",
        "reset",
        "stash",
        "switch",
        "unpack-objects",
        "update-ref",
        "worktree",
    }
)


def evaluate_stale_lock_gate(
    explicit_fix_flag: bool,
    in_lock_allowlist: bool,
    no_symlink_or_hardlink: bool,
    age_ge_120s: bool,
    no_active_writer: bool,
    inode_matched: bool,
) -> str:
    """Pure 64-state finite gate for DOC-18 stale Git lockfile removal (Lean 4 decidable).

    Returns ``"allow_unlink_stale_lock"`` iff ALL 6 booleans are ``True``;
    otherwise returns the exact fail-closed denial reason.
    """
    if not bool(explicit_fix_flag):
        return "deny_missing_explicit_fix_flag"
    if not bool(in_lock_allowlist):
        return "deny_not_in_lock_allowlist"
    if not bool(no_symlink_or_hardlink):
        return "deny_symlink_or_hardlink"
    if not bool(age_ge_120s):
        return "deny_lock_too_fresh"
    if not bool(no_active_writer):
        return "deny_active_writer_or_probe_error"
    if not bool(inode_matched):
        return "deny_inode_changed_toctou"
    return "allow_unlink_stale_lock"


def _is_allowlisted_git_lock_rel(rel_posix: str) -> bool:
    """Return True iff ``rel_posix`` (relative to a Git admin dir) is an allowlisted lockfile."""
    norm = str(rel_posix or "").strip().replace("\\", "/").lstrip("/")
    if not norm or ".." in norm.split("/"):
        return False
    if norm in _DOC18_TOP_ALLOWLIST_LOCKS:
        return True
    parts = norm.split("/")
    if any(p in ("", ".", "..") for p in parts):
        return False
    if len(parts) == 3 and parts[0] == "worktrees" and parts[2] in _DOC18_WORKTREE_ALLOWLIST_LOCKS:
        return True
    if (
        len(parts) >= 2
        and parts[0] == "refs"
        and parts[-1].endswith(".lock")
        and len(parts[-1]) > len(".lock")
    ):
        return True
    return False


def _check_no_symlink_components_doc18(base_dir: Path, rel_path: Path) -> bool:
    """Return True iff ``base_dir`` and every component of ``rel_path`` under it are symlink-free."""
    if ".." in rel_path.parts:
        return False
    try:
        base_st = os.lstat(base_dir)
    except OSError:
        return False
    if stat.S_ISLNK(base_st.st_mode) or not stat.S_ISDIR(base_st.st_mode):
        return False
    cur = base_dir
    parts = [p for p in rel_path.parts if p not in ("", ".")]
    for idx, part in enumerate(parts):
        cur = cur / part
        try:
            st = os.lstat(cur)
        except OSError:
            return False
        if stat.S_ISLNK(st.st_mode):
            return False
        if idx < len(parts) - 1 and not stat.S_ISDIR(st.st_mode):
            return False
    try:
        base_real = Path(os.path.realpath(str(base_dir)))
        target_real = Path(os.path.realpath(str(cur)))
        return target_real.is_relative_to(base_real)
    except OSError:
        return False


def _resolve_git_dirs_doc18(root: Path) -> tuple[Path | None, Path | None, list[dict[str, Any]]]:
    """Safely resolve ``(current_git_dir, common_git_dir, findings)`` without following symlinks."""
    findings: list[dict[str, Any]] = []
    dot_git = root / ".git"
    try:
        dot_st = os.lstat(dot_git)
    except OSError:
        return None, None, findings

    if stat.S_ISLNK(dot_st.st_mode):
        findings.append(
            {
                "code": "DOC-18",
                "category": "unsafe_git_dir_symlink",
                "severity": "warning",
                "path": ".git",
                "summary": "Repository `.git` entry is a symlink; DOC-18 refuses to follow symlinked Git admin dirs.",
                "recommendation": "Replace symlinked `.git` with a real `.git` directory or linked-worktree `gitdir:` file.",
                "auto_fixable": False,
            }
        )
        return None, None, findings

    if stat.S_ISDIR(dot_st.st_mode):
        return dot_git, dot_git, findings

    if not stat.S_ISREG(dot_st.st_mode):
        return None, None, findings

    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(dot_git), flags)
    except OSError as exc:
        findings.append(
            {
                "code": "DOC-18",
                "category": "broken_worktree_gitdir",
                "severity": "warning",
                "path": ".git",
                "summary": f"Linked worktree `.git` file is unreadable ({exc}).",
                "recommendation": "Run `git worktree repair` from the primary checkout or inspect `.git`.",
                "auto_fixable": False,
            }
        )
        return None, None, findings
    try:
        raw_bytes = os.read(fd, 4096)
    finally:
        os.close(fd)

    text = raw_bytes.decode("utf-8", errors="replace")
    raw_gd = ""
    for ln in text.splitlines():
        if ln.lower().startswith("gitdir:"):
            raw_gd = ln.split(":", 1)[1].strip()
            break
    if not raw_gd:
        findings.append(
            {
                "code": "DOC-18",
                "category": "broken_worktree_gitdir",
                "severity": "warning",
                "path": ".git",
                "summary": "`.git` file is missing a `gitdir:` pointer.",
                "recommendation": "Run `git worktree repair` from the primary checkout.",
                "auto_fixable": False,
            }
        )
        return None, None, findings

    cand = Path(raw_gd)
    if not cand.is_absolute():
        cand = root / cand
    current_git_dir = Path(os.path.normpath(str(cand)))
    try:
        cur_st = os.lstat(current_git_dir)
    except OSError:
        findings.append(
            {
                "code": "DOC-18",
                "category": "broken_worktree_gitdir",
                "severity": "warning",
                "path": ".git",
                "summary": f"Linked worktree `.git` gitdir points to missing path `{current_git_dir}`.",
                "recommendation": "Run `git worktree repair` or `git worktree prune` from the primary checkout.",
                "auto_fixable": False,
                "details": {"gitdir": str(current_git_dir)},
            }
        )
        return None, None, findings

    if stat.S_ISLNK(cur_st.st_mode) or not stat.S_ISDIR(cur_st.st_mode):
        findings.append(
            {
                "code": "DOC-18",
                "category": "broken_worktree_gitdir",
                "severity": "warning",
                "path": ".git",
                "summary": f"Linked worktree `.git` gitdir `{current_git_dir}` is not a regular directory.",
                "recommendation": "Inspect `.git` and run `git worktree repair`.",
                "auto_fixable": False,
                "details": {"gitdir": str(current_git_dir)},
            }
        )
        return None, None, findings

    common_git_dir = current_git_dir
    commondir_file = current_git_dir / "commondir"
    try:
        cd_st = os.lstat(commondir_file)
        if stat.S_ISREG(cd_st.st_mode) and not stat.S_ISLNK(cd_st.st_mode):
            cd_fd = os.open(str(commondir_file), flags)
            try:
                cd_raw = os.read(cd_fd, 4096).decode("utf-8", errors="replace").strip()
            finally:
                os.close(cd_fd)
            if cd_raw:
                cd_path = Path(cd_raw)
                if not cd_path.is_absolute():
                    cd_path = current_git_dir / cd_path
                cand_common = Path(os.path.normpath(str(cd_path)))
                try:
                    c_st = os.lstat(cand_common)
                    if stat.S_ISDIR(c_st.st_mode) and not stat.S_ISLNK(c_st.st_mode):
                        common_git_dir = cand_common
                except OSError:
                    pass
    except OSError:
        pass

    return current_git_dir, common_git_dir, findings


def _read_linux_pid_cwd_doc18(pid_val: int) -> str | None:
    """Return resolved realpath of ``/proc/<pid>/cwd`` on Linux, or ``None`` fail-closed."""
    if not sys.platform.startswith("linux"):
        return None
    proc_cwd = f"/proc/{pid_val}/cwd"
    try:
        raw_target = os.readlink(proc_cwd)
    except OSError:
        return None
    if not raw_target or raw_target.endswith(" (deleted)") or not os.path.isabs(raw_target):
        return None
    try:
        return os.path.realpath(raw_target)
    except OSError:
        return None


def _read_regular_small_file_nofollow_doc18(path: Path, max_bytes: int = 4096) -> str | None:
    """Read a regular non-symlink single-line metadata file safely via ``O_NOFOLLOW``; return None on error/symlink/NUL."""
    try:
        st = os.lstat(path)
    except OSError:
        return None
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
        return None
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(path), flags)
    except OSError:
        return None
    try:
        raw_bytes = os.read(fd, max_bytes)
    except OSError:
        return None
    finally:
        os.close(fd)
    if b"\x00" in raw_bytes:
        return None
    raw = raw_bytes.decode("utf-8", errors="replace").strip()
    if not raw or "\x00" in raw or "\n" in raw or "\r" in raw:
        return None
    return raw


def _collect_related_git_targets_doc18(
    repo_root: Path,
    git_dir: Path,
) -> tuple[bool, list[str]]:
    """Return ``(ok, targets)`` for ``repo_root``, ``git_dir``, common dir, and all registered linked worktrees.

    Fails closed (``ok=False``) on any symlinked, unreadable, or corrupt ``commondir`` / ``worktrees/*/gitdir``.
    """
    try:
        real_repo = os.path.realpath(str(repo_root))
        real_git = os.path.realpath(str(git_dir))
    except (OSError, ValueError):
        return False, []
    target_list: list[str] = [real_repo, real_git]
    git_dir_p = Path(real_git)
    if real_git and git_dir_p.name == ".git":
        git_parent = str(git_dir_p.parent)
        if git_parent:
            target_list.append(git_parent)

    common_git_dir = git_dir_p
    commondir_file = git_dir_p / "commondir"
    try:
        has_commondir = os.path.lexists(str(commondir_file))
    except (OSError, ValueError):
        return False, []
    if has_commondir:
        raw_common = _read_regular_small_file_nofollow_doc18(commondir_file)
        if not raw_common:
            return False, []
        try:
            cand_common = Path(raw_common)
            if not cand_common.is_absolute():
                cand_common = git_dir_p / cand_common
            real_common = os.path.realpath(str(cand_common))
            if not real_common or not os.path.isdir(real_common):
                return False, []
        except (OSError, ValueError):
            return False, []
        common_git_dir = Path(real_common)
        target_list.append(real_common)
        if common_git_dir.name == ".git":
            common_parent = str(common_git_dir.parent)
            if common_parent:
                target_list.append(common_parent)

    wt_root = common_git_dir / "worktrees"
    try:
        wt_exists = os.path.lexists(str(wt_root))
    except (OSError, ValueError):
        return False, []
    if wt_exists:
        try:
            if os.path.islink(str(wt_root)) or not wt_root.is_dir():
                return False, []
            wt_entries = sorted(wt_root.iterdir())
        except (OSError, ValueError):
            return False, []
        for wt_admin in wt_entries:
            try:
                if wt_admin.is_symlink():
                    return False, []
                if not wt_admin.is_dir():
                    continue
                raw_gd = _read_regular_small_file_nofollow_doc18(wt_admin / "gitdir")
                if not raw_gd:
                    return False, []
                gd_path = Path(raw_gd)
                if not gd_path.is_absolute():
                    gd_path = wt_admin / gd_path
                wt_checkout = os.path.realpath(str(gd_path.parent))
                wt_dot_git = os.path.realpath(str(gd_path))
                if not wt_checkout:
                    return False, []
            except (OSError, ValueError):
                return False, []
            target_list.append(wt_checkout)
            if wt_dot_git:
                target_list.append(wt_dot_git)

    return True, list(dict.fromkeys(t for t in target_list if t))


def _is_unrelated_linux_git_cwd_doc18(
    pid_val: int,
    repo_root: Path,
    git_dir: Path,
) -> bool:
    """Return True ONLY when Linux ``/proc/<pid>/cwd`` proves ``pid_val`` is unrelated to ``repo_root``, ``git_dir``, and all linked worktrees."""
    real_cwd = _read_linux_pid_cwd_doc18(pid_val)
    if not real_cwd:
        return False
    ok, target_list = _collect_related_git_targets_doc18(repo_root, git_dir)
    if not ok or not target_list:
        return False
    for target in target_list:
        try:
            common = os.path.commonpath([real_cwd, target])
        except ValueError:
            return False
        if common == real_cwd or common == target:
            return False
    return True


def _probe_no_active_git_writer_doc18(
    lock_path: Path,
    git_dir: Path,
    repo_root: Path,
    *,
    ignore_pids: frozenset[int] = frozenset(),
) -> tuple[bool, str]:
    """Fail-closed active-writer probe combining ``lsof`` and ``ps``.

    Returns ``(True, reason)`` ONLY when open-handle and process probes confirm
    no live writer holds or targets ``lock_path``. Any probe error or ambiguity
    returns ``(False, reason)``.
    """
    lsof_confirmed = False
    lsof_reason = "lsof_unconfirmed"
    try:
        lsof_proc = subprocess.run(
            ["lsof", "-n", "-P", "-w", "-F", "pc", "--", str(lock_path)],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if lsof_proc.returncode == 0:
            open_pids: list[int] = []
            for ln in (lsof_proc.stdout or "").splitlines():
                if ln.startswith("p"):
                    try:
                        pid_val = int(ln[1:].strip())
                    except ValueError:
                        return False, "lsof_unparseable_pid"
                    if pid_val not in ignore_pids:
                        open_pids.append(pid_val)
            if open_pids:
                return False, f"lsof_active_writer:pids={open_pids[:5]}"
            if not (lsof_proc.stdout or "").strip():
                return False, "lsof_empty_rc0_ambiguous"
            lsof_confirmed = True
            lsof_reason = "lsof_clean"
        elif lsof_proc.returncode == 1:
            err_lines = [
                ln.strip()
                for ln in (lsof_proc.stderr or "").splitlines()
                if ln.strip() and "WARNING:" not in ln
            ]
            if err_lines:
                return False, f"lsof_probe_error:{err_lines[0][:120]}"
            lsof_confirmed = True
            lsof_reason = "lsof_clean"
        else:
            return False, f"lsof_exit_{lsof_proc.returncode}"
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"lsof_probe_error:{type(exc).__name__}"

    ps_confirmed = False
    ps_reason = "ps_unconfirmed"
    try:
        ps_proc = subprocess.run(
            ["ps", "-eo", "pid=,comm=,args="],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if ps_proc.returncode != 0:
            return False, f"ps_exit_{ps_proc.returncode}"
        rel_ok, related_targets = _collect_related_git_targets_doc18(repo_root, git_dir)
        target_tokens = tuple(
            dict.fromkeys(
                [
                    str(lock_path),
                    os.path.realpath(str(lock_path)),
                    str(git_dir),
                    os.path.realpath(str(git_dir)),
                    str(repo_root),
                    os.path.realpath(str(repo_root)),
                    *related_targets,
                ]
            )
        )
        self_pid = os.getpid()
        for raw_ln in (ps_proc.stdout or "").splitlines():
            line = raw_ln.strip()
            if not line:
                continue
            parts = line.split(None, 2)
            if len(parts) < 2:
                continue
            try:
                pid_val = int(parts[0])
            except ValueError:
                continue
            if pid_val == self_pid or pid_val in ignore_pids:
                continue
            comm_base = Path(parts[1]).name.lower()
            args_str = parts[2] if len(parts) > 2 else ""
            if comm_base == "git" or comm_base.startswith("git-"):
                if any(tok and tok in args_str for tok in target_tokens):
                    return False, f"ps_active_git_repo_writer:pid={pid_val}"
                arg_words = args_str.split()
                has_explicit_c = "-C" in arg_words or any(w.startswith("--git-dir") for w in arg_words)
                if has_explicit_c and not rel_ok:
                    return False, f"ps_active_git_writer:pid={pid_val}"
                if not has_explicit_c and any(w in _DOC18_GIT_MUTATING_SUBCOMMANDS for w in arg_words[1:4]):
                    if _is_unrelated_linux_git_cwd_doc18(pid_val, repo_root, git_dir):
                        continue
                    return False, f"ps_active_git_writer:pid={pid_val}"
        ps_confirmed = True
        ps_reason = "ps_clean"
    except PermissionError as exc:
        # macOS Seatbelt sandboxes block setuid /bin/ps with EPERM; allow ONLY if lsof already confirmed.
        if sys.platform == "darwin" and exc.errno == errno.EPERM and lsof_confirmed:
            ps_confirmed = True
            ps_reason = "ps_sandbox_eperm_lsof_confirmed"
        else:
            return False, f"ps_probe_error:PermissionError"
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"ps_probe_error:{type(exc).__name__}"

    if lsof_confirmed and ps_confirmed:
        return True, f"{lsof_reason}+{ps_reason}"
    return False, f"{lsof_reason}+{ps_reason}"


def _collect_allowlisted_lock_candidates_doc18(
    current_git_dir: Path,
    common_git_dir: Path,
) -> list[tuple[Path, Path, str]]:
    """Return sorted ``(base_git_dir, lock_path, rel_posix)`` candidates inside allowlisted paths."""
    candidates: list[tuple[Path, Path, str]] = []
    seen_real: set[str] = set()

    def _add_candidate(base_dir: Path, rel_posix: str) -> None:
        if not _is_allowlisted_git_lock_rel(rel_posix):
            return
        cand = base_dir.joinpath(*rel_posix.split("/"))
        try:
            os.lstat(cand)
        except OSError:
            return
        key = os.path.normpath(str(cand))
        if key in seen_real:
            return
        seen_real.add(key)
        candidates.append((base_dir, cand, rel_posix))

    for rel in sorted(_DOC18_TOP_ALLOWLIST_LOCKS):
        _add_candidate(common_git_dir, rel)

    if os.path.normpath(str(current_git_dir)) != os.path.normpath(str(common_git_dir)):
        for rel in ("index.lock", "HEAD.lock"):
            _add_candidate(current_git_dir, rel)

    wt_dir = common_git_dir / "worktrees"
    try:
        if not os.path.islink(str(wt_dir)) and wt_dir.is_dir():
            for child in sorted(wt_dir.iterdir()):
                if child.is_symlink() or not child.is_dir():
                    continue
                for leaf in sorted(_DOC18_WORKTREE_ALLOWLIST_LOCKS):
                    _add_candidate(common_git_dir, f"worktrees/{child.name}/{leaf}")
    except OSError:
        pass

    refs_dir = common_git_dir / "refs"
    try:
        if not os.path.islink(str(refs_dir)) and refs_dir.is_dir():
            for dirpath, dirnames, filenames in os.walk(refs_dir, followlinks=False):
                dp = Path(dirpath)
                dirnames[:] = sorted(d for d in dirnames if not (dp / d).is_symlink())
                for fname in sorted(filenames):
                    if not fname.endswith(".lock"):
                        continue
                    rel_sub = (dp / fname).relative_to(common_git_dir).as_posix()
                    _add_candidate(common_git_dir, rel_sub)
    except OSError:
        pass

    return candidates


def _scan_broken_worktree_gitdirs_doc18(
    root: Path,
    current_git_dir: Path | None,
    common_git_dir: Path | None,
) -> list[dict[str, Any]]:
    """Detect broken linked-worktree ``gitdir`` back-pointers without mutating anything."""
    findings: list[dict[str, Any]] = []
    if common_git_dir is None:
        return findings

    def _read_gitdir_line(path: Path) -> str | None:
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        try:
            fd = os.open(str(path), flags)
        except OSError:
            return None
        try:
            raw = os.read(fd, 4096).decode("utf-8", errors="replace").strip()
        finally:
            os.close(fd)
        return raw or None

    # 1. If invoked inside a linked worktree, verify its .git <-> admin_dir back-pointer symmetry
    dot_git = root / ".git"
    if current_git_dir is not None and os.path.normpath(str(current_git_dir)) != os.path.normpath(str(common_git_dir)):
        back_file = current_git_dir / "gitdir"
        back_raw = _read_gitdir_line(back_file) if not back_file.is_symlink() else None
        if not back_raw:
            findings.append(
                {
                    "code": "DOC-18",
                    "category": "broken_worktree_gitdir",
                    "severity": "warning",
                    "path": ".git",
                    "summary": f"Linked worktree admin dir `{current_git_dir}` is missing a valid `gitdir` back-pointer.",
                    "recommendation": "Run `git worktree repair` from the primary checkout.",
                    "auto_fixable": False,
                    "details": {"admin_dir": str(current_git_dir)},
                }
            )
        else:
            bp = Path(back_raw)
            if not bp.is_absolute():
                bp = current_git_dir / bp
            if os.path.realpath(str(bp)) != os.path.realpath(str(dot_git)):
                findings.append(
                    {
                        "code": "DOC-18",
                        "category": "broken_worktree_gitdir",
                        "severity": "warning",
                        "path": ".git",
                        "summary": f"Linked worktree back-pointer `{back_file}` points to `{bp}` instead of `{dot_git}`.",
                        "recommendation": "Run `git worktree repair` from the primary checkout.",
                        "auto_fixable": False,
                        "details": {"admin_dir": str(current_git_dir), "expected": str(dot_git), "actual": str(bp)},
                    }
                )

    # 2. Scan all registered .git/worktrees/<name>/gitdir back-pointers
    wt_root = common_git_dir / "worktrees"
    try:
        if os.path.islink(str(wt_root)) or not wt_root.is_dir():
            return findings
        entries = sorted(wt_root.iterdir())
    except OSError:
        return findings

    for wt_admin in entries:
        if wt_admin.is_symlink():
            findings.append(
                {
                    "code": "DOC-18",
                    "category": "broken_worktree_gitdir",
                    "severity": "warning",
                    "path": f".git/worktrees/{wt_admin.name}",
                    "summary": f"Worktree admin entry `.git/worktrees/{wt_admin.name}` is a symlink.",
                    "recommendation": "Inspect `.git/worktrees/` and prune invalid entries with `git worktree prune`.",
                    "auto_fixable": False,
                }
            )
            continue
        if not wt_admin.is_dir():
            continue
        rel_admin = f".git/worktrees/{wt_admin.name}/gitdir"
        gitdir_file = wt_admin / "gitdir"
        try:
            gd_st = os.lstat(gitdir_file)
        except OSError:
            findings.append(
                {
                    "code": "DOC-18",
                    "category": "broken_worktree_gitdir",
                    "severity": "warning",
                    "path": rel_admin,
                    "summary": f"Linked worktree admin dir `.git/worktrees/{wt_admin.name}` is missing its `gitdir` file.",
                    "recommendation": "Run `git worktree prune` (or `python3 cns/epic.py worktree gc --dry-run`) to inspect and clean orphaned metadata.",
                    "auto_fixable": False,
                    "details": {"worktree_name": wt_admin.name},
                }
            )
            continue
        if stat.S_ISLNK(gd_st.st_mode) or not stat.S_ISREG(gd_st.st_mode):
            findings.append(
                {
                    "code": "DOC-18",
                    "category": "broken_worktree_gitdir",
                    "severity": "warning",
                    "path": rel_admin,
                    "summary": f"Linked worktree `gitdir` file `{rel_admin}` is a symlink or non-regular file.",
                    "recommendation": "Run `git worktree repair` or `git worktree prune`.",
                    "auto_fixable": False,
                    "details": {"worktree_name": wt_admin.name},
                }
            )
            continue

        raw_target = _read_gitdir_line(gitdir_file)
        if not raw_target:
            findings.append(
                {
                    "code": "DOC-18",
                    "category": "broken_worktree_gitdir",
                    "severity": "warning",
                    "path": rel_admin,
                    "summary": f"Linked worktree `gitdir` file `{rel_admin}` is empty.",
                    "recommendation": "Run `git worktree prune` or `git worktree repair`.",
                    "auto_fixable": False,
                    "details": {"worktree_name": wt_admin.name},
                }
            )
            continue

        wt_dot_git = Path(raw_target)
        if not wt_dot_git.is_absolute():
            wt_dot_git = wt_admin / wt_dot_git
        try:
            wt_st = os.lstat(wt_dot_git)
        except OSError:
            findings.append(
                {
                    "code": "DOC-18",
                    "category": "broken_worktree_gitdir",
                    "severity": "warning",
                    "path": rel_admin,
                    "summary": (
                        f"Linked worktree `{wt_admin.name}` points to missing `{wt_dot_git}` "
                        "(worktree checkout removed without `git worktree remove`)."
                    ),
                    "recommendation": "Run `git worktree prune` or `python3 cns/epic.py worktree gc --dry-run`.",
                    "auto_fixable": False,
                    "details": {"worktree_name": wt_admin.name, "target": str(wt_dot_git)},
                }
            )
            continue

        if stat.S_ISLNK(wt_st.st_mode) or not stat.S_ISREG(wt_st.st_mode):
            findings.append(
                {
                    "code": "DOC-18",
                    "category": "broken_worktree_gitdir",
                    "severity": "warning",
                    "path": rel_admin,
                    "summary": f"Linked worktree `.git` at `{wt_dot_git}` is not a regular `gitdir:` file.",
                    "recommendation": "Run `git worktree repair` from the primary checkout.",
                    "auto_fixable": False,
                    "details": {"worktree_name": wt_admin.name, "target": str(wt_dot_git)},
                }
            )
            continue

        wt_back_text = _read_gitdir_line(wt_dot_git) or ""
        back_target = ""
        for ln in wt_back_text.splitlines():
            if ln.lower().startswith("gitdir:"):
                back_target = ln.split(":", 1)[1].strip()
                break
        if not back_target:
            findings.append(
                {
                    "code": "DOC-18",
                    "category": "broken_worktree_gitdir",
                    "severity": "warning",
                    "path": rel_admin,
                    "summary": f"Worktree file `{wt_dot_git}` is missing its `gitdir:` back-pointer to `{wt_admin}`.",
                    "recommendation": "Run `git worktree repair` from the primary checkout.",
                    "auto_fixable": False,
                    "details": {"worktree_name": wt_admin.name, "target": str(wt_dot_git)},
                }
            )
            continue
        resolved_back = Path(back_target)
        if not resolved_back.is_absolute():
            resolved_back = wt_dot_git.parent / resolved_back
        if os.path.realpath(str(resolved_back)) != os.path.realpath(str(wt_admin)):
            findings.append(
                {
                    "code": "DOC-18",
                    "category": "broken_worktree_gitdir",
                    "severity": "warning",
                    "path": rel_admin,
                    "summary": (
                        f"Worktree back-pointer mismatch for `{wt_admin.name}`: "
                        f"`{wt_dot_git}` points to `{resolved_back}` instead of `{wt_admin}`."
                    ),
                    "recommendation": "Run `git worktree repair` from the primary checkout.",
                    "auto_fixable": False,
                    "details": {
                        "worktree_name": wt_admin.name,
                        "target": str(wt_dot_git),
                        "points_to": str(resolved_back),
                    },
                }
            )

    return findings


def _scan_dead_in_progress_claim_pids_doc18(
    root: Path,
    *,
    epic_mod: Any | None = None,
) -> list[dict[str, Any]]:
    """Detect ``in_progress`` EOS cards whose same-host ``owner_pid`` has exited."""
    findings: list[dict[str, Any]] = []
    local_host_short = socket.gethostname().split(".")[0].lower()

    pres_by_agent: dict[str, dict[str, Any]] = {}
    pres_remote_agents: set[str] = set()
    bdir_pres = cns_config.resolve_repo_state_dir(root, ".cns-board", ".eos-board")
    if bdir_pres.is_dir() and not bdir_pres.is_symlink():
        try:
            for p in cns_board.list_presence(root, include_inactive=True):
                if isinstance(p, dict) and p.get("agent"):
                    ag = str(p["agent"])
                    pres_by_agent.setdefault(ag, p)
                    p_host = str(p.get("host") or "").strip()
                    if p_host and p_host.split(".")[0].lower() != local_host_short:
                        pres_remote_agents.add(ag)
        except Exception:  # noqa: BLE001
            pres_by_agent = {}
            pres_remote_agents = set()

    def _check_card_entry(
        epic_name: str,
        card_id: str,
        rel_path: str,
        status: str,
        agent: str,
        raw_pid: Any,
        raw_host: str,
    ) -> None:
        if str(status or "").strip().lower() != "in_progress":
            return
        if isinstance(raw_pid, bool) or not isinstance(raw_pid, int) or raw_pid <= 1:
            return
        card_host = str(raw_host or "").strip()
        if card_host and card_host.split(".")[0].lower() != local_host_short:
            return
        if agent in pres_remote_agents:
            return
        pres = pres_by_agent.get(agent) or {}
        pres_host = str(pres.get("host") or "").strip()
        if pres_host and pres_host.split(".")[0].lower() != local_host_short:
            return
        if not _is_pid_alive_doc17(raw_pid):
            findings.append(
                {
                    "code": "DOC-18",
                    "category": "dead_claim_pid",
                    "severity": "warning",
                    "path": rel_path,
                    "summary": (
                        f"In-progress card `{epic_name}/{card_id}` (agent `{agent or 'unknown'}`) "
                        f"has dead same-host claim PID {raw_pid}."
                    ),
                    "recommendation": (
                        f"Inspect working tree and reclaim or release with "
                        f"`python3 cns/epic.py top --check-stalls` or "
                        f"`python3 cns/epic.py release {card_id} --agent {agent or '<agent>'} --status todo --force`."
                    ),
                    "auto_fixable": False,
                    "details": {
                        "epic": epic_name,
                        "card_id": card_id,
                        "agent": agent or None,
                        "owner_pid": raw_pid,
                    },
                }
            )

    if epic_mod is not None:
        try:
            epics = list(epic_mod._iter_repo_epics_for_board(root))
            if (root / "_cns" / "work").is_dir() or (root / "_eos" / "work").is_dir():
                root_ep = epic_mod.load_epic(root)
                if all(ep.root.resolve() != root_ep.root.resolve() for ep in epics):
                    epics.insert(0, root_ep)
            for ep in epics:
                try:
                    cards, _ = epic_mod.load_cards(ep)
                except Exception:  # noqa: BLE001
                    continue
                for cid, card in cards.items():
                    if card.error:
                        continue
                    try:
                        rel_p = card.path.relative_to(root).as_posix()
                    except ValueError:
                        rel_p = str(card.path)
                    _check_card_entry(
                        ep.name,
                        cid,
                        rel_p,
                        card.status,
                        card.opt("agent") or "",
                        card.meta.get("owner_pid"),
                        card.opt("host") or card.opt("owner_host") or "",
                    )
            return findings
        except Exception as exc:  # noqa: BLE001
            findings.append(
                {
                    "code": "DOC-18",
                    "category": "claim_pid_probe_error",
                    "severity": "warning",
                    "path": "_cns/work",
                    "summary": f"Failed to scan in-progress claim PIDs: {exc}",
                    "recommendation": "Run `python3 cns/epic.py doctor` to inspect repository card claim state.",
                    "auto_fixable": False,
                }
            )

    epic_dirs: list[Path] = []
    for cur_raw, dirnames, filenames in os.walk(root):
        cur = Path(cur_raw)
        rel_parts = cur.relative_to(root).parts if cur != root else ()
        if rel_parts and any(p in _CARD_SKIP_DIRS for p in rel_parts):
            dirnames[:] = []
            continue
        if cur != root and os.path.exists(cur / ".git"):
            dirnames[:] = []
            continue
        if cur.name in ("_cns", "_eos") and "EPIC.md" in filenames:
            epic_dirs.append(cur.parent)
            dirnames[:] = []
            continue
        dirnames[:] = sorted(d for d in dirnames if d not in _CARD_SKIP_DIRS)

    for ep_dir in sorted(epic_dirs):
        work_dir = cns_config.resolve_epic_meta_dir(ep_dir) / "work"
        if not work_dir.is_dir():
            continue
        for cf in sorted(work_dir.glob("*.md")):
            if cf.is_symlink():
                continue
            try:
                lines = cf.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            if not lines or lines[0].strip() != "---":
                continue
            meta: dict[str, Any] = {}
            for ln in lines[1:400]:
                if ln.strip() == "---":
                    break
                if ":" not in ln or ln.startswith((" ", "\t", "-")):
                    continue
                k, v = ln.split(":", 1)
                key = k.strip().lower()
                if key in ("id", "status", "agent", "owner_pid", "host", "owner_host"):
                    raw_val = v.strip().strip('"').strip("'").strip()
                    if raw_val.lower() in ("null", "none", "~", ""):
                        continue
                    if key == "owner_pid":
                        try:
                            meta[key] = int(raw_val)
                        except ValueError:
                            continue
                    else:
                        meta[key] = raw_val
            _check_card_entry(
                ep_dir.name,
                str(meta.get("id") or cf.stem),
                cf.relative_to(root).as_posix(),
                str(meta.get("status") or ""),
                str(meta.get("agent") or ""),
                meta.get("owner_pid"),
                str(meta.get("host") or meta.get("owner_host") or ""),
            )

    return findings


def _scan_workspace_friction_doc18(
    root: Path,
    *,
    fix_stale_locks: bool = False,
    epic_mod: Any | None = None,
) -> tuple[list[dict[str, Any]], list[str], dict[str, Any]]:
    """Run DOC-18 stale Git lockfile, stuck mid-op, broken worktree gitdir, and dead PID checks.

    Never auto-removes lockfiles unless ``fix_stale_locks=True`` AND every check in
    ``evaluate_stale_lock_gate`` plus the TOCTOU ``O_NOFOLLOW`` + ``fstat`` guard passes.
    """
    findings: list[dict[str, Any]] = []
    applied: list[str] = []
    summary: dict[str, Any] = {
        "stale_locks_found": 0,
        "locks_removed": 0,
        "locks_refused": 0,
        "stuck_mid_ops": 0,
        "broken_worktree_gitdirs": 0,
        "dead_claim_pids": 0,
    }

    current_git_dir, common_git_dir, git_dir_findings = _resolve_git_dirs_doc18(root)
    findings.extend(git_dir_findings)
    summary["broken_worktree_gitdirs"] += sum(
        1 for f in git_dir_findings if f.get("category") == "broken_worktree_gitdir"
    )

    if current_git_dir is not None and common_git_dir is not None:
        # 1. Stale allowlisted Git lockfiles (TOCTOU-safe remediation ONLY with fix_stale_locks=True)
        for base_git_dir, lock_path, rel_posix in _collect_allowlisted_lock_candidates_doc18(
            current_git_dir, common_git_dir
        ):
            rel_display = (
                f".git/{rel_posix}"
                if os.path.normpath(str(base_git_dir)) == os.path.normpath(str(common_git_dir))
                else str(lock_path)
            )
            in_allowlist = _is_allowlisted_git_lock_rel(rel_posix)
            no_symlinks = _check_no_symlink_components_doc18(base_git_dir, Path(rel_posix))
            try:
                lstat_1 = os.lstat(lock_path)
            except OSError:
                continue

            is_regular = stat.S_ISREG(lstat_1.st_mode)
            is_single_link = lstat_1.st_nlink == 1
            no_sym_or_hard = bool(no_symlinks and is_regular and is_single_link)

            if not no_sym_or_hard:
                gate_dec = evaluate_stale_lock_gate(
                    explicit_fix_flag=bool(fix_stale_locks),
                    in_lock_allowlist=in_allowlist,
                    no_symlink_or_hardlink=False,
                    age_ge_120s=False,
                    no_active_writer=False,
                    inode_matched=False,
                )
                summary["stale_locks_found"] += 1
                summary["locks_refused"] += 1
                findings.append(
                    {
                        "code": "DOC-18",
                        "category": "unsafe_git_lock",
                        "severity": "warning",
                        "path": rel_display,
                        "summary": (
                            f"Git lock path `{rel_display}` is a symlink, hardlink (nlink={lstat_1.st_nlink}), "
                            "or non-regular file (auto-removal refused)."
                        ),
                        "recommendation": f"Inspect `{rel_display}` manually and remove only after verifying safety.",
                        "auto_fixable": False,
                        "details": {"gate_decision": gate_dec, "nlink": int(lstat_1.st_nlink)},
                    }
                )
                continue

            age_seconds = max(0.0, time.time() - (lstat_1.st_mtime_ns / 1e9))
            age_ok = age_seconds >= _DOC18_STALE_LOCK_SECONDS
            no_writer_1, writer_reason_1 = _probe_no_active_git_writer_doc18(
                lock_path, base_git_dir, root
            )

            if not age_ok:
                if fix_stale_locks:
                    summary["locks_refused"] += 1
                continue

            if not no_writer_1:
                if writer_reason_1.startswith("lsof_active_writer") or writer_reason_1.startswith("ps_active_git"):
                    if fix_stale_locks:
                        summary["locks_refused"] += 1
                    continue
                summary["stale_locks_found"] += 1
                summary["locks_refused"] += 1
                gate_dec = evaluate_stale_lock_gate(
                    explicit_fix_flag=bool(fix_stale_locks),
                    in_lock_allowlist=in_allowlist,
                    no_symlink_or_hardlink=no_sym_or_hard,
                    age_ge_120s=age_ok,
                    no_active_writer=False,
                    inode_matched=True,
                )
                findings.append(
                    {
                        "code": "DOC-18",
                        "category": "stale_git_lock_unverified",
                        "severity": "warning",
                        "path": rel_display,
                        "summary": (
                            f"Stale-aged Git lockfile `{rel_display}` (age {int(age_seconds)}s) could not be "
                            f"verified free of active writers ({writer_reason_1}); removal refused."
                        ),
                        "recommendation": f"Verify no git process is active and inspect `{rel_display}` manually.",
                        "auto_fixable": False,
                        "details": {
                            "age_seconds": round(age_seconds, 1),
                            "probe_reason": writer_reason_1,
                            "gate_decision": gate_dec,
                        },
                    }
                )
                continue

            summary["stale_locks_found"] += 1
            pre_decision = evaluate_stale_lock_gate(
                explicit_fix_flag=bool(fix_stale_locks),
                in_lock_allowlist=in_allowlist,
                no_symlink_or_hardlink=no_sym_or_hard,
                age_ge_120s=age_ok,
                no_active_writer=no_writer_1,
                inode_matched=True,
            )

            if pre_decision != "allow_unlink_stale_lock":
                findings.append(
                    {
                        "code": "DOC-18",
                        "category": "stale_git_lock",
                        "severity": "warning",
                        "path": rel_display,
                        "summary": (
                            f"Stale Git lockfile `{rel_display}` detected (age {int(age_seconds)}s >= 120s, "
                            "no active git writer)."
                        ),
                        "recommendation": (
                            "Verify no git process is running, then run "
                            "`python3 cns/epic.py doctor --fix-stale-locks` (not removed by generic `--fix`)."
                        ),
                        "auto_fixable": False,
                        "details": {
                            "age_seconds": round(age_seconds, 1),
                            "gate_decision": pre_decision,
                        },
                    }
                )
                continue

            # TOCTOU-safe remediation: O_RDONLY | O_NOFOLLOW -> fstat -> 2nd writer check -> lstat -> unlink
            open_flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
            try:
                fd = os.open(str(lock_path), open_flags)
            except OSError as exc:
                toctou_dec = evaluate_stale_lock_gate(
                    explicit_fix_flag=True,
                    in_lock_allowlist=in_allowlist,
                    no_symlink_or_hardlink=False if exc.errno == errno.ELOOP else no_sym_or_hard,
                    age_ge_120s=age_ok,
                    no_active_writer=no_writer_1,
                    inode_matched=False,
                )
                summary["locks_refused"] += 1
                findings.append(
                    {
                        "code": "DOC-18",
                        "category": "stale_git_lock",
                        "severity": "warning",
                        "path": rel_display,
                        "summary": f"Refused stale lockfile removal for `{rel_display}` during open ({exc}).",
                        "recommendation": f"Inspect `{rel_display}` manually.",
                        "auto_fixable": False,
                        "details": {"gate_decision": toctou_dec},
                    }
                )
                continue

            try:
                fstat_2 = os.fstat(fd)
                no_sym_or_hard_2 = (
                    _check_no_symlink_components_doc18(base_git_dir, Path(rel_posix))
                    and stat.S_ISREG(fstat_2.st_mode)
                    and fstat_2.st_nlink == 1
                )
                inode_matched = (
                    fstat_2.st_dev == lstat_1.st_dev
                    and fstat_2.st_ino == lstat_1.st_ino
                    and fstat_2.st_mtime_ns == lstat_1.st_mtime_ns
                )
                no_writer_2, writer_reason_2 = _probe_no_active_git_writer_doc18(
                    lock_path,
                    base_git_dir,
                    root,
                    ignore_pids=frozenset({os.getpid()}),
                )
                try:
                    lstat_3 = os.lstat(lock_path)
                    inode_matched = inode_matched and (
                        lstat_3.st_dev == lstat_1.st_dev
                        and lstat_3.st_ino == lstat_1.st_ino
                        and lstat_3.st_mtime_ns == lstat_1.st_mtime_ns
                    )
                    no_sym_or_hard_2 = (
                        no_sym_or_hard_2
                        and stat.S_ISREG(lstat_3.st_mode)
                        and lstat_3.st_nlink == 1
                    )
                except OSError:
                    inode_matched = False

                final_decision = evaluate_stale_lock_gate(
                    explicit_fix_flag=bool(fix_stale_locks),
                    in_lock_allowlist=in_allowlist,
                    no_symlink_or_hardlink=no_sym_or_hard_2,
                    age_ge_120s=age_ok,
                    no_active_writer=no_writer_2,
                    inode_matched=inode_matched,
                )
                if final_decision == "allow_unlink_stale_lock":
                    try:
                        os.unlink(lock_path)
                    except FileNotFoundError:
                        # Benign external removal between lstat_3 and unlink.
                        pass
                    except OSError as exc:
                        summary["locks_refused"] += 1
                        findings.append(
                            {
                                "code": "DOC-18",
                                "category": "stale_git_lock",
                                "severity": "warning",
                                "path": rel_display,
                                "summary": (
                                    f"Refused stale Git lockfile removal for `{rel_display}` "
                                    f"during unlink ({exc})."
                                ),
                                "recommendation": f"Inspect `{rel_display}` manually before retrying.",
                                "auto_fixable": False,
                                "details": {
                                    "age_seconds": round(age_seconds, 1),
                                    "gate_decision": "deny_unlink_oserror",
                                    "probe_reason": str(exc),
                                },
                            }
                        )
                    else:
                        summary["locks_removed"] += 1
                        applied.append(
                            f"Removed stale Git lockfile {rel_display} (age {int(age_seconds)}s)"
                        )
                else:
                    summary["locks_refused"] += 1
                    findings.append(
                        {
                            "code": "DOC-18",
                            "category": "stale_git_lock",
                            "severity": "warning",
                            "path": rel_display,
                            "summary": (
                                f"Refused stale Git lockfile removal for `{rel_display}` "
                                f"({final_decision}: {writer_reason_2})."
                            ),
                            "recommendation": f"Inspect `{rel_display}` manually before retrying.",
                            "auto_fixable": False,
                            "details": {
                                "age_seconds": round(age_seconds, 1),
                                "gate_decision": final_decision,
                                "probe_reason": writer_reason_2,
                            },
                        }
                    )
            finally:
                os.close(fd)

        # 2. Stuck mid-operation markers (WARN ONLY — NEVER auto-delete!)
        admin_dirs: list[tuple[Path, str]] = [(common_git_dir, ".git")]
        if os.path.normpath(str(current_git_dir)) != os.path.normpath(str(common_git_dir)):
            admin_dirs.append((current_git_dir, f".git/worktrees/{current_git_dir.name}"))
        wt_admin_root = common_git_dir / "worktrees"
        try:
            if not os.path.islink(str(wt_admin_root)) and wt_admin_root.is_dir():
                for child in sorted(wt_admin_root.iterdir()):
                    if child.is_symlink() or not child.is_dir():
                        continue
                    if os.path.normpath(str(child)) == os.path.normpath(str(current_git_dir)):
                        continue
                    admin_dirs.append((child, f".git/worktrees/{child.name}"))
        except OSError:
            pass

        for admin_dir, prefix_label in admin_dirs:
            for marker, kind in _DOC18_MID_OP_MARKERS:
                cand = admin_dir / marker
                try:
                    m_st = os.lstat(cand)
                except OSError:
                    continue
                exists_ok = (
                    (kind == "dir" and stat.S_ISDIR(m_st.st_mode))
                    or (kind == "file" and stat.S_ISREG(m_st.st_mode))
                    or stat.S_ISLNK(m_st.st_mode)
                )
                if not exists_ok:
                    continue
                summary["stuck_mid_ops"] += 1
                rel_marker = f"{prefix_label}/{marker}"
                if marker == "MERGE_HEAD":
                    abort_hint = "`git merge --abort`"
                elif marker == "CHERRY_PICK_HEAD":
                    abort_hint = "`git cherry-pick --abort`"
                else:
                    abort_hint = "`git rebase --abort`"
                findings.append(
                    {
                        "code": "DOC-18",
                        "category": "stuck_git_mid_op",
                        "severity": "warning",
                        "path": rel_marker,
                        "summary": f"Git mid-operation marker `{rel_marker}` is present (warn-only; never auto-deleted).",
                        "recommendation": (
                            f"Complete the in-progress Git operation or abort cleanly with {abort_hint} "
                            "(never delete mid-op Git state automatically)."
                        ),
                        "auto_fixable": False,
                        "details": {"marker": marker, "admin_dir": str(admin_dir)},
                    }
                )

        # 3. Broken linked-worktree gitdir back-pointers
        wt_gitdir_findings = _scan_broken_worktree_gitdirs_doc18(
            root, current_git_dir, common_git_dir
        )
        findings.extend(wt_gitdir_findings)
        summary["broken_worktree_gitdirs"] += len(wt_gitdir_findings)

    # 4. Dead same-host in_progress claim PIDs
    pid_findings = _scan_dead_in_progress_claim_pids_doc18(root, epic_mod=epic_mod)
    findings.extend(pid_findings)
    summary["dead_claim_pids"] += len(pid_findings)

    return findings, applied, summary


_DOC19_SENSITIVE_LEDGER_RELPATHS: tuple[str, ...] = (
    ".eos-local/schedule_state.json",
    ".eos-local/mandate_state.json",
    ".eos-local/mandate_overrides.json",
    ".eos-local/decision_ledger.json",
    ".eos-local/decision_rate.json",
    ".eos-local/decision_lineage.json",
    ".eos-local/policy_proposals.json",
    ".eos-local/shadow_audit.jsonl",
    ".eos-local/flight_recorder.jsonl",
    ".eos-local/trust_cooloff.json",
    ".eos-local/canary_state.json",
    ".eos-local/autopilot_freeze.json",
    ".eos-local/rollback_fence.json",
    ".eos-local/budget_reservations.json",
    ".eos-local/remote_cursors.json",
    ".eos-local/remote_fuse.json",
    ".eos-local/remote_transport.yaml",
    ".eos-local/external_effects_ledger.json",
    ".eos-local/autopilot_journal.json",
    ".eos-local/autopilot_prs.json",
    ".eos-local/wave_history.json",
    ".eos-local/intake_reply_drafts.json",
    ".eos-local/worktree_lineage.json",
    ".eos-local/human_wait_state.json",
    ".eos-local/owner_cos_dedup.json",
    ".eos-local/outbound_email_drafts.json",
    ".eos-local/schedule_state.json",
    ".eos-local/skill_waivers.json",
    ".eos-local/external_skill_proposals.json",
)
_DOC19_SENSITIVE_DIR_RELPATHS: tuple[str, ...] = (
    ".eos-local/private/policies",
    ".eos-local/policy_snapshots",
    ".eos-local/rollback_sagas",
)


def _scan_governance_and_ledger_hygiene_doc19(
    root: Path,
    *,
    fix: bool = False,
) -> tuple[list[dict[str, Any]], list[str], dict[str, Any]]:
    """Run DOC-19 Governance, Private-Department Hygiene & Ledger Permissions scan.

    Emits ZERO findings/noise on unconfigured Non-Autopilot repos.
    """
    findings: list[dict[str, Any]] = []
    applied: list[str] = []
    summary: dict[str, Any] = {
        "mandates_configured": False,
        "policy_errors": 0,
        "policy_warnings": 0,
        "priv05_leaks": 0,
        "ledger_permission_warnings": 0,
        "ledger_symlink_warnings": 0,
        "orphaned_crash_journals": 0,
    }

    # 1. Policy lint when cns/mandates.yaml or eos/mandates.yaml exists (or constitution.yaml symlink/parse)
    for _cfg_dir_name in ("cns", "eos"):
        mandates_rel = f"{_cfg_dir_name}/mandates.yaml"
        mandates_path = root / _cfg_dir_name / "mandates.yaml"
        if mandates_path.is_symlink():
            summary["mandates_configured"] = True
            summary["policy_errors"] += 1
            findings.append(
                {
                    "code": "DOC-19",
                    "category": "governance_symlink",
                    "severity": "error",
                    "path": mandates_rel,
                    "summary": f"Governance policy `{mandates_rel}` is a symlink (fail-closed).",
                    "recommendation": f"Replace symlinked `{mandates_rel}` with a regular YAML file.",
                    "auto_fixable": False,
                }
            )
        elif mandates_path.is_file():
            summary["mandates_configured"] = True
            try:
                import cns_config as _eos_config
                import cns_mandates as _eos_mandates

                raw_pol = mandates_path.read_text(encoding="utf-8")
                parsed_pol = _eos_config.yaml_safe_load(raw_pol)
                if not isinstance(parsed_pol, dict):
                    summary["policy_errors"] += 1
                    findings.append(
                        {
                            "code": "DOC-19",
                            "category": "governance_policy_error",
                            "severity": "error",
                            "path": mandates_rel,
                            "summary": f"Governance policy `{mandates_rel}` must parse as a YAML mapping.",
                            "recommendation": f"Run `python3 {_cfg_dir_name}/epic.py mandate lint` and fix schema errors.",
                            "auto_fixable": False,
                        }
                    )
                else:
                    lint_res = _eos_mandates.lint_policy(parsed_pol, repo_root=root)
                    for err in lint_res.get("errors") or []:
                        summary["policy_errors"] += 1
                        findings.append(
                            {
                                "code": "DOC-19",
                                "category": "governance_policy_error",
                                "severity": "error",
                                "path": mandates_rel,
                                "summary": f"Mandate policy error: {err}",
                                "recommendation": f"Run `python3 {_cfg_dir_name}/epic.py mandate lint` to inspect and resolve.",
                                "auto_fixable": False,
                            }
                        )
                    for warn in lint_res.get("warnings") or []:
                        summary["policy_warnings"] += 1
                        findings.append(
                            {
                                "code": "DOC-19",
                                "category": "governance_policy_warning",
                                "severity": "warning",
                                "path": mandates_rel,
                                "summary": f"Mandate policy warning: {warn}",
                                "recommendation": f"Review `{mandates_rel}` via `python3 {_cfg_dir_name}/epic.py mandate lint`.",
                                "auto_fixable": False,
                            }
                        )
            except Exception as exc:  # noqa: BLE001
                summary["policy_errors"] += 1
                findings.append(
                    {
                        "code": "DOC-19",
                        "category": "governance_policy_error",
                        "severity": "error",
                        "path": mandates_rel,
                        "summary": f"Failed to lint `{mandates_rel}`: {exc}",
                        "recommendation": f"Fix YAML syntax or schema in `{mandates_rel}`.",
                        "auto_fixable": False,
                    }
                )

        const_rel = f"{_cfg_dir_name}/constitution.yaml"
        const_path = root / _cfg_dir_name / "constitution.yaml"
        if const_path.is_symlink():
            summary["policy_errors"] += 1
            findings.append(
                {
                    "code": "DOC-19",
                    "category": "governance_symlink",
                    "severity": "error",
                    "path": const_rel,
                    "summary": f"Constitution file `{const_rel}` is a symlink (fail-closed).",
                    "recommendation": f"Replace symlinked `{const_rel}` with a regular YAML file.",
                    "auto_fixable": False,
                }
            )

    # 2. PRIV-05 private-department / PII tracked leak check (strictly target-repo scoped)
    doc19_local_dir_name = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local").name
    doc19_runtime_name = cns_config.resolve_runtime_dir(root).name
    if _has_local_git_root(root):
        try:
            import cns_privacy as _eos_privacy

            priv_rep = _eos_privacy.check_privacy(root, strict=False)
            for pf in priv_rep.get("findings") or []:
                if str(pf.get("code") or "") != "PRIV-05":
                    continue
                summary["priv05_leaks"] += 1
                findings.append(
                    {
                        "code": "DOC-19",
                        "category": "private_department_leak",
                        "severity": "error",
                        "path": str(pf.get("path") or f"{doc19_local_dir_name}/private/policies"),
                        "summary": str(pf.get("reason") or "PRIV-05 private-department or PII leak detected in tracked/staged Git files."),
                        "recommendation": str(pf.get("remediation") or f"Untrack/unstage and move into gitignored `{doc19_local_dir_name}/private/policies/`."),
                        "auto_fixable": False,
                        "details": dict(pf.get("details") or {}),
                    }
                )
        except Exception as exc:  # noqa: BLE001
            findings.append(
                {
                    "code": "DOC-19",
                    "category": "privacy_probe_error",
                    "severity": "warning",
                    "path": f"{doc19_local_dir_name}/private/policies",
                    "summary": f"Failed to run PRIV-05 privacy leak check: {exc}",
                    "recommendation": f"Run `python3 {doc19_runtime_name}/epic.py check-privacy --strict` to inspect the privacy evaluation error.",
                    "auto_fixable": False,
                }
            )

    # 3. .cns-local/ and .eos-local/ ledger 0o600 permissions & symlink hygiene
    _local_state_dirs = [
        d for d in (root / ".cns-local", root / ".eos-local")
        if d.exists() and not d.is_symlink() and d.is_dir()
    ]
    for local_dir in _local_state_dirs:
        local_dir_name = local_dir.name
        candidates: list[tuple[str, Path]] = []
        for rel_p in _DOC19_SENSITIVE_LEDGER_RELPATHS:
            eff_rel = rel_p.replace(".eos-local/", f"{local_dir_name}/", 1) if rel_p.startswith(".eos-local/") else rel_p
            candidates.append((eff_rel, root / eff_rel))
        for dir_rel in _DOC19_SENSITIVE_DIR_RELPATHS:
            eff_dir_rel = dir_rel.replace(".eos-local/", f"{local_dir_name}/", 1) if dir_rel.startswith(".eos-local/") else dir_rel
            dp = root / eff_dir_rel
            if dp.is_symlink():
                summary["ledger_symlink_warnings"] += 1
                findings.append(
                    {
                        "code": "DOC-19",
                        "category": "governance_ledger_symlink",
                        "severity": "warning",
                        "path": eff_dir_rel,
                        "summary": f"Sensitive governance directory `{eff_dir_rel}` is a symlink.",
                        "recommendation": f"Remove symlink `{eff_dir_rel}` and use a real private directory.",
                        "auto_fixable": False,
                    }
                )
                continue
            if dp.is_dir():
                try:
                    for child in sorted(dp.iterdir()):
                        candidates.append((f"{eff_dir_rel}/{child.name}", child))
                except OSError:
                    pass

        for rel_p, cand in candidates:
            if cand.is_symlink():
                summary["ledger_symlink_warnings"] += 1
                findings.append(
                    {
                        "code": "DOC-19",
                        "category": "governance_ledger_symlink",
                        "severity": "warning",
                        "path": rel_p,
                        "summary": f"Sensitive SwarmCNS ledger `{rel_p}` is a symlink (refused by fail-closed guards).",
                        "recommendation": f"Remove symlink `{rel_p}` and let SwarmCNS recreate a regular 0o600 file.",
                        "auto_fixable": False,
                    }
                )
                continue
            if not cand.is_file() or os.name == "nt":
                continue
            try:
                mode_bits = os.lstat(cand).st_mode & 0o777
            except OSError:
                continue
            if mode_bits & 0o077:
                if fix:
                    try:
                        os.chmod(cand, 0o600)
                        applied.append(f"Tightened {rel_p} permissions to 0o600")
                        continue
                    except OSError:
                        pass
                summary["ledger_permission_warnings"] += 1
                findings.append(
                    {
                        "code": "DOC-19",
                        "category": "governance_ledger_permissions",
                        "severity": "warning",
                        "path": rel_p,
                        "summary": f"Sensitive SwarmCNS ledger `{rel_p}` has broad permissions (0o{mode_bits:03o}; expected 0o600).",
                        "recommendation": f"Tighten permissions with `chmod 600 {rel_p}` (or `cns doctor --fix`).",
                        "auto_fixable": True,
                        "details": {"mode_octal": f"0o{mode_bits:03o}"},
                    }
                )

        # 4. Orphaned Autopilot crash journal detection
        jrel = f"{local_dir_name}/autopilot_journal.json"
        jpath = local_dir / "autopilot_journal.json"
        if jpath.is_file() and not jpath.is_symlink():
            try:
                flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                fd = os.open(str(jpath), flags)
                try:
                    raw_j = os.read(fd, 4 * 1024 * 1024).decode("utf-8", errors="replace")
                finally:
                    os.close(fd)
                jdoc = json.loads(raw_j) if raw_j.strip() else {}
            except (OSError, ValueError) as exc:
                findings.append(
                    {
                        "code": "DOC-19",
                        "category": "corrupt_autopilot_journal",
                        "severity": "warning",
                        "path": jrel,
                        "summary": f"Autopilot journal `{jrel}` is unreadable or corrupt ({exc}).",
                        "recommendation": f"Inspect `{jrel}` and reconcile active runs.",
                        "auto_fixable": False,
                    }
                )
                jdoc = {}
            entries = jdoc.get("entries") if isinstance(jdoc, dict) else None
            iter_j: list[tuple[str, dict[str, Any]]] = []
            if isinstance(entries, dict):
                iter_j = [(str(k), v) for k, v in sorted(entries.items()) if isinstance(v, dict)]
            elif isinstance(entries, list):
                iter_j = [
                    (str(v.get("run_id") or v.get("journal_id") or f"entry-{i}"), v)
                    for i, v in enumerate(entries)
                    if isinstance(v, dict)
                ]
            if iter_j:
                active_phases = {"CLAIMED", "RUNNING", "VERIFYING_LOCAL", "CROSS_MODEL_AUDITING"}
                for run_id, rec in iter_j:
                    phase = str(rec.get("phase") or "").strip().upper()
                    if phase not in active_phases:
                        continue
                    o_pid = rec.get("owner_pid")
                    c_pid = rec.get("child_pid") if rec.get("child_pid") is not None else rec.get("pid")
                    o_alive = isinstance(o_pid, int) and not isinstance(o_pid, bool) and o_pid > 1 and _is_pid_alive_doc17(o_pid)
                    c_alive = isinstance(c_pid, int) and not isinstance(c_pid, bool) and c_pid > 1 and _is_pid_alive_doc17(c_pid)
                    if not o_alive and not c_alive:
                        summary["orphaned_crash_journals"] += 1
                        findings.append(
                            {
                                "code": "DOC-19",
                                "category": "orphaned_autopilot_journal",
                                "severity": "warning",
                                "path": jrel,
                                "summary": (
                                    f"Orphaned Autopilot crash journal entry `{run_id}` for `{rec.get('card_uid') or '?'}` "
                                    f"in phase `{phase}` (owner_pid={o_pid}, child_pid={c_pid} not running)."
                                ),
                                "recommendation": "Run Autopilot crash reconciliation (`epic.py autopilot status` / `dispatch`) to reclaim worktree and release budget reservation.",
                                "auto_fixable": False,
                                "details": {
                                    "run_id": str(run_id),
                                    "card_uid": str(rec.get("card_uid") or ""),
                                    "phase": phase,
                                    "owner_pid": o_pid,
                                    "child_pid": c_pid,
                                },
                            }
                        )

        # 5. v1.9.0 operational stores integrity & orphan detection
        for store_fname in (
            "human_wait_state.json",
            "owner_cos_dedup.json",
            "outbound_email_drafts.json",
            "schedule_state.json",
            "skill_waivers.json",
            "external_skill_proposals.json",
        ):
            store_rel = f"{local_dir_name}/{store_fname}"
            sp = local_dir / store_fname
            if not sp.is_file() or sp.is_symlink():
                continue
            try:
                flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                fd = os.open(str(sp), flags)
                try:
                    raw_s = os.read(fd, 4 * 1024 * 1024).decode("utf-8", errors="replace")
                finally:
                    os.close(fd)
                sdoc = json.loads(raw_s) if raw_s.strip() else {}
                if not isinstance(sdoc, dict):
                    raise ValueError("must be a JSON object")
            except (OSError, ValueError) as exc:
                findings.append(
                    {
                        "code": "DOC-19",
                        "category": "corrupt_v190_store",
                        "severity": "warning",
                        "path": store_rel,
                        "summary": f"Operational store `{store_rel}` is unreadable or corrupt ({exc}).",
                        "recommendation": f"Inspect and repair `{store_rel}` JSON structure.",
                        "auto_fixable": False,
                    }
                )
                continue

            if store_fname == "human_wait_state.json":
                recs = sdoc.get("records")
                if isinstance(recs, dict):
                    try:
                        import epic as _em_hw

                        epics_map = {ep.name: ep for ep in _em_hw._iter_repo_epics_for_board(root)}
                        cards_cache: dict[str, dict[str, Any]] = {}
                    except Exception:
                        epics_map = {}
                        cards_cache = {}
                    for wkey, wrec in sorted(recs.items()):
                        if not isinstance(wrec, dict) or not bool(wrec.get("active")):
                            continue
                        weid = str(wrec.get("epic_id") or "").strip()
                        wcid = str(wrec.get("card_id") or "").strip()
                        if not weid or not wcid or not epics_map:
                            continue
                        ep_obj = epics_map.get(weid)
                        orphaned_reason = ""
                        if ep_obj is None:
                            orphaned_reason = f"epic {weid} not found"
                        else:
                            if weid not in cards_cache:
                                try:
                                    cards_cache[weid], _ = _em_hw.load_cards(ep_obj)
                                except Exception:
                                    cards_cache[weid] = {}
                            c_obj = cards_cache[weid].get(wcid)
                            if c_obj is None:
                                orphaned_reason = f"card {weid}/{wcid} not found"
                            elif str(c_obj.status or "").strip() != "waiting_for_human":
                                orphaned_reason = f"card status is {c_obj.status!r} (expected 'waiting_for_human')"
                        if orphaned_reason:
                            findings.append(
                                {
                                    "code": "DOC-19",
                                    "category": "orphaned_human_wait",
                                    "severity": "warning",
                                    "path": store_rel,
                                    "summary": f"Stale/orphaned active human-wait record `{wkey}` ({orphaned_reason}).",
                                    "recommendation": f"Run `python3 cns/epic.py resume-human {wcid} --epic specs/{weid}` or reconcile `{store_rel}`.",
                                    "auto_fixable": False,
                                }
                            )

    # 6. .cns-board/sentinels/ and .eos-board/sentinels/ schema integrity
    for bdir_sent in (root / ".cns-board", root / ".eos-board"):
        if not (bdir_sent.exists() or bdir_sent.is_symlink()):
            continue
        sent_dir = bdir_sent / "sentinels"
        sent_rel = f"{bdir_sent.name}/sentinels"
        if sent_dir.is_symlink():
            summary["ledger_symlink_warnings"] += 1
            findings.append(
                {
                    "code": "DOC-19",
                    "category": "sentinel_symlink",
                    "severity": "warning",
                    "path": sent_rel,
                    "summary": f"Sentinel directory `{sent_rel}` is a symlink.",
                    "recommendation": f"Replace symlinked `{sent_rel}` with a real directory.",
                    "auto_fixable": False,
                }
            )
        elif sent_dir.is_dir():
            try:
                for sf in sorted(sent_dir.glob("*.json")):
                    rel_sf = f"{bdir_sent.name}/sentinels/{sf.name}"
                    if sf.is_symlink():
                        summary["ledger_symlink_warnings"] += 1
                        findings.append(
                            {
                                "code": "DOC-19",
                                "category": "sentinel_symlink",
                                "severity": "warning",
                                "path": rel_sf,
                                "summary": f"Sentinel file `{rel_sf}` is a symlink.",
                                "recommendation": f"Remove symlink `{rel_sf}`.",
                                "auto_fixable": False,
                            }
                        )
                        continue
                    try:
                        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                        fd = os.open(str(sf), flags)
                        try:
                            raw_sf = os.read(fd, 512 * 1024).decode("utf-8", errors="replace")
                        finally:
                            os.close(fd)
                        sdata = json.loads(raw_sf) if raw_sf.strip() else None
                        if not isinstance(sdata, dict):
                            raise ValueError("sentinel must be a JSON object")
                        st_val = str(sdata.get("status") or "").strip().upper()
                        if not str(sdata.get("slug") or "").strip() or st_val not in ("PENDING", "READY", "BLOCKED"):
                            raise ValueError("missing valid slug or status (PENDING|READY|BLOCKED)")
                    except (OSError, ValueError) as exc:
                        findings.append(
                            {
                                "code": "DOC-19",
                                "category": "corrupt_sentinel_file",
                                "severity": "warning",
                                "path": rel_sf,
                                "summary": f"Sentinel file `{rel_sf}` failed schema integrity check ({exc}).",
                                "recommendation": f"Inspect or re-emit `{rel_sf}` via `epic.py sentinel set`.",
                                "auto_fixable": False,
                            }
                        )
            except OSError:
                pass

    return findings, applied, summary


def check_mcp_sibling_configs(repo_root: Path | str) -> dict[str, Any]:
    """Audit repo ``.mcp.json`` and sibling MCP configs via ``cns_guard.check_mcp_sibling_configs``."""
    try:
        import cns_guard as _eos_guard
    except ImportError:
        from . import cns_guard as _eos_guard  # type: ignore[no-redef]
    return _eos_guard.check_mcp_sibling_configs(repo_root)


def _scan_legacy_eos_paths_doc20(
    root: Path,
    *,
    fix_legacy_paths: bool = False,
    epic_mod: Any | None = None,
) -> tuple[list[dict[str, Any]], list[str], dict[str, Any]]:
    """Run DOC-20 Legacy EOS Path Detection & Optional Migration (info-only by default).

    Detects legacy ``eos/``, ``.eos-*``, ``eos_repo_config.yaml``, ``specs/EOS_HOME.md``,
    ``AGENTS.eos.example.md``, ``.cursor/rules/eos.mdc``, ``.roo/rules/eos.md``, and
    active ``_eos/`` folders. Always emits ``severity="info"`` (never breaks
    ``doctor --strict`` on legacy repos that continue operating via dual-read) and,
    when ``fix_legacy_paths=True``, runs ``epic_mod.run_repo_migration(root, dry_run=False)``
    to migrate them safely and idempotently.
    """
    findings: list[dict[str, Any]] = []
    applied: list[str] = []
    em = epic_mod
    if em is None:
        try:
            import epic as _em  # type: ignore[import-not-found]
            em = _em
        except ImportError:
            try:
                from . import epic as _em  # type: ignore[no-redef]
                em = _em
            except ImportError:
                em = None
    run_mig = getattr(em, "run_repo_migration", None) if em is not None else None
    if not callable(run_mig):
        return findings, applied, {"pending_actions": 0, "conflicts": 0, "migrated": 0}

    is_source_repo = (root / "framework" / "epic.py").is_file()

    def _filter_source_historical(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not is_source_repo:
            return items
        kept: list[dict[str, Any]] = []
        for it in items:
            src = str(it.get("source") or "")
            # Historical epics in the SwarmCNS source repo itself (specs/EPIC_001..037) are immutable history
            if src.startswith("specs/EPIC_0") and it.get("kind") in ("epic_dir", "lock_file"):
                m = re.match(r"^specs/EPIC_(\d{3})_", src)
                if m and int(m.group(1)) <= 37:
                    continue
            kept.append(it)
        return kept

    migrated_count = 0
    if fix_legacy_paths and not is_source_repo:
        try:
            mig_res = run_mig(root, dry_run=False)
            for act in mig_res.get("actions") or []:
                if act.get("status") == "applied":
                    migrated_count += 1
                    applied.append(f"Migrated legacy path ({act.get('kind')}): {act.get('source')} -> {act.get('target')}")
        except Exception as exc:  # noqa: BLE001
            findings.append(
                {
                    "code": "DOC-20",
                    "category": "legacy_eos_paths",
                    "severity": "info",
                    "path": str(root),
                    "summary": f"Legacy EOS path migration encountered an error: {exc}",
                    "recommendation": "Inspect conflicts and run `cns migrate --dry-run` to review step by step.",
                    "auto_fixable": False,
                }
            )

    try:
        preview = run_mig(root, dry_run=True)
    except Exception:  # noqa: BLE001
        return findings, applied, {"pending_actions": 0, "conflicts": 0, "migrated": migrated_count}

    pending_actions = _filter_source_historical(list(preview.get("actions") or []))
    # Only flag DOC-20 if actual legacy EOS paths/files remain (not pure missing .gitignore entries covered by DOC-01)
    legacy_path_actions = [a for a in pending_actions if a.get("kind") != "gitignore"]
    conflicts = _filter_source_historical(list(preview.get("conflicts") or []))

    if legacy_path_actions:
        sample = ", ".join(f"{a['source']} -> {a['target']}" for a in legacy_path_actions[:4])
        extra = f" (+{len(legacy_path_actions) - 4} more)" if len(legacy_path_actions) > 4 else ""
        findings.append(
            {
                "code": "DOC-20",
                "category": "legacy_eos_paths",
                "severity": "info",
                "path": str(legacy_path_actions[0].get("source") or root),
                "summary": (
                    f"{len(legacy_path_actions)} legacy EOS path(s) still present ({sample}{extra}). "
                    "Dual-read keeps everything working, or migrate cleanly to SwarmCNS v2.0.0 `cns/` paths."
                ),
                "recommendation": (
                    "Preview with `cns migrate --dry-run`, or migrate automatically with "
                    "`cns doctor --fix-legacy-paths` / `cns migrate --apply`."
                ),
                "auto_fixable": not is_source_repo,
                "details": {
                    "actions": legacy_path_actions,
                    "conflicts": conflicts,
                },
            }
        )
    elif conflicts:
        sample = ", ".join(f"{c['source']} vs {c['target']}" for c in conflicts[:4])
        findings.append(
            {
                "code": "DOC-20",
                "category": "legacy_eos_path_conflicts",
                "severity": "info",
                "path": str(conflicts[0].get("source") or root),
                "summary": f"{len(conflicts)} legacy/canonical path pair(s) both exist ({sample}); preserved safely without overwriting.",
                "recommendation": "Inspect both copies and consolidate manually once verified (`cns migrate --dry-run`).",
                "auto_fixable": False,
                "details": {"conflicts": conflicts},
            }
        )

    return findings, applied, {
        "pending_actions": len(legacy_path_actions),
        "conflicts": len(conflicts),
        "migrated": migrated_count,
    }


def _scan_shipped_closeout_doc21(
    root: Path,
    *,
    epic_mod: Any | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run read-only DOC-21 Shipped-Card Closeout & GC drift scan."""
    findings: list[dict[str, Any]] = []
    try:
        scan = cns_gc.scan_shipped_drift(root, include_private=True, epic_mod=epic_mod)
    except Exception as exc:  # noqa: BLE001
        findings.append(
            {
                "code": "DOC-21",
                "category": "shipped_gc_scan_error",
                "severity": "warning",
                "path": "specs/",
                "summary": f"Failed to scan shipped-card closeout drift: {exc}",
                "recommendation": "Run `python3 cns/epic.py gc --shipped --dry-run` to inspect shipped epics/cards.",
                "auto_fixable": False,
            }
        )
        return findings, {}

    runtime_label = cns_config.resolve_runtime_dir(root).name
    for item in scan.get("items") or []:
        target_path = str(item.get("card_rel") or item.get("epic_rel") or "specs/")
        findings.append(
            {
                "code": "DOC-21",
                "category": str(item.get("kind") or "shipped_card_unclosed"),
                "severity": "warning",
                "path": target_path,
                "summary": str(item.get("reason") or ""),
                "recommendation": (
                    f"Preview with `python3 {runtime_label}/epic.py gc --shipped --dry-run` "
                    f"and close cleanly with `python3 {runtime_label}/epic.py gc --shipped --apply` "
                    "(never deletes files)."
                ),
                "auto_fixable": True,
                "details": {
                    "epic_id": item.get("epic_id"),
                    "card_id": item.get("card_id"),
                    "target_status": item.get("target_status"),
                    "matched_ref": item.get("matched_ref"),
                    "is_private": bool(item.get("is_private")),
                },
            }
        )
    return findings, {
        "epics_scanned": int(scan.get("epics_scanned") or 0),
        "cards_scanned": int(scan.get("cards_scanned") or 0),
        "counts": dict(scan.get("counts") or {}),
    }


def run_doctor(
    repo_root: Path | str,
    *,
    include_global: bool = True,
    check_epics: bool = True,
    fix_gitignore: bool = False,
    clean_junk: bool = False,
    fix: bool = False,
    fix_finops: bool = False,
    fix_stale_locks: bool = False,
    fix_legacy_paths: bool = False,
    from_version: str | None = None,
    global_home: Path | None = None,
    home_dir: Path | None = None,
    trusted_manifest_path: Path | None = None,
    epic_mod: Any | None = None,
) -> dict[str, Any]:
    """Run read-only EOS post-upgrade & repository hygiene diagnostics (with opt-in safe fixes)."""
    root = Path(repo_root).expanduser().resolve()
    installed_ver = detect_installed_eos_version(root)
    seen_rec = load_seen_version(root)
    findings: list[dict[str, Any]] = []
    applied_fixes: list[str] = []

    def _add(
        *,
        code: str,
        category: str,
        severity: str,
        path: str,
        summary: str,
        recommendation: str,
        auto_fixable: bool = False,
        details: dict[str, Any] | None = None,
    ) -> None:
        item: dict[str, Any] = {
            "code": code,
            "category": category,
            "severity": severity,
            "path": path,
            "summary": summary,
            "recommendation": recommendation,
            "auto_fixable": auto_fixable,
        }
        if details:
            item["details"] = details
        findings.append(item)

    # 1. .gitignore drift (DOC-01)
    cns_dir = cns_config.resolve_runtime_dir(root)
    runtime_label = cns_dir.name
    missing_gi = _find_missing_gitignore_entries(root)
    if missing_gi and (fix_gitignore or fix):
        added_gi = _apply_gitignore_fix(root, missing_gi)
        applied_fixes.append(f"Appended {len(added_gi)} missing SwarmCNS entries to .gitignore: {', '.join(added_gi)}")
        missing_gi = []
    if missing_gi:
        _add(
            code="DOC-01",
            category="gitignore",
            severity="warning",
            path=".gitignore",
            summary=f".gitignore is missing {len(missing_gi)} SwarmCNS local artifact pattern(s): {', '.join(missing_gi)}",
            recommendation=(
                f"Run `python3 {runtime_label}/epic.py doctor --fix-gitignore` (append-only) or add those lines to `.gitignore`."
            ),
            auto_fixable=True,
            details={"missing_entries": missing_gi},
        )

    # 2. Repo & global rule files (DOC-02 & DOC-03)
    if fix:
        refreshed_blocks = refresh_managed_rule_blocks(root)
        if refreshed_blocks:
            applied_fixes.append(
                f"Refreshed managed rule block(s) in {len(refreshed_blocks)} file(s): {', '.join(refreshed_blocks)}"
            )

    eff_global_home = home_dir if home_dir is not None else global_home
    lint_report = cns_rules_lint.lint_repo_rules(
        root,
        include_global=include_global,
        global_home=eff_global_home,
    )
    for f in lint_report.get("findings") or []:
        sev = str(f.get("severity") or "info")
        if sev not in ("error", "warning"):
            continue
        _add(
            code=str(f.get("code") or "RL-00"),
            category="rules",
            severity=sev,
            path=f"{f.get('file')}:{f.get('line', 1)}",
            summary=str(f.get("summary") or ""),
            recommendation=str(f.get("recommendation") or ""),
            details={"excerpt": f.get("excerpt", ""), "layer": f.get("layer", "")},
        )

    # Check repo instruction files for stale EOS version strings (major/minor behind current)
    for rf in cns_rules_lint._discover_repo_rule_files(root):
        rel = rf.relative_to(root).as_posix()
        stale_hits = _find_stale_eos_version_refs(rf, installed_ver)
        if not stale_hits:
            continue
        try:
            rf_text = rf.read_text(encoding="utf-8", errors="replace")
        except OSError:
            rf_text = ""
        for lineno, stale_v, excerpt in stale_hits:
            in_managed = _line_inside_valid_marker_block(rf_text, lineno)
            rec_msg = (
                f"Run `python3 {runtime_label}/epic.py doctor --fix` or `scripts/install.py --destination . --upgrade` "
                f"to refresh the managed marker block in `{rel}` (preserves custom prose outside markers)."
                if in_managed
                else (
                    f"Review {rel} against `{runtime_label}/CNS_AGENT_RULES.md` and `AGENTS.cns.example.md` "
                    f"(or run `scripts/install.py --destination . --upgrade --refresh-guide`) and update stale v{stale_v} clauses."
                )
            )
            _add(
                code="DOC-02",
                category="stale_repo_rules",
                severity="warning",
                path=f"{rel}:{lineno}",
                summary=f"Repo rule file references older EOS v{stale_v} (installed: v{installed_ver}).",
                recommendation=rec_msg,
                auto_fixable=in_managed,
                details={"stale_version": stale_v, "excerpt": excerpt, "in_managed_block": in_managed},
            )

    # Check accessible global IDE rule files for stale EOS version strings (never crashes on PermissionError)
    skipped_global: list[str] = list(lint_report.get("skipped_global_paths") or [])
    if include_global:
        global_files = cns_rules_lint._discover_global_rule_files(eff_global_home)
        for gf in global_files:
            # Only inspect global rule files that mention EOS
            try:
                gtext = gf.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if "eos" not in gtext.lower():
                continue
            stale_ghits = _find_stale_eos_version_refs(gf, installed_ver)
            for lineno, stale_v, excerpt in stale_ghits:
                _add(
                    code="DOC-03",
                    category="stale_global_rules",
                    severity="warning",
                    path=f"global:{gf.name}:{lineno}",
                    summary=f"Global IDE rule {gf} references older EOS v{stale_v} (installed: v{installed_ver}).",
                    recommendation=(
                        f"Ask the user before updating personal global rule {gf} to reflect EOS v{installed_ver}."
                    ),
                    details={"full_path": str(gf), "stale_version": stale_v, "excerpt": excerpt},
                )

    # Check global trusted runtime (~/.cns/trusted/OFFICIAL_MANIFEST.json, fallback ~/.eos/trusted/) staleness
    if trusted_manifest_path is not None:
        eff_trusted: Path | None = Path(trusted_manifest_path)
    elif include_global:
        if eff_global_home is not None:
            cand_cns_t = Path(eff_global_home).expanduser() / ".cns" / "trusted" / "OFFICIAL_MANIFEST.json"
            cand_eos_t = Path(eff_global_home).expanduser() / ".eos" / "trusted" / "OFFICIAL_MANIFEST.json"
            eff_trusted = cand_cns_t if (cand_cns_t.exists() or not cand_eos_t.exists()) else cand_eos_t
        else:
            eff_trusted = cns_trust.trusted_manifest_default_path()
    else:
        eff_trusted = None
    if eff_trusted is not None and not eff_trusted.is_symlink() and eff_trusted.is_file():
        try:
            ref_manifest = json.loads(eff_trusted.read_text(encoding="utf-8"))
            ref_ver = str(ref_manifest.get("cns_version") or "").strip()
            ref_sv = parse_semver(ref_ver)
            cur_sv = parse_semver(installed_ver)
            if ref_sv is not None and cur_sv is not None and ref_sv < cur_sv:
                _add(
                    code="DOC-03",
                    category="stale_global_trusted",
                    severity="warning",
                    path=str(eff_trusted),
                    summary=f"Global trusted CLI (~/.cns/trusted/) is on v{ref_ver}, older than repo v{installed_ver}.",
                    recommendation="Run `python3 /path/to/swarmcns/scripts/install_global.py --upgrade` to refresh `~/.cns/trusted/`.",
                )
        except (OSError, json.JSONDecodeError):
            pass

    # 3. Un-manifested files, leftover v1.x shipped files, OS junk, and supply-chain verification (DOC-04)
    leftover_v1 = _find_leftover_v1_framework_files(cns_dir)
    if leftover_v1 and fix:
        pruned_v1 = _prune_leftover_v1_framework_files(cns_dir, leftover_v1)
        if pruned_v1:
            applied_fixes.append(
                f"Removed {len(pruned_v1)} obsolete v1.x shipped framework file(s) inside {runtime_label}/: "
                + ", ".join(pruned_v1[:5])
                + (f" (+{len(pruned_v1) - 5} more)" if len(pruned_v1) > 5 else "")
            )
            leftover_v1 = [p for p in leftover_v1 if p not in pruned_v1]

    sec_report = cns_trust.verify_repo_security(
        root,
        trusted_manifest_path=eff_trusted,
        include_global=include_global,
        global_home=eff_global_home,
    )
    os_junk_files = list(sec_report.get("os_junk_files") or [])
    if os_junk_files and (clean_junk or fix) and cns_dir.is_dir() and not cns_dir.is_symlink():
        removed_junk: list[str] = []
        cns_res = cns_dir.resolve()
        for rel_j in os_junk_files:
            cand = (root / rel_j)
            try:
                if (
                    cand.is_file()
                    and not cand.is_symlink()
                    and cns_trust.is_os_junk_filename(cand.name)
                    and cand.resolve().is_relative_to(cns_res)
                ):
                    cand.unlink()
                    removed_junk.append(rel_j)
            except OSError:
                pass
        if removed_junk:
            applied_fixes.append(f"Removed {len(removed_junk)} OS metadata file(s) inside {runtime_label}/: {', '.join(removed_junk)}")
            os_junk_files = [p for p in os_junk_files if p not in removed_junk]

    if leftover_v1:
        has_exec_v1 = any(
            Path(rel).suffix.lower() in cns_trust.EXECUTABLE_CODE_SUFFIXES
            for rel in leftover_v1
        )
        sample_v1 = ", ".join(f"{runtime_label}/{p}" for p in leftover_v1[:5])
        extra_v1 = f" (+{len(leftover_v1) - 5} more)" if len(leftover_v1) > 5 else ""
        _add(
            code="DOC-04",
            category="legacy_v1_framework_files",
            severity="error" if has_exec_v1 else "warning",
            path=f"{runtime_label}/",
            summary=(
                f"Found {len(leftover_v1)} obsolete v1.x shipped framework file(s) inside `{runtime_label}/` "
                f"not in `CNS_MANIFEST.json`: {sample_v1}{extra_v1}."
            ),
            recommendation=(
                f"Run `python3 {runtime_label}/epic.py doctor --fix` (or `scripts/install.py --destination . --upgrade`) "
                f"to safely prune obsolete v1.x framework files while preserving user configs."
            ),
            auto_fixable=True,
            details={"files": leftover_v1},
        )

    leftover_v1_prefixes = tuple(f"{runtime_label}/{p}" for p in leftover_v1)
    if os_junk_files:
        _add(
            code="DOC-04",
            category="cns_os_junk",
            severity="warning",
            path=", ".join(os_junk_files[:5]),
            summary=f"Found {len(os_junk_files)} benign OS metadata file(s) inside {runtime_label}/: {', '.join(os_junk_files[:5])}",
            recommendation=(
                f"Run `python3 {runtime_label}/epic.py doctor --clean-junk` to remove OS metadata files inside `{runtime_label}/` "
                "(and consider adding `.DS_Store` to your global gitignore)."
            ),
            auto_fixable=True,
            details={"files": os_junk_files},
        )

    for w in sec_report.get("warnings") or []:
        w_str = str(w)
        if leftover_v1_prefixes and any(pref in w_str for pref in leftover_v1_prefixes):
            continue
        _add(
            code="DOC-04",
            category="cns_hygiene",
            severity="warning",
            path=f"{runtime_label}/",
            summary=w_str,
            recommendation=f"Inspect the file inside `{runtime_label}/`; remove deprecated leftover files or re-run `install.py --upgrade`.",
        )
    for crit in sec_report.get("critical_findings") or []:
        c_str = str(crit)
        if leftover_v1_prefixes and any(pref in c_str for pref in leftover_v1_prefixes):
            continue
        _add(
            code="DOC-04",
            category="security",
            severity="error",
            path=str(root),
            summary=c_str,
            recommendation="Run `cns verify-repo --strict` and resolve all critical security/integrity findings before claiming cards.",
        )

    # 4. Legacy epic compatibility summary (DOC-05)
    epic_summary: dict[str, Any] = {"epics_checked": 0, "epics_failing": 0, "failing": []}
    em = epic_mod
    if check_epics:
        if em is None:
            try:
                import epic as _epic_mod  # type: ignore[import-not-found]
                em = _epic_mod
            except ImportError:
                try:
                    from . import epic as _epic_mod  # type: ignore[no-redef]
                    em = _epic_mod
                except ImportError:
                    em = None

        target_epic = cns_config.resolve_runtime_file(root, "epic.py")
        use_target_subproc = False
        if (
            target_epic.is_file()
            and not target_epic.is_symlink()
            and os.environ.get("CNS_DOCTOR_IN_TARGET_SUBPROC") != "1"
        ):
            if em is None:
                use_target_subproc = True
            else:
                try:
                    em_file = Path(getattr(em, "__file__", "") or "").resolve()
                    use_target_subproc = em_file != target_epic.resolve()
                except OSError:
                    use_target_subproc = True

        if use_target_subproc:
            sub_env = dict(os.environ)
            sub_env["CNS_DOCTOR_IN_TARGET_SUBPROC"] = "1"
            try:
                proc = subprocess.run(
                    [
                        sys.executable,
                        str(target_epic),
                        "doctor",
                        "--repo",
                        str(root),
                        "--no-global",
                        "--json",
                    ],
                    cwd=str(root),
                    env=sub_env,
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=120,
                )
                parsed = json.loads(proc.stdout) if proc.stdout.strip() else None
                if isinstance(parsed, dict) and isinstance(parsed.get("epic_summary"), dict):
                    epic_summary = parsed["epic_summary"]
                else:
                    err_hint = (proc.stderr or "").strip().splitlines()
                    reason = err_hint[-1] if err_hint else f"exit code {proc.returncode}"
                    epic_summary["skipped_reason"] = reason
                    _add(
                        code="DOC-05",
                        category="legacy_epics",
                        severity="info",
                        path="specs/",
                        summary=(
                            f"Skipped cross-repo epic validation via {sys.executable} ({reason})."
                        ),
                        recommendation=(
                            "Run `cns/epic.py doctor` directly with the project's Python environment (e.g. Conda/venv with PyYAML)."
                        ),
                    )
            except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
                epic_summary["skipped_reason"] = str(exc)
                _add(
                    code="DOC-05",
                    category="legacy_epics",
                    severity="info",
                    path="specs/",
                    summary=f"Skipped cross-repo epic validation via {sys.executable} ({exc}).",
                    recommendation=(
                        f"Run `{runtime_label}/epic.py doctor` directly with the project's Python environment (e.g. Conda/venv with PyYAML)."
                    ),
                )
        elif em is not None:
            try:
                epics = em._iter_repo_epics_for_board(root)
            except Exception:
                epics = []
            epic_summary["epics_checked"] = len(epics)
            for ep in epics:
                try:
                    rep = em.validate(ep, strict=True)
                except Exception as exc:
                    epic_summary["epics_failing"] += 1
                    epic_summary["failing"].append({"epic": ep.name, "errors": [str(exc)]})
                    continue
                if not rep.ok:
                    epic_summary["epics_failing"] += 1
                    epic_summary["failing"].append(
                        {"epic": ep.name, "error_count": len(rep.errors), "sample": rep.errors[:3]}
                    )

        if epic_summary.get("epics_failing", 0) > 0:
            sample_names = ", ".join(x["epic"] for x in epic_summary["failing"][:5])
            _add(
                code="DOC-05",
                category="legacy_epics",
                severity="warning",
                path="specs/",
                summary=(
                    f"{epic_summary['epics_failing']} of {epic_summary['epics_checked']} epic(s) "
                    f"failed `validate --strict` ({sample_names})."
                ),
                recommendation=(
                    "Run `python3 cns/epic.py validate --strict --epic <EPIC_DIR>` to inspect legacy epic errors."
                ),
                details={"failing": epic_summary["failing"][:10]},
            )

        # 5. Forgotten / stale open cards across epics (DOC-06)
        forgotten = _scan_forgotten_open_cards(root)
        if forgotten:
            sample_cards = ", ".join(f"{x['epic']}/{x['id']}" for x in forgotten[:5])
            _add(
                code="DOC-06",
                category="forgotten_cards",
                severity="warning",
                path="specs/",
                summary=(
                    f"{len(forgotten)} potentially forgotten open card(s) detected across epics "
                    f"({sample_cards}): earlier-stage cards left `todo` behind completed later stages "
                    f"or `awaiting:` cards untouched for >=7 days."
                ),
                recommendation=(
                    "Review each card and either close completed work (`cns status <ID> done --clear-awaiting --epic <EPIC> && cns checkpoint --epic <EPIC>`) "
                    "or explicitly mark optional work `deferred`/`dropped`."
                ),
                details={"cards": forgotten[:15]},
            )

        # 6. Optional legacy done-card evidence SHA-256 backfill notice (DOC-07, info-only)
        try:
            import epic as _em_ev
            import streams as _st_ev

            _cfg_p = cns_config.resolve_repo_config_file(root)
            _unhashed: list[dict[str, Any]] = []
            _st_ev.scan_repo_stale_evidence(
                root,
                config_path=_cfg_p if (_cfg_p is not None and _cfg_p.is_file()) else None,
                warnings_out=_unhashed,
                epic_mod=_em_ev,
            )
            if _unhashed:
                _total_paths = sum(len(w.get("paths") or []) for w in _unhashed)
                _add(
                    code="DOC-07",
                    category="unhashed_legacy_evidence",
                    severity="info",
                    path="specs/",
                    summary=(
                        f"{len(_unhashed)} legacy done card(s) ({_total_paths} evidence path(s)) have no recorded "
                        f"SHA-256 evidence_hashes yet (everything still works, and new done cards are hashed automatically)."
                    ),
                    recommendation=(
                        "Optional: run `python3 cns/epic.py stale --backfill` to pin SHA-256 hashes on historical done cards."
                    ),
                    details={"cards": [w["uid"] for w in _unhashed[:15]], "total_paths": _total_paths},
                )
        except Exception as exc:  # noqa: BLE001
            _add(
                code="DOC-07",
                category="stale_evidence_probe_error",
                severity="warning",
                path="specs/",
                summary=f"Failed to scan legacy done-card evidence hashes: {exc}",
                recommendation="Run `python3 cns/epic.py stale` to inspect legacy done-card evidence hash state.",
            )

    # 8. Outbound webhook secret hygiene (DOC-09: never Git-tracked, 0600 permissions)
    doc_local_dir_name = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local").name
    try:
        ls_wh = (
            subprocess.run(
                ["git", "-C", str(root), "ls-files"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if _has_local_git_root(root)
            else None
        )
        if ls_wh is not None and ls_wh.returncode == 0:
            tracked_wh = [
                rel.strip()
                for rel in ls_wh.stdout.splitlines()
                if Path(rel.strip()).name == "webhooks.yaml"
            ]
            if tracked_wh:
                _add(
                    code="DOC-09",
                    category="webhook_secret_tracked",
                    severity="error",
                    path=", ".join(tracked_wh[:5]),
                    summary=(
                        f"Webhook config file(s) are tracked in Git ({', '.join(tracked_wh[:5])}), "
                        f"which exposes webhook URLs/tokens in repository history."
                    ),
                    recommendation=(
                        f"Move webhook configuration into gitignored `{doc_local_dir_name}/webhooks.yaml` (mode 0600) "
                        "or `~/.cns/webhooks.yaml`, rotate exposed webhook URLs, and untrack the file with `git rm --cached`."
                    ),
                    details={"tracked_files": tracked_wh[:10]},
                )
        local_dir_wh = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local")
        local_wh = local_dir_wh / "webhooks.yaml"
        wh_rel = f"{local_dir_wh.name}/webhooks.yaml"
        if local_wh.is_file() and not local_wh.is_symlink() and os.name != "nt":
            mode_bits = local_wh.stat().st_mode & 0o777
            if mode_bits & 0o077:
                _add(
                    code="DOC-09",
                    category="webhook_config_permissions",
                    severity="warning",
                    path=wh_rel,
                    summary=(
                        f"Local webhook config `{wh_rel}` has broad permissions "
                        f"(0o{mode_bits:03o}; recommended 0o600)."
                    ),
                    recommendation=f"Tighten permissions with `chmod 600 {wh_rel}`.",
                    details={"mode_octal": f"0o{mode_bits:03o}"},
                )
    except Exception as exc:  # noqa: BLE001
        _add(
            code="DOC-09",
            category="webhook_hygiene_probe_error",
            severity="warning",
            path=f"{doc_local_dir_name}/webhooks.yaml",
            summary=f"Failed to inspect webhook configuration hygiene: {exc}",
            recommendation=f"Inspect `{runtime_label}/webhooks.yaml`, `{doc_local_dir_name}/webhooks.yaml`, and Git tracking state.",
        )

    # 7. Unmerged/dirty/split-brain/stale linked git worktrees (DOC-08)
    try:
        for wt_finding in _scan_worktree_hygiene_doc08(root, epic_mod=em):
            _add(
                code=str(wt_finding.get("code") or "DOC-08"),
                category=str(wt_finding.get("category") or "unmerged_worktrees"),
                severity=str(wt_finding.get("severity") or "warning"),
                path=str(wt_finding.get("path") or ".git/worktrees"),
                summary=str(wt_finding.get("summary") or ""),
                recommendation=str(wt_finding.get("recommendation") or ""),
                details=wt_finding.get("details") if isinstance(wt_finding.get("details"), dict) else None,
            )
    except Exception as exc:  # noqa: BLE001
        _add(
            code="DOC-08",
            category="worktree_hygiene_probe_error",
            severity="warning",
            path=".git/worktrees",
            summary=f"Failed to inspect linked Git worktree hygiene: {exc}",
            recommendation="Run `git worktree list` and inspect linked worktree state.",
        )

    # 9. Multi-IDE EOS plugin staleness check (DOC-10)
    cur_sv = parse_semver(CNS_VERSION)
    stale_plugins: list[dict[str, Any]] = []
    if include_global:
        installed_plugins = _scan_installed_ide_plugins(eff_global_home, skipped=skipped_global)
        for p in installed_plugins:
            pver = p.get("version")
            p_sv = parse_semver(str(pver)) if pver else None
            hook_ver = p.get("hook_version")
            hook_sv = parse_semver(str(hook_ver)) if hook_ver else None
            if (
                p_sv is None
                or (cur_sv is not None and p_sv < cur_sv)
                or bool(p.get("missing_hook"))
                or (hook_ver is not None and (hook_sv is None or (cur_sv is not None and hook_sv < cur_sv)))
            ):
                stale_plugins.append(p)
    # Also inspect repo-local `.opencode/plugins/cns.ts` when present (even with `--no-global`).
    repo_opencode_hook = root / ".opencode" / "plugins" / "cns.ts"
    try:
        if repo_opencode_hook.is_file() and not repo_opencode_hook.is_symlink():
            raw_head = repo_opencode_hook.read_text(encoding="utf-8", errors="replace")[:2048]
            local_ver: str | None = None
            for ln in raw_head.splitlines():
                s = ln.strip()
                if s.startswith("// SwarmCNS-Plugin-Version:"):
                    local_ver = s.split(":", 1)[1].strip() or None
                    break
                if "SWARMCNS_OPENCODE_PLUGIN_VERSION" in s and "=" in s:
                    local_ver = s.split("=", 1)[1].strip().rstrip(";").strip().strip('"').strip("'") or None
                    break
            local_sv = parse_semver(local_ver) if local_ver else None
            if local_sv is None or (cur_sv is not None and local_sv < cur_sv):
                stale_plugins.append(
                    {
                        "target": "opencode-repo",
                        "path": str(repo_opencode_hook),
                        "install_dir": str(root / ".opencode"),
                        "version": local_ver,
                        "legacy_unstamped": local_ver is None,
                    }
                )
    except OSError:
        pass
    if stale_plugins:
        desc_parts: list[str] = []
        for p in stale_plugins:
            pver = p.get("version")
            if p.get("missing_hook"):
                desc_parts.append(f"{p['target']} (missing native plugins/cns.ts hook, run --upgrade)")
            elif pver:
                desc_parts.append(f"{p['target']} (installed v{pver}, expected >= v{CNS_VERSION})")
            else:
                desc_parts.append(f"{p['target']} (un-stamped legacy, expected v{CNS_VERSION})")
        _add(
            code="DOC-10",
            category="stale_ide_plugin",
            severity="warning",
            path=", ".join(p["path"] for p in stale_plugins),
            summary=(
                f"{len(stale_plugins)} installed SwarmCNS IDE plugin(s) lag SwarmCNS v{CNS_VERSION} "
                f"or lack a version stamp: {', '.join(desc_parts)}."
            ),
            recommendation=(
                "Run `python3 /path/to/swarmcns/scripts/install_plugin.py --target all --upgrade` "
                "(or `python3 /path/to/swarmcns/scripts/install_global.py --upgrade --upgrade-plugins`) "
                "to refresh all installed IDE plugins."
            ),
            details={"expected_version": CNS_VERSION, "stale_plugins": stale_plugins},
        )

    # 10. Local-only private stream & card leak-prevention check (DOC-11)
    # Note: PRIV-05 is owned by DOC-19 below so a single PRIV-05 leak is never double-reported.
    runtime_health: dict[str, Any] = {
        "python_version": sys.version.split()[0],
        "pyyaml_installed": False,
        "fallback_available": False,
        "yaml_backend": "unavailable",
    }
    try:
        import yaml as _yaml_probe  # noqa: PLC0415

        runtime_health["pyyaml_installed"] = bool(
            hasattr(_yaml_probe, "safe_load") and getattr(_yaml_probe, "__name__", "") == "yaml"
        )
    except Exception:  # noqa: BLE001
        runtime_health["pyyaml_installed"] = False
    try:
        try:
            import cns_yaml_fallback as _eos_yaml_fallback  # noqa: PLC0415
        except ImportError:  # pragma: no cover - package-relative fallback
            from . import cns_yaml_fallback as _eos_yaml_fallback  # noqa: PLC0415

        runtime_health["fallback_available"] = callable(getattr(_eos_yaml_fallback, "safe_load", None))
    except Exception:  # noqa: BLE001
        runtime_health["fallback_available"] = False
    if runtime_health["pyyaml_installed"]:
        runtime_health["yaml_backend"] = "pyyaml"
    elif runtime_health["fallback_available"]:
        runtime_health["yaml_backend"] = "stdlib_fallback"

    try:
        try:
            import cns_privacy as _eos_privacy
        except ImportError:  # pragma: no cover - package-relative fallback
            from . import cns_privacy as _eos_privacy
        priv_report = _eos_privacy.check_privacy(root, strict=True)
        saw_priv00_pin = False
        for pf in priv_report.get("findings") or []:
            pf_code = str(pf.get("code") or "")
            if pf_code == "PRIV-05":
                continue
            if pf_code == "PRIV-00" and (pf.get("details") or {}).get("decision") == "deny_policy_pin_tampered":
                saw_priv00_pin = True
            pf_details = {
                k: v
                for k, v in pf.items()
                if k not in ("severity", "path", "reason", "remediation")
            }
            if isinstance(pf.get("details"), dict):
                for dk, dv in pf["details"].items():
                    pf_details.setdefault(dk, dv)
            _add(
                code="DOC-11",
                category="privacy_leak",
                severity=str(pf.get("severity") or "error"),
                path=str(pf.get("path") or str(root)),
                summary=str(pf.get("reason") or "Privacy guardrail violation detected."),
                recommendation=str(
                    pf.get("remediation")
                    or "Run `python3 cns/epic.py check-privacy --strict` and untrack/gitignore or move private files."
                ),
                details=pf_details,
            )
        priv_policy = priv_report.get("policy") if isinstance(priv_report.get("policy"), dict) else None
        posture_info = _eos_privacy.resolve_repo_posture(root, policy=priv_policy)
        if posture_info.get("posture") == "local_only" and bool(posture_info.get("has_remote")):
            _add(
                code="DOC-11",
                category="privacy_posture_remote_mismatch",
                severity="warning",
                path="cns/cns_repo_config.yaml",
                summary=(
                    "Repository privacy posture is 'local_only', but a Git remote is now configured. "
                    "Switch to 'private_may_publish', 'public', or 'private_team' before pushing."
                ),
                recommendation=(
                    "Run `python3 cns/epic.py privacy posture --set private_may_publish` "
                    "(or `public` / `private_team`) and run `cns audit-public`."
                ),
                details={"repo_posture": "local_only", "has_remote": True},
            )
        if not saw_priv00_pin:
            pin_status = _eos_privacy.verify_repo_privacy_pin(root, priv_policy)
            if not pin_status.get("valid", True):
                cfg_file_obj = cns_config.resolve_repo_config_file(root)
                try:
                    cfg_rel_disp = (
                        cfg_file_obj.resolve().relative_to(root.resolve()).as_posix()
                        if cfg_file_obj is not None
                        else f"{runtime_label}/cns_repo_config.yaml"
                    )
                except ValueError:
                    cfg_rel_disp = f"{runtime_label}/cns_repo_config.yaml"
                _add(
                    code="DOC-11",
                    category="privacy_pin_tampered",
                    severity="error",
                    path=f"{doc_local_dir_name}/privacy_policy.yaml",
                    summary=str(
                        pin_status.get("message")
                        or "Repository privacy posture pin mismatch or tampered ledger (deny_policy_pin_tampered)."
                    ),
                    recommendation=f"Verify `{cfg_rel_disp}` and re-pin explicitly as a human via `cns privacy posture --set <posture>`.",
                    details={"decision": pin_status.get("reason", "deny_policy_pin_tampered")},
                )
        if runtime_health["yaml_backend"] == "unavailable":
            _add(
                code="DOC-11",
                category="runtime_yaml_unavailable",
                severity="warning",
                path="framework/cns_yaml_fallback.py",
                summary="Neither PyYAML nor stdlib cns_yaml_fallback is available in this Python runtime.",
                recommendation="Install PyYAML or ensure `cns_yaml_fallback.py` is present alongside `cns_config.py`.",
                details=dict(runtime_health),
            )
        find_leaks_fn = getattr(cns_config, "find_tracked_private_stream_settings_leaks", None)
        if callable(find_leaks_fn):
            for sf in find_leaks_fn(root):
                sf_cat = str(sf.get("category") or "stream_settings_hygiene")
                sf_path = str(sf.get("path") or f"{runtime_label}/cns_repo_config.yaml")
                sf_rec = (
                    f"Move private stream entries and settings into `{doc_local_dir_name}/cns_local_streams.yaml`."
                    if "private_stream" in sf_cat
                    else "Fix invalid `card_id_prefix` or `stream_settings` values in configuration."
                )
                _add(
                    code="DOC-11",
                    category=sf_cat,
                    severity=str(sf.get("severity") or "error"),
                    path=sf_path,
                    summary=str(sf.get("summary") or "Invalid stream_settings or private stream leak detected."),
                    recommendation=sf_rec,
                    details=dict(sf.get("details") or sf),
                )
    except Exception as exc:  # noqa: BLE001
        _add(
            code="DOC-11",
            category="privacy_leak",
            severity="error",
            path=str(root),
            summary=f"Privacy guardrail check failed closed: {exc}",
            recommendation="Inspect `cns/cns_repo_config.yaml` and `.cns-local/privacy_policy.yaml` and run `python3 cns/epic.py check-privacy --strict`.",
        )

    # 11. Cross-epic backlog & promotion reconciliation (DOC-12)
    if check_epics:
        try:
            try:
                import cns_backlog as _eos_backlog
            except ImportError:  # pragma: no cover - package-relative fallback
                from . import cns_backlog as _eos_backlog

            for bf in _eos_backlog.doctor_backlog_findings(root, epic_mod=epic_mod):
                _add(
                    code=str(bf.get("code") or "DOC-12"),
                    category=str(bf.get("category") or "backlog_reconciliation"),
                    severity=str(bf.get("severity") or "warning"),
                    path=str(bf.get("path") or "specs/"),
                    summary=str(bf.get("summary") or ""),
                    recommendation=str(bf.get("recommendation") or ""),
                    details=bf.get("details") if isinstance(bf.get("details"), dict) else None,
                )
        except Exception as exc:  # noqa: BLE001
            _add(
                code="DOC-12",
                category="backlog_reconciliation",
                severity="error",
                path="specs/",
                summary=f"Cross-epic backlog reconciliation check failed closed: {exc}",
                recommendation="Run `python3 cns/epic.py stale --strict --check-backlog` to inspect backlog link integrity.",
            )

    # 12. GitHub workflow security & shallow-checkout hygiene (DOC-13)
    for wf_finding in _scan_github_workflow_hygiene(root):
        _add(
            code=str(wf_finding.get("code") or "DOC-13"),
            category=str(wf_finding.get("category") or "github_workflow_hygiene"),
            severity=str(wf_finding.get("severity") or "warning"),
            path=str(wf_finding.get("path") or ".github/workflows"),
            summary=str(wf_finding.get("summary") or ""),
            recommendation=str(wf_finding.get("recommendation") or ""),
            details=wf_finding.get("details") if isinstance(wf_finding.get("details"), dict) else None,
        )

    # 13. Reversible rule-marker integrity & ephemeral uvx/pipx tool_path check (DOC-14)
    for mk_finding in _scan_marker_and_tool_path_hygiene(root):
        _add(
            code=str(mk_finding.get("code") or "DOC-14"),
            category=str(mk_finding.get("category") or "marker_tool_path_hygiene"),
            severity=str(mk_finding.get("severity") or "error"),
            path=str(mk_finding.get("path") or str(root)),
            summary=str(mk_finding.get("summary") or ""),
            recommendation=str(mk_finding.get("recommendation") or ""),
            details=mk_finding.get("details") if isinstance(mk_finding.get("details"), dict) else None,
        )

    # 14. FinOps & local runtime artifact hygiene (DOC-15)
    finops_findings, finops_fixes, finops_pricing_status = _scan_finops_hygiene_doc15(
        root,
        fix_permissions=bool(fix or fix_finops),
        reprice_records=bool(fix or fix_finops),
    )
    applied_fixes.extend(finops_fixes)
    for fo_finding in finops_findings:
        _add(
            code=str(fo_finding.get("code") or "DOC-15"),
            category=str(fo_finding.get("category") or "finops_hygiene"),
            severity=str(fo_finding.get("severity") or "warning"),
            path=str(fo_finding.get("path") or doc_local_dir_name),
            summary=str(fo_finding.get("summary") or ""),
            recommendation=str(fo_finding.get("recommendation") or ""),
            auto_fixable=bool(fo_finding.get("auto_fixable", False)),
            details=fo_finding.get("details") if isinstance(fo_finding.get("details"), dict) else None,
        )

    # 15. Local wake_on trigger health & readiness check (DOC-16, strictly read-only, no global state)
    wake_findings, wake_on_summary = _scan_wake_triggers_doc16(root)
    for wk_finding in wake_findings:
        _add(
            code=str(wk_finding.get("code") or "DOC-16"),
            category=str(wk_finding.get("category") or "wake_on_health"),
            severity=str(wk_finding.get("severity") or "info"),
            path=str(wk_finding.get("path") or "specs/"),
            summary=str(wk_finding.get("summary") or ""),
            recommendation=str(wk_finding.get("recommendation") or ""),
            auto_fixable=False,
            details=wk_finding.get("details") if isinstance(wk_finding.get("details"), dict) else None,
        )

    # 16. Autopilot Kernel, Reflex, Admitted Skills & Kill-Switch health check (DOC-17, read-only)
    autopilot_findings, autopilot_summary = _scan_autopilot_health_doc17(root)
    for ap_finding in autopilot_findings:
        _add(
            code=str(ap_finding.get("code") or "DOC-17"),
            category=str(ap_finding.get("category") or "autopilot_health"),
            severity=str(ap_finding.get("severity") or "warning"),
            path=str(ap_finding.get("path") or doc_local_dir_name),
            summary=str(ap_finding.get("summary") or ""),
            recommendation=str(ap_finding.get("recommendation") or ""),
            auto_fixable=False,
            details=ap_finding.get("details") if isinstance(ap_finding.get("details"), dict) else None,
        )

    # 17. Stale Git lockfiles, stuck mid-op markers, broken worktree gitdirs, dead claim PIDs (DOC-18)
    #     NOTE: fix_stale_locks MUST NEVER be enabled by generic fix=True.
    doc18_findings, doc18_fixes, workspace_friction_summary = _scan_workspace_friction_doc18(
        root,
        fix_stale_locks=bool(fix_stale_locks),
        epic_mod=epic_mod,
    )
    applied_fixes.extend(doc18_fixes)
    for wf18 in doc18_findings:
        _add(
            code=str(wf18.get("code") or "DOC-18"),
            category=str(wf18.get("category") or "workspace_friction"),
            severity=str(wf18.get("severity") or "warning"),
            path=str(wf18.get("path") or ".git"),
            summary=str(wf18.get("summary") or ""),
            recommendation=str(wf18.get("recommendation") or ""),
            auto_fixable=bool(wf18.get("auto_fixable", False)),
            details=wf18.get("details") if isinstance(wf18.get("details"), dict) else None,
        )

    # 18. Governance, Private-Department Hygiene & Ledger Permissions (DOC-19)
    doc19_findings, doc19_fixes, governance_hygiene_summary = _scan_governance_and_ledger_hygiene_doc19(
        root,
        fix=bool(fix),
    )
    applied_fixes.extend(doc19_fixes)
    mcp_sibling_audit = check_mcp_sibling_configs(root)
    doc19_findings.extend(mcp_sibling_audit.get("findings") or [])
    governance_hygiene_summary["mcp_sibling_configs_checked"] = mcp_sibling_audit.get("configs_checked") or []
    governance_hygiene_summary["mcp_sibling_warnings"] = len(mcp_sibling_audit.get("findings") or [])
    for gh19 in doc19_findings:
        _add(
            code=str(gh19.get("code") or "DOC-19"),
            category=str(gh19.get("category") or "governance_hygiene"),
            severity=str(gh19.get("severity") or "warning"),
            path=str(gh19.get("path") or doc_local_dir_name),
            summary=str(gh19.get("summary") or ""),
            recommendation=str(gh19.get("recommendation") or ""),
            auto_fixable=bool(gh19.get("auto_fixable", False)),
            details=gh19.get("details") if isinstance(gh19.get("details"), dict) else None,
        )

    # 19. Legacy EOS path detection & optional migration (DOC-20, info-only unless --fix-legacy-paths)
    doc20_findings, doc20_fixes, legacy_paths_summary = _scan_legacy_eos_paths_doc20(
        root,
        fix_legacy_paths=bool(fix_legacy_paths),
        epic_mod=epic_mod,
    )
    applied_fixes.extend(doc20_fixes)
    for lp20 in doc20_findings:
        _add(
            code=str(lp20.get("code") or "DOC-20"),
            category=str(lp20.get("category") or "legacy_eos_paths"),
            severity=str(lp20.get("severity") or "info"),
            path=str(lp20.get("path") or str(root)),
            summary=str(lp20.get("summary") or ""),
            recommendation=str(lp20.get("recommendation") or ""),
            auto_fixable=bool(lp20.get("auto_fixable", False)),
            details=lp20.get("details") if isinstance(lp20.get("details"), dict) else None,
        )

    # 20. Shipped-Card Closeout & GC drift check (DOC-21)
    doc21_findings, shipped_gc_summary = _scan_shipped_closeout_doc21(root, epic_mod=em)
    for sc21 in doc21_findings:
        _add(
            code=str(sc21.get("code") or "DOC-21"),
            category=str(sc21.get("category") or "shipped_card_unclosed"),
            severity=str(sc21.get("severity") or "warning"),
            path=str(sc21.get("path") or "specs/"),
            summary=str(sc21.get("summary") or ""),
            recommendation=str(sc21.get("recommendation") or ""),
            auto_fixable=bool(sc21.get("auto_fixable", True)),
            details=sc21.get("details") if isinstance(sc21.get("details"), dict) else None,
        )

    checks_executed = [
        f"DOC-{idx:02d}"
        for idx in range(1, 22)
        if check_epics or idx not in (5, 6, 7, 12)
    ]

    errors = [f for f in findings if f["severity"] == "error"]
    warnings = [f for f in findings if f["severity"] == "warning"]
    actionable_count = len(errors) + len(warnings)

    cross_model_hint: str | None = None
    try:
        import cns_init as _cns_init  # noqa: PLC0415

        cfg_path = cns_config.resolve_repo_config_file(root)
        repo_cfg_obj: dict[str, Any] = {}
        if cfg_path is not None and cfg_path.is_file() and not cfg_path.is_symlink():
            loaded_cfg = cns_config.yaml_safe_load(cfg_path.read_text(encoding="utf-8"))
            if isinstance(loaded_cfg, dict):
                repo_cfg_obj = loaded_cfg
        sk_cfg = repo_cfg_obj.get("skeptic") if isinstance(repo_cfg_obj.get("skeptic"), dict) else {}
        cm_enabled = bool(sk_cfg.get("require_different_model_family", False))
        if not cm_enabled and not _cns_init.is_hint_dismissed(root, "cross_model_qa"):
            cross_model_hint = _cns_init.CROSS_MODEL_DISCOVERY_HINT
    except Exception:  # noqa: BLE001 — optional hint never breaks doctor diagnostics
        cross_model_hint = None

    return {
        "ok": len(errors) == 0,
        "clean": actionable_count == 0,
        "repo_root": str(root),
        "installed_version": installed_ver,
        "from_version": from_version,
        "previous_seen_version": seen_rec.get("seen_version"),
        "watermark_path": str(watermark_path(root)),
        "counts": {
            "errors": len(errors),
            "warnings": len(warnings),
            "actionable": actionable_count,
            "applied_fixes": len(applied_fixes),
        },
        "applied_fixes": applied_fixes,
        "missing_gitignore": missing_gi,
        "os_junk_files": os_junk_files,
        "skipped_global_paths": skipped_global,
        "epic_summary": epic_summary,
        "checks_executed": checks_executed,
        "finops_pricing_status": finops_pricing_status,
        "wake_on_summary": wake_on_summary,
        "autopilot_summary": autopilot_summary,
        "workspace_friction_summary": workspace_friction_summary,
        "governance_hygiene_summary": governance_hygiene_summary,
        "legacy_paths_summary": legacy_paths_summary,
        "shipped_gc_summary": shipped_gc_summary,
        "runtime_health": runtime_health,
        "findings": findings,
        "cross_model_hint": cross_model_hint,
        "automation_tip": OPTIONAL_AUTOMATION_TIP,
    }


def check_post_upgrade_notice(
    repo_root: Path | str,
    *,
    auto_ack_if_clean: bool = True,
    global_home: Path | None = None,
    home_dir: Path | None = None,
    trusted_manifest_path: Path | None = None,
) -> dict[str, Any] | None:
    """Return a concise post-upgrade notice dict if EOS upgraded on this machine and hygiene drift exists.

    Fast-paths in <1ms when ``.eos-local/last_seen_eos_version.json`` already matches the
    installed version, or when the repo does not vendor ``eos/epic.py``.
    """
    root = Path(repo_root).expanduser().resolve()
    if not (root / "cns" / "epic.py").is_file() and not (root / "eos" / "epic.py").is_file():
        return None
    installed_ver = detect_installed_eos_version(root)
    seen_rec = load_seen_version(root)
    prev_seen = str(seen_rec.get("seen_version") or "").strip()
    if prev_seen == installed_ver:
        return None

    report = run_doctor(
        root,
        include_global=True,
        check_epics=False,
        global_home=global_home,
        home_dir=home_dir,
        trusted_manifest_path=trusted_manifest_path,
    )
    actionable = int(report["counts"]["actionable"])
    if actionable == 0:
        if auto_ack_if_clean:
            try:
                ack_doctor_version(root, version=installed_ver, reason="auto_clean")
            except OSError:
                pass
        return None

    cats = sorted({str(f.get("category") or "hygiene") for f in report["findings"] if f.get("severity") in ("error", "warning")})
    ver_span = f"v{prev_seen} -> v{installed_ver}" if prev_seen else f"v{installed_ver}"
    runtime_label = cns_config.resolve_runtime_dir(root).name
    doc_cmd = f"python3 {runtime_label}/epic.py doctor"
    ack_cmd = f"python3 {runtime_label}/epic.py doctor --ack"
    banner_lines = [
        f"⬆️ SwarmCNS POST-UPGRADE CHECK ({ver_span}): {actionable} hygiene item(s) need review ({', '.join(cats[:5])}).",
        f"   Run `{doc_cmd}` to review with the owner before fixing, then `cns doctor --ack` (or `{ack_cmd}`) to clear.",
    ]
    return {
        "installed_version": installed_ver,
        "previous_seen_version": prev_seen or None,
        "actionable_count": actionable,
        "categories": cats,
        "banner_lines": banner_lines,
        "command": doc_cmd,
        "ack_command": ack_cmd,
    }


def format_doctor_report(report: dict[str, Any]) -> str:
    """Format a human- and agent-readable SwarmCNS Doctor & Post-Upgrade Checklist."""
    ver_hdr = f"v{report['installed_version']}"
    if report.get("from_version") and report["from_version"] != report["installed_version"]:
        ver_hdr = f"v{report['from_version']} -> v{report['installed_version']}"
    raw_root = report.get("repo_root")
    runtime_label = cns_config.resolve_runtime_dir(Path(raw_root)).name if raw_root else "cns"
    c = report["counts"]
    lines = [
        f"SwarmCNS Doctor ({ver_hdr}) — {report['repo_root']}",
        f"Summary: {c['errors']} error(s), {c['warnings']} warning(s), {c['applied_fixes']} fix(es) applied",
    ]
    if report.get("applied_fixes"):
        lines.append("")
        lines.append("Applied fixes:")
        for fx in report["applied_fixes"]:
            lines.append(f"  [FIXED] {fx}")

    if not report["findings"]:
        lines.append("")
        lines.append(f"OK: repository `.gitignore`, rules, `{runtime_label}/` manifest, and epics look clean!")
    else:
        lines.append("")
        lines.append("Post-Upgrade & Hygiene Findings (read-only — ask owner before modifying rules/files):")
        for f in report["findings"]:
            sev = str(f["severity"]).upper()
            fix_tag = " [auto-fixable]" if f.get("auto_fixable") else ""
            lines.append(f"  [{sev}] {f['code']} ({f['category']}) {f['path']}{fix_tag}")
            lines.append(f"    Issue: {f['summary']}")
            lines.append(f"    Fix:   {f['recommendation']}")

    if report.get("missing_gitignore"):
        lines.append("")
        lines.append(f"Copy-ready .gitignore snippet (or run `python3 {runtime_label}/epic.py doctor --fix-gitignore`):")
        for pat in report["missing_gitignore"]:
            lines.append(f"  {pat}")

    if report.get("skipped_global_paths"):
        lines.append("")
        lines.append(
            f"Note: skipped {len(report['skipped_global_paths'])} unreadable global rule path(s) "
            f"(e.g. sandboxed PermissionError)."
        )

    lines.append("")
    lines.append(
        f"Reminder: If your local SwarmCNS Dashboard server (`cns site serve`) is running, "
        f"restart it and reload your browser tab to pick up SwarmCNS v{report['installed_version']}."
    )
    if report.get("cross_model_hint"):
        lines.append(f"Tip: {report['cross_model_hint']}")
    lines.append(report["automation_tip"])
    if c["actionable"] > 0:
        lines.append(
            f"When finished reviewing/applying fixes, run `cns doctor --ack` (or `python3 {runtime_label}/epic.py doctor --ack`) "
            "to silence the post-upgrade notice for this version on this machine."
        )
    return "\n".join(lines)


__all__ = [
    "OPTIONAL_AUTOMATION_TIP",
    "REQUIRED_GITIGNORE_ENTRIES",
    "STALE_LOCK_GATE_DECISIONS",
    "WATERMARK_FILENAME",
    "ack_doctor_version",
    "check_post_upgrade_notice",
    "fast_ack_report",
    "detect_installed_eos_version",
    "evaluate_stale_lock_gate",
    "format_doctor_report",
    "load_seen_version",
    "parse_semver",
    "refresh_managed_rule_blocks",
    "run_doctor",
    "watermark_path",
]
