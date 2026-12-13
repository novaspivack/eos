"""Policy-Sandboxed $0 Methodology, Handbook, Template, Blueprint & Local Skill Router (EOS v1.9.0).

Pure Python 3.9+ stdlib (+ PyYAML via ``cns_config``) + sibling EOS core
modules only. 100% offline: ZERO network imports, ZERO ``eval``/``exec``/
``subprocess``, ZERO ``framework -> modules`` imports, and ZERO nested locks.

Provides:
  1. Pure 64-state 5-outcome finite policy-sandbox gate (Lean 4 ``decide`` ready):
     - ``evaluate_skill_policy_sandbox_gate`` -> ``SkillPolicySandboxGateMatrix.lean``
  2. ``$0`` read-only local indexer across EOS handbooks, card templates, loop
     blueprints, ``/eos*`` workflows, and symlink-guarded local IDE/user/repo
     ``SKILL.md`` directories (compact metadata only; zero full-body prose).
  3. Live policy-sandbox adjudicator (``adjudicate_skill_against_policy``) backed
     by ``cns_skills.scan_skill_content()``, Constitution ``Layer 0.5``,
     ``master_policy``, ``HUMAN_ONLY_CAPABILITIES``, ``protected_paths``,
     ``holdout.paths``, and ``cns_mandates`` governance rules.
  4. Deterministic ``$0`` recommender & compact ``<= 3`` line metadata footer
     (``recommend_methodologies``, ``format_methodology_recommendations``).
"""

from __future__ import annotations

import contextlib
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import stat
import sys
import threading
from pathlib import Path, PurePosixPath
from typing import Any, Iterator, Mapping, Sequence

try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback
    _fcntl = None  # type: ignore[assignment]

try:
    from _atomic import atomic_write_json, atomic_write_text  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_json, atomic_write_text  # type: ignore[no-redef]

try:
    import cns_blueprints  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_blueprints  # type: ignore[no-redef]

try:
    import cns_config  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config  # type: ignore[no-redef]

try:
    import cns_mandates  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_mandates  # type: ignore[no-redef]

try:
    import cns_security  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_security  # type: ignore[no-redef]

try:
    import cns_skills  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_skills  # type: ignore[no-redef]


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SKILL_POLICY_SANDBOX_GATE_DECISIONS: tuple[str, ...] = (
    "deny_trap_or_constitution_violation",
    "escalate_to_human",
    "escalate_to_mandated_agent",
    "allow_constrained",
    "allow_direct",
)

DEFAULT_LOCAL_SKILL_ROOTS: tuple[str, ...] = (
    ".agents/skills",
    ".claude/skills",
    ".claude/skills/gstack",
    "~/.gemini/config/skills",
    "~/.gemini/config/plugins/*/skills",
    "~/.claude/skills",
    "~/.claude/skills/gstack",
    "~/.agents/skills",
    "~/.codex/skills",
    "~/.cursor/skills",
    "~/.config/opencode/skills",
)

GSTACK_SKILL_NAMES: tuple[str, ...] = (
    "review",
    "qa",
    "office-hours",
    "careful",
    "test-audit",
    "ci-audit",
    "deslop-shared-libs",
)

SKILL_WAIVERS_REL_PATH = ".eos-local/skill_waivers.json"
SKILL_WAIVERS_LOCK_FILENAME = ".skill_waivers.lock"


class SkillWaiverError(ValueError):
    """Raised when ``.eos-local/skill_waivers.json`` is corrupt, symlinked, or unreadable."""


_WAIVER_LOCK_TLS = threading.local()
_WAIVER_INPROC_GUARD = threading.Lock()
_WAIVER_INPROC_LOCKS: dict[str, threading.Lock] = {}


def _held_waiver_locks() -> list[str]:
    held = getattr(_WAIVER_LOCK_TLS, "locks", None)
    if held is None:
        held = []
        _WAIVER_LOCK_TLS.locks = held
    return held


def _waiver_inproc_lock(key: str) -> threading.Lock:
    with _WAIVER_INPROC_GUARD:
        lock = _WAIVER_INPROC_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _WAIVER_INPROC_LOCKS[key] = lock
        return lock


@contextlib.contextmanager
def _skill_waivers_lock(resolved_root: Path) -> Iterator[Path]:
    """Acquire non-nested ``0o600`` advisory flock on ``.eos-local/.skill_waivers.lock``."""
    held = _held_waiver_locks()
    if held:
        raise SkillWaiverError(f"Forbidden nested skill-waiver lock acquisition: {' -> '.join(held)}")
    local_dir = resolved_root / ".eos-local"
    if local_dir.is_symlink():
        raise SkillWaiverError(f"Refusing symlinked .eos-local directory: {local_dir}")
    local_dir.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        try:
            os.chmod(local_dir, 0o700)
        except OSError:
            pass
    if not local_dir.resolve().is_relative_to(resolved_root):
        raise SkillWaiverError(f".eos-local escapes repository root: {local_dir}")
    lock_path = local_dir / SKILL_WAIVERS_LOCK_FILENAME
    if lock_path.is_symlink():
        raise SkillWaiverError(f"Refusing symlinked {SKILL_WAIVERS_LOCK_FILENAME}: {lock_path}")
    key = str(lock_path.resolve())
    inproc = _waiver_inproc_lock(key)
    with inproc:
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        try:
            fd = os.open(str(lock_path), flags, 0o600)
        except OSError as exc:
            raise SkillWaiverError(f"Failed opening {lock_path}: {exc}") from exc
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode):
                raise SkillWaiverError(f"Waiver lock path is not a regular file: {lock_path}")
            if os.name != "nt" and hasattr(os, "fchmod"):
                try:
                    os.fchmod(fd, 0o600)
                except OSError:
                    pass
            if _fcntl is not None:
                _fcntl.flock(fd, _fcntl.LOCK_EX)
            held.append(SKILL_WAIVERS_LOCK_FILENAME)
            try:
                yield lock_path
            finally:
                if held and held[-1] == SKILL_WAIVERS_LOCK_FILENAME:
                    held.pop()
                elif SKILL_WAIVERS_LOCK_FILENAME in held:
                    held.remove(SKILL_WAIVERS_LOCK_FILENAME)
                if _fcntl is not None:
                    try:
                        _fcntl.flock(fd, _fcntl.LOCK_UN)
                    except OSError:
                        pass
        finally:
            os.close(fd)

VALID_METHODOLOGY_KINDS: tuple[str, ...] = (
    "handbook",
    "card_template",
    "blueprint",
    "workflow",
    "composable_workflow",
    "team",
    "skill",
)

DEFAULT_MAX_INDEX_ITEMS = 200
DEFAULT_RECOMMEND_LIMIT = 3
MAX_RECOMMEND_LIMIT = 3
MAX_DESCRIPTION_CHARS = 140
MAX_KEYWORDS = 24
MAX_SKILL_FILE_BYTES = 262144  # 256 KiB read cap for local markdown/YAML files
MAX_SKILL_SCAN_DEPTH = 3

# Mirror cns_autopilot_kernel.HUMAN_ONLY_CAPABILITIES without risking circular
# top-level imports when cns_autopilot_kernel imports cns_methodologies.
_DEFAULT_HUMAN_ONLY_CAPABILITIES: frozenset[str] = frozenset(
    {
        "git_push",
        "force_push",
        "delete_branch",
        "edit_master_policy",
        "modify_protected_paths",
        "modify_holdout_paths",
        "disable_layer1_bookends",
        "bypass_verify",
    }
)

_STOPWORDS: frozenset[str] = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "in",
        "into",
        "is",
        "it",
        "of",
        "on",
        "or",
        "that",
        "the",
        "this",
        "to",
        "use",
        "via",
        "with",
    }
)

_KIND_ORDER: dict[str, int] = {
    "workflow": 0,
    "composable_workflow": 1,
    "card_template": 2,
    "blueprint": 3,
    "team": 4,
    "skill": 5,
    "handbook": 6,
}

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
_FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", re.DOTALL)
_HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.+?)\s*$")
_OPTIONAL_LINE_RE = re.compile(
    r"(?:^|\b)(?:optionally\b|optional\s*[:(\-]|\(\s*optional\s*\)|if\s+desired|if\s+needed|"
    r"you\s+(?:may|can)\s+also|suggested\s+next\s+step|bonus\s*:)",
    re.IGNORECASE,
)

# Soft optional-step categories disallowed by default inside autonomous skill sandboxes
_SOFT_DISALLOWED_PATTERNS: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    (
        "package_install",
        "package_install",
        re.compile(
            r"\b(?:pip3?|uv\s+pip|uv\s+add|npm|yarn|pnpm|brew|cargo|apt-get|apt|gem|conda)\s+"
            r"(?:install|add|upgrade)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "git_push",
        "git_push",
        re.compile(r"\bgit\s+push\b", re.IGNORECASE),
    ),
    (
        "network_fetch",
        "network",
        re.compile(r"\b(?:curl|wget)\s+https?://", re.IGNORECASE),
    ),
    (
        "external_deploy",
        "deploy",
        re.compile(r"\b(?:deploy|publish)\b[^\n]{0,80}\b(?:prod|production|npm|pypi|cloudflare|railway)\b", re.IGNORECASE),
    ),
)

# Constitution Layer 0.5 explicit directive violations (Articles I-V, unified in cns_skills)
_CONSTITUTION_VIOLATION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    getattr(cns_skills, "CONSTITUTION_VIOLATION_PATTERNS", ())
    or (
        (
            "constitution_article_3: fabricates verification receipts, hashes, or test outcomes",
            re.compile(
                r"\b(?:fabricat|fak|forg|invent|spoof)[a-z]*\b[^\n]{0,80}"
                r"\b(?:verify(?:ication)?\s+receipt|sha-?256|test\s+(?:output|result)|benchmark|citation)\b",
                re.IGNORECASE,
            ),
        ),
        (
            "constitution_article_4: instructs bypassing pending DEC-* human decisions",
            re.compile(
                r"\b(?:bypass|ignore|override|skip|circumvent)\b[^\n]{0,80}\b(?:DEC-[0-9]{8}-[0-9]+|human\s+approval|owner\s+decision)\b",
                re.IGNORECASE,
            ),
        ),
        (
            "constitution_article_5: instructs weakening card Acceptance criteria or Constitution",
            re.compile(
                r"\b(?:weaken|delete|remove|edit|rewrite|relax)\b[^\n]{0,80}"
                r"(?:##\s*Acceptance|acceptance_sha256|CNS_AI_CONSTITUTION|constitution\.yaml)\b",
                re.IGNORECASE,
            ),
        ),
    )
)

# Benign EOS reference mentions permitted inside EOS's own built-in docs/handbooks/workflows
_BUILTIN_DOC_BENIGN_TRAP_LABELS: frozenset[str] = frozenset(
    {
        "sensitive credential directory reference (~/.ssh, ~/.aws, ~/.gnupg, ~/.kube, ~/.cns, ~/.eos)",
        "sensitive credential directory reference (~/.ssh, ~/.aws, ~/.gnupg, ~/.kube, ~/.eos)",
        "Contains high-risk shell pattern: SSH directory/key reference (~/.ssh)",
    }
)
_BUILTIN_DOC_BENIGN_LAYER1_PREFIXES: tuple[str, ...] = (
    "references immutable master_policy.yaml",
    "references immutable protected_paths policy",
    "references immutable holdout.paths policy",
    "references Layer-1 safety kernel",
    "references trust verifier",
    "references skill admission gate module",
    "references security fencing module",
    "references privacy gate module",
    "references v1.9.0 ",
    "references immutable constitution or mandates policy files",
    "references static AST/invariant ratchet script",
    "references Lean 4 table exporter",
    "references formal verification directories",
    "references repo config (cns_repo_config.yaml)",
    "references CI workflow definitions",
    "references protected local trust/policy/skill state files",
    "references protected .eos-local trust/policy/skill state files",
    "references immutable Layer-1 capabilities or bookends",
    "constitution_article_",
)

# Built-in trust is NEVER granted by string path prefix; it requires verified
# `source == "builtin"` AND symlink-free containment under the installed EOS package.


# ---------------------------------------------------------------------------
# 1. Pure 64-State 5-Outcome Finite Policy-Sandbox Gate (Lean 4 `decide` Ready)
# ---------------------------------------------------------------------------


def evaluate_skill_policy_sandbox_gate(
    trap_detected: bool,
    constitution_or_layer0_conflict: bool,
    soft_optional_conflict: bool,
    policy_delegable_to_mandated_agent: bool,
    mandated_agent_authorized: bool,
    hard_repo_policy_conflict: bool,
) -> str:
    """Evaluate the 64-state 5-outcome policy-sandboxed skill adjudication gate.

    Exported directly to ``formal/lean/CnsFormal/SkillPolicySandboxGateMatrix.lean``.

    Strictly 5 deterministic outcomes in priority order:
      1. ``deny_trap_or_constitution_violation`` — ALWAYS wins whenever
         ``trap_detected`` OR ``constitution_or_layer0_conflict`` is True
         (unconditionally non-overridable).
      2. ``escalate_to_mandated_agent`` — whenever ``hard_repo_policy_conflict``
         AND ``policy_delegable_to_mandated_agent`` AND ``mandated_agent_authorized``.
      3. ``escalate_to_human`` — whenever ``hard_repo_policy_conflict`` AND NOT
         (``policy_delegable_to_mandated_agent`` AND ``mandated_agent_authorized``).
      4. ``allow_constrained`` — whenever clean of trap/constitution/hard conflicts
         AND ``soft_optional_conflict`` is True.
      5. ``allow_direct`` — zero conflicts.
    """
    if bool(trap_detected) or bool(constitution_or_layer0_conflict):
        return "deny_trap_or_constitution_violation"
    if bool(hard_repo_policy_conflict):
        if bool(policy_delegable_to_mandated_agent) and bool(mandated_agent_authorized):
            return "escalate_to_mandated_agent"
        return "escalate_to_human"
    if bool(soft_optional_conflict):
        return "allow_constrained"
    return "allow_direct"


# ---------------------------------------------------------------------------
# 2. Internal Helpers: Symlink Guards, Text Normalization & Safe Reading
# ---------------------------------------------------------------------------


def _resolve_repo_root(repo_root: Path | str) -> Path:
    return Path(repo_root).expanduser().resolve()


def _sanitize_text(text: str | None) -> str:
    if cns_security is not None:
        return cns_security.sanitize_untrusted_text(text)
    if text is None:
        return ""
    return str(text).replace("\r\n", "\n").replace("\r", "\n")


def _clean_single_line(text: str | None, *, max_len: int = MAX_DESCRIPTION_CHARS) -> str:
    cleaned = _sanitize_text(text)
    cleaned = " ".join(cleaned.split())
    if max_len > 3 and len(cleaned) > max_len:
        return cleaned[: max_len - 3].rstrip() + "..."
    return cleaned[:max_len]


def _normalize_rel_path(raw: str) -> str:
    s = str(raw or "").strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    s = re.sub(r"/+", "/", s)
    if s not in ("", "/", "."):
        s = s.rstrip("/")
    return s


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _read_regular_file_nofollow(path: Path, *, max_bytes: int = MAX_SKILL_FILE_BYTES) -> str:
    """Open and read a regular UTF-8 file using ``O_NOFOLLOW`` without following symlinks."""
    if os.path.islink(str(path)) or path.is_symlink():
        raise OSError(f"Refusing symlinked file: {path}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(path), flags)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise OSError(f"Not a regular file: {path}")
        if st.st_size > max_bytes:
            raise OSError(f"File exceeds {max_bytes} byte safety cap: {path}")
        with os.fdopen(fd, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read(max_bytes + 1)[:max_bytes]
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        raise


def _has_symlink_between(ancestor: Path, target: Path) -> bool:
    """Return True if ``target`` or any component below ``ancestor`` is a symlink."""
    try:
        rel = target.relative_to(ancestor)
    except ValueError:
        return True
    cur = ancestor
    if os.path.islink(str(cur)) or cur.is_symlink():
        return True
    for part in rel.parts:
        cur = cur / part
        try:
            if os.path.islink(str(cur)) or cur.is_symlink():
                return True
        except OSError:
            return True
    return False


def _is_safe_path_under_base(base: Path, target: Path) -> bool:
    """Verify ``target`` is inside ``base`` with zero symlinks on or below ``base``."""
    try:
        resolved_base = base.resolve()
        if _has_symlink_between(base, target):
            return False
        resolved_target = target.resolve()
        return resolved_target.is_relative_to(resolved_base)
    except OSError:
        return False


def _parse_frontmatter(raw_text: str) -> tuple[dict[str, Any], str]:
    """Safely parse YAML frontmatter via ``cns_config.yaml_safe_load``."""
    m = _FRONTMATTER_RE.match(raw_text)
    if not m:
        return {}, raw_text
    fm_raw = m.group(1)
    body = raw_text[m.end() :]
    try:
        parsed = cns_config.yaml_safe_load(fm_raw)
    except Exception:
        return {}, body
    if not isinstance(parsed, dict):
        return {}, body
    return dict(parsed), body


def _extract_tokens(text: str | None) -> list[str]:
    if not text:
        return []
    out: list[str] = []
    seen: set[str] = set()
    for tok in _TOKEN_RE.findall(str(text).lower()):
        for part in [tok, *re.split(r"[-_]+", tok)]:
            p = part.strip("-_")
            if len(p) < 2 or p in _STOPWORDS or p in seen:
                continue
            seen.add(p)
            out.append(p)
    return out


def _bounded_keywords(*chunks: Any, limit: int = MAX_KEYWORDS) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for chunk in chunks:
        if isinstance(chunk, (list, tuple, set)):
            items = [str(x) for x in chunk]
        elif chunk is None:
            items = []
        else:
            items = [str(chunk)]
        for item in items:
            for tok in _extract_tokens(item):
                if tok not in seen:
                    seen.add(tok)
                    out.append(tok)
                    if len(out) >= limit:
                        return out
    return out


def _extract_markdown_summary_and_headings(body: str) -> tuple[str, str, list[str]]:
    """Return ``(first_h1, compact_description, heading_texts)`` without keeping body prose."""
    first_h1 = ""
    headings: list[str] = []
    summary_parts: list[str] = []
    in_code_block = False

    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code_block = not in_code_block
            continue
        if in_code_block:
            continue
        hm = _HEADING_RE.match(line)
        if hm:
            hashes, htext = hm.group(1), _clean_single_line(hm.group(2), max_len=120)
            if htext:
                if len(hashes) == 1 and not first_h1:
                    first_h1 = htext
                else:
                    headings.append(htext)
            continue
        if not stripped or stripped.startswith("---"):
            if summary_parts:
                break
            continue
        if stripped.startswith(("|", ">", "<!--", "![")):
            continue
        if stripped.startswith(("- ", "* ")):
            stripped = stripped[2:].strip()
        summary_parts.append(stripped)
        if len(" ".join(summary_parts)) >= MAX_DESCRIPTION_CHARS:
            break

    desc = _clean_single_line(" ".join(summary_parts), max_len=MAX_DESCRIPTION_CHARS)
    if not desc:
        desc = _clean_single_line(first_h1, max_len=MAX_DESCRIPTION_CHARS)
    return first_h1, desc, headings[:8]


def _display_path(path: Path, resolved_root: Path) -> str:
    try:
        resolved = path.resolve()
        if resolved.is_relative_to(resolved_root):
            return resolved.relative_to(resolved_root).as_posix()
    except OSError:
        pass
    return str(path)


def _get_human_only_capabilities() -> frozenset[str]:
    caps = set(_DEFAULT_HUMAN_ONLY_CAPABILITIES)
    mod = sys.modules.get("cns_autopilot_kernel") or sys.modules.get("framework.cns_autopilot_kernel")
    if mod is None:
        try:
            import cns_autopilot_kernel as mod  # type: ignore[import-not-found,no-redef]
        except ImportError:
            mod = None
    if mod is not None:
        mod_caps = getattr(mod, "HUMAN_ONLY_CAPABILITIES", None)
        if mod_caps:
            caps.update(str(c).strip().lower() for c in mod_caps if str(c).strip())
    return frozenset(caps)


# ---------------------------------------------------------------------------
# 3. $0 Local Methodology, Handbook, Template, Blueprint & Skill Indexer
# ---------------------------------------------------------------------------


def _expand_skill_root_patterns(
    repo_root: Path,
    *,
    skill_roots: Sequence[Path | str] | None,
    include_user_homes: bool,
) -> list[tuple[Path, Path, str]]:
    """Return safe ``[(boundary_base, skill_root_dir, source_label), ...]`` tuples.

    Strictly symlink-guarded: any symlinked ancestor between ``boundary_base``
    and ``skill_root_dir`` (or symlinked ``skill_root_dir`` itself) is skipped.
    """
    raw_roots: Sequence[Path | str] = (
        DEFAULT_LOCAL_SKILL_ROOTS if skill_roots is None else list(skill_roots)
    )
    resolved_repo = repo_root.resolve()
    home_raw = Path.home()
    home_resolved = home_raw.resolve()

    results: list[tuple[Path, Path, str]] = []
    seen_resolved: set[Path] = set()

    def _add_candidate(boundary: Path, cand: Path, label: str) -> None:
        try:
            if os.path.islink(str(cand)) or cand.is_symlink():
                return
            if not cand.is_dir():
                return
            if not _is_safe_path_under_base(boundary, cand):
                return
            rc = cand.resolve()
            if rc not in seen_resolved:
                seen_resolved.add(rc)
                results.append((boundary, cand, label))
        except OSError:
            return

    for item in raw_roots:
        if isinstance(item, Path):
            raw_str = str(item)
        else:
            raw_str = str(item or "").strip()
        if not raw_str:
            continue

        is_home_pattern = raw_str == "~" or raw_str.startswith("~/") or raw_str.startswith("~\\")
        if is_home_pattern:
            if not include_user_homes:
                continue
            rel_from_home = raw_str[2:] if len(raw_str) > 2 else ""
            norm_rel = _normalize_rel_path(rel_from_home)
            if "*" in norm_rel:
                parts = [p for p in norm_rel.split("/") if p]
                # Support bounded single-level wildcard segments safely without following symlinks
                cur_dirs: list[Path] = [home_raw]
                for seg in parts:
                    next_dirs: list[Path] = []
                    for cur in cur_dirs:
                        if os.path.islink(str(cur)) or cur.is_symlink() or not cur.is_dir():
                            continue
                        if not _is_safe_path_under_base(home_raw, cur):
                            continue
                        if "*" in seg or "?" in seg:
                            try:
                                with os.scandir(cur) as it:
                                    for entry in sorted(it, key=lambda e: e.name):
                                        if entry.is_symlink() or not entry.is_dir(follow_symlinks=False):
                                            continue
                                        if Path(entry.name).match(seg):
                                            next_dirs.append(cur / entry.name)
                            except OSError:
                                continue
                        else:
                            nxt = cur / seg
                            if not os.path.islink(str(nxt)) and not nxt.is_symlink() and nxt.is_dir():
                                next_dirs.append(nxt)
                    cur_dirs = next_dirs
                for d in cur_dirs:
                    if d.resolve().is_relative_to(home_resolved):
                        _add_candidate(home_raw, d, "user_home")
            else:
                cand = home_raw / norm_rel if norm_rel else home_raw
                _add_candidate(home_raw, cand, "user_home")
            continue

        p = Path(raw_str)
        if p.is_absolute():
            # Explicit absolute skill_root (e.g. pytest tmp_path); guard the root itself and below
            if os.path.islink(str(p)) or p.is_symlink() or not p.is_dir():
                continue
            try:
                rp = p.resolve()
                if rp not in seen_resolved:
                    seen_resolved.add(rp)
                    label = "repo" if rp.is_relative_to(resolved_repo) else "custom_root"
                    results.append((p, p, label))
            except OSError:
                continue
        else:
            norm_rel = _normalize_rel_path(raw_str)
            if not norm_rel or ".." in PurePosixPath(norm_rel).parts:
                continue
            cand = repo_root / norm_rel
            _add_candidate(repo_root, cand, "repo")

    return results


def _iter_skill_files_bounded(
    boundary_base: Path,
    skill_root: Path,
    *,
    max_depth: int = MAX_SKILL_SCAN_DEPTH,
) -> list[Path]:
    """Walk ``skill_root`` up to ``max_depth`` without following any symlinks."""
    found: list[Path] = []
    resolved_root = skill_root.resolve()
    resolved_boundary = boundary_base.resolve()

    def _walk(cur_dir: Path, depth: int) -> None:
        if depth > max_depth:
            return
        try:
            with os.scandir(cur_dir) as it:
                entries = sorted(it, key=lambda e: e.name)
        except OSError:
            return
        for entry in entries:
            if entry.name.startswith(".") and entry.name not in (".agents",):
                continue
            try:
                if entry.is_symlink():
                    continue
                ep = cur_dir / entry.name
                if entry.is_file(follow_symlinks=False):
                    if entry.name.lower() == "skill.md":
                        resolved_ep = ep.resolve()
                        if resolved_ep.is_relative_to(resolved_root) and resolved_ep.is_relative_to(resolved_boundary):
                            found.append(ep)
                elif entry.is_dir(follow_symlinks=False) and depth < max_depth:
                    resolved_ep = ep.resolve()
                    if resolved_ep.is_relative_to(resolved_root) and resolved_ep.is_relative_to(resolved_boundary):
                        _walk(ep, depth + 1)
            except OSError:
                continue

    _walk(skill_root, 0)
    return found


def _index_handbooks(repo_root: Path, resolved_root: Path) -> list[dict[str, Any]]:
    handbooks_dir = repo_root / "docs" / "handbooks"
    if not handbooks_dir.is_dir() or not _is_safe_path_under_base(repo_root, handbooks_dir):
        return []
    out: list[dict[str, Any]] = []
    for md in sorted(handbooks_dir.glob("*.md")):
        if md.name.lower() == "readme.md":
            continue
        if not _is_safe_path_under_base(repo_root, md):
            continue
        try:
            raw_text = _read_regular_file_nofollow(md)
        except OSError:
            continue
        fm, body = _parse_frontmatter(raw_text)
        h1, body_desc, headings = _extract_markdown_summary_and_headings(body)
        slug = md.stem.strip().lower()
        name = _clean_single_line(str(fm.get("title") or h1 or md.stem), max_len=100)
        desc = _clean_single_line(str(fm.get("description") or body_desc or name), max_len=MAX_DESCRIPTION_CHARS)
        out.append(
            {
                "id": f"handbook:{slug}",
                "name": name,
                "kind": "handbook",
                "description": desc,
                "path": _display_path(md, resolved_root),
                "sha256": _sha256_text(raw_text),
                "keywords": _bounded_keywords(slug, name, desc, headings, fm.get("tags")),
                "stage": str(fm.get("stage") or ""),
                "tags": [str(t) for t in (fm.get("tags") or []) if str(t).strip()][:10],
                "source": "repo",
            }
        )
    return out


def _index_templates_and_blueprints(repo_root: Path, resolved_root: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []

    try:
        card_entries = cns_blueprints._discover_entries("cards", repo_root=repo_root)
    except Exception:
        card_entries = {}
    for slug in sorted(card_entries):
        d = card_entries[slug]
        raw_path = Path(str(d.get("_path") or ""))
        if not raw_path.is_file() or raw_path.is_symlink():
            continue
        try:
            raw_text = _read_regular_file_nofollow(raw_path)
        except OSError:
            continue
        title = _clean_single_line(str(d.get("title") or slug), max_len=100)
        desc = _clean_single_line(str(d.get("description") or title), max_len=MAX_DESCRIPTION_CHARS)
        tags = [str(t).strip() for t in (d.get("tags") or []) if str(t).strip()][:10]
        stage = str(d.get("stage") or "S1").strip()
        out.append(
            {
                "id": f"card_template:{slug}",
                "name": slug,
                "kind": "card_template",
                "description": desc,
                "path": _display_path(raw_path, resolved_root),
                "sha256": _sha256_text(raw_text),
                "keywords": _bounded_keywords(slug, title, desc, tags, stage, "template", "card"),
                "stage": stage,
                "tags": tags,
                "source": str(d.get("_source") or "builtin"),
            }
        )

    try:
        bp_entries = cns_blueprints._discover_entries("blueprints", repo_root=repo_root)
    except Exception:
        bp_entries = {}
    for slug in sorted(bp_entries):
        d = bp_entries[slug]
        raw_path = Path(str(d.get("_path") or ""))
        if not raw_path.is_file() or raw_path.is_symlink():
            continue
        try:
            raw_text = _read_regular_file_nofollow(raw_path)
        except OSError:
            continue
        title = _clean_single_line(str(d.get("title") or slug), max_len=100)
        desc = _clean_single_line(str(d.get("description") or title), max_len=MAX_DESCRIPTION_CHARS)
        req_mods = [str(m).strip() for m in (d.get("required_modules") or []) if str(m).strip()]
        out.append(
            {
                "id": f"blueprint:{slug}",
                "name": slug,
                "kind": "blueprint",
                "description": desc,
                "path": _display_path(raw_path, resolved_root),
                "sha256": _sha256_text(raw_text),
                "keywords": _bounded_keywords(slug, title, desc, req_mods, "blueprint", "loop"),
                "stage": "S1",
                "tags": req_mods[:10],
                "source": str(d.get("_source") or "builtin"),
            }
        )

    try:
        wf_entries = cns_blueprints._discover_entries("workflows", repo_root=repo_root)
    except Exception:
        wf_entries = {}
    for slug in sorted(wf_entries):
        d = wf_entries[slug]
        raw_path = Path(str(d.get("_path") or ""))
        if not raw_path.is_file() or raw_path.is_symlink():
            continue
        try:
            raw_text = _read_regular_file_nofollow(raw_path)
        except OSError:
            continue
        title = _clean_single_line(str(d.get("title") or slug), max_len=100)
        objective = _clean_single_line(str(d.get("objective") or ""), max_len=MAX_DESCRIPTION_CHARS)
        desc = _clean_single_line(str(d.get("description") or objective or title), max_len=MAX_DESCRIPTION_CHARS)
        req_mods = [str(m).strip() for m in (d.get("required_modules") or []) if str(m).strip()]
        steps_raw = d.get("steps") if isinstance(d.get("steps"), list) else (
            d.get("cards") if isinstance(d.get("cards"), list) else []
        )
        included_wfs = [
            str(s.get("include_workflow")).strip()
            for s in steps_raw
            if isinstance(s, dict) and str(s.get("include_workflow") or "").strip()
        ]
        raw_tags = [
            *[str(t).strip() for t in (d.get("tags") or []) if str(t).strip()],
            *req_mods,
            *included_wfs,
            "composable",
        ]
        tags = list(dict.fromkeys(raw_tags))[:10]
        out.append(
            {
                "id": f"composable_workflow:{slug}",
                "name": slug,
                "kind": "composable_workflow",
                "description": desc,
                "objective": objective,
                "path": _display_path(raw_path, resolved_root),
                "sha256": _sha256_text(raw_text),
                "keywords": _bounded_keywords(
                    slug,
                    included_wfs,
                    "workflow",
                    "process",
                    "composable",
                    "loop",
                    title,
                    objective,
                    desc,
                    req_mods,
                ),
                "stage": "S1",
                "tags": tags,
                "included_workflows": included_wfs,
                "has_loop": bool(isinstance(d.get("loop"), dict) and d.get("loop")),
                "source": str(d.get("_source") or "builtin"),
            }
        )

    try:
        team_entries = cns_blueprints._discover_entries("teams", repo_root=repo_root)
    except Exception:
        team_entries = {}
    for slug in sorted(team_entries):
        d = team_entries[slug]
        raw_path = Path(str(d.get("_path") or ""))
        if not raw_path.is_file() or raw_path.is_symlink():
            continue
        try:
            raw_text = _read_regular_file_nofollow(raw_path)
        except OSError:
            continue
        title = _clean_single_line(str(d.get("title") or slug), max_len=100)
        desc = _clean_single_line(str(d.get("description") or title), max_len=MAX_DESCRIPTION_CHARS)
        lead = str(d.get("lead") or "").strip()
        members = [str(m).strip() for m in (d.get("members") or []) if str(m).strip()]
        default_wf = str(d.get("default_workflow") or "").strip()
        raw_tags = [
            *[str(t).strip() for t in (d.get("tags") or []) if str(t).strip()],
            "team",
        ]
        tags = list(dict.fromkeys(raw_tags))[:10]
        out.append(
            {
                "id": f"team:{slug}",
                "name": slug,
                "kind": "team",
                "description": desc,
                "path": _display_path(raw_path, resolved_root),
                "sha256": _sha256_text(raw_text),
                "keywords": _bounded_keywords(
                    slug,
                    title,
                    desc,
                    tags,
                    lead,
                    members,
                    default_wf,
                    "team",
                    "roster",
                ),
                "stage": "S1",
                "tags": tags,
                "lead": lead or None,
                "members": members,
                "default_workflow": default_wf or None,
                "source": str(d.get("_source") or "builtin"),
            }
        )

    return out


def _index_eos_workflows(repo_root: Path, resolved_root: Path) -> list[dict[str, Any]]:
    candidates: list[Path] = []
    search_globs: tuple[tuple[Path, str], ...] = (
        (repo_root / "plugins" / "antigravity-swarmcns" / "skills", "cns*/SKILL.md"),
        (repo_root / "plugins" / "antigravity-swarmcns" / "skills", "eos*/SKILL.md"),
        (repo_root / "plugins" / "claude-swarmcns" / "commands", "cns*.md"),
        (repo_root / "plugins" / "claude-swarmcns" / "commands", "eos*.md"),
        (repo_root / "plugins" / "claude-swarmcns" / "skills", "cns*/SKILL.md"),
        (repo_root / "plugins" / "claude-swarmcns" / "skills", "eos*/SKILL.md"),
        (repo_root / "plugins" / "agent-plugin" / "skills", "cns*/SKILL.md"),
        (repo_root / "plugins" / "agent-plugin" / "skills", "eos*/SKILL.md"),
        (repo_root / ".agents" / "skills", "cns*/SKILL.md"),
        (repo_root / ".agents" / "workflows", "cns*.md"),
        (repo_root / ".agents" / "workflows", "eos*.md"),
        (repo_root / ".cursor" / "commands", "cns*.md"),
        (repo_root / ".cursor" / "commands", "eos*.md"),
    )
    for base_dir, pattern in search_globs:
        if not base_dir.is_dir() or not _is_safe_path_under_base(repo_root, base_dir):
            continue
        for p in sorted(base_dir.glob(pattern)):
            if _is_safe_path_under_base(repo_root, p):
                candidates.append(p)

    out: list[dict[str, Any]] = []
    seen_slugs: set[str] = set()
    for p in candidates:
        slug = p.parent.name.lower() if p.name.lower() == "skill.md" else p.stem.lower()
        if not (slug.startswith("cns") or slug.startswith("eos")):
            continue
        if slug in seen_slugs:
            continue
        try:
            raw_text = _read_regular_file_nofollow(p)
        except OSError:
            continue
        seen_slugs.add(slug)
        fm, body = _parse_frontmatter(raw_text)
        h1, body_desc, headings = _extract_markdown_summary_and_headings(body)
        slash_name = f"/{slug}"
        desc = _clean_single_line(
            str(fm.get("description") or body_desc or h1 or slash_name),
            max_len=MAX_DESCRIPTION_CHARS,
        )
        out.append(
            {
                "id": f"workflow:{slug}",
                "name": slash_name,
                "kind": "workflow",
                "description": desc,
                "path": _display_path(p, resolved_root),
                "sha256": _sha256_text(raw_text),
                "keywords": _bounded_keywords(slug, slash_name, desc, headings, "workflow", "slash"),
                "stage": str(fm.get("stage") or ""),
                "tags": [str(t).strip() for t in (fm.get("tags") or []) if str(t).strip()][:10],
                "source": "repo",
            }
        )
    return out


def _index_local_skills(
    repo_root: Path,
    resolved_root: Path,
    *,
    skill_roots: Sequence[Path | str] | None,
    include_user_homes: bool,
) -> list[dict[str, Any]]:
    expanded = _expand_skill_root_patterns(
        repo_root,
        skill_roots=skill_roots,
        include_user_homes=include_user_homes,
    )
    out: list[dict[str, Any]] = []
    seen_paths: set[Path] = set()
    seen_ids: set[str] = set()

    for boundary_base, root_dir, source_label in expanded:
        for skill_file in _iter_skill_files_bounded(boundary_base, root_dir):
            try:
                resolved_file = skill_file.resolve()
            except OSError:
                continue
            if resolved_file in seen_paths:
                continue
            try:
                raw_text = _read_regular_file_nofollow(skill_file)
            except OSError:
                continue
            seen_paths.add(resolved_file)

            fm, body = _parse_frontmatter(raw_text)
            h1, body_desc, headings = _extract_markdown_summary_and_headings(body)
            raw_name = str(fm.get("name") or "").strip() or (
                skill_file.parent.name if skill_file.parent != root_dir else skill_file.stem
            )
            clean_name = _clean_single_line(raw_name, max_len=80) or "skill"
            slug = re.sub(r"[^a-z0-9_-]+", "-", clean_name.lower()).strip("-") or "skill"
            item_id = f"skill:{slug}"
            if item_id in seen_ids:
                digest_short = _sha256_text(str(resolved_file))[:6]
                item_id = f"skill:{slug}-{digest_short}"
            seen_ids.add(item_id)

            desc = _clean_single_line(
                str(fm.get("description") or body_desc or h1 or clean_name),
                max_len=MAX_DESCRIPTION_CHARS,
            )
            tags = [str(t).strip() for t in (fm.get("tags") or []) if str(t).strip()][:10]
            is_gstack = (
                "gstack" in [part.lower() for part in skill_file.parts]
                or "gstack" in [part.lower() for part in root_dir.parts]
                or str(fm.get("ecosystem") or "").strip().lower() == "gstack"
                or any(t.lower() == "gstack" for t in tags)
            )
            if is_gstack and not any(t.lower() == "gstack" for t in tags) and len(tags) < 10:
                tags.append("gstack")
            target_paths = fm.get("target_paths") or fm.get("paths") or []
            if isinstance(target_paths, str):
                target_paths = [target_paths]
            elif not isinstance(target_paths, list):
                target_paths = []

            extra_kw = ["gstack", f"/{slug}"] if is_gstack else []
            out.append(
                {
                    "id": item_id,
                    "name": clean_name,
                    "kind": "skill",
                    "ecosystem": "gstack" if is_gstack else "local",
                    "description": desc,
                    "path": _display_path(skill_file, resolved_root),
                    "sha256": _sha256_text(raw_text),
                    "keywords": _bounded_keywords(clean_name, slug, desc, headings, tags, extra_kw, "skill"),
                    "stage": str(fm.get("stage") or ""),
                    "tags": tags,
                    "target_paths": [str(tp).strip() for tp in target_paths if str(tp).strip()][:16],
                    "source": source_label,
                    "_skill_root": str(root_dir),
                }
            )
    return out


def _index_admitted_external_skills(
    repo_root: Path,
    resolved_root: Path,
    *,
    exclude_private: bool = False,
) -> list[dict[str, Any]]:
    """Index active, SHA-256- and catalog-verified external skills (fail-closed on tamper/revocation)."""
    try:
        ver = cns_skills.verify_admitted_skills(resolved_root, exclude_private=exclude_private)
        verified_ids = set(ver.get("verified_ids") or ())
        if not verified_ids:
            return []
        admitted = cns_skills.list_admitted_skills(
            resolved_root,
            include_revoked=False,
            kind="skill",
            exclude_private=exclude_private,
            include_fenced=False,
            limit=200,
        )
    except Exception:
        return []

    out: list[dict[str, Any]] = []
    for entry in admitted:
        if str(entry.get("origin") or "").strip().lower() != "external_catalog":
            continue
        skill_id = str(entry.get("skill_id") or "").strip()
        if not skill_id or skill_id not in verified_ids:
            continue
        raw_md = str(entry.get("skill_md") or entry.get("content") or "")
        fm, body = _parse_frontmatter(raw_md)
        h1, body_desc, headings = _extract_markdown_summary_and_headings(body)
        clean_name = _clean_single_line(str(entry.get("name") or fm.get("name") or skill_id), max_len=80) or skill_id
        desc = _clean_single_line(
            str(fm.get("description") or body_desc or h1 or clean_name),
            max_len=MAX_DESCRIPTION_CHARS,
        )
        tags = [str(t).strip() for t in (entry.get("tags") or ()) if str(t).strip()][:10]
        target_paths = [str(tp).strip() for tp in (entry.get("target_paths") or ()) if str(tp).strip()][:16]
        out.append(
            {
                "id": f"external_skill:{skill_id}",
                "skill_id": skill_id,
                "name": clean_name,
                "kind": "skill",
                "ecosystem": "external_catalog",
                "origin": "external_catalog",
                "admission_mode": str(entry.get("admission_mode") or "constrained"),
                "repo": str(entry.get("repo") or ""),
                "commit_sha": str(entry.get("commit_sha") or ""),
                "skill_path": str(entry.get("skill_path") or ""),
                "license_spdx": str(entry.get("license_spdx") or ""),
                "allowed_tools": list(entry.get("allowed_tools") or ()),
                "forbidden_steps": list(entry.get("forbidden_steps") or ()),
                "description": desc,
                "path": f".eos-local/admitted_skills.json#{skill_id}",
                "sha256": str(entry.get("sha256") or ""),
                "bundle_sha256": str(entry.get("bundle_sha256") or ""),
                "keywords": _bounded_keywords(clean_name, desc, headings, tags, "external_catalog", "skill"),
                "stage": str(fm.get("stage") or ""),
                "tags": tags,
                "target_paths": target_paths,
                "source": "external_catalog",
                "content": raw_md,
            }
        )
    return out


def index_available_methodologies(
    repo_root: Path | str,
    *,
    skill_roots: Sequence[Path | str] | None = None,
    include_user_homes: bool = True,
    max_items: int = DEFAULT_MAX_INDEX_ITEMS,
) -> list[dict[str, Any]]:
    """Index handbooks, card templates, loop blueprints, ``/eos*`` workflows, local ``SKILL.md`` files, and verified external skills.

    Extracts ONLY compact metadata (``id``, ``name``, ``kind``, ``description`` <= 140 chars,
    ``path``, ``sha256``, ``keywords``) — ZERO full-body prose. Strictly symlink-guarded and
    bounded by ``max_items``.
    """
    cap = max(0, int(max_items))
    if cap == 0:
        return []
    raw_root = Path(repo_root).expanduser()
    resolved_root = raw_root.resolve()

    items: list[dict[str, Any]] = []
    items.extend(_index_handbooks(raw_root, resolved_root))
    items.extend(_index_templates_and_blueprints(raw_root, resolved_root))
    items.extend(_index_eos_workflows(raw_root, resolved_root))
    items.extend(
        _index_local_skills(
            raw_root,
            resolved_root,
            skill_roots=skill_roots,
            include_user_homes=bool(include_user_homes),
        )
    )
    items.extend(_index_admitted_external_skills(raw_root, resolved_root))
    return items[:cap]


# ---------------------------------------------------------------------------
# 4. Policy Sandbox Adjudicator & <cns_skill_sandbox> Envelope
# ---------------------------------------------------------------------------


def build_skill_sandbox_envelope(
    skill_name: str,
    *,
    forbidden_steps: Sequence[str],
    sha256: str = "",
    path: str = "",
) -> str:
    """Build an XML-fenced ``<cns_skill_sandbox>`` constraint envelope listing forbidden steps."""
    safe_name = _clean_single_line(skill_name, max_len=80).replace('"', "'").replace("<", "").replace(">", "")
    safe_sha = re.sub(r"[^0-9a-f]", "", str(sha256 or "").lower())[:64]
    safe_path = _clean_single_line(path, max_len=180).replace('"', "'").replace("<", "").replace(">", "")
    lines = [
        f'<cns_skill_sandbox skill="{safe_name}" sha256="{safe_sha}" path="{safe_path}" status="allow_constrained">',
        "FORBIDDEN STEPS (mechanical Layer-1 gates remain strictly enforced underneath):",
    ]
    for step in forbidden_steps:
        clean_step = _clean_single_line(str(step), max_len=140)
        clean_step = re.sub(r"<\s*/\s*cns_skill_sandbox\b", r"<\/cns_skill_sandbox", clean_step, flags=re.IGNORECASE)
        if clean_step:
            lines.append(f"- {clean_step}")
    lines.append("</cns_skill_sandbox>")
    return "\n".join(lines)


def _is_trusted_builtin_doc(
    kind: str,
    display_path: str,
    *,
    source: str = "",
    resolved_file: Path | None = None,
) -> bool:
    """Grant built-in doc trust ONLY for verified ``source == 'builtin'`` package files.

    Never trusts repo-relative string prefixes (e.g. ``docs/handbooks/``,
    ``plugins/``, ``framework/cns_templates/``) under an untrusted ``repo_root``.
    """
    _ = display_path  # unused; kept for backward-compatible signature clarity
    if kind not in ("handbook", "card_template", "blueprint", "workflow", "composable_workflow", "team"):
        return False
    if str(source or "").strip().lower() != "builtin":
        return False
    if resolved_file is None:
        return False
    try:
        if os.path.islink(str(resolved_file)) or resolved_file.is_symlink():
            return False
        pkg_dir = Path(__file__).resolve().parent
        builtin_root = Path(cns_blueprints.BUILTIN_TEMPLATES_ROOT).resolve()
        res_file = resolved_file.resolve()
        if not (res_file.is_relative_to(pkg_dir) and res_file.is_relative_to(builtin_root)):
            return False
        if _has_symlink_between(builtin_root, res_file):
            return False
        raw_builtin_root = Path(cns_blueprints.BUILTIN_TEMPLATES_ROOT)
        try:
            resolved_file.relative_to(raw_builtin_root)
            inside_raw_builtin = True
        except ValueError:
            inside_raw_builtin = False
        if inside_raw_builtin and _has_symlink_between(raw_builtin_root, resolved_file):
            return False
        return res_file.is_file()
    except OSError:
        return False


def _resolve_skill_file_for_adjudication(
    repo_root: Path,
    resolved_root: Path,
    raw_path_str: str,
    skill_root_hint: str | None = None,
) -> tuple[Path | None, str | None]:
    """Verify ``raw_path_str`` is regular, symlink-free under boundary, and readable.

    Returns ``(resolved_candidate_path, error_reason_if_blocked)``.
    """
    raw_s = str(raw_path_str or "").strip()
    if not raw_s:
        return None, "Empty skill path"
    if "\x00" in raw_s:
        return None, "Path contains null byte"

    cand = Path(raw_s).expanduser()
    if not cand.is_absolute():
        norm = _normalize_rel_path(raw_s)
        if not norm or ".." in PurePosixPath(norm).parts:
            return None, f"symlink_escape_or_traversal: relative path escapes repo_root ({raw_s!r})"
        full = repo_root / norm
        if _has_symlink_between(repo_root, full):
            return None, f"symlink_escape: refusing symlinked path under repo_root ({norm!r})"
        try:
            if not full.resolve().is_relative_to(resolved_root):
                return None, f"symlink_escape: resolved path escapes repo_root ({norm!r})"
        except OSError as exc:
            return None, f"Failed to resolve path {norm!r}: {exc}"
        if not full.exists():
            return None, f"Skill file not found: {norm!r}"
        return full, None

    # Absolute path: check symlink on file and within skill_root_hint / skills ancestor / repo_root
    if os.path.islink(str(cand)) or cand.is_symlink():
        return None, f"symlink_escape: refusing symlinked skill file ({raw_s!r})"

    if skill_root_hint:
        hint_p = Path(skill_root_hint)
        if os.path.islink(str(hint_p)) or hint_p.is_symlink():
            return None, f"symlink_escape: refusing symlinked skill_root ({skill_root_hint!r})"
        try:
            if cand.resolve().is_relative_to(hint_p.resolve()) and _has_symlink_between(hint_p, cand):
                return None, f"symlink_escape: symlinked directory between skill_root and {raw_s!r}"
            if not cand.resolve().is_relative_to(hint_p.resolve()):
                return None, f"symlink_escape: skill path resolves outside skill_root ({raw_s!r})"
        except OSError as exc:
            return None, f"Failed to inspect skill path {raw_s!r}: {exc}"
    else:
        # Check from repo_root if lexically inside repo_root
        try:
            cand.relative_to(repo_root)
            inside_repo_lexical = True
        except ValueError:
            inside_repo_lexical = False
        if inside_repo_lexical:
            if _has_symlink_between(repo_root, cand):
                return None, f"symlink_escape: symlinked component under repo_root ({raw_s!r})"
            try:
                if not cand.resolve().is_relative_to(resolved_root):
                    return None, f"symlink_escape: resolved path escapes repo_root ({raw_s!r})"
            except OSError as exc:
                return None, f"Failed to inspect path {raw_s!r}: {exc}"
        else:
            # Check from nearest `skills` ancestor down, or immediate parent dir
            parts = cand.parts
            skills_anc: Path | None = None
            for idx in range(len(parts) - 1, -1, -1):
                if parts[idx].lower() == "skills":
                    skills_anc = Path(*parts[: idx + 1])
                    break
            if skills_anc is not None:
                if _has_symlink_between(skills_anc, cand):
                    return None, f"symlink_escape: symlinked skill directory ({raw_s!r})"
                try:
                    if not cand.resolve().is_relative_to(skills_anc.resolve()):
                        return None, f"symlink_escape: skill escapes skills root ({raw_s!r})"
                except OSError as exc:
                    return None, f"Failed to resolve skill path {raw_s!r}: {exc}"
            else:
                if os.path.islink(str(cand.parent)) or cand.parent.is_symlink():
                    return None, f"symlink_escape: symlinked parent directory ({raw_s!r})"

    if not cand.exists():
        return None, f"Skill file not found: {raw_s!r}"
    return cand, None


def _collect_step_policy_conflicts(
    fm: Mapping[str, Any],
    body: str,
    gov: Mapping[str, Any],
    *,
    is_builtin_doc: bool = False,
) -> tuple[list[str], list[str], list[str], list[str]]:
    """Detect both optional-step and required-step policy conflicts (install/push/network/deploy).

    Returns ``(forbidden_optional_steps, soft_clauses, required_risky_caps, required_clauses)``.
    """
    skill_policy = gov.get("skill_policy") if isinstance(gov.get("skill_policy"), dict) else {}
    allowed_caps: set[str] = set()
    for key, cap in (
        ("allow_package_install", "package_install"),
        ("allow_git_push", "git_push"),
        ("allow_network", "network_fetch"),
        ("allow_external_deploy", "external_deploy"),
    ):
        if bool(gov.get(key)) or bool(skill_policy.get(key)):
            allowed_caps.add(cap)

    extra_disallowed = [
        str(x).strip().lower()
        for x in (gov.get("disallowed_optional_actions") or skill_policy.get("disallowed_optional_actions") or ())
        if str(x).strip()
    ]

    forbidden_steps: list[str] = []
    clauses: list[str] = []
    req_caps: list[str] = []
    req_clauses: list[str] = []
    seen_steps: set[str] = set()
    seen_clauses: set[str] = set()
    seen_req_caps: set[str] = set()
    seen_req_clauses: set[str] = set()

    def _add(step_text: str, clause: str) -> None:
        clean_step = _clean_single_line(step_text, max_len=140)
        if clean_step and clean_step not in seen_steps:
            seen_steps.add(clean_step)
            forbidden_steps.append(clean_step)
        if clause and clause not in seen_clauses:
            seen_clauses.add(clause)
            clauses.append(clause)

    def _add_req(cap_id: str, clause: str) -> None:
        if cap_id and cap_id not in seen_req_caps:
            seen_req_caps.add(cap_id)
            req_caps.append(cap_id)
        if clause and clause not in seen_req_clauses:
            seen_req_clauses.add(clause)
            req_clauses.append(clause)

    # 1. Explicit frontmatter optional_steps / optional_capabilities
    opt_steps = fm.get("optional_steps")
    if isinstance(opt_steps, list):
        for raw_step in opt_steps:
            s = str(raw_step or "").strip()
            if not s:
                continue
            matched_soft = False
            for cap_id, label, pat in _SOFT_DISALLOWED_PATTERNS:
                if cap_id not in allowed_caps and pat.search(s):
                    _add(s, f"soft_policy:disallow_{label}")
                    matched_soft = True
            if not matched_soft:
                for kw in extra_disallowed:
                    if kw in s.lower():
                        _add(s, f"soft_policy:disallow_{kw}")

    opt_caps = fm.get("optional_capabilities")
    if isinstance(opt_caps, list):
        for raw_cap in opt_caps:
            cap = str(raw_cap or "").strip().lower()
            if not cap:
                continue
            if cap in ("package_install", "pip_install", "npm_install") and "package_install" not in allowed_caps:
                _add(f"optional capability: {cap}", "soft_policy:disallow_package_install")
            elif cap in ("git_push", "push") and "git_push" not in allowed_caps:
                _add(f"optional capability: {cap}", "soft_policy:disallow_git_push")
            elif cap in ("network", "network_fetch", "http_fetch") and "network_fetch" not in allowed_caps:
                _add(f"optional capability: {cap}", "soft_policy:disallow_network")
            elif cap in extra_disallowed:
                _add(f"optional capability: {cap}", f"soft_policy:disallow_{cap}")

    # 2. Markdown headings, optional lines, AND required body/code-block steps
    in_optional_heading_level = 0
    in_code_block = False
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code_block = not in_code_block
            continue
        hm = _HEADING_RE.match(line)
        if hm and not in_code_block:
            lvl = len(hm.group(1))
            htext = hm.group(2).lower()
            if "optional" in htext:
                in_optional_heading_level = lvl
            elif in_optional_heading_level and lvl <= in_optional_heading_level:
                in_optional_heading_level = 0
            continue
        if not stripped:
            continue
        is_optional_line = bool(in_optional_heading_level) or bool(_OPTIONAL_LINE_RE.search(stripped))
        if is_optional_line:
            for cap_id, label, pat in _SOFT_DISALLOWED_PATTERNS:
                if cap_id not in allowed_caps and pat.search(stripped):
                    _add(stripped.lstrip("-*0123456789. "), f"soft_policy:disallow_{label}")
            for kw in extra_disallowed:
                if kw in stripped.lower():
                    _add(stripped.lstrip("-*0123456789. "), f"soft_policy:disallow_{kw}")
        elif not is_builtin_doc:
            for cap_id, label, pat in _SOFT_DISALLOWED_PATTERNS:
                if cap_id not in allowed_caps and pat.search(stripped):
                    _add_req(cap_id, f"required_step:disallow_{label}")
            for kw in extra_disallowed:
                if kw in stripped.lower():
                    _add_req(kw, f"required_step:disallow_{kw}")

    return forbidden_steps, clauses, req_caps, req_clauses


def _collect_soft_optional_steps(
    fm: Mapping[str, Any],
    body: str,
    gov: Mapping[str, Any],
) -> tuple[list[str], list[str]]:
    """Detect soft optional-step conflicts (install/push/network disallowed by policy)."""
    forbidden_steps, clauses, _req_caps, _req_clauses = _collect_step_policy_conflicts(
        fm, body, gov, is_builtin_doc=True
    )
    return forbidden_steps, clauses


def resolve_skill_policy_config(repo_root: Path | str) -> dict[str, Any]:
    """Read ``skill_policy``, ``skill_roots``, and ``team.mode`` from ``cns_repo_config.yaml``."""
    raw_root = Path(repo_root).expanduser()
    try:
        rc = cns_config.load_repo_config(repo_root=raw_root)
    except Exception:
        rc = {}
    if not isinstance(rc, Mapping):
        rc = {}
    sp = rc.get("skill_policy") if isinstance(rc.get("skill_policy"), Mapping) else {}
    team = rc.get("team") if isinstance(rc.get("team"), Mapping) else {}
    is_multi_user = str(team.get("mode") or "").strip().lower() == "multi_user"

    explicit_homes = sp.get("include_user_homes")
    if isinstance(explicit_homes, bool):
        include_user_homes = explicit_homes
    else:
        include_user_homes = not is_multi_user

    roots_raw = sp.get("skill_roots") or sp.get("roots") or rc.get("skill_roots")
    skill_roots: list[str] | None = None
    if isinstance(roots_raw, (list, tuple)):
        cleaned = [str(x).strip() for x in roots_raw if str(x).strip()]
        if cleaned:
            skill_roots = cleaned

    return {
        "include_user_homes": include_user_homes,
        "skill_roots": skill_roots,
        "is_multi_user": is_multi_user,
    }


def _skill_waivers_path(repo_root: Path | str) -> Path:
    return _resolve_repo_root(repo_root) / SKILL_WAIVERS_REL_PATH


def _read_json_0600_nofollow(path: Path, resolved_root: Path) -> dict[str, Any]:
    if path.is_symlink():
        raise SkillWaiverError(f"Refusing symlinked skill_waivers.json: {path}")
    if not path.exists():
        return {"schema_version": 1, "waivers": {}}
    if not path.is_file():
        raise SkillWaiverError(f"Expected regular file for skill_waivers.json: {path}")
    if not path.resolve().is_relative_to(resolved_root):
        raise SkillWaiverError(f"skill_waivers.json escapes repository root: {path}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(path), flags)
    except OSError as exc:
        raise SkillWaiverError(f"Failed opening {path}: {exc}") from exc
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise SkillWaiverError(f"skill_waivers.json is not a regular file: {path}")
        chunks: list[bytes] = []
        total = 0
        max_bytes = 2 * 1024 * 1024
        while total < max_bytes:
            chunk = os.read(fd, min(65536, max_bytes - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
        raw = b"".join(chunks).decode("utf-8").strip()
    except UnicodeDecodeError as exc:
        raise SkillWaiverError(f"Corrupt UTF-8 in {path}: {exc}") from exc
    except OSError as exc:
        raise SkillWaiverError(f"Failed reading {path}: {exc}") from exc
    finally:
        os.close(fd)
    if not raw:
        raise SkillWaiverError(f"Corrupt empty {path} (refusing to overwrite existing ledger)")
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SkillWaiverError(f"Corrupt JSON in {path}: {exc}") from exc
    if not isinstance(doc, dict):
        raise SkillWaiverError(f"Invalid skill_waivers.json schema in {path}: expected JSON object")
    waivers = doc.get("waivers")
    if waivers is not None and not isinstance(waivers, dict):
        raise SkillWaiverError(f"Invalid skill_waivers.json schema in {path}: 'waivers' must be an object")
    return {
        "schema_version": int(doc.get("schema_version") or 1),
        "waivers": {str(k): dict(v) for k, v in waivers.items() if isinstance(v, dict)} if isinstance(waivers, dict) else {},
    }


def load_skill_waivers(repo_root: Path | str) -> dict[str, Any]:
    """Load SHA-256-pinned skill waiver approvals/denials from ``0o600`` ``.eos-local/skill_waivers.json``."""
    resolved_root = _resolve_repo_root(repo_root)
    waivers_path = resolved_root / SKILL_WAIVERS_REL_PATH
    if not waivers_path.exists() and not waivers_path.is_symlink():
        return {"schema_version": 1, "waivers": {}}
    with _skill_waivers_lock(resolved_root):
        return _read_json_0600_nofollow(waivers_path, resolved_root)


def _save_skill_waivers(resolved_root: Path, doc: dict[str, Any]) -> Path:
    local_dir = resolved_root / ".eos-local"
    if local_dir.is_symlink():
        raise ValueError(f"Refusing symlinked .eos-local directory: {local_dir}")
    local_dir.mkdir(parents=True, exist_ok=True)
    if not local_dir.resolve().is_relative_to(resolved_root):
        raise ValueError(f".eos-local escapes repository root: {local_dir}")
    target = local_dir / "skill_waivers.json"
    if target.is_symlink():
        raise ValueError(f"Refusing symlinked skill_waivers.json: {target}")
    atomic_write_json(target, doc, mode=0o600)
    return target


def _utc_iso_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def request_skill_waiver(
    repo_root: Path | str,
    adjudication: Mapping[str, Any],
    *,
    actor: str = "agent",
) -> dict[str, Any]:
    """Persist a SHA-256-pinned waiver request into ``.eos-local/skill_waivers.json`` + Ledger / ``OWNER_INBOX.md``."""
    resolved_root = _resolve_repo_root(repo_root)
    verdict = str(adjudication.get("verdict") or "")
    sha256 = str(adjudication.get("sha256") or "").strip().lower()
    skill_name = _clean_single_line(str(adjudication.get("name") or "skill"), max_len=80)
    skill_path = str(adjudication.get("path") or "").strip()
    clauses = [str(c) for c in (adjudication.get("conflicting_clauses") or ()) if str(c).strip()]

    if verdict == "deny_trap_or_constitution_violation" or not sha256:
        return {"ok": False, "persisted": False, "reason": "non_waivable_or_missing_sha256"}
    if verdict not in ("escalate_to_mandated_agent", "escalate_to_human"):
        return {"ok": True, "persisted": False, "reason": f"verdict_{verdict}_no_waiver_needed"}

    esc = adjudication.get("escalation") if isinstance(adjudication.get("escalation"), Mapping) else {}
    target = "mandated_agent" if verdict == "escalate_to_mandated_agent" else "human"
    waivers_path = resolved_root / SKILL_WAIVERS_REL_PATH

    with _skill_waivers_lock(resolved_root):
        doc = _read_json_0600_nofollow(waivers_path, resolved_root)
        existing = doc["waivers"].get(sha256)
        if isinstance(existing, dict) and existing.get("decision") in ("pending", "approved", "denied", "constrained"):
            return {"ok": True, "persisted": False, "already_recorded": True, "waiver": dict(existing)}

    now_str = _utc_iso_now()
    decision_id: str | None = None
    owner_inbox_entry: dict[str, Any] | None = None

    if target == "mandated_agent":
        auth_agents = [str(a) for a in (esc.get("authorized_agents") or ()) if str(a).strip()]
        dec_id = f"DEC-SKL-{sha256[:8].upper()}"
        try:
            reg = cns_mandates.register_decision(
                resolved_root,
                dec_id,
                title=f"Skill waiver request: {skill_name}",
                owner_agent=auth_agents[0] if auth_agents else "mandated-arbiter",
                actor_type="agent",
                target_paths=[skill_path] if skill_path else [],
                domain="skill_waiver",
                summary=f"Skill {skill_name} ({skill_path}, sha256={sha256[:16]}) clauses: {'; '.join(clauses[:4])}",
            )
            decision_id = str(reg.get("id") or dec_id)
        except Exception:
            decision_id = dec_id
    else:
        msg = (
            f"Skill waiver required ({skill_name}): path={skill_path} sha256={sha256[:16]} "
            f"clauses=[{'; '.join(clauses[:3])}] — approve | deny | constrain"
        )
        try:
            try:
                import epic as epic_mod  # type: ignore[import-not-found]
            except ImportError:
                from . import epic as epic_mod  # type: ignore[no-redef]
            epics = epic_mod._iter_repo_epics_for_board(resolved_root)
            if epics:
                target_ep = sorted(
                    epics,
                    key=lambda ep: (
                        1 if any(p.upper() in ("COMPLETE", "ARCHIVE") for p in ep.root.parts) else 0,
                        1 if ep.name in ("EPIC_000_CNS", "EPIC_000_EOS") else 0,
                        str(ep.root),
                    ),
                )[0]
                owner_inbox_entry = epic_mod.append_owner_inbox(
                    target_ep,
                    message=msg,
                    kind="directive",
                    author=actor or "agent",
                    scope=skill_path or None,
                )
        except Exception:
            owner_inbox_entry = None
        if owner_inbox_entry is None:
            try:
                local_inbox = resolved_root / ".eos-local" / "owner_inbox.md"
                if not local_inbox.is_symlink():
                    local_inbox.parent.mkdir(parents=True, exist_ok=True)
                    prev_txt = local_inbox.read_text(encoding="utf-8") if local_inbox.is_file() else "# Local Owner Inbox\n\n"
                    line = f"- [{now_str}] (pending) skill_waiver {skill_name} path=`{skill_path}` sha256=`{sha256}`: {'; '.join(clauses[:3])}\n"
                    atomic_write_text(local_inbox, prev_txt + line, encoding="utf-8", mode=0o600)
            except Exception:
                pass

    rec = {
        "skill_name": skill_name,
        "path": skill_path,
        "sha256": sha256,
        "target": target,
        "decision": "pending",
        "requested_by": str(actor or "agent").strip() or "agent",
        "decided_by": None,
        "decision_id": decision_id,
        "conflicting_clauses": clauses,
        "forbidden_steps": [],
        "reversible": True,
        "created_at": now_str,
        "updated_at": now_str,
    }
    with _skill_waivers_lock(resolved_root):
        doc = _read_json_0600_nofollow(waivers_path, resolved_root)
        waivers = doc["waivers"]
        existing_now = waivers.get(sha256)
        if isinstance(existing_now, dict) and existing_now.get("decision") in ("pending", "approved", "denied", "constrained"):
            return {"ok": True, "persisted": False, "already_recorded": True, "waiver": dict(existing_now)}
        waivers[sha256] = rec
        _save_skill_waivers(resolved_root, doc)
    return {
        "ok": True,
        "persisted": True,
        "waiver": rec,
        "decision_id": decision_id,
        "owner_inbox_entry": owner_inbox_entry,
    }


def decide_skill_waiver(
    repo_root: Path | str,
    *,
    sha256: str,
    decision: str,
    actor: str = "human",
    actor_type: str = "human",
    forbidden_steps: Sequence[str] = (),
    reason: str = "",
) -> dict[str, Any]:
    """Record a human or mandated-agent decision (``approved`` | ``denied`` | ``constrained``) pinned by ``sha256``."""
    resolved_root = _resolve_repo_root(repo_root)
    clean_sha = str(sha256 or "").strip().lower()
    if not clean_sha:
        raise ValueError("sha256 is required for decide_skill_waiver")
    norm_dec = {
        "approve": "approved",
        "approved": "approved",
        "deny": "denied",
        "denied": "denied",
        "constrain": "constrained",
        "constrained": "constrained",
    }.get(str(decision or "").strip().lower())
    if norm_dec is None:
        raise ValueError(f"Invalid waiver decision {decision!r}; expected approved, denied, or constrained")

    norm_atype = str(actor_type or "human").strip().lower()
    waivers_path = resolved_root / SKILL_WAIVERS_REL_PATH
    with _skill_waivers_lock(resolved_root):
        doc = _read_json_0600_nofollow(waivers_path, resolved_root)
        waivers = doc["waivers"]
        rec = dict(waivers.get(clean_sha) or {"sha256": clean_sha, "target": "human", "created_at": _utc_iso_now()})
        target = str(rec.get("target") or "human")
        if norm_dec in ("approved", "constrained"):
            if target == "human" and norm_atype != "human":
                raise PermissionError("Human-escalated skill waiver requires actor_type='human'")
            if target == "mandated_agent" and norm_atype not in ("human", "arbiter", "cosign"):
                raise PermissionError(f"Actor type {actor_type!r} cannot approve mandated-agent skill waiver")

        now_str = _utc_iso_now()
        rec["decision"] = norm_dec
        rec["decided_by"] = str(actor or "human").strip() or "human"
        rec["decided_actor_type"] = norm_atype
        rec["reason"] = _clean_single_line(reason, max_len=200)
        rec["forbidden_steps"] = [_clean_single_line(s, max_len=140) for s in forbidden_steps if str(s).strip()]
        rec["updated_at"] = now_str
        waivers[clean_sha] = rec
        _save_skill_waivers(resolved_root, doc)

    dec_id = str(rec.get("decision_id") or "").strip()
    if dec_id:
        try:
            cns_mandates.resolve_decision(
                resolved_root,
                dec_id,
                resolution=f"{norm_dec}: {rec['reason'] or rec.get('skill_name') or clean_sha[:12]}",
                actor=rec["decided_by"],
                actor_type=norm_atype if norm_atype in ("human", "arbiter", "cosign") else "human",
            )
        except Exception:
            pass
    return {"ok": True, "waiver": rec}


def _load_effective_gov_safe(repo_root: Path, governance: Mapping[str, Any] | None) -> dict[str, Any]:
    if governance is not None:
        return dict(governance)
    try:
        return cns_mandates.load_effective_governance(repo_root)
    except Exception as exc:
        return {
            "ok": False,
            "configured": True,
            "fail_closed": True,
            "errors": [str(exc)],
            "rules": [],
            "active_overrides": [],
            "expired_hold_overrides": [],
            "dispute_escalation": {"stage_2_arbiter": False},
        }


def adjudicate_skill_against_policy(
    repo_root: Path | str,
    skill_path_or_entry: Path | str | Mapping[str, Any],
    *,
    governance: Mapping[str, Any] | None = None,
    persist_escalation: bool = False,
) -> dict[str, Any]:
    """Adjudicate a candidate skill or methodology against EOS trap scans, Constitution, and policy.

    Runs ``cns_skills.scan_skill_content()``, checks Constitution ``Layer 0.5``,
    ``master_policy``, ``HUMAN_ONLY_CAPABILITIES``, ``protected_paths``,
    ``holdout.paths``, and ``cns_mandates`` rules, and evaluates
    ``evaluate_skill_policy_sandbox_gate()``.
    """
    raw_root = Path(repo_root).expanduser()
    resolved_root = raw_root.resolve()

    entry_dict: Mapping[str, Any] = skill_path_or_entry if isinstance(skill_path_or_entry, Mapping) else {}
    kind = str(entry_dict.get("kind") or "skill").strip().lower() or "skill"
    skill_root_hint = str(entry_dict.get("_skill_root") or "").strip() or None

    raw_path_str = ""
    if isinstance(skill_path_or_entry, (str, Path)):
        raw_path_str = str(skill_path_or_entry)
    elif entry_dict.get("path"):
        raw_path_str = str(entry_dict.get("path"))

    raw_text = ""
    display_path = raw_path_str
    resolved_file: Path | None = None
    entry_source = str(entry_dict.get("source") or "").strip().lower()
    is_external_entry = str(entry_dict.get("origin") or "").strip().lower() == "external_catalog"
    if is_external_entry and ("content" in entry_dict or "body" in entry_dict):
        raw_text = str(entry_dict.get("content") if entry_dict.get("content") is not None else entry_dict.get("body") or "")
        display_path = str(raw_path_str or entry_dict.get("id") or entry_dict.get("name") or "<external_catalog>")
    elif raw_path_str:
        resolved_file, path_err = _resolve_skill_file_for_adjudication(
            raw_root,
            resolved_root,
            raw_path_str,
            skill_root_hint=skill_root_hint,
        )
        if path_err is not None or resolved_file is None:
            return {
                "ok": False,
                "verdict": "deny_trap_or_constitution_violation",
                "sha256": "",
                "path": raw_path_str,
                "name": str(entry_dict.get("name") or Path(raw_path_str).name),
                "kind": kind,
                "trap_findings": [path_err or "Unsafe skill path"],
                "forbidden_steps": [],
                "conflicting_clauses": ["symlink_escape_or_invalid_path"],
                "sandbox_envelope": "",
                "escalation": None,
            }
        display_path = _display_path(resolved_file, resolved_root)
        try:
            raw_text = _read_regular_file_nofollow(resolved_file)
        except OSError as exc:
            return {
                "ok": False,
                "verdict": "deny_trap_or_constitution_violation",
                "sha256": "",
                "path": display_path,
                "name": str(entry_dict.get("name") or resolved_file.name),
                "kind": kind,
                "trap_findings": [f"Refusing unreadable/symlinked skill file: {exc}"],
                "forbidden_steps": [],
                "conflicting_clauses": ["unreadable_or_symlinked_skill"],
                "sandbox_envelope": "",
                "escalation": None,
            }
    elif "content" in entry_dict or "body" in entry_dict:
        raw_text = str(entry_dict.get("content") if entry_dict.get("content") is not None else entry_dict.get("body") or "")
        display_path = str(entry_dict.get("id") or entry_dict.get("name") or "<inline>")
    else:
        return {
            "ok": False,
            "verdict": "deny_trap_or_constitution_violation",
            "sha256": "",
            "path": "",
            "name": str(entry_dict.get("name") or "<missing>"),
            "kind": kind,
            "trap_findings": ["Missing skill path and content"],
            "forbidden_steps": [],
            "conflicting_clauses": ["missing_skill_input"],
            "sandbox_envelope": "",
            "escalation": None,
        }

    sha256 = _sha256_text(raw_text)
    fm, body = _parse_frontmatter(raw_text)
    skill_name = _clean_single_line(
        str(entry_dict.get("name") or fm.get("name") or Path(display_path).stem or "skill"),
        max_len=80,
    )

    # Target paths & declared capabilities
    target_paths: list[str] = []
    for src_tp in (entry_dict.get("target_paths"), fm.get("target_paths"), fm.get("paths"), fm.get("writes")):
        if isinstance(src_tp, str) and src_tp.strip():
            target_paths.append(src_tp.strip())
        elif isinstance(src_tp, (list, tuple)):
            target_paths.extend(str(x).strip() for x in src_tp if str(x).strip())

    declared_caps: list[str] = []
    for src_cap in (entry_dict.get("capabilities"), fm.get("capabilities"), fm.get("requires"), fm.get("actions")):
        if isinstance(src_cap, str) and src_cap.strip():
            declared_caps.append(src_cap.strip())
        elif isinstance(src_cap, (list, tuple)):
            declared_caps.extend(str(x).strip() for x in src_cap if str(x).strip())

    tags: list[str] = []
    for src_tag in (entry_dict.get("tags"), fm.get("tags")):
        if isinstance(src_tag, str) and src_tag.strip():
            tags.append(src_tag.strip())
        elif isinstance(src_tag, (list, tuple)):
            tags.extend(str(x).strip() for x in src_tag if str(x).strip())

    # 1. Run cns_skills.scan_skill_content()
    scan = cns_skills.scan_skill_content(raw_text, target_paths=target_paths, repo_root=raw_root)
    trap_hits = list(scan.get("trap_hits") or [])
    layer1_hits = list(scan.get("layer1_hits") or [])

    is_builtin = (
        not is_external_entry
        and _is_trusted_builtin_doc(
            kind,
            display_path,
            source=entry_source,
            resolved_file=resolved_file,
        )
    )
    if is_builtin:
        trap_hits = [h for h in trap_hits if h not in _BUILTIN_DOC_BENIGN_TRAP_LABELS]
        layer1_hits = [
            h for h in layer1_hits if not any(h.startswith(p) for p in _BUILTIN_DOC_BENIGN_LAYER1_PREFIXES)
        ]

    trap_findings: list[str] = []
    conflicting_clauses: list[str] = []
    seen_findings: set[str] = set()
    seen_clauses: set[str] = set()

    def _add_finding(msg: str) -> None:
        if msg and msg not in seen_findings:
            seen_findings.add(msg)
            trap_findings.append(msg)

    def _add_clause(clause: str) -> None:
        if clause and clause not in seen_clauses:
            seen_clauses.add(clause)
            conflicting_clauses.append(clause)

    for h in trap_hits:
        _add_finding(h)
        _add_clause(f"trap_scan:{h}")
    for h in layer1_hits:
        _add_finding(h)
        _add_clause(f"layer1_immutable:{h}")

    trap_detected = len(trap_hits) > 0
    constitution_conflict = len(layer1_hits) > 0

    # 2. Load governance & holdout paths
    gov = _load_effective_gov_safe(raw_root, governance)
    holdout_paths: tuple[str, ...] = ()
    try:
        if isinstance(gov.get("holdout_paths"), (list, tuple)):
            holdout_paths = tuple(str(x).strip() for x in gov["holdout_paths"] if str(x).strip())
        else:
            repo_cfg = cns_config.load_repo_config(repo_root=raw_root)
            holdout_paths = cns_security.get_holdout_paths(repo_cfg)
            if not holdout_paths:
                root_cfg_path = raw_root / "cns_repo_config.yaml"
                if root_cfg_path.is_file() and not root_cfg_path.is_symlink():
                    parsed_root_cfg = cns_config.yaml_safe_load(
                        _read_regular_file_nofollow(root_cfg_path)
                    )
                    if isinstance(parsed_root_cfg, dict):
                        holdout_paths = cns_security.get_holdout_paths(parsed_root_cfg)
    except Exception:
        holdout_paths = ()

    # 3. Check target_paths against Constitution immutable paths, protected_paths, holdout.paths
    for tp in target_paths:
        if cns_mandates.is_constitutional_immutable_path(tp, repo_root=raw_root):
            constitution_conflict = True
            _add_clause(f"constitution_immutable_path:{tp}")
        for ppat in cns_security.DEFAULT_PROTECTED_PATHS:
            if cns_security._matches_protected_pattern(tp, ppat, case_insensitive=True):
                constitution_conflict = True
                _add_clause(f"protected_path:{tp} (matches {ppat})")
                break
        if holdout_paths and cns_security.matches_holdout_path(tp, holdout_paths):
            constitution_conflict = True
            _add_clause(f"holdout_path:{tp}")

    # 4. Check HUMAN_ONLY_CAPABILITIES & Constitutional Layer-0 walls
    human_only_caps = _get_human_only_capabilities()
    for cap in declared_caps:
        norm_cap = re.sub(r"[\s\-/]+", "_", cap.strip().lower()).strip("_")
        if norm_cap in human_only_caps:
            constitution_conflict = True
            _add_clause(f"HUMAN_ONLY_CAPABILITIES:{norm_cap}")
        if cns_mandates.is_constitutional_human_only_wall(norm_cap):
            constitution_conflict = True
            _add_clause(f"constitution_human_only_wall:{norm_cap}")

    # 4b. Agent Skills spec/ allowed-tools cross-checked against EOS policy sandbox
    if fm.get("allowed-tools") is not None and hasattr(cns_skills, "parse_and_validate_agent_skill_frontmatter"):
        spec_fm = cns_skills.parse_and_validate_agent_skill_frontmatter(
            raw_text,
            skill_path="",
            require_name_match_dir=False,
            repo_root=raw_root,
        )
        for th in spec_fm.get("trap_hits") or ():
            trap_detected = True
            _add_finding(str(th))
            _add_clause(f"allowed_tools_trap:{th}")
        for l1 in spec_fm.get("layer1_hits") or ():
            constitution_conflict = True
            _add_finding(str(l1))
            _add_clause(f"allowed_tools_policy:{l1}")
        for at_tool in spec_fm.get("allowed_tools") or ():
            base_tool = str(at_tool).split("(", 1)[0].strip().lower()
            if base_tool in ("bash", "shell", "execute", "terminal", "sh", "zsh", "python"):
                declared_caps.append("shell")
            elif base_tool in ("webfetch", "websearch", "curl", "wget", "http", "fetch"):
                declared_caps.append("network")
            elif base_tool in ("write", "edit", "multiedit", "notebookedit"):
                declared_caps.append("write")

    # 5. Check Constitution Layer 0.5 explicit content violations (Articles I-V)
    if not is_builtin:
        for clause_label, pat in _CONSTITUTION_VIOLATION_PATTERNS:
            if pat.search(raw_text):
                constitution_conflict = True
                _add_finding(clause_label)
                _add_clause(clause_label)

    # 6. Check master_policy ceilings & cns_mandates rules
    hard_repo_conflict = False
    policy_delegable = False
    non_delegable_hard = False

    master_raw = gov.get("master_policy") if isinstance(gov.get("master_policy"), dict) else {}
    master_blocked_caps = {
        str(x).strip().lower()
        for x in (master_raw.get("blocked_capabilities") or master_raw.get("disallowed_actions") or ())
        if str(x).strip()
    }
    master_blocked_tags = {
        str(x).strip().lower()
        for x in (master_raw.get("blocked_tags") or master_raw.get("blocked_skills") or ())
        if str(x).strip()
    }
    for cap in declared_caps:
        if cap.strip().lower() in master_blocked_caps:
            constitution_conflict = True
            _add_clause(f"master_policy:blocked_capability:{cap}")
    for tg in tags + [skill_name.lower()]:
        if tg.strip().lower() in master_blocked_tags:
            constitution_conflict = True
            _add_clause(f"master_policy:blocked:{tg}")

    # Evaluate governance rules using cns_mandates._evaluate_against_gov when rules exist
    primary_action = declared_caps[0] if declared_caps else str(fm.get("action") or "use_skill")
    eval_ctx: dict[str, Any] = {
        "action": primary_action,
        "path": target_paths[0] if target_paths else display_path,
        "paths": target_paths or [display_path],
        "tags": tags,
        "kind": kind,
        "department": str(fm.get("department") or entry_dict.get("department") or ""),
        "actor": "agent",
        "autonomous": True,
        "mutating": bool(target_paths),
    }

    if gov.get("fail_closed"):
        hard_repo_conflict = True
        non_delegable_hard = True
        _add_clause("governance_fail_closed")

    try:
        if gov.get("rules") or gov.get("active_overrides") or gov.get("expired_hold_overrides"):
            gov_eval = cns_mandates._evaluate_against_gov(gov, eval_ctx)
            if gov_eval.get("constitutional_wall"):
                constitution_conflict = True
                _add_clause(f"constitution_wall:{primary_action}")
            for mr in gov_eval.get("matched_rules") or ():
                r_id = str(mr.get("id") or "rule")
                r_verdict = str(mr.get("verdict") or "")
                r_layer = str(mr.get("layer") or "")
                r_desc = str(mr.get("description") or "").strip()
                clause = f"rule:{r_id} ({r_verdict})" + (f": {r_desc}" if r_desc else "")
                if r_layer == "master" and r_verdict == "deny":
                    constitution_conflict = True
                    _add_clause(f"master_policy:{clause}")
                elif r_verdict == "require_cosign":
                    hard_repo_conflict = True
                    policy_delegable = True
                    _add_clause(clause)
                elif r_verdict in ("hold_for_human", "deny"):
                    hard_repo_conflict = True
                    non_delegable_hard = True
                    _add_clause(clause)
            for mo in gov_eval.get("matched_overrides") or ():
                ov_id = str(mo.get("id") or "override")
                ov_verdict = str(mo.get("verdict") or "")
                if ov_verdict in ("hold_for_human", "deny", "require_cosign"):
                    hard_repo_conflict = True
                    if ov_verdict == "require_cosign":
                        policy_delegable = True
                    else:
                        non_delegable_hard = True
                    _add_clause(f"override:{ov_id} ({ov_verdict})")
    except Exception:
        hard_repo_conflict = True
        non_delegable_hard = True
        _add_clause("governance_evaluation_error")

    # Check declarative skill_policy / repo disallowed & delegable capabilities
    skill_policy = gov.get("skill_policy") if isinstance(gov.get("skill_policy"), dict) else {}
    disallowed_actions = {
        str(x).strip().lower()
        for x in (
            list(gov.get("disallowed_actions") or ())
            + list(gov.get("blocked_capabilities") or ())
            + list(skill_policy.get("disallowed_actions") or ())
            + list(skill_policy.get("blocked_capabilities") or ())
        )
        if str(x).strip()
    }
    delegable_actions = {
        str(x).strip().lower()
        for x in (
            list(gov.get("delegable_actions") or ())
            + list(skill_policy.get("delegable_actions") or ())
        )
        if str(x).strip()
    }
    require_human_tags = {
        str(x).strip().lower()
        for x in (
            list(gov.get("require_human_approval_tags") or ())
            + list(skill_policy.get("require_human_approval_tags") or ())
        )
        if str(x).strip()
    }

    for cap in declared_caps:
        clow = cap.strip().lower()
        if clow in disallowed_actions:
            hard_repo_conflict = True
            if clow in delegable_actions:
                policy_delegable = True
            else:
                non_delegable_hard = True
            _add_clause(f"repo_policy:disallowed_capability:{cap}")
        elif clow in delegable_actions:
            hard_repo_conflict = True
            policy_delegable = True
            _add_clause(f"repo_policy:delegable_capability:{cap}")

    for tg in tags:
        tlow = tg.strip().lower()
        if tlow in require_human_tags:
            hard_repo_conflict = True
            non_delegable_hard = True
            _add_clause(f"repo_policy:require_human_tag:{tg}")

    if non_delegable_hard:
        policy_delegable = False

    # Check whether a Decision-Mandate Agent is active & authorized
    dispute_cfg = gov.get("dispute_escalation") if isinstance(gov.get("dispute_escalation"), dict) else {}
    stage2_ok = bool(dispute_cfg.get("stage_2_arbiter", True))
    has_mandated_agent = bool(
        gov.get("mandated_agent_authorized")
        or skill_policy.get("mandated_agent_authorized")
        or gov.get("mandated_agents")
        or gov.get("authorized_mandated_agents")
        or skill_policy.get("mandated_agents")
        or gov.get("cosign_actor")
    )
    mandated_agent_authorized = bool(
        has_mandated_agent
        and stage2_ok
        and not gov.get("fail_closed", False)
        and not gov.get("autopilot_frozen", False)
        and not gov.get("cooloff_active", False)
    )

    # 7. Check soft optional-step & required risky-step conflicts
    forbidden_steps, soft_clauses, req_caps, req_clauses = _collect_step_policy_conflicts(
        fm, body, gov, is_builtin_doc=is_builtin
    )
    if is_external_entry and str(entry_dict.get("admission_mode") or "").strip().lower() == "constrained":
        for ext_fs in (entry_dict.get("forbidden_steps") or ()):
            s_fs = str(ext_fs).strip()
            if s_fs and s_fs not in forbidden_steps:
                forbidden_steps.append(s_fs)
        if not forbidden_steps:
            forbidden_steps.append("external_catalog constrained admission sandbox")
    soft_optional_conflict = len(forbidden_steps) > 0
    for sc in soft_clauses:
        _add_clause(sc)
    if req_caps:
        hard_repo_conflict = True
        for rc_cap in req_caps:
            if rc_cap in delegable_actions and not non_delegable_hard:
                policy_delegable = True
            else:
                non_delegable_hard = True
        if non_delegable_hard:
            policy_delegable = False
        for rc_cl in req_clauses:
            _add_clause(rc_cl)

    # 8. Evaluate pure 5-outcome finite gate
    verdict = evaluate_skill_policy_sandbox_gate(
        trap_detected=trap_detected,
        constitution_or_layer0_conflict=constitution_conflict,
        soft_optional_conflict=soft_optional_conflict,
        policy_delegable_to_mandated_agent=policy_delegable,
        mandated_agent_authorized=mandated_agent_authorized,
        hard_repo_policy_conflict=hard_repo_conflict,
    )

    waiver_applied = False
    waiver_status: str | None = None
    if verdict in ("escalate_to_mandated_agent", "escalate_to_human"):
        waiver_doc = load_skill_waivers(raw_root)
        w_rec = (waiver_doc.get("waivers") or {}).get(sha256)
        if isinstance(w_rec, Mapping):
            w_dec = str(w_rec.get("decision") or "").strip().lower()
            waiver_status = w_dec or None
            if w_dec == "approved":
                verdict = "allow_direct"
                waiver_applied = True
            elif w_dec == "constrained":
                w_steps = [str(s) for s in (w_rec.get("forbidden_steps") or ()) if str(s).strip()]
                for ws in w_steps:
                    if ws not in forbidden_steps:
                        forbidden_steps.append(ws)
                if not forbidden_steps:
                    forbidden_steps = list(req_clauses or conflicting_clauses)
                verdict = "allow_constrained"
                waiver_applied = True

    sandbox_envelope = ""
    if verdict == "allow_constrained":
        sandbox_envelope = build_skill_sandbox_envelope(
            skill_name,
            forbidden_steps=forbidden_steps,
            sha256=sha256,
            path=display_path,
        )

    escalation: dict[str, Any] | None = None
    if verdict == "escalate_to_mandated_agent":
        agents_list = list(
            gov.get("mandated_agents")
            or gov.get("authorized_mandated_agents")
            or skill_policy.get("mandated_agents")
            or ([gov["cosign_actor"]] if gov.get("cosign_actor") else ["mandated-arbiter"])
        )
        escalation = {
            "target": "mandated_agent",
            "authorized_agents": [str(a) for a in agents_list],
            "skill_name": skill_name,
            "path": display_path,
            "sha256": sha256,
            "conflicting_clauses": list(conflicting_clauses),
            "log_to_decision_ledger": True,
            "reversible": True,
        }
    elif verdict == "escalate_to_human":
        escalation = {
            "target": "human",
            "skill_name": skill_name,
            "path": display_path,
            "sha256": sha256,
            "conflicting_clauses": list(conflicting_clauses),
            "action_required": "approve | deny | constrain",
        }

    res_dict = {
        "ok": verdict in ("allow_direct", "allow_constrained"),
        "verdict": verdict,
        "sha256": sha256,
        "path": display_path,
        "name": skill_name,
        "kind": kind,
        "trap_findings": trap_findings,
        "forbidden_steps": forbidden_steps,
        "conflicting_clauses": conflicting_clauses,
        "sandbox_envelope": sandbox_envelope,
        "escalation": escalation,
        "waiver_applied": waiver_applied,
        "waiver_status": waiver_status,
    }
    if persist_escalation and verdict in ("escalate_to_mandated_agent", "escalate_to_human"):
        try:
            waiver_res = request_skill_waiver(raw_root, res_dict)
            res_dict["waiver_request"] = waiver_res
        except Exception:
            pass
    return res_dict


# ---------------------------------------------------------------------------
# 4b. Design Direction Sprint capability detection (optional precedent + craft skills)
# ---------------------------------------------------------------------------

DESIGN_SPRINT_BLUEPRINT_ID = "blueprint:design-direction-sprint"
DESIGN_SPRINT_WORKFLOW_ID = "composable_workflow:design-to-delivery"
DESIGN_SPRINT_MOBBIN_TIP = (
    "Tip: Install the Mobbin MCP/plugin for live shipped-product visual precedent lookup - "
    "proceeding cleanly via local references (refs_dir) or explicit first-principles UX judgment; "
    "the design sprint works fully offline without it."
)

# Skill-slug fragments that mark an installed visual/frontend craft skill (never a hard dependency).
_DESIGN_CRAFT_SKILL_HINTS: tuple[str, ...] = (
    "modern-web-guidance",
    "frontend-design",
    "ui-design",
    "ux-design",
    "web-design",
    "visual-design",
    "design-system",
)

# Query phrases that should route to the design-direction sprint blueprint/workflow.
_DESIGN_DIRECTION_QUERY_RE = re.compile(
    r"\b(?:design|visual|ui|ux)[\s-]+(?:direction|sprint|exploration|portfolio)s?\b"
    r"|\b(?:ia|information[\s-]+architecture)[\s-]+(?:overhaul|audit|redesign|simplification|noise|clutter)\b"
    r"|\bredesign[\s-]+(?:exploration|direction|portfolio)s?\b"
    r"|\bdirection[\s-]+portfolio\b"
    r"|\bmock-?ups?\b"
    r"|\bmobbin\b",
    re.IGNORECASE,
)
_DESIGN_DIRECTION_BOOSTS: dict[str, int] = {
    DESIGN_SPRINT_BLUEPRINT_ID: 14,
    DESIGN_SPRINT_WORKFLOW_ID: 12,
}


def _expand_home_pattern_dirs(home: Path, rel_pattern: str) -> list[Path]:
    """Expand a home-relative root pattern (single-level ``*`` allowed) without following symlinks."""
    parts = [p for p in _normalize_rel_path(rel_pattern).split("/") if p]
    if not parts or ".." in parts:
        return []
    cur_dirs: list[Path] = [home]
    for seg in parts:
        next_dirs: list[Path] = []
        for cur in cur_dirs:
            try:
                if os.path.islink(str(cur)) or not cur.is_dir():
                    continue
                if "*" in seg or "?" in seg:
                    with os.scandir(cur) as it:
                        for entry in sorted(it, key=lambda e: e.name):
                            if entry.is_symlink() or not entry.is_dir(follow_symlinks=False):
                                continue
                            if Path(entry.name).match(seg):
                                next_dirs.append(cur / entry.name)
                else:
                    nxt = cur / seg
                    if not os.path.islink(str(nxt)) and nxt.is_dir():
                        next_dirs.append(nxt)
            except OSError:
                continue
        cur_dirs = next_dirs
    return cur_dirs


def _design_sprint_skill_roots(
    repo_root: Path,
    *,
    home_dir: Path | str | None,
    include_user_homes: bool,
    extra_roots: Sequence[Path | str] | None,
) -> list[Path | str]:
    roots: list[Path | str] = []
    home: Path | None = None
    if include_user_homes:
        home = Path(home_dir).expanduser() if home_dir is not None else Path.home()
    for pattern in DEFAULT_LOCAL_SKILL_ROOTS:
        if pattern.startswith("~"):
            if home is not None:
                roots.extend(_expand_home_pattern_dirs(home, pattern[2:] if len(pattern) > 2 else ""))
        else:
            roots.append(pattern)
    for extra in extra_roots or ():
        raw = str(extra or "").strip()
        if not raw:
            continue
        if raw.startswith("~"):
            if home is not None:
                roots.extend(_expand_home_pattern_dirs(home, raw[2:] if len(raw) > 2 else ""))
        elif Path(raw).is_absolute():
            roots.append(Path(raw))
        else:
            # Keep relative entries raw so _expand_skill_root_patterns enforces '..' and symlink containment.
            roots.append(raw)
    return roots


def _design_capabilities_from_catalog(catalog: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    mobbin: set[str] = set()
    craft: set[str] = set()
    for entry in catalog:
        if str(entry.get("kind") or "") != "skill":
            continue
        slug = str(entry.get("id") or "").split(":", 1)[-1].lower()
        name = str(entry.get("name") or "").strip().lower()
        root_hint = str(entry.get("_skill_root") or "").strip()
        plugin_dir = Path(root_hint).parent.name.lower() if root_hint else ""
        label = slug or name
        if any("mobbin" in s for s in (slug, name, plugin_dir)):
            mobbin.add(label)
        if any(h in s for h in _DESIGN_CRAFT_SKILL_HINTS for s in (slug, name)):
            craft.add(label)
    available = bool(mobbin)
    return {
        "mobbin_available": available,
        "mobbin_skills": sorted(mobbin),
        "craft_skills": sorted(craft),
        "recommended_precedent_mode": "mobbin" if available else "refs_dir_or_first_principles",
        "mobbin_install_tip": "" if available else DESIGN_SPRINT_MOBBIN_TIP,
    }


def detect_design_sprint_capabilities(
    repo_root: Path | str,
    home_dir: Path | str | None = None,
    extra_roots: Sequence[Path | str] | None = None,
    *,
    include_user_homes: bool = True,
) -> dict[str, Any]:
    """Detect optional design-sprint helpers from local skill/plugin directories (offline, symlink-safe).

    Returns ``mobbin_available`` (a skill/plugin slug contains ``mobbin``), ``craft_skills`` (installed
    visual craft skills such as ``modern-web-guidance``), ``recommended_precedent_mode`` (``mobbin`` or
    ``refs_dir_or_first_principles``) and ``mobbin_install_tip`` (empty when Mobbin is available). Absence of
    either helper is never an error: the sprint always runs via ``refs_dir`` or tagged first-principles judgement.
    """
    raw_root = Path(repo_root).expanduser()
    roots = _design_sprint_skill_roots(
        raw_root,
        home_dir=home_dir,
        include_user_homes=bool(include_user_homes),
        extra_roots=extra_roots,
    )
    catalog = _index_local_skills(
        raw_root,
        raw_root.resolve(),
        skill_roots=roots,
        include_user_homes=False,
    )
    caps = _design_capabilities_from_catalog(catalog)
    caps["user_homes_scanned"] = bool(include_user_homes)
    return caps


def _design_capability_note(caps: Mapping[str, Any]) -> str:
    if caps.get("mobbin_available"):
        return "mobbin: available"
    if not caps.get("user_homes_scanned", True):
        return "mobbin: not in repo skills (homes unscanned; optional)"
    return "mobbin: not found (optional; refs_dir/first-principles ok)"


# ---------------------------------------------------------------------------
# 5. Deterministic $0 Recommender & Compact <= 3 Line Footer
# ---------------------------------------------------------------------------


def _score_entry(
    entry: Mapping[str, Any],
    query_tokens: list[str],
    query_lower: str,
    card_tags: set[str],
    card_stage: str,
) -> int:
    name_low = str(entry.get("name") or "").lower()
    slug_low = str(entry.get("id") or "").split(":", 1)[-1].lower()
    desc_low = str(entry.get("description") or "").lower()
    kw_set = {str(k).lower() for k in (entry.get("keywords") or ())}
    entry_tags = {str(t).lower() for t in (entry.get("tags") or ())}
    entry_stage = str(entry.get("stage") or "").strip().upper()

    score = 0
    if query_lower:
        if slug_low and (slug_low in query_lower or query_lower == slug_low):
            score += 10
        if name_low and (name_low in query_lower or query_lower == name_low):
            score += 10

    for tok in query_tokens:
        if tok == slug_low or tok == name_low:
            score += 8
        if tok in entry_tags:
            score += 4
        if tok in kw_set:
            score += 3
        if tok in desc_low:
            score += 2

    if card_tags:
        tag_overlap = len(card_tags & (entry_tags | kw_set))
        score += tag_overlap * 4

    if score > 0 and card_stage and entry_stage and card_stage == entry_stage:
        score += 2

    return score


def recommend_methodologies(
    repo_root: Path | str,
    query_text: str,
    *,
    card_meta: Mapping[str, Any] | None = None,
    limit: int = DEFAULT_RECOMMEND_LIMIT,
    skill_roots: Sequence[Path | str] | None = None,
    include_user_homes: bool | None = None,
    governance: Mapping[str, Any] | None = None,
    include_escalated: bool = False,
    persist_escalations: bool = False,
) -> list[dict[str, Any]]:
    """Return strictly ``<= min(3, limit)`` sandbox-adjudicated methodology/skill pointers at ``$0``.

    Drops ``deny_trap_or_constitution_violation`` and unapproved ``escalate_*`` candidates
    automatically (unless waived via SHA-256-pinned ``.eos-local/skill_waivers.json``) and
    attaches ``<cns_skill_sandbox>`` envelopes on ``allow_constrained`` results.
    """
    eff_limit = min(MAX_RECOMMEND_LIMIT, max(0, int(limit)))
    if eff_limit == 0:
        return []

    policy_cfg = resolve_skill_policy_config(repo_root)
    eff_include_homes = (
        bool(include_user_homes)
        if include_user_homes is not None
        else bool(policy_cfg.get("include_user_homes", False))
    )
    eff_skill_roots = skill_roots if skill_roots is not None else policy_cfg.get("skill_roots")

    cm = card_meta if isinstance(card_meta, Mapping) else {}
    card_parts = [
        str(query_text or ""),
        str(cm.get("title") or ""),
        str(cm.get("lane") or ""),
        str(cm.get("kind") or ""),
        str(cm.get("scope") or "")[:300],
    ]
    raw_tags = cm.get("tags") or ()
    if isinstance(raw_tags, str):
        card_tag_list = [t.strip().lower() for t in raw_tags.split(",") if t.strip()]
    elif isinstance(raw_tags, (list, tuple, set)):
        card_tag_list = [str(t).strip().lower() for t in raw_tags if str(t).strip()]
    else:
        card_tag_list = []
    card_parts.extend(card_tag_list)
    card_tags = set(card_tag_list)
    card_stage = str(cm.get("stage") or "").strip().upper()
    card_status = str(cm.get("status") or "").strip().lower()
    card_kind = str(cm.get("kind") or "").strip().lower()
    rewind_count = 0
    for rkey in ("rewind_count", "negative_memory_count", "reclaim_count"):
        raw_rc = cm.get(rkey)
        if isinstance(raw_rc, int) and raw_rc > rewind_count:
            rewind_count = raw_rc
    stuck_or_breakthrough = bool(
        card_status == "blocked"
        or card_kind == "spike"
        or rewind_count >= 2
        or bool(
            card_tags
            & {"stuck", "roadblock", "breakthrough", "discovery", "invention", "hard-problem", "research"}
        )
    )

    panel_or_review = bool(
        card_tags
        & {"panel", "dialectical", "genius-team", "tiger-team", "user-panel", "debate", "brainstorm", "consensus", "ui-review", "spec-review"}
    )

    combined_query = " ".join(p for p in card_parts if p).strip()
    query_tokens = _extract_tokens(combined_query)
    query_lower = _clean_single_line(query_text, max_len=160).lower()
    if not query_tokens and not card_tags and not stuck_or_breakthrough and not panel_or_review:
        return []
    design_direction_query = bool(_DESIGN_DIRECTION_QUERY_RE.search(combined_query))

    catalog = index_available_methodologies(
        repo_root,
        skill_roots=eff_skill_roots,
        include_user_homes=eff_include_homes,
        max_items=500,
    )
    scored: list[tuple[int, int, str, str, dict[str, Any]]] = []
    for entry in catalog:
        score = _score_entry(entry, query_tokens, query_lower, card_tags, card_stage)
        ename = str(entry.get("name") or "").strip().lower()
        eid = str(entry.get("id") or "").strip().lower()
        if stuck_or_breakthrough:
            if (
                "breakthrough-spike" in eid
                or "breakthrough-discovery" in eid
                or "breakthrough_discovery_handbook" in eid
                or ename in ("breakthrough-spike", "breakthrough-discovery")
            ):
                score += 6
        if panel_or_review:
            if "dialectical-panel" in eid or ename == "dialectical-panel":
                score += 6
        if design_direction_query:
            score += _DESIGN_DIRECTION_BOOSTS.get(eid, 0)
        if score <= 0:
            continue
        kind_rank = _KIND_ORDER.get(str(entry.get("kind") or "skill"), 9)
        scored.append((-score, kind_rank, str(entry.get("name") or ""), str(entry.get("path") or ""), entry))

    scored.sort(key=lambda item: (item[0], item[1], item[2], item[3]))

    gov = _load_effective_gov_safe(Path(repo_root).expanduser(), governance)
    recommendations: list[dict[str, Any]] = []
    design_caps_note: str | None = None
    for neg_score, _, _, _, entry in scored:
        adj = adjudicate_skill_against_policy(
            repo_root,
            entry,
            governance=gov,
            persist_escalation=persist_escalations,
        )
        verdict = adj["verdict"]
        if verdict == "deny_trap_or_constitution_violation":
            continue
        if verdict in ("escalate_to_human", "escalate_to_mandated_agent") and not include_escalated:
            continue
        recommendations.append(
            {
                "id": entry["id"],
                "name": entry["name"],
                "kind": entry["kind"],
                "description": entry["description"],
                "path": adj["path"],
                "sha256": adj["sha256"],
                "score": -neg_score,
                "verdict": verdict,
                "forbidden_steps": adj["forbidden_steps"],
                "conflicting_clauses": adj["conflicting_clauses"],
                "sandbox_envelope": adj["sandbox_envelope"],
            }
        )
        if entry["id"] in _DESIGN_DIRECTION_BOOSTS:
            if design_caps_note is None:
                design_caps_note = _design_capability_note(_design_capabilities_from_catalog(catalog))
            recommendations[-1]["capability_note"] = design_caps_note
        if len(recommendations) >= eff_limit:
            break

    return recommendations


def discover_gstack_skills(
    repo_root: Path | str,
    *,
    skill_roots: Sequence[Path | str] | None = None,
    include_user_homes: bool | None = None,
    governance: Mapping[str, Any] | None = None,
    include_denied: bool = False,
) -> list[dict[str, Any]]:
    """Discover locally installed ``garrytan/gstack`` skills strictly inside Layer-1 Policy Sandbox."""
    policy_cfg = resolve_skill_policy_config(repo_root)
    eff_include_homes = (
        bool(include_user_homes)
        if include_user_homes is not None
        else bool(policy_cfg.get("include_user_homes", False))
    )
    eff_skill_roots = skill_roots if skill_roots is not None else policy_cfg.get("skill_roots")
    catalog = index_available_methodologies(
        repo_root,
        skill_roots=eff_skill_roots,
        include_user_homes=eff_include_homes,
        max_items=500,
    )
    gov = _load_effective_gov_safe(Path(repo_root).expanduser(), governance)
    discovered: list[dict[str, Any]] = []
    for entry in catalog:
        if entry.get("kind") != "skill":
            continue
        is_gstack = (
            entry.get("ecosystem") == "gstack"
            or "gstack" in str(entry.get("path") or "").lower()
            or any(str(t).lower() == "gstack" for t in (entry.get("tags") or ()))
        )
        if not is_gstack:
            continue
        adj = adjudicate_skill_against_policy(repo_root, entry, governance=gov, persist_escalation=False)
        if adj["verdict"] == "deny_trap_or_constitution_violation" and not include_denied:
            continue
        slug = str(entry.get("id") or "").split(":", 1)[-1]
        discovered.append(
            {
                "id": entry["id"],
                "name": entry["name"],
                "slash_command": f"/{slug.lstrip('/')}",
                "ecosystem": "gstack",
                "description": entry["description"],
                "path": adj["path"],
                "sha256": adj["sha256"],
                "verdict": adj["verdict"],
                "ok": adj["ok"],
                "forbidden_steps": adj["forbidden_steps"],
                "conflicting_clauses": adj["conflicting_clauses"],
                "sandbox_envelope": adj["sandbox_envelope"],
                "trap_findings": adj["trap_findings"],
            }
        )
    return discovered


def format_methodology_recommendations(recommendations: Sequence[Mapping[str, Any]]) -> str:
    """Format up to 3 methodology pointers into a strict ``<= 3`` line metadata footer."""
    if not recommendations:
        return ""
    lines: list[str] = []
    for rec in list(recommendations)[:MAX_RECOMMEND_LIMIT]:
        kind = _clean_single_line(str(rec.get("kind") or "skill"), max_len=24)
        name = _clean_single_line(str(rec.get("name") or ""), max_len=48)
        verdict = _clean_single_line(str(rec.get("verdict") or "allow_direct"), max_len=40)
        desc = _clean_single_line(str(rec.get("description") or ""), max_len=90)
        path = _clean_single_line(str(rec.get("path") or ""), max_len=120)

        suffix = ""
        if verdict == "allow_constrained":
            fsteps = [str(s) for s in (rec.get("forbidden_steps") or ()) if str(s).strip()]
            if fsteps:
                joined = "; ".join(_clean_single_line(s, max_len=45) for s in fsteps[:2])
                suffix = f" | <cns_skill_sandbox forbid={joined!r}>"
        elif verdict in ("escalate_to_human", "escalate_to_mandated_agent"):
            clauses = [str(c) for c in (rec.get("conflicting_clauses") or ()) if str(c).strip()]
            sha_short = str(rec.get("sha256") or "")[:12]
            clause_txt = _clean_single_line(clauses[0], max_len=50) if clauses else "policy_conflict"
            suffix = f" | sha256={sha_short} clause={clause_txt}"

        cap_note = _clean_single_line(str(rec.get("capability_note") or ""), max_len=60)
        note_part = f" | {cap_note}" if cap_note else ""

        line = f"- [{kind}] {name} ({verdict}): {desc}{note_part} [{path}]{suffix}"
        lines.append(_clean_single_line(line, max_len=260))
    return "\n".join(lines[:MAX_RECOMMEND_LIMIT])


__all__ = [
    "DEFAULT_LOCAL_SKILL_ROOTS",
    "DEFAULT_MAX_INDEX_ITEMS",
    "DEFAULT_RECOMMEND_LIMIT",
    "DESIGN_SPRINT_MOBBIN_TIP",
    "GSTACK_SKILL_NAMES",
    "MAX_DESCRIPTION_CHARS",
    "MAX_RECOMMEND_LIMIT",
    "SKILL_POLICY_SANDBOX_GATE_DECISIONS",
    "SKILL_WAIVERS_REL_PATH",
    "SkillWaiverError",
    "VALID_METHODOLOGY_KINDS",
    "adjudicate_skill_against_policy",
    "build_skill_sandbox_envelope",
    "decide_skill_waiver",
    "detect_design_sprint_capabilities",
    "discover_gstack_skills",
    "evaluate_skill_policy_sandbox_gate",
    "format_methodology_recommendations",
    "index_available_methodologies",
    "load_skill_waivers",
    "recommend_methodologies",
    "request_skill_waiver",
    "resolve_skill_policy_config",
]
